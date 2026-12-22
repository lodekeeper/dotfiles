#!/usr/bin/env python3
import argparse
import base64
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

OWNER_SELF = "lodekeeper"
GH_ACCESS_GUARD = "/home/openclaw/.openclaw/workspace/scripts/github/check-github-access.sh"
BACKLOG_EXPECTED_HEADER = "# BACKLOG"

# GitHub reactions API path fragment per checklist item kind. A ":eyes: ack"
# (requested by Marko L, 2026-08-25) is posted the moment the sweep first
# surfaces a comment, mirroring the Discord "picked it up" reaction so humans
# can see it was received. PR review *bodies* (kind "review_body") are pull
# request reviews, which have NO reactions endpoint in the GitHub API, so they
# are intentionally absent here and silently skipped.
REACTABLE_KIND_PATHS = {
    "review": "pulls/comments",  # inline PR review comment
    "issue": "issues/comments",  # issue / PR conversation comment
}


def bail_if_github_suspended(silent_signal: str = "HEARTBEAT_OK") -> None:
    """Pre-flight guard: short-circuit cleanly when GitHub access is gone.

    Calls the cached access guard; on exit code 2 (suspended) prints the
    given silent signal and exits 0 so cron callers handle it as a no-op.
    """
    try:
        result = subprocess.run([GH_ACCESS_GUARD], capture_output=True, text=True, timeout=20)
    except Exception:
        return
    if result.returncode == 2:
        print(silent_signal)
        sys.exit(0)
CHECKLIST_RESERVED_KEYS = {"version", "items", "updatedAt"}
HANDLED_STATUS_RE = re.compile(r"^\s*-\s+\*\*Status:\*\*\s*(?:✅\s*)?(?:Addressed|Done|Closed|Handled)\b", re.IGNORECASE)
HANDLED_HEADING_RE = re.compile(
    r"^###\s+(?:✅|.*(?:\s+—\s+|\s+-\s+)(?:DONE|REPLIED|ANSWERED|CLOSED|HANDLED)\b)",
    re.IGNORECASE,
)
LINE_HANDLED_MARKER_RE = re.compile(
    r"^\s*-\s+\*\*\s*(?:✅\s*)?(?:"
    r"DONE\b.*|"
    r"Update\b.*(?:REPLIED|ANSWERED|DONE)|"
    r"Decision\b.*(?:NO reply|nothing to reply)|"
    r"Immediate fix applied\b.*|"
    r"Fix applied\b.*"
    r")",
    re.IGNORECASE,
)
EXPLICIT_HANDLED_TEXT_RE = re.compile(
    r"\b(?:already handled|already answered|nothing new to answer|nothing new to answer or clear|marked checklist item|no remaining .* notification threads|thread is already fully handled|currently clean)\b",
    re.IGNORECASE,
)


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def run_gh_json(args: List[str], retries: int = 4) -> Any:
    import time
    cmd = ["gh", "api"] + args
    last_err = None
    for attempt in range(retries):
        try:
            out = subprocess.check_output(cmd, text=True, stderr=subprocess.PIPE)
            return json.loads(out)
        except subprocess.CalledProcessError as e:
            last_err = e
            stderr = (e.stderr or "").lower()
            stdout = (e.output or "").lower()
            is_transient = (
                "bad credentials" in stderr
                or "401" in stderr
                or "502" in stderr
                or "503" in stderr
                or "504" in stderr
                or "502" in stdout
                or "unicorn" in stdout
            )
            if is_transient and attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            raise
    raise last_err


def run_gh_paginated_items(endpoint: str, retries: int = 4) -> List[Dict[str, Any]]:
    """Fetch every item from a paginated GitHub collection endpoint."""
    import time

    cmd = ["gh", "api", "--paginate", endpoint, "--jq", ".[] | @base64"]
    last_err = None
    for attempt in range(retries):
        try:
            out = subprocess.check_output(cmd, text=True, stderr=subprocess.PIPE)
            items: List[Dict[str, Any]] = []
            for line in out.splitlines():
                line = line.strip()
                if not line:
                    continue
                decoded = base64.b64decode(line).decode("utf-8")
                item = json.loads(decoded)
                if isinstance(item, dict):
                    items.append(item)
            return items
        except subprocess.CalledProcessError as e:
            last_err = e
            stderr = (e.stderr or "").lower()
            stdout = (e.output or "").lower()
            is_transient = (
                "bad credentials" in stderr
                or "401" in stderr
                or "502" in stderr
                or "503" in stderr
                or "504" in stderr
                or "502" in stdout
                or "unicorn" in stdout
            )
            if is_transient and attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            raise
    raise last_err


