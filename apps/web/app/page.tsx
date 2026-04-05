import Link from "next/link";

const featureGroups = [
  {
    label: "Signal Engine",
    title: "News, technicals, and options context gathered in one operating layer.",
    copy:
      "WealthAI turns fragmented research into one evidence-backed workspace. Move from price action to narrative risk to options setup without opening five tabs.",
    points: ["Excerpt-backed news retrieval", "Technical context on demand", "Covered call and CSP screening"]
  },
  {
    label: "Conversation Memory",
    title: "A strategist interface built for follow-up questions, not one-shot prompts.",
    copy:
      "The chat keeps the thread of the conversation so you can ask for sentiment, refine a thesis, or challenge the last answer without restating the setup every time.",
    points: ["Streaming replies", "Markdown-rich responses", "Citations attached to each answer"]
  },
  {
    label: "Portfolio Control",
    title: "Manual holdings, CSV imports, and editable positions live in the same workspace.",
    copy:
      "The core product stays intentionally local and controlled: custom auth, your own rows, your own uploads, and a dashboard tuned for investment workflows instead of generic CRUD.",
    points: ["Inline holding edits", "CSV ingest flow", "Supabase-backed isolation"]
  }
];

const dashboardMetrics = [
  { value: "$1.42M", label: "Simulated market value" },
  { value: "+12.8%", label: "Trailing portfolio delta" },
  { value: "18", label: "Tracked positions" }
];

const workflowSteps = [
  {
    index: "01",
    title: "Bring in your positions",
    copy: "Start from manual entries or import a clean CSV without leaving the product shell."
  },
  {
    index: "02",
    title: "Interrogate the thesis",
    copy: "Ask about latest sentiment, technical posture, or whether the recent move deserves fresh capital."
  },
  {
    index: "03",
    title: "Move into trade structure",
    copy: "Screen covered calls or cash-secured puts when you want yield ideas that match the position."
  }
];

