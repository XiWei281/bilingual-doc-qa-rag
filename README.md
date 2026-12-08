# bilingual-doc-qa-rag

Ask questions about your own documents in **Vietnamese or English** and get streaming answers with clickable citations to the exact source passage.

> **Status:** specification stage. The full specification lives in [`spec.md`](spec.md) (written in Vietnamese) and is the single source of truth for all implementation work. No application code yet.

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

## How this project is built

Spec-driven development: every change starts from `spec.md`. Each pull request references the requirement IDs (`FR-…`, `AC-…`) it implements; changing behavior means changing the spec first in its own PR.
