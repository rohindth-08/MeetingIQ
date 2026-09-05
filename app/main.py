import os
import sys

# ─── PATH must be extended FIRST so shutil.which can find WinGet-installed tools
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from services.env_validator import validate_dependencies, find_ffmpeg

# Extend PATH with known ffmpeg locations before any other imports
find_ffmpeg()  # side-effect: populates os.environ["PATH"] with ffmpeg dirs

import streamlit as st
import traceback
import pandas as pd
import plotly.express as px
from pathlib import Path
from datetime import datetime, timedelta


# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from services.audio_processor import AudioProcessor
from services.transcription_service import TranscriptionService
from services.diarization_service import DiarizationService
from services.transcript_merger import TranscriptMerger
from services.llm_service import LLMService
from services.analytics_service import AnalyticsService
from services.database_service import DatabaseService
from services.search_service import SearchService
from services.email_service import EmailService

# Setup directories
UPLOAD_DIR = Path("data/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

st.set_page_config(page_title="MeetingIQ", page_icon="◈", layout="wide", initial_sidebar_state="expanded")

# Inject Custom CSS for Premium Typography and Spacing
st.markdown("""
<style>
    /* Hide Streamlit header/footer */
    header {visibility: hidden;}
    footer {visibility: hidden;}
    
    /* Layout constraints */
    .block-container {
        max-width: 1200px;
        padding-top: 1rem;
    }

    /* Global Typography */
    h1, h2, h3, h4, h5, h6, p, span, div {
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    }
    
    /* Hero Typography */
    .hero-eyebrow {
        font-size: 0.85rem;
        font-weight: 700;
        letter-spacing: 0.1em;
        color: #5EEAD4;
        text-align: center;
        margin-bottom: 16px;
    }
    .hero-title {
        font-weight: 800;
        color: #F8FAFC;
        text-align: center;
        line-height: 1.1;
        margin-bottom: 16px;
        letter-spacing: -0.03em;
    }
    @media (min-width: 1200px) { .hero-title { font-size: 56px; } }
    @media (max-width: 1199px) { .hero-title { font-size: 48px; } }
    @media (max-width: 768px) { .hero-title { font-size: 38px; } }
    
    .hero-subtitle {
        font-size: 1.15rem;
        color: #A1AAB8;
        text-align: center;
        margin-bottom: 40px;
        line-height: 1.5;
        font-weight: 400;
    }
    
    /* Upload Card */
    .upload-title {
        font-size: 1.1rem;
        font-weight: 600;
        color: #F8FAFC;
        text-align: center;
        margin-bottom: 12px;
    }
    
    /* Feature Cards */
    .feature-card {
        background: #101318;
        border: 1px solid #252B35;
        border-radius: 8px;
        padding: 24px;
        height: 100%;
        display: flex;
        flex-direction: column;
    }
    .feature-header {
        font-size: 1.1rem;
        font-weight: 600;
        color: #F8FAFC;
        margin-bottom: 8px;
        display: flex;
        align-items: center;
        gap: 8px;
    }
    .feature-desc {
        font-size: 0.9rem;
        color: #667085;
        margin-bottom: 16px;
        line-height: 1.4;
    }
    .feature-preview {
        background: #090B0F;
        border: 1px solid #252B35;
        border-radius: 6px;
        padding: 12px;
        font-size: 0.85rem;
        color: #A1AAB8;
        flex-grow: 1;
        font-family: monospace;
        line-height: 1.5;
    }
    
    /* Meeting Header */
    .meeting-header-title {
        font-size: 2rem;
        font-weight: 700;
        color: #F8FAFC;
        margin-bottom: 4px;
        letter-spacing: -0.02em;
    }
    .meeting-header-meta {
        font-size: 0.95rem;
        color: #A1AAB8;
        margin-bottom: 24px;
    }
    .status-badge {
        display: inline-flex;
        align-items: center;
        background: rgba(45, 212, 191, 0.1);
        color: #2DD4BF;
        font-size: 0.8rem;
        font-weight: 600;
        padding: 4px 12px;
        border-radius: 999px;
        border: 1px solid rgba(45, 212, 191, 0.2);
    }
    
    /* Transcript row */
    .transcript-container {
        max-height: 600px;
        overflow-y: auto;
        padding-right: 16px;
    }
    .transcript-row {
        padding: 16px 0;
        border-bottom: 1px solid #151922;
    }
    .transcript-meta {
        display: flex;
        justify-content: space-between;
        margin-bottom: 8px;
    }
    .transcript-spk {
        font-size: 0.85rem;
        font-weight: 600;
        color: #5EEAD4;
        background: #151922;
        padding: 2px 8px;
        border-radius: 4px;
    }
    .transcript-time {
        font-size: 0.85rem;
        color: #667085;
        font-family: monospace;
    }
    .transcript-text {
        font-size: 1rem;
        color: #F8FAFC;
        line-height: 1.6;
    }
    
    /* Top Nav */
    .top-nav {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding-bottom: 16px;
        border-bottom: 1px solid #151922;
        margin-top: -30px;
        margin-bottom: 40px;
    }
    .top-nav-brand {
        font-size: 1.25rem;
        font-weight: 700;
        color: #F8FAFC;
        letter-spacing: -0.02em;
    }
    .top-nav-brand span {
        font-size: 0.9rem;
        font-weight: 400;
        color: #667085;
        margin-left: 12px;
    }
    .top-nav-links {
        font-size: 0.9rem;
        color: #A1AAB8;
        font-weight: 500;
        display: flex;
        gap: 24px;
    }
    
    /* Sidebar Overrides */
    [data-testid="stSidebar"] {
        border-right: 1px solid #151922;
    }
    
    /* Key Notes styles */
    .notes-banner {
        background: rgba(94, 234, 212, 0.08);
        border: 1px solid rgba(94, 234, 212, 0.25);
        border-radius: 8px;
        padding: 12px 16px;
        margin-bottom: 20px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        color: #F8FAFC;
        font-size: 0.95rem;
    }
    .notes-card {
        background: #101318;
        border: 1px solid #252B35;
        border-left: 3px solid #5EEAD4;
        border-radius: 8px;
        padding: 16px 20px;
        margin-bottom: 12px;
        transition: transform 0.15s ease, border-color 0.15s ease;
    }
    .notes-card:hover {
        border-color: #5EEAD4;
        background: #131720;
    }
    .notes-meta {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 8px;
    }
    .notes-topic {
        font-size: 0.9rem;
        font-weight: 700;
        color: #5EEAD4;
        letter-spacing: 0.02em;
        text-transform: uppercase;
    }
    .notes-time {
        font-size: 0.8rem;
        color: #A1AAB8;
        background: #181E27;
        padding: 2px 8px;
        border-radius: 4px;
        font-family: monospace;
        border: 1px solid #252B35;
    }
    .notes-point {
        font-size: 1rem;
        color: #F8FAFC;
        line-height: 1.55;
    }
</style>
""", unsafe_allow_html=True)

db = DatabaseService()

def format_time(seconds):
    if seconds is None:
        return "00:00"
    mins = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{mins:02d}:{secs:02d}"

def render_top_nav():
    st.markdown("""
    <div class="top-nav">
        <div class="top-nav-brand">◈ MeetingIQ <span>AI Meeting Intelligence</span></div>
        <div class="top-nav-links">
            <span>Search</span> <span>Help</span> <span>Settings</span>
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_sidebar():
    st.sidebar.markdown('<div style="font-size: 1.25rem; font-weight: 700; color: #F8FAFC; margin-bottom: 32px;">◈ MeetingIQ</div>', unsafe_allow_html=True)
    
    st.sidebar.markdown('<div style="font-size: 0.75rem; font-weight: 600; color: #667085; letter-spacing: 0.05em; margin-bottom: 8px;">WORKSPACE</div>', unsafe_allow_html=True)
    if st.sidebar.button("＋ New Meeting", use_container_width=True):
        if "loaded_meeting_id" in st.session_state:
            del st.session_state.loaded_meeting_id
            
    st.sidebar.markdown('<div style="font-size: 0.75rem; font-weight: 600; color: #667085; letter-spacing: 0.05em; margin-top: 32px; margin-bottom: 8px;">RECENT MEETINGS</div>', unsafe_allow_html=True)
    
    meetings = db.get_all_meetings()
    
    if not meetings:
        st.sidebar.markdown('<div style="font-size: 0.85rem; color: #A1AAB8; margin-top: 8px;">No meetings yet</div>', unsafe_allow_html=True)
    else:
        today = datetime.now().date()
        yesterday = today - timedelta(days=1)
        
        groups = {"Today": [], "Yesterday": [], "Older": []}
        for m in meetings:
            try:
                m_date = datetime.fromisoformat(m['created_at']).date()
                if m_date == today:
                    groups["Today"].append(m)
                elif m_date == yesterday:
                    groups["Yesterday"].append(m)
                else:
                    groups["Older"].append(m)
            except:
                groups["Older"].append(m)
                
        for group_name, group_meetings in groups.items():
            if group_meetings:
                st.sidebar.markdown(f'<div style="font-size: 0.8rem; color: #667085; margin-top: 16px; margin-bottom: 4px;">{group_name}</div>', unsafe_allow_html=True)
                for m in group_meetings:
                    display_name = m['filename'].replace(".wav", "").replace(".mp3", "")[:25]
                    if st.sidebar.button(display_name, key=f"btn_{m['id']}", use_container_width=True):
                        st.session_state.loaded_meeting_id = m['id']
                        
    st.sidebar.markdown('<div style="font-size: 0.75rem; font-weight: 600; color: #667085; letter-spacing: 0.05em; margin-top: 32px; margin-bottom: 8px;">PERFORMANCE & ACCURACY</div>', unsafe_allow_html=True)
    speed_mode = st.sidebar.selectbox(
        "Analysis Speed Profile",
        options=["⚡ Ultra Fast (~10s)", "🚀 Balanced (~45s)", "🔬 High Accuracy (2-5m)"],
        index=0,
        help="Ultra Fast uses tiny Whisper + gpt-4o-mini + fast speaker detection for sub-15 second results."
    )
    st.session_state.speed_mode = speed_mode

    with st.sidebar.expander("⚙️ Advanced Settings"):
        st.session_state.custom_whisper = st.selectbox("Whisper Model", ["tiny", "base", "small", "medium"], index=0)
        st.session_state.custom_llm = st.selectbox("LLM Model", ["gpt-4o-mini", "gpt-4o"], index=0)
        st.session_state.custom_lang = st.selectbox("Language", ["en (English)", "auto (Auto-detect)"], index=0)
        st.session_state.custom_diarize = st.checkbox("Pyannote Diarization (CPU heavy)", value=("Ultra Fast" not in speed_mode))

    st.sidebar.markdown('<div style="font-size: 0.75rem; font-weight: 600; color: #667085; letter-spacing: 0.05em; margin-top: 32px; margin-bottom: 8px;">ASK MEETING</div>', unsafe_allow_html=True)
    search_query = st.sidebar.text_input("Ask anything across your meetings...", label_visibility="collapsed", placeholder="Search all meetings...")
    if search_query:
        with st.sidebar.status("Searching knowledge base..."):
            search_svc = SearchService()
            full_history = [db.get_meeting(m['id']) for m in meetings]
            answer = search_svc.search_meetings(search_query, full_history)
        st.sidebar.markdown(f"<div style='font-size: 0.9rem; color: #A1AAB8; margin-top: 8px; line-height: 1.5;'>{answer}</div>", unsafe_allow_html=True)



def render_landing_page():
    render_top_nav()
    
    # Hero Section
    st.markdown('<div class="hero-eyebrow">✦ AI MEETING INTELLIGENCE</div>', unsafe_allow_html=True)
    st.markdown('<div class="hero-title">Turn conversations<br>into action.</div>', unsafe_allow_html=True)
    st.markdown('<div class="hero-subtitle">Upload a recording and instantly extract the conversation,<br>decisions, action items, open questions, and speaker insights.</div>', unsafe_allow_html=True)
    
    # Cohesive Upload Experience
    c1, c2, c3 = st.columns([1, 2, 1])
    with c2:
        with st.container(border=True):
            uploaded_file = st.file_uploader("Upload your meeting", type=['mp3', 'wav', 'm4a', 'mp4'], label_visibility="collapsed")
            
            if uploaded_file is not None:
                st.markdown(f"<div style='text-align: center; color: #2DD4BF; font-weight: 600; margin-bottom: 16px;'>✓ Ready to analyze</div>", unsafe_allow_html=True)
                
            selected_mode = st.session_state.get("speed_mode", "⚡ Ultra Fast (~10s)")
            st.markdown(f"<div style='text-align: center; color: #A1AAB8; font-size: 0.85rem; margin-bottom: 12px;'>Profile: <strong style='color: #5EEAD4;'>{selected_mode}</strong></div>", unsafe_allow_html=True)
            analyze_clicked = st.button("Analyze Meeting →", use_container_width=True, type="primary")

    # Handle Processing
    if analyze_clicked:
        if uploaded_file is None:
            st.error("Please select a recording first.")
            return
            
        file_path = UPLOAD_DIR / uploaded_file.name
        with open(file_path, "wb") as f:
            f.write(uploaded_file.getbuffer())

        # Determine settings based on selected speed profile
        selected_mode = st.session_state.get("speed_mode", "⚡ Ultra Fast (~10s)")
        if "Ultra Fast" in selected_mode:
            whisper_model = "tiny"
            fast_decoding = True
            enable_pyannote = False
            llm_model = "gpt-4o-mini"
            language = "en"
        elif "Balanced" in selected_mode:
            whisper_model = "base"
            fast_decoding = True
            enable_pyannote = True
            llm_model = "gpt-4o-mini"
            language = "en"
        else:  # High Accuracy
            whisper_model = "small"
            fast_decoding = False
            enable_pyannote = True
            llm_model = "gpt-4o"
            language = None

        # Apply custom overrides if user modified advanced settings
        if "custom_whisper" in st.session_state:
            whisper_model = st.session_state.custom_whisper
        if "custom_llm" in st.session_state:
            llm_model = st.session_state.custom_llm
        if "custom_lang" in st.session_state:
            lang_val = st.session_state.custom_lang
            language = "en" if "en" in lang_val else None
        if "custom_diarize" in st.session_state:
            enable_pyannote = st.session_state.custom_diarize

        try:
            with st.status(f"Analyzing meeting ({selected_mode})...", expanded=True) as status:
                # ── Step 1: Audio Processing ──────────────────────────────
                st.write("● Processing audio...")
                audio_processor = AudioProcessor()
                processed_audio_path = audio_processor.convert_to_wav(file_path)
                st.write("✓ Audio processed")

                # ── Step 2: Whisper Transcription (optimized) ──────────────
                st.write(f"● Generating transcript (Whisper {whisper_model})...")
                transcription_service = TranscriptionService(
                    model_size=whisper_model,
                    language=language,
                    fast_mode=fast_decoding
                )
                whisper_segments = transcription_service.transcribe(
                    processed_audio_path,
                    language=language,
                    fast_mode=fast_decoding
                )
                st.write(f"✓ Transcript generated ({len(whisper_segments)} segments)")

                # ── Step 3: Speaker Diarization ───────────────────────────
                st.write("● Identifying speakers...")
                diarization_service = DiarizationService(enable_pyannote=enable_pyannote)
                diarization_segments = diarization_service.diarize(
                    processed_audio_path,
                    enable_pyannote=enable_pyannote
                )
                st.write("✓ Speakers identified")

                # ── Step 4: Merge ─────────────────────────────────────────
                merger = TranscriptMerger()
                master_transcript = merger.merge(whisper_segments, diarization_segments)
                formatted_transcript = merger.format_for_llm(master_transcript)

                # ── Step 5: LLM Analysis ──────────────────────────────────
                st.write(f"● Extracting insights ({llm_model})...")
                llm_service = LLMService(default_model=llm_model)
                analysis_results = llm_service.analyze_meeting(
                    formatted_transcript,
                    model_name=llm_model
                )
                st.write("✓ Insights extracted")

                # ── Step 6: Analytics + Save ──────────────────────────────
                st.write("● Saving meeting...")
                analytics_service = AnalyticsService()
                speaker_stats = analytics_service.calculate_speaker_stats(master_transcript)

                meeting_id = db.save_meeting(
                    filename=uploaded_file.name,
                    duration=speaker_stats.get("total_duration_sec", 0.0),
                    analysis=analysis_results,
                    speaker_stats=speaker_stats,
                    master_transcript=master_transcript
                )
                st.write("✓ Meeting saved")

                status.update(label="Analysis Complete", state="complete", expanded=False)


            st.session_state.loaded_meeting_id = meeting_id
            st.rerun()

        except Exception as e:
            st.error(f"Could not complete meeting analysis: {str(e)}")
            with st.expander("Technical details"):
                st.code(traceback.format_exc())
            return

    st.markdown("<br><br>", unsafe_allow_html=True)
    st.markdown("<div style='font-size: 1.2rem; font-weight: 600; color: #F8FAFC; text-align: center; margin-bottom: 32px;'>Everything you need after the meeting.</div>", unsafe_allow_html=True)
    
    # Feature Cards with Mini Previews
    f1, f2, f3, f4, f5 = st.columns(5)
    with f1:
        st.markdown("""
        <div class="feature-card">
            <div class="feature-header"><span style="color:#5EEAD4">◉</span> Transcript</div>
            <div class="feature-desc">Speaker-separated conversation.</div>
            <div class="feature-preview">
                <span style="color:#5EEAD4">SPK 01</span> <span style="float:right">00:04</span><br>
                <span style="color:#F8FAFC">Good morning everyone...</span>
            </div>
        </div>
        """, unsafe_allow_html=True)
    with f2:
        st.markdown("""
        <div class="feature-card">
            <div class="feature-header"><span style="color:#38BDF8">📋</span> Key Notes</div>
            <div class="feature-desc">Short, understandable takeaways.</div>
            <div class="feature-preview">
                <span style="color:#38BDF8">📌 ROADMAP</span> <span style="float:right">00:12</span><br>
                <span style="color:#F8FAFC">Target Q3 beta launch...</span>
            </div>
        </div>
        """, unsafe_allow_html=True)
    with f3:
        st.markdown("""
        <div class="feature-card">
            <div class="feature-header"><span style="color:#34D399">✓</span> Decisions</div>
            <div class="feature-desc">Know what the team agreed on.</div>
            <div class="feature-preview">
                <span style="color:#34D399">✓</span> Launch target: October
            </div>
        </div>
        """, unsafe_allow_html=True)
    with f4:
        st.markdown("""
        <div class="feature-card">
            <div class="feature-header"><span style="color:#3B82F6">→</span> Action Items</div>
            <div class="feature-desc">Turn discussion into ownership.</div>
            <div class="feature-preview">
                <span style="color:#F8FAFC">Marketing requirements</span><br>
                Owner: Sarah
            </div>
        </div>
        """, unsafe_allow_html=True)
    with f5:
        st.markdown("""
        <div class="feature-card">
            <div class="feature-header"><span style="color:#FBBF24">◌</span> Insights</div>
            <div class="feature-desc">Understand participation.</div>
            <div class="feature-preview">
                4 speakers<br>42 min<br>Sentiment Analysis
            </div>
        </div>
        """, unsafe_allow_html=True)
        
    # Quick Insights
    stats = db.get_global_stats()
    if stats["meetings"] > 0:
        st.markdown("<br><br>", unsafe_allow_html=True)
        q1, q2, q3, q4 = st.columns(4)
        with q1:
            with st.container(border=True):
                st.metric("Meetings", stats["meetings"])
        with q2:
            with st.container(border=True):
                st.metric("Action Items", stats["actions"])
        with q3:
            with st.container(border=True):
                st.metric("Decisions", stats["decisions"])
        with q4:
            with st.container(border=True):
                st.metric("Speakers", stats["speakers"])

def render_dashboard(analysis_results, master_transcript, speaker_stats, meeting_filename, created_at, duration):
    render_top_nav()
    
    num_speakers = len(speaker_stats.get("speaker_stats", []))
    dur_str = format_time(duration)
    date_str = created_at[:10] if created_at else "Unknown Date"
    
    # Header
    st.markdown(f'<div class="meeting-header-title">{meeting_filename}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="meeting-header-meta">{date_str} &nbsp;·&nbsp; {dur_str} min &nbsp;·&nbsp; {num_speakers} speakers</div>', unsafe_allow_html=True)
    st.markdown('<div class="status-badge">✓ Analyzed</div><br><br>', unsafe_allow_html=True)
    
    # Tabs - Key Notes placed right next to Transcript
    t_over, t_trans, t_notes, t_dec, t_act, t_q, t_anal, t_ask, t_email = st.tabs([
        "Overview", "Transcript", "Key Notes", "Decisions", "Actions", "Questions", "Analytics", "Ask Meeting", "Follow-up"
    ])
    
    # Overview
    with t_over:
        num_dec = len(analysis_results.get("decisions", []))
        num_act = len(analysis_results.get("action_items", []))
        
        m1, m2, m3, m4 = st.columns(4)
        with m1:
            st.metric("Duration", f"{dur_str} min")
        with m2:
            st.metric("Speakers", num_speakers)
        with m3:
            st.metric("Decisions", num_dec)
        with m4:
            st.metric("Actions", num_act)
            
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("<div style='color: #667085; font-size: 0.85rem; font-weight: 600; margin-bottom: 8px;'>AI SUMMARY</div>", unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown(f"<div style='color: #F8FAFC; font-size: 1.05rem; line-height: 1.6;'>{analysis_results.get('summary', 'No summary available.')}</div>", unsafe_allow_html=True)
            
        st.markdown("<br>", unsafe_allow_html=True)
        col_d, col_a = st.columns(2)
        with col_d:
            st.markdown("<div style='color: #667085; font-size: 0.85rem; font-weight: 600; margin-bottom: 12px;'>DECISIONS</div>", unsafe_allow_html=True)
            for d in analysis_results.get("decisions", []):
                with st.container(border=True):
                    st.markdown(f"<div style='color: #F8FAFC; font-size: 1rem;'><span style='color: #34D399; margin-right: 8px;'>✓</span> {d.get('decision', 'Unknown')}</div>", unsafe_allow_html=True)
        with col_a:
            st.markdown("<div style='color: #667085; font-size: 0.85rem; font-weight: 600; margin-bottom: 12px;'>ACTION ITEMS</div>", unsafe_allow_html=True)
            for a in analysis_results.get("action_items", []):
                with st.container(border=True):
                    st.markdown(f"""
                    <div style='color: #F8FAFC; font-size: 1rem; margin-bottom: 8px;'><span style='color: #5EEAD4; margin-right: 8px;'>→</span> {a.get('task', 'Unknown')}</div>
                    <div style='color: #A1AAB8; font-size: 0.85rem; display: flex; gap: 16px; padding-left: 24px;'>
                        <div>Owner: <span style='color: #F8FAFC;'>{a.get('owner', 'Unassigned')}</span></div>
                        <div>Due: <span style='color: #F8FAFC;'>{a.get('deadline', 'No deadline')}</span></div>
                    </div>
                    """, unsafe_allow_html=True)
                
    # Transcript
    with t_trans:
        st.markdown("""
        <div class="notes-banner">
            <div>💡 <strong>Need a quick overview of this video?</strong> Check out the <strong>Key Notes</strong> tab next to this one for short, digestible takeaways.</div>
        </div>
        """, unsafe_allow_html=True)
        st.markdown('<div class="transcript-container">', unsafe_allow_html=True)
        for segment in master_transcript:
            spk = segment.get("speaker", "Unknown")
            ts = format_time(segment.get("start", 0))
            txt = segment.get("text", "")
            st.markdown(f"""
            <div class="transcript-row">
                <div class="transcript-meta">
                    <span class="transcript-spk">{spk}</span>
                    <span class="transcript-time">{ts}</span>
                </div>
                <div class="transcript-text">{txt}</div>
            </div>
            """, unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

    # Key Notes (Short & Understandable Overview next to Transcript)
    with t_notes:
        st.markdown("<br>", unsafe_allow_html=True)
        
        # Retrieve or auto-generate key_notes from transcript
        key_notes = analysis_results.get("key_notes")
        if not key_notes:
            merger = TranscriptMerger()
            fmt_transcript = merger.format_for_llm(master_transcript)
            llm_svc = LLMService()
            key_notes = llm_svc.generate_quick_notes(fmt_transcript)
            analysis_results["key_notes"] = key_notes
            loaded_id = st.session_state.get("loaded_meeting_id")
            if loaded_id:
                db.update_meeting_analysis(loaded_id, analysis_results)

        # Header with actions
        col_hdr, col_btn = st.columns([3, 1])
        with col_hdr:
            st.markdown("<div style='color: #F8FAFC; font-size: 1.35rem; font-weight: 700; letter-spacing: -0.01em;'>📋 Key Notes & Video Overview</div>", unsafe_allow_html=True)
            st.markdown("<div style='color: #A1AAB8; font-size: 0.9rem; margin-top: 4px;'>Short, understandable bullet points extracted directly from the transcript so you can quickly review the video without reading the entire conversation.</div>", unsafe_allow_html=True)
        
        with col_btn:
            if st.button("🔄 Refresh Notes", key="refresh_notes_btn", use_container_width=True):
                with st.spinner("Re-generating notes from transcript..."):
                    merger = TranscriptMerger()
                    fmt_transcript = merger.format_for_llm(master_transcript)
                    llm_svc = LLMService()
                    key_notes = llm_svc.generate_quick_notes(fmt_transcript)
                    analysis_results["key_notes"] = key_notes
                    loaded_id = st.session_state.get("loaded_meeting_id")
                    if loaded_id:
                        db.update_meeting_analysis(loaded_id, analysis_results)
                    st.rerun()

        st.markdown("<br>", unsafe_allow_html=True)

        # Quick summary stats
        kn1, kn2, kn3 = st.columns(3)
        with kn1:
            with st.container(border=True):
                st.metric("Key Takeaways", len(key_notes))
        with kn2:
            with st.container(border=True):
                read_time = max(1, round(len(key_notes) * 0.5))
                st.metric("Quick Read Time", f"~{read_time} min")
        with kn3:
            with st.container(border=True):
                st.metric("Video Length", f"{dur_str} min")

        st.markdown("<br>", unsafe_allow_html=True)

        # Search filter
        search_kw = st.text_input("Filter notes by keyword or topic...", placeholder="Type to filter notes...", label_visibility="collapsed", key="search_notes_kw")

        # Build markdown for export/copy
        export_md = f"# Key Notes — {meeting_filename}\n\n"
        for n in key_notes:
            export_md += f"- **[{n.get('timestamp', '00:00')}] {n.get('topic', 'Topic')}**: {n.get('point', '')}\n"

        # Filtered list
        visible_notes = [
            n for n in key_notes
            if not search_kw or (search_kw.lower() in n.get("topic", "").lower() or search_kw.lower() in n.get("point", "").lower())
        ]

        if not visible_notes:
            st.info("No notes matching your search filter.")
        else:
            for note in visible_notes:
                topic = note.get("topic", "Key Point")
                point = note.get("point", "")
                ts = note.get("timestamp", "00:00")
                st.markdown(f"""
                <div class="notes-card">
                    <div class="notes-meta">
                        <span class="notes-topic">📌 {topic}</span>
                        <span class="notes-time">⏱ {ts}</span>
                    </div>
                    <div class="notes-point">{point}</div>
                </div>
                """, unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        with st.expander("📄 Export / Copy All Notes (Markdown)"):
            st.code(export_md, language="markdown")

                
    # Decisions
    with t_dec:
        st.markdown("<br>", unsafe_allow_html=True)
        decisions = analysis_results.get("decisions", [])
        for i, d in enumerate(decisions):
            with st.container(border=True):
                st.markdown(f"<div style='color: #667085; font-size: 0.85rem; font-weight: 600; margin-bottom: 8px;'>{str(i+1).zfill(2)}</div>", unsafe_allow_html=True)
                st.markdown(f"<div style='color: #F8FAFC; font-weight: 600; font-size: 1.15rem; margin-bottom: 8px;'>{d.get('decision', 'Unknown')}</div>", unsafe_allow_html=True)
                st.markdown(f"<div style='color: #A1AAB8; font-size: 0.95rem;'>Source context: Proposed by {d.get('speaker', 'Unknown')}</div>", unsafe_allow_html=True)
                
    # Actions
    with t_act:
        st.markdown("<br>", unsafe_allow_html=True)
        actions = analysis_results.get("action_items", [])
        if actions:
            df = pd.DataFrame(actions)
            if "status" not in df.columns:
                df["status"] = "OPEN"
            display_cols = ["task", "owner", "deadline", "status"]
            st.dataframe(df[[c for c in display_cols if c in df.columns]], use_container_width=True, hide_index=True)
            
    # Questions
    with t_q:
        st.markdown("<br>", unsafe_allow_html=True)
        questions = analysis_results.get("open_questions", [])
        for q in questions:
            with st.container(border=True):
                st.markdown(f"<div style='color: #FBBF24; font-size: 1.25rem; font-weight: 700; margin-bottom: 8px;'>?</div>", unsafe_allow_html=True)
                st.markdown(f"<div style='color: #F8FAFC; font-weight: 600; font-size: 1.15rem; margin-bottom: 12px;'>{q.get('question', 'Unknown')}</div>", unsafe_allow_html=True)
                st.markdown(f"<div style='color: #667085; font-size: 0.85rem;'>Status: Open &nbsp;·&nbsp; Source: {q.get('timestamp', 'Unknown')}</div>", unsafe_allow_html=True)
                
    # Analytics
    with t_anal:
        st.markdown("<br>", unsafe_allow_html=True)
        stats = speaker_stats.get("speaker_stats", [])
        if stats:
            a1, a2, a3, a4 = st.columns(4)
            with a1:
                with st.container(border=True):
                    st.metric("Total Speakers", len(stats))
            with a2:
                with st.container(border=True):
                    st.metric("Total Talk Time", format_time(duration))
            with a3:
                with st.container(border=True):
                    st.metric("Total Turns", sum(s.get('turns', 0) for s in stats))
            with a4:
                with st.container(border=True):
                    most_active = max(stats, key=lambda x: x.get('talk_time_sec', 0)) if stats else {}
                    st.metric("Most Active", most_active.get('speaker', 'None'))
                    
            st.markdown("<br><div style='color: #A1AAB8; font-weight: 600; font-size: 0.9rem; margin-bottom: 16px;'>TALK TIME</div>", unsafe_allow_html=True)
            df_stats = pd.DataFrame(stats)
            fig = px.bar(df_stats, x='speaker', y='talk_time_sec', color_discrete_sequence=['#5EEAD4'])
            fig.update_layout(
                paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', 
                font_color='#F8FAFC', margin=dict(t=0, b=0, l=0, r=0)
            )
            st.plotly_chart(fig, use_container_width=True)
            
            st.markdown("<div style='color: #A1AAB8; font-weight: 600; font-size: 0.9rem; margin-bottom: 16px; margin-top: 32px;'>SENTIMENT</div>", unsafe_allow_html=True)
            sentiments = analysis_results.get("speaker_sentiment", [])
            if sentiments:
                st.dataframe(pd.DataFrame(sentiments), use_container_width=True, hide_index=True)
            
    # Ask Meeting
    with t_ask:
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("<div style='color: #F8FAFC; font-size: 1.5rem; font-weight: 600; letter-spacing: -0.02em;'>Ask Meeting</div>", unsafe_allow_html=True)
        st.markdown("<div style='color: #A1AAB8; font-size: 1.05rem; margin-bottom: 32px;'>Ask questions across all your meetings.</div>", unsafe_allow_html=True)
        
        search_query = st.text_input("What would you like to know?", placeholder="Summarize all product meetings...")
        if st.button("Ask AI", type="primary"):
            if search_query:
                with st.spinner("Searching knowledge base..."):
                    search_svc = SearchService()
                    all_m = db.get_all_meetings()
                    full_history = [db.get_meeting(m['id']) for m in all_m]
                    answer = search_svc.search_meetings(search_query, full_history)
                st.markdown("<br><div style='color: #667085; font-size: 0.85rem; font-weight: 600; margin-bottom: 8px;'>AI ANSWER</div>", unsafe_allow_html=True)
                with st.container(border=True):
                    st.markdown(f"<div style='color: #F8FAFC; font-size: 1.05rem; line-height: 1.6;'>{answer}</div>", unsafe_allow_html=True)

    # Follow-up Email
    with t_email:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Generate Follow-up Email", type="primary"):
            with st.spinner("Drafting professional email..."):
                email_svc = EmailService()
                draft = email_svc.generate_followup_email(analysis_results)
                
            st.markdown("<br>", unsafe_allow_html=True)
            with st.container(border=True):
                st.markdown("<div style='color: #A1AAB8; font-size: 0.95rem; margin-bottom: 8px;'>Subject:</div>", unsafe_allow_html=True)
                st.markdown(f"<div style='color: #F8FAFC; font-weight: 600; font-size: 1.15rem; border-bottom: 1px solid #252B35; padding-bottom: 16px; margin-bottom: 16px;'>{meeting_filename} — Meeting Follow-up</div>", unsafe_allow_html=True)
                st.markdown("<div style='color: #A1AAB8; font-size: 0.95rem; margin-bottom: 16px;'>To: <span style='color: #F8FAFC; margin-left: 8px;'>Team</span></div>", unsafe_allow_html=True)
                st.text_area("Email Body", draft, height=400, label_visibility="collapsed")

def main():
    # ── Dependency validation — runs before any processing ───────────────────
    env = validate_dependencies()
    if not env["ok"]:
        st.error("MeetingIQ — Startup Error")
        for err in env["errors"]:
            st.warning(err)
        st.stop()
    # ── All good: log discovered paths ─────────────────────────────────────
    print(f"[MeetingIQ] FFmpeg: {env['ffmpeg']}")
    # ────────────────────────────────────────────────────────────────────────

    render_sidebar()
    
    if "loaded_meeting_id" in st.session_state:
        m_id = st.session_state.loaded_meeting_id
        past_meeting = db.get_meeting(m_id)
        if past_meeting:
            render_dashboard(
                past_meeting["raw_analysis"], 
                past_meeting["master_transcript"], 
                past_meeting["speaker_stats"],
                past_meeting["filename"],
                past_meeting["created_at"],
                past_meeting["duration_sec"]
            )
        else:
            render_landing_page()
    else:
        render_landing_page()

if __name__ == "__main__":
    main()
