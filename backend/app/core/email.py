import html
import json
import os
from urllib.parse import urlsplit
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class EmailDeliveryError(RuntimeError):
    pass


def password_reset_email_is_configured() -> bool:
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    sender = os.getenv("PASSWORD_RESET_FROM_EMAIL", "").strip()
    frontend_url = os.getenv("FRONTEND_URL", "").strip()
    if not api_key or not sender or not frontend_url:
        return False
    try:
        frontend = urlsplit(frontend_url)
    except ValueError:
        return False
    is_local_http = (
        frontend.scheme == "http"
        and frontend.hostname in {"localhost", "127.0.0.1", "::1"}
    )
    return (
        (frontend.scheme == "https" or is_local_http)
        and bool(frontend.netloc)
        and frontend.path in {"", "/"}
        and not frontend.query
        and not frontend.fragment
        and not frontend.username
        and not frontend.password
    )


def send_password_reset_email(
    recipient: str,
    reset_url: str,
    ttl_seconds: int,
) -> None:
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    sender = os.getenv("PASSWORD_RESET_FROM_EMAIL", "").strip()
    if not api_key or not sender:
        raise EmailDeliveryError("Password reset email is not configured")

    expiry_minutes = max(1, (ttl_seconds + 59) // 60)
    expiry_label = f"{expiry_minutes} minute{'s' if expiry_minutes != 1 else ''}"
    escaped_url = html.escape(reset_url, quote=True)
    payload = {
        "from": sender,
        "to": [recipient],
        "subject": "Reset your Flouxi password",
        "text": (
            "We received a request to reset your Flouxi password. "
            f"Use this one-time link within {expiry_label}: {reset_url}\n\n"
            "If you did not request this, you can ignore this email."
        ),
        "html": (
            "<p>We received a request to reset your Flouxi password.</p>"
            f'<p><a href="{escaped_url}">Reset your password</a></p>'
            f"<p>This one-time link expires in {expiry_label}. "
            "If you did not request this, you can ignore this email.</p>"
        ),
    }
    request = Request(
        "https://api.resend.com/emails",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=8) as response:
            if not 200 <= response.status < 300:
                raise EmailDeliveryError("Password reset email delivery failed")
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        raise EmailDeliveryError("Password reset email delivery failed") from exc
