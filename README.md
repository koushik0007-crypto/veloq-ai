# Veloq AI

Veloq AI is a multi-agent personal intelligence system built as a premium AI operating system.

## Stack

- Frontend: Next.js 15, React 19, TypeScript, Tailwind CSS, shadcn/ui
- Backend: FastAPI
- Database: Supabase PostgreSQL with pgvector
- Auth: Google OAuth
- AI: OpenAI GPT-5 via provider abstraction
- State: Zustand
- Deploy: Vercel + Railway

## Project structure

- `apps/web` contains the Next.js application.
- `apps/api` contains the FastAPI backend.
- `packages/shared` contains shared types used by both apps.

## Development

1. Install dependencies.
2. Copy `.env.example` to `.env` and fill in values.
3. Run the frontend and backend in parallel.

### Frontend

```bash
pnpm install
pnpm dev:web
```

### Backend

```bash
cd apps/api
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

## Environment variables

See `.env.example` for the full list.

## Notes

Business logic, UI surfaces, and agent workflows are intentionally deferred to later milestones.
