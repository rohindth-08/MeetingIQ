# MeetingIQ 2.0 Architecture

## Goal

Evolve MeetingIQ into a portfolio-grade, full-stack AI meeting intelligence platform while preserving the existing Streamlit application during migration.

## Target architecture

- **Frontend:** Next.js App Router, TypeScript, accessible component system.
- **API:** FastAPI, Pydantic schemas, versioned REST endpoints.
- **AI pipeline:** Reuse and progressively refactor the existing audio, Whisper, Pyannote and LLM services behind stable interfaces.
- **Persistence:** PostgreSQL with SQLAlchemy and Alembic; SQLite remains available for the legacy application during migration.
- **Retrieval:** Transcript chunking, embeddings, PostgreSQL pgvector and hybrid retrieval with source timestamps.
- **Jobs:** Redis-backed worker queue for long-running media processing.
- **Operations:** Docker Compose, structured logs, health checks, tests and CI.

## Phased delivery

1. **Foundation:** branch isolation, configuration, API skeleton, health checks, test and lint setup, security fixes in legacy paths.
2. **Backend:** meeting, transcript, analytics and task schemas; SQLAlchemy models; migrations; upload and job APIs.
3. **Frontend:** dashboard, meeting list/detail, transcript viewer, analytics and API client.
4. **AI pipeline:** reliable audio conversion, transcription, true diarization, alignment, structured LLM extraction and explicit degraded states.
5. **RAG:** chunking, embeddings, hybrid retrieval, source-grounded answers and timestamp citations.
6. **Workflow features:** action-item tracking, meeting comparison, exports and workspace boundaries.
7. **Production hardening:** auth, authorization, rate limits, upload limits, retention controls, observability, Docker and CI.

## API contract (initial)

- `GET /api/v1/health`
- `POST /api/v1/meetings/upload`
- `GET /api/v1/meetings`
- `GET /api/v1/meetings/{meeting_id}`
- `GET /api/v1/meetings/{meeting_id}/transcript`
- `GET /api/v1/meetings/{meeting_id}/analytics`
- `POST /api/v1/search`
- `POST /api/v1/chat`
- `GET /api/v1/tasks`
- `PATCH /api/v1/tasks/{task_id}`

Endpoints beyond health are planned contracts and must not be presented as implemented until their persistence and tests are complete.

## Non-negotiable engineering rules

- Never report diarization as successful when the fallback has only one unknown speaker.
- Distinguish AI provider failures from successful extractive fallback results.
- Do not interpolate user transcript text into unsafe HTML.
- Use unique server-generated upload identifiers and enforce file size/type limits.
- Do not commit credentials, local databases, recordings or model artifacts.
- Use deterministic tests with mocked external AI providers.
- Preserve the existing Streamlit entry point until the Next.js migration is verified.

## Acceptance gates

- API health endpoint and automated tests pass.
- Frontend builds with TypeScript checks enabled.
- Upload and analysis lifecycle exposes explicit queued/running/succeeded/failed states.
- Search answers cite meeting IDs and timestamped transcript chunks.
- PostgreSQL migrations are reproducible.
- Docker Compose starts the documented services.
- No changes are made directly to `main`.
