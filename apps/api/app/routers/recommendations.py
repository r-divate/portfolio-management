from pydantic import BaseModel, Field
from fastapi import APIRouter

from app.agent.router import ToolRouter
from app.schemas.portfolio import DecisionCardOut

router = APIRouter(prefix="/recommendations", tags=["recommendations"])
_tool_router = ToolRouter()


class RecommendationIn(BaseModel):
    ticker: str = Field(min_length=1)
    cash_reserve: float = Field(default=0, ge=0)


@router.post("/generate", response_model=DecisionCardOut)
def generate(payload: RecommendationIn) -> DecisionCardOut:
    return _tool_router.run_recommendation(payload.ticker, payload.cash_reserve)
