from fastapi import APIRouter, HTTPException

from app.schemas.portfolio import MarketContextOut
from app.services.market import fetch_market_context

router = APIRouter(prefix="/market", tags=["market"])


@router.get("/{ticker}/context", response_model=MarketContextOut)
def get_market_context(ticker: str) -> MarketContextOut:
    try:
        return fetch_market_context(ticker)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
