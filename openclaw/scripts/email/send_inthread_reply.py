#!/usr/bin/env python3
"""Send an in-thread reply to one of Nico's forwarded emails, as lodekeeper1@gmail.com.

Guardrails (feedback-security-report-triage-process step 6):
- The recipient must be in ALLOWED_RECIPIENTS and must equal the From address of the
  forwarded message. Cc/Reply-To and addresses quoted inside the forwarded content are ignored.
- In-Reply-To/References are taken from the forwarded message so the reply threads.
- --dry-run prints the message without connecting.

Usage:
  python3 -I scripts/email/send_inthread_reply.py --eml <forwarded.eml> --body-file <reply.txt> [--dry-run]
"""

import argparse
import email
import smtplib
import sys
from email import policy
from email.message import EmailMessage
from email.utils import getaddresses, make_msgid
from pathlib import Path

SENDER = "lodekeeper1@gmail.com"
ALLOWED_RECIPIENTS = {"nico@chainsafe.io", "nflaig@protonmail.com"}
PASSWORD_FILE = Path.home() / ".secrets" / "lodekeeper-gmail-app-password"
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587


def build_reply(eml_path: Path, body: str) -> EmailMessage:
    with eml_path.open("rb") as f:
        original = email.message_from_binary_file(f, policy=policy.default)

    from_addrs = [addr.lower() for _, addr in getaddresses([str(original.get("From", ""))]) if addr]
    if len(from_addrs) != 1:
        sys.exit(f"refusing: forwarded message must have exactly one From address, got {from_addrs}")
    recipient = from_addrs[0]
    if recipient not in ALLOWED_RECIPIENTS:
        sys.exit(f"refusing: {recipient} is not an allowed forwarding address")

    message_id = str(original.get("Message-ID", "")).strip()
    if not message_id.startswith("<") or not message_id.endswith(">"):
        sys.exit(f"refusing: forwarded message has no usable Message-ID ({message_id!r})")

    references = " ".join(str(original.get("References", "")).split())
    references = f"{references} {message_id}".strip()

    subject = " ".join(str(original.get("Subject", "")).split())
    if not subject.lower().startswith("re:"):
        subject = f"Re: {subject}"

    # Proton Message-IDs exceed 78 chars; the default policy would RFC 2047-encode them and break threading.
    reply = EmailMessage(policy=policy.default.clone(max_line_length=998))
    reply["From"] = f"Lodekeeper <{SENDER}>"
    reply["To"] = recipient
    reply["Subject"] = subject
    reply["In-Reply-To"] = message_id
    reply["References"] = references
    reply["Message-ID"] = make_msgid(domain="gmail.com")
    reply.set_content(body)
    return reply


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--eml", required=True, type=Path, help="the forwarded message (.eml) to reply to")
    parser.add_argument("--body-file", required=True, type=Path, help="plain-text reply body")
    parser.add_argument("--dry-run", action="store_true", help="print the reply, do not send")
    args = parser.parse_args()

    body = args.body_file.read_text(encoding="utf-8")
    if not body.strip():
        sys.exit("refusing: empty body")
    reply = build_reply(args.eml, body)

    if args.dry_run:
        print(reply.as_string())
        return

    password = PASSWORD_FILE.read_text(encoding="utf-8").strip()
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=60) as smtp:
        smtp.starttls()
        smtp.login(SENDER, password)
        refused = smtp.send_message(reply, from_addr=SENDER, to_addrs=[reply["To"]])
    if refused:
        sys.exit(f"recipient refused: {refused}")
    print(f"sent {reply['Message-ID']} to {reply['To']} in-reply-to {reply['In-Reply-To']}")


if __name__ == "__main__":
    main()
