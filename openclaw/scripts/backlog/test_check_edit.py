#!/usr/bin/env python3
"""Regressions for lost recovery banners during backlog archival/replacement."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest

from check_edit import check_edit
from list_statuses import CORRUPTION_GUARD_MARKERS


BANNER = "> **⚠️ DO NOT ACT ON ENTRIES BELOW WITHOUT VERIFYING FIRST.** Verify against live evidence."
TASK = "\n### Task\n- **Status:** In progress\n"


class CheckEditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.before = Path(self.tmp.name) / "before.md"
        self.after = Path(self.tmp.name) / "after.md"

    def pair(self, before: str, after: str) -> dict:
        self.before.write_text(before, encoding="utf-8")
        self.after.write_text(after, encoding="utf-8")
        original = self.before.read_bytes()
        proposed = self.after.read_bytes()
        result = check_edit(self.before, self.after)
        self.assertEqual(self.before.read_bytes(), original)
        self.assertEqual(self.after.read_bytes(), proposed)
        return result

    def test_archived_banner_is_rejected_for_each_marker(self):
        for marker in CORRUPTION_GUARD_MARKERS:
            with self.subTest(marker=marker):
                result = self.pair(f"> {marker}\n" + TASK, TASK)
                self.assertFalse(result["ok"])
                self.assertEqual(result["missingMarkers"], [marker])

    def test_wording_change_with_marker_retained_is_rejected(self):
        result = self.pair(BANNER + TASK, BANNER.replace("Verify", "Ignore") + TASK)
        self.assertFalse(result["ok"])
        self.assertEqual(result["missingGuardLines"], 1)

    def test_status_update_and_displaced_banner_pass(self):
        result = self.pair(BANNER + TASK, "\n" * 25 + TASK.replace("In progress", "Done") + BANNER)
        self.assertTrue(result["ok"])

    def test_duplicate_line_loss_is_rejected(self):
        result = self.pair(BANNER + "\n" + BANNER + TASK, BANNER + TASK)
        self.assertFalse(result["ok"])
        self.assertEqual(result["missingGuardLines"], 1)

    def test_guard_free_baseline_and_new_guard_pass(self):
        self.assertTrue(self.pair(TASK, TASK.replace("In progress", "Done"))["ok"])
        self.assertTrue(self.pair(TASK, BANNER + TASK)["ok"])

    def test_unrelated_guard_cannot_replace_original(self):
        self.assertFalse(self.pair(BANNER + TASK, "> DO NOT ACT ON THIS FILE\n" + TASK)["ok"])

    def test_dropped_backlog_title_is_rejected(self):
        result = self.pair("# BACKLOG\n\n" + BANNER + TASK, BANNER + TASK)
        self.assertFalse(result["ok"])
        self.assertTrue(result["missingTitle"])
        self.assertEqual(result["missingGuardLines"], 0)

    def test_kept_or_absent_backlog_title_passes(self):
        self.assertTrue(self.pair("# BACKLOG\n" + TASK, "# BACKLOG\n\n" + TASK.replace("In progress", "Done"))["ok"])
        self.assertTrue(self.pair(TASK, TASK)["ok"])
        self.assertFalse(self.pair("# BACKLOG\n" + TASK, "# BACKLOG archive\n" + TASK)["ok"])

    def test_same_path_symlink_and_hardlink_are_rejected(self):
        self.before.write_text(BANNER, encoding="utf-8")
        self.after.symlink_to(self.before)
        hardlink = Path(self.tmp.name) / "hardlink.md"
        os.link(self.before, hardlink)
        for alias in (self.before, self.after, hardlink):
            with self.subTest(alias=alias):
                self.assertIn("error", check_edit(self.before, alias))

    def test_missing_directory_and_invalid_utf8_fail_cleanly(self):
        self.before.write_text(BANNER, encoding="utf-8")
        self.assertFalse(check_edit(self.before, self.after)["ok"])
        self.assertFalse(check_edit(self.before, Path(self.tmp.name))["ok"])
        self.after.write_bytes(b"\xff")
        self.assertIn("error", check_edit(self.before, self.after))

    def test_cli_json_exit_codes_without_task_content(self):
        for text, code in ((BANNER + TASK, 0), (TASK, 2)):
            self.pair(BANNER + TASK, text)
            proc = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("check_edit.py")),
                 "--before", str(self.before), "--after", str(self.after), "--json"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, code)
            self.assertEqual(json.loads(proc.stdout)["ok"], code == 0)
            self.assertNotIn("Status", proc.stdout)
            self.assertEqual(proc.stderr, "")

    # Open-item guard (2026-12-26): cleanup runs archived non-✅ `### ` items twice.
    def test_removed_open_item_is_rejected(self):
        before = "# BACKLOG\n\n### ✅ Done task\n- x\n\n### 🔄 🟡 Open task [topic:50]\n- y\n"
        result = self.pair(before, "# BACKLOG\n\n")
        self.assertFalse(result["ok"])
        self.assertEqual(result["removedOpenHeadings"], ["### 🔄 🟡 Open task [topic:50]"])

    def test_archiving_done_items_passes(self):
        before = "# BACKLOG\n\n### ✅ 🟢 Done task\n- x\n\n### ⏳ Open task\n- y\n"
        result = self.pair(before, "# BACKLOG\n\n### ⏳ Open task\n- y\n")
        self.assertTrue(result["ok"])
        self.assertEqual(result["removedOpenHeadings"], [])

    def test_status_emoji_change_in_place_passes(self):
        before = "# BACKLOG\n\n### 🔄 🟡 Open task — 2026-12-25\n"
        self.assertTrue(self.pair(before, "# BACKLOG\n\n### ⏸️ 🔴 Open task — 2026-12-25\n")["ok"])
        self.assertTrue(self.pair(before, "# BACKLOG\n\n### ✅ 🟡 Open task — 2026-12-25\n")["ok"])

    def test_marking_done_and_archiving_in_one_step_is_rejected(self):
        result = self.pair("# BACKLOG\n\n### 🔄 Open task\n", "# BACKLOG\n\n")
        self.assertFalse(result["ok"])

    def test_duplicate_open_heading_loss_is_rejected(self):
        before = "# BACKLOG\n\n### 🟡 GitHub reminders\n\n### 🟡 GitHub reminders\n"
        result = self.pair(before, "# BACKLOG\n\n### 🟡 GitHub reminders\n")
        self.assertFalse(result["ok"])
        self.assertEqual(len(result["removedOpenHeadings"]), 1)

    def test_allow_removed_requires_exact_heading(self):
        before = "# BACKLOG\n\n### 🔄 Open task\n\n### ⏳ Other task\n"
        self.before.write_text(before, encoding="utf-8")
        self.after.write_text("# BACKLOG\n\n", encoding="utf-8")
        result = check_edit(self.before, self.after, ("### 🔄 Open task",))
        self.assertFalse(result["ok"])
        self.assertEqual(result["removedOpenHeadings"], ["### ⏳ Other task"])
        self.assertEqual(result["allowedRemovedOpenHeadings"], ["### 🔄 Open task"])
        result = check_edit(self.before, self.after, ("### 🔄 Open task", "### ⏳ Other task"))
        self.assertTrue(result["ok"])

    def test_cli_lists_removed_open_items(self):
        self.before.write_text("# BACKLOG\n\n### 🔄 Open task\n", encoding="utf-8")
        self.after.write_text("# BACKLOG\n\n", encoding="utf-8")
        script = Path(__file__).with_name("check_edit.py")
        proc = subprocess.run(
            [sys.executable, str(script), "--before", str(self.before), "--after", str(self.after)],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("### 🔄 Open task", proc.stdout)
        proc = subprocess.run(
            [sys.executable, str(script), "--before", str(self.before), "--after", str(self.after),
             "--allow-removed", "### 🔄 Open task"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 0)

    def test_checkmark_outside_leading_icons_is_open(self):
        before = "# BACKLOG\n\n### 🔄 🟡 guard: reject archiving open (non-✅) items\n\n### 🟢 Sync — ✅ Done\n"
        result = self.pair(before, "# BACKLOG\n\n")
        self.assertEqual(len(result["removedOpenHeadings"]), 2)
        self.assertTrue(self.pair("# BACKLOG\n\n### 🔴 ✅ done X\n", "# BACKLOG\n\n")["ok"])
        self.assertFalse(self.pair("# BACKLOG\n\n### 🔄 ✅ X\n", "# BACKLOG\n\n")["ok"])

    def test_duplicate_title_matching_is_order_independent(self):
        for before in ("### 🔄 A\n### ✅ A\n", "### ✅ A\n### 🔄 A\n"):
            with self.subTest(before=before):
                self.assertFalse(self.pair(before, "### ✅ A\n")["ok"])
                self.assertTrue(self.pair(before, "### 🔄 A\n")["ok"])
                self.assertTrue(self.pair(before, "### ⏳ A\n")["ok"])

    def test_symbols_inside_title_are_identity(self):
        self.assertFalse(self.pair("### 🔄 Deploy 🇺🇸\n", "### 🔄 Deploy 🇬🇧\n")["ok"])

    def test_fence_lookalikes_cannot_hide_removed_open_headings(self):
        for prefix in ("```pnpm test```\n", "- ```sh\n  echo\n  ```\n", "~~~~md\n~~~\n"):
            with self.subTest(prefix=prefix):
                self.assertFalse(self.pair(prefix + "### 🔄 Open\n", prefix)["ok"])

    def test_one_allowance_per_duplicate(self):
        self.before.write_text("### 🟡 Dup\n### 🟡 Dup\n", encoding="utf-8")
        self.after.write_text("", encoding="utf-8")
        self.assertFalse(check_edit(self.before, self.after, ("### 🟡 Dup",))["ok"])
        self.assertTrue(check_edit(self.before, self.after, ("### 🟡 Dup", "### 🟡 Dup"))["ok"])

    def test_done_duplicate_priority_change_cannot_mask_removed_open(self):
        result = self.pair("### 🔄 A\n### ✅ 🟡 A\n", "### ✅ 🟢 A\n")
        self.assertFalse(result["ok"])
        self.assertEqual(result["removedOpenHeadings"], ["### 🔄 A"])

    def test_allowance_is_order_independent(self):
        for before in ("### 🔄 A\n### ⏳ A\n", "### ⏳ A\n### 🔄 A\n"):
            with self.subTest(before=before):
                self.before.write_text(before, encoding="utf-8")
                self.after.write_text("### 🟡 A\n", encoding="utf-8")
                result = check_edit(self.before, self.after, ("### 🔄 A",))
                self.assertTrue(result["ok"])
                self.assertEqual(result["allowedRemovedOpenHeadings"], ["### 🔄 A"])

if __name__ == "__main__":
    unittest.main()
