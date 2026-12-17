import asyncio
import smtplib
from email.message import EmailMessage
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .config import Settings


def _send_sync(settings: "Settings", to: str, subject: str, text: str) -> None:
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_from
    message["To"] = to
    message.set_content(text)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
        if settings.smtp_starttls:
            server.starttls()
        server.send_message(message)


async def send_email(settings: "Settings", to: str, subject: str, text: str) -> None:
    """Send an email using the SMTP settings from the service config."""
    await asyncio.to_thread(_send_sync, settings, to, subject, text)
