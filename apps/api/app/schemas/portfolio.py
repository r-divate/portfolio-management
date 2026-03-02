from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HoldingIn(BaseModel):
    ticker: str = Field(min_length=1, max_length=12)
    shares: float = Field(gt=0)
    avg_cost_basis: float = Field(gt=0)


class HoldingOut(HoldingIn):
    id: str
    user_id: str
    created_at: datetime | None = None


class MarketContextOut(BaseModel):
    ticker: str
    last_price: float
    rsi_14: float | None = None
    ma_20: float | None = None
    ma_50: float | None = None


class NewsItem(BaseModel):
    title: str
    source: str
    url: str
    published_at: str


class DecisionCardOut(BaseModel):
    decision: Literal["BUY", "SELL", "HOLD"]
    confidence: float = Field(ge=0, le=1)
    rationale: list[str]
    options_ideas: list[str]
