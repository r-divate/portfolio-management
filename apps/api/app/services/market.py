import pandas as pd
import yfinance as yf

from app.schemas.portfolio import MarketContextOut


def _compute_rsi(series: pd.Series, period: int = 14) -> float | None:
    delta = series.diff()
    up = delta.clip(lower=0).rolling(period).mean()
    down = (-delta.clip(upper=0)).rolling(period).mean()
    rs = up / down
    rsi = 100 - (100 / (1 + rs))
    value = rsi.iloc[-1]
    if pd.isna(value):
        return None
    return float(value)


def fetch_market_context(ticker: str) -> MarketContextOut:
    data = yf.Ticker(ticker).history(period="3mo")
    if data.empty:
        raise ValueError(f"No market data for ticker {ticker}")

    close = data["Close"]
    ma_20 = close.rolling(20).mean().iloc[-1]
    ma_50 = close.rolling(50).mean().iloc[-1]

    return MarketContextOut(
        ticker=ticker.upper(),
        last_price=float(close.iloc[-1]),
        rsi_14=_compute_rsi(close),
        ma_20=None if pd.isna(ma_20) else float(ma_20),
        ma_50=None if pd.isna(ma_50) else float(ma_50),
    )
