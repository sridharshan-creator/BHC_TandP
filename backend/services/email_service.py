import os
import smtplib

from email.message import EmailMessage

from dotenv import load_dotenv


load_dotenv()


def send_otp_email(to_email, otp):

    smtp_host = os.getenv("SMTP_HOST")

    smtp_port = int(
        os.getenv(
            "SMTP_PORT",
            "587"
        )
    )

    smtp_username = os.getenv(
        "SMTP_USERNAME"
    )

    smtp_password = os.getenv(
        "SMTP_PASSWORD"
    )

    from_email = os.getenv(
        "SMTP_FROM_EMAIL",
        smtp_username
    )

    if not smtp_host:
        raise RuntimeError(
            "SMTP_HOST is not configured."
        )

    if not smtp_username:
        raise RuntimeError(
            "SMTP_USERNAME is not configured."
        )

    if not smtp_password:
        raise RuntimeError(
            "SMTP_PASSWORD is not configured."
        )

    message = EmailMessage()

    message["Subject"] = (
        "BHC DTP Portal - Login Verification OTP"
    )

    message["From"] = from_email

    message["To"] = to_email

    message.set_content(
        f"""
Bishop Heber College
Deanery of Training and Placements

BHC DTP Reporting Portal

Your login verification OTP is:

{otp}

This OTP is valid for 10 minutes.

Please do not share this OTP with anyone.

If you did not request this OTP, please ignore this email.

Regards,

BHC DTP Reporting Portal
Deanery of Training and Placements
Bishop Heber College
"""
    )

    with smtplib.SMTP(
        smtp_host,
        smtp_port
    ) as server:

        server.starttls()

        server.login(
            smtp_username,
            smtp_password
        )

        server.send_message(message)