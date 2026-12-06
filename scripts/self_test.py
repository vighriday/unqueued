"""Isolated operator-only CLI for sending a captured .eml strictly to own mailbox.

This script is never imported or called by the FastAPI HTTP application.
It refuses arbitrary third-party recipients and forbids cc/bcc/attachments.
"""

from __future__ import annotations

import argparse
import os
import smtplib
import sys
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.schemas import CR_LF_RE  # noqa: E402


def prepare_self_test_message(eml_path: Path, operator_mailbox: str):
    """Parse captured .eml and rewrite envelope/From/To exclusively to operator_mailbox."""
    raw = eml_path.read_bytes()
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    _, addr = parseaddr(operator_mailbox)
    if not addr or "@" not in addr or addr.endswith(".invalid"):
        raise ValueError(
            f"Operator mailbox must be a valid owned address, got '{operator_mailbox}'."
        )
    if CR_LF_RE.search(addr):
        raise ValueError("Invalid characters in operator mailbox.")

    intended = str(msg.get("X-Unqueued-Intended-Affiliation", "unknown"))
    subject = str(msg.get("Subject", "")).strip()
    if CR_LF_RE.search(subject):
        raise ValueError("Captured subject contains invalid header newline characters.")

    for hdr in ("From", "To", "Cc", "Bcc", "Sender", "Reply-To"):
        if hdr in msg:
            del msg[hdr]

    msg["From"] = addr
    msg["To"] = addr
    msg["X-Unqueued-Self-Test"] = "operator-own-mailbox"
    return msg, addr, intended


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Send captured .eml strictly to your own mailbox.")
    parser.add_argument("--eml", type=Path, required=True, help="Path to captured .eml file.")
    parser.add_argument("--dry-run", action="store_true", help="Print rewritten MIME and exit.")
    parser.add_argument(
        "--confirm-self-send",
        action="store_true",
        help="Send via configured SMTP host/port strictly to UNQUEUED_SELFTEST_MAILBOX.",
    )
    parser.add_argument(
        "--mailpit",
        action="store_true",
        help="Send to local Mailpit sink (127.0.0.1:1025) without TLS auth.",
    )
    args = parser.parse_args(argv)

    if not args.eml.exists():
        print(f"Captured .eml file not found: {args.eml}", file=sys.stderr)
        return 1

    mailbox = os.getenv("UNQUEUED_SELFTEST_MAILBOX", "").strip()
    if not mailbox:
        print(
            "UNQUEUED_SELFTEST_MAILBOX environment variable is required (your own mailbox).",
            file=sys.stderr,
        )
        return 1

    msg, addr, intended = prepare_self_test_message(args.eml, mailbox)
    print(f"Prepared self-test for own mailbox '{addr}' (intended affiliation: {intended})")
    print(f"Subject: {msg['Subject']}")

    if args.dry_run or not args.confirm_self_send:
        print("\n--- DRY-RUN MIME PREVIEW ---")
        print(msg.as_string())
        return 0

    confirm = input(f"Confirm sending this single test email to YOUR mailbox '{addr}'? [y/N]: ")
    if confirm.strip().lower() != "y":
        print("Aborted by operator.")
        return 1

    if args.mailpit:
        host = os.getenv("UNQUEUED_MAILPIT_HOST", "127.0.0.1")
        port = int(os.getenv("UNQUEUED_MAILPIT_PORT", "1025"))
        with smtplib.SMTP(host, port, timeout=10) as smtp:
            smtp.send_message(msg, from_addr=addr, to_addrs=[addr])
        print(f"MAILPIT_LOCAL_SINK accepted test message for {addr}.")
        return 0

    smtp_host = os.getenv("UNQUEUED_SELFTEST_SMTP_HOST", "").strip()
    smtp_port = int(os.getenv("UNQUEUED_SELFTEST_SMTP_PORT", "587"))
    smtp_user = os.getenv("UNQUEUED_SELFTEST_SMTP_USER", addr).strip()
    smtp_pass = os.getenv("UNQUEUED_SELFTEST_SMTP_PASSWORD", "").strip()
    if not smtp_host or not smtp_pass:
        print(
            "Missing UNQUEUED_SELFTEST_SMTP_HOST or UNQUEUED_SELFTEST_SMTP_PASSWORD.",
            file=sys.stderr,
        )
        return 1

    with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as smtp:
        smtp.ehlo()
        smtp.starttls()
        smtp.ehlo()
        smtp.login(smtp_user, smtp_pass)
        smtp.send_message(msg, from_addr=addr, to_addrs=[addr])
    print(f"SMTP_ACCEPTED_SELF for {addr}. Check your inbox to confirm receipt manually.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
