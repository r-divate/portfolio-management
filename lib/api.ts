import type {
  ChatCitation,
  ChatStreamAnswerEvent,
  ChatStreamErrorEvent,
  ChatStreamFinalEvent,
  ChatStreamStatusEvent,
  CsvImportResult,
  Holding
} from "@/lib/types";

function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_URL;
  if (configured) {
    return configured;
  }

  return process.env.NODE_ENV === "development" ? "http://localhost:8000" : "";
}

type ApiHolding = {
  id: string;
  user_id: string;
  ticker: string;
  shares: number;
  avg_cost_basis: number;
  created_at?: string;
};

type AgentChatApiResponse = {
  reply: string;
  reasoning_source?: string;
  model_id?: string;
  prompt_version?: string;
  fallback_reason?: string | null;
  tools_used?: string[];
  agent_run_id?: string | null;
  citations?: Array<{
    id: string;
    kind: "market" | "news" | "option";
    label: string;
    source: string;
    url?: string | null;
    published_at?: string | null;
    excerpt?: string | null;
  }>;
};

type AgentChatRequest = {
  message: string;
  sessionId: string;
  history: Array<{ role: "user" | "assistant"; content: string }>;
};

type CsvImportApiResponse = {
  mode: "preview" | "commit";
  valid_rows: number;
  invalid_rows: Array<{
    row: number;
    error: string;
    data: Record<string, string>;
  }>;
  created_count: number;
};

function mapHolding(row: ApiHolding): Holding {
  return {
    id: row.id,
    ticker: row.ticker,
    shares: row.shares,
    avgCostBasis: row.avg_cost_basis,
    lastPrice: row.avg_cost_basis
  };
}

export async function listHoldings(accessToken: string): Promise<Holding[]> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/portfolio/holdings`, {
    headers: {
      Authorization: `Bearer ${accessToken}`
    }
  });

  if (!response.ok) {
    throw new Error(`Failed to list holdings (${response.status})`);
  }

  const data = (await response.json()) as ApiHolding[];
  return data.map(mapHolding);
}

export async function createHolding(
  accessToken: string,
  payload: { ticker: string; shares: number; avgCostBasis: number }
): Promise<void> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/portfolio/holdings`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`
    },
    body: JSON.stringify({
      ticker: payload.ticker,
      shares: payload.shares,
      avg_cost_basis: payload.avgCostBasis
    })
  });

  if (!response.ok) {
    throw new Error(`Failed to create holding (${response.status})`);
  }
}

export async function updateHolding(
  accessToken: string,
  holdingId: string,
  payload: { ticker: string; shares: number; avgCostBasis: number }
): Promise<void> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/portfolio/holdings/${holdingId}`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`
    },
    body: JSON.stringify({
      ticker: payload.ticker,
      shares: payload.shares,
      avg_cost_basis: payload.avgCostBasis
    })
  });

  if (!response.ok) {
    throw new Error(`Failed to update holding (${response.status})`);
  }
}

export async function deleteHolding(accessToken: string, holdingId: string): Promise<void> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/portfolio/holdings/${holdingId}`, {
    method: "DELETE",
    headers: {
      Authorization: `Bearer ${accessToken}`
    }
  });

  if (!response.ok) {
    throw new Error(`Failed to delete holding (${response.status})`);
  }
}

