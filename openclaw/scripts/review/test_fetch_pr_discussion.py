#!/usr/bin/env python3
"""Discussion ingestion must not turn malformed records into empty coverage."""
import base64
from contextlib import redirect_stderr, redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch


SCRIPT = Path(os.environ.get("DISCUSSION_SCRIPT", Path(__file__).with_name("fetch-pr-discussion.py")))
SPEC = importlib.util.spec_from_file_location("fetch_pr_discussion", SCRIPT)
DISCUSSION = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DISCUSSION)
ENDPOINT = "repos/example/repo/pulls/1/comments"


def encoded(value):
    return base64.b64encode(json.dumps(value, ensure_ascii=False).encode()).decode()


def completed(stdout, returncode=0, stderr=""):
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


class DiscussionIngestionTests(unittest.TestCase):
    def test_valid_unicode_objects_and_blank_lines_preserve_pagination(self):
        values = [{"id": 1, "body": "Hello 🌟"}, {"id": 2, "body": "second"}]
        stdout = "\n  " + encoded(values[0]) + "  \n\t\n" + encoded(values[1]) + "\n"
        with patch.object(DISCUSSION.subprocess, "run", return_value=completed(stdout)) as run:
            self.assertEqual(DISCUSSION.gh_items(ENDPOINT), values)
        self.assertEqual(run.call_args.args[0], ["gh", "api", "--paginate", ENDPOINT, "--jq", ".[] | @base64"])

    def test_empty_output_is_valid_empty_coverage(self):
        with patch.object(DISCUSSION.subprocess, "run", return_value=completed("\n \t\n")):
            self.assertEqual(DISCUSSION.gh_items(ENDPOINT), [])

    def test_malformed_records_fail_closed_without_echoing_content(self):
        valid = encoded({"body": "PRIVATE_COMMENT"})
        records = {
            "invalid_alphabet": valid[:4] + "!" + valid[4:],
            "invalid_padding": "a",
            "non_ascii_base64": "🌟PRIVATE_COMMENT",
            "invalid_utf8": base64.b64encode(b"\xffPRIVATE_COMMENT").decode(),
            "invalid_json": base64.b64encode(b"PRIVATE_COMMENT").decode(),
            "json_null": encoded(None),
            "json_array": encoded(["PRIVATE_COMMENT"]),
            "json_string": encoded("PRIVATE_COMMENT"),
            "json_number": encoded(42),
            "json_boolean": encoded(True),
        }
        for name, record in records.items():
            with self.subTest(name=name):
                stderr = io.StringIO()
                with patch.object(DISCUSSION.subprocess, "run", return_value=completed(record + "\n")):
                    with redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
                        DISCUSSION.gh_items(ENDPOINT)
                self.assertEqual(raised.exception.code, 1)
                self.assertEqual(stderr.getvalue(), f"ERROR: invalid discussion record from {ENDPOINT} at output line 1\n")

    def test_malformed_record_after_valid_item_reports_physical_line(self):
        stdout = "\n" + encoded({"id": 1}) + "\n \nINVALID!\n"
        stderr = io.StringIO()
        with patch.object(DISCUSSION.subprocess, "run", return_value=completed(stdout)):
            with redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
                DISCUSSION.gh_items(ENDPOINT)
        self.assertEqual(raised.exception.code, 1)
        self.assertEqual(stderr.getvalue(), f"ERROR: invalid discussion record from {ENDPOINT} at output line 4\n")

    def test_github_command_error_still_fails(self):
        stderr = io.StringIO()
        with patch.object(DISCUSSION.subprocess, "run", return_value=completed("", 1, "API unavailable")):
            with redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
                DISCUSSION.gh_items(ENDPOINT)
        self.assertEqual(raised.exception.code, 1)
        self.assertIn(f"ERROR: failed to fetch {ENDPOINT}", stderr.getvalue())
        self.assertIn("API unavailable", stderr.getvalue())

    def test_cli_emits_no_partial_report_when_later_surface_is_invalid(self):
        for output_format in ([], ["--json"]):
            with self.subTest(output_format=output_format):
                stdout, stderr = io.StringIO(), io.StringIO()
                responses = [completed(encoded({"id": 1, "body": "PRIVATE_COMMENT"})), completed("INVALID!")]
                argv = [str(SCRIPT), "1", "--repo", "example/repo", "--skip-github-guard", *output_format]
                with patch.object(sys, "argv", argv), patch.object(DISCUSSION.shutil, "which", return_value="/mock/gh"):
                    with patch.object(DISCUSSION.subprocess, "run", side_effect=responses) as run:
                        with redirect_stdout(stdout), redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
                            DISCUSSION.main()
                self.assertEqual(raised.exception.code, 1)
                self.assertEqual(stdout.getvalue(), "")
                self.assertEqual(run.call_count, 2)
                self.assertEqual(stderr.getvalue(), f"ERROR: invalid discussion record from {ENDPOINT} at output line 1\n")


