from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app import models
from app.schemas import (
    PoolOut, InvestRequest, InvestmentOut,
    DashboardSummary, ProfitHistoryOut,
    NotificationOut, MessageResponse,
)
from app.routers.auth import get_current_user
from app.config import settings

router = APIRouter(prefix="/api/user", tags=["User"])


# ============ POOLS ============

@router.get("/pools", response_model=list[PoolOut])
def list_pools(db: Session = Depends(get_db)):
    return db.query(models.Pool).filter(models.Pool.is_active == True).order_by(models.Pool.order).all()


# ============ INVEST ============

@router.post("/invest", response_model=InvestmentOut)
def invest(
    data: InvestRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pool = db.query(models.Pool).filter(
        models.Pool.id == data.pool_id,
        models.Pool.is_active == True,
    ).first()
    if not pool:
        raise HTTPException(status_code=404, detail="Pool not found")

    if data.amount < pool.min_invest:
        raise HTTPException(status_code=400, detail=f"Minimum investment is ${pool.min_invest}")
    if data.amount > pool.max_invest:
        raise HTTPException(status_code=400, detail=f"Maximum investment is ${pool.max_invest}")
    if current_user.main_balance < data.amount:
        raise HTTPException(status_code=400, detail="Insufficient main balance. Please deposit first.")

    # ব্যালেন্স থেকে কাটা
    current_user.main_balance -= data.amount
    inv = models.Investment(
        user_id=current_user.id,
        pool_id=pool.id,
        amount=data.amount,
    )
    db.add(inv)
    db.commit()
    db.refresh(inv)
    return inv


@router.get("/investments", response_model=list[InvestmentOut])
def my_investments(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.query(models.Investment).filter(
        models.Investment.user_id == current_user.id
    ).order_by(models.Investment.created_at.desc()).all()


# ============ DASHBOARD ============

@router.get("/dashboard", response_model=DashboardSummary)
def dashboard(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    total_investment = db.query(func.coalesce(func.sum(models.Investment.amount), 0.0)).filter(
        models.Investment.user_id == current_user.id
    ).scalar()

    total_profit = db.query(func.coalesce(func.sum(models.ProfitHistory.profit_amount), 0.0)).filter(
        models.ProfitHistory.user_id == current_user.id
    ).scalar()

    total_withdrawn = db.query(func.coalesce(func.sum(models.Withdraw.amount), 0.0)).filter(
        models.Withdraw.user_id == current_user.id,
        models.Withdraw.status == models.RequestStatus.approved,
    ).scalar()

    total_deposited = db.query(func.coalesce(func.sum(models.Deposit.amount), 0.0)).filter(
        models.Deposit.user_id == current_user.id,
        models.Deposit.status == models.RequestStatus.approved,
    ).scalar()

    return DashboardSummary(
        main_balance=round(current_user.main_balance, 2),
        profit_balance=round(current_user.profit_balance, 2),
        total_investment=round(float(total_investment), 2),
        total_profit=round(float(total_profit), 2),
        total_withdrawn=round(float(total_withdrawn), 2),
        total_deposited=round(float(total_deposited), 2),
        min_withdraw=settings.MIN_WITHDRAW,
    )


# ============ PROFIT HISTORY ============

@router.get("/profit-history", response_model=list[ProfitHistoryOut])
def profit_history(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.query(models.ProfitHistory).filter(
        models.ProfitHistory.user_id == current_user.id
    ).order_by(models.ProfitHistory.created_at.desc()).all()


# ============ NOTIFICATIONS ============

@router.get("/notifications", response_model=list[NotificationOut])
def list_notifications(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.query(models.Notification).filter(
        models.Notification.user_id == current_user.id
    ).order_by(models.Notification.created_at.desc()).limit(50).all()


@router.post("/notifications/read-all", response_model=MessageResponse)
def mark_all_read(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(models.Notification).filter(
        models.Notification.user_id == current_user.id,
        models.Notification.is_read == False,
    ).update({"is_read": True})
    db.commit()
    return {"message": "All notifications marked as read"}