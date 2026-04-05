from app.schemas.portfolio import OptionChainOut, OptionContractOut
from app.services import options


def test_fetch_options_chain_normalizes_polygon_snapshot(monkeypatch) -> None:
    monkeypatch.setattr(options.settings, "polygon_api_key", "polygon-test")
    monkeypatch.setattr(options.settings, "polygon_options_data_feed", "delayed")
    monkeypatch.setattr(
        options,
        "_polygon_snapshot_request",
        lambda ticker, **_kwargs: [
            {
                "underlying_asset": {"price": 190.0},
                "details": {
                    "ticker": "O:AAPL260417C00205000",
                    "expiration_date": "2026-04-17",
                    "strike_price": 205,
                    "contract_type": "call",
                    "shares_per_contract": 100,
                },
                "last_quote": {
                    "bid": 2.1,
                    "ask": 2.3,
                    "last_updated": 1_770_000_000_000_000_000,
                },
                "last_trade": {"price": 2.2, "sip_timestamp": 1_770_000_000_500_000_000},
                "greeks": {"delta": 0.24, "gamma": 0.01, "theta": -0.04, "vega": 0.09},
                "implied_volatility": 0.31,
                "open_interest": 540,
                "day": {"volume": 120},
            }
        ],
    )

    chain = options.fetch_options_chain("AAPL", option_type="call", min_dte=7, max_dte=60)

    assert chain.ticker == "AAPL"
    assert chain.underlying_price == 190.0
    assert chain.is_delayed is True
    assert len(chain.contracts) == 1
    assert chain.contracts[0].mid_price == 2.2
    assert chain.contracts[0].delta == 0.24


def test_rank_strategy_candidates_requires_covered_call_eligibility() -> None:
    chain = OptionChainOut(
        ticker="AAPL",
        underlying_price=190.0,
        contracts=[],
    )

    ranked = options.rank_strategy_candidates(chain, strategy="covered_call", share_count=80)

    assert ranked.candidates == []
    assert ranked.eligibility_warning is not None


def test_rank_strategy_candidates_returns_top_liquid_calls() -> None:
    chain = OptionChainOut(
        ticker="AAPL",
        underlying_price=190.0,
        contracts=[
            OptionContractOut(
                option_symbol="O:AAPL260417C00205000",
                ticker="AAPL",
                option_type="call",
                strike_price=205.0,
                expiration_date="2026-04-17",
                days_to_expiration=21,
                bid=2.1,
                ask=2.3,
                mid_price=2.2,
                delta=0.24,
                implied_volatility=0.31,
                open_interest=540,
                volume=120,
                data_source="polygon",
                is_delayed=True,
            ),
            OptionContractOut(
                option_symbol="O:AAPL260417C00215000",
                ticker="AAPL",
                option_type="call",
                strike_price=215.0,
                expiration_date="2026-04-17",
                days_to_expiration=21,
                bid=0.2,
                ask=0.8,
                mid_price=0.5,
                delta=0.09,
                implied_volatility=0.28,
                open_interest=10,
                volume=1,
                data_source="polygon",
                is_delayed=True,
            ),
        ],
    )

    ranked = options.rank_strategy_candidates(chain, strategy="covered_call", share_count=200)

    assert len(ranked.candidates) == 1
    assert ranked.candidates[0].option_symbol == "O:AAPL260417C00205000"


def test_rank_strategy_candidates_requires_cash_for_csp() -> None:
    chain = OptionChainOut(
        ticker="AAPL",
        underlying_price=190.0,
        contracts=[
            OptionContractOut(
                option_symbol="O:AAPL260417P00180000",
                ticker="AAPL",
                option_type="put",
                strike_price=180.0,
                expiration_date="2026-04-17",
                days_to_expiration=21,
                bid=2.0,
                ask=2.2,
                mid_price=2.1,
                delta=-0.21,
                implied_volatility=0.29,
                open_interest=800,
                volume=130,
                data_source="polygon",
                is_delayed=True,
            ),
        ],
    )

    ranked = options.rank_strategy_candidates(chain, strategy="cash_secured_put", cash_available=None)

    assert ranked.candidates == []
    assert ranked.eligibility_warning is not None
