type Props = {
  onSignOut?: () => void;
};

const navItems = [
  { label: "Dashboard", meta: "Live portfolio workspace", active: true },
  { label: "Holdings", meta: "Positions and cost basis", active: false },
  { label: "Transactions", meta: "Import and reconcile", active: false },
  { label: "Agent Logs", meta: "Reasoning and tool traces", active: false }
];

export function Nav({ onSignOut }: Props) {
  return (
    <aside className="wa-card wa-nav-shell h-full">
      <div className="wa-kicker">WealthAI</div>
      <div className="mt-5">
        <p className="wa-section-label">Workspace</p>
        <h1 className="text-3xl font-semibold leading-tight">Digital architect for your portfolio.</h1>
        <p className="mt-3 text-sm wa-copy-muted">
          A quieter operating surface for holdings, strategy, and AI-guided decision support.
        </p>
      </div>

      <nav className="mt-8 space-y-2">
        {navItems.map((item) => (
          <div key={item.label} className={`wa-nav-link ${item.active ? "wa-nav-link-active" : ""}`}>
            <div>
              <p className="font-medium">{item.label}</p>
              <p className="mt-1 text-xs text-slate-500">{item.meta}</p>
            </div>
            <span className={`text-xs ${item.active ? "text-cyan-200" : "text-slate-500"}`}>{item.active ? "Live" : "Soon"}</span>
          </div>
        ))}
      </nav>

      <div className="mt-8 rounded-2xl bg-[rgba(6,14,32,0.34)] p-4">
        <p className="wa-section-label">System</p>
        <p className="text-sm wa-copy-muted">
          Portfolio data and AI context stay aligned across the center workspace and strategist panel.
        </p>
      </div>

      {onSignOut ? (
        <button className="wa-button-secondary mt-6 w-full px-4 py-3 text-sm font-semibold" onClick={onSignOut}>
          Sign Out
        </button>
      ) : null}
    </aside>
  );
}
