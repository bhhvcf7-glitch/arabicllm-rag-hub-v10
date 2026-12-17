"""SQLite is the source of truth. Indexes are derived, never unpickled."""
from contextlib import closing
from pathlib import Path
import hashlib
import sqlite3
import time
import uuid
from .text import chunks
from .ingest import parse

class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with closing(self.connect()) as c, c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS documents (
              id TEXT PRIMARY KEY, name TEXT NOT NULL, digest TEXT NOT NULL UNIQUE,
              unit TEXT NOT NULL, locations INTEGER NOT NULL, created REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS chunks (
              id TEXT PRIMARY KEY, doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
              location INTEGER NOT NULL, text TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS chunks_doc ON chunks(doc_id);
            CREATE TABLE IF NOT EXISTS queries (
              id INTEGER PRIMARY KEY, created REAL NOT NULL, answered INTEGER NOT NULL,
              latency REAL NOT NULL, mode TEXT NOT NULL
            );
            """)

    def connect(self):
        conn = sqlite3.connect(self.path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def add(self, name, raw):
        digest = hashlib.sha256(raw).hexdigest()
        with closing(self.connect()) as c:
            prev = c.execute("SELECT id FROM documents WHERE digest=?", (digest,)).fetchone()
            if prev:
                return {"id": prev["id"], "duplicate": True}
        pages, unit = parse(name, raw)
        did = uuid.uuid4().hex
        rows = [(f"{did}:{loc}:{i}", did, loc, t) for loc, page in pages
                for i,t in enumerate(chunks(page)) if t]
        if not rows:
            raise ValueError("لا يوجد نص للبحث")
        with closing(self.connect()) as c, c:
            c.execute("BEGIN IMMEDIATE")
            prev = c.execute("SELECT id FROM documents WHERE digest=?", (digest,)).fetchone()
            if prev:
                return {"id": prev["id"], "duplicate": True}
            # Bound MVP corpus memory/CPU. No unbounded indexing.
            if c.execute("SELECT COUNT(*) FROM chunks").fetchone()[0] + len(rows) > 15000:
                raise ValueError("تجاوزت المكتبة حد 15000 مقطع.")
            c.execute("INSERT INTO documents VALUES (?,?,?,?,?,?)",
                      (did, name, digest, unit, len(pages), time.time()))
            c.executemany("INSERT INTO chunks VALUES (?,?,?,?)", rows)
        return {"id": did, "duplicate": False, "chunks": len(rows), "locations": len(pages), "unit": unit}

    def documents(self):
        with closing(self.connect()) as c:
            return [dict(r) for r in c.execute("""SELECT d.id,d.name,d.unit,d.locations,d.created,
                COUNT(c.id) AS chunks FROM documents d LEFT JOIN chunks c ON c.doc_id=d.id
                GROUP BY d.id ORDER BY d.created DESC""")]

    def all_chunks(self, doc_ids=None):
        sql = """SELECT c.id,c.doc_id,c.location,c.text,d.name,d.unit
                 FROM chunks c JOIN documents d ON d.id=c.doc_id"""
        args = []
        if doc_ids is not None:
            if not doc_ids:
                return []
            sql += " WHERE d.id IN (" + ",".join("?" for _ in doc_ids) + ")"
            args = doc_ids
        with closing(self.connect()) as c:
            return [dict(r) for r in c.execute(sql+" ORDER BY c.id", args)]

    def delete(self, did):
        with closing(self.connect()) as c, c:
            return bool(c.execute("DELETE FROM documents WHERE id=?", (did,)).rowcount)

    def record(self, answered, latency, mode):
        with closing(self.connect()) as c, c:
            c.execute("INSERT INTO queries(created,answered,latency,mode) VALUES (?,?,?,?)",
                      (time.time(), int(answered), latency, mode))

    def stats(self):
        docs = self.documents()
        with closing(self.connect()) as c:
            summary = dict(c.execute("SELECT COUNT(*) AS queries,COALESCE(SUM(answered),0) AS answered,COALESCE(AVG(latency),0) AS avg_ms FROM queries").fetchone())
            history = [dict(r) for r in c.execute("""SELECT date(created,'unixepoch','localtime') AS day,COUNT(*) AS total,SUM(answered) AS answered FROM queries GROUP BY day ORDER BY day DESC LIMIT 14""")]
        return {"documents":len(docs), "chunks":sum(d["chunks"] for d in docs),
                **summary, "history": list(reversed(history))}
