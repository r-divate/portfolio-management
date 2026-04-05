"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Nav } from "@/components/nav";
import { PortfolioTable } from "@/components/portfolio-table";
import { AgentPanel } from "@/components/agent-panel";
import { createHolding, deleteHolding, importHoldingsCsv, listHoldings, updateHolding } from "@/lib/api";
import { holdings as mockHoldings } from "@/lib/mock-data";
import { getSupabaseBrowserClient, hasSupabaseBrowserEnv } from "@/lib/supabase-browser";
import type { CsvImportResult, Holding } from "@/lib/types";

type CsvValidHolding = {
  ticker: string;
  shares: number;
  avgCostBasis: number;
};

function formatCurrency(value: number) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 2
  }).format(value);
}

function formatPercent(value: number) {
  return `${value >= 0 ? "+" : ""}${value.toFixed(2)}%`;
}

async function parseCsvLocally(
  file: File,
  mode: "preview" | "commit"
): Promise<{ result: CsvImportResult; validRowsData: CsvValidHolding[] }> {
  const content = await file.text();
  const rows = content
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line.length > 0);

  if (rows.length === 0) {
    return {
      result: {
        mode,
        validRows: 0,
        invalidRows: [{ row: 0, error: "CSV is empty", data: {} }],
        createdCount: 0
      },
      validRowsData: []
    };
  }

  const headers = rows[0].split(",").map((header) => header.trim().toLowerCase());
  const tickerIndex = headers.indexOf("ticker");
  const sharesIndex = headers.indexOf("shares");
  const avgCostBasisIndex = headers.indexOf("avg_cost_basis");

  if (tickerIndex < 0 || sharesIndex < 0 || avgCostBasisIndex < 0) {
    return {
      result: {
        mode,
        validRows: 0,
        invalidRows: [
          {
            row: 0,
            error: "Required headers: ticker, shares, avg_cost_basis",
            data: Object.fromEntries(headers.map((header) => [header, ""]))
          }
        ],
        createdCount: 0
      },
      validRowsData: []
    };
  }

  const validRowsData: CsvValidHolding[] = [];
  const invalidRows: CsvImportResult["invalidRows"] = [];

  for (let i = 1; i < rows.length; i += 1) {
    const values = rows[i].split(",").map((value) => value.trim());
    const rowMap: Record<string, string> = {};
    headers.forEach((header, idx) => {
      rowMap[header] = values[idx] ?? "";
    });

    try {
      const ticker = (values[tickerIndex] ?? "").toUpperCase();
      const shares = Number(values[sharesIndex]);
      const avgCostBasis = Number(values[avgCostBasisIndex]);

      if (!ticker) throw new Error("ticker is required");
      if (!Number.isFinite(shares) || shares <= 0) throw new Error("shares must be > 0");
      if (!Number.isFinite(avgCostBasis) || avgCostBasis <= 0) throw new Error("avg_cost_basis must be > 0");

      validRowsData.push({ ticker, shares, avgCostBasis });
    } catch (cause) {
      invalidRows.push({
        row: i,
        error: cause instanceof Error ? cause.message : "Invalid row",
        data: rowMap
      });
    }
  }

  return {
    result: {
      mode,
      validRows: validRowsData.length,
      invalidRows,
      createdCount: mode === "commit" ? validRowsData.length : 0
    },
    validRowsData
  };
}

