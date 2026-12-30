# MeetingIQ 2.0 — Architecture and Delivery Plan

## Product overview

MeetingIQ turns meeting recordings into structured, searchable meeting knowledge. Version 2.0 replaces the original Streamlit prototype with a Next.js 15 / React 19 / TypeScript frontend, FastAPI backend, persistent database, background processing, local speech transcription, Gemini-powered analysis, and cross-meeting retrieval.

## 1.0 to 2.0 comparison

| Feature | Before (1.0) | After (2.0) |
| --- | --- | --- |
| Interface | Streamlit | Next.js 15 |
| Backend | Legacy Python services | FastAPI |
| Database | Legacy setup | PostgreSQL / SQLite |
| Background processing | Legacy pipeline | Redis + RQ, plus development fallback |
| Transcription | Whisper pipeline | Local Faster-Whisper by default; optional OpenAI provider |
| Speaker identification | Basic diarization pipeline | Optional Pyannote integration |
| Meeting insights | Basic extraction | Structured summaries, decisions, action items, and open questions |
| Search | Limited | Cross-meeting RAG with evidence and timestamp citations |
| Frontend | Python-based UI | React + TypeScript |
| Deployment | Local application | Docker Compose stack |

Additional 2.0 capabilities: 5 GiB streaming uploads, upload progress and cancellation, failed-processing retry, chunked audio normalization/transcription, Gemini analysis and embeddings, responsive meeting dashboard and transcript detail views.

## Current architecture

- **Web:** Next.js App Router, React, TypeScript in `frontend/`.
- **API:** FastAPI and Pydantic in `backend/app/api/v1/`.
- **Persistence:** SQLAlchemy; PostgreSQL in Docker Compose and SQLite for local backend development; Alembic migrations.
- **Jobs:** Redis + RQ. In development, a direct FastAPI BackgroundTasks fallback is available when configured and Redis is unavailable.
- **Transcription:** Faster-Whisper by default, with FFmpeg normalization and configurable chunking; optional OpenAI provider.
- **Diarization:** Optional Pyannote Audio integration. Speaker labels stay Unknown when diarization is unavailable; the system does not fabricate identities.
- **Analysis:** Gemini Interactions API with schema-validated structured summaries, notes, decisions, action items, and questions; optional OpenAI fallback.
- **Retrieval:** Configurable Gemini/OpenAI embeddings, transcript chunking, JSON-stored vectors, in-process cosine ranking, evidence-grounded answers, and timestamp citations.
- **Uploads:** Multipart parsing from the request stream directly to a temporary disk file, 1 MiB buffered writes, size/type checks, cleanup on abort, then atomic rename. Configured default maximum is 5 GiB.
- **Containers:** Docker Compose starts API, worker, web, PostgreSQL, and Redis. GitHub Actions tests backend, migrations, frontend lint/typecheck/build.

## API surface implemented

- `GET /api/v1/health`
- `POST /api/v1/meetings/upload`
- `GET /api/v1/meetings`
- `GET /api/v1/meetings/{meeting_id}`
- `POST /api/v1/meetings/{meeting_id}/retry`
- `GET /api/v1/meetings/{meeting_id}/transcript`
- `GET /api/v1/meetings/{meeting_id}/analysis`
- `POST /api/v1/search/ask`

## Processing flow

1. Browser sends one supported audio/video file as multipart form data to the FastAPI upload endpoint. The browser uses XMLHttpRequest to display upload progress and supports cancellation.
2. API streams file bytes to a temporary `.part` file with bounded buffering, enforces the configured file-size limit, validates the final multipart boundary, and atomically renames the completed file.
3. API creates the meeting record and schedules processing with Redis/RQ; development fallback uses FastAPI BackgroundTasks when enabled.
4. Worker normalizes audio using FFmpeg and transcribes with Faster-Whisper (or configured provider), preserving timestamped segments and words where available.
5. Optional Pyannote diarization identifies speaker turns. If unavailable, labels remain explicitly Unknown.
6. Gemini (or configured OpenAI fallback) generates schema-validated meeting insights.
7. RAG indexes transcript chunks with speaker/timestamp metadata and embeddings.
8. Dashboard displays meeting status, transcript, insights, and evidence-linked answers across indexed meetings.

## Configuration

All credentials are injected through environment variables. Never put real credentials in tracked files.

