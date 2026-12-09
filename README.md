# bilingual-doc-qa-rag

Ask questions about your own documents in **Vietnamese or English** and get streaming answers with clickable citations to the exact source passage.

> **Status:** in development. The full specification lives in [`spec.md`](spec.md) (written in Vietnamese) and is the single source of truth for all implementation work. Done so far: project scaffold (Docker Compose, FastAPI, Next.js, database schema, health check, CI).

## Planned features

- Upload PDF, DOCX, XLSX, TXT and Markdown files
- OCR for scanned PDF pages and images containing text (via Gemini)
- Hybrid search: pgvector semantic search + PostgreSQL full-text search, fused with Reciprocal Rank Fusion
- Streaming answers (SSE) with `[n]` citations showing file, page or sheet, and the original passage
- Saved, reopenable conversations
- Answers in the language of the question, even across languages (ask in Vietnamese about an English document)
- Retrieval evaluation script measuring recall@K and MRR, vector-only vs hybrid

## Stack

| Layer | Choice |
|---|---|
| Frontend | Next.js + TypeScript |
| Backend | FastAPI (Python) |
| Database | PostgreSQL + pgvector |
| LLM, embeddings, OCR | Google Gemini API |
| Runtime | Docker Compose |

## Run it

```bash
cp .env.example .env      # fill in GEMINI_API_KEY
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend API docs: http://localhost:8000/docs
- Health check: http://localhost:8000/api/health

Database migrations run automatically when the backend starts.

To share a temporary public demo link for free (Cloudflare quick tunnel, protected by `ACCESS_KEY`), see [docs/deploy.md](docs/deploy.md) (Vietnamese).

## Develop

Backend (needs a local PostgreSQL with pgvector, e.g. `docker compose up db`):

```bash
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
createdb -h localhost -U rag rag_test   # once; tests use this database
ruff check . && ruff format --check . && pytest
```

Tests mock Gemini, so they never need a real API key.

Frontend:

```bash
cd frontend
npm ci
npm run lint && npm run typecheck && npm run build
```

## Retrieval evaluation

Measures how well search finds the right passage, without calling the answer model.

1. Put your documents in `backend/eval/docs/`.
2. Write `backend/eval/questions.json` (format: `backend/eval/questions.example.json`; at least 20 questions, Vietnamese and English, including some with no answer: `"expected": []`).
3. Run both modes:

```bash
docker compose run --rm backend python -m eval.run_eval --mode vector
docker compose run --rm backend python -m eval.run_eval --mode hybrid
```

Documents are embedded once into a separate `rag_eval` database (`--reingest` to redo). Results are saved to `backend/eval/results/`. The docs, questions and results are gitignored and never committed.

## How this project is built

Spec-driven development: every change starts from `spec.md`. Each pull request references the requirement IDs (`FR-…`, `AC-…`) it implements; changing behavior means changing the spec first in its own PR.
