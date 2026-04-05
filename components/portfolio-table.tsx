"use client";

import { useEffect, useState } from "react";
import type { Holding } from "@/lib/types";

type Props = {
  holdings: Holding[];
  onDeleteHolding?: (holdingId: string) => void;
  onUpdateHolding?: (holding: Holding, payload: { shares: number; avgCostBasis: number }) => Promise<void>;
};

function formatCurrency(value: number) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 2
  }).format(value);
}

export function PortfolioTable({ holdings, onDeleteHolding, onUpdateHolding }: Props) {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editShares, setEditShares] = useState("");
  const [editAvgCostBasis, setEditAvgCostBasis] = useState("");
  const [editError, setEditError] = useState<string | null>(null);
  const [savingId, setSavingId] = useState<string | null>(null);

  useEffect(() => {
    if (!editingId) return;
    const active = holdings.find((holding) => holding.id === editingId);
    if (!active) {
      setEditingId(null);
      setEditShares("");
      setEditAvgCostBasis("");
      setEditError(null);
    }
  }, [editingId, holdings]);

  function beginEdit(holding: Holding) {
    setEditingId(holding.id);
    setEditShares(String(holding.shares));
    setEditAvgCostBasis(String(holding.avgCostBasis));
    setEditError(null);
  }

  function cancelEdit() {
    setEditingId(null);
    setEditShares("");
    setEditAvgCostBasis("");
    setEditError(null);
  }

  async function saveEdit(holding: Holding) {
    if (!onUpdateHolding) return;

    const nextShares = Number(editShares);
    const nextAvgCostBasis = Number(editAvgCostBasis);

    if (!Number.isFinite(nextShares) || nextShares <= 0) {
      setEditError("Shares must be greater than 0.");
      return;
    }

    if (!Number.isFinite(nextAvgCostBasis) || nextAvgCostBasis <= 0) {
      setEditError("Avg cost must be greater than 0.");
      return;
    }

    setSavingId(holding.id);
    setEditError(null);

    try {
      await onUpdateHolding(holding, {
        shares: nextShares,
        avgCostBasis: nextAvgCostBasis
      });
      cancelEdit();
    } catch (cause) {
      setEditError(cause instanceof Error ? cause.message : "Failed to update holding.");
    } finally {
      setSavingId(null);
    }
  }

  return (
    <section className="wa-card wa-surface-section">
      <div className="mb-5 flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <p className="wa-section-label">Holdings Workspace</p>
          <h2 className="text-2xl font-semibold">Portfolio positions</h2>
          <p className="mt-2 text-sm wa-copy-muted">
            Edit share count and cost basis inline without leaving the holdings workspace.
          </p>
        </div>
        <div className="rounded-2xl bg-[rgba(6,14,32,0.34)] px-4 py-3 text-right">
          <p className="text-xs uppercase tracking-[0.18em] text-slate-500">Tracked positions</p>
          <p className="mt-1 text-2xl font-semibold">{holdings.length}</p>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="wa-table min-w-[760px]">
          <thead>
            <tr>
              <th className="text-left">Ticker</th>
              <th className="text-right">Shares</th>
              <th className="text-right">Avg Cost</th>
              <th className="text-right">Last Price</th>
              <th className="text-right">Position Value</th>
              <th className="text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            {holdings.map((holding) => {
              const pnlPct = ((holding.lastPrice - holding.avgCostBasis) / holding.avgCostBasis) * 100;
              const positionValue = holding.lastPrice * holding.shares;
              const isEditing = editingId === holding.id;
              const isSaving = savingId === holding.id;

              return (
                <tr key={holding.id} className="wa-table-row">
                  <td>
                    <div>
                      <p className="text-sm font-semibold">{holding.ticker}</p>
                      <p className="mt-1 text-xs text-slate-500">Tracked equity position</p>
                    </div>
                  </td>
                  <td className="text-right">
                    {isEditing ? (
                      <input
                        className="wa-input ml-auto w-28 px-3 py-2 text-right"
                        value={editShares}
                        onChange={(event) => setEditShares(event.target.value)}
                        inputMode="decimal"
                      />
                    ) : (
                      <span className="font-medium">{holding.shares.toFixed(3).replace(/\.?0+$/, "")}</span>
                    )}
                  </td>
                  <td className="text-right">
                    {isEditing ? (
                      <input
                        className="wa-input ml-auto w-32 px-3 py-2 text-right"
                        value={editAvgCostBasis}
                        onChange={(event) => setEditAvgCostBasis(event.target.value)}
                        inputMode="decimal"
                      />
                    ) : (
                      <span>{formatCurrency(holding.avgCostBasis)}</span>
                    )}
                  </td>
                  <td className="text-right">
                    <span>{formatCurrency(holding.lastPrice)}</span>
                    <span className={`ml-2 text-xs font-semibold ${pnlPct >= 0 ? "text-emerald-300" : "text-rose-300"}`}>
                      {pnlPct >= 0 ? "+" : ""}
                      {pnlPct.toFixed(2)}%
                    </span>
                  </td>
                  <td className="text-right font-medium">{formatCurrency(positionValue)}</td>
                  <td className="text-right">
                    <div className="flex justify-end gap-2">
                      {isEditing ? (
                        <>
                          <button
                            className="wa-button-primary px-3 py-2 text-xs"
                            onClick={() => {
                              void saveEdit(holding);
                            }}
                            disabled={isSaving}
                          >
                            {isSaving ? "Saving..." : "Save"}
                          </button>
                          <button
                            className="wa-button-ghost px-3 py-2 text-xs"
                            onClick={() => {
                              cancelEdit();
                            }}
                            disabled={isSaving}
                          >
                            Cancel
                          </button>
                        </>
                      ) : (
                        <>
                          {onUpdateHolding ? (
                            <button
                              className="wa-button-secondary px-3 py-2 text-xs"
                              onClick={() => {
                                beginEdit(holding);
                              }}
                            >
                              Edit
                            </button>
                          ) : null}
                          {onDeleteHolding ? (
                            <button
                              className="wa-button-ghost px-3 py-2 text-xs text-rose-200"
                              onClick={() => {
                                onDeleteHolding(holding.id);
                              }}
                            >
                              Remove
                            </button>
                          ) : null}
                        </>
                      )}
                    </div>
                    {isEditing && editError ? <p className="mt-2 text-xs text-rose-300">{editError}</p> : null}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {holdings.length === 0 ? (
        <p className="mt-4 text-sm text-slate-400">No holdings yet. Add your first position below.</p>
      ) : null}
    </section>
  );
}
