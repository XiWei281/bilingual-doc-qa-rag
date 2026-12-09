"""Retrieval evaluation (spec 9.7).

    docker compose run --rm backend python -m eval.run_eval [--mode vector|hybrid] [--reingest]

Loads eval/docs/ into a separate database (rag_eval) through the app's own pipeline,
runs every question in eval/questions.json through retrieval only (no answer LLM),
and prints recall@K, MRR, not-found accuracy and the missed questions.
"""

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
DOCS_DIR = EVAL_DIR / "docs"
QUESTIONS = EVAL_DIR / "questions.json"
RESULTS_DIR = EVAL_DIR / "results"
EVAL_DB = "rag_eval"


def hit_rank(sources: list[dict], expected: list[dict]) -> int | None:
    """1-based rank of the first source matching an expected location, else None.
    For a question with no answer (expected == []), rank 1 means "correctly not found"."""
    if not expected:
        return 1 if not sources else None
    for rank, source in enumerate(sources, start=1):
        for exp in expected:
            if source["filename"] != exp["filename"]:
                continue
            if "page" in exp and source["page"] != exp["page"]:
                continue
            if "sheet" in exp and source["sheet"] != exp["sheet"]:
                continue
            return rank
    return None


def summarize(results: list[dict]) -> dict:
    answerable = [r for r in results if r["expected"]]
    unanswerable = [r for r in results if not r["expected"]]
    hits = [r for r in answerable if r["rank"] is not None]
    return {
        "questions": len(results),
        "recall_at_k": len(hits) / len(answerable) if answerable else None,
        "mrr": sum(1 / r["rank"] for r in hits) / len(answerable) if answerable else None,
        "not_found_accuracy": (
            sum(r["rank"] is not None for r in unanswerable) / len(unanswerable)
            if unanswerable
            else None
        ),
        "misses": [r["id"] for r in results if r["rank"] is None],
    }


def _use_eval_database() -> str:
    """Point the app at rag_eval (created if missing) before any app module is imported."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url

    url = make_url(os.environ.get("DATABASE_URL", "postgresql+psycopg://rag:rag@db:5432/rag"))
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        if not conn.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": EVAL_DB}):
            conn.execute(text(f'CREATE DATABASE "{EVAL_DB}"'))
    admin.dispose()
    eval_url = url.set(database=EVAL_DB).render_as_string(hide_password=False)
    os.environ["DATABASE_URL"] = eval_url
    os.environ["UPLOAD_DIR"] = "/tmp/rag-eval-uploads"
    return eval_url


def _migrate(url: str) -> None:
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(EVAL_DIR.parent / "alembic.ini"))
    cfg.set_main_option("script_location", str(EVAL_DIR.parent / "alembic"))
    cfg.attributes["database_url"] = url
    command.upgrade(cfg, "head")


def _ingest(reingest: bool) -> list[str]:
    """Load eval/docs; returns the names of files that did not end up ready."""
    from pathlib import PurePath

    from sqlalchemy import delete, select

    from app.db.models import Document
    from app.db.session import SessionLocal
    from app.services import storage
    from app.services.ingestion import process_document
    from app.services.parsing import SUPPORTED_TYPES

    files = sorted(p for p in DOCS_DIR.iterdir() if p.is_file())
    failed: list[str] = []
    with SessionLocal() as db:
        if reingest:
            db.execute(delete(Document))
            db.commit()
        for path in files:
            file_type = PurePath(path.name).suffix.lower().lstrip(".")
            if file_type not in SUPPORTED_TYPES:
                print(f"  skip {path.name}: unsupported type")
                continue
            data = path.read_bytes()
            sha = hashlib.sha256(data).hexdigest()
            existing = db.scalar(select(Document).where(Document.sha256 == sha))
            if existing and existing.status == "ready":
                continue  # embeddings cost money: reuse them unless --reingest
            if existing:
                db.delete(existing)
                db.commit()
            doc = Document(
                filename=path.name,
                file_type=file_type,
                size_bytes=len(data),
                sha256=sha,
                storage_path=storage.save(f"{sha}.{file_type}", data),
                status="processing",
            )
            db.add(doc)
            db.commit()
            print(f"  ingest {path.name} …", end=" ", flush=True)
            process_document(doc.id)
            db.refresh(doc)
            print(doc.status, doc.error or doc.warning or f"{doc.chunk_count} chunks")
            if doc.status != "ready":
                failed.append(path.name)
    return failed


def _run(questions: list[dict], mode: str) -> list[dict]:
    from app.db.session import SessionLocal
    from app.services import embedding, retrieval

    results = []
    with SessionLocal() as db:
        for q in questions:
            sources = [
                s.citation()
                for s in retrieval.retrieve(
                    db, q["question"], embedding.embed_query(q["question"]), mode
                )
            ]
            results.append(
                {
                    "id": q["id"],
                    "lang": q.get("lang"),
                    "expected": q["expected"],
                    "rank": hit_rank(sources, q["expected"]),
                    "retrieved": [
                        {k: s[k] for k in ("filename", "page", "sheet", "score")} for s in sources
                    ],
                }
            )
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--mode", choices=["vector", "hybrid"], default="hybrid")
    parser.add_argument("--reingest", action="store_true", help="re-embed every document")
    args = parser.parse_args()

    if not QUESTIONS.exists() or not DOCS_DIR.is_dir():
        sys.exit(f"Missing {QUESTIONS} or {DOCS_DIR}/ (see eval/questions.example.json).")
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))

    url = _use_eval_database()
    _migrate(url)
    print(f"Loading documents from {DOCS_DIR} into {EVAL_DB}")
    failed = _ingest(args.reingest)
    if failed:
        # Scores without these documents would be misleading; rerun later (ready ones are reused).
        sys.exit(f"Not ready: {', '.join(failed)}. Fix or remove them, then run again.")

    from app.config import get_settings

    results = _run(questions, args.mode)
    summary = summarize(results)
    k = get_settings().top_k

    def pct(x):
        return "n/a" if x is None else f"{x:.1%}"

    print(f"\nMode: {args.mode}   questions: {summary['questions']}")
    print(f"recall@{k}: {pct(summary['recall_at_k'])}")
    print(f"MRR:        {'n/a' if summary['mrr'] is None else f'{summary["mrr"]:.3f}'}")
    print(f"not found:  {pct(summary['not_found_accuracy'])}")
    print(f"misses:     {', '.join(summary['misses']) or 'none'}")

    RESULTS_DIR.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    out = RESULTS_DIR / f"{stamp}_{args.mode}.json"
    out.write_text(
        json.dumps(
            {"mode": args.mode, "top_k": k, "summary": summary, "results": results},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
