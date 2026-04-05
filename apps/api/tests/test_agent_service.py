from contextlib import asynccontextmanager

import pytest

from app.agent import service
from app.schemas.portfolio import CitationOut


def test_run_agent_reasoning_fallback_without_groq_key() -> None:
    service.settings.agent_use_groq = True
    service.settings.groq_api_key = ""

    result = service.run_agent_reasoning(
        user_id="user-1",
        user_prompt="What is the latest sentiment on PLTR?",
        session_id="session-1",
        history=[],
    )

    assert result.reasoning_source == "fallback_deterministic"
    assert result.fallback_reason == "missing_groq_api_key"
    assert "What is the latest sentiment on PLTR?" in result.reply
    assert result.citations == []
    assert result.tools_used == []
    assert result.agent_run_id is None


def test_run_agent_reasoning_groq_success(monkeypatch) -> None:
    monkeypatch.setattr(service.settings, "agent_use_groq", True)
    monkeypatch.setattr(service.settings, "groq_api_key", "test-key")

    def fake_reasoner(_prompt: str, deps: service.AgentDeps) -> service.AgentChatStructuredOut:
        deps.tool_audit.agent_run_id = "run-123"
        deps.tool_audit.mark_tool_used("search_news_evidence")
        deps.tool_audit.register_citation(
            CitationOut(
                id="news:PLTR:1",
                kind="news",
                label="Palantir sentiment improves after contract win",
                source="Reuters",
                url="https://example.com/pltr",
                published_at="now",
                excerpt="Palantir sentiment improved after a contract-related catalyst.",
            )
        )
        return service.AgentChatStructuredOut(
            reply="Latest sentiment on Palantir looks positive after recent contract-related coverage.",
            citation_ids=["news:PLTR:1"],
        )

    monkeypatch.setattr(service, "_run_groq_reasoner", fake_reasoner)

    result = service.run_agent_reasoning(
        user_id="user-1",
        user_prompt="What's the latest sentiment on Palantir?",
        session_id="session-2",
        history=[service.ChatTurn(role="assistant", content="We were discussing Palantir earlier.")],
    )

    assert result.reasoning_source == "groq_gpt_oss_120b"
    assert result.fallback_reason is None
    assert "Palantir" in result.reply
    assert result.tools_used == ["search_news_evidence"]
    assert result.agent_run_id == "run-123"
    assert any(c.id == "news:PLTR:1" and c.kind == "news" for c in result.citations)


def test_sanitize_citation_ids_ignores_unknown_and_duplicate_ids() -> None:
    audit = service.ToolAudit(
        citations={
            "market:AAPL": CitationOut(id="market:AAPL", kind="market", label="AAPL snapshot", source="yfinance"),
            "news:AAPL:1": CitationOut(id="news:AAPL:1", kind="news", label="AAPL news", source="Reuters"),
        }
    )

    citations = service._sanitize_citation_ids(
        ["news:AAPL:1", "missing", "news:AAPL:1", "market:AAPL"],
        audit,
    )

    assert [citation.id for citation in citations] == ["news:AAPL:1", "market:AAPL"]


def test_build_user_prompt_includes_history() -> None:
    prompt = service._build_user_prompt(
        "What about now?",
        [
            service.ChatTurn(role="user", content="How is Palantir looking?"),
            service.ChatTurn(role="assistant", content="Sentiment was improving."),
        ],
    )

    assert "User: How is Palantir looking?" in prompt
    assert "Assistant: Sentiment was improving." in prompt
    assert "Current user message: What about now?" in prompt


def test_record_tool_execution_stores_audit_payload() -> None:
    deps = service.AgentDeps(
        user_id="user-1",
        session_id="session-3",
        history=[],
        tool_audit=service.ToolAudit(),
    )

    started_at = service.perf_counter()
    service._record_tool_execution(
        deps,
        tool_name="fetch_market_context",
        tool_args={"ticker": "AAPL"},
        result={"last_price": 190.0},
        cached=False,
        started_at=started_at,
    )

    assert deps.tool_audit.tool_executions[0]["tool_name"] == "fetch_market_context"
    assert deps.tool_audit.tool_executions[0]["tool_args"] == {"ticker": "AAPL"}
    assert deps.tool_audit.tool_executions[0]["result"] == {"last_price": 190.0}