export default function DashboardPage() {
  const router = useRouter();
  const [isMockMode, setIsMockMode] = useState(false);
  const [holdings, setHoldings] = useState<Holding[]>([]);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const [ticker, setTicker] = useState("");
  const [shares, setShares] = useState("10");
  const [avgCostBasis, setAvgCostBasis] = useState("100");

  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [csvPreview, setCsvPreview] = useState<CsvImportResult | null>(null);
  const [csvCommit, setCsvCommit] = useState<CsvImportResult | null>(null);
  const [csvValidRowsData, setCsvValidRowsData] = useState<CsvValidHolding[]>([]);
  const [isCsvLoading, setIsCsvLoading] = useState(false);

  useEffect(() => {
    async function bootstrap() {
      setError(null);

      if (!hasSupabaseBrowserEnv()) {
        setIsMockMode(true);
        setHoldings(mockHoldings);
        setIsLoading(false);
        return;
      }

      try {
        const supabase = getSupabaseBrowserClient();
        const { data } = await supabase.auth.getSession();
        const token = data.session?.access_token;

        if (!token) {
          router.replace("/auth/login");
          return;
        }

        setAccessToken(token);
        const remoteHoldings = await listHoldings(token);
        setHoldings(remoteHoldings);
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : "Failed to load dashboard.");
      } finally {
        setIsLoading(false);
      }
    }

    void bootstrap();
  }, [router]);

  const isFormDisabled = useMemo(() => isLoading || (!isMockMode && !accessToken), [isLoading, isMockMode, accessToken]);

  const portfolioMetrics = useMemo(() => {
    const marketValue = holdings.reduce((sum, holding) => sum + holding.lastPrice * holding.shares, 0);
    const costBasis = holdings.reduce((sum, holding) => sum + holding.avgCostBasis * holding.shares, 0);
    const unrealizedValue = marketValue - costBasis;
    const unrealizedPct = costBasis > 0 ? (unrealizedValue / costBasis) * 100 : 0;

    return {
      marketValue,
      costBasis,
      unrealizedValue,
      unrealizedPct,
      positions: holdings.length
    };
  }, [holdings]);

  async function refreshHoldings(token: string) {
    const updated = await listHoldings(token);
    setHoldings(updated);
  }

  async function onAddHolding(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (isMockMode) {
      const newHolding: Holding = {
        id: crypto.randomUUID(),
        ticker: ticker.toUpperCase(),
        shares: Number(shares),
        avgCostBasis: Number(avgCostBasis),
        lastPrice: Number(avgCostBasis)
      };
      setHoldings((prev) => [newHolding, ...prev]);
      setTicker("");
      return;
    }

    if (!accessToken) return;

    try {
      await createHolding(accessToken, {
        ticker,
        shares: Number(shares),
        avgCostBasis: Number(avgCostBasis)
      });
      await refreshHoldings(accessToken);
      setTicker("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Failed to add holding.");
    }
  }

  async function onDeleteHolding(holdingId: string) {
    if (isMockMode) {
      setHoldings((prev) => prev.filter((row) => row.id !== holdingId));
      return;
    }

    if (!accessToken) return;

    try {
      await deleteHolding(accessToken, holdingId);
      await refreshHoldings(accessToken);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Failed to delete holding.");
    }
  }

  async function onUpdateHolding(holding: Holding, payload: { shares: number; avgCostBasis: number }) {
    if (isMockMode) {
      setHoldings((prev) =>
        prev.map((row) =>
          row.id === holding.id
            ? {
                ...row,
                shares: payload.shares,
                avgCostBasis: payload.avgCostBasis
              }
            : row
        )
      );
      return;
    }

    if (!accessToken) return;

    try {
      await updateHolding(accessToken, holding.id, {
        ticker: holding.ticker,
        shares: payload.shares,
        avgCostBasis: payload.avgCostBasis
      });
      await refreshHoldings(accessToken);
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : "Failed to update holding.";
      setError(message);
      throw new Error(message);
    }
  }

  async function onPreviewCsv() {
    if (!csvFile) {
      setError("Select a CSV file first.");
      return;
    }

    setError(null);
    setIsCsvLoading(true);

    try {
      if (isMockMode) {
        const local = await parseCsvLocally(csvFile, "preview");
        setCsvPreview(local.result);
        setCsvValidRowsData(local.validRowsData);
      } else {
        if (!accessToken) return;
        const result = await importHoldingsCsv(accessToken, csvFile, "preview");
        setCsvPreview(result);
        setCsvValidRowsData([]);
      }
      setCsvCommit(null);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "CSV preview failed.");
    } finally {
      setIsCsvLoading(false);
    }
  }

  async function onCommitCsv() {
    if (!csvFile) {
      setError("Select a CSV file first.");
      return;
    }

    setError(null);
    setIsCsvLoading(true);

    try {
      if (isMockMode) {
        const local = await parseCsvLocally(csvFile, "commit");
        if (local.validRowsData.length > 0) {
          const additions = local.validRowsData.map((row) => ({
            id: crypto.randomUUID(),
            ticker: row.ticker,
            shares: row.shares,
            avgCostBasis: row.avgCostBasis,
            lastPrice: row.avgCostBasis
          }));
          setHoldings((prev) => [...additions, ...prev]);
        }
        setCsvCommit(local.result);
        setCsvPreview(local.result);
        setCsvValidRowsData(local.validRowsData);
      } else {
        if (!accessToken) return;
        const result = await importHoldingsCsv(accessToken, csvFile, "commit");
        setCsvCommit(result);
        setCsvPreview(result);
        await refreshHoldings(accessToken);
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "CSV commit failed.");
    } finally {
      setIsCsvLoading(false);
    }
  }

  async function onSignOut() {
    if (isMockMode) {
      router.replace("/auth/login");
      return;
    }
    const supabase = getSupabaseBrowserClient();
    await supabase.auth.signOut();
    router.replace("/auth/login");
  }

  if (isLoading) {
    return <main className="wa-page-shell flex items-center justify-center text-sm text-slate-300">Loading dashboard...</main>;
  }

  return (
    <main className="wa-page-shell">
      <div className="wa-app-shell">
        <Nav onSignOut={onSignOut} />

        <section className="wa-dashboard-main">
          <section className="wa-card wa-hero">
            <div className="wa-hero-grid">
              <div>
                <p className="wa-section-label">Portfolio Dashboard</p>
                <h1 className="max-w-2xl text-4xl font-semibold leading-tight md:text-5xl">
                  Quiet structure for fast portfolio decisions.
                </h1>
                <p className="mt-4 max-w-2xl text-sm wa-copy-muted md:text-base">
                  Review live positions, add or import holdings, and move directly into AI-backed analysis without leaving the workspace.
                </p>
              </div>

              <div className="rounded-[20px] bg-[rgba(6,14,32,0.34)] p-5">
                <p className="wa-section-label">Session State</p>
                <div className="space-y-3 text-sm">
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500">Mode</span>
                    <span className="font-semibold">{isMockMode ? "Local Mock" : "Supabase Live"}</span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500">CSV staging</span>
                    <span className="font-semibold">{csvPreview ? `${csvPreview.validRows} valid` : "Idle"}</span>
                  </div>
                </div>
              </div>
            </div>

            <div className="wa-metric-grid mt-6">
              <div className="wa-metric-card">
                <p className="text-xs uppercase tracking-[0.18em] text-slate-500">Portfolio value</p>
                <p className="wa-metric-value">{formatCurrency(portfolioMetrics.marketValue)}</p>
                <p className="mt-2 text-sm text-slate-400">Marked from current row pricing.</p>
              </div>
              <div className="wa-metric-card">
                <p className="text-xs uppercase tracking-[0.18em] text-slate-500">Cost basis</p>
                <p className="wa-metric-value">{formatCurrency(portfolioMetrics.costBasis)}</p>
                <p className="mt-2 text-sm text-slate-400">Average cost across tracked positions.</p>
              </div>
              <div className="wa-metric-card">
                <p className="text-xs uppercase tracking-[0.18em] text-slate-500">Unrealized P/L</p>
                <p className={`wa-metric-value ${portfolioMetrics.unrealizedValue >= 0 ? "text-emerald-300" : "text-rose-300"}`}>
                  {formatCurrency(portfolioMetrics.unrealizedValue)}
                </p>
                <p className="mt-2 text-sm text-slate-400">{formatPercent(portfolioMetrics.unrealizedPct)} vs. tracked cost basis.</p>
              </div>
              <div className="wa-metric-card">
                <p className="text-xs uppercase tracking-[0.18em] text-slate-500">Positions</p>
                <p className="wa-metric-value">{portfolioMetrics.positions}</p>
                <p className="mt-2 text-sm text-slate-400">Editable in the holdings workspace below.</p>
              </div>
            </div>
          </section>

          {isMockMode ? (
            <p className="wa-status-banner wa-status-banner-warning text-sm">
              Supabase env not found. Running in local mock mode while preserving the same dashboard workflow.
            </p>
          ) : null}
          {error ? <p className="wa-status-banner wa-status-banner-danger text-sm">{error}</p> : null}

          <PortfolioTable
            holdings={holdings}
            onUpdateHolding={onUpdateHolding}
            onDeleteHolding={onDeleteHolding}
          />

          <section className="grid gap-4 xl:grid-cols-[minmax(0,0.92fr)_minmax(320px,0.78fr)]">
            <form className="wa-card wa-surface-section" onSubmit={onAddHolding}>
              <p className="wa-section-label">Manual Entry</p>
              <h2 className="text-2xl font-semibold">Add a position</h2>
              <p className="mt-2 text-sm wa-copy-muted">Capture a ticker, share count, and average cost basis without leaving the dashboard.</p>

              <div className="mt-6 grid gap-3 md:grid-cols-3">
                <input
                  className="wa-input"
                  placeholder="Ticker"
                  value={ticker}
                  onChange={(event) => setTicker(event.target.value.toUpperCase())}
                  required
                  disabled={isFormDisabled}
                />
                <input
                  className="wa-input"
                  placeholder="Shares"
                  type="number"
                  min="0.000001"
                  step="0.000001"
                  value={shares}
                  onChange={(event) => setShares(event.target.value)}
                  required
                  disabled={isFormDisabled}
                />
                <input
                  className="wa-input"
                  placeholder="Avg Cost Basis"
                  type="number"
                  min="0.01"
                  step="0.01"
                  value={avgCostBasis}
                  onChange={(event) => setAvgCostBasis(event.target.value)}
                  required
                  disabled={isFormDisabled}
                />
              </div>

              <div className="mt-5 flex flex-wrap items-center gap-3">
                <button className="wa-button-primary px-4 py-3 text-sm" disabled={isFormDisabled}>
                  Add Holding
                </button>
                <p className="text-sm text-slate-500">Ideal for small adjustments or new manual entries before a larger import.</p>
              </div>
            </form>

            <section className="wa-card wa-surface-section">
              <p className="wa-section-label">Bulk Import</p>
              <h2 className="text-2xl font-semibold">Upload portfolio history</h2>
              <p className="mt-2 text-sm wa-copy-muted">Headers required: `ticker`, `shares`, `avg_cost_basis`.</p>

              <div className="mt-6 space-y-3">
                <input
                  className="wa-file-input"
                  type="file"
                  accept=".csv,text/csv"
                  onChange={(event) => {
                    const nextFile = event.target.files?.[0] ?? null;
                    setCsvFile(nextFile);
                    setCsvPreview(null);
                    setCsvCommit(null);
                    setCsvValidRowsData([]);
                  }}
                />
                <div className="flex flex-wrap gap-3">
                  <button
                    className="wa-button-secondary px-4 py-3 text-sm"
                    type="button"
                    onClick={onPreviewCsv}
                    disabled={!csvFile || isCsvLoading || isFormDisabled}
                  >
                    {isCsvLoading ? "Working..." : "Preview CSV"}
                  </button>
                  <button
                    className="wa-button-primary px-4 py-3 text-sm"
                    type="button"
                    onClick={onCommitCsv}
                    disabled={!csvFile || isCsvLoading || isFormDisabled || (csvPreview?.validRows ?? 0) <= 0}
                  >
                    Commit CSV
                  </button>
                </div>
              </div>

              {csvPreview ? (
                <div className="mt-5 rounded-2xl bg-[rgba(6,14,32,0.34)] p-4 text-sm">
                  <p className="font-medium text-slate-100">
                    Preview: {csvPreview.validRows} valid rows, {csvPreview.invalidRows.length} invalid rows.
                  </p>
                  {csvPreview.invalidRows.length > 0 ? (
                    <ul className="mt-3 space-y-1 text-rose-300">
                      {csvPreview.invalidRows.slice(0, 10).map((row) => (
                        <li key={`${row.row}-${row.error}`}>
                          Row {row.row}: {row.error}
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </div>
              ) : null}

              {csvCommit ? <p className="mt-4 text-sm text-emerald-300">Commit complete. Created {csvCommit.createdCount} holdings.</p> : null}
              {isMockMode && csvValidRowsData.length > 0 ? (
                <p className="mt-4 text-xs text-slate-500">Mock mode commit uses local parsing instead of the API upload flow.</p>
              ) : null}
            </section>
          </section>
        </section>

        <AgentPanel accessToken={accessToken} />
      </div>
    </main>
  );
}
