from app.schemas.portfolio import DecisionCardOut
from app.services.market import fetch_market_context
from app.services.news import search_latest_news
from app.services.recommendations import build_decision_card


class ToolRouter:
    allowed_tools = {
        "get_portfolio_data",
        "fetch_market_context",
        "search_news_evidence",
        "fetch_options_chain_data",
    }

    def run_recommendation(self, ticker: str, cash_reserve: float = 0) -> DecisionCardOut:
        market = fetch_market_context(ticker)
        news = search_latest_news(ticker)
        return build_decision_card(market, news, cash_reserve)
