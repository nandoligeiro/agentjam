"""Deterministic lexical ranking; no embeddings or inference required."""
import re
import unicodedata

def terms(text: str) -> set[str]:
    normalized=unicodedata.normalize("NFKC",text).casefold()
    return set(re.findall(r"[^\W_]{2,}",normalized))

def relevance(query: str, text: str) -> int:
    return len(terms(query)&terms(text))
