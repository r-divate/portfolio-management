"use client";

import { useState } from "react";
import { Nav } from "@/components/nav";
import { PortfolioTable } from "@/components/portfolio-table";
import { AgentPanel } from "@/components/agent-panel";
import { DecisionCard } from "@/components/decision-card";
import { holdings } from "@/lib/mock-data";

export default function DashboardPage() {
  const [selectedTicker, setSelectedTicker] = useState<string | null>(holdings[0]?.ticker ?? null);

  return (
    <main className="min-h-screen p-4 grid gap-4 md:grid-cols-[220px_1fr_340px]">
      <Nav />
      <section className="space-y-4">
        <PortfolioTable holdings={holdings} selectedTicker={selectedTicker} onSelectTicker={setSelectedTicker} />
        <DecisionCard
          card={{
            decision: "HOLD",
            confidence: 0.72,
            rationale: [
              "Momentum remains constructive above MA50.",
              "Recent headlines are mixed with neutral earnings commentary.",
              "Current position sizing is aligned with risk constraints."
            ]
          }}
        />
      </section>
      <AgentPanel selectedTicker={selectedTicker} />
    </main>
  );
}
