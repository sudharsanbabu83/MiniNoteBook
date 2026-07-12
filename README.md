# MiniNoteBook

A NotebookLM-style source-grounded AI research assistant. Upload documents, chat with citations, and explore your sources.

**Tagline:** Your AI research partner, grounded in your sources.

## Features (Phase 1)

- No sign-in required (dev mode — single local user auto-created)
- Notebook CRUD with duplicate support
- Source upload: PDF, DOCX, URL, text, markdown
- Async ingestion with chunking and OpenAI embeddings
- Hybrid RAG chat with streaming responses
- Inline citations with click-to-source highlighting
- Per-source enable/disable toggle
- Multi-thread conversations with persistence
- Suggested starter questions
- NotebookLM-inspired 3-panel workspace UI

## Stack

| Layer | Technology |
|-------|------------|
| Frontend | Next.js 14, TypeScript, Tailwind, TanStack Query |
| Backend | Python FastAPI |
| Database | PostgreSQL 16 + pgvector |
| Queue | Redis |
| Storage | MinIO (S3-compatible) |
| AI | OpenAI GPT-4o + text-embedding-3-small |

## Quick start

### Prerequisites

- Docker & Docker Compose
- OpenAI API key
- (Optional) Google OAuth credentials for Google sign-in

### Setup

1. Clone and configure environment:

```bash
cp .env.example .env
# Edit .env and set OPENAI_API_KEY
```

2. Start all services:

```bash
docker compose up --build
```

3. Run database migrations:

```bash
docker compose exec backend alembic upgrade head
```

4. Open the app:

- App: http://localhost:3000 (goes straight to dashboard)
- Backend API: http://localhost:8000
- MinIO Console: http://localhost:9001 (minioadmin / minioadmin)

### Local development (without Docker)

**Backend:**

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
# Start Postgres, Redis, MinIO separately
alembic upgrade head
uvicorn app.main:app --reload
python -m app.workers.ingestion_worker  # separate terminal
```

**Frontend:**

```bash
cd frontend
npm install
npm run dev
```

## Seed demo data

```bash
docker compose exec backend python scripts/seed.py
```

## Privacy

User uploads and chat data are **not** used to train AI models. Data is scoped per user and deleted when sources/notebooks are removed.

## API overview

- `GET/POST/PATCH/DELETE /api/notebooks` — Notebook CRUD
- `POST /api/notebooks/{id}/sources/upload` — File upload
- `POST /api/notebooks/{id}/chat` — SSE streaming chat
- `GET /api/notebooks/{id}/suggested-questions` — Starter questions

## Phase 2 (planned)

Studio artifacts (Audio Overview, Study Guide, Flashcards, Slide Deck, etc.), Deep Research agent, sharing, and export.
