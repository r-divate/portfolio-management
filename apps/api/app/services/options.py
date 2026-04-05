from __future__ import annotations

from datetime import UTC, date, datetime
from math import inf

import httpx

from app.core.config import settings
from app.schemas.portfolio import OptionChainOut, OptionContractOut, OptionStrategyCandidateOut


def _normalize_ticker(ticker: str) -> str:
    normalized = ticker.strip().upper()
    if not normalized:
        raise ValueError("ticker is required")
    return normalized


def _today_utc() -> date:
    return datetime.now(UTC).date()


def _iso_to_date(value: str) -> date:
    return date.fromisoformat(value[:10])


def _dte(expiration_date: str) -> int:
    return max(0, (_iso_to_date(expiration_date) - _today_utc()).days)


def _ns_to_iso(value: int | None) -> str | None:
    if not value:
        return None
    return datetime.fromtimestamp(value / 1_000_000_000, tz=UTC).isoformat().replace("+00:00", "Z")


def _mid_price(bid: float | None, ask: float | None, fallback_last: float | None) -> float | None:
    if bid is not None and ask is not None and bid >= 0 and ask >= 0:
        return round((bid + ask) / 2, 4)
    return fallback_last


def _spread_pct(bid: float | None, ask: float | None, mid: float | None) -> float:
    if bid is None or ask is None or mid is None or mid <= 0:
        return inf
    return abs(ask - bid) / mid


def _polygon_snapshot_request(
    ticker: str,
    *,
    option_type: str | None,
    min_dte: int,
    max_dte: int,
) -> list[dict]:
    today = _today_utc()
    expiration_from = today.isoformat()
    expiration_to = (today.fromordinal(today.toordinal() + max_dte)).isoformat()

    params: dict[str, str | int] = {
        "limit": settings.options_max_contracts_returned,
        "sort": "expiration_date",
        "order": "asc",
        "expiration_date.gte": expiration_from,
        "expiration_date.lte": expiration_to,
        "apiKey": settings.polygon_api_key,
    }
    if option_type:
        params["contract_type"] = option_type

    response = httpx.get(
        f"{settings.polygon_base_url.rstrip('/')}/v3/snapshot/options/{ticker}",
        params=params,
        timeout=20,
    )
    response.raise_for_status()
    payload = response.json()
    return payload.get("results", [])


def _normalize_contract(snapshot: dict, ticker: str, underlying_price: float) -> OptionContractOut | None:
    details = snapshot.get("details") or {}
    last_quote = snapshot.get("last_quote") or {}
    last_trade = snapshot.get("last_trade") or {}
    greeks = snapshot.get("greeks") or {}

    expiration = details.get("expiration_date")
    strike = details.get("strike_price")
    contract_type = details.get("contract_type")
    symbol = details.get("ticker")
    if not expiration or strike is None or contract_type not in {"call", "put"} or not symbol:
        return None

    dte = _dte(expiration)
    if dte < 0:
        return None

    bid = last_quote.get("bid")
    ask = last_quote.get("ask")
    last_price = last_trade.get("price")
    mid = _mid_price(bid, ask, last_price)

    intrinsic = max(0.0, underlying_price - float(strike)) if contract_type == "call" else max(0.0, float(strike) - underlying_price)
    extrinsic = None if mid is None else max(0.0, mid - intrinsic)

    return OptionContractOut(
        option_symbol=symbol,
        ticker=ticker,
        option_type=contract_type,
        strike_price=float(strike),
        expiration_date=expiration,
        days_to_expiration=dte,
        bid=float(bid) if bid is not None else None,
        ask=float(ask) if ask is not None else None,
        mid_price=float(mid) if mid is not None else None,
        last_price=float(last_price) if last_price is not None else None,
        volume=int(snapshot["day"]["volume"]) if (snapshot.get("day") or {}).get("volume") is not None else None,
        open_interest=int(snapshot["open_interest"]) if snapshot.get("open_interest") is not None else None,
        implied_volatility=float(snapshot["implied_volatility"]) if snapshot.get("implied_volatility") is not None else None,
        delta=float(greeks["delta"]) if greeks.get("delta") is not None else None,
        gamma=float(greeks["gamma"]) if greeks.get("gamma") is not None else None,
        theta=float(greeks["theta"]) if greeks.get("theta") is not None else None,
        vega=float(greeks["vega"]) if greeks.get("vega") is not None else None,
        intrinsic_value=round(intrinsic, 4),
        extrinsic_value=round(extrinsic, 4) if extrinsic is not None else None,
        contract_multiplier=int(details.get("shares_per_contract") or 100),
        quote_timestamp=_ns_to_iso(last_quote.get("last_updated")) or _ns_to_iso(last_trade.get("sip_timestamp")),
        data_source="polygon",
        is_delayed=settings.polygon_options_data_feed != "realtime",
    )


