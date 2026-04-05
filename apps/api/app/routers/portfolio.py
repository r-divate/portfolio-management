import csv
import io

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.core.auth import AuthUser, get_current_user
from app.schemas.portfolio import HoldingIn, HoldingOut
from app.services.repository import get_holding_repository

router = APIRouter(prefix="/portfolio", tags=["portfolio"])
repo = get_holding_repository()


@router.get("/holdings", response_model=list[HoldingOut])
def list_holdings(user: AuthUser = Depends(get_current_user)) -> list[HoldingOut]:
    return repo.list(user.user_id)


@router.post("/holdings", response_model=HoldingOut)
def create_holding(payload: HoldingIn, user: AuthUser = Depends(get_current_user)) -> HoldingOut:
    try:
        return repo.create(user.user_id, payload)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.put("/holdings/{holding_id}", response_model=HoldingOut)
def update_holding(
    holding_id: str,
    payload: HoldingIn,
    user: AuthUser = Depends(get_current_user),
) -> HoldingOut:
    try:
        updated = repo.update(user.user_id, holding_id, payload)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    if updated is None:
        raise HTTPException(status_code=404, detail="Holding not found")
    return updated


@router.delete("/holdings/{holding_id}")
def delete_holding(holding_id: str, user: AuthUser = Depends(get_current_user)) -> dict[str, bool]:
    ok = repo.delete(user.user_id, holding_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Holding not found")
    return {"deleted": True}


@router.post("/holdings/import-csv")
async def import_holdings_csv(
    mode: str,
    file: UploadFile = File(...),
    user: AuthUser = Depends(get_current_user),
) -> dict:
    if mode not in {"preview", "commit"}:
        raise HTTPException(status_code=400, detail="Mode must be preview or commit")

    content = await file.read()
    reader = csv.DictReader(io.StringIO(content.decode("utf-8")))

    valid: list[HoldingIn] = []
    invalid: list[dict] = []

    for idx, row in enumerate(reader, start=1):
        try:
            valid.append(
                HoldingIn(
                    ticker=row["ticker"],
                    shares=float(row["shares"]),
                    avg_cost_basis=float(row["avg_cost_basis"]),
                )
            )
        except Exception as exc:
            invalid.append({"row": idx, "error": str(exc), "data": row})

    created = repo.bulk_create(user.user_id, valid) if mode == "commit" else []

    return {
        "mode": mode,
        "valid_rows": len(valid),
        "invalid_rows": invalid,
        "created_count": len(created),
    }