_PR_AUTHOR_CACHE: Dict[str, str] = {}
_SELF_MENTION_RE = re.compile(r"@lodekeeper\b", re.IGNORECASE)

# (owner prefix, lowercased login) pairs whose comments are never actionable.
# CLAassistant is a plain User account (no [bot] suffix), so the bot check misses it.
# Nico 2026-12-11 (DM) and again 2026-12-15 (#347 msg 18181): nothing to sign,
# ignore the CLA bot spam on ChainSafe repos.
IGNORED_COMMENT_AUTHORS = (
    ("chainsafe/", "claassistant"),
)


def is_ignored_comment_author(repo: str, login: str) -> bool:
    repo_l = (repo or "").lower()
    login_l = (login or "").lower()
    return any(repo_l.startswith(prefix) and login_l == who for prefix, who in IGNORED_COMMENT_AUTHORS)


def fetch_pr_author(repo: str, number: int) -> str:
    key = f"{repo}#{number}"
    if key not in _PR_AUTHOR_CACHE:
        try:
            out = subprocess.check_output(
                ["gh", "api", f"repos/{repo}/issues/{number}", "--jq", ".user.login"],
                text=True,
                stderr=subprocess.PIPE,
            )
            _PR_AUTHOR_CACHE[key] = out.strip().lower()
        except Exception:
            _PR_AUTHOR_CACHE[key] = ""
    return _PR_AUTHOR_CACHE[key]


def should_ack_eyes(comment: Dict[str, Any], repo: str, number: int, own_review_ids: set) -> bool:
    """Only ack comments meant for the keeper, never bots or other people's side conversations.

    Acking every comment the sweep surfaces was perceived as spam (#10391, 2026-10-14).
    """
    user = comment.get("user") or {}
    login = (user.get("login") or "").lower()
    if user.get("type") == "Bot" or login.endswith("[bot]"):
        return False
    if _SELF_MENTION_RE.search(comment.get("body") or ""):
        return True
    if comment.get("in_reply_to_id") in own_review_ids:
        return True
    return fetch_pr_author(repo, number) == OWNER_SELF


def react_ack_eyes(repo: str, kind: str, comment_id: int, retries: int = 3) -> bool:
    """Best-effort :eyes: reaction on a freshly picked-up GitHub comment.

    Mirrors the Discord "picked it up" ack (requested by Marko L, 2026-08-25):
    react with :eyes: the first time the sweep surfaces a new actionable comment
    so humans can tell the keeper received it. Idempotent on GitHub's side — a
    repeat POST returns the existing reaction (200) rather than duplicating.
    Returns True when the reaction was created/confirmed, False otherwise
    (unreactable kind, or the call failed after retries). Never raises: an ack
    failure must not abort the sweep.
    """
    import time

    path = REACTABLE_KIND_PATHS.get(kind)
    if not path:
        return False
    endpoint = f"repos/{repo}/{path}/{comment_id}/reactions"
    cmd = ["gh", "api", "-X", "POST", endpoint, "-f", "content=eyes"]
    for attempt in range(retries):
        try:
            subprocess.check_output(cmd, text=True, stderr=subprocess.PIPE)
            return True
        except subprocess.CalledProcessError as e:
            stderr = (e.stderr or "").lower()
            is_transient = any(s in stderr for s in ("502", "503", "504", "timeout", "bad credentials", "401"))
            if is_transient and attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            return False
        except Exception:
            return False
    return False


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # write then rename, so a concurrent reader never sees a half-written file
    tmp = path.with_name(f"{path.name}.sweep-{os.getpid()}.tmp")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
    os.replace(tmp, path)


TERMINAL_CHECKLIST_STATUSES = {"done", "closed", "handled"}


def merge_concurrent_checklist_updates(checklist: Dict[str, Any], on_disk: Dict[str, Any]) -> int:
    """Keep updates other sessions wrote to the checklist while this sweep ran.

    The sweep loads the checklist at start and writes it back at the end. Topic sessions mark items done in
    between, and a plain write-back reverted those to open (2026-12-22: four #11326 items marked done at 10:47Z
    were open again after the 10:57Z sweep). The sweep never reopens a terminal item, so a terminal status on
    disk always wins over an open one in memory, and items only present on disk are kept. Returns the number of
    items taken from disk.
    """
    disk_items = on_disk.get("items") if isinstance(on_disk, dict) else None
    if not isinstance(disk_items, dict):
        return 0
    items = checklist.setdefault("items", {})
    merged = 0
    for key, disk_item in disk_items.items():
        if not isinstance(disk_item, dict):
            continue
        mem_item = items.get(key)
        if mem_item is None:
            items[key] = disk_item
            merged += 1
        elif mem_item.get("status") == "open" and disk_item.get("status") in TERMINAL_CHECKLIST_STATUSES:
            for field in ("status", "doneAt", "doneReason", "closedAt", "handledAt"):
                if field in disk_item:
                    mem_item[field] = disk_item[field]
            merged += 1
    return merged


