from __future__ import annotations

import re
from abc import ABC, abstractmethod
from math import sqrt


def normalize_token(token: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", token.strip().lower())


def tokenize(text: str) -> list[str]:
    tokens = [normalize_token(part) for part in text.split()]
    return [token for token in tokens if len(token) >= 3]


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    numerator = sum(a * b for a, b in zip(left, right))
    left_norm = sqrt(sum(value * value for value in left)) or 1.0
    right_norm = sqrt(sum(value * value for value in right)) or 1.0
    return numerator / (left_norm * right_norm)


class EmbeddingAdapter(ABC):
    @abstractmethod
    def embed(self, text: str) -> list[float]:
        raise NotImplementedError


class HashEmbeddingAdapter(EmbeddingAdapter):
    def __init__(self, dimensions: int = 8) -> None:
        self.dimensions = dimensions

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        for token in tokenize(text):
            for index, char in enumerate(token):
                slot = (ord(char) + index) % self.dimensions
                vector[slot] += 1.0
        magnitude = sqrt(sum(value * value for value in vector)) or 1.0
        return [round(value / magnitude, 6) for value in vector]