| Variable | Default | Purpose |
| --- | --- | --- |
| `MAX_UPLOAD_BYTES` | `5368709120` | Maximum file size: 5 GiB |
| `UPLOAD_DIR` | `data/uploads` | Upload storage directory |
| `TRANSCRIPTION_PROVIDER` | `faster-whisper` | `faster-whisper` or `openai` |
| `ANALYSIS_PROVIDER` | `gemini` | `gemini` or `openai` |
| `EMBEDDING_PROVIDER` | `gemini` | `gemini` or `openai` |
| `GEMINI_API_KEY` | unset | Gemini provider credential |
| `OPENAI_API_KEY` | unset | Optional OpenAI provider credential |
| `HUGGINGFACE_TOKEN` | unset | Optional Pyannote model access |
| `WHISPER_MODEL` | `base` | Faster-Whisper model size |
| `WHISPER_DEVICE` | `cpu` | Faster-Whisper device |
| `WHISPER_COMPUTE_TYPE` | `int8` | Faster-Whisper compute type |
| `GEMINI_ANALYSIS_MODEL` | `gemini-helium` | Gemini analysis model configured in project |
| `GEMINI_EMBEDDING_MODEL` | `gemini-embedding-001` | Gemini embedding model |
| `GEMINI_EMBEDDING_DIMENSIONS` | `768` | Stored embedding dimension |
| `RAG_MIN_SCORE` | `0.18` | Minimum retrieval similarity |

See root and backend `.env.example` files for the complete variable templates.

## RAG implementation and limitations

The current implementation stores embedding vectors as JSON and performs cosine similarity in application memory. This is a functional small-library baseline, not a high-scale vector database. A dimension mismatch between stored vectors and the query vector is skipped and logged.

Future retrieval work:
- Move vector storage and similarity search to pgvector.
- Add lexical retrieval and hybrid score fusion.
- Add pagination and calibrated retrieval thresholds.
- Add tenant/workspace isolation and authorization before multi-user deployment.
- Evaluate answer faithfulness and citation correctness against a representative meeting dataset.

Meetings processed before transcript indexing was introduced need to be reprocessed to populate the index.

## Upload and deployment constraints

- The application-level upload limit defaults to 5 GiB (5,368,709,120 bytes).
- A full 5 GiB end-to-end transfer must be tested in the intended deployment environment before claiming that environment supports it.
- The browser uploads directly to FastAPI; it does not proxy the recording through Next.js.
- No Nginx, Traefik, or Caddy configuration is currently included. If deploying behind Nginx, set an appropriate `client_max_body_size` above 5 GiB to allow multipart overhead.
- Ensure the storage volume has sufficient free disk space and backup/retention policies for large recordings.

## Tests and CI

- Backend: `PYTHONPATH=backend pytest backend/tests -q`
- Migrations: `cd backend && PYTHONPATH=. alembic upgrade head`
- Frontend: `cd frontend && npm ci && npm run lint && npm run typecheck && npm run build`

GitHub Actions runs backend tests, migrations, lint, typecheck, and production build on pushes and pull requests. Real provider calls and a full 5 GiB HTTP transfer are not implied by unit-test success.

## Delivery status

Implemented in `main`:
- Next.js 15 web dashboard and meeting detail/search routes.
- FastAPI APIs for upload, list/detail, retry, transcript, analysis, and cross-meeting search.
- PostgreSQL/SQLite persistence and Alembic migration history.
- 5 GiB-configured streaming-to-disk upload implementation.
- Faster-Whisper local transcription, Gemini analysis/embeddings, optional OpenAI fallbacks.
- Optional Pyannote diarization.
- Meeting summaries, decisions, action items, questions, and citation-backed RAG search.
- Upload/provider/backend tests and GitHub Actions CI.

Still requiring real-environment validation or future hardening:
1. Run Docker Compose on the target developer/deployment machine.
2. Execute an actual 5 GiB upload over the intended network/proxy/storage configuration.
3. Validate transcription and Gemini analysis on representative recordings.
4. Validate Pyannote with an authorized Hugging Face token.
5. Evaluate cross-meeting retrieval, answer faithfulness, and citation navigation on multiple real meetings.
6. Replace in-memory vector ranking with pgvector/hybrid retrieval.
7. Add authentication, workspace authorization, retention controls, rate limiting, observability, and production secrets management.

## Security requirements

- Never commit API keys, access tokens, local environment files, uploaded recordings, local databases, or model artifacts.
- Commit only sanitized `.env.example` templates.
- Treat transcript content as untrusted data in AI prompts.
- Use mocked external providers in deterministic automated tests.
- Never fabricate speaker identities, deadlines, decisions, or source evidence.
