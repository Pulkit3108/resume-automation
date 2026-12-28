import io
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path
from unittest.mock import patch

from resume_automation.cli import main
from resume_automation.history import daily_counts
from resume_automation.paths import AppPaths


class HistoryTests(unittest.TestCase):
    def test_old_and_new_results_and_skips(self):
        prefix = "2026-12-20 09:00:00,000 INFO resume_automation.workflow "
        completed = prefix + "automation run completed outcome="
        lines = [
            completed + "SUCCESS message=ok",
            completed + "UPLOAD_FAILED message=the upload result could not be verified",
            completed + "UPLOAD_FAILED dry_run=False scheduled=True message=rejected",
            completed + "PROFILE_NOT_READY dry_run=True scheduled=False message=timeout",
            completed + "UPLOAD_UNVERIFIED dry_run=False scheduled=True message=unknown",
            completed + "SITE_CHANGED message=missing",
            prefix + "scheduled run skipped: no unhandled schedule occurrence is due",
            "partial line",
            completed.replace("12-20", "12-19") + "SUCCESS message=old",
        ]
        day = date(2026, 12, 20)
        self.assertEqual(
            daily_counts(lines, today=day, days=1),
            {day: dict(verified=1, unknown=2, rejected=1, dry=1, other=1, skipped=1)},
        )

    def test_files_shows_local_digest_without_private_messages(self):
        with tempfile.TemporaryDirectory() as temp:
            paths = AppPaths(Path(temp) / "config", Path(temp) / "data")
            profile = paths.profile("personal")
            profile.ensure_runtime_dirs()
            profile.config_file.touch()
            prefix = (f"{date.today()} 09:00:00,123 INFO resume_automation.workflow "
                      "automation run completed outcome=SUCCESS ")
            digest = "b" * 64
            (profile.logs / "resume-auto.log.1").write_text(
                prefix + "message=private-text\n" + prefix +
                f"dry_run=False scheduled=True resume_sha256={digest} message=private-text\n"
            )
            with (
                patch("resume_automation.cli.get_app_paths", return_value=paths),
                redirect_stdout(io.StringIO()) as out,
            ):
                self.assertEqual(main(["history", "--profile", "personal", "--files"]), 0)
            self.assertIn(digest, out.getvalue())
            self.assertIn("unavailable", out.getvalue())
            self.assertNotIn("private-text", out.getvalue())

    def test_cli_reads_rotations_without_creating_a_browser_or_new_log(self):
        with tempfile.TemporaryDirectory() as temp:
            paths = AppPaths(Path(temp) / "config", Path(temp) / "data")
            profile = paths.profile("personal")
            profile.config_dir.mkdir(parents=True)
            profile.config_file.touch()
            profile.logs.mkdir(parents=True)
            log = profile.logs / "resume-auto.log.1"
            log.write_text(
                f"{date.today()} 09:00:00,123 INFO resume_automation.workflow "
                "automation run completed outcome=SUCCESS message=private-text\n"
            )
            output = io.StringIO()
            with (
                patch("resume_automation.cli.get_app_paths", return_value=paths),
                redirect_stdout(output),
            ):
                self.assertEqual(main(["history", "--profile", "personal"]), 0)
            self.assertIn("Days with verified uploads: 1 of 1", output.getvalue())
            self.assertNotIn("private-text", output.getvalue())
            self.assertEqual(list(profile.logs.iterdir()), [log])
