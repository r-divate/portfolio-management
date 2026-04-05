from fastapi import APIRouter, HTTPException, Query

from app.schemas.portfolio import OptionChainOut
from app.services.options import fetch_options_chain, rank_strategy_candidates

router = APIRouter(prefix="/options", tags=["options"])


@router.get("/{ticker}", response_model=OptionChainOut)
def get_options_chain(
    ticker: str,
    strategy: str | None = Query(default=None),
    option_type: str | None = Query(default=None),
    min_dte: int | None = Query(default=None, ge=0),
    max_dte: int | None = Query(default=None, ge=0),
    available_cash: float | None = Query(default=None, ge=0),
    share_count: float | None = Query(default=None, ge=0),
) -> OptionChainOut:
    try:
        chain = fetch_options_chain(
            ticker,
            option_type=option_type,
            min_dte=min_dte,
            max_dte=max_dte,
        )
        if strategy:
            chain = rank_strategy_candidates(
                chain,
                strategy=strategy,
                share_count=share_count,
                cash_available=available_cash,
            )
        return chain
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
