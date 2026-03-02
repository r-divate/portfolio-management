from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4

from app.schemas.portfolio import HoldingIn, HoldingOut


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

    def delete(self, user_id: str, holding_id: str) -> bool:
        holding = self._rows.get(holding_id)
        if not holding or holding.user_id != user_id:
            return False
        del self._rows[holding_id]
        return True

    def bulk_create(self, user_id: str, payloads: Iterable[HoldingIn]) -> list[HoldingOut]:
        return [self.create(user_id, payload) for payload in payloads]
