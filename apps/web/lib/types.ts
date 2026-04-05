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
  optionsIdeas: string[];
};

export type ChatMessageRole = "user" | "assistant" | "system";
export type ChatMessageStatus = "sending" | "sent" | "error";

export type ChatCitation = {
  id: string;
  kind: "market" | "news" | "option";
  label: string;
  source: string;
  url?: string | null;
  publishedAt?: string | null;
  excerpt?: string | null;
};

export type ChatMessage = {
  id: string;
  role: ChatMessageRole;
  content: string;
  timestamp: number;
  status: ChatMessageStatus;
  meta?: string;
  citations?: ChatCitation[];
  includeInHistory?: boolean;
};

export type ChatStreamStatusEvent = {
  phase: "collecting_context" | "reasoning" | "finalizing";
  label: string;
};

export type ChatStreamAnswerEvent = {
  content: string;
};

export type ChatStreamFinalEvent = {
  reply: string;
  citations: ChatCitation[];
  toolsUsed: string[];
  agentRunId?: string | null;
  reasoningSource?: string;
  modelId?: string;
  promptVersion?: string;
  fallbackReason?: string | null;
};

export type ChatStreamErrorEvent = {
  message: string;
};

export type CsvInvalidRow = {
  row: number;
  error: string;
  data: Record<string, string>;
};

export type CsvImportResult = {
  mode: "preview" | "commit";
  validRows: number;
  invalidRows: CsvInvalidRow[];
  createdCount: number;
};
