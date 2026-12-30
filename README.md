# MeetingIQ - AI Meeting Intelligence

MeetingIQ is a robust Streamlit application designed to automatically transcribe, diarize, and extract actionable insights from meeting recordings. It uses OpenAI's Whisper for transcription, Pyannote for speaker diarization, and LLMs (GPT-4o/GPT-4o-mini) to summarize key takeaways, decisions, and action items.

## 🚀 Key Features

- **High-Quality Transcription**: Leverages OpenAI's Whisper model (configurable sizes: tiny, base, small, medium) to convert meeting audio into accurate text.
- **Speaker Diarization**: Integrates Pyannote.audio to identify and distinguish multiple speakers in the conversation automatically.
- **AI-Powered Insights**: Uses LLMs to generate:
  - **Key Notes**: Short, digestible takeaways.
  - **Decisions**: Formal decisions agreed upon during the meeting.
  - **Action Items**: Tasks with assigned owners and deadlines.
  - **Open Questions**: Unresolved questions raised during the discussion.
- **Performance Profiles**: Choose between "Ultra Fast (~10s)", "Balanced (~45s)", and "High Accuracy (2-5m)" depending on the requirement.
- **Beautiful Dashboard**: A premium, dark-themed Streamlit UI for seamless review of meeting transcripts and AI analytics.
- **Search Capabilities**: Ask questions across your entire knowledge base of past meetings.

## 🛠️ Technologies Used

- **Frontend/UI**: Streamlit, Custom CSS, Plotly
- **Transcription**: OpenAI Whisper
- **Diarization**: Pyannote.audio
- **LLM/AI Engine**: OpenAI GPT-4o / GPT-4o-mini
- **Data Persistence**: SQLite (local database)
- **Audio Processing**: FFmpeg

## 📦 Directory Structure

```text
MeetingIQ/
├── app/                  # Main Streamlit application (UI & Routing)
├── config/               # Configuration files
├── data/                 # Local data storage (uploads, sqlite db)
├── models/               # Local ML models or model configs
├── services/             # Core business logic (audio, LLM, transcription)
├── tests/                # Unit and end-to-end test suite
├── utils/                # Helper functions and utilities
├── requirements.txt      # Python dependencies
└── README.md             # Project documentation
```

## ⚙️ Setup Instructions

### 1. Prerequisites
- **Python 3.9+** installed on your machine.
- **FFmpeg** installed and accessible in your system's PATH.
- An **OpenAI API Key** (for transcript insights).
- A **HuggingFace Access Token** (for Pyannote Diarization). 

### 2. Installation

Clone the repository and navigate into the directory:
```bash
git clone <repository_url>
cd MeetingIQ
```

Create and activate a virtual environment:
```bash
# On Windows
python -m venv venv
venv\Scripts\activate

# On macOS/Linux
python3 -m venv venv
source venv/bin/activate
```

Install the required dependencies:
```bash
pip install -r requirements.txt
```

### 3. Environment Variables

Create a `.env` file in the root directory (you can use `.env.example` as a template) and configure your API keys:
```env
OPENAI_API_KEY=your_openai_api_key_here
HUGGINGFACE_TOKEN=your_huggingface_token_here
```

### 4. Running the Application

Launch the Streamlit app:
```bash
streamlit run app/main.py
```
The application will open in your default web browser at `http://localhost:8501`.

## 🧠 Approach & Architecture

1. **Audio Ingestion**: Audio files (mp3, wav, mp4, etc.) uploaded via the Streamlit interface are saved to a local `data/uploads` directory.
2. **Preprocessing**: The `AudioProcessor` service converts the audio to a standardized `.wav` format using FFmpeg.
3. **Parallel Processing**: 
   - **Transcription**: `TranscriptionService` runs the audio through Whisper to extract textual segments with timestamps.
   - **Diarization**: `DiarizationService` runs Pyannote to extract speaker segments and map voices over the same timeline.
4. **Merging**: The `TranscriptMerger` dynamically maps the Whisper word timestamps with the Pyannote speaker timestamps to create a unified, speaker-aware transcript.
5. **LLM Extraction**: `LLMService` feeds the merged transcript into an LLM using targeted prompts to synthesize unstructured conversation text into Action Items, Decisions, Notes, and Analytics.
6. **Persistence**: `DatabaseService` stores the structured output in a local SQLite database, allowing the user to view historical meetings and search across them via `SearchService`.

## ⚠️ Assumptions & Constraints

- **Audio Format**: It's assumed the provided files are standard audio/video formats that can be properly decoded by FFmpeg.
- **Language**: While Whisper supports multiple languages, the prompt extraction is primarily optimized for English meetings unless configured otherwise in the advanced settings.
- **Compute Resources**: Running Pyannote Diarization and Whisper locally can be CPU/memory intensive. The "Ultra Fast" mode disables Pyannote to prioritize speed over accurate speaker labeling.
- **API Availability**: Requires an active internet connection to communicate with OpenAI APIs. The HuggingFace token requires the user to have accepted Pyannote's terms of service on the HuggingFace model hub.


---

## MeetingIQ 2.0 — Full-stack migration (in progress)

The `feature/meetingiq-2.0-upgrade` branch contains the initial full-stack migration foundation. The original Streamlit application remains available while the new interface and API are developed.

### 2.0 stack

