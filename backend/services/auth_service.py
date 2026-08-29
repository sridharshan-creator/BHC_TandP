import secrets
from datetime import datetime, timedelta, timezone

from services.drive_database import read_database
from services.email_service import send_otp_email


OTP_EXPIRY_MINUTES = 10


def find_staff_by_email(email):

    email = email.strip().lower()

    database = read_database()

    for staff in database.get("staff", []):

        staff_email = staff.get(
            "email",
            staff.get("username", "")
        ).strip().lower()

        if staff_email == email:
            return staff

    return None


def generate_otp():

    return f"{secrets.randbelow(1000000):06d}"


def request_login_otp(email):

    staff = find_staff_by_email(email)

    if not staff:
        raise ValueError(
            "This email address is not registered."
        )

    if staff.get("status") != "Active":
        raise ValueError(
            "This account is inactive. Please contact the Super Admin."
        )

    otp = generate_otp()

    expires_at = (
        datetime.now(timezone.utc)
        + timedelta(minutes=OTP_EXPIRY_MINUTES)
    )

    send_otp_email(
        email,
        otp
    )

    return {
        "otp": otp,
        "expires_at": expires_at.isoformat()
    }