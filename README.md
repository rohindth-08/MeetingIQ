# MeetingIQ 2.0 — AI Meeting Intelligence

MeetingIQ turns meeting recordings into searchable, speaker-aware meeting knowledge. The 2.0 application uses a Next.js web interface, a FastAPI backend, and Redis/RQ background processing, with a direct-processing fallback for local development. Its AI pipeline supports local Faster-Whisper transcription and Gemini-powered analysis and retrieval.

The repository contains the MeetingIQ 2.0 application. The active code is organized into `frontend/` and `backend/`; the retired Streamlit application has been removed.

## What's new in MeetingIQ 2.0?

The table below summarizes the transition from the original MeetingIQ 1.0 prototype to the current 2.0 architecture.

| Feature | Before (1.0) | After (2.0) |
| --- | --- | --- |
| Interface | Streamlit | Next.js 15 |
| Backend | Legacy Python services | FastAPI |
| Database | Legacy setup | PostgreSQL / SQLite |
| Background processing | Legacy pipeline | Redis + RQ, with a development fallback |
| Transcription | Whisper pipeline | Local Faster-Whisper by default; provider options are configurable |
| Speaker identification | Basic diarization pipeline | Optional Pyannote integration |
| Meeting insights | Basic extraction | Structured summaries, decisions, and action items |
| Search | Limited | Cross-meeting RAG with evidence and timestamp citations |
| Frontend | Python-based UI | React + TypeScript |
| Deployment | Local application | Docker Compose stack |

Additional 2.0 improvements include **5 GiB streaming uploads**, upload progress and cancellation, failed-processing retry, chunk-based audio processing, Gemini-powered analysis and embeddings, and a refreshed responsive dashboard.

## Features

- Upload meeting audio up to 5 GiB using streamed-to-disk multipart handling, with progress tracking and cancellation.\n- Retry failed meeting processing.
- Transcribe recordings locally with Faster-Whisper by default, with an optional OpenAI provider.
- Optionally identify speakers with Pyannote Audio and align speaker turns to transcript timestamps.
- Generate structured meeting summaries, notes, decisions, action items, and open questions.
- Browse meeting details and speaker-labelled transcript segments.
- Ask natural-language questions across indexed meetings with evidence snippets and timestamp links.
- Generate embeddings and RAG answers with the configured Gemini provider, with an optional OpenAI fallback.\n- Persist meeting records in PostgreSQL (Docker) or SQLite (local backend development).

## Architecture

| Component | Technology | Responsibility |
| --- | --- | --- |
| Web application | Next.js 15, React 19, TypeScript | Dashboard, uploads, meeting details, cross-meeting search |
| API | FastAPI, Pydantic | Upload, meeting, transcript, analysis, and search endpoints |
| Background jobs | Redis, RQ (with local development fallback) | Transcription, diarization, analysis, and transcript indexing |
| Database | PostgreSQL 16 / SQLite | Meeting records and transcript chunks |
| Transcription | Faster-Whisper (local by default), optional OpenAI provider | Chunked, timestamped transcript |
| Speaker diarization | Pyannote Audio 3.3 | Speaker-turn detection (requires Hugging Face access) |
| Retrieval | Gemini embeddings (configurable) + cosine similarity | Cross-meeting evidence retrieval |
| Containers | Docker Compose | Local development services |

### Repository layout

```text
MeetingIQ/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # FastAPI routes
│   │   ├── core/            # Settings and queue configuration
│   │   ├── models/          # SQLAlchemy models
│   │   ├── services/        # Diarization and RAG services
│   │   └── workers/         # RQ background tasks
│   ├── migrations/          # Alembic migrations
│   ├── tests/               # Backend tests
│   ├── .env.example         # Backend-local environment template
│   ├── Dockerfile           # Lightweight API image
│   └── Worker.Dockerfile    # AI worker image
├── frontend/
│   ├── app/                 # Next.js App Router pages
│   └── .env.example         # Frontend environment template
├── docs/                    # Architecture and project notes
├── docker-compose.yml
└── README.md
```

## Requirements

For the recommended Docker setup:

- Docker Desktop with Docker Compose v2.
- A Gemini API key for the default Gemini analysis and embedding provider. OpenAI credentials are optional when using the OpenAI fallback.
- Optional: a Hugging Face read token with access to the gated Pyannote model.

For running services without Docker, install Python 3.12+, Node.js 22+, npm, and FFmpeg.

## Quick start — Docker (recommended)

Run these commands from the repository root.

### 1. Configure environment

Create a root-level `.env` file from the committed template:

**Windows PowerShell**
```powershell
Copy-Item .env.example .env
notepad .env
```

**macOS / Linux**
```bash
cp .env.example .env
```

Set your credentials in the root `.env` file:

```env
OPENAI_API_KEY=your_new_openai_api_key
HUGGINGFACE_TOKEN=your_huggingface_read_token
```

The Hugging Face token is optional. Without it, the worker skips real speaker diarization and the transcript uses unknown speaker labels. Never commit `.env`, paste API keys into issues, or add secrets to source code.

Docker Compose reads the root `.env` file for variable substitution and passes the required values to the API and worker containers. A `backend/.env` file is used only when running the backend directly outside Docker.

### 2. Build and start the stack

```bash
docker compose up --build -d
```

Check container status and follow application logs:

```bash
docker compose ps
docker compose logs -f api worker web
```

### 3. Open the application

- Web dashboard: http://localhost:3000
- API health: http://localhost:8000/api/v1/health
- Interactive API docs: http://localhost:8000/docs

