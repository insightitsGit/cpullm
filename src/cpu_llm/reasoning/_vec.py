"""Small vector helpers shared by the embed-first modes. No model state; the caller supplies vectors."""
from __future__ import annotations

import numpy as np


def as_matrix(vectors) -> np.ndarray:
    return np.asarray(vectors, dtype=float).reshape(len(vectors), -1)


def unit(vectors) -> np.ndarray:
    matrix = as_matrix(vectors)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms


def cosine(a, b) -> float:
    a = np.asarray(a, dtype=float).ravel()
    b = np.asarray(b, dtype=float).ravel()
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na == 0 or nb == 0:
        return 0.0
    return float(a @ b / (na * nb))


def softmax(scores, temperature: float = 1.0) -> np.ndarray:
    values = np.asarray(scores, dtype=float) / max(temperature, 1e-9)
    values -= values.max(initial=0.0)
    exp = np.exp(values)
    total = exp.sum()
    return exp / total if total else np.full(len(exp), 1.0 / len(exp))
