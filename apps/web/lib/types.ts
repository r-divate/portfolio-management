export type Holding = {
  id: string;
  ticker: string;
  shares: number;
  avgCostBasis: number;
  lastPrice: number;
};

export type DecisionCard = {
  decision: "BUY" | "SELL" | "HOLD";
  confidence: number;
  rationale: string[];
};
