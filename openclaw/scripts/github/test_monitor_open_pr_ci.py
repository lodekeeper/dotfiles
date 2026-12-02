#!/usr/bin/env python3
"""Offline regression tests for workflow gates and CI alert-state lifecycle."""
import contextlib
import copy
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch


_spec = importlib.util.spec_from_file_location(
    "monitor_open_pr_ci", Path(__file__).with_name("monitor_open_pr_ci.py")
)
monitor = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(monitor)

SHA = "a" * 40
OTHER_SHA = "b" * 40
REPO = "ChainSafe/lodestar"
PR = {"repository": {"nameWithOwner": REPO}, "number": 10875,
      "title": "Column dedup", "url": "https://example.test/pull/10875"}


def workflow(run_id=1, conclusion="action_required", *, sha=SHA, event="pull_request",
             workflow_id=7, prs=(), attempt=1):
    return {"id": run_id, "workflow_id": workflow_id, "name": "Tests", "event": event,
            "head_sha": sha, "status": "completed" if conclusion else "queued",
            "conclusion": conclusion, "run_attempt": attempt,
            "updated_at": "2026-12-02T03:57:00Z", "pull_requests": [{"number": n} for n in prs],
            "html_url": f"https://example.test/runs/{run_id}"}


class WorkflowApi:
    def __init__(self, runs=(), *, fail=False, truncated=False):
        self.runs = list(runs)
        self.fail = fail
        self.truncated = truncated
        self.calls = []

    def __call__(self, cmd, **kwargs):
        self.calls.append(cmd)
        assert cmd[:4] == ["gh", "api", "--method", "GET"], cmd
        assert f"head_sha={SHA}" in cmd[-1], cmd
        if self.fail:
            return subprocess.CompletedProcess(cmd, 1, "", "offline API failure")
        page = int(cmd[-1].rsplit("page=", 1)[1])
        size = monitor.ci_evidence.PER_PAGE
        records = self.runs[(page - 1) * size: page * size]
        payload = {"total_count": len(self.runs) + int(self.truncated), "workflow_runs": records}
        return subprocess.CompletedProcess(cmd, 0, json.dumps(payload), "")


def collect(runs):
    with patch.object(monitor.ci_evidence.subprocess, "run", side_effect=WorkflowApi(runs)):
        return monitor.get_gated_workflows(REPO, PR["number"], SHA)


def invoke(state=None, *, runs=(), heads=(SHA, SHA), bad_checks=(), api=None):
    state = copy.deepcopy(state or {"version": 1, "failures": {}})
    stdout, stderr = io.StringIO(), io.StringIO()
    with patch.object(monitor, "bail_if_github_suspended"), \
            patch.object(monitor, "load_state", return_value=state), \
            patch.object(monitor, "save_state") as save, \
            patch.object(monitor, "get_open_prs", return_value=[PR]), \
            patch.object(monitor, "get_head_sha", side_effect=heads), \
            patch.object(monitor, "get_bad_checks", return_value=copy.deepcopy(list(bad_checks))), \
            patch.object(monitor.ci_evidence.subprocess, "run", side_effect=api or WorkflowApi(runs)), \
            contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        result = monitor.main()
    return result, stdout.getvalue(), stderr.getvalue(), save.call_args.args[0]


