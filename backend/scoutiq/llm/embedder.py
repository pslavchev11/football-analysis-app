"""Text embeddings for playbook retrieval, in-process.

Not a second ``llama-server``: its ``--embeddings`` mode cannot serve chat as well, so the
embedder runs here with fastembed (ONNX on the CPU). The model is about 67 MB and is downloaded
once, on first use, into ``models/fastembed``; after that it works offline.
"""

import hashlib
import math
import re
from typing import Protocol

from .. import config

FASTEMBED_MODEL = "BAAI/bge-small-en-v1.5"


class Embedder(Protocol):
    name: str
    dim: int

    def embed_passages(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class FastEmbedEmbedder:
    name = FASTEMBED_MODEL
    dim = 384

    def __init__(self) -> None:
        self._model = None

    def _load(self):
        if self._model is None:  # lazily: importing onnxruntime and reading the model takes seconds
            from fastembed import TextEmbedding

            cache = config.MODELS_DIR / "fastembed"
            cache.mkdir(parents=True, exist_ok=True)
            self._model = TextEmbedding(self.name, cache_dir=str(cache))
        return self._model

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        return [v.tolist() for v in self._load().passage_embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        # query_embed applies the model's query prefix; embedding a query as a passage ranks worse
        return next(iter(self._load().query_embed(text))).tolist()


class HashEmbedder:
    """Deterministic bag-of-words vectors for tests: no download, no model, same on every machine."""

    name = "hash-32"
    dim = 32

    def _embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for token in re.findall(r"[a-z]+", text.lower()):
            digest = hashlib.md5(token.encode(), usedforsecurity=False).digest()
            vec[digest[0] % self.dim] += 1.0 if digest[1] % 2 else -1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


_current: Embedder | None = None


def use(embedder: Embedder | None) -> None:
    """Replace the embedder for the whole process (tests); ``None`` restores the default."""
    global _current
    _current = embedder


def get_embedder() -> Embedder:
    global _current
    if _current is None:
        _current = FastEmbedEmbedder()
    return _current
