"use client";

import type { Holding } from "@/lib/types";

type Props = {
  holdings: Holding[];
  selectedTicker: string | null;
  onSelectTicker: (ticker: string) => void;
};

export function PortfolioTable({ holdings, selectedTicker, onSelectTicker }: Props) {
  return (
    <div className="wa-card p-4">
      <h2 className="text-lg font-medium mb-3">Portfolio Holdings</h2>
      <table className="w-full text-sm">
        <thead className="text-slate-400">
          <tr>
            <th className="text-left p-2">Ticker</th>
            <th className="text-right p-2">Shares</th>
            <th className="text-right p-2">Avg Cost</th>
            <th className="text-right p-2">Last Price</th>
          </tr>
        </thead>
        <tbody>
          {holdings.map((holding) => (
            <tr
              key={holding.id}
              className={`cursor-pointer border-t border-slate-800 ${selectedTicker === holding.ticker ? "bg-slate-800/40" : ""}`}
              onClick={() => onSelectTicker(holding.ticker)}
            >
              <td className="p-2 font-medium">{holding.ticker}</td>
              <td className="p-2 text-right">{holding.shares}</td>
              <td className="p-2 text-right">${holding.avgCostBasis.toFixed(2)}</td>
              <td className="p-2 text-right">${holding.lastPrice.toFixed(2)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
