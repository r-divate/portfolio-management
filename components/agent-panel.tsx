"use client";

import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import { agentChatStream } from "@/lib/api";
import type { ChatMessage } from "@/lib/types";

type Props = {
  accessToken: string | null;
};

function relativeTime(timestamp: number): string {
  const diffMs = Math.max(0, Date.now() - timestamp);
  const minutes = Math.floor(diffMs / 60000);
  if (minutes < 1) return "Updated just now";
  if (minutes === 1) return "Updated 1 minute ago";
  return `Updated ${minutes} minutes ago`;
}

function isHistoryRole(role: ChatMessage["role"]): role is "user" | "assistant" {
  return role === "user" || role === "assistant";
}

export function AgentPanel({ accessToken }: Props) {
  const [draft, setDraft] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [sessionId, setSessionId] = useState(() => crypto.randomUUID());
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: crypto.randomUUID(),
      role: "assistant",
      content:
        "Ready when you are. Ask about sentiment, holdings, technicals, options, or a follow-up from this thread and I’ll use the right tools for the question.",
      timestamp: Date.now(),
      status: "sent",
      meta: "AI",
      includeInHistory: false
    }
  ]);

  const threadRef = useRef<HTMLDivElement | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const lastMessageTimestamp = messages[messages.length - 1]?.timestamp ?? Date.now();
  const visibleMessageCount = messages.filter((message) => message.role !== "system").length;

  useEffect(() => {
    if (!threadRef.current) return;
    threadRef.current.scrollTop = threadRef.current.scrollHeight;
  }, [messages]);

  useEffect(() => () => abortRef.current?.abort(), []);

  function resetSession() {
    setSessionId(crypto.randomUUID());
    setDraft("");
    setMessages([
      {
        id: crypto.randomUUID(),
        role: "assistant",
        content: "Fresh strategist session started. Ask about any holding, signal, or options setup.",
        timestamp: Date.now(),
        status: "sent",
        meta: "AI",
        includeInHistory: false
      }
    ]);
  }

  async function onSend(explicitMessage?: string) {
    const text = (explicitMessage ?? draft).trim();
    if (!text || isLoading) return;

    if (!accessToken) {
      setMessages((prev) => [
        ...prev,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: "Confirm your authenticated session before sending a strategist request.",
          timestamp: Date.now(),
          status: "error",
          meta: "Action required",
          includeInHistory: false
        }
      ]);
      return;
    }

    const pendingId = crypto.randomUUID();
    abortRef.current?.abort();
    const abortController = new AbortController();
    abortRef.current = abortController;
    const history = messages.reduce<Array<{ role: "user" | "assistant"; content: string }>>((acc, message) => {
      if (message.includeInHistory === false || message.status !== "sent" || !isHistoryRole(message.role)) {
        return acc;
      }
      acc.push({
        role: message.role,
        content: message.content
      });
      return acc;
    }, []);

    setDraft("");
    setIsLoading(true);
    setMessages((prev) => [
      ...prev,
      {
        id: crypto.randomUUID(),
        role: "user",
        content: text,
        timestamp: Date.now(),
        status: "sent",
        meta: "You",
        includeInHistory: true
      },
      {
        id: pendingId,
        role: "assistant",
        content: "Analyzing context...",
        timestamp: Date.now(),
        status: "sending",
        meta: "AI",
        includeInHistory: true
      }
    ]);

    try {
      await agentChatStream(
        accessToken,
        {
          message: text,
          sessionId,
          history
        },
        {
          onStatus: (event) => {
            setMessages((prev) =>
              prev.map((message) =>
                message.id === pendingId
                  ? {
                      ...message,
                      meta: event.label
                    }
                  : message
              )
            );
          },
          onAnswer: (event) => {
            setMessages((prev) =>
              prev.map((message) =>
                message.id === pendingId
                  ? {
                      ...message,
                      content: event.content
                    }
                  : message
              )
            );
          },
          onFinal: (result) => {
            const metaParts: string[] = [];
            if (result.reasoningSource) metaParts.push(`Source: ${result.reasoningSource}`);
            if (result.modelId) metaParts.push(`Model: ${result.modelId}`);
            if (result.toolsUsed.length > 0) metaParts.push(`Tools: ${result.toolsUsed.join(", ")}`);
            if (result.agentRunId) metaParts.push(`Run: ${result.agentRunId}`);
            if (result.fallbackReason) metaParts.push(`Fallback: ${result.fallbackReason}`);

            setMessages((prev) =>
              prev.map((message) =>
                message.id === pendingId
                  ? {
                      ...message,
                      content: result.reply,
                      citations: result.citations,
                      meta: metaParts.length > 0 ? metaParts.join(" · ") : "AI"
                    }
                  : message
              )
            );
          },
          onError: (event) => {
            setMessages((prev) =>
              prev.map((message) =>
                message.id === pendingId
                  ? {
                      ...message,
                      content: event.message,
                      status: "error",
                      timestamp: Date.now(),
                      meta: "Request failed"
                    }
                  : message
              )
            );
          },
          onDone: () => {
            setMessages((prev) =>
              prev.map((message) =>
                message.id === pendingId
                  ? {
                      ...message,
                      status: message.status === "error" ? "error" : "sent",
                      timestamp: Date.now()
                    }
                  : message
              )
            );
          }
        },
        abortController.signal
      );
    } catch (cause) {
      if (cause instanceof DOMException && cause.name === "AbortError") {
        return;
      }
      setMessages((prev) =>
        prev.map((message) =>
          message.id === pendingId
            ? {
                ...message,
                content: cause instanceof Error ? cause.message : "Failed to contact the strategist.",
                status: "error",
                timestamp: Date.now(),
                meta: "Request failed"
              }
            : message
        )
      );
    } finally {
      if (abortRef.current === abortController) {
        abortRef.current = null;
      }
      setIsLoading(false);
    }
  }

  return (
    <aside className="wa-card wa-chat-shell h-[80vh] overflow-hidden md:sticky md:top-4 md:h-[calc(100vh-2rem)]">
      <header className="wa-chat-header p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="wa-section-label">AI Strategist</p>
            <h2 className="text-2xl font-semibold">Omni-Agent</h2>
            <p className="mt-2 text-sm wa-copy-muted">
              {relativeTime(lastMessageTimestamp)} · {visibleMessageCount} messages in this working thread
            </p>
          </div>
          <button type="button" onClick={resetSession} className="wa-button-secondary px-3 py-2 text-xs font-semibold">
            New Chat
          </button>
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          <span className="wa-chat-chip">Portfolio-aware</span>
          <span className="wa-chat-chip">News evidence</span>
          <span className="wa-chat-chip">Options screening</span>
        </div>
      </header>

      <div ref={threadRef} className="wa-chat-thread px-4 py-5">
        {messages.map((message) => {
          if (message.role === "system") {
            return (
              <div key={message.id} className="wa-msg-row wa-msg-row-system">
                <p className="wa-msg-system">{message.content}</p>
              </div>
            );
          }

          const isUser = message.role === "user";
          return (
            <div key={message.id} className={`wa-msg-row ${isUser ? "wa-msg-row-user" : "wa-msg-row-ai"}`}>
              {!isUser ? <div className="wa-msg-avatar">AI</div> : null}
              <div className={`wa-msg-bubble ${isUser ? "wa-msg-bubble-user" : "wa-msg-bubble-ai"} wa-msg-${message.status}`}>
                {isUser ? (
                  <p className="whitespace-pre-wrap leading-relaxed">{message.content}</p>
                ) : (
                  <div className="wa-msg-content">
                    <ReactMarkdown>{message.content}</ReactMarkdown>
                  </div>
                )}
                {message.meta ? <p className="wa-msg-meta">{message.meta}</p> : null}
                {!isUser && message.citations && message.citations.length > 0 ? (
                  <div className="wa-citations">
                    <p className="wa-citations-title">Evidence</p>
                    <ul className="wa-citations-list">
                      {message.citations.map((citation) => (
                        <li key={`${message.id}-${citation.id}`} className="wa-citations-item">
                          <span className="wa-citation-id">[{citation.id}]</span>{" "}
                          {citation.url ? (
                            <a href={citation.url} target="_blank" rel="noreferrer" className="wa-citation-link">
                              {citation.label}
                            </a>
                          ) : (
                            <span>{citation.label}</span>
                          )}
                          <span className="wa-citation-source"> ({citation.source})</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}
              </div>
              {isUser ? <div className="wa-msg-avatar">YOU</div> : null}
            </div>
          );
        })}
      </div>

      <div className="wa-chat-composer-wrap p-4">
        <div className="wa-chat-composer">
          <textarea
            className="wa-chat-input"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            rows={2}
            placeholder="Ask about a holding, thesis, earnings setup, or options trade..."
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                void onSend();
              }
            }}
          />
          <button className="wa-chat-send" onClick={() => void onSend()} disabled={isLoading || draft.trim().length === 0} aria-label="Send message">
            {isLoading ? "..." : "->"}
          </button>
        </div>
      </div>
    </aside>
  );
}