def parse_thread_key_from_subject_url(subject_url: str) -> Tuple[str, int, str]:
    # e.g. https://api.github.com/repos/ChainSafe/lodestar/pulls/8739
    #      https://api.github.com/repos/ChainSafe/lodestar/issues/9228
    m = re.search(r"/repos/([^/]+/[^/]+)/(pulls|issues)/(\d+)$", subject_url)
    if not m:
        raise ValueError(f"Not a PR/Issue URL: {subject_url}")
    kind = "pr" if m.group(2) == "pulls" else "issue"
    return m.group(1), int(m.group(3)), kind


def extract_handled_ids_from_text(text: str, *, include_review_shorthand: bool = True) -> set[int]:
    handled = set()
    for m in re.findall(r"issuecomment-(\d+)", text):
        handled.add(int(m))
    for m in re.findall(r"discussion_r(\d+)", text):
        handled.add(int(m))
    for m in re.findall(r"/pulls/comments/(\d+)", text):
        handled.add(int(m))
    for m in re.findall(r"pullrequestreview-(\d+)", text):
        handled.add(int(m))
    for m in re.findall(r"\b(?:checklist item|comment(?: id)?|review(?: body)? id)\s*`?(\d{6,})`?", text, re.IGNORECASE):
        handled.add(int(m))
    # Own shorthand for a review-comment id in backlog prose, e.g. "nflaig `r3823704385`"
    # or "Replied in-thread: `r3824124538`" — backtick-wrapped to avoid matching stray
    # prose like "in r2 of the loop".
    if include_review_shorthand:
        for m in re.findall(r"`r(\d{6,})`", text):
            handled.add(int(m))
    return handled


def extract_line_handled_ids(line: str) -> set[int]:
    """Extract only IDs explicitly resolved by a single handled-marker line.

    A whole backlog section can mention both incoming review IDs and later reply
    IDs. For line-level DONE/fix markers, avoid the loose `` `r123...` ``
    shorthand because it is often the ID of our reply, not the original checklist
    item. Bare numeric IDs are accepted only when the line clearly talks about
    marking checklist status.
    """
    handled = extract_handled_ids_from_text(line, include_review_shorthand=False)
    if re.search(r"\b(?:checklist|status)\b", line, re.IGNORECASE) and re.search(
        r"\b(?:done|handled|closed|hand-set|marked|set)\b",
        line,
        re.IGNORECASE,
    ):
        for m in re.findall(r"`(\d{6,})`", line):
            handled.add(int(m))
    return handled


def extract_handled_ids_from_backlog(backlog_text: str) -> set[int]:
    handled = set()
    section_lines: List[str] = []
    section_handled = False

    def flush_section() -> None:
        nonlocal handled, section_lines, section_handled
        if section_handled and section_lines:
            handled.update(extract_handled_ids_from_text("\n".join(section_lines)))

    for line in backlog_text.splitlines():
        if EXPLICIT_HANDLED_TEXT_RE.search(line) or LINE_HANDLED_MARKER_RE.match(line):
            handled.update(extract_line_handled_ids(line))

        if line.startswith("### "):
            flush_section()
            section_lines = [line]
            section_handled = bool(HANDLED_HEADING_RE.match(line))
            continue

        section_lines.append(line)
        if HANDLED_STATUS_RE.match(line) or LINE_HANDLED_MARKER_RE.match(line):
            section_handled = True

    flush_section()
    return handled


def backlog_has_corruption_guard(backlog_text: str) -> bool:
    """Detect structurally broken BACKLOG.md (e.g. the 92fa6d55 0-byte truncation).

    Deliberately structural, not a phrase match: a standing cautionary banner
    ("DO NOT ACT ON ENTRIES BELOW...") is meant to persist in this file
    permanently after a recovery, and must not itself keep tripping this guard.
    """
    stripped = backlog_text.strip()
    if not stripped:
        return True
    return not stripped.startswith(BACKLOG_EXPECTED_HEADER)