- **Web:** Next.js App Router and TypeScript (`frontend/`)
- **API:** FastAPI with versioned routes (`backend/`)
- **AI:** Existing Whisper, Pyannote and OpenAI services, being hardened behind API workflows
- **Data and jobs:** PostgreSQL and Redis development services are defined in Docker Compose; application persistence and worker integration are upcoming milestones.

### Run the new API locally

```bash
cd backend
python -m venv .venv
# Activate the virtual environment, then:
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

API health check: `http://localhost:8000/api/v1/health`

### Run the Next.js frontend locally

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.

### Run the development stack

```bash
docker compose up --build
```

This starts the API, web frontend, PostgreSQL and Redis containers. PostgreSQL stores meeting records, Redis/RQ schedules background jobs, and the worker uses OpenAI audio transcription plus GPT-based structured analysis. Configure `OPENAI_API_KEY` in the shell or backend environment before starting Compose.

### Current migration status

- [x] Create isolated 2.0 branch from `main`.
- [x] Add architecture plan and initial FastAPI health endpoint.
- [x] Add Next.js landing page and dashboard shell.
- [x] Add local container definitions and initial CI workflow.
- [x] Prevent disabled/failed diarization from fabricating a single speaker.
- [x] Use source-specific audio conversion cache names.
- [x] Avoid double-counting overlapping transcript intervals in analytics.
- [x] Implement meeting persistence models and initial Alembic migration.
- [x] Implement recording upload, meeting listing/detail, transcript and analysis API contracts.\n- [x] Add Redis/RQ worker execution with OpenAI transcription and structured analysis.
- [x] Connect the Next.js dashboard to meeting upload/list APIs and job status.
- [x] Implement semantic cross-meeting retrieval with timestamp citations.
- [ ] Add end-to-end tests and deployment configuration.

The dashboard connects to meeting upload/list APIs and provides meeting detail views for summary, decisions, action items, open questions and speaker-labelled transcripts. Cross-meeting RAG is available through the dashboard search page, with evidence passages linked back to transcript timestamps. See [the 2.0 architecture plan](docs/MEETINGIQ_2_0_ARCHITECTURE.md) for the delivery sequence.


### Backend API endpoints available on the 2.0 branch

- `POST /api/v1/meetings/upload` — save a recording and enqueue processing.
- `GET /api/v1/meetings` — list recent meetings.
- `GET /api/v1/meetings/{meeting_id}` — read processing status.
- `GET /api/v1/meetings/{meeting_id}/transcript` — read transcript segments.
- `GET /api/v1/meetings/{meeting_id}/analysis` — read structured meeting insights.
- `POST /api/v1/search/ask` — ask a question across indexed meetings and receive timestamped transcript citations.

### AI processing notes

The RQ worker transcribes with the configured OpenAI audio model (default `whisper-1`) and extracts a structured summary, notes, decisions, action items and open questions (default `gpt-4o-mini`). The default upload cap is 25 MB, matching the audio transcription API limit. Pyannote diarization is connected to the worker when `HUGGINGFACE_TOKEN` is configured; without it, speaker labels remain `Unknown` and `diarization_status` explains why. If Redis is unavailable, the recording is retained and its status is `uploaded` with an explicit queue error. If the worker lacks an OpenAI key or provider processing fails, the meeting is marked `failed` with an actionable status message.

Run schema migrations from `backend/` with `alembic upgrade head` when deploying outside the development Compose startup. The API currently auto-creates tables only in development.


### Speaker diarization setup

The background worker has an optional Pyannote Audio environment. Set both provider credentials before running the full AI pipeline:

- `OPENAI_API_KEY` — transcription and meeting analysis.
- `HUGGINGFACE_TOKEN` — read token with access to the gated `pyannote/speaker-diarization-3.1` model. Accept the model's access conditions on Hugging Face first.

The worker uses word timestamps when returned by the transcription provider and aligns each word to the Pyannote speaker turn with the greatest temporal overlap. Adjacent words from the same speaker are grouped into transcript turns. If the Hugging Face token is absent or diarization fails, the meeting can still complete with `Unknown` speaker labels and an explicit `diarization_status`; the system does not invent speaker identities.

The worker is built from `backend/Worker.Dockerfile` and installs the optional dependencies in `backend/requirements-ai.txt`. The API container remains lightweight and does not install Pyannote or PyTorch.


### Phase 4 — Cross-meeting RAG

- Completed meetings are segmented into transcript passages with speaker and start/end timestamps.
- The worker creates OpenAI `text-embedding-3-small` embeddings and persists them with meeting metadata in the `transcript_chunks` table.
- `POST /api/v1/search/ask` embeds a question, ranks passages by cosine similarity, and asks the configured chat model to answer only from retrieved evidence.
- Responses include source meeting, speaker, time range, snippet and a citation link. If retrieval finds no relevant evidence, the API returns an explicit no-evidence answer instead of fabricating one.
- Open **Dashboard → Ask across meetings** to query the indexed library. Select **Open transcript passage** to jump to the cited timestamp.

Set `OPENAI_API_KEY` on the worker for indexing and on the API for question answering. `EMBEDDING_MODEL` defaults to `text-embedding-3-small`. Existing meetings must be reprocessed to populate the new index; only meetings processed after this upgrade are automatically indexed.

The current implementation stores embedding vectors as JSON and ranks the completed transcript passages in application memory. This keeps SQLite development and PostgreSQL deployments compatible, but it is a small-library baseline rather than a pgvector-scale production index. A later optimization should move similarity search into pgvector and add lexical fusion, pagination and tenant-level access control.
