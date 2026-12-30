"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { useParams } from "next/navigation";

type Meeting = {
  id: string;
  filename: string;
  status: string;
  diarization_status: string;
  file_size: number;
  duration_seconds: number | null;
  error_message: string | null;
  has_transcript: boolean;
  has_analysis: boolean;
  created_at: string;
};

type Segment = { start: number; end: number; speaker: string; text: string };
type Analysis = {
  summary?: string;
  key_notes?: Array<{ topic?: string; point?: string; timestamp?: string; speaker?: string }>;
  decisions?: Array<{ decision?: string; speaker?: string; timestamp?: string; evidence?: string }>;
  action_items?: Array<{ task?: string; owner?: string; deadline?: string | null; timestamp?: string; priority?: string }>;
  open_questions?: Array<{ question?: string; timestamp?: string; speaker?: string }>;
};

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

function stamp(seconds: number) {
  const safe = Math.max(0, Math.floor(seconds || 0));
  return `${String(Math.floor(safe / 60)).padStart(2, "0")}:${String(safe % 60).padStart(2, "0")}`;
}

function readableSize(bytes: number) {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

function statusBadgeClass(status: string) {
  if (status === "completed") return "badge badge-success";
  if (status === "queued" || status === "processing") return "badge badge-info";
  if (status === "uploaded") return "badge badge-warn";
  if (status === "failed") return "badge badge-danger";
  return "badge";
}

function Section({ title, count, children }: { title: string; count?: number; children: ReactNode }) {
  return (
    <section className="panel section-card">
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, marginBottom: 14 }}>
        <h2 className="section-title" style={{ margin: 0 }}>{title}</h2>
        {typeof count === "number" && <span className="badge">{count}</span>}
      </div>
      {children}
    </section>
  );
}

