import { afterEach, describe, expect, it, vi } from "vitest";

import { agentChatStream } from "./lib/api";

describe("agentChatStream", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("parses streamed SSE events in order", async () => {
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(
          new TextEncoder().encode(
            [
              'event: status\ndata: {"phase":"reasoning","label":"Reasoning"}\n\n',
              'event: answer\ndata: {"content":"Partial reply"}\n\n',
              'event: final\ndata: {"reply":"Final reply","citations":[],"tools_used":["search_news_evidence"],"reasoning_source":"groq_gpt_oss_120b","model_id":"openai/gpt-oss-120b","prompt_version":"v2"}\n\n',
              "event: done\ndata: {}\n\n"
            ].join("")
          )
        );
        controller.close();
      }
    });

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        body
      })
    );

    const phases: string[] = [];
    const answers: string[] = [];
    const finals: string[] = [];
    let done = false;

    await agentChatStream(
      "token",
      {
        message: "hello",
        sessionId: "session-1",
        history: []
      },
      {
        onStatus: (event) => phases.push(event.phase),
        onAnswer: (event) => answers.push(event.content),
        onFinal: (event) => finals.push(event.reply),
        onDone: () => {
          done = true;
        }
      }
    );

    expect(phases).toEqual(["reasoning"]);
    expect(answers).toEqual(["Partial reply"]);
    expect(finals).toEqual(["Final reply"]);
    expect(done).toBe(true);
  });
});
