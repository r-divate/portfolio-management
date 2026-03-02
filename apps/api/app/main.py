from fastapi import FastAPI

from app.routers.agent import router as agent_router
from app.routers.health import router as health_router
from app.routers.market import router as market_router
from app.routers.news import router as news_router
from app.routers.portfolio import router as portfolio_router
from app.routers.recommendations import router as recommendations_router

app = FastAPI(title="WealthAI API", version="0.1.0")

app.include_router(health_router, prefix="/api/v1")
app.include_router(portfolio_router, prefix="/api/v1")
app.include_router(market_router, prefix="/api/v1")
app.include_router(news_router, prefix="/api/v1")
app.include_router(agent_router, prefix="/api/v1")
app.include_router(recommendations_router, prefix="/api/v1")
