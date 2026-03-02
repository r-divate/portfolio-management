from app.schemas.portfolio import MarketContextOut, NewsItem
from app.services.recommendations import build_decision_card


def test_build_decision_card_buy_signal() -> None:
    market = MarketContextOut(ticker="AAPL", last_price=190.0, rsi_14=32.0, ma_20=185.0, ma_50=178.0)
    news = [
        NewsItem(title="AAPL reports record growth", source="x", url="u", published_at="now"),
    ]

    card = build_decision_card(market, news, cash_reserve=50000)

    assert card.decision == "BUY"
    assert 0 <= card.confidence <= 1
    assert len(card.options_ideas) >= 1


def test_build_decision_card_sell_signal() -> None:
    market = MarketContextOut(ticker="TSLA", last_price=140.0, rsi_14=78.0, ma_20=155.0, ma_50=170.0)
    news = [
        NewsItem(title="TSLA downgrade after earnings miss", source="x", url="u", published_at="now"),
    ]

    card = build_decision_card(market, news, cash_reserve=1000)

    assert card.decision == "SELL"
