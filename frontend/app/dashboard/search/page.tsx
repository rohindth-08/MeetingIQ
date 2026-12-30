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
    setLoading(true); setError(""); setResult(null);
    try {
      const response = await fetch(`${API_BASE}/search/ask`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: question.trim(), limit: 6 }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Search failed.");
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed.");
    } finally { setLoading(false); }
  }

  return (
    <main className="shell" style={{ paddingTop: 36, paddingBottom: 64 }}>
      <Link href="/dashboard" className="muted">← Dashboard</Link>
      <header style={{ margin: "38px 0 26px" }}>
        <p style={{ color: "var(--accent)", fontSize: 12, letterSpacing: ".14em", fontWeight: 700 }}>MEETING KNOWLEDGE</p>
        <h1 style={{ fontSize: 40, letterSpacing: "-.04em", margin: "10px 0" }}>Ask across meetings</h1>
        <p className="muted">Search the indexed transcripts and inspect the exact passages behind each answer.</p>
      </header>
      <form onSubmit={ask} className="panel" style={{ padding: 22 }}>
        <label htmlFor="meeting-question" style={{ display: "block", fontWeight: 700, marginBottom: 10 }}>Your question</label>
        <textarea id="meeting-question" value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="What deadlines did the team agree on?" rows={4} maxLength={2000} style={{ width: "100%", resize: "vertical", padding: 14, borderRadius: 10, border: "1px solid #34415a", background: "#0c1423", color: "var(--foreground)", font: "inherit" }} />
        <button disabled={loading || question.trim().length < 3} style={{ marginTop: 12, background: "var(--accent)", color: "#07131a", border: 0, borderRadius: 9, padding: "11px 17px", fontWeight: 800, cursor: "pointer" }}>{loading ? "Searching…" : "Ask MeetingIQ"}</button>
      </form>
      {error && <p role="alert" style={{ color: "#ff9b9b" }}>{error}</p>}
      {result && <section className="panel" style={{ padding: 22, marginTop: 18 }}>
        <h2 style={{ marginTop: 0 }}>Answer</h2>
        <p style={{ whiteSpace: "pre-wrap", lineHeight: 1.75 }}>{result.answer}</p>
        <h3 style={{ marginTop: 28 }}>Evidence and citations</h3>
        {result.citations.length ? result.citations.map((citation, index) => (
          <article key={citation.id} style={{ borderTop: "1px solid #253149", padding: "14px 0" }}>
            <strong>[{index + 1}] {citation.filename}</strong>
            <p className="muted" style={{ fontSize: 12 }}>{stamp(citation.start_seconds)}–{stamp(citation.end_seconds)} · {citation.speaker}</p>
            <p style={{ lineHeight: 1.6 }}>{citation.snippet}</p>
            <Link href={`/dashboard/${citation.meeting_id}#segment-${Math.round(citation.start_seconds * 10)}`} style={{ color: "var(--accent)", fontWeight: 700 }}>Open transcript passage →</Link>
          </article>
        )) : <p className="muted">No transcript passage met the evidence threshold.</p>}
      </section>}
    </main>
  );
}
