"""Arabic normalization for matching only. Evidence retains original spelling."""
import re
import unicodedata
from collections import Counter

AR_MAP = str.maketrans("أإآٱىیكک٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "اااايي كك01234567890123456789".replace(" ", ""))
STOP = set("ما ماذا من في على عن الى هل كيف كم متى اين هو هي هذا هذه ذلك الذي التي او و ثم تم مع يتم عند لكل كل كان تكون يمكن اريد اذكر اشرح سؤال وفقا حسب يرجى the a an is are of to in for and or what when where how can do does".split())

def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower().translate(AR_MAP)
    return "".join(c for c in text if c != "ـ" and unicodedata.category(c) != "Mn")

def tokens(text: str) -> list[str]:
    return [w for w in re.findall(r"[^\W_]+", normalize(text), re.UNICODE) if w not in STOP]

def term_variants(word: str) -> set[str]:
    out = {word}
    for prefix in ("وال", "بال", "لل", "فال", "ال", "و"):
        if word.startswith(prefix) and len(word) - len(prefix) >= 3:
            out.add(word[len(prefix):])
    return out

def terms(text: str) -> set[str]:
    return set().union(*(term_variants(w) for w in tokens(text)))

def features(text: str) -> Counter:
    result = Counter("w:" + x for x in tokens(text))
    for word in tokens(text):
        if len(word) >= 3:
            padded = "^" + word + "$"
            result.update("c:" + padded[i:i+3] for i in range(len(padded)-2))
    return result

def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\x00", " ")).strip()

def chunks(text: str, size: int = 105, overlap: int = 20):
    """Word windows within a single source page; deterministic and bounded."""
    words = clean(text).split()
    step = size - overlap
    for i in range(0, len(words), step):
        yield " ".join(words[i:i+size])
        if i+size >= len(words):
            break
