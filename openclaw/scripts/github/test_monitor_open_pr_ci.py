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
from urllib.parse import parse_qs, urlsplit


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


def search_pr(number=1, repo=REPO):
    return {"repository_url": f"https://api.github.com/repos/{repo}", "number": number,
            "title": f"PR {number}", "html_url": f"https://github.com/{repo}/pull/{number}",
            "pull_request": {"url": f"https://api.github.com/repos/{repo}/pulls/{number}"},
            "state": "open", "user": {"login": "lodekeeper"},
            "updated_at": "2026-12-08T03:16:00Z"}


class SearchApi:
    def __init__(self, prs=(), *, pages=None):
        self.prs = list(prs)
        self.pages = pages or {}
        self.calls = []

    def __call__(self, cmd, **kwargs):
        self.calls.append(cmd)
        assert cmd[:4] == ["gh", "api", "--method", "GET"], cmd
        endpoint = urlsplit(cmd[-1])
        assert endpoint.path == "search/issues", endpoint
        query = parse_qs(endpoint.query)
        assert query["q"] == ["is:pr is:open author:lodekeeper"], query
        assert query["sort"] == ["created"] and query["order"] == ["asc"], query
        assert kwargs["timeout"] == 20, kwargs
        size = monitor.ci_evidence.PER_PAGE
        assert query["per_page"] == [str(size)], query
        page = int(query["page"][0])
        payload = self.pages.get(page, {
            "total_count": len(self.prs), "incomplete_results": False,
            "items": self.prs[(page - 1) * size:page * size],
        })
        if isinstance(payload, Exception):
            raise payload
        if isinstance(payload, subprocess.CompletedProcess):
            return payload
        return subprocess.CompletedProcess(cmd, 0, json.dumps(payload), "")


def invoke_search(api, state=None, *, bad_checks=None):
    state = copy.deepcopy(state or {"version": 1, "failures": {}})
    before = copy.deepcopy(state)
    stdout, stderr = io.StringIO(), io.StringIO()
    with patch.object(monitor, "bail_if_github_suspended"), \
            patch.object(monitor, "load_state", return_value=state), \
            patch.object(monitor, "save_state") as save, \
            patch.object(monitor, "get_head_sha", return_value=SHA) as head, \
            patch.object(monitor, "get_bad_checks", side_effect=bad_checks or (lambda *args: [])), \
            patch.object(monitor, "get_gated_workflows", return_value=[]), \
            patch.object(monitor.ci_evidence.subprocess, "run", side_effect=api), \
            contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        result = monitor.main()
    return result, stdout.getvalue(), stderr.getvalue(), save, head, state, before


