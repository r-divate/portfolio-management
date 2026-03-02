from pydantic import BaseModel, Field
from fastapi import APIRouter

from app.agent.router import ToolRouter
from app.schemas.portfolio import DecisionCardOut

router = APIRouter(prefix="/agent", tags=["agent"])
tool_router = ToolRouter()


class AgentChatIn(BaseModel):
    message: str = Field(min_length=1)
    ticker: str = Field(min_length=1)
    cash_reserve: float = Field(default=0, ge=0)


class AgentChatOut(BaseModel):
    reply: str
    decision_card: DecisionCardOut


@router.post("/chat", response_model=AgentChatOut)
def chat(payload: AgentChatIn) -> AgentChatOut:
    card = tool_router.run_recommendation(payload.ticker, payload.cash_reserve)
    return AgentChatOut(
        reply=(
            f"Analyzed {payload.ticker.upper()} with deterministic tools: "
            "get_portfolio_data, fetch_market_context, search_latest_news."
        ),
        decision_card=card,
    )
