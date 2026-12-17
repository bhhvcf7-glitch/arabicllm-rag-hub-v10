"""Hybrid BM25 + vector retrieval (RRF), stable ties and conservative evidence gate."""
from collections import Counter
import hashlib
import math
import os
import threading
import numpy as np
from .text import features, tokens, terms, term_variants

def offline_vectors(texts, dim=1024):
    """Deterministic signed hashed word/character n-grams, not neural embeddings."""
    matrix = np.zeros((len(texts), dim), dtype=np.float32)
    for i, text in enumerate(texts):
        for feature, count in features(text).items():
            h = int.from_bytes(hashlib.blake2b(feature.encode(), digest_size=8).digest(), "little")
            matrix[i, h % dim] += (1 if h >> 63 else -1) * (1 + math.log(count))
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / np.maximum(norms, 1e-8)

class Retriever:
    def __init__(self, mode=None, model_name=None):
        self.mode = mode or os.getenv("RAG_EMBEDDING", "offline")
        if self.mode not in {"offline", "semantic"}:
            raise ValueError("RAG_EMBEDDING must be offline or semantic")
        self.model_name = model_name or os.getenv("RAG_MODEL", "intfloat/multilingual-e5-small")
        self.model = None
        self.lock = threading.RLock()
        self.key = None
        self.matrix = None
        self.faiss_index = None
        self.counters = []
        self.df = Counter()
        self.avglen = 1

    def encode(self, texts, query=False):
        if self.mode == "offline":
            return offline_vectors(texts)
        if self.model is None:
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer(self.model_name, trust_remote_code=False)
        prefix = "query: " if query else "passage: "
        return np.ascontiguousarray(self.model.encode(
            [prefix + t for t in texts], normalize_embeddings=True, convert_to_numpy=True,
            show_progress_bar=False), dtype=np.float32)

    def prepare(self, rows):
        signature = tuple(r["id"] for r in rows)
        if signature == self.key:
            return
        self.matrix = self.encode([r["text"] for r in rows])
        self.counters = []
        for row in rows:
            counter = Counter()
            for token in tokens(row["text"]):
                counter.update(term_variants(token))
            self.counters.append(counter)
        self.df = Counter(t for counter in self.counters for t in counter)
        self.avglen = max(1, sum(sum(c.values()) for c in self.counters)/len(rows))
        self.faiss_index = None
        if self.mode == "semantic":
            import faiss
            self.faiss_index = faiss.IndexFlatIP(self.matrix.shape[1])
            self.faiss_index.add(self.matrix)
        self.key = signature

    def bm25(self, query, counters, df, avglen):
        n = len(counters)
        scores = []
        for counter in counters:
            length = sum(counter.values())
            score = 0.0
            for alternatives in [term_variants(t) for t in set(tokens(query))]:
                best = 0.0
                for t in alternatives:
                    f = counter[t]
                    if f:
                        idf = math.log(1 + (n - df[t] + .5)/(df[t]+.5))
                        best = max(best, idf * f * 2.2 / (f + 1.2*(.25 + .75*length/avglen)))
                score += best
            scores.append(score)
        return scores

    def search(self, rows, question, k=5, doc_ids=None):
        if not rows or not terms(question):
            return []
        with self.lock:
            self.prepare(rows)
            q = self.encode([question], query=True)
            if self.faiss_index is not None:
                values, indices = self.faiss_index.search(q, len(rows))
                vector = np.zeros(len(rows), dtype=np.float32)
                vector[indices[0]] = values[0]
            else:
                vector = self.matrix @ q[0]
            eligible = [i for i,r in enumerate(rows) if doc_ids is None or r["doc_id"] in doc_ids]
            if not eligible:
                return []
            lexical = self.bm25(question, self.counters, self.df, self.avglen)
            def order(scores):
                return sorted(eligible, key=lambda i: (-float(scores[i]), rows[i]["id"]))
            lrank = {i: rank for rank,i in enumerate(order(lexical),1) if lexical[i]>0}
            vrank = {i: rank for rank,i in enumerate(order(vector),1) if vector[i]>0}
            qtokens = list(set(tokens(question)))
            hits = []
            for i in eligible:
                supported = sum(bool(term_variants(t) & self.counters[i].keys()) for t in qtokens)
                coverage = supported / len(qtokens) if qtokens else 0
                sim = float(vector[i])
                # This is a heuristic gate, not calibrated probability. Neural-only matches
                # remain possible; offline mode insists on lexical evidence.
                lexical_gate = supported >= min(2,len(qtokens)) and coverage >= .34 and sim >= .08
                semantic_gate = self.mode == "semantic" and sim >= .87
                if not (lexical_gate or semantic_gate):
                    continue
                fusion = (1/(60+lrank[i]) if i in lrank else 0) + (1/(60+vrank[i]) if i in vrank else 0)
                hits.append({**rows[i], "score": round(fusion,5), "similarity":round(sim,4),
                             "coverage":round(coverage,4), "bm25":round(lexical[i],4)})
            hits.sort(key=lambda r:(-r["score"],-r["coverage"],r["id"]))
            # Avoid repeated adjacent chunks from the same page monopolizing evidence.
            chosen, seen = [], set()
            for item in hits:
                key = (item["doc_id"],item["location"])
                if key in seen:
                    continue
                seen.add(key)
                chosen.append(item)
                if len(chosen) == k:
                    break
            return chosen
