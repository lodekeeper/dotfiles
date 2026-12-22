#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

SCRIPT = Path(__file__).with_name("github_notifications_sweep.py")

spec = importlib.util.spec_from_file_location("github_notifications_sweep", SCRIPT)
module = importlib.util.module_from_spec(spec)
assert spec is not None and spec.loader is not None
sys.modules[spec.name] = module
spec.loader.exec_module(module)

sample = """# BACKLOG

### 🟡 Still-open PR with completed subthread
- **Source:** two review comments: `discussion_r3791626607` and `discussion_r3791626654`.
- **Status:** Awaiting nflaig on a separate follow-up.
- **DONE 2026-08-16:** Replied to both: codex `r3791641676`, nflaig `r3791641702`. Still awaiting the broader decision.

### 🟡 Unanswered review thread
- **Source:** review comment `discussion_r3791700001`, no reply yet.
- **Status:** Awaiting reply.

### 🟢 gh-notif checklist auto-done detection doesn't match real BACKLOG convention — 4 stuck items fixed manually
- **Source:** stale checklist items `pullrequestreview-5068622066`, `pullrequestreview-5068639907`, `issuecomment-5477544405`, and `issuecomment-5477611017`.
- **Immediate fix applied:** hand-set `status: done` directly in `/home/openclaw/gh-notif-checklist.json` for `5068622066`, `5068639907`, `5477544405`, `5477611017`.

### 🟢 Terminal issue response — DONE
- **Source:** incoming issue comment `issuecomment-5434632052`.
- **Status:** Done — reply posted and no follow-up remains.
"""

handled = module.extract_handled_ids_from_backlog(sample)

assert {5068622066, 5068639907, 5477544405, 5477611017, 5434632052} <= handled
# Since aad5fd3 (2026-09-10) a body-level DONE bullet marks its whole section
# handled, not only the IDs on its own line: a completion noted only as
# "- **✅ DONE ...**" never closed the section's earlier comment IDs, and
# lodestar-z#495/#497 stayed stuck open. That deliberately trades precision for
# recall, so the replied-to source IDs (and the reply shorthand) count as handled.
# The original "not in handled" asserts here were never updated: they failed from
# 09-10 to 12-15 and kept every later assert in this file from running.
assert {3791626607, 3791626654, 3791641676, 3791641702} <= handled
# Precision that still holds: the handled flag resets at the next heading, and a
# section with no handled marker never leaks its IDs.
assert 3791700001 not in handled

print("OK: body DONE bullet closes its section; unmarked sections stay open")

# Regression: HANDLED_HEADING_RE's `✅\b` alternative never matched, because ✅ is
# non-word and always followed by whitespace in practice (no \w/\W transition for
# \b to fire there) — so the "### ✅ ..." convention used throughout BACKLOG.md
# (the majority convention, distinct from the 🟡/🟢 + inline "DONE" style above)
# silently never closed its checklist items. Caught 2026-09-06 when PR #10019's
# fully-resolved section left 5 checklist items stuck open.
checkmark_sample = """# BACKLOG

### ✅ Dockerfile.dev missing `packages/builder` COPY line — PR opened (#10019) [topic:50]
- **Source:** direct-mentioned lodekeeper (https://github.com/ChainSafe/lodestar/pull/10017#discussion_r3943785954).
- **✅ DONE 2026-09-06 — opened PR #10019.** Replied in-thread on r3943785954 -> `r3943809232` linking the PR.

### 🟡 Unrelated still-open item
- **Source:** discussion_r1111111111, not resolved yet.
"""
checkmark_handled = module.extract_handled_ids_from_backlog(checkmark_sample)
assert 3943785954 in checkmark_handled
assert 1111111111 not in checkmark_handled

print("OK: '### ✅ ...' heading convention correctly closes its section's ids")

# Regression: the sweep refetched every never-read thread's comments on each run
# (296 threads on 2026-11-30), which burned most of the hourly core quota. A thread
# is skipped only while its notification updated_at hasn't advanced past the value
# stamped after the last successful fetch, and the stamp is taken only once the
# activity has settled (comments API lag must not hide a just-posted comment).
import datetime as _dt

