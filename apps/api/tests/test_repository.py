from app.schemas.portfolio import HoldingIn
from app.services.repository import InMemoryHoldingRepository


def test_in_memory_repository_updates_existing_holding() -> None:
    repo = InMemoryHoldingRepository()
    created = repo.create(
        "user-1",
        HoldingIn(ticker="AAPL", shares=10, avg_cost_basis=150),
    )

    updated = repo.update(
        "user-1",
        created.id,
        HoldingIn(ticker="AAPL", shares=12.5, avg_cost_basis=142.25),
    )

    assert updated is not None
    assert updated.shares == 12.5
    assert updated.avg_cost_basis == 142.25
    assert repo.list("user-1")[0].shares == 12.5
