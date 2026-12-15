from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from fastapi.security import OAuth2PasswordRequestForm
from fastapi import Request
from app.database import get_db
from app import models
from app.schemas import (
    RegisterRequest, VerifyEmailRequest, ResendOtpRequest,
    LoginRequest, TokenResponse, UserOut,
    ForgotPasswordRequest, ResetPasswordRequest,
    ChangePasswordRequest, ChangeEmailRequest, ConfirmEmailChangeRequest,
    UpdateProfileRequest, MessageResponse,
)
from app.utils import (
    hash_password, verify_password, create_access_token, decode_access_token,
    generate_otp, generate_referral_code, utc_now,
)
from app.email_utils import (
    send_verification_email, send_password_reset_email, send_email_change_otp,
)

router = APIRouter(prefix="/api/auth", tags=["Auth"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

OTP_TTL_MINUTES = 10


# ============ DEPENDENCY ============

def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> models.User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise credentials_exception

    user = db.query(models.User).filter(models.User.id == int(payload["sub"])).first()
    if not user:
        raise credentials_exception
    if user.status != models.UserStatus.active:
        raise HTTPException(status_code=403, detail="Account is blocked or deleted")
    return user


# ============ REGISTER ============

@router.post("/register", response_model=MessageResponse)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    # ইমেইল আগে আছে কি?
    existing = db.query(models.User).filter(models.User.email == data.email.lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    # রেফারেল কোড চেক
    referrer = None
    if data.referral_code:
        referrer = db.query(models.User).filter(
            models.User.referral_code == data.referral_code.upper()
        ).first()

    otp = generate_otp()
    user = models.User(
        name=data.name.strip(),
        email=data.email.lower(),
        phone=data.phone,
        password_hash=hash_password(data.password),
        is_email_verified=False,
        email_otp=otp,
        email_otp_expires=utc_now() + timedelta(minutes=OTP_TTL_MINUTES),
        referral_code=generate_referral_code(),
        referred_by_id=referrer.id if referrer else None,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    send_verification_email(user.email, otp)
    return {"message": "Registration successful. Please check your email for the OTP."}


# ============ VERIFY EMAIL ============

@router.post("/verify-email", response_model=MessageResponse)
def verify_email(data: VerifyEmailRequest, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == data.email.lower()).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.is_email_verified:
        return {"message": "Email already verified"}

    if not user.email_otp or user.email_otp != data.otp:
        raise HTTPException(status_code=400, detail="Invalid OTP")
    if user.email_otp_expires and user.email_otp_expires < utc_now():
        raise HTTPException(status_code=400, detail="OTP expired. Please request a new one.")

    user.is_email_verified = True
    user.email_otp = None
    user.email_otp_expires = None
    db.commit()
    return {"message": "Email verified successfully. You can now log in."}


@router.post("/resend-otp", response_model=MessageResponse)
def resend_otp(data: ResendOtpRequest, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == data.email.lower()).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.is_email_verified:
        raise HTTPException(status_code=400, detail="Email already verified")

    otp = generate_otp()
    user.email_otp = otp
    user.email_otp_expires = utc_now() + timedelta(minutes=OTP_TTL_MINUTES)
    db.commit()
    send_verification_email(user.email, otp)
    return {"message": "A new OTP has been sent to your email."}


# ============ LOGIN ============

@router.post("/login", response_model=TokenResponse)
async def login(request: Request, db: Session = Depends(get_db)):
    """
    দুই ফরম্যাটেই কাজ করে:
    - Frontend থেকে: JSON {email, password}
    - Swagger Authorize থেকে: form-data {username, password}
    """
    content_type = request.headers.get("content-type", "")

    if "application/json" in content_type:
        body = await request.json()
        email = body.get("email", "").lower()
        password = body.get("password", "")
    else:
        # Swagger form-data
        form = await request.form()
        email = form.get("username", "").lower()
        password = form.get("password", "")

    if not email or not password:
        raise HTTPException(status_code=400, detail="Email and password required")

    user = db.query(models.User).filter(models.User.email == email).first()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if user.status != models.UserStatus.active:
        raise HTTPException(status_code=403, detail="Account is blocked or deleted")
    if not user.is_email_verified:
        raise HTTPException(status_code=403, detail="Please verify your email first")

    token = create_access_token({"sub": str(user.id)})
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


# ============ FORGOT / RESET PASSWORD ============

@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(data: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == data.email.lower()).first()
    # নিরাপত্তার জন্য ইউজার না থাকলেও একই মেসেজ
    if user:
        otp = generate_otp()
        user.email_otp = otp
        user.email_otp_expires = utc_now() + timedelta(minutes=OTP_TTL_MINUTES)
        db.commit()
        send_password_reset_email(user.email, otp)
    return {"message": "If the email exists, a reset code has been sent."}


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(data: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == data.email.lower()).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not user.email_otp or user.email_otp != data.otp:
        raise HTTPException(status_code=400, detail="Invalid OTP")
    if user.email_otp_expires and user.email_otp_expires < utc_now():
        raise HTTPException(status_code=400, detail="OTP expired")

    user.password_hash = hash_password(data.new_password)
    user.email_otp = None
    user.email_otp_expires = None
    db.commit()
    return {"message": "Password reset successful. You can now log in."}


# ============ PROFILE ============

@router.get("/me", response_model=UserOut)
def get_me(current_user: models.User = Depends(get_current_user)):
    return current_user


@router.put("/profile", response_model=UserOut)
def update_profile(
    data: UpdateProfileRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if data.name is not None:
        current_user.name = data.name.strip()
    if data.phone is not None:
        current_user.phone = data.phone
    if data.binance_id is not None:
        current_user.binance_id = data.binance_id
    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    data: ChangePasswordRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(data.old_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Old password is incorrect")
    current_user.password_hash = hash_password(data.new_password)
    db.commit()
    return {"message": "Password changed successfully"}


@router.post("/request-email-change", response_model=MessageResponse)
def request_email_change(
    data: ChangeEmailRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(data.password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Password is incorrect")
    if data.new_email.lower() == current_user.email:
        raise HTTPException(status_code=400, detail="New email is same as current email")
    existing = db.query(models.User).filter(
        models.User.email == data.new_email.lower()
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already in use")

    otp = generate_otp()
    # নতুন ইমেইল temporary সেভ করা হবে (কনফার্ম না হওয়া পর্যন্ত)
    current_user.email_otp = f"{data.new_email.lower()}|{otp}"
    current_user.email_otp_expires = utc_now() + timedelta(minutes=OTP_TTL_MINUTES)
    db.commit()
    send_email_change_otp(data.new_email, otp)
    return {"message": "OTP sent to new email. Please confirm."}


@router.post("/confirm-email-change", response_model=UserOut)
def confirm_email_change(
    data: ConfirmEmailChangeRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not current_user.email_otp or "|" not in current_user.email_otp:
        raise HTTPException(status_code=400, detail="No pending email change")
    saved_email, saved_otp = current_user.email_otp.split("|", 1)
    if saved_email != data.new_email.lower() or saved_otp != data.otp:
        raise HTTPException(status_code=400, detail="Invalid OTP")
    if current_user.email_otp_expires and current_user.email_otp_expires < utc_now():
        raise HTTPException(status_code=400, detail="OTP expired")

    current_user.email = data.new_email.lower()
    current_user.email_otp = None
    current_user.email_otp_expires = None
    db.commit()
    db.refresh(current_user)
    return current_user