class OpenPrPaginationTests(unittest.TestCase):
    def assert_incomplete(self, api):
        # This expired entry would be removed by the normal unchecked TTL pass.
        state = {"version": 1, "failures": {f"{REPO}#1|old": {
            "lastSeenAt": "2000-01-01T00:00:00Z"}}, "updatedAt": "unchanged"}
        result, out, err, save, head, actual, before = invoke_search(api, state)
        self.assertEqual(result, 1)
        self.assertEqual(out, "")
        self.assertIn("Incomplete open PR collection:", err)
        save.assert_not_called()
        head.assert_not_called()
        self.assertEqual(actual, before)

    def test_normalizes_multiple_repositories_and_empty_search(self):
        prs = [search_pr(1), search_pr(1, "lodekeeper/project.test-name")]
        prs[1]["user"]["login"] = "Lodekeeper"
        api = SearchApi(prs)
        with patch.object(monitor.ci_evidence.subprocess, "run", side_effect=api):
            actual = monitor.get_open_prs()
        self.assertEqual([pr["repository"]["nameWithOwner"] for pr in actual],
                         [REPO, "lodekeeper/project.test-name"])
        self.assertEqual(actual[0], {"repository": {"nameWithOwner": REPO}, "number": 1,
                                    "title": "PR 1", "url": f"https://github.com/{REPO}/pull/1",
                                    "updatedAt": "2026-12-08T03:16:00Z"})
        result, out, err, save, head, _, _ = invoke_search(SearchApi())
        self.assertEqual((result, out, err), (0, "NO_REPLY\n", ""))
        save.assert_called_once()
        head.assert_not_called()

    def test_pr_101_failure_alerts_once(self):
        api = SearchApi([search_pr(i) for i in range(1, 102)])
        calls = [0]

        def checks(*args):
            calls[0] += 1
            return [{"name": "Tests", "conclusion": "failure", "updatedAt": "now",
                     "url": "https://example.test/failure"}] if calls[0] % 101 == 0 else []

        result, out, err, save, head_mock, _, _ = invoke_search(api, bad_checks=checks)
        self.assertEqual((result, err), (0, ""))
        self.assertIn(f"{REPO}#101", out)
        self.assertIn("1 new/changed", out)
        self.assertEqual(len(api.calls), 2)
        self.assertEqual(head_mock.call_count, 202)
        known = save.call_args.args[0]
        result, out, err, _, _, _, _ = invoke_search(api, known, bad_checks=checks)
        self.assertEqual((result, out, err), (0, "NO_REPLY\n", ""))

    def test_exact_page_and_exact_cap_succeed(self):
        for count in (100, 500):
            with self.subTest(count=count):
                api = SearchApi([search_pr(i) for i in range(1, count + 1)])
                with patch.object(monitor.ci_evidence.subprocess, "run", side_effect=api):
                    self.assertEqual(len(monitor.get_open_prs()), count)
                self.assertEqual(len(api.calls), count // 100)

    def test_above_cap_fails_without_state_mutation(self):
        self.assert_incomplete(SearchApi(pages={1: {
            "total_count": 501, "incomplete_results": False, "items": []}}))

    def test_invalid_completeness_and_totals_fail_without_state_mutation(self):
        for flag in (True, None, 0, "false"):
            with self.subTest(flag=flag):
                self.assert_incomplete(SearchApi(pages={1: {
                    "total_count": 0, "incomplete_results": flag, "items": []}}))
        self.assert_incomplete(SearchApi(pages={1: {"total_count": 0, "items": []}}))
        for total in (None, True, -1, "1", 1.0):
            with self.subTest(total=total):
                self.assert_incomplete(SearchApi(pages={1: {
                    "total_count": total, "incomplete_results": False, "items": []}}))

    def test_malformed_and_wrong_scope_records_fail_without_state_mutation(self):
        changes = [
            {"repository_url": "https://api.github.com/repos/owner/repo;echo-danger"},
            {"repository_url": "https://api.github.com/repos/owner/.."},
            {"repository_url": "https://other.test/repos/owner/repo"},
            {"repository_url": "https://api.github.com/repos/owner/repo?x=1"},
            {"number": True}, {"number": 0}, {"number": "1"},
            {"pull_request": None}, {"pull_request": {}},
            {"html_url": "https://other.test/pull/1"}, {"title": None},
            {"state": "closed"}, {"user": None}, {"user": {"login": "someone-else"}},
        ]
        for change in changes:
            with self.subTest(change=change):
                pr = search_pr()
                pr.update(change)
                self.assert_incomplete(SearchApi([pr]))
        self.assert_incomplete(SearchApi([None]))

    def test_page_shape_and_count_mismatches_fail_without_state_mutation(self):
        for items, total in ((None, 0), ({}, 0), ([search_pr()], 0), ([], 1),
                             ([search_pr(i) for i in range(101)], 101)):
            with self.subTest(total=total, items_type=type(items)):
                self.assert_incomplete(SearchApi(pages={1: {
                    "total_count": total, "incomplete_results": False, "items": items}}))

    def test_changed_total_truncation_or_duplicate_on_later_page_fail(self):
        prs = [search_pr(i) for i in range(1, 102)]
        for total, items in ((102, [prs[-1]]), (101, []), (101, [prs[0]]),
                             (101, [search_pr(1, "chainsafe/LODESTAR")])):
            with self.subTest(total=total, items=items):
                self.assert_incomplete(SearchApi(prs, pages={2: {
                    "total_count": total, "incomplete_results": False, "items": items}}))

    def test_later_page_errors_preserve_state_and_withhold_partial_alerts(self):
        failures = [subprocess.TimeoutExpired("gh", 20), OSError("offline"),
                    subprocess.CompletedProcess([], 1, "", "offline API failure"),
                    subprocess.CompletedProcess([], 0, "invalid JSON", ""),
                    subprocess.CompletedProcess([], 0, "[]", ""),
                    {"total_count": 101, "incomplete_results": True, "items": [search_pr(101)]}]
        for failure in failures:
            with self.subTest(failure=failure):
                self.assert_incomplete(SearchApi([search_pr(i) for i in range(1, 102)],
                                                 pages={2: failure}))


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


def invoke(state=None, *, runs=(), heads=(SHA, SHA), bad_checks=(), api=None,
           collect_checks=False):
    state = copy.deepcopy(state or {"version": 1, "failures": {}})
    stdout, stderr = io.StringIO(), io.StringIO()
    check_collection = contextlib.nullcontext() if collect_checks else patch.object(
        monitor, "get_bad_checks", return_value=copy.deepcopy(list(bad_checks))
    )
    with patch.object(monitor, "bail_if_github_suspended"), \
            patch.object(monitor, "load_state", return_value=state), \
            patch.object(monitor, "save_state") as save, \
            patch.object(monitor, "get_open_prs", return_value=[PR]), \
            patch.object(monitor, "get_head_sha", side_effect=heads), \
            check_collection, \
            patch.object(monitor.ci_evidence.subprocess, "run", side_effect=api or WorkflowApi(runs)), \
            contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        result = monitor.main()
    return result, stdout.getvalue(), stderr.getvalue(), save.call_args.args[0]


def check_run(check_id=1, conclusion="success", *, name=None):
    return {"id": check_id, "name": name or f"Check {check_id}", "conclusion": conclusion,
            "completed_at": "2026-12-07T03:16:00Z", "started_at": "2026-12-07T03:15:00Z",
            "created_at": "2026-12-07T03:14:00Z",
            "html_url": f"https://example.test/checks/{check_id}"}


class CheckApi(WorkflowApi):
    def __init__(self, checks=(), *, pages=None, runs=()):
        super().__init__(runs)
        self.checks = list(checks)
        self.pages = pages or {}

    def __call__(self, cmd, **kwargs):
        if "/check-runs?" not in cmd[-1]:
            return super().__call__(cmd, **kwargs)
        self.calls.append(cmd)
        assert cmd[:4] == ["gh", "api", "--method", "GET"], cmd
        assert f"repos/{REPO}/commits/{SHA}/check-runs?" in cmd[-1], cmd
        assert kwargs["timeout"] == 20, kwargs
        page = int(cmd[-1].rsplit("page=", 1)[1])
        size = monitor.ci_evidence.PER_PAGE
        payload = self.pages.get(page, {
            "total_count": len(self.checks),
            "check_runs": self.checks[(page - 1) * size: page * size],
        })
        if isinstance(payload, Exception):
            raise payload
        if isinstance(payload, subprocess.CompletedProcess):
            return payload
        return subprocess.CompletedProcess(cmd, 0, json.dumps(payload), "")


class CheckPaginationTests(unittest.TestCase):
    def test_bad_check_mapping_and_timestamp_fallbacks_unchanged(self):
        checks = [check_run(i, result) for i, result in enumerate(
            ("failure", "cancelled", "timed_out", "action_required", "success", None), 1)]
        checks[1]["completed_at"] = None
        checks[2]["completed_at"] = checks[2]["started_at"] = None
        with patch.object(monitor.ci_evidence.subprocess, "run", side_effect=CheckApi(checks)):
            result = monitor.get_bad_checks(REPO, SHA)
        self.assertEqual(len(result), 4)
        self.assertEqual(result[0], {"name": "Check 1", "conclusion": "failure",
                                    "updatedAt": checks[0]["completed_at"],
                                    "url": checks[0]["html_url"]})
        self.assertEqual(result[1]["updatedAt"], checks[1]["started_at"])
        self.assertEqual(result[2]["updatedAt"], checks[2]["created_at"])

    def test_second_page_failure_alerts_once(self):
        checks = [check_run(i) for i in range(1, 101)] + [check_run(101, "failure")]
        api = CheckApi(checks)
        _, output, error, state = invoke(api=api, collect_checks=True)
        self.assertEqual(error, "")
        self.assertIn("Check 101 -> failure", output)
        self.assertEqual(len(state["failures"]), 1)
        self.assertEqual(sum("/check-runs?" in cmd[-1] for cmd in api.calls), 2)
        self.assertEqual(invoke(state, api=CheckApi(checks), collect_checks=True)[1].strip(), "NO_REPLY")

    def prior_state(self):
        prior = {"name": "Prior failure", "conclusion": "failure",
                 "updatedAt": "2026-12-07T03:16:00Z", "url": "https://example.test/prior"}
        return invoke(bad_checks=[prior])[3]

    def test_complete_clean_collection_resolves_prior_failure(self):
        _, output, error, state = invoke(self.prior_state(), api=CheckApi(), collect_checks=True)
        self.assertEqual(output.strip(), "NO_REPLY")
        self.assertEqual(error, "")
        self.assertEqual(state["failures"], {})

    def test_incomplete_second_page_neither_alerts_nor_clears_state(self):
        state = self.prior_state()
        checks = [check_run(i, "failure") for i in range(1, 102)]
        for payload in ({"total_count": 101, "check_runs": []},
                        {"total_count": -1, "check_runs": [checks[-1]]},
                        {"total_count": 101, "check_runs": [None]},
                        {"total_count": 101},
                        {"total_count": 101, "check_runs": {}}):
            with self.subTest(payload=payload):
                _, output, error, new_state = invoke(
                    state, api=CheckApi(checks, pages={2: payload}), collect_checks=True)
                self.assertEqual(output.strip(), "NO_REPLY")
                self.assertIn("Incomplete CI collection", error)
                self.assertEqual(new_state["failures"], state["failures"])

    def test_second_page_transport_errors_neither_alert_nor_clear_state(self):
        state = self.prior_state()
        checks = [check_run(i, "failure") for i in range(1, 102)]
        for error_response in (subprocess.CompletedProcess([], 1, "", "offline error"),
                               subprocess.CompletedProcess([], 0, "not JSON", ""),
                               subprocess.TimeoutExpired("gh", 20), OSError("offline")):
            with self.subTest(error_response=error_response):
                _, output, error, new_state = invoke(
                    state, api=CheckApi(checks, pages={2: error_response}), collect_checks=True)
                self.assertEqual(output.strip(), "NO_REPLY")
                self.assertIn("Incomplete CI collection", error)
                self.assertEqual(new_state["failures"], state["failures"])

    def test_pagination_cap_neither_alerts_nor_clears_state(self):
        state = self.prior_state()
        with patch.object(monitor.ci_evidence, "MAX_PAGES", 1), \
                patch.object(monitor.ci_evidence, "PER_PAGE", 1):
            _, output, error, new_state = invoke(
                state, api=CheckApi([check_run(1, "failure"), check_run(2)]), collect_checks=True)
        self.assertEqual(output.strip(), "NO_REPLY")
        self.assertIn("exceeded", error)
        self.assertEqual(new_state["failures"], state["failures"])

    def test_moving_head_neither_alerts_nor_clears_state(self):
        state = self.prior_state()
        _, output, error, new_state = invoke(
            state, api=CheckApi([check_run(1, "failure")]),
            heads=(SHA, OTHER_SHA), collect_checks=True)
        self.assertEqual(output.strip(), "NO_REPLY")
        self.assertIn("head moved", error)
        self.assertEqual(new_state["failures"], state["failures"])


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