TOPIC_TAG_RE = re.compile(r"\[topic:(\d+)\]")
PR_ISSUE_URL_RE = re.compile(r"https://github\.com/([^/\s]+/[^/\s]+)/(?:pull|issues)/(\d+)")
# Matches the plain-text 'owner/repo PR #N' / 'owner/repo Issue #N' / 'owner/repo#N'
# convention used in BACKLOG.md '### ' headings themselves (no URL present there).
HEADING_REPO_REF_RE = re.compile(r"([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)(?:\s+(?:PR|Issue))?\s*#(\d+)")


def extract_topic_routes_from_backlog(backlog_text: str) -> Dict[str, str]:
    """Map 'owner/repo#number' -> topic id, from BACKLOG.md '### ... [topic:ID]' sections.

    A section is delimited by a top-level '### ' heading line; the topic id (if any)
    comes from a '[topic:ID]' tag on that heading. Routes are collected both from the
    heading line itself (the common 'owner/repo PR #N [topic:ID]' convention, which
    never contains a full URL) and from any GitHub PR/issue URL found in the section
    body (typically a '**PR/Issue:**' line).
    """
    routes: Dict[str, str] = {}
    current_topic: str | None = None
    for line in backlog_text.splitlines():
        if line.startswith("### "):
            m = TOPIC_TAG_RE.search(line)
            current_topic = m.group(1) if m else None
            if current_topic:
                for repo, number in HEADING_REPO_REF_RE.findall(line):
                    routes[f"{repo}#{number}"] = current_topic
            continue
        if current_topic is None:
            continue
        for repo, number in PR_ISSUE_URL_RE.findall(line):
            routes[f"{repo}#{number}"] = current_topic
    return routes


def normalize_state(state: Dict[str, Any]) -> Dict[str, Any]:
    state.setdefault("version", 2)
    state.setdefault("prs", {})
    state.setdefault("updatedAt", utc_now_iso())
    return state


def parse_legacy_checklist_key(key: str) -> Dict[str, Any] | None:
    m = re.match(r"^(?P<repo>[^#]+/[^#]+)#(?P<pr>\d+):(?P<suffix>.+)$", key)
    if not m:
        return None
    suffix = m.group("suffix")
    id_match = re.search(r"(\d+)$", suffix)
    if not id_match:
        return None

    kind = "legacy"
    if suffix.startswith("review-body:"):
        kind = "review_body"
    elif suffix.startswith("issue:"):
        kind = "issue"
    elif suffix.startswith("review:") or suffix.startswith("r"):
        kind = "review"

    return {
        "repo": m.group("repo"),
        "pr": int(m.group("pr")),
        "kind": kind,
        "id": int(id_match.group(1)),
    }


def normalize_checklist(checklist: Dict[str, Any]) -> Dict[str, Any]:
    checklist.setdefault("version", 1)
    items = checklist.setdefault("items", {})
    checklist.setdefault("updatedAt", utc_now_iso())

    # Legacy handled entries were historically stored at the checklist top level
    # in two formats:
    #   1. "ChainSafe/lodestar#9221:review-body:4169103826" (old structured key)
    #   2. "4726747119" (bare numeric comment ID, written by earlier sweep runs)
    # Migrate/overlay those statuses into the numeric items map so already-handled
    # reminders do not get resurfaced as open entries forever.
    for key, legacy in list(checklist.items()):
        if key in CHECKLIST_RESERVED_KEYS or not isinstance(legacy, dict):
            continue

        parsed = parse_legacy_checklist_key(key)
        # Fallback: bare numeric top-level key (comment ID written directly)
        if not parsed and key.isdigit():
            legacy_status = str(legacy.get("status") or "").lower()
            if legacy_status in {"handled", "done", "closed"}:
                comment_id = int(key)
                item = items.get(key)
                if item and item.get("status") == "open":
                    if legacy_status == "closed":
                        item["status"] = "closed"
                    elif legacy_status == "done":
                        item["status"] = "done"
                        if legacy.get("doneAt"):
                            item.setdefault("doneAt", legacy["doneAt"])
                        if legacy.get("doneReason"):
                            item.setdefault("doneReason", legacy["doneReason"])
                    else:
                        item["status"] = "handled"
            continue

        if not parsed:
            continue

        legacy_status = str(legacy.get("status") or "").lower()
        if legacy_status not in {"handled", "done", "closed"}:
            continue

        item = items.setdefault(
            str(parsed["id"]),
            {
                "id": parsed["id"],
                "repo": parsed["repo"],
                "pr": parsed["pr"],
                "kind": parsed["kind"],
            },
        )
        item.setdefault("id", parsed["id"])
        item.setdefault("repo", parsed["repo"])
        item.setdefault("pr", parsed["pr"])
        item.setdefault("kind", parsed["kind"])

        if legacy_status == "closed":
            item["status"] = "closed"
            if legacy.get("closed_at") is not None:
                item["closed_at"] = legacy.get("closed_at")
            if legacy.get("close_reason"):
                item["close_reason"] = legacy.get("close_reason")
        elif legacy_status == "done":
            item["status"] = "done"
            if legacy.get("handled_at"):
                item.setdefault("doneAt", legacy.get("handled_at"))
        else:
            item["status"] = "handled"
            if legacy.get("handled_at"):
                item.setdefault("handledAt", legacy.get("handled_at"))

        if legacy.get("note"):
            item.setdefault("note", legacy.get("note"))
        if legacy.get("action"):
            item.setdefault("action", legacy.get("action"))

    return checklist


