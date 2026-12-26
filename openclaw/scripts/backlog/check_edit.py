#!/usr/bin/env python3
"""Read-only check for a proposed backlog rewrite.

Rejects the candidate when it drops a recovery-warning line, the `# BACKLOG`
title, or an open item: a `### ` heading without ✅ in its leading icons.
Headings match exactly or by title with the leading icons stripped, so changing a
status emoji in place still passes. Each deliberate removal of an open item
needs its own `--allow-removed "<exact heading>"`.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import unicodedata

from list_statuses import CORRUPTION_GUARD_MARKERS, OPEN_HEADING_PREFIXES

BACKLOG_TITLE = "# BACKLOG"


def guard_lines(text: str) -> Counter[str]:
    return Counter(
        line for line in text.splitlines()
        if any(marker in line for marker in CORRUPTION_GUARD_MARKERS)
    )


def has_title(text: str) -> bool:
    return any(line.rstrip() == BACKLOG_TITLE for line in text.splitlines())


ITEM_PREFIX = "### "
DONE_MARK = "\u2705"  # ✅
ICON_CATEGORIES = ("So", "Sk", "Mn", "Cf")  # emoji, modifiers, variation selectors, ZWJ


def split_heading(line: str) -> tuple[str, str]:
    """Split a `### ` heading into its leading status/priority icon run and the title key."""
    body = line[len(ITEM_PREFIX):].rstrip()
    i = 0
    while i < len(body) and (body[i].isspace() or unicodedata.category(body[i]) in ICON_CATEGORIES):
        i += 1
    return body[:i], " ".join(body[i:].split())


def is_done_heading(line: str) -> bool:
    """✅ in the leading icon run, as the cleanup's `### ✅` rule; an open icon (🔄/⏳) wins."""
    icons, _ = split_heading(line)
    return DONE_MARK in icons and not any(mark in icons for mark in OPEN_HEADING_PREFIXES)


def item_headings(text: str) -> list[str]:
    # No code-fence skipping on purpose: a mis-detected fence (inline ``` span,
    # list-item fence) would hide every later heading, i.e. a false pass. A fenced
    # `### ` line can only cause a false reject, which --allow-removed covers.
    return [line.rstrip() for line in text.splitlines() if line.startswith(ITEM_PREFIX)]


def removed_open_headings(before_text: str, after_text: str, allow_removed: tuple[str, ...] = ()) -> list[str]:
    """Open `### ` headings in before whose identity is gone from after.

    Exact lines match first. The rest match by title key (leading icons stripped)
    pessimistically: done items claim done same-title headings first, then open
    items not listed in allow_removed, then allowed ones. A status change in
    place passes, and duplicate order doesn't matter.
    """
    exact = Counter(item_headings(after_text))
    unmatched = []
    for line in item_headings(before_text):
        if exact[line] > 0:
            exact[line] -= 1
        else:
            unmatched.append(line)
    open_after, done_after = Counter(), Counter()
    for line, n in exact.items():
        (done_after if is_done_heading(line) else open_after)[split_heading(line)[1]] += n
    for line in (l for l in unmatched if is_done_heading(l)):
        key = split_heading(line)[1]
        if done_after[key] > 0:
            done_after[key] -= 1
    allowed = {line.strip() for line in allow_removed}
    removed = []
    open_unmatched = [l for l in unmatched if not is_done_heading(l)]
    for line in sorted(open_unmatched, key=lambda l: l.strip() in allowed):  # unallowed first
        key = split_heading(line)[1]
        if open_after[key] > 0:
            open_after[key] -= 1
        elif done_after[key] > 0:
            done_after[key] -= 1
        else:
            removed.append(line)
    return removed


def check_edit(before: Path, after: Path, allow_removed: tuple[str, ...] = ()) -> dict:
    try:
        if not before.is_file() or not after.is_file():
            raise ValueError("Both inputs must be existing regular files")
        if before.samefile(after):
            raise ValueError("Before and after must be distinct files, not aliases")
        before_text = before.read_text(encoding="utf-8")
        after_text = after.read_text(encoding="utf-8")
    except (OSError, UnicodeError, ValueError) as exc:
        return {"ok": False, "error": str(exc)}

    original = guard_lines(before_text)
    candidate = guard_lines(after_text)
    missing = original - candidate
    # AGENTS.md: keep the `# BACKLOG` title in the live backlog (presence only, not position).
    title_lost = has_title(before_text) and not has_title(after_text)
    # Cleanup archives `### ✅` items only (2026-12-26, after two runs archived open items).
    allowance = Counter(line.strip() for line in allow_removed)
    blocked_open, allowed_open = [], []
    for line in removed_open_headings(before_text, after_text, allow_removed):
        if allowance[line.strip()] > 0:
            allowance[line.strip()] -= 1
            allowed_open.append(line)
        else:
            blocked_open.append(line)
    return {
        "ok": not missing and not title_lost and not blocked_open,
        "missingTitle": title_lost,
        "removedOpenHeadings": blocked_open,
        "allowedRemovedOpenHeadings": allowed_open,
        "beforeGuardLines": original.total(),
        "afterGuardLines": candidate.total(),
        "missingGuardLines": missing.total(),
        "missingMarkers": [
            marker for marker in CORRUPTION_GUARD_MARKERS
            if any(marker in line for line in missing)
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, required=True, help="Snapshot saved before editing")
    parser.add_argument("--after", type=Path, required=True, help="Separate proposed live-backlog content")
    parser.add_argument(
        "--allow-removed", action="append", default=[], metavar="HEADING",
        help="Exact `### ` heading line of an open item you deliberately remove (repeatable)",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = check_edit(args.before, args.after, tuple(args.allow_removed))
    if args.json:
        print(json.dumps(result, sort_keys=True))
    elif "error" in result:
        print(f"Backlog edit check failed: {result['error']}")
    elif result["ok"]:
        allowed = len(result["allowedRemovedOpenHeadings"])
        print(
            f"Backlog edit check passed ({result['beforeGuardLines']} original guard lines kept, "
            f"no open items removed{f' beyond {allowed} allowed' if allowed else ''})"
        )
    else:
        if result["missingTitle"]:
            print(f"Backlog edit rejected: the '{BACKLOG_TITLE}' title line was removed")
        if result["missingGuardLines"]:
            print(f"Backlog edit rejected: {result['missingGuardLines']} recovery-warning lines removed or changed")
        if result["removedOpenHeadings"]:
            print(
                f"Backlog edit rejected: {len(result['removedOpenHeadings'])} open (non-\u2705) items removed; "
                "archive only `### \u2705` items and keep these in the live backlog:"
            )
            for line in result["removedOpenHeadings"]:
                print(f"  {line}")
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