export default function MeetingDetailPage() {
  const params = useParams<{ meetingId: string }>();
  const meetingId = params.meetingId;
  const [meeting, setMeeting] = useState<Meeting | null>(null);
  const [segments, setSegments] = useState<Segment[]>([]);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [loading, setLoading] = useState(true);
  const [retrying, setRetrying] = useState(false);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      const response = await fetch(`${API_BASE}/meetings/${encodeURIComponent(meetingId)}`, { cache: "no-store" });
      if (!response.ok) throw new Error(response.status === 404 ? "Meeting not found." : "Could not load meeting.");
      const current: Meeting = await response.json();
      setMeeting(current);
      setError("");

      if (current.has_transcript || current.status === "completed") {
        const transcriptResponse = await fetch(`${API_BASE}/meetings/${encodeURIComponent(meetingId)}/transcript`, { cache: "no-store" });
        if (transcriptResponse.ok) {
          const transcript = await transcriptResponse.json();
          setSegments(transcript.segments ?? []);
        }
      }
      if (current.has_analysis || current.status === "completed") {
        const analysisResponse = await fetch(`${API_BASE}/meetings/${encodeURIComponent(meetingId)}/analysis`, { cache: "no-store" });
        if (analysisResponse.ok) {
          const result = await analysisResponse.json();
          setAnalysis(result.analysis ?? null);
        }
      }
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Unable to load meeting.");
    } finally {
      setLoading(false);
    }
  }, [meetingId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    if (!segments.length || !window.location.hash.startsWith("#segment-")) return;
    const target = window.location.hash.slice(1);
    window.setTimeout(() => document.getElementById(target)?.scrollIntoView({ behavior: "smooth", block: "center" }), 100);
  }, [segments]);

  useEffect(() => {
    if (!meeting || !["queued", "processing"].includes(meeting.status)) return;
    const timer = window.setInterval(() => void refresh(), 4000);
    return () => window.clearInterval(timer);
  }, [meeting, refresh]);

  async function retryProcessing() {
    setRetrying(true);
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
      setRetrying(false);
    }
  }

  const nav = (
    <nav className="topbar" aria-label="Primary navigation">
      <Link href="/" className="brand">
        <span className="brand-mark">◈</span> MeetingIQ
      </Link>
      <div className="nav-links">
        <Link href="/dashboard" className="nav-link">Dashboard</Link>
        <Link href="/dashboard/search" className="nav-link">Search</Link>
      </div>
    </nav>
  );

  if (loading) {
    return (
      <main className="shell" style={{ paddingBottom: 64 }}>
        {nav}
        <p className="muted">Loading meeting…</p>
      </main>
    );
  }
  if (!meeting) {
    return (
      <main className="shell" style={{ paddingBottom: 64 }}>
        {nav}
        <div role="alert" className="alert">{error || "Meeting not found."}</div>
      </main>
    );
  }

  const canRetry = meeting.status === "failed" || meeting.status === "uploaded";

  return (
    <main className="shell" style={{ paddingBottom: 64 }}>
      {nav}

      <header style={{ marginBottom: 24 }}>
        <p className="eyebrow">Meeting intelligence</p>
        <h1 className="page-title">{meeting.filename}</h1>
        <p className="muted" style={{ margin: 0 }}>
          {readableSize(meeting.file_size)} · {meeting.duration_seconds == null ? "Duration pending" : `${stamp(meeting.duration_seconds)} duration`} · {new Date(meeting.created_at).toLocaleString()}
        </p>
        <div className="badge-row">
          <span className={statusBadgeClass(meeting.status)}>Status: {meeting.status}</span>
          <span className={meeting.has_transcript ? "badge badge-success" : "badge"}>
            Transcription: {meeting.has_transcript ? "ready" : meeting.status === "processing" ? "running" : "pending"}
          </span>
          <span className={meeting.has_analysis ? "badge badge-success" : "badge"}>
            Analysis: {meeting.has_analysis ? "ready" : meeting.status === "processing" ? "running" : "pending"}
          </span>
          <span className="badge">Diarization: {meeting.diarization_status}</span>
          {canRetry && (
            <button
              type="button"
              className="btn btn-primary btn-sm"
              disabled={retrying}
              onClick={() => void retryProcessing()}
            >
              {retrying ? "Retrying…" : "Retry processing"}
            </button>
          )}
        </div>
      </header>

      {error && (
        <div role="alert" className="alert" style={{ marginBottom: 18 }}>
          {error}
        </div>
      )}

      {meeting.status !== "completed" && (
        <Section title="Processing status">
          <p style={{ marginTop: 0 }}>Current state: <strong>{meeting.status}</strong></p>
          {meeting.error_message && (
            <div role="alert" className="alert alert-warn" style={{ marginBottom: 12 }}>
              {meeting.error_message}
            </div>
          )}
          {(meeting.status === "queued" || meeting.status === "processing") && (
            <p className="muted" style={{ marginBottom: 0 }}>
              This page refreshes automatically every 4 seconds while processing is active.
            </p>
          )}
        </Section>
      )}

      {analysis && (
        <>
          <Section title="Meeting summary">
            <p style={{ lineHeight: 1.75, margin: 0 }}>{analysis.summary || "No summary was returned."}</p>
          </Section>

          <Section title="Key notes" count={analysis.key_notes?.length ?? 0}>
            {analysis.key_notes?.length ? analysis.key_notes.map((note, index) => (
              <article key={index} className="item-card">
                <strong>{note.topic || "Note"}</strong>
                <p style={{ margin: "6px 0", lineHeight: 1.6 }}>{note.point}</p>
                <span className="muted" style={{ fontSize: 12 }}>{note.timestamp || ""}{note.speaker ? ` · ${note.speaker}` : ""}</span>
              </article>
            )) : <p className="muted" style={{ margin: 0 }}>No key notes found.</p>}
          </Section>

          <Section title="Decisions" count={analysis.decisions?.length ?? 0}>
            {analysis.decisions?.length ? analysis.decisions.map((item, index) => (
              <article key={index} className="item-card">
                <strong>{item.decision}</strong>
                <p className="muted" style={{ fontSize: 12, margin: "4px 0" }}>{item.speaker || "Speaker unknown"} · {item.timestamp || "Timestamp unavailable"}</p>
                {item.evidence && <p style={{ marginBottom: 0, lineHeight: 1.6 }}>{item.evidence}</p>}
              </article>
            )) : <p className="muted" style={{ margin: 0 }}>No decisions identified.</p>}
          </Section>

          <Section title="Action items" count={analysis.action_items?.length ?? 0}>
            {analysis.action_items?.length ? analysis.action_items.map((item, index) => (
              <article key={index} className="item-card">
                <strong>{item.task}</strong>
                <div className="meeting-meta">
                  <span className="badge badge-info">Owner: {item.owner || "Unassigned"}</span>
                  <span className="badge">Due: {item.deadline || "Not specified"}</span>
                  {item.priority && <span className="badge badge-warn">Priority: {item.priority}</span>}
                </div>
              </article>
            )) : <p className="muted" style={{ margin: 0 }}>No action items identified.</p>}
          </Section>

          <Section title="Open questions" count={analysis.open_questions?.length ?? 0}>
            {analysis.open_questions?.length ? analysis.open_questions.map((item, index) => (
              <article key={index} className="item-card">
                <strong>{item.question}</strong>
                <p className="muted" style={{ fontSize: 12, margin: "4px 0 0" }}>{item.timestamp || "Timestamp unavailable"}{item.speaker ? ` · ${item.speaker}` : ""}</p>
              </article>
            )) : <p className="muted" style={{ margin: 0 }}>No open questions identified.</p>}
          </Section>
        </>
      )}

      {(segments.length > 0 || meeting.status === "completed") && (
        <Section title="Speaker-labelled transcript" count={segments.length}>
          {segments.length ? segments.map((segment, index) => (
            <article id={`segment-${Math.round(segment.start * 10)}`} key={index} className="transcript-row">
              <span className="muted" style={{ fontVariantNumeric: "tabular-nums", fontSize: 12, paddingTop: 2 }}>{stamp(segment.start)}</span>
              <div>
                <strong style={{ color: segment.speaker === "Unknown" ? "var(--muted)" : "var(--accent)", fontSize: 13 }}>{segment.speaker}</strong>
                <p style={{ margin: "5px 0 0", lineHeight: 1.65 }}>{segment.text}</p>
              </div>
            </article>
          )) : <p className="muted" style={{ margin: 0 }}>Transcript segments are not available.</p>}
        </Section>
      )}
    </main>
  );
}
