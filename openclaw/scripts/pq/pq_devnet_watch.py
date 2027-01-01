#!/usr/bin/env python3
"""PQ devnet watcher: mechanical change detector for the pq-devnet-watch automation.

Read-only except for `git fetch` into the local eth-rnd-archive mirror (no working-tree
changes). Prints ONE JSON object on stdout:

  {"fire": bool, "message": str, "state": {...}}

`state` is the compact snapshot the trigger stores and passes back next run via
--prev-b64 (base64 of the previous state JSON). Without --prev-b64 the run is a
baseline: it records state and does not fire.

Signals:
  strong (fire now):
    - ethpandaops/pq-devnets md/pq-devnet-*.md spec docs added/changed
    - ethpandaops/pq-devnets network-configs/ devnet dirs added/removed
    - ethereum/consensus-specs latest release tag changed (devnets pin releases; the `pq` branch was deleted 2026-12-28)
    - ChainSafe/lodestar pq*/orb*/hegota*/izar*/heze* branch created/deleted (head moves are NC's/Nico's work; context only)
    - ethpandaops/lodestar:<branch>-<sha7> image missing for a recently pushed pq branch head
    - live Eth R&D #pq-cl/#pq-networking messages from the Discord spool (written by the
      Discord-created `pq-cl live reader` automation via scripts/pq/pq_discord_spool.py)
    - eth-rnd-archive pq-* messages that look like client action items (see STRONG_RE); while the
      live reader is healthy, archive copies of #pq-cl/#pq-networking messages it covered are skipped
  weak (batched, fire once the oldest pending one is > WEAK_MAX_AGE_H old or alongside a strong one):
    - other implementation-relevant pq-* messages (see WEAK_RE)

Usage:
  pq_devnet_watch.py [--prev-b64 B64 | --prev-hex HEX] [--dry-run]
  pq_devnet_watch.py --help
"""
import argparse
import base64
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

ARCHIVE = os.path.expanduser("~/ethereum-repos/eth-rnd-archive")
ARCHIVE_REF = "refs/remotes/origin/master"
PQ_CHANNELS = ("pq-cl", "pq-networking", "pq-general", "pq-el")
# Non-PQ channels where devnet launches/deadlines get announced (orb-devnet-0 launched in #interop,
# 2026-12-17 00:57Z, and two runs missed it). Only messages naming a PQ devnet are kept.
# hegota-devnet added 2026-12-23: its v1.7.2 retarget (parithosh #interop 13:02Z) never reached the job.
# izar-devnet added 2026-12-24: parithosh #interop 15:24Z named izar-devnet-0 as a focus devnet (no sheet yet).
# heze-devnet added 2027-01-01: announced in #interop/#execution-dev 12-31 (sheet, branch requests, Prysm/ethlambda
# ready), none of it reached the job. Also scan #execution-dev/#consensus-dev, and catch any new ethpandaops devnet
# sheet or client-branch request by shape, so an unlisted devnet family still gets one model turn.
X_CHANNELS = ("interop-", "execution-dev", "consensus-dev")
X_CHANNEL_RE = re.compile(
    r"orb[- ]?devnet|pq-devnet|pq[- ]orbit|pq[- ]gasper|hegota[- ]?devnet|izar[- ]?devnet|heze[- ]?devnet|"
    r"notes\.ethereum\.org/@ethpandaops/[a-z0-9-]+-devnet-\d+|[a-z0-9]+-devnet-\d+`?\s+branch(es)?",
    re.I,
)
# Devnet operators / client-facing people whose every pq-cl message counts as strong.
STRONG_AUTHORS = {"barnabasbusa", "samcm", "parithosh", "pk910"}
STRONG_RE = re.compile(
    r"lodestar|chainsafe|nflaig|nc1234|ensi|<@&\d+>|all (cls|clients|client teams)|client teams|"
    r"(images?|branch(es)?) (is |are )?(ready|building|updated|needed|missing)|need(ed)? client images|"
    r"branch(es)? from (the )?(clients|cls|client teams)|notes\.ethereum\.org/@ethpandaops/[a-z0-9-]+-devnet-\d+|"
    r"pq-devnet-\d+[-\w]*|orb[- ]?devnet[- ]?\d*|rolling out|roll(ing)? out|shutting down devnet|launch(ing)? (devnet|pq)|"
    r"upstream(ed)? for|please (update|rebuild)|can we (still )?expect",
    re.I,
)
WEAK_RE = re.compile(
    r"devnet|branch|image|spec doc|leanvm|release|woof|waggle|\bwap\b|\bgap\b|announce|"
    r"partial (messages?|aggregates?)|xmss|telemetry|genesis|fork version|config|bootnode|"
    r"breakout|implement",
    re.I,
)
WEAK_MAX_AGE_H = 4
MAX_PENDING = 25
SNIPPET = 260
IMAGE_GRACE_MIN = 75  # image builds take ~15-30 min; only flag after this
LIVE_DIR = os.environ.get("PQ_LIVE_DIR") or os.path.expanduser("~/.openclaw/workspace/memory/pq-devnet-watch")
LIVE_CHANNELS = ("pq-cl", "pq-networking")  # read live by the Discord-created reader
LIVE_STALE_MIN = 60  # reader runs every 15m; after this the archive covers its channels again


