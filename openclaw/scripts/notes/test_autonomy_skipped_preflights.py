"""Skipped domain checks must not inherit yesterday's health claims."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


WORKSPACE = Path(__file__).resolve().parents[2]
DOMAINS = ("PR review", "CI fix", "Spec implementation", "Devnet debugging")
PRIOR = "prior local prerequisites healthy"
CURRENT_DATE = "2026-01-02"
PRIOR_HEADING = "## Daily Audit Snapshot — 2026-01-01"
SKIPPED = "Domain preflight not run; current prerequisite health was not assessed."


class SkippedPreflightsTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.target = root / "audit.md"
        self.target.write_text(
            "# Audit\n\n> Updated: 2026-01-01 (1st pass)\n\n---\n\n"
            f"{PRIOR_HEADING} (self-improvement-audit-daily, 11:51 UTC)\n\n"
            + "".join(f"### {name}\n- **Status:** {PRIOR}.\n\n" for name in DOMAINS)
            + "---\n\n## Next Audit Priorities (next daily cycles)\n\n",
            encoding="utf-8",
        )
        self.env = dict(
            os.environ,
            WORKSPACE=str(WORKSPACE),
            PYTHONPYCACHEPREFIX=str(root / "pycache"),
            AUTONOMY_DOMAIN_HEALTH_STATE_FILE=str(root / "health.json"),
        )

    def run_helper(self, executable, script, *args):
        result = subprocess.run(
            [executable, str(WORKSPACE / "scripts/notes" / script),
             "--file", str(self.target), "--date", CURRENT_DATE, *args],
            env=self.env, text=True, capture_output=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def assert_current_status(self, expected):
        current, previous = self.target.read_text(encoding="utf-8").split(PRIOR_HEADING, 1)
        for status in expected:
            self.assertIn(f"- **Status:** {status}\n", current)
        self.assertEqual(current.count("- **Status:** "), len(DOMAINS))
        self.assertNotIn(PRIOR, current)
        self.assertEqual(previous.count(PRIOR), len(DOMAINS))

    def test_skip_wrapper_records_not_assessed_and_can_finalize(self):
        output = self.run_helper(
            "bash", "run-autonomy-audit-preflight.sh", "--skip-domain-preflights",
            "--carry-forward-status", "--no-ensure-daily-memory-note",
        )
        self.assertIn("Skipping structured domain preflight health drift", output)
        self.assertFalse(Path(self.env["AUTONOMY_DOMAIN_HEALTH_STATE_FILE"]).exists())
        self.assert_current_status([SKIPPED])
        self.assertEqual(self.target.read_text(encoding="utf-8").count(SKIPPED), len(DOMAINS))
        self.run_helper(sys.executable, "finalize-autonomy-audit.py")

    def test_direct_legacy_flag_no_longer_copies_status(self):
        self.run_helper(sys.executable, "prepend-autonomy-audit-snapshot.py", "--carry-forward-status")
        self.assert_current_status([SKIPPED])
        self.assertEqual(self.target.read_text(encoding="utf-8").count(SKIPPED), len(DOMAINS))

    def test_fresh_json_takes_precedence_over_legacy_flag(self):
        statuses = dict(zip(DOMAINS, ("OK: tested", "BLOCKER: missing", "OK: pinned", "OK: local")))
        prefill = self.target.with_name("statuses.json")
        prefill.write_text(json.dumps({"statuses": statuses}), encoding="utf-8")
        self.run_helper(
            sys.executable, "prepend-autonomy-audit-snapshot.py", "--carry-forward-status",
            "--status-prefill-json", str(prefill),
        )
        self.assert_current_status(statuses.values())


if __name__ == "__main__":
    unittest.main()
