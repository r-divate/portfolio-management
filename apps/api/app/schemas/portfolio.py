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
    excerpt: str | None = None
    relevance_score: float | None = None


class DecisionCardOut(BaseModel):
    decision: Literal["BUY", "SELL", "HOLD"]
    confidence: float = Field(ge=0, le=1)
    rationale: list[str]
    options_ideas: list[str]


class OptionContractOut(BaseModel):
    option_symbol: str
    ticker: str
    option_type: Literal["call", "put"]
    strike_price: float
    expiration_date: str
    days_to_expiration: int
    bid: float | None = None
    ask: float | None = None
    mid_price: float | None = None
    last_price: float | None = None
    volume: int | None = None
    open_interest: int | None = None
    implied_volatility: float | None = None
    delta: float | None = None
    gamma: float | None = None
    theta: float | None = None
    vega: float | None = None
    intrinsic_value: float | None = None
    extrinsic_value: float | None = None
    contract_multiplier: int = 100
    quote_timestamp: str | None = None
    data_source: str = "polygon"
    is_delayed: bool = True


class OptionStrategyCandidateOut(BaseModel):
    strategy: Literal["covered_call", "cash_secured_put"]
    option_symbol: str
    strike_price: float
    expiration_date: str
    days_to_expiration: int
    premium_per_share: float
    premium_per_contract: float
    annualized_yield: float | None = None
    assignment_distance_pct: float | None = None
    delta: float | None = None
    implied_volatility: float | None = None
    open_interest: int | None = None
    volume: int | None = None
    rationale: list[str]
    citation_id: str


class OptionChainOut(BaseModel):
    ticker: str
    underlying_price: float
    quote_timestamp: str | None = None
    data_source: str = "polygon"
    is_delayed: bool = True
    strategy: Literal["covered_call", "cash_secured_put"] | None = None
    option_type: Literal["call", "put"] | None = None
    min_dte: int | None = None
    max_dte: int | None = None
    liquidity_warning: str | None = None
    eligibility_warning: str | None = None
    contracts: list[OptionContractOut]
    candidates: list[OptionStrategyCandidateOut] = Field(default_factory=list)


class CitationOut(BaseModel):
    id: str
    kind: Literal["market", "news", "option"]
    label: str
    source: str
    url: str | None = None
    published_at: str | None = None
    excerpt: str | None = None
