# MeetingIQ - AI Meeting Intelligence

MeetingIQ is a robust Streamlit application designed to automatically transcribe, diarize, and extract actionable insights from meeting recordings. It uses OpenAI's Whisper for transcription, Pyannote for speaker diarization, and LLMs (GPT-4o/GPT-4o-mini) to summarize key takeaways, decisions, and action items.

## Setup Instructions

1. **Prerequisites**
   - Python 3.9+
   - FFmpeg installed and accessible in the system PATH.
   - An OpenAI API key.
   - A HuggingFace token (for Pyannote).

2. **Installation**
   ```bash
   # Clone the repository
   git clone <repository_url>
   cd MeetingIQ
   
   # Create a virtual environment
   python -m venv venv
   source venv/bin/activate  # On Windows use `venv\Scripts\activate`
   
   # Install dependencies
   pip install -r requirements.txt
   ```

3. **Environment Variables**
   Create a `.env` file in the root directory and add the following keys:
   ```env
   OPENAI_API_KEY=your_openai_api_key
   HF_TOKEN=your_huggingface_token
   ```
   (You can use `.env.example` as a template).

4. **Running the Application**
   ```bash
   streamlit run app/main.py
   ```

## Approach

- **Transcription**: The audio is processed with OpenAI's Whisper model (configurable sizes: tiny, base, small, medium). We employ specific speed profiles that dictate the model size and execution speed.
- **Diarization**: To distinguish between speakers, the app uses `pyannote.audio`. It works in conjunction with Whisper to align transcript text with identified speakers.
- **Insight Extraction**: The combined transcript is fed to an LLM (such as `gpt-4o-mini` or `gpt-4o`) with specific prompts to isolate decisions, action items, and open questions.
- **Frontend**: The user interface is built with Streamlit, heavily customized with CSS to provide a clean, modern, and dark-themed dashboard. Local SQLite database is used for data persistence, keeping a history of all meetings and their analyses.

## Assumptions

- **Audio format**: The input files are common audio/video formats (mp3, wav, m4a, mp4) which can be properly converted to `.wav` using FFmpeg.
- **API Availability**: It's assumed that the user has valid API keys for OpenAI and Hugging Face, and that they have accepted Pyannote's terms of service on Hugging Face.
- **Local compute capability**: Some CPU resources are assumed to be available for running local models like Whisper and Pyannote.
