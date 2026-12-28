from __future__ import annotations

import hashlib
import os
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

from resume_automation.config import AppConfig, ScheduleConfig, ScheduleRule
from resume_automation.paths import AppPaths
from resume_automation.providers.base import (
    ProfileNotReadyError,
    UploadRejectedError,
    UploadVerificationError,
)
from resume_automation.result import Outcome
from resume_automation.run_lock import RunLock
from resume_automation.scheduling.base import SchedulerError
from resume_automation.scheduling.checkpoint import claim_due_run, initialize_checkpoint
from resume_automation.workflow import execute


def local(value: str) -> datetime:
    return datetime.fromisoformat(value).astimezone()


class ScheduleCatchupTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        resume = root / "resume.pdf"
        resume.write_bytes(b"%PDF-test")
        self.paths = AppPaths(root / "config", root / "data")
        self.state = self.paths.data_dir / "schedule-state.json"
        self.schedule = ScheduleConfig(rules=(ScheduleRule(times=("09:00", "13:00")),))
        self.config = AppConfig(resume_path=resume, schedule=self.schedule)
        initialize_checkpoint(self.schedule, self.state, now=local("2026-11-16T08:00"))

    def claim(self, value: str, **options: object) -> bool:
        return claim_due_run(self.schedule, self.state, now=local(value), **options)

    def test_claim_logs_local_slot_start_and_reason(self) -> None:
        with self.assertLogs("resume_automation.scheduling.checkpoint", level="INFO") as logs:
            self.assertTrue(self.claim("2026-11-16T10:00"))
            self.assertFalse(self.claim("2026-11-16T10:01"))
        self.assertIn("slot=2026-11-16T", logs.output[0])
        self.assertIn("start=2026-11-16T10:00", logs.output[0])
        self.assertIn("reason=past_due", logs.output[0])
        self.assertIn("reason=no_unhandled_slot", logs.output[1])

    def test_missed_morning_runs_once_and_afternoon_stays_scheduled(self) -> None:
        self.assertTrue(self.claim("2026-11-16T10:00"))
        self.assertFalse(self.claim("2026-11-16T10:01"))
        self.assertFalse(self.claim("2026-11-16T12:59"))
        self.assertTrue(self.claim("2026-11-16T13:00"))
        self.assertFalse(self.claim("2026-11-16T13:00:30"))

    def test_login_before_first_due_time_does_not_run(self) -> None:
        self.assertFalse(self.claim("2026-11-16T08:30"))

    def test_multiple_weeks_offline_coalesce_to_one_attempt(self) -> None:
        self.assertTrue(self.claim("2027-02-16T14:00"))
        self.assertFalse(self.claim("2027-02-16T14:01"))
        self.assertTrue(self.claim("2027-02-17T09:00"))

    def test_login_and_calendar_trigger_for_same_slot_do_not_duplicate(self) -> None:
        self.assertTrue(self.claim("2026-11-16T09:00"))
        self.assertFalse(self.claim("2026-11-16T09:00"))

    def test_dry_run_does_not_consume_pending_work(self) -> None:
        before = self.state.read_bytes()
        self.assertTrue(self.claim("2026-11-16T10:00", dry_run=True))
        self.assertEqual(before, self.state.read_bytes())
        self.assertTrue(self.claim("2026-11-16T10:01"))

    def test_reinstall_preserves_unhandled_backlog(self) -> None:
        initialize_checkpoint(self.schedule, self.state, now=local("2026-11-16T10:00"))
        self.assertTrue(self.claim("2026-11-16T10:01"))
        initialize_checkpoint(self.schedule, self.state, now=local("2026-11-16T10:02"))
        self.assertFalse(self.claim("2026-11-16T10:03"))

    def test_first_install_does_not_create_preinstallation_backlog(self) -> None:
        self.state.unlink()
        initialize_checkpoint(self.schedule, self.state, now=local("2026-11-16T10:00"))
        self.assertFalse(self.claim("2026-11-16T10:01"))
        self.assertTrue(self.claim("2026-11-16T13:00"))

    def test_selected_weekdays_and_independent_rules(self) -> None:
        self.schedule = ScheduleConfig(
            rules=(
                ScheduleRule(times=("09:00",), days=("MON",)),
                ScheduleRule(times=("13:00",), days=("WED",)),
            )
        )
        initialize_checkpoint(self.schedule, self.state, now=local("2026-11-16T08:00"))
        self.assertFalse(self.claim("2026-11-16T08:30"))
        self.assertTrue(self.claim("2026-11-17T10:00"))  # Tuesday catches Monday.
        self.assertFalse(self.claim("2026-11-18T12:59"))
        self.assertTrue(self.claim("2026-11-18T13:00"))

    def test_rule_changes_require_install_then_start_a_new_baseline(self) -> None:
        self.schedule = ScheduleConfig(rules=(ScheduleRule(times=("11:00",)),))
        with self.assertRaisesRegex(SchedulerError, "rules changed"):
            self.claim("2026-11-16T12:00")
        initialize_checkpoint(self.schedule, self.state, now=local("2026-11-16T12:00"))
        self.assertFalse(self.claim("2026-11-16T12:01"))
        self.assertTrue(self.claim("2026-11-17T11:00"))

    def test_missing_or_corrupt_state_fails_closed(self) -> None:
        self.state.unlink()
        with self.assertRaisesRegex(SchedulerError, "checkpoint missing"):
            self.claim("2026-11-16T10:00")
        for payload in ["bad json", "[]", "{}", '{"rules": [], "checked_through": "bad"}']:
            self.state.write_text(payload)
            with self.assertRaisesRegex(SchedulerError, "checkpoint is unreadable"):
                self.claim("2026-11-16T10:00")

    def test_backwards_clock_does_not_repeat_work(self) -> None:
        self.assertTrue(self.claim("2026-11-16T13:30"))
        self.assertFalse(self.claim("2026-11-16T10:00"))
        self.assertFalse(self.claim("2026-11-16T13:31"))

    def _execute(self, value: str, *, dry_run: bool = False, provider: MagicMock | None = None):
        browser = MagicMock()
        provider = provider or MagicMock()
        with patch(
            "resume_automation.workflow.claim_due_run",
            side_effect=lambda schedule, path, **kw: claim_due_run(
                schedule, path, now=local(value), **kw
            ),
        ):
            result = execute(
                self.config,
                self.paths,
                scheduled=True,
                dry_run=dry_run,
                browser_factory=browser,
                provider_factory=lambda *a, **kw: provider,
            )
        return result, browser, provider

    def test_schedule_rereads_source_and_hashes_exact_snapshot(self):
        path = self.config.resume_path
        provider = MagicMock()
        provider.open_profile.side_effect = lambda: path.write_bytes(b"%PDF-next")
        result, _, _ = self._execute("2026-11-16T10:00", provider=provider)
        sent = provider.upload_resume.call_args.args[0]
        self.assertEqual(sent.content, b"%PDF-test")
        self.assertEqual(result.resume_sha256, hashlib.sha256(sent.content).hexdigest())
        result, _, provider = self._execute("2026-11-17T10:00")
        self.assertEqual(provider.upload_resume.call_args.args[0].content, b"%PDF-next")
        self.assertEqual(result.resume_sha256, hashlib.sha256(b"%PDF-next").hexdigest())
        self.assertIn(result.resume_sha256, self.paths.last_result.read_text())

    def test_missing_file_cannot_launch_browser_or_fall_back(self):
        self.config.resume_path.unlink()
        result, browser, provider = self._execute("2026-11-16T10:00")
        self.assertEqual(result.outcome, Outcome.CONFIG_ERROR)
        browser.assert_not_called()
        provider.upload_resume.assert_not_called()

    def test_workflow_claims_before_browser_and_skips_duplicate_without_overwriting_result(self):
        result, _, provider = self._execute("2026-11-16T10:00")
        self.assertEqual(Outcome.SUCCESS, result.outcome)
        provider.upload_resume.assert_called_once()
        saved_result = self.paths.last_result.read_bytes()
        result, browser, _ = self._execute("2026-11-16T10:01")
        self.assertEqual(Outcome.NOT_DUE, result.outcome)
        self.assertEqual(0, result.exit_code)
        browser.assert_not_called()
        self.assertEqual(saved_result, self.paths.last_result.read_bytes())

    def test_unverified_upload_is_not_replayed_by_next_startup(self) -> None:
        provider = MagicMock()
        provider.upload_resume.side_effect = UploadVerificationError("unknown")
        result, _, _ = self._execute("2026-11-16T10:00", provider=provider)
        self.assertEqual(Outcome.UPLOAD_UNVERIFIED, result.outcome)
        result, browser, _ = self._execute("2026-11-16T10:01")
        self.assertEqual(Outcome.NOT_DUE, result.outcome)
        browser.assert_not_called()

    def test_rejected_upload_has_distinct_result_and_no_replay(self):
        provider = MagicMock()
        provider.upload_resume.side_effect = UploadRejectedError("rejected")
        result, _, _ = self._execute("2026-11-16T09:00", provider=provider)
        self.assertEqual(Outcome.UPLOAD_FAILED, result.outcome)
        self.assertEqual(5, result.exit_code)
        result, browser, _ = self._execute("2026-11-16T09:01")
        self.assertEqual(Outcome.NOT_DUE, result.outcome)
        browser.assert_not_called()
        provider.upload_resume.assert_called_once()

    def test_profile_not_ready_stops_before_upload(self):
        provider = MagicMock()
        provider.inspect_resume_section.side_effect = ProfileNotReadyError()
        result, _, _ = self._execute("2026-11-16T09:00", provider=provider)
        self.assertEqual(Outcome.PROFILE_NOT_READY, result.outcome)
        self.assertEqual(12, result.exit_code)
        provider.upload_resume.assert_not_called()

    def test_active_run_cannot_consume_checkpoint(self) -> None:
        before = self.state.read_bytes()
        with RunLock(self.paths.run_lock):
            result, browser, _ = self._execute("2026-11-16T10:00")
        self.assertEqual(Outcome.ALREADY_RUNNING, result.outcome)
        browser.assert_not_called()
        self.assertEqual(before, self.state.read_bytes())
        self.assertTrue(self.claim("2026-11-16T10:01"))

    def test_workflow_dry_run_leaves_scheduled_upload_due(self) -> None:
        result, _, provider = self._execute("2026-11-16T10:00", dry_run=True)
        self.assertEqual(Outcome.DRY_RUN_SUCCESS, result.outcome)
        provider.upload_resume.assert_not_called()
        result, _, provider = self._execute("2026-11-16T10:01")
        self.assertEqual(Outcome.SUCCESS, result.outcome)
        provider.upload_resume.assert_called_once()

    def test_manual_run_is_still_explicit_and_does_not_consume_schedule(self) -> None:
        before = self.state.read_bytes()
        execute(self.config, self.paths, browser_factory=MagicMock(), provider_factory=MagicMock())
        self.assertEqual(before, self.state.read_bytes())

    def test_corrupt_state_prevents_browser_launch(self) -> None:
        self.state.write_text("not json")
        result, browser, _ = self._execute("2026-11-16T10:00")
        self.assertEqual(Outcome.CONFIG_ERROR, result.outcome)
        browser.assert_not_called()

    def test_checkpoint_is_claimed_before_a_browser_startup_crash(self) -> None:
        def crash(*args, **kwargs):
            self.assertFalse(self.claim("2026-11-16T10:00"))
            raise RuntimeError("browser could not start")

        with patch(
            "resume_automation.workflow.claim_due_run",
            side_effect=lambda schedule, path, **kw: claim_due_run(
                schedule, path, now=local("2026-11-16T10:00"), **kw
            ),
        ):
            result = execute(self.config, self.paths, scheduled=True, browser_factory=crash)
        self.assertEqual(Outcome.INTERNAL_ERROR, result.outcome)
        self.assertFalse(self.claim("2026-11-16T10:01"))

    def test_profiles_keep_independent_checkpoints(self) -> None:
        second = self.paths.data_dir / "other" / "schedule-state.json"
        initialize_checkpoint(self.schedule, second, now=local("2026-11-16T08:00"))
        self.assertTrue(self.claim("2026-11-16T10:00"))
        self.assertTrue(claim_due_run(self.schedule, second, now=local("2026-11-16T10:01")))

    @unittest.skipUnless(hasattr(time, "tzset"), "requires POSIX timezone support")
    def test_nonexistent_dst_time_does_not_create_an_early_catchup(self) -> None:
        try:
            with patch.dict(os.environ, {"TZ": "America/New_York"}):
                time.tzset()
                self.schedule = ScheduleConfig(rules=(ScheduleRule(times=("02:30",)),))
                initialize_checkpoint(self.schedule, self.state, now=local("2026-03-07T23:00"))
                self.assertFalse(self.claim("2026-03-08T01:45"))
                self.assertFalse(self.claim("2026-03-08T03:45"))
                self.assertTrue(self.claim("2026-03-09T02:30"))
        finally:
            time.tzset()

    @unittest.skipUnless(hasattr(time, "tzset"), "requires POSIX timezone support")
    def test_dst_fallback_does_not_duplicate_same_local_slot(self) -> None:
        try:
            with patch.dict(os.environ, {"TZ": "America/New_York"}):
                time.tzset()
                self.schedule = ScheduleConfig(rules=(ScheduleRule(times=("01:30",)),))
                initialize_checkpoint(self.schedule, self.state, now=local("2026-10-31T23:00"))
                first = local("2026-11-01T01:45")
                self.assertTrue(claim_due_run(self.schedule, self.state, now=first))
                self.assertFalse(
                    claim_due_run(self.schedule, self.state, now=first + timedelta(hours=1))
                )
        finally:
            time.tzset()


if __name__ == "__main__":
    unittest.main()