class WorkflowGateTests(unittest.TestCase):
    def test_gate_without_any_bad_checks_alerts_once(self):
        rc, output, error, state = invoke(runs=[workflow()])
        self.assertEqual(rc, 0)
        self.assertEqual(error, "")
        self.assertIn("approval-gated", output)
        self.assertIn("action_required", output)
        self.assertIn("https://example.test/runs/1", output)
        self.assertEqual(len(state["failures"]), 1)
        self.assertEqual(invoke(state, runs=[workflow()])[1].strip(), "NO_REPLY")

    def test_new_run_or_attempt_alerts_again_but_not_every_poll(self):
        state = invoke(runs=[workflow()])[3]
        for changed in (workflow(2), workflow(attempt=2)):
            with self.subTest(changed=changed):
                _, output, _, new_state = invoke(state, runs=[changed])
                self.assertIn("action_required", output)
                self.assertEqual(invoke(new_state, runs=[changed])[1].strip(), "NO_REPLY")

    def test_newer_executed_or_pending_run_resolves_old_gate(self):
        state = invoke(runs=[workflow()])[3]
        for conclusion in ("success", "failure", None, "cancelled"):
            with self.subTest(conclusion=conclusion):
                _, output, _, new_state = invoke(state, runs=[workflow(), workflow(2, conclusion)])
                self.assertEqual(output.strip(), "NO_REPLY")
                self.assertEqual(new_state["failures"], {})

    def test_skipped_or_neutral_replacement_does_not_hide_gate(self):
        for conclusion in ("skipped", "neutral"):
            with self.subTest(conclusion=conclusion):
                result = collect([workflow(), workflow(2, conclusion)])
                self.assertEqual([r["runId"] for r in result], [1])

    def test_wrong_head_or_other_pr_excluded_but_empty_fork_pr_list_kept(self):
        result = collect([workflow(1, sha=OTHER_SHA), workflow(2, prs=[999]),
                          workflow(3), workflow(4, workflow_id=8, prs=[999, PR["number"]])])
        self.assertEqual({r["runId"] for r in result}, {3, 4})

    def test_workflow_and_event_are_independent_gate_identities(self):
        _, _, _, state = invoke(runs=[workflow(), workflow(2, event="push"),
                                      workflow(3, workflow_id=8)])
        self.assertEqual(len(state["failures"]), 3)

    def test_same_display_name_check_does_not_collide_with_workflow(self):
        for name in ("Workflow: Tests (pull_request)", "workflow|7|pull_request"):
            with self.subTest(name=name):
                check = {"name": name, "conclusion": "failure",
                         "updatedAt": "2026-12-02T03:57:00Z", "url": "https://example.test/check/1"}
                _, output, _, state = invoke(runs=[workflow()], bad_checks=[check])
                self.assertEqual(len(state["failures"]), 2)
                self.assertIn("2 new/changed", output)
                self.assertEqual(invoke(state, runs=[workflow()], bad_checks=[check])[1].strip(), "NO_REPLY")

    def test_legacy_check_state_does_not_realert_just_for_new_fields(self):
        check = {"name": "Unit", "conclusion": "failure", "updatedAt": "now", "url": "url"}
        state = invoke(bad_checks=[check])[3]
        for entry in state["failures"].values():
            entry.pop("runId")
            entry.pop("attempt")
        self.assertEqual(invoke(state, bad_checks=[check])[1].strip(), "NO_REPLY")

    def test_new_head_clears_old_gate_only_after_complete_collection(self):
        state = invoke(runs=[workflow()])[3]
        with patch.object(monitor, "get_gated_workflows", return_value=[]):
            _, _, _, new_state = invoke(state, heads=(OTHER_SHA, OTHER_SHA))
        self.assertEqual(new_state["failures"], {})

    def test_api_failure_or_incomplete_page_preserves_known_gate(self):
        state = invoke(runs=[workflow()])[3]
        for api in (WorkflowApi(fail=True), WorkflowApi([workflow()], truncated=True)):
            with self.subTest(api=api):
                _, output, error, new_state = invoke(state, api=api)
                self.assertEqual(output.strip(), "NO_REPLY")
                self.assertIn("Incomplete CI collection", error)
                self.assertEqual(new_state["failures"], state["failures"])

    def test_moving_head_neither_alerts_nor_clears_known_gate(self):
        state = invoke(runs=[workflow()])[3]
        _, output, error, new_state = invoke(state, runs=[workflow(2)], heads=(SHA, OTHER_SHA))
        self.assertEqual(output.strip(), "NO_REPLY")
        self.assertIn("head moved", error)
        self.assertEqual(new_state["failures"], state["failures"])

    def test_pagination_collects_gate_after_full_first_page(self):
        runs = [workflow(i, "success", workflow_id=i) for i in range(1, 101)]
        runs.append(workflow(101, workflow_id=101))
        api = WorkflowApi(runs)
        with patch.object(monitor.ci_evidence.subprocess, "run", side_effect=api):
            result = monitor.get_gated_workflows(REPO, PR["number"], SHA)
        self.assertEqual([r["runId"] for r in result], [101])
        self.assertEqual(len(api.calls), 2)

    def test_pagination_cap_cannot_clear_prior_gate(self):
        state = invoke(runs=[workflow()])[3]
        with patch.object(monitor.ci_evidence, "MAX_PAGES", 1), \
                patch.object(monitor.ci_evidence, "PER_PAGE", 1):
            _, _, error, new_state = invoke(state, runs=[workflow(1, "success"), workflow(2)])
        self.assertIn("exceeded", error)
        self.assertEqual(new_state["failures"], state["failures"])


if __name__ == "__main__":
    unittest.main()
