# MeetingIQ 2.0 — AI Meeting Intelligence

MeetingIQ converts meeting recordings into searchable, speaker-aware meeting knowledge. It combines a **Next.js 15** web application, a **FastAPI** backend, and **Redis/RQ** background processing. The default pipeline uses local Faster-Whisper transcription and Gemini for meeting analysis and semantic search.

## Features

- Stream recordings to disk with a configurable upload limit (5 GiB by default).
- Track meeting processing status and retry eligible recordings.
- Transcribe audio and video with local Faster-Whisper and FFmpeg.
- Optionally identify speakers with Pyannote Audio.
- Generate meeting summaries, key notes, decisions, action items, and open questions.
- Browse timestamped transcript segments and meeting details.
- Search across indexed meetings with Gemini embeddings and evidence-linked results.
- Use PostgreSQL with Docker Compose or SQLite for local backend development.

## Repository layout

The following reflects the files and directories currently present on the `main` branch.

```text
MeetingIQ/
├── .github/
│   └── workflows/
│       └── ci.yml
├── backend/
│   ├── app/
│   │   ├── api/v1/          # Health, meetings, and search routes
│   │   ├── core/            # Application settings and queue setup
│   │   ├── db/              # Database session and base
│   │   ├── models/          # Meeting and transcript-chunk models
│   │   ├── schemas/         # API response schemas
│   │   ├── services/        # Upload, transcription, diarization, analysis, and RAG
│   │   └── workers/         # Background processing tasks
│   ├── migrations/          # Alembic migration environment and versions
│   ├── tests/               # Backend tests
│   ├── .env.example
│   ├── Dockerfile           # API container
│   ├── Worker.Dockerfile    # Background worker container
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   └── requirements-ai.txt
├── docs/
│   └── MEETINGIQ_2_0_ARCHITECTURE.md
├── frontend/
│   ├── app/                 # Next.js App Router pages and global styles
│   ├── public/
│   ├── .env.example
│   ├── Dockerfile
│   ├── package.json
│   └── package-lock.json
├── .env.example             # Docker Compose environment template
├── .gitignore
├── docker-compose.yml
└── README.md
```

## Requirements

For the Docker setup:

- Docker Desktop (or Docker Engine) with Docker Compose v2.
- A Gemini API key for the default analysis and embedding providers.
- Optional: a Hugging Face read token with access to the gated Pyannote model.

For running services directly on your machine:

- Python 3.12+
- Node.js 22+ and npm
- FFmpeg
- Redis, when using the RQ background worker

## Quick start with Docker

Run the following commands from the repository root.

### 1. Configure environment variables

**Windows PowerShell**
```powershell
Copy-Item .env.example .env
notepad .env
```

**macOS / Linux**
```bash
cp .env.example .env
```

Set at least your Gemini key in the root `.env` file:

```env
GEMINI_API_KEY=your_gemini_api_key
```

The Hugging Face token is optional. Without access to the gated Pyannote model, speaker diarization may be unavailable and transcript speakers can remain unknown. OpenAI credentials are only needed if you explicitly select an OpenAI provider. Never commit a populated `.env` file or put API keys in source code, issues, or screenshots.

### 2. Build and start the services

```bash
docker compose up --build -d
```

Check status and view logs:

```bash
docker compose ps
docker compose logs -f api worker web
```

### 3. Open MeetingIQ

- Web application: http://localhost:3000
- API health: http://localhost:8000/api/v1/health
- Interactive API documentation: http://localhost:8000/docs

Stop the services:

```bash
docker compose down
```

To also remove the local PostgreSQL and upload volumes, run `docker compose down -v`. This permanently deletes the data stored in those Docker volumes.

## Run without Docker

### Backend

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

Set `GEMINI_API_KEY` in `backend/.env` for analysis and semantic search. The default transcription provider is local Faster-Whisper; install FFmpeg and the AI dependencies from `requirements-ai.txt` if they are not already installed. To enable Pyannote diarization, configure `HUGGINGFACE_TOKEN` and ensure the required model access has been granted.

