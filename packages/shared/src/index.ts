export type Decision = "BUY" | "SELL" | "HOLD";

export type MarketContextDTO = {
  ticker: string;
  lastPrice: number;
  rsi14?: number;
  ma20?: number;
  ma50?: number;
};

export type NewsItemDTO = {
  title: string;
  source: string;
  url: string;
  publishedAt: string;
};

export type OptionStrategy = "COVERED_CALL" | "CASH_SECURED_PUT";

export type OptionIdeaDTO = {
  strategy: OptionStrategy;
  underlying: string;
  expiry?: string;
  strike?: number;
  targetDelta?: number;
  ivRank?: number;
  riskNotes: string[];
};

export type DecisionCardDTO = {
  decision: Decision;
  confidence: number;
  rationale: string[];
  optionsIdeas: OptionIdeaDTO[];
};
