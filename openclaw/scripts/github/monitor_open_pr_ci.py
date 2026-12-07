#!/usr/bin/env python3
"""Alert on bad check runs and workflow approval gates, not CI readiness."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone

STATE_PATH = Path('/home/openclaw/gh-pr-ci-state.json')
# Entries for PRs not checked this run (closed, API error, search miss) are kept this long.
UNCHECKED_TTL = timedelta(days=14)
GH_ACCESS_GUARD = "/home/openclaw/.openclaw/workspace/scripts/github/check-github-access.sh"

BAD_CONCLUSIONS = {"failure", "cancelled", "timed_out", "action_required"}

# Share bounded pagination and current-run selection with the evidence checker.
_spec = importlib.util.spec_from_file_location(
    "pr_ci_evidence", Path(__file__).with_name("check-pr-ci-evidence.py")
)
ci_evidence = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ci_evidence)


def bail_if_github_suspended(silent_signal: str = "NO_REPLY") -> None:
    try:
        result = subprocess.run([GH_ACCESS_GUARD], capture_output=True, text=True, timeout=20)
    except Exception:
        return
    if result.returncode == 2:
        print(silent_signal)
        sys.exit(0)


def run(cmd: str) -> str:
    return subprocess.check_output(cmd, shell=True, text=True)


def load_state() -> dict:
    if not STATE_PATH.exists():
        return {"version": 1, "failures": {}, "updatedAt": None}
    try:
        return json.loads(STATE_PATH.read_text())
    except Exception:
        return {"version": 1, "failures": {}, "updatedAt": None}


def save_state(state: dict) -> None:
    STATE_PATH.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')


def get_open_prs() -> list[dict]:
    data = run("gh search prs --author lodekeeper --state open --json number,title,url,repository,updatedAt --limit 100")
    return json.loads(data)


def get_head_sha(repo: str, number: int) -> str:
    pr = json.loads(run(f"gh api repos/{repo}/pulls/{number}"))
    return pr["head"]["sha"]


def get_bad_checks(repo: str, sha: str) -> list[dict]:
    checks = ci_evidence.get_paged(
        "gh", f"repos/{repo}/commits/{sha}/check-runs", "check_runs", 20
    )
    out = []
    for c in checks:
        conclusion = c.get("conclusion")
        if conclusion in BAD_CONCLUSIONS:
            updated = c.get("completed_at") or c.get("started_at") or c.get("created_at")
            out.append(
                {
                    "name": c.get("name"),
                    "conclusion": conclusion,
                    "updatedAt": updated,
                    "url": c.get("html_url"),
                }
            )
    return out


def get_gated_workflows(repo: str, number: int, sha: str) -> list[dict]:
    # Approval-gated workflows often have no check runs at all.
    runs = ci_evidence.get_paged(
        "gh", f"repos/{repo}/actions/runs?head_sha={sha}", "workflow_runs", 20
    )
    relevant = []
    for workflow in runs:
        if workflow.get("head_sha") != sha:
            continue
        prs = workflow.get("pull_requests") or []
        if prs and all(isinstance(pr, dict) and pr.get("number") != number for pr in prs):
            continue
        relevant.append(workflow)
    current, _ = ci_evidence.split_current(
        relevant, lambda r: (r.get("workflow_id") or r.get("name"), r.get("event"))
    )
    return [
        {
            "kind": "workflow_run",
            "workflowId": r.get("workflow_id") or r.get("name"),
            "event": r.get("event"),
            "name": f"Workflow: {r.get('name')} ({r.get('event')})",
            "conclusion": "action_required",
            "updatedAt": r.get("updated_at") or r.get("created_at"),
            "url": r.get("html_url"),
            "runId": r.get("id"),
            "attempt": r.get("run_attempt"),
        }
        for r in current if r.get("conclusion") == "action_required"
    ]


def main() -> int:
    bail_if_github_suspended("NO_REPLY")

    state = load_state()
    known = state.setdefault("failures", {})

    current_keys = set()
    checked_prs = set()
    alerts = []

    prs = get_open_prs()
    for pr in prs:
        repo = pr["repository"]["nameWithOwner"]
        number = int(pr["number"])

        try:
            sha = get_head_sha(repo, number)
            bad_checks = get_bad_checks(repo, sha)
            bad_checks += get_gated_workflows(repo, number, sha)
            if get_head_sha(repo, number) != sha:
                raise ci_evidence.CollectionError("PR head moved during collection")
        except (subprocess.CalledProcessError, ci_evidence.CollectionError, ValueError, KeyError) as exc:
            print(f"Incomplete CI collection for {repo}#{number}: {exc}", file=sys.stderr)
            continue
        checked_prs.add(f"{repo}#{number}")

        for chk in bad_checks:
            key = f"{repo}#{number}|{sha}|{chk['name']}"
            if chk.get("kind") == "workflow_run":
                # The second segment cannot be a check's SHA, even if its name
                # contains separators or matches our internal gate label.
                key = f"{repo}#{number}|workflow|{sha}|{chk['workflowId']}|{chk['event']}"
            current_keys.add(key)
            prev = known.get(key)
            if (prev is None or prev.get("updatedAt") != chk["updatedAt"]
                    or prev.get("conclusion") != chk["conclusion"]
                    or prev.get("runId") != chk.get("runId")
                    or prev.get("attempt") != chk.get("attempt")):
                alerts.append(
                    {
                        "repo": repo,
                        "pr": number,
                        "sha": sha,
                        "check": chk["name"],
                        "conclusion": chk["conclusion"],
                        "updatedAt": chk["updatedAt"],
                        "url": chk["url"],
                        "title": pr.get("title"),
                        "prUrl": pr.get("url"),
                    }
                )
            known[key] = {
                "repo": repo,
                "pr": number,
                "sha": sha,
                "check": chk["name"],
                "conclusion": chk["conclusion"],
                "updatedAt": chk["updatedAt"],
                "url": chk["url"],
                "runId": chk.get("runId"),
                "attempt": chk.get("attempt"),
                "lastSeenAt": now_iso(),
            }

    # prune resolved entries (checks no longer present for PR heads checked this run).
    # Entries for unchecked PRs survive a transient gh error or search miss, so the
    # next run doesn't re-alert on old failures; they age out after UNCHECKED_TTL.
    cutoff = datetime.now(timezone.utc) - UNCHECKED_TTL
    for key, entry in list(known.items()):
        if key in current_keys:
            continue
        if key.split("|", 1)[0] in checked_prs:
            del known[key]
            continue
        try:
            last_seen = datetime.fromisoformat(entry["lastSeenAt"].replace("Z", "+00:00"))
        except (KeyError, TypeError, ValueError):
            last_seen = None
        if last_seen is None or last_seen < cutoff:
            del known[key]

    state["updatedAt"] = now_iso()
    save_state(state)

    if not alerts:
        print("NO_REPLY")
        return 0

    print(f"Open PR CI alert: {len(alerts)} new/changed failing or approval-gated item(s) detected.")
    by_pr = {}
    for a in alerts:
        pr_key = f"{a['repo']}#{a['pr']}"
        by_pr.setdefault(pr_key, {"title": a['title'], "prUrl": a['prUrl'], "items": []})
        by_pr[pr_key]["items"].append(a)

    for pr_key, info in by_pr.items():
        print(f"\n- {pr_key}: {info['title']} — {info['prUrl']}")
        for item in info["items"]:
            print(f"  • {item['check']} -> {item['conclusion']} (updated {item['updatedAt']}) {item['url']}")

    print("\nAction: triage failures/gates and create/update BACKLOG only for actionable issues. "
          "Approval gates need an authorized maintainer; this monitor does not approve or rerun CI.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
