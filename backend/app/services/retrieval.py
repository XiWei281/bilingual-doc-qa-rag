"""Hybrid retrieval: pgvector + Postgres full-text, fused with RRF, in one SQL query (spec 9.4)."""

import re
import uuid
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings

RRF_K = 60
_CODE = re.compile(r"\S*\d\S*")  # tokens with a digit: codes, numbers, dates
Mode = Literal["vector", "hybrid"]

_SQL = text("""
WITH ready AS (
    SELECT c.id, c.embedding, c.content_tsv
    FROM chunks c JOIN documents d ON d.id = c.document_id
    WHERE d.status = 'ready'
),
vec AS (
    SELECT id,
           1 - (embedding <=> CAST(:qvec AS vector)) AS similarity,
           row_number() OVER (ORDER BY embedding <=> CAST(:qvec AS vector)) AS rank
    FROM ready
    ORDER BY embedding <=> CAST(:qvec AS vector)
    LIMIT :candidates
),
kw AS (
    -- Keyword search only on the question's codes/numbers (tokens with a digit), OR-ed.
    -- Matching all words let common ones ("how", "is", "bao") flood the list from big
    -- documents and push the right vector hits out of top_k (found in the real-key test).
    SELECT id,
           row_number() OVER (ORDER BY ts_rank_cd(content_tsv, query) DESC) AS rank
    FROM ready,
         CAST(replace(CAST(websearch_to_tsquery('simple', :codes) AS text), ' & ', ' | ')
              AS tsquery) AS query
    WHERE :hybrid AND :codes <> '' AND content_tsv @@ query
    ORDER BY ts_rank_cd(content_tsv, query) DESC
    LIMIT :candidates
),
fused AS (
    SELECT COALESCE(vec.id, kw.id) AS id,
           COALESCE(1.0 / (:rrf_k + vec.rank), 0) + COALESCE(1.0 / (:rrf_k + kw.rank), 0) AS score
    FROM vec FULL OUTER JOIN kw ON vec.id = kw.id
)
SELECT c.id, c.document_id, d.filename, c.chunk_index, c.content, c.page, c.sheet, c.ocr,
       f.score,
       1 - (c.embedding <=> CAST(:qvec AS vector)) AS vector_similarity,
       (SELECT max(similarity) FROM vec) AS best_similarity,
       (SELECT count(*) FROM ready
        WHERE :hybrid AND :codes <> ''
          AND content_tsv @@ websearch_to_tsquery('simple', :codes)) AS code_hits
FROM fused f
JOIN chunks c ON c.id = f.id
JOIN documents d ON d.id = c.document_id
ORDER BY f.score DESC, vector_similarity DESC
LIMIT :top_k
""")


@dataclass
class Source:
    n: int
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    filename: str
    page: int | None
    sheet: str | None
    ocr: bool
    content: str
    score: float
    vector_similarity: float

    def citation(self) -> dict:
        """The stored/sent form (spec 7, `citations` JSONB)."""
        return {
            "n": self.n,
            "document_id": str(self.document_id),
            "filename": self.filename,
            "page": self.page,
            "sheet": self.sheet,
            "ocr": self.ocr,
            "snippet": self.content,
            "score": round(self.score, 6),
            "vector_similarity": round(self.vector_similarity, 4),
        }


def has_ready_documents(db: Session) -> bool:
    return bool(db.scalar(text("SELECT EXISTS (SELECT 1 FROM documents WHERE status = 'ready')")))


def retrieve(
    db: Session, question: str, query_vector: list[float], mode: Mode = "hybrid"
) -> list[Source]:
    """Top-K chunks for the question, or [] when nothing is relevant (FR-CHAT-7)."""
    settings = get_settings()
    rows = db.execute(
        _SQL,
        {
            "qvec": "[" + ",".join(f"{v:.7f}" for v in query_vector) + "]",
            "codes": " ".join(_CODE.findall(question)),
            "hybrid": mode == "hybrid",
            "candidates": settings.candidates,
            "top_k": settings.top_k,
            "rrf_k": RRF_K,
        },
    ).all()
    if not rows:
        return []
    # Not found (FR-CHAT-7): no chunk is semantically close and no code/number
    # from the question appears verbatim. Common words always match, so they don't count.
    if (rows[0].best_similarity or 0.0) < settings.min_score and rows[0].code_hits == 0:
        return []
    return [
        Source(
            n=i,
            chunk_id=r.id,
            document_id=r.document_id,
            filename=r.filename,
            page=r.page,
            sheet=r.sheet,
            ocr=r.ocr,
            content=r.content,
            score=float(r.score),
            vector_similarity=float(r.vector_similarity),
        )
        for i, r in enumerate(rows, start=1)
    ]
