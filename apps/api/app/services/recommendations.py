from app.schemas.portfolio import DecisionCardOut, MarketContextOut, NewsItem


def build_decision_card(
    market_context: MarketContextOut,
    news: list[NewsItem],
    cash_reserve: float = 0,
) -> DecisionCardOut:
    bullish = 0
    bearish = 0

    if market_context.rsi_14 is not None:
        if market_context.rsi_14 < 35:
            bullish += 1
        elif market_context.rsi_14 > 70:
            bearish += 1

    if market_context.ma_20 and market_context.last_price > market_context.ma_20:
        bullish += 1
    else:
        bearish += 1

    headline_blob = " ".join(item.title.lower() for item in news)
    if any(k in headline_blob for k in ["beat", "growth", "upgrade", "record"]):
        bullish += 1
    if any(k in headline_blob for k in ["miss", "downgrade", "probe", "lawsuit"]):
        bearish += 1

    if bullish > bearish:
        decision = "BUY"
        confidence = min(0.85, 0.55 + 0.1 * (bullish - bearish))
    elif bearish > bullish:
        decision = "SELL"
        confidence = min(0.85, 0.55 + 0.1 * (bearish - bullish))
    else:
        decision = "HOLD"
        confidence = 0.6

    options_ideas: list[str] = []
    if cash_reserve > market_context.last_price * 100:
        options_ideas.append("Cash-Secured Put candidate: choose delta near 0.25 with 30-45 DTE")
    options_ideas.append("Covered Call candidate when position size reaches 100 shares")

    return DecisionCardOut(
        decision=decision,
        confidence=confidence,
        rationale=[
            f"RSI(14): {market_context.rsi_14 if market_context.rsi_14 is not None else 'insufficient data'}",
            f"Price vs MA20: {market_context.last_price:.2f} / {market_context.ma_20 if market_context.ma_20 is not None else 'n/a'}",
            f"News items considered: {len(news)}",
        ],
        options_ideas=options_ideas,
    )
