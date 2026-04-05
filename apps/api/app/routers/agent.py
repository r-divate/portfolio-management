import json
from collections.abc import AsyncIterator

from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.agent.service import AgentStreamEvent, ChatTurn, run_agent_reasoning, stream_agent_reasoning
from app.core.auth import AuthUser, get_current_user
from app.schemas.portfolio import CitationOut

router = APIRouter(prefix="/agent", tags=["agent"])


class AgentChatIn(BaseModel):
    message: str = Field(min_length=1)
    session_id: str | None = None
    history: list[ChatTurn] = Field(default_factory=list)


class AgentChatOut(BaseModel):
    reply: str
    citations: list[CitationOut]
    tools_used: list[str]
    agent_run_id: str | None = None
    reasoning_source: str
    model_id: str
    prompt_version: str
    fallback_reason: str | None = None


def _encode_sse(event: str, data: dict) -> bytes:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n".encode("utf-8")


@router.post("/chat", response_model=AgentChatOut)
def chat(payload: AgentChatIn, user: AuthUser = Depends(get_current_user)) -> AgentChatOut:
    result = run_agent_reasoning(
        user_id=user.user_id,
        user_prompt=payload.message,
        session_id=payload.session_id,
        history=payload.history,
    )
    return AgentChatOut(
        reply=result.reply,
        citations=result.citations,
        tools_used=result.tools_used,
        agent_run_id=result.agent_run_id,
        reasoning_source=result.reasoning_source,
        model_id=result.model_id,
        prompt_version=result.prompt_version,
        fallback_reason=result.fallback_reason,
    )


@router.post("/chat/stream")
async def chat_stream(payload: AgentChatIn, user: AuthUser = Depends(get_current_user)) -> StreamingResponse:
    async def event_stream() -> AsyncIterator[bytes]:
        async for stream_event in stream_agent_reasoning(
            user_id=user.user_id,
            user_prompt=payload.message,
            session_id=payload.session_id,
            history=payload.history,
        ):
            yield _encode_sse(stream_event.event, stream_event.data)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
