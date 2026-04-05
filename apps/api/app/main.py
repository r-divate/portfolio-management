from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.observability import configure_observability
from app.core.schema_guard import validate_schema_or_raise
from app.routers.agent import router as agent_router
from app.routers.health import router as health_router
from app.routers.market import router as market_router
from app.routers.news import router as news_router
from app.routers.options import router as options_router
from app.routers.portfolio import router as portfolio_router
from app.routers.recommendations import router as recommendations_router

app = FastAPI(title="WealthAI API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

configure_observability(app)

app.include_router(health_router, prefix="/api/v1")
app.include_router(portfolio_router, prefix="/api/v1")
app.include_router(market_router, prefix="/api/v1")
app.include_router(news_router, prefix="/api/v1")
app.include_router(options_router, prefix="/api/v1")
app.include_router(agent_router, prefix="/api/v1")
app.include_router(recommendations_router, prefix="/api/v1")


@app.on_event("startup")
def run_startup_checks() -> None:
    validate_schema_or_raise()