assert not module.thread_unchanged_since_last_fetch({}, "2026-11-30T20:00:00Z")
assert not module.thread_unchanged_since_last_fetch({"last_fetched_notif_updated_at": "2026-11-30T20:00:00Z"}, None)
assert module.thread_unchanged_since_last_fetch({"last_fetched_notif_updated_at": "2026-11-30T20:00:00Z"}, "2026-11-30T20:00:00Z")
assert module.thread_unchanged_since_last_fetch({"last_fetched_notif_updated_at": "2026-11-30T20:00:00Z"}, "2026-11-30T19:59:59Z")
assert not module.thread_unchanged_since_last_fetch({"last_fetched_notif_updated_at": "2026-11-30T20:00:00Z"}, "2026-11-30T20:00:01Z")

_now = _dt.datetime(2026, 11, 30, 22, 0, 0, tzinfo=_dt.timezone.utc)
assert module.notif_activity_settled("2026-11-30T21:55:00Z", _now)
assert not module.notif_activity_settled("2026-11-30T21:55:01Z", _now)
assert not module.notif_activity_settled(None, _now)
assert not module.notif_activity_settled("not-a-timestamp", _now)

print("OK: unchanged notification threads skip the comment refetch; stamps wait for settled activity")

# Nico 2026-12-11 + 2026-12-15 (#347 msg 18181): CLA bot comments on ChainSafe repos
# are spam, nothing to sign. CLAassistant is type User, so the [bot] check misses it.
assert module.is_ignored_comment_author("ChainSafe/lodestar", "CLAassistant")
assert module.is_ignored_comment_author("chainsafe/lodestar-z", "claassistant")
assert not module.is_ignored_comment_author("ChainSafe/lodestar", "nflaig")
assert not module.is_ignored_comment_author("openclaw/openclaw", "CLAassistant")
assert not module.is_ignored_comment_author("ChainSafeX/repo", "CLAassistant")

print("OK: CLAassistant comments on ChainSafe repos are ignored, nowhere else")

# 2026-12-22: the sweep loads the checklist at start and wrote it back at the end, reverting items a topic
# session marked done in between (four #11326 items done at 10:47Z were open again after the 10:57Z sweep).
import json as _json
import tempfile as _tempfile

_mem = {"items": {
    "1": {"id": 1, "status": "open", "reportedCount": 2},
    "2": {"id": 2, "status": "open"},
    "3": {"id": 3, "status": "done", "doneAt": "a", "doneReason": "sweep"},
    "5": {"id": 5, "status": "open"},
}}
_disk = {"items": {
    "1": {"id": 1, "status": "done", "doneAt": "t1", "doneReason": "replied"},
    "2": {"id": 2, "status": "open"},
    "3": {"id": 3, "status": "open"},
    "4": {"id": 4, "status": "done", "doneAt": "t4"},
}}
assert module.merge_concurrent_checklist_updates(_mem, _disk) == 2
assert _mem["items"]["1"]["status"] == "done" and _mem["items"]["1"]["doneReason"] == "replied"
assert _mem["items"]["1"]["reportedCount"] == 2
assert _mem["items"]["2"]["status"] == "open"
assert _mem["items"]["3"]["status"] == "done" and _mem["items"]["3"]["doneReason"] == "sweep"
assert _mem["items"]["4"]["status"] == "done"
assert _mem["items"]["5"]["status"] == "open"
assert module.merge_concurrent_checklist_updates(_mem, {}) == 0

with _tempfile.TemporaryDirectory() as _d:
    _p = module.Path(_d) / "checklist.json"
    module.save_json(_p, {"items": {}})
    assert _json.loads(_p.read_text()) == {"items": {}}
    assert [f.name for f in _p.parent.iterdir()] == ["checklist.json"]

print("OK: terminal statuses written by other sessions during a sweep survive its write-back")
