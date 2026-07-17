import math
import re
from collections import Counter

TOKEN_RE = re.compile(r"[\wа-яёіїєґ]+", re.IGNORECASE)


def embed_text(text: str) -> dict[str, float]:
    tokens = [token.lower() for token in TOKEN_RE.findall(text) if len(token) > 2]
    counts = Counter(tokens)
    norm = math.sqrt(sum(value * value for value in counts.values())) or 1.0
    return {key: round(value / norm, 8) for key, value in counts.items()}


def cosine_similarity(left: dict[str, float], right: dict[str, float]) -> float:
    if len(left) > len(right):
        left, right = right, left
    return sum(value * right.get(key, 0.0) for key, value in left.items())
