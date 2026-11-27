"""Turn text into vectors (embeddings).

Two implementations behind one interface:
- OpenAIEmbedder calls the OpenAI embeddings API (AI_MODE=live).
- FakeEmbedder needs no key and no network (AI_MODE=fake, tests). It is deterministic, and
  texts that share words get similar vectors, so searches still behave sensibly.
"""

import hashlib
import math
import re
from collections.abc import Sequence
from typing import Protocol

from openai import OpenAI

from app.core.config import Settings

WORD = re.compile(r"[a-z0-9]+")

# Text longer than this is cut before embedding (the stored text stays complete).
# About 6,000 tokens, safely under the model's 8,192-token input limit.
MAX_EMBED_CHARS = 24_000

OPENAI_BATCH_SIZE = 100
OPENAI_TIMEOUT_SECONDS = 30.0
OPENAI_MAX_RETRIES = 3


class Embedder(Protocol):
    model_name: str
    dimensions: int

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class FakeEmbedder:
    """Hashes each word into a slot of the vector. No AI, no network."""

    model_name = "fake"

    def __init__(self, dimensions: int = 1536) -> None:
        self.dimensions = dimensions

    def embed_one(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        for word in WORD.findall(text.lower()):
            digest = hashlib.sha1(word.encode("utf-8"), usedforsecurity=False).digest()
            slot = int.from_bytes(digest[:4], "big") % self.dimensions
            vector[slot] += 1.0 if digest[4] % 2 == 0 else -1.0
        length = math.sqrt(sum(value * value for value in vector))
        if length == 0:
            return [1.0, *([0.0] * (self.dimensions - 1))]
        return [value / length for value in vector]

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [self.embed_one(text) for text in texts]


class OpenAIEmbedder:
    """Calls the OpenAI embeddings API in batches. The SDK retries temporary failures."""

    def __init__(self, api_key: str, model: str, dimensions: int) -> None:
        self.model_name = model
        self.dimensions = dimensions
        self._client = OpenAI(
            api_key=api_key,
            timeout=OPENAI_TIMEOUT_SECONDS,
            max_retries=OPENAI_MAX_RETRIES,
        )

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), OPENAI_BATCH_SIZE):
            batch = [
                text[:MAX_EMBED_CHARS]
                for text in texts[start : start + OPENAI_BATCH_SIZE]
            ]
            response = self._client.embeddings.create(
                model=self.model_name, input=batch
            )
            ordered = sorted(response.data, key=lambda item: item.index)
            vectors.extend(list(item.embedding) for item in ordered)
        if len(vectors) != len(texts) or any(
            len(v) != self.dimensions for v in vectors
        ):
            raise ValueError(
                "The embedding service returned an unexpected number or size of vectors."
            )
        return vectors


def make_embedder(settings: Settings) -> Embedder:
    if settings.ai_mode == "fake" or settings.openai_api_key is None:
        return FakeEmbedder(settings.embedding_dimensions)
    return OpenAIEmbedder(
        api_key=settings.openai_api_key.get_secret_value(),
        model=settings.embedding_model,
        dimensions=settings.embedding_dimensions,
    )