export default function HomePage() {
  return (
    <main className="wa-landing-shell">
      <section className="wa-landing-hero">
        <header className="wa-landing-nav">
          <Link href="/" className="wa-landing-brand">
            <span className="wa-landing-brand-mark">WA</span>
            <span>
              <span className="block text-xs uppercase tracking-[0.22em] text-cyan-100/70">WealthAI</span>
              <span className="block text-sm text-slate-300">Agentic Portfolio Manager</span>
            </span>
          </Link>

          <nav className="wa-landing-nav-links">
            <a href="#platform" className="wa-landing-nav-link">
              Platform
            </a>
            <a href="#workflow" className="wa-landing-nav-link">
              Workflow
            </a>
            <a href="#cta" className="wa-landing-nav-link">
              Access
            </a>
          </nav>

          <div className="flex items-center gap-3">
            <Link href="/auth/login" className="wa-button-ghost px-4 py-2 text-sm">
              Sign In
            </Link>
            <Link href="/auth/signup" className="wa-button-primary px-4 py-2 text-sm">
              Request Access
            </Link>
          </div>
        </header>

        <div className="wa-landing-hero-grid">
          <div className="wa-landing-copy">
            <div className="wa-kicker">The Intelligent Concierge</div>
            <p className="wa-section-label mt-8">Editorial portfolio intelligence</p>
            <h1 className="wa-landing-title">
              Institutional signal design
              <br />
              for personal capital.
            </h1>
            <p className="wa-landing-lead">
              WealthAI is an AI-native investing workspace for people who want institutional-style context without the
              institutional clutter. Holdings, market evidence, and strategist dialogue live in one high-control surface.
            </p>

            <div className="wa-landing-actions">
              <Link href="/auth/signup" className="wa-button-primary px-5 py-3 text-sm">
                Create Account
              </Link>
              <Link href="/auth/login" className="wa-button-secondary px-5 py-3 text-sm">
                Open Existing Workspace
              </Link>
            </div>

            <div className="wa-landing-badges">
              <span className="wa-chat-chip">Quant-style insight</span>
              <span className="wa-chat-chip">Evidence-backed AI</span>
              <span className="wa-chat-chip">Portfolio-aware workflows</span>
            </div>
          </div>

          <div className="wa-landing-showcase">
            <section className="wa-landing-panel wa-landing-panel-wide">
              <div className="wa-landing-panel-header">
                <div>
                  <p className="wa-section-label">Portfolio Dashboard</p>
                  <h2 className="text-2xl font-semibold">Quiet structure. Fast decisions.</h2>
                </div>
                <span className="wa-landing-status">Live Workspace</span>
              </div>

              <div className="wa-landing-metric-row">
                {dashboardMetrics.map((metric) => (
                  <div key={metric.label} className="wa-landing-metric">
                    <p className="wa-landing-metric-value">{metric.value}</p>
                    <p className="wa-landing-metric-label">{metric.label}</p>
                  </div>
                ))}
              </div>

              <div className="wa-landing-table">
                {[
                  ["NVDA", "245", "$118.40", "+16.8%"],
                  ["META", "165", "$414.82", "+32.0%"],
                  ["PLTR", "400", "$28.12", "+11.4%"]
                ].map(([ticker, basis, cost, pnl]) => (
                  <div key={ticker} className="wa-landing-row">
                    <div>
                      <p className="font-semibold text-slate-100">{ticker}</p>
                      <p className="text-xs text-slate-500">Tracked equity position</p>
                    </div>
                    <p className="text-sm text-slate-300">{basis} shares</p>
                    <p className="text-sm text-slate-300">{cost}</p>
                    <p className="text-sm font-semibold text-emerald-300">{pnl}</p>
                  </div>
                ))}
              </div>
            </section>

            <section className="wa-landing-panel wa-landing-panel-chat">
              <div className="wa-landing-panel-header">
                <div>
                  <p className="wa-section-label">AI Strategist</p>
                  <h3 className="text-xl font-semibold">Conversation that keeps pace with the trade.</h3>
                </div>
              </div>

              <div className="wa-landing-chat-thread">
                <div className="wa-msg-row wa-msg-row-ai">
                  <div className="wa-msg-avatar">AI</div>
                  <div className="wa-msg-bubble wa-msg-bubble-ai">
                    <div className="wa-msg-content">
                      <p>
                        <strong>Latest read on Palantir:</strong> sentiment is improving on contract momentum, but
                        position sizing still matters after the recent move.
                      </p>
                    </div>
                  </div>
                </div>
                <div className="wa-msg-row wa-msg-row-user">
                  <div className="wa-msg-bubble wa-msg-bubble-user">
                    <p className="whitespace-pre-wrap leading-relaxed">Would you structure this with a covered call?</p>
                  </div>
                  <div className="wa-msg-avatar">YOU</div>
                </div>
                <div className="wa-msg-row wa-msg-row-ai">
                  <div className="wa-msg-avatar">AI</div>
                  <div className="wa-msg-bubble wa-msg-bubble-ai">
                    <div className="wa-msg-content">
                      <p>
                        <strong>Yes, if yield is the goal.</strong> I would screen 21-45 DTE calls first and only use
                        contracts with clean liquidity and sensible delta.
                      </p>
                    </div>
                    <div className="wa-citations">
                      <p className="wa-citations-title">Evidence</p>
                      <ul className="wa-citations-list">
                        <li className="wa-citations-item">
                          <span className="wa-citation-id">[N1]</span> Reuters contract coverage
                          <span className="wa-citation-source"> (Reuters)</span>
                        </li>
                        <li className="wa-citations-item">
                          <span className="wa-citation-id">[O1]</span> PLTR CALL 2026-05-15 42.00
                          <span className="wa-citation-source"> (polygon)</span>
                        </li>
                      </ul>
                    </div>
                  </div>
                </div>
              </div>
            </section>
          </div>
        </div>
      </section>

      <section id="platform" className="wa-landing-section">
        <div className="wa-landing-section-heading">
          <p className="wa-section-label">Platform layers</p>
          <h2 className="wa-landing-section-title">Three surfaces working as one investing system.</h2>
          <p className="wa-landing-section-copy">
            The Stitch landing page frames WealthAI as a product, not a dashboard. This implementation keeps that
            editorial feel while staying grounded in the real features already built in the app.
          </p>
        </div>

        <div className="wa-landing-feature-grid">
          {featureGroups.map((group) => (
            <article key={group.label} className="wa-landing-feature-card">
              <p className="wa-section-label">{group.label}</p>
              <h3 className="text-2xl font-semibold">{group.title}</h3>
              <p className="mt-4 text-sm leading-7 wa-copy-muted">{group.copy}</p>
              <ul className="wa-landing-feature-list">
                {group.points.map((point) => (
                  <li key={point}>{point}</li>
                ))}
              </ul>
            </article>
          ))}
        </div>
      </section>

      <section id="workflow" className="wa-landing-section">
        <div className="wa-landing-workflow">
          <div className="wa-landing-workflow-copy">
            <p className="wa-section-label">Workflow</p>
            <h2 className="wa-landing-section-title">From raw positions to trade structure in one thread.</h2>
            <p className="wa-landing-section-copy">
              The product is designed to keep research, portfolio mechanics, and options structure close together. The
              landing page should make that sequence obvious before a user ever signs in.
            </p>
          </div>

          <div className="wa-landing-workflow-steps">
            {workflowSteps.map((step) => (
              <article key={step.index} className="wa-landing-step">
                <span className="wa-landing-step-index">{step.index}</span>
                <div>
                  <h3 className="text-xl font-semibold">{step.title}</h3>
                  <p className="mt-3 text-sm leading-7 wa-copy-muted">{step.copy}</p>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section id="cta" className="wa-landing-section">
        <div className="wa-landing-cta">
          <div>
            <p className="wa-section-label">Access WealthAI</p>
            <h2 className="wa-landing-section-title">Start with the workspace, then bring in the capital.</h2>
            <p className="wa-landing-section-copy">
              Create an account to open the portfolio dashboard, import holdings, and move into strategist-led analysis
              with evidence attached to every answer.
            </p>
          </div>

          <div className="wa-landing-actions">
            <Link href="/auth/signup" className="wa-button-primary px-5 py-3 text-sm">
              Create Account
            </Link>
            <Link href="/auth/login" className="wa-button-secondary px-5 py-3 text-sm">
              Sign In
            </Link>
          </div>
        </div>
      </section>
    </main>
  );
}
