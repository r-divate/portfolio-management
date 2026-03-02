import httpx

from app.core.config import settings
from app.schemas.portfolio import NewsItem


def search_latest_news(ticker: str) -> list[NewsItem]:
    if not settings.newsapi_key:
        return [
            NewsItem(
                title=f"{ticker.upper()} placeholder headline",
                source="local-dev",
                url="https://example.com",
                published_at="n/a",
            )
        ]

    url = "https://newsapi.org/v2/everything"
    params = {
        "q": ticker,
        "sortBy": "publishedAt",
        "pageSize": 5,
        "language": "en",
        "apiKey": settings.newsapi_key,
    }
    response = httpx.get(url, params=params, timeout=10)
    response.raise_for_status()
    payload = response.json()

    items: list[NewsItem] = []
    for article in payload.get("articles", []):
        items.append(
            NewsItem(
                title=article.get("title", "Untitled"),
                source=(article.get("source") or {}).get("name", "Unknown"),
                url=article.get("url", ""),
                published_at=article.get("publishedAt", ""),
            )
        )
    return items