class LocalBacklogContextTests(unittest.TestCase):
    def scan(self, text, repo="ChainSafe/lodestar"):
        with patch.object(DISCUSSION.Path, "read_text", return_value=text):
            return DISCUSSION.local_backlog_context(repo, 10798)

    def test_exact_references_return_only_deduplicated_line_numbers(self):
        text = (
            "### PR #10798 PRIVATE_CONTEXT\n"
            "- #10798 and #10798 again\n"
            "- ChainSafe/lodestar#10798\n"
            "- lodestar#10798\n"
            "- https://github.com/ChainSafe/lodestar/pull/10798/files\n"
            "- #107980 #10798suffix\n"
            "- Other/repo#10798 Other/lodestar#10798\n"
            "- https://github.com/Other/repo/pull/10798\n"
            "- https://github.com/ChainSafe/lodestar/pull/107980\n"
            "- Not-ChainSafe/lodestar#10798 evil-lodestar#10798\n"
            "- Other/evil-lodestar#10798 Other/evil.lodestar#10798\n"
            "- Other/repo-#10798 Other/repo.#10798\n"
        )
        result = self.scan(text)
        self.assertEqual(result["status"], "scanned")
        self.assertEqual(result["lineNumbers"], [1, 2, 3, 4, 5])
        self.assertNotIn("PRIVATE_CONTEXT", json.dumps(result))

    def test_case_insensitive_repository_and_qualified_references(self):
        result = self.scan("CHAINSafe/LODESTAR#10798", "chainsafe/LODESTAR")
        self.assertEqual(result["lineNumbers"], [1])

    def test_foreign_repository_does_not_read_backlog(self):
        with patch.object(DISCUSSION.Path, "read_text", side_effect=AssertionError("unexpected read")):
            result = DISCUSSION.local_backlog_context("Other/repo", 10798)
        self.assertEqual(result["status"], "not_applicable")
        self.assertEqual(result["lineNumbers"], [])

    def test_recovery_banner_and_done_status_never_become_a_verdict(self):
        result = self.scan(
            "> DO NOT ACT ON ENTRIES BELOW — under recovery\n"
            "### ✅ PR #10798\n- Status: Done\n"
        )
        self.assertEqual(result["lineNumbers"], [2])
        self.assertIn("Non-authoritative", result["warning"])
        self.assertIn("verify", result["warning"])
        self.assertEqual(set(result), {"status", "path", "lineNumbers", "warning"})

    def test_no_matches_are_not_clearance(self):
        result = self.scan("# BACKLOG\n- unrelated\n")
        self.assertEqual(result["status"], "scanned")
        self.assertEqual(result["lineNumbers"], [])
        self.assertIn("no matches do not establish", result["warning"])

    def test_read_failures_are_explicit_without_echoing_content(self):
        for error, status in (
            (FileNotFoundError("PRIVATE_CONTEXT"), "missing"),
            (PermissionError("PRIVATE_CONTEXT"), "unreadable"),
            (UnicodeError("PRIVATE_CONTEXT"), "unreadable"),
        ):
            with self.subTest(status=status, error=type(error).__name__):
                with patch.object(DISCUSSION.Path, "read_text", side_effect=error):
                    result = DISCUSSION.local_backlog_context("ChainSafe/lodestar", 10798)
                self.assertEqual(result["status"], status)
                self.assertEqual(result["lineNumbers"], [])
                self.assertNotIn("PRIVATE_CONTEXT", json.dumps(result))

    def run_cli(self, options):
        stdout = io.StringIO()
        argv = [str(SCRIPT), "10798", "--skip-github-guard", *options]
        with patch.object(sys, "argv", argv), patch.object(DISCUSSION.shutil, "which", return_value="/mock/gh"):
            with redirect_stdout(stdout):
                self.assertEqual(DISCUSSION.main(), 0)
        return stdout.getvalue()

    def test_cli_keeps_local_context_separate_from_filtered_github_coverage(self):
        with patch.object(DISCUSSION, "gh_items", return_value=[]) as gh:
            with patch.object(DISCUSSION.Path, "read_text", return_value="#10798 PRIVATE_CONTEXT"):
                output = self.run_cli(["--json", "--author", "someone", "--limit", "1"])
        result = json.loads(output)
        self.assertEqual(gh.call_count, 3)
        self.assertEqual(result["items"], [])
        self.assertEqual(result["displayedItems"], [])
        self.assertTrue(all(count == 0 for count in result["counts"].values()))
        self.assertEqual(result["localBacklogContext"]["lineNumbers"], [1])
        self.assertNotIn("PRIVATE_CONTEXT", output)

    def test_cli_text_surfaces_pointers_without_private_text(self):
        with patch.object(DISCUSSION, "gh_items", return_value=[]):
            with patch.object(DISCUSSION.Path, "read_text", return_value="#10798 PRIVATE_CONTEXT"):
                output = self.run_cli([])
        self.assertIn("Scan status: scanned", output)
        self.assertIn("BACKLOG.md:1", output)
        self.assertIn("Non-authoritative", output)
        self.assertNotIn("PRIVATE_CONTEXT", output)

    def test_check_only_reads_neither_backlog_nor_github(self):
        with patch.object(DISCUSSION, "local_backlog_context", side_effect=AssertionError("unexpected scan")):
            with patch.object(DISCUSSION, "gh_items", side_effect=AssertionError("unexpected GitHub call")):
                result = json.loads(self.run_cli(["--check-only", "--json"]))
        self.assertTrue(result["checkOnly"])
        self.assertNotIn("localBacklogContext", result)


if __name__ == "__main__":
    unittest.main()