Stop the services:

```bash
docker compose down
```

To also delete the PostgreSQL and uploaded-recording volumes, use `docker compose down -v`. **This permanently deletes local development data.**

## Run services without Docker

### Backend API

**Windows PowerShell**
```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

**macOS / Linux**
```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
cp .env.example .env
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Set `GEMINI_API_KEY` in `backend/.env` for the default Gemini provider. Set `OPENAI_API_KEY` only when using the optional OpenAI fallback. For local SQLite development, keep the example `DATABASE_URL`. To run the background worker locally, start Redis separately and run:

```bash
rq worker meetingiq --url redis://localhost:6379/0
```

The API and worker need the provider credentials used by the selected pipeline. With the default configuration, provide `GEMINI_API_KEY`; `OPENAI_API_KEY` is needed only when selecting an OpenAI provider. `HUGGINGFACE_TOKEN` is optional and is used for Pyannote diarization. For Pyannote, install the optional AI dependencies with `pip install -r requirements-ai.txt` and configure `HUGGINGFACE_TOKEN`.

### Frontend

In a second terminal:

```bash
cd frontend
npm install
```

Create the local frontend environment file from `frontend/.env.example` (PowerShell: `Copy-Item .env.example .env.local`; macOS/Linux: `cp .env.example .env.local`), then run:

```bash
npm run dev
```

Open http://localhost:3000. The API base URL defaults to `http://localhost:8000/api/v1`.

## API endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/v1/health` | API health check |
| POST | `/api/v1/meetings/upload` | Upload a recording and enqueue processing |
| GET | `/api/v1/meetings` | List meetings |
| GET | `/api/v1/meetings/{meeting_id}` | Read meeting status and metadata |
| POST | `/api/v1/meetings/{meeting_id}/retry` | Retry processing for a failed or unscheduled meeting |
| GET | `/api/v1/meetings/{meeting_id}/transcript` | Read transcript segments |
| GET | `/api/v1/meetings/{meeting_id}/analysis` | Read structured meeting insights |
| POST | `/api/v1/search/ask` | Ask a question across indexed meetings |

## AI configuration

| Variable | Default | Description |
| --- | --- | --- |
| `OPENAI_API_KEY` | unset | Required for transcription, analysis, embeddings, and RAG answers |
| `HUGGINGFACE_TOKEN` | unset | Optional read token for the gated Pyannote model |
| `TRANSCRIPTION_MODEL` | `whisper-1` | OpenAI audio transcription model |
| `ANALYSIS_MODEL` | `gpt-4o-mini` | Model used for structured meeting analysis and answers |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model for transcript chunks and search questions |
| `MAX_UPLOAD_BYTES` | `5368709120` | Maximum upload size (5 GiB / 5,368,709,120 bytes) |
| `DATABASE_URL` | SQLite locally | SQLAlchemy database connection |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection for RQ |

Accept the access conditions for `pyannote/speaker-diarization-3.1` on Hugging Face before using the gated model. If Pyannote is not configured or fails, the meeting can still process with unknown speaker labels and an explicit diarization status; the application must not invent speaker identities.

## Cross-meeting RAG

After a meeting is successfully processed, the worker chunks its transcript, retains speaker and timestamp metadata, generates embeddings, and stores them in `transcript_chunks`. The search endpoint embeds the question, retrieves relevant transcript passages, and asks the configured chat model to answer using the retrieved evidence. Responses include meeting and timestamp citation metadata, which the dashboard links back to the transcript.

Meetings completed before the transcript index was introduced need to be reprocessed to become searchable.

**Current retrieval limitation:** embeddings are stored as JSON and cosine similarity is calculated in application memory. This is a functional small-library baseline, not a high-scale vector search deployment. pgvector, lexical/hybrid retrieval, pagination, authentication, and workspace-level access control remain future hardening work.

## Development and tests

Run backend tests and migrations:

```bash
pip install -r backend/requirements-dev.txt
PYTHONPATH=backend pytest backend/tests -q
cd backend
PYTHONPATH=. alembic upgrade head
```

Run frontend checks:

```bash
cd frontend
npm install
npm run lint
npm run typecheck
npm run build
```

GitHub Actions runs backend tests, Alembic migration checks, frontend lint, TypeScript checks, and a production build on pushes and pull requests.

## Project status

The MeetingIQ 2.0 implementation is merged into the default `main` branch. The repository now uses the Next.js frontend and FastAPI backend as its active application.

Implemented in the current `main` branch:
- FastAPI meeting upload, list, detail, transcript, analysis, and search APIs.
- SQLAlchemy persistence and Alembic migrations.
- Redis/RQ background processing with local Faster-Whisper transcription and Gemini-powered structured analysis.
- Optional Pyannote speaker diarization integration.
- Next.js dashboard, meeting detail interface, 5 GiB streaming uploads, and cross-meeting RAG search with timestamp citations.
- Backend tests and GitHub Actions checks.

Still requiring real-environment validation:
- Complete a full 5 GiB end-to-end upload test in the target deployment environment and process representative audio recordings.
- Confirm Pyannote speaker quality with an authorized Hugging Face token.
- Validate cross-meeting answers and citation navigation against multiple real meetings.
- Add production-grade vector indexing, authentication, authorization, and deployment configuration.

See [the architecture and delivery plan](docs/MEETINGIQ_2_0_ARCHITECTURE.md) for design decisions and remaining milestones.