def test_run_groq_reasoner_retries_once_on_structured_output_error(monkeypatch) -> None:
    class FakeResult:
        run_id = "run-structured-retry"

        def __init__(self) -> None:
            self.output = service.AgentChatStructuredOut(
                reply="META looks oversold, but trend confirmation is still weak.",
                citation_ids=[],
            )

    class FakeAgent:
        def __init__(self) -> None:
            self.prompts: list[str] = []

        def run_sync(self, *, user_prompt, **_kwargs):
            self.prompts.append(user_prompt)
            if len(self.prompts) == 1:
                raise ValueError("1 validation error: Invalid JSON for final_result")
            return FakeResult()

    fake_agent = FakeAgent()
    monkeypatch.setattr(service, "_get_groq_agent", lambda: fake_agent)

    deps = service.AgentDeps(
        user_id="user-1",
        session_id="session-4",
        history=[],
        tool_audit=service.ToolAudit(),
    )

    result = service._run_groq_reasoner("Should I add to META here?", deps)

    assert result.reply == "META looks oversold, but trend confirmation is still weak."
    assert deps.tool_audit.agent_run_id == "run-structured-retry"
    assert len(fake_agent.prompts) == 2
    assert "IMPORTANT OUTPUT REQUIREMENT" in fake_agent.prompts[1]


@pytest.mark.asyncio
async def test_stream_agent_reasoning_fallback_without_groq_key() -> None:
    service.settings.agent_use_groq = True
    service.settings.groq_api_key = ""

    events = [
        event
        async for event in service.stream_agent_reasoning(
            user_id="user-1",
            user_prompt="What's the latest sentiment on PLTR?",
            session_id="session-5",
            history=[],
        )
    ]

    assert [event.event for event in events] == ["status", "status", "answer", "final", "done"]
    assert events[0].data["phase"] == "collecting_context"
    assert events[1].data["phase"] == "finalizing"
    assert "What's the latest sentiment on PLTR?" in events[2].data["content"]


@pytest.mark.asyncio
async def test_stream_agent_reasoning_success_emits_progressive_answer(monkeypatch) -> None:
    monkeypatch.setattr(service.settings, "agent_use_groq", True)
    monkeypatch.setattr(service.settings, "groq_api_key", "test-key")

    class FakeStreamResult:
        async def stream_text(self, *, delta=False, debounce_by=0.03):
            assert delta is True
            yield "Partial"
            yield " reply"

        async def get_output(self):
            return "Partial reply"

        def all_messages(self):
            class Message:
                run_id = "run-stream-123"

            return [Message()]

    class FakeAgent:
        @asynccontextmanager
        async def run_stream(self, **_kwargs):
            deps = _kwargs["deps"]
            deps.tool_audit.mark_tool_used("search_news_evidence")
            deps.tool_audit.register_citation(
                CitationOut(
                    id="news:PLTR:1",
                    kind="news",
                    label="Palantir wins contract",
                    source="Reuters",
                    url="https://example.com/pltr",
                )
            )
            yield FakeStreamResult()

    monkeypatch.setattr(service, "_get_groq_agent", lambda: FakeAgent())

    async def fake_logger(*_args, **_kwargs):
        return None

    monkeypatch.setattr(service, "_log_agent_events", fake_logger)

    events = [
        event
        async for event in service.stream_agent_reasoning(
            user_id="user-1",
            user_prompt="What's the latest sentiment on PLTR?",
            session_id="session-6",
            history=[],
        )
    ]

    assert [event.event for event in events] == ["status", "status", "answer", "answer", "status", "final", "done"]
    assert events[2].data["content"] == "Partial"
    assert events[3].data["content"] == "Partial reply"
    assert events[5].data["reply"] == "Partial reply"
    assert events[5].data["tools_used"] == ["search_news_evidence"]
    assert events[5].data["agent_run_id"] == "run-stream-123"
