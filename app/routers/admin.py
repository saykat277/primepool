from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app import models
from app.schemas import (
    AdminUserUpdate, AdminDepositAction, AdminWithdrawAction,
    PoolUpdate, ProfitApplyRequest, MessageResponse,
    DepositOut, WithdrawOut, UserOut,
)
from app.routers.auth import get_current_user
from app.utils import utc_now

router = APIRouter(prefix="/api/admin", tags=["Admin"])


# ============ ADMIN DEPENDENCY ============

def get_current_admin(current_user: models.User = Depends(get_current_user)) -> models.User:
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user


def add_log(db: Session, admin_id: int, action: str, details: str = ""):
    db.add(models.AdminLog(admin_id=admin_id, action=action, details=details))


def notify(db: Session, user_id: int, ntype: models.NotificationType, title: str, message: str):
    db.add(models.Notification(user_id=user_id, type=ntype, title=title, message=message))


# ============ OVERVIEW ============

@router.get("/overview")
def overview(
    admin: models.User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    total_users = db.query(func.count(models.User.id)).filter(
        models.User.is_admin == False
    ).scalar()
    total_deposits = db.query(func.coalesce(func.sum(models.Deposit.amount), 0.0)).filter(
        models.Deposit.status == models.RequestStatus.approved
    ).scalar()
    total_withdraws = db.query(func.coalesce(func.sum(models.Withdraw.amount), 0.0)).filter(
        models.Withdraw.status == models.RequestStatus.approved
    ).scalar()
    total_investments = db.query(func.coalesce(func.sum(models.Investment.amount), 0.0)).scalar()
    total_profits = db.query(func.coalesce(func.sum(models.ProfitHistory.profit_amount), 0.0)).scalar()
    pending_deposits = db.query(func.count(models.Deposit.id)).filter(
        models.Deposit.status == models.RequestStatus.pending
    ).scalar()
    pending_withdraws = db.query(func.count(models.Withdraw.id)).filter(
        models.Withdraw.status == models.RequestStatus.pending
    ).scalar()

    return {
        "total_users": total_users,
        "total_deposits": round(float(total_deposits), 2),
        "total_withdraws": round(float(total_withdraws), 2),
        "total_investments": round(float(total_investments), 2),
        "total_profits": round(float(total_profits), 2),
        "pending_deposits": pending_deposits,
        "pending_withdraws": pending_withdraws,
    }


# ============ USERS ============

@router.get("/users", response_model=list[UserOut])
def list_users(
    admin: models.User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return db.query(models.User).filter(
        models.User.is_admin == False
    ).order_by(models.User.created_at.desc()).all()


@router.put("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    data: AdminUserUpdate,
    admin: models.User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    changes = []
    if data.name is not None:
        user.name = data.name
        changes.append(f"name={data.name}")
    if data.phone is not None:
        user.phone = data.phone
        changes.append(f"phone={data.phone}")
    if data.main_balance is not None:
        user.main_balance = data.main_balance
        changes.append(f"main_balance={data.main_balance}")
    if data.profit_balance is not None:
        user.profit_balance = data.profit_balance
        changes.append(f"profit_balance={data.profit_balance}")
    if data.status is not None:
        try:
            user.status = models.UserStatus(data.status)
            changes.append(f"status={data.status}")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid status")

    add_log(db, admin.id, "update_user", f"user_id={user_id}, changes={', '.join(changes)}, reason={data.reason}")
    db.commit()
    db.refresh(user)
    return user


# ============ DEPOSITS ============

@router.get("/deposits", response_model=list[DepositOut])
def list_deposits(
    status: str = None,
    admin: models.User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    q = db.query(models.Deposit)
    if status:
        q = q.filter(models.Deposit.status == models.RequestStatus(status))
    return q.order_by(models.Deposit.created_at.desc()).all()


@router.put("/deposits/{deposit_id}")
def action_deposit(
    deposit_id: int,
    data: AdminDepositAction,
    admin: models.User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    deposit = db.query(models.Deposit).filter(models.Deposit.id == deposit_id).first()
    if not deposit:
        raise HTTPException(status_code=404, detail="Deposit not found")
    if deposit.status != models.RequestStatus.pending:
        raise HTTPException(status_code=400, detail="Deposit already processed")

    if data.status == "approved":
        deposit.status = models.RequestStatus.approved
        deposit.processed_at = utc_now()
        deposit.admin_note = data.admin_note
        deposit.internal_note = data.internal_note

        # ব্যালেন্স যোগ
        user = db.query(models.User).filter(models.User.id == deposit.user_id).first()
        user.main_balance += deposit.amount
        notify(
            db, user.id, models.NotificationType.deposit,
            "Deposit Approved",
            f"Your deposit of ${deposit.amount:.2f} has been approved and added to your balance.",
        )
    elif data.status == "rejected":
        deposit.status = models.RequestStatus.rejected
        deposit.processed_at = utc_now()
        deposit.admin_note = data.admin_note
        deposit.internal_note = data.internal_note

        notify(
            db, deposit.user_id, models.NotificationType.deposit,
            "Deposit Rejected",
            f"Your deposit request ({deposit.reference}) was rejected. {data.admin_note or ''}".strip(),
        )
    else:
        raise HTTPException(status_code=400, detail="Status must be 'approved' or 'rejected'")

    add_log(db, admin.id, f"deposit_{data.status}", f"deposit_id={deposit.id}, amount={deposit.amount}")
    db.commit()
    return {"message": f"Deposit {data.status}"}


# ============ WITHDRAWS ============

@router.get("/withdraws", response_model=list[WithdrawOut])
def list_withdraws(
    status: str = None,
    admin: models.User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    q = db.query(models.Withdraw)
    if status:
        q = q.filter(models.Withdraw.status == models.RequestStatus(status))
    return q.order_by(models.Withdraw.created_at.desc()).all()


@router.put("/withdraws/{withdraw_id}")
def action_withdraw(
    withdraw_id: int,
    data: AdminWithdrawAction,
    admin: models.User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    w = db.query(models.Withdraw).filter(models.Withdraw.id == withdraw_id).first()
    if not w:
        raise HTTPException(status_code=404, detail="Withdraw not found")
    if w.status != models.RequestStatus.pending:
        raise HTTPException(status_code=400, detail="Withdraw already processed")

    if data.status == "approved":
        w.status = models.RequestStatus.approved
        w.processed_at = utc_now()
        w.admin_note = data.admin_note
        w.internal_note = data.internal_note

        notify(
            db, w.user_id, models.NotificationType.withdraw,
            "Withdraw Approved",
            f"Your withdraw of ${w.amount:.2f} has been approved and sent.",
        )
    elif data.status == "rejected":
        w.status = models.RequestStatus.rejected
        w.processed_at = utc_now()
        w.admin_note = data.admin_note
        w.internal_note = data.internal_note

        # হোল্ড করা টাকা ফেরত
        user = db.query(models.User).filter(models.User.id == w.user_id).first()
        user.profit_balance += w.amount

        notify(
            db, w.user_id, models.NotificationType.withdraw,
            "Withdraw Rejected",
            f"Your withdraw request ({w.reference}) was rejected. ${w.amount:.2f} has been refunded. {data.admin_note or ''}".strip(),
        )
    else:
        raise HTTPException(status_code=400, detail="Status must be 'approved' or 'rejected'")

    add_log(db, admin.id, f"withdraw_{data.status}", f"withdraw_id={w.id}, amount={w.amount}")
    db.commit()
    return {"message": f"Withdraw {data.status}"}


# ============ POOLS ============

@router.get("/pools")
def admin_list_pools(
    admin: models.User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return db.query(models.Pool).order_by(models.Pool.order).all()


@router.post("/pools")
def create_pool(
    name: str,
    admin: models.User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    count = db.query(func.count(models.Pool.id)).scalar()
    pool = models.Pool(name=name, order=count)
    db.add(pool)
    db.commit()
    db.refresh(pool)
    add_log(db, admin.id, "create_pool", f"name={name}")
    return pool


@router.put("/pools/{pool_id}")
def update_pool(
    pool_id: int,
    data: PoolUpdate,
    admin: models.User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    pool = db.query(models.Pool).filter(models.Pool.id == pool_id).first()
    if not pool:
        raise HTTPException(status_code=404, detail="Pool not found")
    if data.name is not None:
        pool.name = data.name
    if data.daily_percent is not None:
        pool.daily_percent = data.daily_percent
    if data.min_invest is not None:
        pool.min_invest = data.min_invest
    if data.max_invest is not None:
        pool.max_invest = data.max_invest
    if data.is_active is not None:
        pool.is_active = data.is_active
    db.commit()
    db.refresh(pool)
    add_log(db, admin.id, "update_pool", f"pool_id={pool_id}")
    return pool


# ============ PROFIT APPLY ============

@router.post("/profit/apply", response_model=MessageResponse)
def apply_profit(
    data: ProfitApplyRequest,
    admin: models.User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """
    একটি পুলের সব ইনভেস্টমেন্টের উপর % হিসাব করে প্রফিট যোগ করে।
    """
    pool = db.query(models.Pool).filter(models.Pool.id == data.pool_id).first()
    if not pool:
        raise HTTPException(status_code=404, detail="Pool not found")

    # পুলে যাদের ইনভেস্টমেন্ট আছে তাদের মোট ইনভেস্টমেন্ট বের করি
    rows = db.query(
        models.Investment.user_id,
        func.sum(models.Investment.amount).label("total"),
    ).filter(models.Investment.pool_id == pool.id).group_by(models.Investment.user_id).all()

    today = date.today().isoformat()
    applied = 0

    for user_id, total_amount in rows:
        user = db.query(models.User).filter(models.User.id == user_id).first()
        if not user or user.status != models.UserStatus.active or not user.is_email_verified:
            continue

        profit = round(float(total_amount) * data.percent / 100.0, 2)
        if profit <= 0:
            continue

        # প্রফিট হিস্ট্রি যোগ
        db.add(models.ProfitHistory(
            user_id=user_id,
            pool_id=pool.id,
            date=today,
            percent=data.percent,
            investment_amount=float(total_amount),
            profit_amount=profit,
        ))
        user.profit_balance += profit
        notify(
            db, user_id, models.NotificationType.profit,
            "Profit Added",
            f"You earned ${profit:.2f} profit from {pool.name} ({data.percent}%).",
        )
        applied += 1

    add_log(db, admin.id, "apply_profit", f"pool_id={pool.id}, percent={data.percent}, users={applied}")
    db.commit()
    return {"message": f"Profit applied to {applied} users"}
    # ============ WALLET ADDRESSES ============

@router.get("/wallets")
def list_wallets(
    admin: models.User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    return db.query(models.WalletAddress).all()


@router.post("/wallets")
def upsert_wallet(
    method: str,
    address: str,
    network: str = None,
    admin: models.User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    # একই method+network থাকলে আপডেট, নাহলে নতুন
    existing = db.query(models.WalletAddress).filter(
        models.WalletAddress.method == method,
        models.WalletAddress.network == network,
    ).first()

    if existing:
        existing.address = address
        existing.is_active = True
    else:
        db.add(models.WalletAddress(
            method=method,
            network=network,
            address=address,
            is_active=True,
        ))

    add_log(db, admin.id, "upsert_wallet", f"method={method}, network={network}")
    db.commit()
    return {"message": "Wallet saved"}


@router.delete("/wallets/{wallet_id}")
def delete_wallet(
    wallet_id: int,
    admin: models.User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    w = db.query(models.WalletAddress).filter(models.WalletAddress.id == wallet_id).first()
    if not w:
        raise HTTPException(status_code=404, detail="Wallet not found")
    db.delete(w)
    db.commit()
    return {"message": "Wallet deleted"}


# ============ SITE SETTINGS ============

@router.get("/settings")
def get_settings(
    admin: models.User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    rows = db.query(models.SiteSetting).all()
    return {r.key: r.value for r in rows}


@router.post("/settings")
def update_settings(
    settings_data: dict,
    admin: models.User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    for key, value in settings_data.items():
        existing = db.query(models.SiteSetting).filter(
            models.SiteSetting.key == key
        ).first()
        if existing:
            existing.value = str(value)
        else:
            db.add(models.SiteSetting(key=key, value=str(value)))
    add_log(db, admin.id, "update_settings", str(list(settings_data.keys())))
    db.commit()
    return {"message": "Settings saved"}


# ============ RECENT ACTIVITY ============

@router.get("/recent-activity")
def recent_activity(
    admin: models.User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    recent_deposits = db.query(models.Deposit).order_by(
        models.Deposit.created_at.desc()
    ).limit(5).all()
    recent_withdraws = db.query(models.Withdraw).order_by(
        models.Withdraw.created_at.desc()
    ).limit(5).all()

    return {
        "deposits": [
            {
                "id": d.id, "reference": d.reference, "amount": d.amount,
                "user_id": d.user_id, "status": d.status.value,
                "created_at": d.created_at.isoformat(),
            } for d in recent_deposits
        ],
        "withdraws": [
            {
                "id": w.id, "reference": w.reference, "amount": w.amount,
                "user_id": w.user_id, "status": w.status.value,
                "created_at": w.created_at.isoformat(),
            } for w in recent_withdraws
        ],
    }