def fetch_notifications() -> List[Dict[str, Any]]:
    data = run_gh_paginated_items("notifications?participating=true&per_page=100")
    out = []
    for n in data:
        try:
            unread = bool(n.get("unread"))
            updated = n.get("updated_at")
            last_read = n.get("last_read_at")
            has_new = unread or (updated and last_read and updated > last_read)
            if not has_new:
                continue
            subj = n.get("subject", {})
            if subj.get("type") not in ("PullRequest", "Issue"):
                continue
            out.append(
                {
                    "thread_id": str(n.get("id")),
                    "title": subj.get("title"),
                    "url": subj.get("url"),
                    "updated_at": updated,
                    "reason": n.get("reason"),
                }
            )
        except Exception:
            continue
    return out


INVOLVES_BACKSTOP_HOURS = 24


BACKSTOP_REPOS = ("ChainSafe/lodestar",)


def fetch_involved_threads(known_threads: set, hours: float = INVOLVES_BACKSTOP_HOURS) -> List[Dict[str, Any]]:
    """Backstop for comments GitHub never surfaced as a notification update.

    On 2026-12-02 two @lodekeeper inline mentions on lodestar#10732 never advanced
    the (already unread) notification thread's updated_at, so the per-thread skip
    below never refetched it and both comments went unanswered. The search API's
    issue updated_at does advance on every comment, so threads that involve us and
    changed recently are merged in here.
    """
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        data = run_gh_json(
            ["-X", "GET", "search/issues", "-f", f"q=involves:{OWNER_SELF} updated:>={since}", "-f", "per_page=100"]
        )
    except subprocess.CalledProcessError as e:
        stderr_last_line = (e.stderr or "").strip().splitlines()[-1:] or [""]
        print(f"WARN: involves backstop search failed: {stderr_last_line[0]}", file=sys.stderr)
        return []
    out = []
    for it in (data or {}).get("items", []):
        api_url = it.get("url") or ""
        if it.get("pull_request"):
            api_url = api_url.replace("/issues/", "/pulls/")
        out.append(
            {
                "thread_id": None,
                "title": it.get("title"),
                "url": api_url,
                "updated_at": it.get("updated_at"),
                "reason": "involves-backstop",
            }
        )
    # Search doesn't index review-comment mentions (lodestar#10732 never matched
    # involves/mentions/commenter/reviewed-by), so also take recently updated PRs in
    # our main repos that we've already been involved in.
    for repo in BACKSTOP_REPOS:
        try:
            pulls = run_gh_json(
                ["-X", "GET", f"repos/{repo}/pulls", "-f", "state=all", "-f", "sort=updated",
                 "-f", "direction=desc", "-f", "per_page=100"]
            )
        except subprocess.CalledProcessError as e:
            stderr_last_line = (e.stderr or "").strip().splitlines()[-1:] or [""]
            print(f"WARN: {repo} recent-PR backstop failed: {stderr_last_line[0]}", file=sys.stderr)
            continue
        for pr in pulls or []:
            if str(pr.get("updated_at") or "") < since:
                break
            if f"{repo}#{pr.get('number')}" not in known_threads:
                continue
            out.append(
                {
                    "thread_id": None,
                    "title": pr.get("title"),
                    "url": f"https://api.github.com/repos/{repo}/pulls/{pr.get('number')}",
                    "updated_at": pr.get("updated_at"),
                    "reason": "recent-pr-backstop",
                }
            )
    return out


