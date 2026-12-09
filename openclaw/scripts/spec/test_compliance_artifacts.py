#!/usr/bin/env python3
"""Offline metadata-shape regressions for the pre-PR compliance gate."""

from pathlib import Path
import subprocess
import tempfile
import unittest


CHECKER = Path(__file__).with_name("check-compliance-artifacts.sh")
ARTIFACT = "spec-compliance-fork.md"


class ComplianceArtifactTests(unittest.TestCase):
    def run_checker(self, tracker, body):
        with tempfile.TemporaryDirectory(prefix="compliance-metadata-test-") as name:
            root = Path(name)
            tracker_file = root / "TRACKER.md"
            body_file = root / "PR.md"
            tracker_file.write_text(tracker, encoding="utf-8")
            body_file.write_text(body, encoding="utf-8")
            return subprocess.run(
                ["bash", str(CHECKER), "--tracker", str(tracker_file),
                 "--pr-body", str(body_file)],
                capture_output=True, text=True, timeout=5,
            )

    def assert_metadata(self, tracker, body, expected):
        result = self.run_checker(
            "## Spec Compliance Artifacts\n" + tracker + "\n",
            "## Spec Compliance\n" + body + "\n",
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)

    def test_artifact_paths_including_native_require_verdict_not_reason(self):
        for artifact in (ARTIFACT, "notes/native/spec-compliance-native.md",
                         "notes/NA/spec-compliance-fork.md"):
            with self.subTest(artifact=artifact):
                self.assert_metadata(artifact, f"- Artifact: `{artifact}`\n- Verdict: pass", 0)
                self.assert_metadata(artifact, f"- Artifact: `{artifact}`\n- Reason: explained", 1)

    def test_missing_empty_and_whitespace_verdicts_fail(self):
        for verdict in ("", "- Verdict:", "- Verdict:   \t"):
            with self.subTest(verdict=verdict):
                self.assert_metadata(ARTIFACT, f"- Artifact: {ARTIFACT}\n{verdict}", 1)

    def test_na_pr_requires_separate_nonempty_reason(self):
        for reason in ("", "- Reason:", "- Reason:  \t"):
            with self.subTest(reason=reason):
                self.assert_metadata("N/A (documentation only)",
                                     f"- Artifact: N/A (documentation only)\n{reason}", 1)

    def test_tracker_requires_explicit_na(self):
        self.assert_metadata("Reason: documentation only",
                             "Artifact: N/A\nReason: documentation only", 1)

    def test_tracker_na_requires_nonempty_explanation(self):
        for tracker in ("N/A", "N/A ()", "N/A (  \t )", "N/A\nReason:   "):
            with self.subTest(tracker=tracker):
                self.assert_metadata(tracker, "Artifact: N/A\nReason: documentation only", 1)

    def test_inline_or_separate_tracker_reason_is_accepted(self):
        for tracker in ("- N/A (documentation only)", "- N/A\n- Reason: documentation only"):
            with self.subTest(tracker=tracker):
                self.assert_metadata(tracker, "- Artifact: N/A\n- Reason: documentation only", 0)

    def test_na_alias_case_and_markdown_are_preserved(self):
        self.assert_metadata("- `na`\n- rEaSoN: documentation only",
                             "* aRtIfAcT: `n/a`\n* rEaSoN: documentation only", 0)

    def test_embedded_na_is_not_an_exemption(self):
        for value in ("native", "banana", "notes/NA", "N/A-report", "NA_report"):
            with self.subTest(value=value):
                self.assert_metadata(ARTIFACT, f"Artifact: {value}\nReason: explained", 1)
                self.assert_metadata(f"{value}\nReason: explained",
                                     "Artifact: N/A\nReason: explained", 1)

    def test_artifact_reference_takes_priority_over_na_note(self):
        self.assert_metadata(ARTIFACT,
                             f"Artifact: {ARTIFACT} (N/A note)\nReason: explained", 1)
        self.assert_metadata(ARTIFACT,
                             f"Artifact: {ARTIFACT} (N/A note)\nVerdict: pass", 0)

    def test_fields_outside_compliance_section_do_not_satisfy_it(self):
        self.assert_metadata(ARTIFACT,
                             f"Artifact: {ARTIFACT}\n## Other\nVerdict: pass", 1)
        self.assert_metadata("N/A\n## Other\nReason: explained",
                             "Artifact: N/A\nReason: explained", 1)
        self.assert_metadata("N/A (docs)",
                             "Artifact: N/A\n## Other\nReason: explained", 1)

    def test_unanchored_field_text_is_not_a_populated_field(self):
        self.assert_metadata(ARTIFACT,
                             f"Artifact: {ARTIFACT}\nSee Verdict: pass", 1)
        self.assert_metadata("N/A\nSee Reason: explained",
                             "Artifact: N/A\nReason: explained", 1)

    def test_missing_sections_fail(self):
        for tracker, body in ((ARTIFACT, "## Spec Compliance\nArtifact: N/A\nReason: docs"),
                              ("## Spec Compliance Artifacts\n" + ARTIFACT,
                               f"Artifact: {ARTIFACT}\nVerdict: pass")):
            with self.subTest(tracker=tracker, body=body):
                result = self.run_checker(tracker, body)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
