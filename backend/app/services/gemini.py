"""Shared Gemini client and retry policy (spec 9.1.1, 9.3)."""

import time
from collections.abc import Callable
from functools import lru_cache

from google import genai
from google.genai import errors

from app.config import get_settings

MAX_ATTEMPTS = 3


class LLMError(Exception):
    """Gemini failed for good (after retries) or returned something unusable."""


@lru_cache
def get_client() -> genai.Client:
    return genai.Client(api_key=get_settings().gemini_api_key)


def _retryable(exc: Exception) -> bool:
    return isinstance(exc, errors.APIError) and (exc.code == 429 or exc.code >= 500)


def with_retry[T](call: Callable[[], T]) -> T:
    """Run `call`, retrying up to 3 attempts in total on 429/5xx with backoff."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return call()
        except Exception as exc:
            if attempt == MAX_ATTEMPTS or not _retryable(exc):
                raise LLMError(str(exc)) from exc
            time.sleep(2 ** (attempt - 1))
    raise AssertionError("unreachable")