def sh(cmd, timeout=15):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"


def gh_api(path, jq=None, timeout=12):
    cmd = ["gh", "api", path]
    if jq:
        cmd += ["--jq", jq]
    rc, out, err = sh(cmd, timeout)
    if rc != 0:
        raise RuntimeError(f"gh api {path}: {err.strip()[:200]}")
    return out


def now_utc():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def snapshot_github(errors):
    snap = {}
    try:
        out = gh_api("repos/ethpandaops/pq-devnets/contents/md", jq='[.[] | {(.name): .sha}] | add')
        snap["docs"] = {k: v[:12] for k, v in json.loads(out).items() if k.endswith(".md")}
    except Exception as e:  # noqa: BLE001
        errors.append(str(e))
    try:
        out = gh_api("repos/ethpandaops/pq-devnets/contents/network-configs", jq="[.[].name]")
        snap["netcfg"] = sorted(json.loads(out))
    except Exception as e:  # noqa: BLE001
        errors.append(str(e))
    try:
        # The `pq` branch is gone (PQ forks live on master since v1.7.x); devnets pin releases instead.
        out = gh_api("repos/ethereum/consensus-specs/releases/latest", jq=".tag_name + \" \" + .published_at")
        tag, date = out.split()
        # A tag can exist hours before its GitHub release is published (v1.7.5, 2026-12-31), so also take the
        # highest plain vX.Y.Z tag.
        rc, tags_out, _ = sh(["git", "ls-remote", "--tags", "--refs", "https://github.com/ethereum/consensus-specs.git", "refs/tags/v*"], 15)
        if rc == 0:
            def semver(t):
                m = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", t)
                return tuple(int(x) for x in m.groups()) if m else None
            tagged = [t for t in (line.split("refs/tags/")[-1] for line in tags_out.splitlines()) if semver(t)]
            if tagged:
                top = max(tagged, key=semver)
                if semver(tag) is None or semver(top) > semver(tag):
                    tag, date = top, "tag-only (no GitHub release yet)"
        snap["specsRelease"] = tag
        snap["specsReleaseDate"] = date
    except Exception as e:  # noqa: BLE001
        errors.append(str(e))
    return snap


def snapshot_lodestar(errors):
    rc, out, err = sh(["git", "ls-remote", "https://github.com/ChainSafe/lodestar.git", "refs/heads/pq*", "refs/heads/orb*", "refs/heads/hegota*", "refs/heads/izar*", "refs/heads/heze*"], 15)
    if rc != 0:
        errors.append(f"ls-remote lodestar: {err.strip()[:200]}")
        return {}
    heads = {}
    for line in out.splitlines():
        sha, ref = line.split("\t")
        heads[ref.removeprefix("refs/heads/")] = sha[:12]
    return heads


