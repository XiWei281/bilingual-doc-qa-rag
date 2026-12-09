"""Gemini embeddings (spec 9.3)."""

import math

from google.genai import types

from app.config import get_settings
from app.services.gemini import get_client, with_retry

BATCH_SIZE = 100


def _normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vector)) or 1.0
    return [v / norm for v in vector]


def _embed(texts: list[str], task_type: str) -> list[list[float]]:
    settings = get_settings()
    config = types.EmbedContentConfig(
        task_type=task_type, output_dimensionality=settings.embedding_dim
    )
    response = with_retry(
        lambda: get_client().models.embed_content(
            model=settings.embedding_model, contents=texts, config=config
        )
    )
    return [_normalize(list(e.values)) for e in response.embeddings]


def embed_documents(texts: list[str]) -> list[list[float]]:
    vectors: list[list[float]] = []
    for start in range(0, len(texts), BATCH_SIZE):
        vectors.extend(_embed(texts[start : start + BATCH_SIZE], "RETRIEVAL_DOCUMENT"))
    return vectors


def embed_query(text: str) -> list[float]:
    return _embed([text], "RETRIEVAL_QUERY")[0]
