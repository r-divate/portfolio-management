from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.agent import service
from app.agent.router import ToolRouter
from app.core.auth import AuthUser, get_current_user
from app.routers.agent import router as agent_http_router


def test_allowed_tools() -> None:
    router = ToolRouter()
    assert "fetch_market_context" in router.allowed_tools
    assert "search_news_evidence" in router.allowed_tools
    assert "fetch_options_chain_data" in router.allowed_tools


def test_chat_stream_route_returns_sse(monkeypatch) -> None:
    app = FastAPI()
    app.include_router(agent_http_router, prefix="/api/v1")
    app.dependency_overrides[get_current_user] = lambda: AuthUser(user_id="user-1")

    async def fake_stream_agent_reasoning(**_kwargs):
        yield service.AgentStreamEvent("status", {"phase": "reasoning", "label": "Reasoning"})
        yield service.AgentStreamEvent(
            "final",
            {
                "reply": "Streamed reply",
                "citations": [],
                "tools_used": [],
                "agent_run_id": None,
                "reasoning_source": "groq_gpt_oss_120b",
                "model_id": "openai/gpt-oss-120b",
                "prompt_version": service.PROMPT_VERSION,
                "fallback_reason": None,
            },
        )
        yield service.AgentStreamEvent("done", {})

    monkeypatch.setattr("app.routers.agent.stream_agent_reasoning", fake_stream_agent_reasoning)

    with TestClient(app) as client:
        with client.stream(
            "POST",
            "/api/v1/agent/chat/stream",
            json={"message": "hello", "session_id": "session-1", "history": []},
        ) as response:
            body = "".join(response.iter_text())

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "event: status" in body
    assert "event: final" in body
    assert "event: done" in body
