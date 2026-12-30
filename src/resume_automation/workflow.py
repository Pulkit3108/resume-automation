from __future__ import annotations

import logging
import shutil
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from resume_automation.browser_session import BrowserDependencyError, BrowserSession
from resume_automation.config import AppConfig, ConfigurationError
from resume_automation.notifications import send_notification
from resume_automation.paths import AppPaths, ProfilePaths
from resume_automation.providers import create_provider
from resume_automation.providers.base import (
    AuthenticationRequired,
    PortalAccessDenied,
    ProfileNotReadyError,
    SiteContractError,
    UploadRejectedError,
    UploadVerificationError,
)
from resume_automation.result import Outcome, RunResult
from resume_automation.resume_file import ResumeFile, read_resume
from resume_automation.run_lock import AlreadyRunningError, RunLock
from resume_automation.scheduling.base import SchedulerError
from resume_automation.scheduling.checkpoint import claim_due_run

LOGGER = logging.getLogger(__name__)
BrowserFactory = Callable[..., Any]
ProviderFactory = Callable[..., Any]


def execute(
    config: AppConfig,
    paths: AppPaths | ProfilePaths,
    *,
    dry_run: bool = False,
    headed: bool = False,
    scheduled: bool = False,
    browser_factory: BrowserFactory = BrowserSession,
    provider_factory: ProviderFactory = create_provider,
) -> RunResult:
    def finish(result: RunResult) -> RunResult:
        result.write(paths.last_result)
        log = LOGGER.info if result.exit_code == 0 else LOGGER.warning
        log(
            "automation run completed outcome=%s dry_run=%s scheduled=%s "
            "resume_sha256=%s message=%s",
            result.outcome, dry_run, scheduled, result.resume_sha256 or "-", result.message,
        )
        send_notification(config.notification, result)
        return result

    try:
        config.validate(require_resume=False)
    except ConfigurationError as error:
        return finish(RunResult.create(Outcome.CONFIG_ERROR, str(error)))

    paths.ensure_runtime_dirs()
    _remove_expired_artifacts(paths.artifacts, config.artifact_retention_days)

    try:
        with RunLock(paths.run_lock):
            if scheduled:
                try:
                    due = claim_due_run(
                        config.schedule,
                        paths.data_dir / "schedule-state.json",
                        dry_run=dry_run,
                    )
                except SchedulerError as error:
                    return finish(RunResult.create(Outcome.CONFIG_ERROR, str(error)))
                if not due:
                    result = RunResult.create(
                        Outcome.NOT_DUE, "no unhandled schedule occurrence is due"
                    )
                    LOGGER.info("scheduled run skipped: %s", result.message)
                    return result
            try:
                resume = read_resume(config.resume_path, config.max_resume_mb)
            except ConfigurationError as error:
                return finish(RunResult.create(Outcome.CONFIG_ERROR, str(error)))
            result = _execute_locked(
                config,
                resume,
                paths,
                dry_run=dry_run,
                headed=headed,
                browser_factory=browser_factory,
                provider_factory=provider_factory,
            )
            return finish(replace(result, resume_sha256=resume.sha256))
    except AlreadyRunningError:
        return finish(RunResult.create(Outcome.ALREADY_RUNNING, "another automation run is active"))


def _execute_locked(
    config: AppConfig,
    resume: ResumeFile,
    paths: AppPaths | ProfilePaths,
    *,
    dry_run: bool,
    headed: bool,
    browser_factory: BrowserFactory,
    provider_factory: ProviderFactory,
) -> RunResult:
    session: Any = None
    artifact_dir: Path | None = None
    try:
        with browser_factory(
            paths.browser_profile,
            browser_channel=config.browser_channel,
            browser_mode="headed" if headed else config.browser_mode,
            timeout_seconds=config.timeout_seconds,
        ) as session:
            try:
                provider = provider_factory(
                    config.provider,
                    session.page,
                    timeout_seconds=config.timeout_seconds,
                )
                provider.open_profile()
                provider.inspect_resume_section()
                if dry_run:
                    return RunResult.create(
                        Outcome.DRY_RUN_SUCCESS,
                        "dry run succeeded; resume upload control is available",
                    )

                provider.upload_resume(resume)
                return RunResult.create(Outcome.SUCCESS, "resume upload confirmed by the portal")
            except Exception:
                artifact_dir = _new_artifact_dir(paths.artifacts)
                session.capture_failure(artifact_dir)
                raise
    except BrowserDependencyError as error:
        result = RunResult.create(Outcome.DEPENDENCY_ERROR, str(error))
    except AuthenticationRequired:
        result = RunResult.create(
            Outcome.AUTH_REQUIRED,
            f"login is required; run 'resume-auto login --profile {config.profile_name}'",
            artifact_dir,
        )
    except PortalAccessDenied:
        result = RunResult.create(
            Outcome.ACCESS_DENIED,
            "the portal denied this browser session; "
            "inspect the retained artifacts before retrying",
            artifact_dir,
        )
    except SiteContractError:
        result = RunResult.create(
            Outcome.SITE_CHANGED,
            "the portal profile page no longer matches the expected contract",
            artifact_dir,
        )
    except ProfileNotReadyError:
        result = RunResult.create(
            Outcome.PROFILE_NOT_READY,
            "profile or resume control unavailable after one refresh; no file selected",
            artifact_dir,
        )
    except UploadRejectedError:
        result = RunResult.create(
            Outcome.UPLOAD_FAILED, "portal rejected the upload; inspect diagnostics", artifact_dir
        )
    except UploadVerificationError:
        result = RunResult.create(
            Outcome.UPLOAD_UNVERIFIED,
            "the upload result could not be verified; do not retry automatically",
            artifact_dir,
        )
    except Exception as error:
        LOGGER.exception("automation run failed with %s", type(error).__name__)
        outcome = (
            Outcome.NETWORK_ERROR
            if "timeout" in type(error).__name__.lower()
            else Outcome.INTERNAL_ERROR
        )
        result = RunResult.create(
            outcome,
            "the browser workflow failed; inspect the local diagnostic artifacts",
            artifact_dir,
        )

    return result


def _new_artifact_dir(root: Path) -> Path:
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    candidate = root / timestamp
    suffix = 1
    while candidate.exists():
        candidate = root / f"{timestamp}-{suffix}"
        suffix += 1
    candidate.mkdir(parents=True)
    return candidate


def _remove_expired_artifacts(root: Path, retention_days: int) -> None:
    cutoff = datetime.now(UTC) - timedelta(days=retention_days)
    for child in root.iterdir() if root.exists() else ():
        if not child.is_dir():
            continue
        modified = datetime.fromtimestamp(child.stat().st_mtime, UTC)
        if modified < cutoff:
            shutil.rmtree(child)