def fetch_options_chain(
    ticker: str,
    *,
    option_type: str | None = None,
    min_dte: int | None = None,
    max_dte: int | None = None,
) -> OptionChainOut:
    if not settings.polygon_api_key:
        raise ValueError("POLYGON_API_KEY is not configured")

    normalized_ticker = _normalize_ticker(ticker)
    effective_min_dte = min_dte if min_dte is not None else settings.options_default_min_dte
    effective_max_dte = max_dte if max_dte is not None else settings.options_default_max_dte
    if effective_min_dte < 0 or effective_max_dte < effective_min_dte:
        raise ValueError("Invalid DTE range")

    raw = _polygon_snapshot_request(
        normalized_ticker,
        option_type=option_type,
        min_dte=effective_min_dte,
        max_dte=effective_max_dte,
    )
    if not raw:
        raise ValueError(f"No options chain data for ticker {normalized_ticker}")

    first_underlying = raw[0].get("underlying_asset") or {}
    underlying_price = first_underlying.get("price")
    if underlying_price is None:
        raise ValueError(f"Underlying price missing for ticker {normalized_ticker}")

    contracts: list[OptionContractOut] = []
    for snapshot in raw:
        contract = _normalize_contract(snapshot, normalized_ticker, float(underlying_price))
        if contract is None:
            continue
        if contract.days_to_expiration < effective_min_dte or contract.days_to_expiration > effective_max_dte:
            continue
        contracts.append(contract)

    if not contracts:
        raise ValueError(f"No normalized options contracts for ticker {normalized_ticker}")

    contracts.sort(key=lambda item: (item.expiration_date, item.strike_price))
    return OptionChainOut(
        ticker=normalized_ticker,
        underlying_price=float(underlying_price),
        quote_timestamp=contracts[0].quote_timestamp,
        data_source="polygon",
        is_delayed=settings.polygon_options_data_feed != "realtime",
        option_type=option_type if option_type in {"call", "put"} else None,
        min_dte=effective_min_dte,
        max_dte=effective_max_dte,
        contracts=contracts,
    )


def _is_liquid(contract: OptionContractOut) -> bool:
    return (
        (contract.open_interest or 0) >= settings.options_min_open_interest
        and (contract.volume or 0) >= settings.options_min_volume
        and _spread_pct(contract.bid, contract.ask, contract.mid_price) <= settings.options_max_spread_pct
    )


def _assignment_distance_pct(underlying_price: float, strike_price: float, option_type: str) -> float | None:
    if underlying_price <= 0:
        return None
    if option_type == "call":
        return round((strike_price - underlying_price) / underlying_price, 4)
    return round((underlying_price - strike_price) / underlying_price, 4)


def _annualized_yield(premium_per_share: float, base: float, dte: int) -> float | None:
    if base <= 0 or dte <= 0:
        return None
    return round((premium_per_share / base) * (365 / dte), 4)


def _covered_call_score(contract: OptionContractOut, underlying_price: float) -> float:
    if contract.option_type != "call" or contract.mid_price is None or contract.delta is None:
        return -inf
    if contract.strike_price <= underlying_price or not _is_liquid(contract):
        return -inf

    score = 0.0
    delta_distance = abs(contract.delta - 0.25)
    score -= delta_distance * 8
    score += min((contract.open_interest or 0) / 500, 2.5)
    score += min((contract.volume or 0) / 100, 2.0)
    score += min(contract.mid_price / 2, 2.0)
    score += max(0.0, 1.5 - _spread_pct(contract.bid, contract.ask, contract.mid_price) * 5)
    return score