export async function agentChat(
  accessToken: string,
  payload: AgentChatRequest
): Promise<{
  reply: string;
  citations: ChatCitation[];
  toolsUsed: string[];
  agentRunId?: string | null;
  reasoningSource?: string;
  modelId?: string;
  promptVersion?: string;
  fallbackReason?: string | null;
}> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/agent/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`
    },
    body: JSON.stringify({
      message: payload.message,
      session_id: payload.sessionId,
      history: payload.history
    })
  });

  if (!response.ok) {
    throw new Error(`Agent request failed (${response.status})`);
  }

  const data = (await response.json()) as AgentChatApiResponse;
  return mapChatResponse(data);
}

function mapChatCitation(citation: NonNullable<AgentChatApiResponse["citations"]>[number]): ChatCitation {
  return {
    id: citation.id,
    kind: citation.kind,
    label: citation.label,
    source: citation.source,
    url: citation.url ?? null,
    publishedAt: citation.published_at ?? null,
    excerpt: citation.excerpt ?? null
  };
}

function mapChatResponse(data: AgentChatApiResponse): ChatStreamFinalEvent {
  return {
    reply: data.reply,
    reasoningSource: data.reasoning_source,
    modelId: data.model_id,
    promptVersion: data.prompt_version,
    fallbackReason: data.fallback_reason,
    toolsUsed: data.tools_used ?? [],
    agentRunId: data.agent_run_id ?? null,
    citations: (data.citations ?? []).map(mapChatCitation)
  };
}

type StreamHandlers = {
  onStatus?: (event: ChatStreamStatusEvent) => void;
  onAnswer?: (event: ChatStreamAnswerEvent) => void;
  onFinal?: (event: ChatStreamFinalEvent) => void;
  onError?: (event: ChatStreamErrorEvent) => void;
  onDone?: () => void;
};

function consumeSseChunk(chunk: string, handlers: StreamHandlers): void {
  const lines = chunk.split("\n");
  let eventName = "message";
  const dataLines: string[] = [];

  for (const line of lines) {
    if (line.startsWith("event:")) {
      eventName = line.slice("event:".length).trim();
      continue;
    }
    if (line.startsWith("data:")) {
      dataLines.push(line.slice("data:".length).trim());
    }
  }

  const raw = dataLines.join("\n");
  const data = raw ? JSON.parse(raw) : {};

  if (eventName === "status") handlers.onStatus?.(data as ChatStreamStatusEvent);
  else if (eventName === "answer") handlers.onAnswer?.(data as ChatStreamAnswerEvent);
  else if (eventName === "final") handlers.onFinal?.(mapChatResponse(data as AgentChatApiResponse));
  else if (eventName === "error") handlers.onError?.(data as ChatStreamErrorEvent);
  else if (eventName === "done") handlers.onDone?.();
}

export async function agentChatStream(
  accessToken: string,
  payload: AgentChatRequest,
  handlers: StreamHandlers,
  signal?: AbortSignal
): Promise<void> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/agent/chat/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`
    },
    body: JSON.stringify({
      message: payload.message,
      session_id: payload.sessionId,
      history: payload.history
    }),
    signal
  });

  if (!response.ok) {
    throw new Error(`Agent stream failed (${response.status})`);
  }

  if (!response.body) {
    throw new Error("Agent stream response body was empty.");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    buffer += decoder.decode(value ?? new Uint8Array(), { stream: !done });

    let delimiterIndex = buffer.indexOf("\n\n");
    while (delimiterIndex >= 0) {
      const chunk = buffer.slice(0, delimiterIndex).trim();
      buffer = buffer.slice(delimiterIndex + 2);
      if (chunk) {
        consumeSseChunk(chunk, handlers);
      }
      delimiterIndex = buffer.indexOf("\n\n");
    }

    if (done) {
      const finalChunk = buffer.trim();
      if (finalChunk) {
        consumeSseChunk(finalChunk, handlers);
      }
      break;
    }
  }
}

export async function importHoldingsCsv(
  accessToken: string,
  file: File,
  mode: "preview" | "commit"
): Promise<CsvImportResult> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${getApiBaseUrl()}/api/v1/portfolio/holdings/import-csv?mode=${mode}`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${accessToken}`
    },
    body: formData
  });

  if (!response.ok) {
    throw new Error(`CSV import failed (${response.status})`);
  }

  const data = (await response.json()) as CsvImportApiResponse;
  return {
    mode: data.mode,
    validRows: data.valid_rows,
    invalidRows: data.invalid_rows,
    createdCount: data.created_count
  };
}
