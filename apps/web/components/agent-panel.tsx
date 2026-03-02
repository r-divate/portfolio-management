"use client";

import { useMemo } from "react";

type Props = {
  selectedTicker: string | null;
};

export function AgentPanel({ selectedTicker }: Props) {
  const context = useMemo(
    () =>
      selectedTicker
        ? `Focused context: ${selectedTicker}. Tools: get_portfolio_data, fetch_market_context, search_latest_news.`
        : "Select a ticker to anchor agent context.",
    [selectedTicker]
  );

  return (
    <aside className="wa-card p-4 h-full flex flex-col">
      <h2 className="text-lg font-medium">Omni-Agent</h2>
      <p className="text-sm text-slate-400 mt-2">{context}</p>
      <div className="mt-4 flex-1 rounded-md border border-slate-800 p-3 text-sm text-slate-300">
        Agent chat wiring is ready for backend integration.
      </div>
    </aside>
  );
}
