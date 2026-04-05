from __future__ import annotations

from postgrest.exceptions import APIError as PostgrestAPIError
from supabase import Client, create_client

from app.core.config import settings

_REQUIRED_SCHEMA: dict[str, tuple[str, ...]] = {
    "portfolios": ("id", "user_id", "name", "created_at"),
    "holdings": ("id", "user_id", "portfolio_id", "ticker", "shares", "avg_cost_basis", "created_at"),
}


def _validate_table_columns(client: Client, table_name: str, columns: tuple[str, ...]) -> None:
    try:
        client.table(table_name).select(",".join(columns)).limit(1).execute()
    except PostgrestAPIError as exc:
        if exc.code == "PGRST205":
            raise RuntimeError(
                f"Schema mismatch: missing table public.{table_name}. "
                "Apply the latest Supabase migrations before starting the API."
            ) from exc
        if exc.code == "42703":
            raise RuntimeError(
                f"Schema mismatch: missing required column on public.{table_name}. "
                f"Expected columns include: {', '.join(columns)}. "
                "Apply the latest Supabase migrations before starting the API."
            ) from exc
        raise RuntimeError(f"Schema validation failed for public.{table_name}: {exc}") from exc


def validate_schema_or_raise() -> None:
    if not settings.supabase_url or not settings.supabase_service_role_key:
        # Local fallback mode: allow startup without Supabase wiring.
        return

    client = create_client(settings.supabase_url, settings.supabase_service_role_key)
    for table_name, columns in _REQUIRED_SCHEMA.items():
        _validate_table_columns(client, table_name, columns)
