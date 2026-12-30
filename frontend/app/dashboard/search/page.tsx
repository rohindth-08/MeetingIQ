"use client";

import Link from "next/link";
import { useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";
type Citation = { id: string; meeting_id: string; filename: string; start_seconds: number; end_seconds: number; speaker: string; snippet: string; score: number };
type Result = { answer: string; citations: Citation[] };

function stamp(seconds: number) {
  const value = Math.max(0, Math.floor(seconds));
  return `${String(Math.floor(value / 60)).padStart(2, "0")}:${String(value % 60).padStart(2, "0")}`;
}

export default function CrossMeetingSearchPage() {
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function ask(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (question.trim().length < 3) return;
    setLoading(true);
    setError("");
    setResult(null);
    try {
      const response = await fetch(`${API_BASE}/search/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: question.trim(), limit: 6 }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Search failed.");
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="shell" style={{ paddingBottom: 64 }}>
      <nav className="topbar" aria-label="Primary navigation">
        <Link href="/" className="brand">
          <span className="brand-mark">◈</span> MeetingIQ
        </Link>
        <div className="nav-links">
          <Link href="/dashboard" className="nav-link">Dashboard</Link>
          <Link href="/dashboard/search" className="nav-link nav-link-active">Search</Link>
        </div>
      </nav>

      <header style={{ marginBottom: 24 }}>
        <p className="eyebrow">Meeting knowledge</p>
        <h1 className="page-title">Ask across meetings</h1>
        <p className="muted" style={{ margin: 0 }}>
          Search indexed transcripts with Gemini embeddings and inspect the exact passages behind each answer.
        </p>
      </header>

      <form onSubmit={ask} className="panel section-card">
        <label htmlFor="meeting-question" style={{ display: "block", fontWeight: 700, marginBottom: 10 }}>
          Your question
        </label>
        <textarea
          id="meeting-question"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="What deadlines did the team agree on?"
          rows={4}
          maxLength={2000}
          style={{ width: "100%", resize: "vertical", padding: 14, borderRadius: 10, border: "1px solid var(--border-strong)", background: "#0b1222", color: "var(--foreground)" }}
        />
        <button
          disabled={loading || question.trim().length < 3}
          className="btn btn-primary"
          style={{ marginTop: 12 }}
        >
          {loading ? "Searching…" : "Ask MeetingIQ"}
        </button>
      </form>

      {error && <div role="alert" className="alert" style={{ marginBottom: 18 }}>{error}</div>}

      {result && (
        <section className="panel section-card">
          <h2 className="section-title">Answer</h2>
          <p style={{ whiteSpace: "pre-wrap", lineHeight: 1.75, marginTop: 0 }}>{result.answer}</p>
          <h3 style={{ marginTop: 28, marginBottom: 8 }}>Evidence and citations</h3>
          {result.citations.length ? result.citations.map((citation, index) => (
            <article key={citation.id} className="item-card">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: 12, flexWrap: "wrap" }}>
                <strong>[{index + 1}] {citation.filename}</strong>
                <span className="badge badge-info">Score {citation.score.toFixed(2)}</span>
              </div>
              <p className="muted" style={{ fontSize: 12, margin: "4px 0" }}>{stamp(citation.start_seconds)}–{stamp(citation.end_seconds)} · {citation.speaker}</p>
              <p style={{ lineHeight: 1.6, margin: "6px 0 8px" }}>{citation.snippet}</p>
              <Link href={`/dashboard/${citation.meeting_id}#segment-${Math.round(citation.start_seconds * 10)}`} style={{ color: "var(--accent)", fontWeight: 700, fontSize: 13 }}>
                Open transcript passage →
              </Link>
            </article>
          )) : <p className="muted">No transcript passage met the evidence threshold.</p>}
        </section>
      )}
    </main>
  );
}
