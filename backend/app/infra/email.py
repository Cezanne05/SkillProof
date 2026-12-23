"""Email sender interface with development console backend (zero paid services)."""

import logging
from typing import Protocol

logger = logging.getLogger("skillproof.email")


class EmailSender(Protocol):
    def send(self, *, to_email: str, subject: str, body: str) -> None: ...


class ConsoleEmailSender:
    """Prints emails to stdout/log stream during local development."""

    def send(self, *, to_email: str, subject: str, body: str) -> None:
        banner = "=" * 60
        print(f"\n{banner}\n[DEV EMAIL]\nTo: {to_email}\nSubject: {subject}\n\n{body}\n{banner}\n")
        logger.info("dev_email_sent subject=%s", subject)