For queued background processing, start Redis and run this command from the `backend/` directory with the virtual environment active:

```bash
rq worker meetingiq --url redis://localhost:6379/0
```

### Frontend

In a second terminal:

```bash
cd frontend
npm install
```

Create `.env.local` from `.env.example` (PowerShell: `Copy-Item .env.example .env.local`; macOS/Linux: `cp .env.example .env.local`), then start the development server:

```bash
npm run dev
```

Open http://localhost:3000. The frontend API base URL defaults to `http://localhost:8000/api/v1`.

## API endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/v1/health` | API health check |
| POST | `/api/v1/meetings/upload` | Upload a recording and schedule processing |
| GET | `/api/v1/meetings` | List meetings (supports `limit` and `offset`) |
| GET | `/api/v1/meetings/{meeting_id}` | Get meeting status and metadata |
| POST | `/api/v1/meetings/{meeting_id}/retry` | Retry processing |
| GET | `/api/v1/meetings/{meeting_id}/transcript` | Get transcript segments |
| GET | `/api/v1/meetings/{meeting_id}/analysis` | Get structured meeting insights |
| POST | `/api/v1/search/ask` | Ask a question across indexed meetings |

## Configuration

The root `.env.example` is used by Docker Compose. The `backend/.env.example` file is for running the backend directly.

| Variable | Default | Description |
| --- | --- | --- |
| `GEMINI_API_KEY` | unset | Gemini API key; required for default analysis and embeddings |
| `TRANSCRIPTION_PROVIDER` | `faster-whisper` | `faster-whisper` or `openai` |
| `ANALYSIS_PROVIDER` | `gemini` | `gemini` or `openai` |
| `EMBEDDING_PROVIDER` | `gemini` | `gemini` or `openai` |
| `MAX_UPLOAD_BYTES` | `5368709120` | Maximum upload size (5 GiB) |
| `WHISPER_MODEL` | `base` | Local Faster-Whisper model |
| `WHISPER_DEVICE` | `cpu` | Faster-Whisper device |
| `WHISPER_COMPUTE_TYPE` | `int8` | Faster-Whisper compute type |
| `GEMINI_ANALYSIS_MODEL` | `gemini-helium` | Gemini model for analysis and answers |
| `GEMINI_EMBEDDING_MODEL` | `gemini-embedding-001` | Gemini embedding model |
| `HUGGINGFACE_TOKEN` | unset | Optional token for gated Pyannote model access |
| `OPENAI_API_KEY` | unset | Only needed when an OpenAI provider is selected |
| `DATABASE_URL` | SQLite locally | SQLAlchemy database connection |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection for RQ |

## Cross-meeting search

When a meeting is processed, its transcript is divided into chunks with speaker and timestamp metadata. The configured embedding provider generates vectors, which are stored with the transcript chunks. The search endpoint embeds a question, retrieves relevant chunks, and generates an answer grounded in the retrieved meeting evidence. Results include meeting and timestamp metadata.

The current retrieval implementation stores embeddings as JSON and calculates cosine similarity in application memory. It is intended as a functional baseline for a small meeting library, not a high-scale vector-search deployment. A dedicated vector index, hybrid retrieval, authentication, and workspace-level access control remain future improvements.

## Development checks

Run backend tests from the repository root:

```bash
pip install -r backend/requirements-dev.txt
PYTHONPATH=backend pytest backend/tests -q
```

Run frontend checks:

```bash
cd frontend
npm install
npm run lint
npm run typecheck
npm run build
```

GitHub Actions runs the repository's backend and frontend checks on pushes and pull requests.

## Project status

The active application in `main` is MeetingIQ 2.0, with the Next.js frontend and FastAPI backend. The earlier Streamlit prototype is not part of the current repository layout.

See [the architecture and delivery plan](docs/MEETINGIQ_2_0_ARCHITECTURE.md) for implementation details and remaining work.
