from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import uuid4

from supabase import Client, create_client

from app.core.config import settings
from app.schemas.portfolio import HoldingIn, HoldingOut


class HoldingRepository(Protocol):
    def list(self, user_id: str) -> list[HoldingOut]: ...

    def create(self, user_id: str, payload: HoldingIn) -> HoldingOut: ...

    def update(self, user_id: str, holding_id: str, payload: HoldingIn) -> HoldingOut | None: ...

    def delete(self, user_id: str, holding_id: str) -> bool: ...

    def bulk_create(self, user_id: str, payloads: Iterable[HoldingIn]) -> list[HoldingOut]: ...


@dataclass
class InMemoryHoldingRepository:
    _rows: dict[str, HoldingOut]

    def __init__(self) -> None:
        self._rows = {}

    def list(self, user_id: str) -> list[HoldingOut]:
        return [h for h in self._rows.values() if h.user_id == user_id]

    def create(self, user_id: str, payload: HoldingIn) -> HoldingOut:
        row = HoldingOut(
            id=str(uuid4()),
            user_id=user_id,
            ticker=payload.ticker.upper(),
            shares=payload.shares,
            avg_cost_basis=payload.avg_cost_basis,
            created_at=datetime.utcnow(),
        )
        self._rows[row.id] = row
        return row

    def update(self, user_id: str, holding_id: str, payload: HoldingIn) -> HoldingOut | None:
        existing = self._rows.get(holding_id)
        if not existing or existing.user_id != user_id:
            return None

        updated = HoldingOut(
            id=existing.id,
            user_id=existing.user_id,
            ticker=payload.ticker.upper(),
            shares=payload.shares,
            avg_cost_basis=payload.avg_cost_basis,
            created_at=existing.created_at,
        )
        self._rows[holding_id] = updated
        return updated

    def delete(self, user_id: str, holding_id: str) -> bool:
        holding = self._rows.get(holding_id)
        if not holding or holding.user_id != user_id:
            return False
        del self._rows[holding_id]
        return True

    def bulk_create(self, user_id: str, payloads: Iterable[HoldingIn]) -> list[HoldingOut]:
        return [self.create(user_id, payload) for payload in payloads]


class SupabaseHoldingRepository:
    def __init__(self, client: Client) -> None:
        self.client = client

    def _ensure_default_portfolio_id(self, user_id: str) -> str:
        existing = (
            self.client.table("portfolios")
            .select("id")
            .eq("user_id", user_id)
            .order("created_at", desc=False)
            .limit(1)
            .execute()
        )
        rows = existing.data or []
        if rows:
            return rows[0]["id"]

        created = (
            self.client.table("portfolios")
            .insert({"user_id": user_id, "name": "Primary Portfolio"})
            .execute()
        )
        created_rows = created.data or []
        if not created_rows:
            raise RuntimeError("Could not create default portfolio in public.portfolios")
        return created_rows[0]["id"]

    def list(self, user_id: str) -> list[HoldingOut]:
        response = (
            self.client.table("holdings")
            .select("id,user_id,ticker,shares,avg_cost_basis,created_at")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .execute()
        )
        return [HoldingOut.model_validate(row) for row in (response.data or [])]

    def create(self, user_id: str, payload: HoldingIn) -> HoldingOut:
        portfolio_id = self._ensure_default_portfolio_id(user_id)
        response = (
            self.client.table("holdings")
            .insert(
                {
                    "user_id": user_id,
                    "portfolio_id": portfolio_id,
                    "ticker": payload.ticker.upper(),
                    "shares": payload.shares,
                    "avg_cost_basis": payload.avg_cost_basis,
                }
            )
            .execute()
        )
        rows = response.data or []
        if not rows:
            raise RuntimeError("Holding insert returned no data")
        return HoldingOut.model_validate(rows[0])

    def update(self, user_id: str, holding_id: str, payload: HoldingIn) -> HoldingOut | None:
        response = (
            self.client.table("holdings")
            .update(
                {
                    "ticker": payload.ticker.upper(),
                    "shares": payload.shares,
                    "avg_cost_basis": payload.avg_cost_basis,
                }
            )
            .eq("id", holding_id)
            .eq("user_id", user_id)
            .execute()
        )
        rows = response.data or []
        if not rows:
            return None
        return HoldingOut.model_validate(rows[0])

    def delete(self, user_id: str, holding_id: str) -> bool:
        response = (
            self.client.table("holdings")
            .delete()
            .eq("id", holding_id)
            .eq("user_id", user_id)
            .execute()
        )
        return bool(response.data)

    def bulk_create(self, user_id: str, payloads: Iterable[HoldingIn]) -> list[HoldingOut]:
        created: list[HoldingOut] = []
        for payload in payloads:
            created.append(self.create(user_id, payload))
        return created


_repo_singleton: HoldingRepository | None = None


def get_holding_repository() -> HoldingRepository:
    global _repo_singleton
    if _repo_singleton is not None:
        return _repo_singleton

    if settings.supabase_url and settings.supabase_service_role_key:
        client = create_client(settings.supabase_url, settings.supabase_service_role_key)
        _repo_singleton = SupabaseHoldingRepository(client)
    else:
        _repo_singleton = InMemoryHoldingRepository()

    return _repo_singleton
