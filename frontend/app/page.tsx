import Link from "next/link";

const capabilities = [
  { title: "Speaker-aware transcripts", detail: "Review conversations with speaker labels and precise timestamps." },
  { title: "Decisions and action items", detail: "Turn discussions into accountable next steps." },
  { title: "Cross-meeting intelligence", detail: "Find answers across your meeting history with source references." },
];

export default function HomePage() {
  return (
    <main className="shell" style={{ paddingTop: 32, paddingBottom: 72 }}>
      <nav style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 76 }}>
        <Link href="/" style={{ fontWeight: 800, letterSpacing: "-.04em", fontSize: 22 }}>◈ MeetingIQ</Link>
        <span className="muted" style={{ fontSize: 13 }}>AI MEETING INTELLIGENCE · 2.0</span>
      </nav>

      <section style={{ maxWidth: 760, marginBottom: 48 }}>
        <p style={{ color: "var(--accent)", fontSize: 12, fontWeight: 700, letterSpacing: ".16em" }}>FROM CONVERSATION TO EXECUTION</p>
        <h1 style={{ fontSize: "clamp(42px, 7vw, 76px)", lineHeight: 1.02, letterSpacing: "-.06em", margin: "18px 0" }}>
          Make every meeting<br />move work forward.
        </h1>
        <p className="muted" style={{ fontSize: 18, lineHeight: 1.7, maxWidth: 620 }}>
          MeetingIQ transforms recordings into searchable transcripts, clear decisions,
          assigned actions and intelligence that carries across meetings.
        </p>
        <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginTop: 28 }}>
          <Link className="panel" href="/dashboard" style={{ padding: "13px 18px", background: "var(--accent)", color: "#07131a", fontWeight: 700 }}>
            Open dashboard
          </Link>
          <a className="panel" href="http://localhost:8000/docs" style={{ padding: "13px 18px" }}>
            API documentation ↗
          </a>
        </div>
      </section>

      <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))", gap: 14 }}>
        {capabilities.map((item) => (
          <article className="panel" key={item.title} style={{ padding: 22 }}>
            <div style={{ color: "var(--accent)", fontSize: 12, fontWeight: 700, marginBottom: 18 }}>MEETINGIQ CAPABILITY</div>
            <h2 style={{ fontSize: 19, margin: "0 0 10px" }}>{item.title}</h2>
            <p className="muted" style={{ lineHeight: 1.6, margin: 0 }}>{item.detail}</p>
          </article>
        ))}
      </section>

      <p className="muted" style={{ fontSize: 12, marginTop: 36 }}>
        2.0 foundation · Backend and AI workflows are being migrated incrementally.
      </p>
    </main>
  );
}
