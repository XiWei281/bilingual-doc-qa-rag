import math

import pytest
from google.genai import errors

from app.services import embedding
from app.services.gemini import LLMError


def test_batches_and_normalizes(fake_gemini):
    vectors = embedding.embed_documents([f"đoạn {i}" for i in range(250)])
    assert [len(c) for c in fake_gemini.embed_calls] == [100, 100, 50]
    assert len(vectors) == 250 and len(vectors[0]) == 768
    assert math.isclose(math.sqrt(sum(v * v for v in vectors[0])), 1.0)


def test_retries_on_429_then_gives_up(fake_gemini):
    fake_gemini.fail_with = errors.ClientError(429, {"error": {"message": "quota"}})
    with pytest.raises(LLMError):
        embedding.embed_query("câu hỏi")


def test_retry_recovers(fake_gemini, monkeypatch):
    calls = {"n": 0}
    real = fake_gemini.embed_content

    def flaky(**kwargs):
        calls["n"] += 1
        if calls["n"] < 3:
            raise errors.ServerError(503, {"error": {"message": "busy"}})
        return real(**kwargs)

    monkeypatch.setattr(fake_gemini, "embed_content", flaky)
    assert len(embedding.embed_query("q")) == 768
    assert calls["n"] == 3


def test_no_retry_on_400(fake_gemini, monkeypatch):
    calls = {"n": 0}

    def bad(**kwargs):
        calls["n"] += 1
        raise errors.ClientError(400, {"error": {"message": "bad"}})

    monkeypatch.setattr(fake_gemini, "embed_content", bad)
    with pytest.raises(LLMError):
        embedding.embed_query("q")
    assert calls["n"] == 1


def test_429_waits_for_google_retry_delay(fake_gemini, monkeypatch):
    from app.services import gemini

    waits: list[float] = []
    monkeypatch.setattr(gemini.time, "sleep", waits.append)
    calls = {"n": 0}
    real = fake_gemini.embed_content
    quota = {
        "error": {
            "code": 429,
            "message": "quota",
            "details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "55s"}],
        }
    }

    def limited(**kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise errors.ClientError(429, quota)
        return real(**kwargs)

    monkeypatch.setattr(fake_gemini, "embed_content", limited)
    assert len(embedding.embed_query("q")) == 768
    assert waits == [56.0]
