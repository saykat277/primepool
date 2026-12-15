from datetime import datetime, timedelta, timezone
from typing import Optional
import secrets
import string

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.config import settings

# পাসওয়ার্ড হ্যাশিং
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """পাসওয়ার্ডকে bcrypt দিয়ে হ্যাশ করে"""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """প্লেইন পাসওয়ার্ড আর হ্যাশ মিলিয়ে দেখে"""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """JWT টোকেন বানায়"""
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> Optional[dict]:
    """JWT টোকেন ডিকোড করে, ভুল হলে None"""
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None


def generate_otp(length: int = 6) -> str:
    """৬ ডিজিটের OTP কোড বানায়"""
    return "".join(secrets.choice(string.digits) for _ in range(length))


def generate_referral_code(length: int = 8) -> str:
    """রেফারেল কোড বানায় (বড় হাতের অক্ষর + সংখ্যা)"""
    chars = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(chars) for _ in range(length))


def utc_now() -> datetime:
    return datetime.now(timezone.utc)