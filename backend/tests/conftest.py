"""Test setup. Tests need PostgreSQL + pgvector but never a real Gemini key (NFR-6)."""

import os
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("GEMINI_API_KEY", "test-key")
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://rag:rag@localhost:5432/rag_test")

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    """Run the real migrations once, so tests cover them too."""
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.attributes["configure_logger"] = False
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield


@pytest.fixture
def client():
    from app.main import app

    with TestClient(app) as c:
        yield c


class FakeModels:
    """Stands in for `genai.Client().models`; records calls, never hits the network."""

    def __init__(self):
        self.ocr_text = "Văn bản OCR từ Gemini"
        self.embed_calls: list[list[str]] = []
        self.generate_calls = 0
        self.fail_with: Exception | None = None
        self.chat_calls: list[dict] = []
        self.answer_pieces = ["Hợp đồng ", "có hiệu lực ", "12 tháng [1]."]
        self.fail_after: int | None = None

    def embed_content(self, model, contents, config):
        if self.fail_with:
            raise self.fail_with
        self.embed_calls.append(list(contents))
        dim = config.output_dimensionality
        return SimpleNamespace(
            embeddings=[SimpleNamespace(values=fake_vector(text, dim)) for text in contents]
        )

    async def generate_content_stream(self, model, contents, config):
        """Async API: `await` returns an async iterator of chunks."""
        self.chat_calls.append({"contents": contents, "config": config})
        if self.fail_with:
            raise self.fail_with
        pieces = list(self.answer_pieces)
        fail_after = self.fail_after

        async def chunks():
            for i, piece in enumerate(pieces):
                if fail_after is not None and i == fail_after:
                    raise RuntimeError("stream broke")
                yield SimpleNamespace(text=piece)

        return chunks()

    def generate_content(self, model, contents):
        self.generate_calls += 1
        if self.fail_with:
            raise self.fail_with
        return SimpleNamespace(text=self.ocr_text)


def fake_vector(text: str, dim: int = 768) -> list[float]:
    """Deterministic, non-normalized vector so tests can check L2 normalization."""
    seed = sum(ord(c) for c in text) or 1
    return [((seed * (i + 1)) % 97) + 1.0 for i in range(dim)]


@pytest.fixture(autouse=True)
def fake_gemini(monkeypatch):
    from app.services import gemini

    models = FakeModels()
    client = SimpleNamespace(models=models, aio=SimpleNamespace(models=models))
    monkeypatch.setattr(gemini.time, "sleep", lambda _s: None)
    for module in ("gemini", "embedding", "ocr", "chat"):
        monkeypatch.setattr(f"app.services.{module}.get_client", lambda: client)
    return models


@pytest.fixture(autouse=True)
def settings(tmp_path, monkeypatch):
    from app.config import get_settings

    s = get_settings()
    monkeypatch.setattr(s, "upload_dir", str(tmp_path / "uploads"))
    return s


@pytest.fixture
def db():
    from app.db.session import SessionLocal

    with SessionLocal() as session:
        yield session


@pytest.fixture(autouse=True)
def clean_tables():
    yield
    from sqlalchemy import text

    from app.db.session import engine

    with engine.begin() as conn:
        conn.execute(text("TRUNCATE documents, chunks, conversations, messages CASCADE"))
