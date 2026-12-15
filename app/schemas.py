from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


# ============ AUTH ============

class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone: Optional[str] = Field(None, max_length=30)
    password: str = Field(..., min_length=6, max_length=72)
    referral_code: Optional[str] = None


class VerifyEmailRequest(BaseModel):
    email: EmailStr
    otp: str = Field(..., min_length=6, max_length=6)


class ResendOtpRequest(BaseModel):
    email: EmailStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserOut"


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    otp: str = Field(..., min_length=6, max_length=6)
    new_password: str = Field(..., min_length=6, max_length=72)


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(..., min_length=6, max_length=72)


class ChangeEmailRequest(BaseModel):
    new_email: EmailStr
    password: str


class ConfirmEmailChangeRequest(BaseModel):
    new_email: EmailStr
    otp: str = Field(..., min_length=6, max_length=6)


# ============ USER ============

class UserOut(BaseModel):
    id: int
    name: str
    email: EmailStr
    phone: Optional[str]
    binance_id: Optional[str]
    profile_pic: Optional[str]
    main_balance: float
    profit_balance: float
    is_email_verified: bool
    status: str
    is_admin: bool
    referral_code: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class UpdateProfileRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=120)
    phone: Optional[str] = Field(None, max_length=30)
    binance_id: Optional[str] = Field(None, max_length=120)


class MessageResponse(BaseModel):
    message: str


# Forward ref
TokenResponse.model_rebuild()
# ============ POOL ============

class PoolOut(BaseModel):
    id: int
    name: str
    daily_percent: float
    min_invest: float
    max_invest: float
    is_active: bool

    class Config:
        from_attributes = True


class InvestRequest(BaseModel):
    pool_id: int
    amount: float = Field(..., gt=0)


# ============ INVESTMENT ============

class InvestmentOut(BaseModel):
    id: int
    pool_id: int
    amount: float
    created_at: datetime

    class Config:
        from_attributes = True


# ============ DEPOSIT ============

class DepositCreateRequest(BaseModel):
    amount: float = Field(..., gt=0)
    method: str  # bKash / Nagad / USDT
    network: Optional[str] = None  # TRC20 / ERC20 / BEP20
    trx_id: str = Field(..., min_length=4, max_length=120)


class DepositOut(BaseModel):
    id: int
    reference: str
    amount: float
    method: str
    network: Optional[str]
    trx_id: Optional[str]
    status: str
    admin_note: Optional[str]
    created_at: datetime
    processed_at: Optional[datetime]

    class Config:
        from_attributes = True


# ============ WITHDRAW ============

class WithdrawCreateRequest(BaseModel):
    amount: float = Field(..., gt=0)
    method: str
    network: Optional[str] = None
    account_number: str = Field(..., min_length=4, max_length=120)


class WithdrawOut(BaseModel):
    id: int
    reference: str
    amount: float
    method: str
    network: Optional[str]
    account_number: Optional[str]
    status: str
    admin_note: Optional[str]
    created_at: datetime
    processed_at: Optional[datetime]

    class Config:
        from_attributes = True


# ============ PROFIT ============

class ProfitHistoryOut(BaseModel):
    id: int
    pool_id: int
    date: str
    percent: float
    investment_amount: float
    profit_amount: float
    created_at: datetime

    class Config:
        from_attributes = True


# ============ NOTIFICATION ============

class NotificationOut(BaseModel):
    id: int
    type: str
    title: str
    message: str
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ============ ADMIN ============

class AdminUserUpdate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    main_balance: Optional[float] = None
    profit_balance: Optional[float] = None
    status: Optional[str] = None  # active / blocked / deleted
    reason: Optional[str] = None  # ব্যালেন্স এডিটের কারণ


class AdminDepositAction(BaseModel):
    status: str  # approved / rejected
    admin_note: Optional[str] = None
    internal_note: Optional[str] = None


class AdminWithdrawAction(BaseModel):
    status: str  # approved / rejected
    admin_note: Optional[str] = None
    internal_note: Optional[str] = None


class PoolUpdate(BaseModel):
    name: Optional[str] = None
    daily_percent: Optional[float] = None
    min_invest: Optional[float] = None
    max_invest: Optional[float] = None
    is_active: Optional[bool] = None


class ProfitApplyRequest(BaseModel):
    pool_id: int
    percent: float = Field(..., ge=0)


# ============ DASHBOARD ============

class DashboardSummary(BaseModel):
    main_balance: float
    profit_balance: float
    total_investment: float
    total_profit: float
    total_withdrawn: float
    total_deposited: float
    min_withdraw: float