def branch_commit_date(sha):
    try:
        out = gh_api(f"repos/ChainSafe/lodestar/commits/{sha}", jq=".commit.committer.date", timeout=10)
        return datetime.strptime(out.strip(), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except Exception:  # noqa: BLE001
        return None


def branch_push_date(branch, sha):
    """When `sha` became the head of `branch` (repo activity API), else the commit date.
    Commit dates can be hours older than the push (2026-12-19, 2026-12-29 false-early image alerts)."""
    try:
        out = gh_api(
            f"repos/ChainSafe/lodestar/activity?ref=refs/heads/{branch}&per_page=5",
            jq=f'[.[] | select(.after | startswith("{sha[:12]}"))][0].timestamp // empty',
            timeout=10,
        )
        if out.strip():
            return datetime.strptime(out.strip(), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except Exception:  # noqa: BLE001
        pass
    return branch_commit_date(sha)


def triggered_builds():
    """(branch, sha[:12]) of the image builds this watcher triggered, from actions.jsonl."""
    out = set()
    try:
        with open(os.path.join(LIVE_DIR, "actions.jsonl")) as f:
            for line in f:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                m = re.search(r"panda build lodestar --ref (\S+)", d.get("action", ""))
                if m and d.get("sha"):
                    out.add((m.group(1), d["sha"][:12]))
    except FileNotFoundError:
        pass
    return out


def stale_images(heads, prev_heads, prev_img_ok, errors):
    """Return (issues, img_ok). Only inspects branches whose head moved since last run or
    that were not yet confirmed built (img_ok tracks branch -> sha confirmed)."""
    issues = []
    img_ok = {b: s for b, s in (prev_img_ok or {}).items() if heads.get(b) == s}
    todo = [b for b, s in heads.items() if img_ok.get(b) != s]
    if not todo:
        return issues, img_ok
    tags = set()
    # Tag search is a name filter, so query once per branch family (pq-*, orb-*, hegota-*).
    for prefix in sorted({b.split("-", 1)[0] for b in todo}):
        try:
            req = urllib.request.Request(
                f"https://hub.docker.com/v2/repositories/ethpandaops/lodestar/tags?page_size=100&name={prefix}",
                headers={"User-Agent": "lodekeeper-pq-watch"},
            )
            with urllib.request.urlopen(req, timeout=10) as r:
                tags |= {t["name"] for t in json.load(r).get("results", [])}
        except Exception as e:  # noqa: BLE001
            errors.append(f"docker hub: {e}")
            return issues, img_ok
    triggered = triggered_builds()
    # Known, acknowledged missing images (branch -> sha12) that can't be fixed from our side, e.g. a branch the
    # builder config doesn't cover yet. An ack (sha prefix, >= 7 chars) only matches that head, so it lapses when the branch moves.
    try:
        with open(os.path.join(LIVE_DIR, "image-ack.json")) as f:
            acked = json.load(f)
    except Exception:  # noqa: BLE001
        acked = {}
    for b in todo:
        sha7 = heads[b][:7]
        want = [f"{b}-{sha7}", f"{b}-linux-amd64-{sha7}", f"{b}-linux-arm64-{sha7}"]
        missing = [t for t in want if t not in tags]
        if not missing:
            img_ok[b] = heads[b]
            # Once, when a build this watcher triggered is published: closes the loop it promised
            if (b, heads[b][:12]) in triggered:
                issues.append(f"image published for watcher-triggered build ChainSafe/lodestar@{b} {sha7}: {', '.join(want)}")
            continue
        # Only care about branches pushed recently (active devnet work), and after a grace period.
        d = branch_push_date(b, heads[b])
        if d is None:
            continue
        age_min = (now_utc() - d).total_seconds() / 60
        if age_min > 7 * 24 * 60:
            img_ok[b] = heads[b]  # old branch, not an active devnet target; don't nag
            continue
        ack = str(acked.get(b, ""))
        if age_min >= IMAGE_GRACE_MIN and not (len(ack) >= 7 and heads[b].startswith(ack[:12])):
            issues.append(f"image missing for ChainSafe/lodestar@{b} head {sha7} (pushed {iso(d)}): {', '.join(missing)}")
    return issues, img_ok


def archive_messages(prev_commit, since_ts, errors, skip=None):
    """Return (head_commit, head_time, newest_ts, msgs) for pq-* messages newer than since_ts
    in files changed between prev_commit and the fetched head. `skip(top, ts)` drops messages
    the live reader already covered (they still advance newest_ts)."""
    rc, _, err = sh(["git", "-C", ARCHIVE, "fetch", "-q", "origin", f"master:{ARCHIVE_REF}"], 20)
    if rc != 0:
        rc2, _, err2 = sh(["git", "-C", ARCHIVE, "fetch", "-q", "origin"], 20)
        if rc2 != 0:
            errors.append(f"archive fetch: {(err or err2).strip()[:160]}")
    rc, head, _ = sh(["git", "-C", ARCHIVE, "rev-parse", ARCHIVE_REF], 5)
    if rc != 0:
        rc, head, _ = sh(["git", "-C", ARCHIVE, "rev-parse", "origin/master"], 5)
    head = head.strip()
    _, htime, _ = sh(["git", "-C", ARCHIVE, "log", "-1", "--format=%cI", head], 5)
    if not prev_commit or prev_commit == head:
        return head, htime.strip(), since_ts, []
    rc, out, err = sh(["git", "-C", ARCHIVE, "diff", "--name-only", prev_commit, head], 15)
    if rc != 0:
        errors.append(f"archive diff: {err.strip()[:160]}")
        return head, htime.strip(), since_ts, []
    msgs = []
    newest = since_ts
    for path in out.splitlines():
        if not path.endswith(".json"):
            continue
        top = path.split("/")[0]
        rc, blob, _ = sh(["git", "-C", ARCHIVE, "show", f"{head}:{path}"], 10)
        if rc != 0:
            continue
        try:
            data = json.loads(blob)
        except Exception:  # noqa: BLE001
            continue
        if isinstance(data, dict):
            data = data.get("messages", [])
        for m in data:
            parent = m.get("parent") or ""
            chan = parent or top
            if not (chan.startswith(PQ_CHANNELS) or top.startswith(PQ_CHANNELS)):
                if not (top.startswith(X_CHANNELS) and X_CHANNEL_RE.search(m.get("content") or "")):
                    continue
            ts = m.get("created_at") or ""
            if since_ts and ts <= since_ts:
                continue
            if ts > (newest or ""):
                newest = ts
            if skip and skip(top, ts):
                continue
            where = path.rsplit("/", 1)[0]
            content = (m.get("content") or "").replace("\n", " ").strip()
            msgs.append({"ts": ts[:16], "where": where[:60], "author": m.get("author", ""), "text": content[:SNIPPET]})
    msgs.sort(key=lambda x: x["ts"])
    return head, htime.strip(), newest, msgs


def live_messages(prev_seq, errors):
    """Return (status, health, max_seq, msgs) from the live Discord spool.
    status: 'absent' (reader never ran), 'ok' (last good run within LIVE_STALE_MIN), 'stale'."""
    try:
        with open(os.path.join(LIVE_DIR, "discord-live.health.json")) as f:
            health = json.load(f)
    except FileNotFoundError:
        return "absent", {}, prev_seq, []
    except Exception as e:  # noqa: BLE001
        errors.append(f"discord live health: {e}")
        return "stale", {}, prev_seq, []
    last_ok = health.get("lastOkAt") or ""
    try:
        age_min = (now_utc() - datetime.fromisoformat(last_ok.replace("Z", "+00:00"))).total_seconds() / 60
    except Exception:  # noqa: BLE001
        age_min = float("inf")
    status = "ok" if age_min <= LIVE_STALE_MIN else "stale"
    max_seq, msgs = prev_seq, []
    try:
        with open(os.path.join(LIVE_DIR, "discord-live.jsonl")) as f:
            for line in f:
                try:
                    r = json.loads(line)
                    s = int(r.get("seq", 0))
                except Exception:  # noqa: BLE001
                    continue
                if s <= prev_seq:
                    continue
                max_seq = max(max_seq, s)
                text = (r.get("text") or "").replace("\n", " ").strip()
                msgs.append({
                    "ts": (r.get("ts") or "")[:16],
                    "where": (r.get("where") or r.get("channel") or "")[:60],
                    "author": r.get("author") or "",
                    "text": text[:SNIPPET],
                    "url": r.get("url"),
                    "seq": s,
                })
    except FileNotFoundError:
        pass
    dropped = (health.get("lastRun") or {}).get("dropped") or 0
    if dropped:
        errors.append(f"discord live dropped: {dropped} messages over the reader's size cap in its last run")
    return status, health, max_seq, msgs


def classify(msg):
    a = msg["author"].lower()
    t = msg["text"]
    if not t:
        return None
    if a in STRONG_AUTHORS and msg["where"].startswith(("pq-cl", "pq-networking")):
        return "strong"
    if STRONG_RE.search(t):
        return "strong"
    if WEAK_RE.search(t):
        return "weak"
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--prev-b64", default="", help="base64 JSON of the previous state")
    ap.add_argument("--prev-hex", default="", help="previous state JSON as hex of UTF-16 code units (4 hex chars each; trigger-friendly)")
    ap.add_argument("--dry-run", action="store_true", help="print the full result incl. state, pretty")
    args = ap.parse_args()

    prev = {}
    if args.prev_hex:
        try:
            prev = json.loads(bytes.fromhex(args.prev_hex).decode("utf-16-be", errors="replace"))
        except Exception:  # noqa: BLE001
            prev = {}
    elif args.prev_b64:
        try:
            prev = json.loads(base64.b64decode(args.prev_b64).decode())
        except Exception:  # noqa: BLE001
            prev = {}
    baseline = not prev

    errors = []
    t0 = time.time()
    gh = snapshot_github(errors)
    heads = snapshot_lodestar(errors)
    img_issues, img_ok = stale_images(heads, prev.get("heads"), prev.get("imgOk"), errors) if heads else ([], prev.get("imgOk", {}))
    live_status, live_health, live_seq, live_msgs = live_messages(int(prev.get("liveSeq") or 0), errors)
    live_started = (live_health.get("startedAt") or "")[:19]
    live_last_ok = (live_health.get("lastOkAt") or "")[:19]
    skip = None
    if live_status == "ok":
        # Live reader covered [startedAt, lastOkAt] for its channels; older (pre-reader) and newer
        # (not yet read) archive messages still count. Duplicates in that small window are deduped
        # downstream via reported.json.
        def skip(top, ts):
            return top in LIVE_CHANNELS and live_started <= ts[:19] <= live_last_ok
    elif live_status == "stale":
        errors.append(f"discord live reader stale: last ok {live_last_ok or '?'}Z; archive covers {'/'.join(LIVE_CHANNELS)} again")
    arch_head, arch_time, newest, msgs = archive_messages(prev.get("archCommit"), prev.get("archTs", ""), errors, skip)
    if baseline:
        # Baseline: newest message timestamp = archive commit time so the next run only sees newer ones.
        newest = arch_time[:19] if arch_time else iso(now_utc())
        msgs, live_msgs = [], []

    strong, weak_new = [], []
    if not baseline:
        old_docs, new_docs = prev.get("docs", {}), gh.get("docs")
        if new_docs is not None:
            for name, sha in sorted(new_docs.items()):
                if name not in old_docs:
                    strong.append(f"pq-devnets: NEW spec doc md/{name}")
                elif old_docs[name] != sha:
                    strong.append(f"pq-devnets: spec doc md/{name} changed")
            for name in sorted(set(old_docs) - set(new_docs)):
                strong.append(f"pq-devnets: spec doc md/{name} removed")
        if gh.get("netcfg") is not None and prev.get("netcfg") is not None:
            added = sorted(set(gh["netcfg"]) - set(prev["netcfg"]))
            if added:
                strong.append(f"pq-devnets: new network-configs {', '.join(added)}")
        if gh.get("specsRelease") and prev.get("specsRelease") and gh["specsRelease"] != prev["specsRelease"]:
            strong.append(f"consensus-specs release: {prev['specsRelease']} -> {gh['specsRelease']} ({gh.get('specsReleaseDate', '')})")
        if heads and prev.get("heads") is not None:
            for b in sorted(set(heads) - set(prev["heads"])):
                strong.append(f"lodestar: NEW branch {b} @ {heads[b][:10]}")
            for b in sorted(set(prev["heads"]) - set(heads)):
                strong.append(f"lodestar: branch {b} deleted")
        strong += img_issues
        for m in msgs + live_msgs:
            c = classify(m)
            line = f"[{m['ts']}] {m['where']} {m['author']}: {m['text']}"
            if c == "strong":
                src = f"discord(live seq {m['seq']})" if "seq" in m else "discord"
                strong.append(f"{src} {line}" + (f" <{m['url']}>" if m.get("url") else ""))
            elif c == "weak":
                weak_new.append(line)

    pending = (prev.get("pendingWeak") or []) + weak_new
    pending = pending[-MAX_PENDING:]
    pending_since = prev.get("pendingSince") or (iso(now_utc()) if weak_new else None)
    if not pending:
        pending_since = None

    fire = False
    lines = []
    weak_due = bool(pending) and pending_since and (
        now_utc() - datetime.strptime(pending_since, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    ) >= timedelta(hours=WEAK_MAX_AGE_H)
    if strong or weak_due:
        fire = True
        if strong:
            lines.append("STRONG signals:")
            lines += [f"- {s}" for s in strong]
        if pending:
            lines.append(f"Batched pq-* discussion ({len(pending)}, since {pending_since}):")
            lines += [f"- {p}" for p in pending]
        pending, pending_since = [], None

    # Persistent check failures also fire (once per distinct error set) so a broken watcher is visible.
    err_key = "|".join(sorted(e.split(":")[0] for e in errors))
    if errors and err_key != prev.get("errKey"):
        if not baseline:
            fire = True
        lines.append("Watcher check errors: " + "; ".join(errors))

    lines.append(
        f"Context: lodestar pq heads {json.dumps({k: v[:8] for k, v in heads.items()})}; "
        f"consensus-specs release {gh.get('specsRelease', prev.get('specsRelease', '?'))}; archive export {arch_time or '?'}; "
        f"live reader {live_status}{(' (last ok ' + live_last_ok + 'Z)') if live_last_ok else ''}; "
        f"checked {iso(now_utc())} in {time.time() - t0:.1f}s"
    )

    state = {
        "docs": gh.get("docs", prev.get("docs", {})),
        "netcfg": gh.get("netcfg", prev.get("netcfg")),
        "specsRelease": gh.get("specsRelease", prev.get("specsRelease")),
        "heads": heads or prev.get("heads", {}),
        "imgOk": img_ok,
        "archCommit": arch_head or prev.get("archCommit"),
        "archTs": newest or prev.get("archTs", ""),
        "liveSeq": live_seq,
        "pendingWeak": pending,
        "pendingSince": pending_since,
        "errKey": err_key,
    }
    result = {"fire": fire, "message": "\n".join(lines), "state": state}
    if args.dry_run:
        print(json.dumps(result, indent=2))
    else:
        print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    sys.exit(main())
