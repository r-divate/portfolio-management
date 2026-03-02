from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "dev"
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""

    newsapi_key: str = ""

    default_model_provider: str = "openai"
    default_model_name: str = "gpt-4.1-mini"


settings = Settings()
