from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal

_API_ROOT = Path(__file__).resolve().parents[2]
_REPO_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(
            str(_API_ROOT / ".env"),
            str(_REPO_ROOT / ".env"),
        ),
        extra="ignore",
    )

    app_env: str = "dev"
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_jwks_ttl_seconds: int = 600

    newsapi_key: str = ""
    exa_api_key: str = ""
    exa_base_url: str = "https://api.exa.ai"
    news_default_lookback_days: int = 7
    news_candidate_limit: int = 8
    news_return_limit: int = 4
    news_excerpt_max_characters: int = 700
    news_preferred_domains: str = (
        "reuters.com,apnews.com,cnbc.com,marketwatch.com,seekingalpha.com,"
        "finance.yahoo.com,investors.com,theinformation.com"
    )
    polygon_api_key: str = ""
    polygon_base_url: str = "https://api.polygon.io"
    polygon_options_data_feed: Literal["realtime", "delayed"] = "delayed"
    options_default_min_dte: int = 21
    options_default_max_dte: int = 45
    options_max_contracts_returned: int = 40
    options_candidate_count: int = 3
    options_min_open_interest: int = 100
    options_min_volume: int = 10
    options_max_spread_pct: float = 0.18

    default_model_provider: str = "groq"
    default_model_name: str = "openai/gpt-oss-120b"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    groq_base_url: str = "https://api.groq.com"
    groq_reasoning_effort: Literal["low", "medium", "high"] = "high"
    agent_use_groq: bool = True
    agent_timeout_seconds: int = 20
    agent_max_retries: int = 1
    agent_observability_enabled: bool = False
    agent_observability_capture_content: bool = True
    judgment_api_key: str = ""
    judgment_org_id: str = ""
    judgment_project_name: str = "wealthai"


settings = Settings()
