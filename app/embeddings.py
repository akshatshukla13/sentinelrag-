"""Pluggable text embedders.

Default: a deterministic hashing embedder (feature hashing over word tokens)
so the full pipeline runs offline with no API key. Set EMBEDDER_TYPE=openai
to use any OpenAI-compatible embeddings endpoint instead.
"""
import hashlib
import math
import re

import httpx

from . import config

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str):
    return _TOKEN_RE.findall(text.lower())


class HashingEmbedder:
    """Feature-hashing embedder: each token is hashed into a fixed-size
    vector bucket; the result is L2-normalized. Deterministic across runs."""

    def __init__(self, dim: int = config.EMBEDDING_DIM):
        self.dim = dim

    def embed(self, text: str):
        vec = [0.0] * self.dim
        for token in _tokenize(text):
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            bucket = int.from_bytes(digest[:4], "little") % self.dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[bucket] += sign
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


class OpenAIEmbedder:
    """Embeddings via any OpenAI-compatible /embeddings endpoint."""

    def __init__(self, api_key: str, base_url: str, model: str):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model

    def embed(self, text: str):
        resp = httpx.post(
            f"{self.base_url}/embeddings",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "input": text},
            timeout=30.0,
        )
        resp.raise_for_status()
        return resp.json()["data"][0]["embedding"]


def get_embedder():
    if config.EMBEDDER_TYPE == "openai" and config.LLM_API_KEY:
        return OpenAIEmbedder(config.LLM_API_KEY, config.LLM_BASE_URL, config.EMBEDDING_MODEL)
    return HashingEmbedder()


def cosine_similarity(a, b) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)
