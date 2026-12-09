import pytest

from app.config import get_settings


def test_missing_gemini_key_stops_startup(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    try:
        with pytest.raises(SystemExit) as exc:
            get_settings()
        assert "GEMINI_API_KEY" in str(exc.value)
    finally:
        get_settings.cache_clear()


def test_defaults_match_spec():
    s = get_settings()
    assert (s.chunk_size, s.chunk_overlap, s.top_k, s.candidates) == (1000, 150, 6, 20)
    assert s.embedding_dim == 768
    assert s.max_upload_mb == 20
