import smtplib
from email.message import EmailMessage

from ...config import settings


def send_password_reset_email(to_email: str, reset_link: str) -> None:
    if not settings.smtp_host:
        print(f"[email:dev] SMTP not configured, skipping send. Reset link for {to_email}: {reset_link}")
        return

    message = EmailMessage()
    message["Subject"] = "Reset your password"
    message["From"] = settings.smtp_from_email
    message["To"] = to_email
    message.set_content(
        f"We received a request to reset your password.\n\n"
        f"Reset it here (expires in {settings.reset_token_expire_minutes} minutes):\n{reset_link}\n\n"
        f"If you didn't request this, you can ignore this email."
    )

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=3) as server:
            if settings.smtp_use_tls:
                server.starttls()
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(message)
    except Exception as exc:
        # Railway blocks outbound SMTP; keep the request alive for a later provider (e.g. Resend).
        print(f"[email] SMTP send failed for {to_email}: {type(exc).__name__}: {exc}")