def merge_threads(notifications: List[Dict[str, Any]], involved: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Union by thread URL, keeping the newest updated_at so a stale notification can't mask new comments."""
    by_url: Dict[str, Dict[str, Any]] = {}
    for n in notifications + involved:
        url = n.get("url")
        if not url:
            continue
        cur = by_url.get(url)
        if cur is None or str(n.get("updated_at") or "") > str(cur.get("updated_at") or ""):
            by_url[url] = n
    return list(by_url.values())


def thread_unchanged_since_last_fetch(pr_state: Dict[str, Any], notif_updated_at: Any) -> bool:
    """True when the notification thread hasn't advanced since the last successful fetch.

    GitHub timestamps are fixed-width ISO-8601 UTC (`...Z`), so string comparison
    orders them correctly. A missing value on either side means "fetch".
    """
    last = pr_state.get("last_fetched_notif_updated_at")
    if not last or not notif_updated_at:
        return False
    return str(notif_updated_at) <= str(last)


NOTIF_SETTLE_SECONDS = 300


def notif_activity_settled(notif_updated_at: Any, now_dt: dt.datetime | None = None) -> bool:
    """True when the thread's latest activity is old enough to trust a fetch as complete."""
    if not notif_updated_at:
        return False
    try:
        updated = dt.datetime.fromisoformat(str(notif_updated_at).replace("Z", "+00:00"))
    except ValueError:
        return False
    now_dt = now_dt or dt.datetime.now(dt.timezone.utc)
    return (now_dt - updated).total_seconds() >= NOTIF_SETTLE_SECONDS


def fetch_thread_comments(
    repo: str, number: int, kind: str
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    # For PRs: fetch inline review comments, issue-style thread comments, and review bodies.
    # For Issues: only the issue-style thread comments exist.
    review: List[Dict[str, Any]] = []
    review_bodies: List[Dict[str, Any]] = []
    if kind == "pr":
        review = run_gh_paginated_items(f"repos/{repo}/pulls/{number}/comments?per_page=100")
        # Review bodies: only count reviews that have a non-empty body (pure approvals
        # without a comment have body == "" and are not actionable as comments).
        raw_reviews = run_gh_paginated_items(f"repos/{repo}/pulls/{number}/reviews?per_page=100")
        for r in raw_reviews:
            body = (r.get("body") or "").strip()
            if not body:
                continue
            review_bodies.append(
                {
                    "id": r.get("id"),
                    "user": r.get("user") or {},
                    "html_url": r.get("html_url"),
                    "created_at": r.get("submitted_at"),
                    "body": body,
                }
            )
    issue = run_gh_paginated_items(f"repos/{repo}/issues/{number}/comments?per_page=100")
    return review, issue, review_bodies


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", default="/home/openclaw/gh-notif-state.json")
    ap.add_argument("--checklist", default="/home/openclaw/gh-notif-checklist.json")
    ap.add_argument("--backlog", default="/home/openclaw/.openclaw/workspace/BACKLOG.md")
    ap.add_argument(
        "--allow-corrupted-backlog",
        action="store_true",
        help="Allow using handled IDs from a backlog file marked corrupted/under recovery",
    )
    ap.add_argument("--remind-hours", type=float, default=12.0)
    ap.add_argument(
        "--no-ack-reaction",
        action="store_true",
        help="Disable the :eyes: ack reaction on newly picked-up GitHub comments",
    )
    args = ap.parse_args()
    ack_enabled = not args.no_ack_reaction

    bail_if_github_suspended("HEARTBEAT_OK")

    state_path = Path(args.state)
    checklist_path = Path(args.checklist)
    backlog_path = Path(args.backlog)

    state = normalize_state(load_json(state_path, {}))
    checklist = normalize_checklist(load_json(checklist_path, {}))

    backlog_text = backlog_path.read_text() if backlog_path.exists() else ""
    if backlog_has_corruption_guard(backlog_text) and not args.allow_corrupted_backlog:
        print(
            f"{backlog_path} is marked corrupted/under recovery; "
            "ignoring backlog-derived handled IDs and topic routes for this sweep.",
            file=sys.stderr,
        )
        handled_ids = set()
        topic_routes: Dict[str, str] = {}
    else:
        handled_ids = extract_handled_ids_from_backlog(backlog_text)
        topic_routes = extract_topic_routes_from_backlog(backlog_text)

    # Auto-mark from backlog done entries
    now = utc_now_iso()
    for sid, item in checklist["items"].items():
        if item.get("status") == "open" and int(sid) in handled_ids:
            item["status"] = "done"
            item["doneAt"] = now
            item["doneReason"] = "backlog-done-link"

    notifications = merge_threads(fetch_notifications(), fetch_involved_threads(set(state["prs"].keys())))

    actionable_new = []
    actionable_reminders = []
    ack_count = 0

    for n in notifications:
        try:
            repo, pr, kind = parse_thread_key_from_subject_url(n["url"])
        except Exception:
            continue

        pr_key = f"{repo}#{pr}"
        pr_state = state["prs"].setdefault(
            pr_key,
            {
                "last_review_comment_id": 0,
                "last_issue_comment_id": 0,
                "last_review_body_id": 0,
            },
        )
        # Backfill new watermark for existing state entries
        pr_state.setdefault("last_review_body_id", 0)

        # The sweep never clears thread read-state, so every never-read thread
        # stays "new" forever (296 of them on 2026-11-30, back to 2026-08).
        # Refetching all of their comments every run burned most of the hourly
        # core quota. Skip the fetch while the thread hasn't changed since the
        # last successful one.
        if thread_unchanged_since_last_fetch(pr_state, n.get("updated_at")):
            continue

        try:
            review_comments, issue_comments, review_bodies = fetch_thread_comments(repo, pr, kind)
        except subprocess.CalledProcessError as e:
            stderr_last_line = (e.stderr or "").strip().splitlines()[-1:] or [""]
            print(
                f"WARN: skipping {repo}#{pr} ({kind}) this sweep — comment fetch failed: {stderr_last_line[0]}",
                file=sys.stderr,
            )
            continue

        # Update watermark candidates
        max_review = pr_state.get("last_review_comment_id", 0)
        max_issue = pr_state.get("last_issue_comment_id", 0)
        max_review_body = pr_state.get("last_review_body_id", 0)
        topic_id = topic_routes.get(pr_key)

        own_review_ids = {
            c.get("id") for c in review_comments if ((c.get("user") or {}).get("login") or "").lower() == OWNER_SELF
        }

        for c in review_comments:
            cid = int(c["id"])
            max_review = max(max_review, cid)
            author = (c.get("user") or {}).get("login", "")
            if author.lower() == OWNER_SELF or is_ignored_comment_author(repo, author):
                continue

            item = checklist["items"].get(str(cid))
            if item is None and cid > int(pr_state.get("last_review_comment_id", 0)):
                item = {
                    "id": cid,
                    "repo": repo,
                    "pr": pr,
                    "kind": "review",
                    "author": author,
                    "url": c.get("html_url"),
                    "createdAt": c.get("created_at"),
                    "status": "open",
                    "firstSeenAt": now,
                    "lastSeenAt": now,
                    "reportedCount": 0,
                    "topicId": topic_id,
                }
                checklist["items"][str(cid)] = item
                actionable_new.append(item)
                if ack_enabled and should_ack_eyes(c, repo, pr, own_review_ids) and react_ack_eyes(repo, "review", cid):
                    item["ackedAt"] = now
                    ack_count += 1
            elif item is not None:
                item["lastSeenAt"] = now

        for c in issue_comments:
            cid = int(c["id"])
            max_issue = max(max_issue, cid)
            author = (c.get("user") or {}).get("login", "")
            if author.lower() == OWNER_SELF or is_ignored_comment_author(repo, author):
                continue

            item = checklist["items"].get(str(cid))
            if item is None and cid > int(pr_state.get("last_issue_comment_id", 0)):
                item = {
                    "id": cid,
                    "repo": repo,
                    "pr": pr,
                    "kind": "issue",
                    "author": author,
                    "url": c.get("html_url"),
                    "createdAt": c.get("created_at"),
                    "status": "open",
                    "firstSeenAt": now,
                    "lastSeenAt": now,
                    "reportedCount": 0,
                    "topicId": topic_id,
                }
                checklist["items"][str(cid)] = item
                actionable_new.append(item)
                if ack_enabled and should_ack_eyes(c, repo, pr, own_review_ids) and react_ack_eyes(repo, "issue", cid):
                    item["ackedAt"] = now
                    ack_count += 1
            elif item is not None:
                item["lastSeenAt"] = now

        for c in review_bodies:
            cid = int(c["id"])
            max_review_body = max(max_review_body, cid)
            author = (c.get("user") or {}).get("login", "")
            if author.lower() == OWNER_SELF or is_ignored_comment_author(repo, author):
                continue

            item = checklist["items"].get(str(cid))
            if item is None and cid > int(pr_state.get("last_review_body_id", 0)):
                item = {
                    "id": cid,
                    "repo": repo,
                    "pr": pr,
                    "kind": "review_body",
                    "author": author,
                    "url": c.get("html_url"),
                    "createdAt": c.get("created_at"),
                    "status": "open",
                    "firstSeenAt": now,
                    "lastSeenAt": now,
                    "reportedCount": 0,
                    "topicId": topic_id,
                }
                checklist["items"][str(cid)] = item
                actionable_new.append(item)
            elif item is not None:
                item["lastSeenAt"] = now

        pr_state["last_review_comment_id"] = max_review
        pr_state["last_issue_comment_id"] = max_issue
        pr_state["last_review_body_id"] = max_review_body
        # Record the listing's updated_at (not `now`): any comment posted after the
        # listing bumps the thread past this value and forces a refetch next run.
        # Only stamp once the activity has settled, so a comments API lagging the
        # notification listing can't hide a just-posted comment behind the skip.
        if notif_activity_settled(n.get("updated_at")):
            pr_state["last_fetched_notif_updated_at"] = n["updated_at"]

    # Reminder for stale open entries (to avoid misses), throttled
    remind_delta = dt.timedelta(hours=float(args.remind_hours))
    now_dt = dt.datetime.now(dt.timezone.utc)
    for item in checklist["items"].values():
        if item.get("status") != "open":
            continue
        routed_topic = topic_routes.get(f"{item.get('repo')}#{item.get('pr')}")
        if routed_topic:
            item["topicId"] = routed_topic
        last_reported = item.get("lastReportedAt")
        if not last_reported:
            continue
        try:
            lr = dt.datetime.fromisoformat(last_reported.replace("Z", "+00:00"))
        except Exception:
            continue
        if now_dt - lr >= remind_delta:
            actionable_reminders.append(item)

    # stamp reported metadata
    for item in actionable_new + actionable_reminders:
        item["lastReportedAt"] = now
        item["reportedCount"] = int(item.get("reportedCount", 0)) + 1

    state["updatedAt"] = now
    checklist["updatedAt"] = now

    # Snapshot open items (id -> reportedCount) so the next run can tell whether
    # the open set is genuinely unchanged, instead of an agent re-deriving that by
    # hand via checklist + BACKLOG cross-reference every cycle — see
    # reference_gh_notif_checklist_mechanics memory: an identical 8-item open set
    # got manually re-verified 3 cron cycles running (2026-07-25 10:32/10:47/11:06
    # UTC) before this was added.
    merge_concurrent_checklist_updates(checklist, load_json(checklist_path, {}))
    open_items_snapshot = {
        sid: it.get("reportedCount", 0) for sid, it in checklist["items"].items() if it.get("status") == "open"
    }
    open_items_unchanged = open_items_snapshot == state.get("lastOpenItemsSnapshot", {})
    state["lastOpenItemsSnapshot"] = open_items_snapshot

    save_json(state_path, state)
    save_json(checklist_path, checklist)

    # Always-on diagnostic: makes "checklist open-item count" a free byproduct of
    # every run instead of a separate manual/live-audit step. A large raw GitHub
    # unread-notification count is NOT a dedup signal this script maintains (it
    # never clears thread read-state) — see reference_gh_notif_checklist_mechanics
    # memory, confirmed independently 6 times. This line lets that be checked at a
    # glance instead of re-derived.
    open_count = len(open_items_snapshot)
    unchanged_note = " (unchanged since last run)" if open_items_unchanged and open_count > 0 else ""
    ack_note = f"; :eyes: acked {ack_count} new" if ack_count else ""
    print(f"[diag] checklist open items: {open_count}{unchanged_note}{ack_note}", file=sys.stderr)

    if not actionable_new and not actionable_reminders:
        print("HEARTBEAT_OK")
        return 0

    # concise summary output for cron delivery
    def route_suffix(item: Dict[str, Any]) -> str:
        topic_id = item.get("topicId")
        return f" [topic:{topic_id}]" if topic_id else " [UNROUTED]"

    print("GitHub notifications check complete.\n")
    if actionable_new:
        print(f"New actionable PR comments: {len(actionable_new)}")
        # No slice cap: the printed list is the routing source for the cron
        # agent, so silently dropping items past a fixed count would leave
        # them stamped reportedCount>=1 (already "reported") but never
        # routed/nudged. See BACKLOG 2026-09-28 for the incident that
        # surfaced this (20 items, only 12 printed).
        for item in actionable_new:
            print(f"- {item['repo']}#{item['pr']} [{item['kind']}] by {item['author']} — {item['url']}{route_suffix(item)}")
    if actionable_reminders:
        print("\nOpen comment reminders (still unhandled):")
        for item in actionable_reminders:
            print(f"- {item['repo']}#{item['pr']} [{item['kind']}] by {item['author']} — {item['url']}{route_suffix(item)}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
