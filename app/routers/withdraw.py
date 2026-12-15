import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app import models
from app.schemas import WithdrawCreateRequest, WithdrawOut
from app.routers.auth import get_current_user
from app.config import settings

router = APIRouter(prefix="/api/withdraw", tags=["Withdraw"])


def gen_reference(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


@router.post("/create", response_model=WithdrawOut)
def create_withdraw(
    data: WithdrawCreateRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if data.method not in ["bKash", "Nagad", "USDT"]:
        raise HTTPException(status_code=400, detail="Invalid withdraw method")
    if data.amount < settings.MIN_WITHDRAW:
        raise HTTPException(
            status_code=400,
            detail=f"Minimum withdraw is ${settings.MIN_WITHDRAW}",
        )
    if current_user.profit_balance < data.amount:
        raise HTTPException(status_code=400, detail="Insufficient profit balance")

    # হোল্ড: এখনই প্রফিট থেকে কাটা
    current_user.profit_balance -= data.amount

    w = models.Withdraw(
        reference=gen_reference("WDR"),
        user_id=current_user.id,
        amount=data.amount,
        method=models.WithdrawMethod(data.method),
        network=data.network,
        account_number=data.account_number,
        binance_id=current_user.binance_id if data.method == "USDT" else None,
        status=models.RequestStatus.pending,
    )
    db.add(w)
    db.commit()
    db.refresh(w)
    return w


@router.get("/my", response_model=list[WithdrawOut])
def my_withdraws(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.query(models.Withdraw).filter(
        models.Withdraw.user_id == current_user.id
    ).order_by(models.Withdraw.created_at.desc()).all()

    