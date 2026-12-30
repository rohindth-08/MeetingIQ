export default function DashboardPage() {
  return (
    <main className="shell" style={{ paddingTop: 36, paddingBottom: 64 }}>
      <a href="/" className="muted">← MeetingIQ home</a>
      <header style={{ margin: "42px 0 28px" }}>
        <p style={{ color: "var(--accent)", fontSize: 12, letterSpacing: ".14em", fontWeight: 700 }}>WORKSPACE</p>
        <h1 style={{ fontSize: 42, letterSpacing: "-.04em", margin: "10px 0" }}>Meeting dashboard</h1>
        <p className="muted">Your meeting workspace will appear here as the API and processing workflow are connected.</p>
      </header>
      <section className="panel" style={{ padding: 28 }}>
        <h2 style={{ marginTop: 0 }}>No meetings loaded yet</h2>
        <p className="muted" style={{ lineHeight: 1.6 }}>
          The next milestone connects secure recording uploads, background analysis jobs,
          meeting history and transcript views to the FastAPI service.
        </p>
        <span style={{ color: "var(--accent)", fontSize: 13 }}>Backend integration: planned</span>
      </section>
    </main>
  );
}
