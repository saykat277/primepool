import resend
from app.config import settings

resend.api_key = settings.RESEND_API_KEY


def _send(to_email: str, subject: str, html: str) -> bool:
    """Resend দিয়ে ইমেইল পাঠানোর কমন ফাংশন"""
    # API key প্লেসহোল্ডার হলে স্কিপ করে (ডেভেলপমেন্টে কাজ চলবে)
    if not settings.RESEND_API_KEY or "placeholder" in settings.RESEND_API_KEY:
        print(f"[EMAIL SKIPPED] To: {to_email} | Subject: {subject}")
        return False

    try:
        resend.Emails.send({
            "from": settings.EMAIL_FROM,
            "to": [to_email],
            "subject": subject,
            "html": html,
        })
        return True
    except Exception as e:
        print(f"[EMAIL ERROR] {e}")
        return False


def _otp_template(title: str, otp: str, note: str = "") -> str:
    return f"""
    <div style="font-family: Arial, sans-serif; max-width: 520px; margin: 0 auto;
                background: #0f172a; color: #e2e8f0; padding: 32px; border-radius: 12px;">
        <h2 style="color: #fbbf24; margin: 0 0 16px;">{title}</h2>
        <p style="margin: 0 0 16px;">আপনার ভেরিফিকেশন কোড:</p>
        <div style="font-size: 34px; font-weight: bold; letter-spacing: 8px;
                    color: #fbbf24; background: #1e293b; padding: 18px;
                    text-align: center; border-radius: 8px;">{otp}</div>
        <p style="margin: 20px 0 0; color: #94a3b8; font-size: 14px;">
            কোডটির মেয়াদ ১০ মিনিট। {note}
        </p>
    </div>
    """


def send_verification_email(to_email: str, otp: str) -> bool:
    return _send(
        to_email,
        f"{settings.APP_NAME} - Verify Your Email",
        _otp_template("Verify Your Email", otp),
    )


def send_password_reset_email(to_email: str, otp: str) -> bool:
    return _send(
        to_email,
        f"{settings.APP_NAME} - Password Reset",
        _otp_template("Password Reset", otp, "আপনি না চাইলে এটি উপেক্ষা করুন।"),
    )


def send_email_change_otp(to_email: str, otp: str) -> bool:
    return _send(
        to_email,
        f"{settings.APP_NAME} - Confirm Email Change",
        _otp_template("Confirm New Email", otp),
    )