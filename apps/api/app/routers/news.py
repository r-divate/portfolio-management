from fastapi import APIRouter

from app.schemas.portfolio import NewsItem
from app.services.news import search_latest_news

router = APIRouter(prefix="/news", tags=["news"])


@router.get("/{ticker}", response_model=list[NewsItem])
def get_news(ticker: str) -> list[NewsItem]:
    return search_latest_news(ticker)
