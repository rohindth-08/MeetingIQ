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

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="panel" style={{ padding: 22, marginBottom: 16 }}>
      <h2 style={{ margin: "0 0 16px", fontSize: 19 }}>{title}</h2>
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
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      const response = await fetch(`${API_BASE}/meetings/${encodeURIComponent(meetingId)}`, { cache: "no-store" });
      if (!response.ok) throw new Error(response.status === 404 ? "Meeting not found." : "Could not load meeting.");
      const current: Meeting = await response.json();
      setMeeting(current);
      setError("");

      if (current.status === "completed") {
        const [transcriptResponse, analysisResponse] = await Promise.all([
          fetch(`${API_BASE}/meetings/${encodeURIComponent(meetingId)}/transcript`, { cache: "no-store" }),
          fetch(`${API_BASE}/meetings/${encodeURIComponent(meetingId)}/analysis`, { cache: "no-store" }),
        ]);
        if (transcriptResponse.ok) {
          const transcript = await transcriptResponse.json();
          setSegments(transcript.segments ?? []);
        }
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

  if (loading) {
    return <main className="shell" style={{ paddingTop: 40 }}><p className="muted">Loading meeting…</p></main>;
  }
  if (error || !meeting) {
    return <main className="shell" style={{ paddingTop: 40 }}><Link className="muted" href="/dashboard">← Dashboard</Link><p role="alert">{error || "Meeting not found."}</p></main>;
  }

  return (
    <main className="shell" style={{ paddingTop: 36, paddingBottom: 64 }}>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 16 }}><Link href="/dashboard" className="muted">← All meetings</Link><Link href="/dashboard/search" style={{ color: "var(--accent)", fontWeight: 700 }}>Search all meetings →</Link></div>
      <header style={{ margin: "36px 0 24px" }}>
        <p style={{ color: "var(--accent)", fontSize: 12, letterSpacing: ".14em", fontWeight: 700 }}>MEETING INTELLIGENCE</p>
        <h1 style={{ fontSize: 38, letterSpacing: "-.04em", overflowWrap: "anywhere", margin: "10px 0" }}>{meeting.filename}</h1>
        <p className="muted">
          {meeting.status.toUpperCase()} · {meeting.duration_seconds == null ? "Duration pending" : `${stamp(meeting.duration_seconds)} duration`} · {new Date(meeting.created_at).toLocaleString()}
        </p>
      </header>

      {meeting.status !== "completed" && (
        <Section title="Processing status">
          <p style={{ marginTop: 0 }}>Meeting processing: <strong>{meeting.status}</strong></p>
          <p className="muted">Speaker diarization: {meeting.diarization_status}</p>
          {meeting.error_message && <p role="alert" style={{ color: "#f4bd78" }}>{meeting.error_message}</p>}
          {meeting.status === "queued" || meeting.status === "processing" ? <p className="muted">This page refreshes automatically while processing is active.</p> : null}
        </Section>
      )}

      {meeting.status === "completed" && (
        <>
          <Section title="Meeting summary">
            <p style={{ lineHeight: 1.75, margin: 0 }}>{analysis?.summary || "No summary was returned."}</p>
            <p className="muted" style={{ fontSize: 12, marginBottom: 0 }}>Speaker diarization: {meeting.diarization_status}</p>
          </Section>

          <Section title="Key notes">
            {analysis?.key_notes?.length ? analysis.key_notes.map((note, index) => (
              <article key={index} style={{ borderTop: "1px solid #253149", padding: "12px 0" }}>
                <strong>{note.topic || "Note"}</strong>
                <p style={{ margin: "6px 0" }}>{note.point}</p>
                <span className="muted" style={{ fontSize: 12 }}>{note.timestamp || ""}{note.speaker ? ` · ${note.speaker}` : ""}</span>
              </article>
            )) : <p className="muted">No key notes found.</p>}
          </Section>

          <Section title="Decisions">
            {analysis?.decisions?.length ? analysis.decisions.map((item, index) => (
              <article key={index} style={{ borderTop: "1px solid #253149", padding: "12px 0" }}>
                <strong>{item.decision}</strong>
                <p className="muted" style={{ fontSize: 12 }}>{item.speaker || "Speaker unknown"} · {item.timestamp || "Timestamp unavailable"}</p>
                {item.evidence && <p style={{ marginBottom: 0 }}>{item.evidence}</p>}
              </article>
            )) : <p className="muted">No decisions identified.</p>}
          </Section>

          <Section title="Action items">
            {analysis?.action_items?.length ? analysis.action_items.map((item, index) => (
              <article key={index} style={{ borderTop: "1px solid #253149", padding: "12px 0" }}>
                <strong>{item.task}</strong>
                <p className="muted" style={{ fontSize: 12, marginBottom: 0 }}>Owner: {item.owner || "Unassigned"} · Due: {item.deadline || "Not specified"} · Priority: {item.priority || "Not specified"}</p>
              </article>
            )) : <p className="muted">No action items identified.</p>}
          </Section>

          <Section title="Open questions">
            {analysis?.open_questions?.length ? analysis.open_questions.map((item, index) => (
              <article key={index} style={{ borderTop: "1px solid #253149", padding: "12px 0" }}>
                <strong>{item.question}</strong>
                <p className="muted" style={{ fontSize: 12 }}>{item.timestamp || "Timestamp unavailable"}{item.speaker ? ` · ${item.speaker}` : ""}</p>
              </article>
            )) : <p className="muted">No open questions identified.</p>}
          </Section>

          <Section title="Speaker-labelled transcript">
            {segments.length ? segments.map((segment, index) => (
              <article id={`segment-${Math.round(segment.start * 10)}`} key={index} style={{ display: "grid", gridTemplateColumns: "54px 1fr", gap: 14, borderTop: "1px solid #253149", padding: "13px 0", scrollMarginTop: 90 }}>
                <span className="muted" style={{ fontVariantNumeric: "tabular-nums", fontSize: 12, paddingTop: 2 }}>{stamp(segment.start)}</span>
                <div>
                  <strong style={{ color: segment.speaker === "Unknown" ? "var(--muted)" : "var(--accent)", fontSize: 13 }}>{segment.speaker}</strong>
                  <p style={{ margin: "5px 0 0", lineHeight: 1.65 }}>{segment.text}</p>
                </div>
              </article>
            )) : <p className="muted">Transcript segments are not available.</p>}
          </Section>
        </>
      )}
    </main>
  );
}
