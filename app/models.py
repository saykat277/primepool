from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Text,
    ForeignKey, Enum
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from app.database import Base


# ============ ENUMS ============

class UserStatus(str, enum.Enum):
    active = "active"
    blocked = "blocked"
    deleted = "deleted"


class DepositMethod(str, enum.Enum):
    bKash = "bKash"
    Nagad = "Nagad"
    USDT = "USDT"


class WithdrawMethod(str, enum.Enum):
    bKash = "bKash"
    Nagad = "Nagad"
    USDT = "USDT"


class RequestStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class NotificationType(str, enum.Enum):
    deposit = "deposit"
    withdraw = "withdraw"
    profit = "profit"
    referral = "referral"
    system = "system"
    ticket = "ticket"


# ============ USER ============

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    phone = Column(String(30), nullable=True)          # ভেরিফিকেশন লাগবে না
    password_hash = Column(String(255), nullable=False)
    profile_pic = Column(String(255), nullable=True)
    binance_id = Column(String(120), nullable=True)

    # Balance
    main_balance = Column(Float, default=0.0, nullable=False)   # ডিপোজিটের টাকা
    profit_balance = Column(Float, default=0.0, nullable=False) # প্রফিট (উইথড্রযোগ্য)

    # Verification
    is_email_verified = Column(Boolean, default=False, nullable=False)
    email_otp = Column(String(10), nullable=True)
    email_otp_expires = Column(DateTime(timezone=True), nullable=True)

    # Status
    status = Column(Enum(UserStatus), default=UserStatus.active, nullable=False)

    # Role
    is_admin = Column(Boolean, default=False, nullable=False)

    # Referral
    referral_code = Column(String(20), unique=True, index=True, nullable=True)
    referred_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    referred_by = relationship("User", remote_side=[id], backref="referrals")

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    investments = relationship("Investment", back_populates="user", cascade="all, delete-orphan")
    deposits = relationship("Deposit", back_populates="user", cascade="all, delete-orphan")
    withdrawals = relationship("Withdraw", back_populates="user", cascade="all, delete-orphan")
    profits = relationship("ProfitHistory", back_populates="user", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")
    tickets = relationship("SupportTicket", back_populates="user", cascade="all, delete-orphan")


# ============ POOL ============

class Pool(Base):
    __tablename__ = "pools"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(80), nullable=False)            # এডমিন বদলাতে পারবে
    daily_percent = Column(Float, default=0.0, nullable=False)  # আজকের %
    min_invest = Column(Float, default=10.0, nullable=False)
    max_invest = Column(Float, default=5000.0, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    order = Column(Integer, default=0, nullable=False)  # কোন পুল আগে দেখাবে
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    investments = relationship("Investment", back_populates="pool")


# ============ INVESTMENT ============

class Investment(Base):
    __tablename__ = "investments"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    pool_id = Column(Integer, ForeignKey("pools.id"), nullable=False)
    amount = Column(Float, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="investments")
    pool = relationship("Pool", back_populates="investments")


# ============ DEPOSIT ============

class Deposit(Base):
    __tablename__ = "deposits"

    id = Column(Integer, primary_key=True, index=True)
    reference = Column(String(40), unique=True, index=True, nullable=False)  # DEP-XXXX
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    amount = Column(Float, nullable=False)
    method = Column(Enum(DepositMethod), nullable=False)
    network = Column(String(30), nullable=True)      # USDT হলে TRC20/ERC20/BEP20
    trx_id = Column(String(120), nullable=True)      # ট্রানজেকশন আইডি
    status = Column(Enum(RequestStatus), default=RequestStatus.pending, nullable=False)
    admin_note = Column(Text, nullable=True)         # ইউজার দেখবে
    internal_note = Column(Text, nullable=True)      # শুধু এডমিন দেখবে
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    processed_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="deposits")


# ============ WITHDRAW ============

class Withdraw(Base):
    __tablename__ = "withdraws"

    id = Column(Integer, primary_key=True, index=True)
    reference = Column(String(40), unique=True, index=True, nullable=False)  # WDR-XXXX
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    amount = Column(Float, nullable=False)
    method = Column(Enum(WithdrawMethod), nullable=False)
    network = Column(String(30), nullable=True)
    account_number = Column(String(120), nullable=True)  # বিকাশ/নগদ নম্বর বা USDT address
    binance_id = Column(String(120), nullable=True)
    status = Column(Enum(RequestStatus), default=RequestStatus.pending, nullable=False)
    admin_note = Column(Text, nullable=True)
    internal_note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    processed_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="withdrawals")


# ============ PROFIT HISTORY ============

class ProfitHistory(Base):
    __tablename__ = "profit_history"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    pool_id = Column(Integer, ForeignKey("pools.id"), nullable=False)
    date = Column(String(10), nullable=False)         # YYYY-MM-DD
    percent = Column(Float, nullable=False)           # সেই দিনের %
    investment_amount = Column(Float, nullable=False) # হিসাবের ভিত্তি
    profit_amount = Column(Float, nullable=False)     # কত প্রফিট হলো
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="profits")
    pool = relationship("Pool")


# ============ REFERRAL BONUS ============

class ReferralBonus(Base):
    __tablename__ = "referral_bonuses"

    id = Column(Integer, primary_key=True, index=True)
    referrer_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    referred_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    deposit_id = Column(Integer, ForeignKey("deposits.id"), nullable=True)
    amount = Column(Float, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    referrer = relationship("User", foreign_keys=[referrer_id])
    referred = relationship("User", foreign_keys=[referred_user_id])


# ============ NOTIFICATION ============

class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    type = Column(Enum(NotificationType), default=NotificationType.system)
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="notifications")


# ============ SUPPORT TICKET ============

class SupportTicket(Base):
    __tablename__ = "support_tickets"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    subject = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    status = Column(String(20), default="open")   # open / closed
    admin_reply = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    replied_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="tickets")


# ============ SITE SETTINGS ============

class SiteSetting(Base):
    __tablename__ = "site_settings"

    id = Column(Integer, primary_key=True)
    key = Column(String(80), unique=True, index=True, nullable=False)
    value = Column(Text, nullable=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


# ============ WALLET ADDRESS ============

class WalletAddress(Base):
    __tablename__ = "wallet_addresses"

    id = Column(Integer, primary_key=True, index=True)
    method = Column(String(20), nullable=False)     # bKash / Nagad / USDT
    network = Column(String(30), nullable=True)     # TRC20 / ERC20 / BEP20 (USDT)
    address = Column(String(255), nullable=False)   # নম্বর বা ওয়ালেট অ্যাড্রেস
    is_active = Column(Boolean, default=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


# ============ AUDIT LOG (এডমিন অ্যাক্টিভিটি) ============

class AdminLog(Base):
    __tablename__ = "admin_logs"

    id = Column(Integer, primary_key=True, index=True)
    admin_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    action = Column(String(120), nullable=False)
    details = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    admin = relationship("User")