def _cash_secured_put_score(contract: OptionContractOut, underlying_price: float) -> float:
    if contract.option_type != "put" or contract.mid_price is None or contract.delta is None:
        return -inf
    if contract.strike_price >= underlying_price or not _is_liquid(contract):
        return -inf

    score = 0.0
    delta_distance = abs(abs(contract.delta) - 0.22)
    score -= delta_distance * 8
    score += min((contract.open_interest or 0) / 500, 2.5)
    score += min((contract.volume or 0) / 100, 2.0)
    score += min(contract.mid_price / 2, 2.0)
    score += max(0.0, 1.5 - _spread_pct(contract.bid, contract.ask, contract.mid_price) * 5)
    return score


def rank_strategy_candidates(
    chain: OptionChainOut,
    *,
    strategy: str,
    share_count: float | None = None,
    cash_available: float | None = None,
) -> OptionChainOut:
    if strategy not in {"covered_call", "cash_secured_put"}:
        raise ValueError("strategy must be covered_call or cash_secured_put")

    if strategy == "covered_call":
        if (share_count or 0) < 100:
            return chain.model_copy(
                update={
                    "strategy": "covered_call",
                    "eligibility_warning": "Covered calls require at least 100 shares of the underlying.",
                    "candidates": [],
                }
            )
        eligible_contracts = [contract for contract in chain.contracts if contract.option_type == "call"]
        scored = sorted(
            ((contract, _covered_call_score(contract, chain.underlying_price)) for contract in eligible_contracts),
            key=lambda item: item[1],
            reverse=True,
        )
    else:
        if cash_available is None or cash_available <= 0:
            return chain.model_copy(
                update={
                    "strategy": "cash_secured_put",
                    "eligibility_warning": "Cash-secured puts require available cash for assignment. Provide cash available to screen candidates.",
                    "candidates": [],
                }
            )
        eligible_contracts = [
            contract
            for contract in chain.contracts
            if contract.option_type == "put" and cash_available >= contract.strike_price * contract.contract_multiplier
        ]
        if not eligible_contracts:
            return chain.model_copy(
                update={
                    "strategy": "cash_secured_put",
                    "eligibility_warning": "No puts fit the available cash required for assignment.",
                    "candidates": [],
                }
            )
        scored = sorted(
            ((contract, _cash_secured_put_score(contract, chain.underlying_price)) for contract in eligible_contracts),
            key=lambda item: item[1],
            reverse=True,
        )

    candidates: list[OptionStrategyCandidateOut] = []
    for contract, score in scored:
        if score == -inf or contract.mid_price is None:
            continue
        premium_per_share = contract.mid_price
        premium_per_contract = round(premium_per_share * contract.contract_multiplier, 2)
        assignment_distance_pct = _assignment_distance_pct(chain.underlying_price, contract.strike_price, contract.option_type)
        annualized_base = chain.underlying_price if strategy == "covered_call" else contract.strike_price
        annualized_yield = _annualized_yield(premium_per_share, annualized_base, contract.days_to_expiration)
        citation_id = f"option:{contract.option_symbol}"
        rationale = [
            f"DTE {contract.days_to_expiration} within target window",
            f"Delta {contract.delta:.2f}" if contract.delta is not None else "Delta unavailable",
            f"OI {contract.open_interest or 0}, volume {contract.volume or 0}",
        ]
        candidates.append(
            OptionStrategyCandidateOut(
                strategy=strategy,
                option_symbol=contract.option_symbol,
                strike_price=contract.strike_price,
                expiration_date=contract.expiration_date,
                days_to_expiration=contract.days_to_expiration,
                premium_per_share=round(premium_per_share, 4),
                premium_per_contract=premium_per_contract,
                annualized_yield=annualized_yield,
                assignment_distance_pct=assignment_distance_pct,
                delta=contract.delta,
                implied_volatility=contract.implied_volatility,
                open_interest=contract.open_interest,
                volume=contract.volume,
                rationale=rationale,
                citation_id=citation_id,
            )
        )
        if len(candidates) >= settings.options_candidate_count:
            break

    liquidity_warning = None
    if not candidates:
        liquidity_warning = "No liquid contracts met the screening thresholds for this strategy."

    return chain.model_copy(
        update={
            "strategy": strategy,
            "liquidity_warning": liquidity_warning,
            "candidates": candidates,
        }
    )
