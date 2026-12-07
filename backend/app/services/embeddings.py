"""Deterministic 384-dimensional local dense embeddings for zero-key pgvector search.

Uses signed feature hashing over normalized tokens, lightweight suffix stemming,
word bigrams, and character trigrams, followed by L2 normalization. This enables
meaningful cosine similarity inside pgvector with zero external model downloads
or paid API keys.
"""

import hashlib
import math
import re

from app.models import EMBEDDING_DIM

_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "been", "being", "by", "can",
        "could", "did", "do", "does", "for", "from", "had", "has", "have", "he",
        "her", "here", "him", "his", "how", "i", "if", "in", "into", "is", "it",
        "its", "may", "me", "more", "most", "my", "no", "not", "of", "on", "or",
        "our", "out", "she", "should", "so", "some", "such", "than", "that", "the",
        "their", "them", "then", "there", "these", "they", "this", "to", "us", "was",
        "we", "were", "what", "when", "where", "which", "who", "why", "will", "with",
        "would", "you", "your",
    }
)

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def simple_stem(word: str) -> str:
    """Lightweight English suffix normalization for better lexical recall."""
    if len(word) <= 3:
        return word
    for suffix in ("ingly", "edly", "ation", "ition", "ments", "ment", "ness", "able", "ible", "ies", "ing", "ied", "ers", "es", "ed", "ly", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            if suffix == "ies":
                return word[:-3] + "y"
            return word[: -len(suffix)]
    return word


def extract_keywords(text: str) -> list[str]:
    """Return meaningful normalized keywords (excluding stopwords)."""
    raw_tokens = _TOKEN_RE.findall(text.lower())
    return [simple_stem(t) for t in raw_tokens if len(t) > 1 and t not in _STOPWORDS]


def _hash_feature(feature: str, dim: int) -> tuple[int, float]:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    val = int.from_bytes(digest, "little")
    idx = val % dim
    sign = 1.0 if (val >> 63) == 0 else -1.0
    return idx, sign


def embed_text(text: str, dim: int = EMBEDDING_DIM) -> list[float]:
    """Produce a unit-normalized dense embedding vector of length `dim`."""
    vec = [0.0] * dim
    tokens = extract_keywords(text)
    if not tokens:
        # Fallback to raw tokens if text only contained stopwords
        tokens = _TOKEN_RE.findall(text.lower()) or ["empty"]

    # 1. Weighted unigrams (strongest semantic/lexical weight)
    for tok in tokens:
        idx, sign = _hash_feature(f"w:{tok}", dim)
        vec[idx] += sign * 2.0
        # Secondary hash projection reduces collisions
        idx2, sign2 = _hash_feature(f"w2:{tok}", dim)
        vec[idx2] += sign2 * 1.0

    # 2. Word bigrams (captures multi-word concepts like "discount margin", "incident severity")
    for i in range(len(tokens) - 1):
        bigram = f"bg:{tokens[i]}_{tokens[i + 1]}"
        idx, sign = _hash_feature(bigram, dim)
        vec[idx] += sign * 1.5

    # 3. Character trigrams for morphological tolerance
    for tok in tokens:
        if len(tok) >= 4:
            padded = f"<{tok}>"
            for i in range(len(padded) - 2):
                tri = f"cg:{padded[i : i + 3]}"
                idx, sign = _hash_feature(tri, dim)
                vec[idx] += sign * 0.35

    # L2 normalize
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


def estimate_token_count(text: str) -> int:
    """Fast deterministic token approximation (~0.75 words per token)."""
    words = len(text.split())
    return max(1, int(round(words * 1.33)))
