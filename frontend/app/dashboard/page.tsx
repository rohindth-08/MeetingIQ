"use client";

import { useCallback, useEffect, useState, type ChangeEvent } from "react";
import Link from "next/link";

type Meeting = {
  id: string;
  filename: string;
  file_size: number;
  status: string;
  error_message: string | null;
  diarization_status: string;
  created_at: string;
};

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

function readableSize(bytes: number) {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function DashboardPage() {
  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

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

  async function uploadRecording(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError("");
    const form = new FormData();
    form.append("file", file);
    try {
      const response = await fetch(`${API_BASE}/meetings/upload`, {
        method: "POST",
        body: form,
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail ?? "Upload failed.");
      await refresh();
    } catch (uploadError) {
      setError(uploadError instanceof Error ? uploadError.message : "Upload failed.");
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  }

  return (
    <main className="shell" style={{ paddingTop: 36, paddingBottom: 64 }}>
      <Link href="/" className="muted">← MeetingIQ home</Link>
      <header style={{ margin: "42px 0 28px" }}>
        <p style={{ color: "var(--accent)", fontSize: 12, letterSpacing: ".14em", fontWeight: 700 }}>WORKSPACE</p>
        <h1 style={{ fontSize: 42, letterSpacing: "-.04em", margin: "10px 0" }}>Meeting dashboard</h1>
        <p className="muted">Upload recordings and follow their processing status.</p>
      </header>

      <section className="panel" style={{ padding: 24, marginBottom: 20 }}>
        <h2 style={{ marginTop: 0 }}>Add a recording</h2>
        <p className="muted">WAV, MP3, M4A, MP4, MPEG, WebM or OGG · Maximum 25 MB</p>
        <label style={{ display: "inline-flex", alignItems: "center", gap: 10, background: "var(--accent)", color: "#07131a", padding: "12px 16px", borderRadius: 10, fontWeight: 700, cursor: uploading ? "wait" : "pointer" }}>
          {uploading ? "Uploading…" : "Choose recording"}
          <input
            type="file"
            accept=".wav,.mp3,.m4a,.mp4,.mpeg,.mpga,.webm,.ogg,audio/*,video/mp4"
            disabled={uploading}
            onChange={uploadRecording}
            style={{ display: "none" }}
          />
        </label>
      </section>

      {error && <p role="alert" style={{ color: "#ff9b9b", marginBottom: 18 }}>{error}</p>}

      <section className="panel" style={{ padding: 24 }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12 }}>
          <div><h2 style={{ margin: 0 }}>Recent meetings</h2><p className="muted" style={{ fontSize: 13, margin: "5px 0 0" }}>Your processed meeting library</p></div>
          <Link href="/dashboard/search" style={{ color: "var(--accent)", fontWeight: 700, marginLeft: "auto" }}>Ask across meetings →</Link>\n          <button onClick={() => { setLoading(true); void refresh(); }} style={{ border: "1px solid #34415a", background: "transparent", color: "var(--foreground)", borderRadius: 8, padding: "8px 12px", cursor: "pointer" }}>
            Refresh
          </button>
        </div>
        {loading ? (
          <p className="muted">Loading meetings…</p>
        ) : meetings.length === 0 ? (
          <p className="muted" style={{ marginTop: 24 }}>No recordings uploaded yet.</p>
        ) : (
          <div style={{ marginTop: 18 }}>
            {meetings.map((meeting) => (
              <article key={meeting.id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 16, padding: "16px 0", borderTop: "1px solid #253149" }}>
                <div style={{ minWidth: 0 }}>
                  <Link href={`/dashboard/${meeting.id}`} style={{ display: "block", overflowWrap: "anywhere", color: "var(--accent)", fontWeight: 700 }}>{meeting.filename}</Link>
                  <span className="muted" style={{ fontSize: 12 }}>{readableSize(meeting.file_size)} · {new Date(meeting.created_at).toLocaleString()} · diarization: {meeting.diarization_status}</span>
                  {meeting.error_message && <p style={{ color: "#f4bd78", fontSize: 12, margin: "6px 0 0" }}>{meeting.error_message}</p>}
                </div>
                <span style={{ color: meeting.status === "failed" ? "#ff9b9b" : "var(--accent)", fontSize: 12, textTransform: "uppercase", whiteSpace: "nowrap" }}>
                  {meeting.status}
                </span>
              </article>
            ))}
          </div>
        )}
      </section>
    </main>
  );
}
