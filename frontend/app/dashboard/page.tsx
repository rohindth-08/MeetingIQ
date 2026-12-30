"use client";

import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
} from "react";
import Link from "next/link";

type Meeting = {
  id: string;
  filename: string;
  file_size: number;
  status: string;
  error_message: string | null;
  diarization_status: string;
  duration_seconds: number | null;
  has_transcript: boolean;
  has_analysis: boolean;
  created_at: string;
};

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";
const MAX_UPLOAD_BYTES = 5 * 1024 * 1024 * 1024; // 5 GiB (5,368,709,120 bytes)
const ALLOWED_EXTENSIONS = [".wav", ".mp3", ".m4a", ".mp4", ".mpeg", ".mpga", ".webm", ".ogg"];

function readableSize(bytes: number) {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

function readableDuration(seconds: number | null) {
  if (seconds == null || seconds <= 0) return null;
  const total = Math.floor(seconds);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  if (h > 0) return `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

function hasAllowedExtension(filename: string) {
  const lower = filename.toLowerCase();
  return ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext));
}

function statusBadgeClass(status: string) {
  if (status === "completed") return "badge badge-success";
  if (status === "queued" || status === "processing") return "badge badge-info";
  if (status === "uploaded") return "badge badge-warn";
  if (status === "failed") return "badge badge-danger";
  return "badge";
}

function stageLabel(done: boolean, status: string, name: string) {
  if (done) return { text: `${name}: ready`, cls: "badge badge-success" };
  if (status === "processing") return { text: `${name}: running`, cls: "badge badge-info" };
  if (status === "failed") return { text: `${name}: failed`, cls: "badge badge-danger" };
  return { text: `${name}: pending`, cls: "badge" };
}

export default function DashboardPage() {
  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [uploadLabel, setUploadLabel] = useState("");
  const [dragActive, setDragActive] = useState(false);
  const [retryingId, setRetryingId] = useState<string | null>(null);
  const [error, setError] = useState("");
  const activeXhrRef = useRef<XMLHttpRequest | null>(null);

  const refresh = useCallback(async () => {
    try {
      const response = await fetch(`${API_BASE}/meetings`, { cache: "no-store" });
      if (!response.ok) throw new Error(`API returned ${response.status}`);
      setMeetings(await response.json());
      setError("");
    } catch {
      setError("Could not connect to the MeetingIQ API. Start the backend and try again.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    if (!meetings.some((meeting) => meeting.status === "queued" || meeting.status === "processing")) {
      return;
    }
    const interval = window.setInterval(() => void refresh(), 4000);
    return () => window.clearInterval(interval);
  }, [meetings, refresh]);

  useEffect(() => {
    return () => {
      activeXhrRef.current?.abort();
    };
  }, []);

  function cancelUpload() {
    activeXhrRef.current?.abort();
  }

  function startUpload(file: File) {
    if (uploading) return;
    if (!hasAllowedExtension(file.name)) {
      setError(`Unsupported recording format. Allowed formats: ${ALLOWED_EXTENSIONS.join(", ")}.`);
      return;
    }
    if (file.size === 0) {
      setError("The selected recording is empty.");
      return;
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      setError(`Recording exceeds the maximum upload size of 5 GB (${readableSize(file.size)} selected).`);
      return;
    }

    setUploading(true);
    setUploadProgress(0);
    setUploadLabel(`0% · 0 KB / ${readableSize(file.size)} · ${file.name}`);
    setError("");

    const form = new FormData();
    form.append("file", file);

    // XMLHttpRequest streams FormData directly from disk and exposes upload progress for large files.
    const xhr = new XMLHttpRequest();
    activeXhrRef.current = xhr;
    xhr.open("POST", `${API_BASE}/meetings/upload`);

    xhr.upload.onprogress = (progressEvent) => {
      if (!progressEvent.lengthComputable) return;
      const percent = Math.min(100, Math.round((progressEvent.loaded / progressEvent.total) * 100));
      setUploadProgress(percent);
      setUploadLabel(
        `${percent}% · ${readableSize(progressEvent.loaded)} / ${readableSize(progressEvent.total)} · ${file.name}`,
      );
    };

    xhr.onload = () => {
      activeXhrRef.current = null;
      setUploading(false);
      setUploadProgress(null);
      setUploadLabel("");

      if (xhr.status >= 200 && xhr.status < 300) {
        void refresh();
        return;
      }

      let message = `Upload failed (HTTP ${xhr.status}).`;
      try {
        const parsed = JSON.parse(xhr.responseText);
        if (parsed && typeof parsed.detail === "string") {
          message = parsed.detail;
        }
      } catch {
        if (xhr.status === 413) {
          message = "Recording exceeds the maximum upload size of 5 GB.";
        }
      }
      setError(message);
    };

    xhr.onerror = () => {
      activeXhrRef.current = null;
      setUploading(false);
      setUploadProgress(null);
      setUploadLabel("");
      setError("Upload failed due to a network or server error.");
    };

    xhr.onabort = () => {
      activeXhrRef.current = null;
      setUploading(false);
      setUploadProgress(null);
      setUploadLabel("");
      setError("Upload cancelled.");
    };

    xhr.send(form);
  }

  function handleFileInput(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (file) startUpload(file);
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragActive(false);
    const file = event.dataTransfer.files?.[0];
    if (file) startUpload(file);
  }

  async function retryMeeting(meetingId: string) {
    setRetryingId(meetingId);
    setError("");
    try {
      const response = await fetch(`${API_BASE}/meetings/${encodeURIComponent(meetingId)}/retry`, {
        method: "POST",
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "Retry failed.");
      await refresh();
    } catch (retryError) {
      setError(retryError instanceof Error ? retryError.message : "Retry failed.");
    } finally {
      setRetryingId(null);
    }
  }

  const completedCount = meetings.filter((m) => m.status === "completed").length;
  const activeCount = meetings.filter((m) => m.status === "queued" || m.status === "processing").length;
  const attentionCount = meetings.filter((m) => m.status === "failed" || m.status === "uploaded").length;

  return (
    <main className="shell" style={{ paddingBottom: 64 }}>
      <nav className="topbar" aria-label="Primary navigation">
        <Link href="/" className="brand">
          <span className="brand-mark">◈</span> MeetingIQ
        </Link>
        <div className="nav-links">
          <Link href="/dashboard" className="nav-link nav-link-active">Dashboard</Link>
          <Link href="/dashboard/search" className="nav-link">Search</Link>
          <a href="http://localhost:8000/docs" className="nav-link">API Docs ↗</a>
        </div>
      </nav>

      <header style={{ marginBottom: 24 }}>
        <p className="eyebrow">Workspace</p>
        <h1 className="page-title">Meeting dashboard</h1>
        <p className="muted" style={{ margin: 0 }}>
          Upload audio or video recordings, track transcription and Gemini AI analysis, and search insights across meetings.
        </p>
      </header>

      <section className="stats-grid" aria-label="Meeting statistics">
        <div className="panel stat-card">
          <div className="stat-label">Total meetings</div>
          <div className="stat-value">{meetings.length}</div>
        </div>
        <div className="panel stat-card">
          <div className="stat-label">Completed</div>
          <div className="stat-value" style={{ color: "var(--accent)" }}>{completedCount}</div>
        </div>
        <div className="panel stat-card">
          <div className="stat-label">In progress</div>
          <div className="stat-value" style={{ color: "var(--info)" }}>{activeCount}</div>
        </div>
        <div className="panel stat-card">
          <div className="stat-label">Needs attention</div>
          <div className="stat-value" style={{ color: attentionCount > 0 ? "var(--warn)" : "var(--muted)" }}>{attentionCount}</div>
        </div>
      </section>

      <section className="panel section-card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: 12, flexWrap: "wrap", marginBottom: 14 }}>
          <h2 className="section-title" style={{ margin: 0 }}>Add a recording</h2>
          <span className="badge badge-success">Max 5 GB</span>
        </div>

        <div
          className={`dropzone ${dragActive ? "dropzone-active" : ""}`}
          onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
          onDragLeave={() => setDragActive(false)}
          onDrop={handleDrop}
        >
          <div>
            <p style={{ margin: 0, fontWeight: 700 }}>
              {uploading ? "Uploading recording…" : "Drop a recording here, or choose a file"}
            </p>
            <p className="muted" style={{ margin: "6px 0 0", fontSize: 13 }}>
              WAV, MP3, M4A, MP4, MPEG, MPGA, WebM or OGG · Streamed directly to disk · Maximum 5 GB
            </p>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <label className="btn btn-primary" style={{ cursor: uploading ? "wait" : "pointer", opacity: uploading ? 0.7 : 1 }}>
              {uploading ? "Uploading…" : "Choose recording"}
              <input
                type="file"
                accept=".wav,.mp3,.m4a,.mp4,.mpeg,.mpga,.webm,.ogg,audio/*,video/mp4"
                disabled={uploading}
                onChange={handleFileInput}
                style={{ display: "none" }}
              />
            </label>
            {uploading && (
              <button type="button" className="btn btn-secondary" onClick={cancelUpload}>
                Cancel
              </button>
            )}
          </div>
        </div>

        {uploading && uploadProgress !== null && (
          <div>
            <div
              className="progress-track"
              role="progressbar"
              aria-valuenow={uploadProgress}
              aria-valuemin={0}
              aria-valuemax={100}
            >
              <div className="progress-fill" style={{ width: `${uploadProgress}%` }} />
            </div>
            <p className="muted" style={{ fontSize: 12, margin: "8px 0 0" }}>{uploadLabel}</p>
          </div>
        )}
      </section>

      {error && (
        <div role="alert" className="alert" style={{ marginBottom: 18 }}>
          {error}
        </div>
      )}

      <section className="panel section-card">
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, flexWrap: "wrap", marginBottom: 8 }}>
          <div>
            <h2 className="section-title" style={{ margin: 0 }}>Recent meetings</h2>
            <p className="muted" style={{ fontSize: 13, margin: "4px 0 0" }}>
              Your processed meeting library
            </p>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <Link href="/dashboard/search" className="btn btn-secondary btn-sm">
              Ask across meetings →
            </Link>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => { setLoading(true); void refresh(); }}
            >
              Refresh
            </button>
          </div>
        </div>

        {loading ? (
          <p className="muted" style={{ marginTop: 20 }}>Loading meetings…</p>
        ) : meetings.length === 0 ? (
          <p className="muted" style={{ marginTop: 20 }}>No recordings uploaded yet. Upload your first recording above to get started.</p>
        ) : (
          <div style={{ marginTop: 12 }}>
            {meetings.map((meeting) => {
              const transcriptStage = stageLabel(meeting.has_transcript, meeting.status, "Transcript");
              const analysisStage = stageLabel(meeting.has_analysis, meeting.status, "Analysis");
              const duration = readableDuration(meeting.duration_seconds);
              const canRetry = meeting.status === "failed" || meeting.status === "uploaded";

              return (
                <article key={meeting.id} className="meeting-row">
                  <div style={{ minWidth: 0, flex: 1 }}>
                    <Link
                      href={`/dashboard/${meeting.id}`}
                      style={{ display: "inline-block", overflowWrap: "anywhere", color: "var(--accent)", fontWeight: 700, fontSize: 16 }}
                    >
                      {meeting.filename}
                    </Link>
                    <p className="muted" style={{ fontSize: 12, margin: "5px 0 0" }}>
                      {readableSize(meeting.file_size)}
                      {duration ? ` · ${duration}` : ""}
                      {` · ${new Date(meeting.created_at).toLocaleString()}`}
                    </p>
                    <div className="meeting-meta">
                      <span className={transcriptStage.cls}>{transcriptStage.text}</span>
                      <span className={analysisStage.cls}>{analysisStage.text}</span>
                      <span className="badge">Diarization: {meeting.diarization_status}</span>
                    </div>
                    {meeting.error_message && (
                      <p className="alert alert-warn" style={{ margin: "10px 0 0", padding: "8px 12px", fontSize: 12 }}>
                        {meeting.error_message}
                      </p>
                    )}
                  </div>

                  <div style={{ display: "flex", alignItems: "center", gap: 8, flexShrink: 0 }}>
                    <span className={statusBadgeClass(meeting.status)}>{meeting.status}</span>
                    {canRetry && (
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        disabled={retryingId === meeting.id}
                        onClick={() => void retryMeeting(meeting.id)}
                      >
                        {retryingId === meeting.id ? "Retrying…" : "Retry"}
                      </button>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </main>
  );
}
