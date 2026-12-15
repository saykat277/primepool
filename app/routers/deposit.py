import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app import models
from app.schemas import DepositCreateRequest, DepositOut
from app.routers.auth import get_current_user
from app.config import settings

router = APIRouter(prefix="/api/deposit", tags=["Deposit"])


def gen_reference(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


@router.get("/methods")
def deposit_methods(db: Session = Depends(get_db)):
    """কোথায় ডিপোজিট করবে সেটার তালিকা"""
    wallets = db.query(models.WalletAddress).filter(
        models.WalletAddress.is_active == True
    ).all()
    return [
        {
            "method": w.method,
            "network": w.network,
            "address": w.address,
        }
        for w in wallets
    ]


@router.post("/create", response_model=DepositOut)
def create_deposit(
    data: DepositCreateRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if data.method not in ["bKash", "Nagad", "USDT"]:
        raise HTTPException(status_code=400, detail="Invalid payment method")
    if data.method == "USDT" and not data.network:
        raise HTTPException(status_code=400, detail="Network is required for USDT")

    deposit = models.Deposit(
        reference=gen_reference("DEP"),
        user_id=current_user.id,
        amount=data.amount,
        method=models.DepositMethod(data.method),
        network=data.network,
        trx_id=data.trx_id,
        status=models.RequestStatus.pending,
    )
    db.add(deposit)
    db.commit()
    db.refresh(deposit)
    return deposit


@router.get("/my", response_model=list[DepositOut])
def my_deposits(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.query(models.Deposit).filter(
        models.Deposit.user_id == current_user.id
    ).order_by(models.Deposit.created_at.desc()).all()

    