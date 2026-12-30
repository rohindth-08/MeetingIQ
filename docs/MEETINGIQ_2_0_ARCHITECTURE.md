# MeetingIQ 2.0 — Architecture and Delivery Plan

## Product goal

MeetingIQ converts meeting recordings into structured, searchable meeting knowledge. Version 2.0 uses a web dashboard, a versioned API, and asynchronous AI processing. The retired Streamlit application and its root-level dependencies have been removed. MeetingIQ 2.0 is the active application.

## Current architecture

- **Web:** Next.js App Router, React, and TypeScript in `frontend/`.
- **API:** FastAPI and Pydantic in `backend/app/api/v1/`.
- **Persistence:** SQLAlchemy models with PostgreSQL for Docker development and SQLite for local backend development; Alembic migration scripts are in `backend/migrations/`.
- **Jobs:** Redis and RQ run long-running recording processing outside the API request.
- **Transcription and analysis:** OpenAI audio transcription and chat model calls.
- **Diarization:** Optional Pyannote Audio worker integration, requiring access to the gated model.
- **Retrieval:** Transcript chunking, OpenAI embeddings, JSON-stored vectors, in-process cosine ranking, evidence-grounded answers, and timestamp citations.
- **Local operations:** Docker Compose starts API, worker, web, PostgreSQL, and Redis. GitHub Actions checks backend tests/migrations and frontend lint/typecheck/build.

## Implemented API surface

- `GET /api/v1/health`
- `POST /api/v1/meetings/upload`
- `GET /api/v1/meetings`
- `GET /api/v1/meetings/{meeting_id}`
- `GET /api/v1/meetings/{meeting_id}/transcript`
- `GET /api/v1/meetings/{meeting_id}/analysis`
- `POST /api/v1/search/ask`

Do not describe planned endpoints as implemented until their code and tests exist.

## Processing flow

1. The web client uploads a supported recording to the API.
2. The API validates the upload, persists a meeting record and enqueues a background job.
3. The RQ worker transcribes the audio and attempts Pyannote diarization when configured.
4. Transcript words/segments are aligned with speaker turns; unavailable speaker identity remains explicitly unknown.
5. The worker generates structured meeting insights and indexes transcript passages with speaker and timestamp metadata.
6. The dashboard displays meeting details and allows cross-meeting questions with links to supporting transcript passages.

## RAG implementation and known limitations

The current implementation generates embeddings using the configured OpenAI embedding model (default `text-embedding-3-small`). Vectors are stored as JSON in `transcript_chunks`; retrieval currently ranks passages with application-side cosine similarity. This is suitable as an initial small-library implementation, not a high-scale vector database.

Future retrieval work:
- Move vector storage and similarity search to pgvector.
- Add lexical retrieval and hybrid score fusion.
- Add pagination and configurable retrieval thresholds.
- Add tenant/workspace isolation and authorization before multi-user deployment.
- Improve citation validation and evaluate answer faithfulness against a representative meeting dataset.

Meetings processed before transcript indexing was introduced need reprocessing to populate the index.

## Delivery plan

### Completed and merged into `main`
- FastAPI foundation, settings, health endpoint, and API routing.
- SQLAlchemy meeting and transcript chunk models with Alembic migrations.
- Validated recording upload, meeting listing/detail, transcript and analysis endpoints.
- Redis/RQ worker integration for transcription and structured analysis.
- Optional Pyannote diarization integration with explicit degraded/failure states.
- Next.js dashboard, upload/list flow, meeting detail page, and transcript display.
- Cross-meeting RAG endpoint and dashboard with timestamp citations.
- Backend tests and CI checks for backend, migrations, lint, type checking, and frontend production build.

### Next validation and hardening milestones
1. Run the full Docker Compose stack on a developer machine.
2. Validate upload, transcription, and analysis using representative recordings.
3. Validate Pyannote speaker assignment with an authorized Hugging Face token.
4. Test cross-meeting answers and citation navigation across multiple meetings.
5. Add end-to-end tests and a repeatable sample-data workflow.
6. Replace in-memory vector ranking with pgvector and hybrid retrieval.
7. Add authentication, workspace authorization, retention controls, rate limiting, and observability.
8. Prepare deployment configuration and production secrets management.

## Engineering and security requirements

- Never commit API keys, tokens, recordings, local databases, or model artifacts.
- Keep local environment files ignored by Git; commit only sanitized `.env.example` templates.
- Use generated upload identifiers and enforce upload size/type constraints.
- Report diarization as unavailable or failed when speaker identity cannot be established; never fabricate speaker labels.
- Treat transcript text as untrusted data when prompting an LLM.
- Use mocked external providers in deterministic automated tests.
- Make future changes on feature branches, validate them with CI, and merge through reviewed pull requests.
