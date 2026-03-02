from app.agent.router import ToolRouter


def test_allowed_tools() -> None:
    router = ToolRouter()
    assert "fetch_market_context" in router.allowed_tools
    assert "search_latest_news" in router.allowed_tools
