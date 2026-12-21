#!/usr/bin/env python3
"""Prepend a dated autonomy-audit snapshot scaffold to notes/autonomy-gaps.md.

Keeps snapshot formatting consistent and ensures all four required domains are always present:
- PR review
- CI fix
- Spec implementation
- Devnet debugging
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
import re
import sys

SNAPSHOT_HEADING = re.compile(r"^## Daily Audit Snapshot — (\d{4}-\d{2}-\d{2})\b.*$", re.MULTILINE)
UPDATED_LINE = re.compile(r"^> Updated: .+$", re.MULTILINE)

REQUIRED_SECTIONS = [
    "PR review",
    "CI fix",
    "Spec implementation",
    "Devnet debugging",
]

TIME_LABEL_PREFIX = "self-improvement-audit-daily"

SKIPPED_STATUS = "Domain preflight not run; current prerequisite health was not assessed."


def normalize_time_label(raw_time_label: str) -> str:
    """Normalize user-provided time labels to avoid duplicated heading prefixes.

    Accepts both:
    - "HH:MM UTC" (preferred)
    - "self-improvement-audit-daily, HH:MM UTC" (legacy / copied from cron text)
    """
    label = raw_time_label.strip()
    prefix_pattern = re.compile(rf"^{re.escape(TIME_LABEL_PREFIX)}\s*,\s*", re.IGNORECASE)
    label = prefix_pattern.sub("", label)
    return label.strip()


def build_snapshot_block(
    date_str: str,
    time_label: str,
    status_prefill: dict[str, str] | None = None,
    audit_workflow_status: str | None = None,
) -> str:
    status_prefill = status_prefill or {}

    lines = [
        f"## Daily Audit Snapshot — {date_str} (self-improvement-audit-daily, {time_label})",
        "",
    ]

    for section_name in REQUIRED_SECTIONS:
        status_value = status_prefill.get(section_name, "_fill in_")
        lines.extend(
            [
                f"### {section_name}",
                f"- **Status:** {status_value}",
                "",
            ]
        )

    if audit_workflow_status:
        lines.extend(
            [
                "### Audit workflow",
                f"- **Status:** {audit_workflow_status.strip()}",
                "",
            ]
        )

    lines.extend(["---", ""])
    return "\n".join(lines)


def ordinal(value: int) -> str:
    if 10 <= value % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(value % 10, "th")
    return f"{value}{suffix}"


def update_header(text: str, *, date_str: str, pass_count: int) -> str:
    replacement = f"> Updated: {date_str} ({ordinal(pass_count)} pass)"
    updated, count = UPDATED_LINE.subn(replacement, text, count=1)
    if count == 0:
        print("⚠️ Could not find top-level Updated header; inserted snapshot without header refresh", file=sys.stderr)
        return text
    return updated


def load_status_prefill_json(path: str) -> dict[str, str]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(payload, dict) and isinstance(payload.get("statuses"), dict):
        payload = payload["statuses"]
    if not isinstance(payload, dict):
        raise ValueError("status prefill JSON must be an object or contain a 'statuses' object")

    prefill: dict[str, str] = {}
    for section_name in REQUIRED_SECTIONS:
        value = payload.get(section_name)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"status prefill JSON is missing a non-empty status for {section_name!r}")
        prefill[section_name] = value.strip()
    return prefill


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Prepend a consistent daily snapshot scaffold to autonomy-gaps.md"
    )
    parser.add_argument(
        "--file",
        default="notes/autonomy-gaps.md",
        help="Target autonomy-gaps markdown file (default: notes/autonomy-gaps.md)",
    )
    parser.add_argument("--date", help="Snapshot date (YYYY-MM-DD). Default: current UTC date")
    parser.add_argument(
        "--time-label",
        help='Time label in heading (default: current UTC time as "HH:MM UTC")',
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow inserting even if a snapshot for the same date already exists",
    )
    parser.add_argument(
        "--domain-preflights-skipped", "--carry-forward-status",
        action="store_true",
        help="Mark domain preflights as not run (legacy --carry-forward-status no longer copies old evidence)",
    )
    parser.add_argument(
        "--status-prefill-json",
        help="JSON file containing current domain preflight statuses; overrides the skip prefill",
    )
    parser.add_argument(
        "--audit-workflow-status",
        help="Optional status line for an Audit workflow section in the inserted snapshot",
    )
    args = parser.parse_args()

    now = datetime.now(timezone.utc)
    date_str = args.date or now.strftime("%Y-%m-%d")
    raw_time_label = args.time_label or now.strftime("%H:%M UTC")
    time_label = normalize_time_label(raw_time_label)

    if not time_label:
        print("❌ Time label resolved to empty value after normalization", file=sys.stderr)
        return 1

    path = Path(args.file)
    if not path.exists():
        print(f"❌ File not found: {path}", file=sys.stderr)
        return 1

    text = path.read_text(encoding="utf-8")
    marker = f"## Daily Audit Snapshot — {date_str}"
    if marker in text and not args.force:
        print(f"ℹ️ Snapshot already exists for {date_str}; skipped (use --force to override)")
        return 0

    status_prefill: dict[str, str] | None = None
    if args.status_prefill_json:
        try:
            status_prefill = load_status_prefill_json(args.status_prefill_json)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            print(f"❌ Could not load status prefill JSON: {exc}", file=sys.stderr)
            return 2
        print("ℹ️ Status prefill loaded from domain preflight JSON")
    elif args.domain_preflights_skipped:
        status_prefill = dict.fromkeys(REQUIRED_SECTIONS, SKIPPED_STATUS)
        print("ℹ️ Status prefill marks skipped domain checks as not assessed")

    separator = "\n---\n\n"
    first_sep_idx = text.find(separator)
    if first_sep_idx == -1:
        print("❌ Could not find top-level separator '\n---\n\n' in target file", file=sys.stderr)
        return 2

    insert_at = first_sep_idx + len(separator)
    snapshot = build_snapshot_block(
        date_str=date_str,
        time_label=time_label,
        status_prefill=status_prefill,
        audit_workflow_status=args.audit_workflow_status,
    )
    pass_count = len(list(SNAPSHOT_HEADING.finditer(text))) + 1
    updated = text[:insert_at] + snapshot + text[insert_at:]
    updated = update_header(updated, date_str=date_str, pass_count=pass_count)

    path.write_text(updated, encoding="utf-8")
    print(f"✅ Inserted snapshot scaffold for {date_str} ({time_label}) into {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
