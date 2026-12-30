from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
from typing import Any

from resume_automation.config import DAY_NAMES, ScheduleConfig
from resume_automation.scheduling.base import SchedulerError

LOGGER = logging.getLogger(__name__)


def initialize_checkpoint(
    schedule: ScheduleConfig, path: Path, *, now: datetime | None = None
) -> None:
    """Start tracking at installation; preserve progress when reinstalling the same rules.

    The caller must hold the profile run lock, as for claim_due_run.
    """
    state = _read(path) if path.exists() else None
    if state is not None and _matches(state, schedule):
        return
    _write(path, schedule, now or datetime.now().astimezone())


def claim_due_run(
    schedule: ScheduleConfig,
    path: Path,
    *,
    now: datetime | None = None,
    dry_run: bool = False,
) -> bool:
    """Coalesce all due slots into one attempt, while the profile run lock is held."""
    if not path.exists():
        raise SchedulerError("schedule checkpoint missing; run 'resume-auto schedule install'")
    state = _read(path)
    if not _matches(state, schedule):
        raise SchedulerError("schedule rules changed; run 'resume-auto schedule install'")
    current = now or datetime.now().astimezone()
    due = _latest_due(schedule, current)
    if due is None or due <= datetime.fromisoformat(state["checked_through"]):
        LOGGER.info("schedule check start=%s reason=no_unhandled_slot", current.isoformat())
        return False
    # Native timers can still deliver a delayed callback after sleep.
    delay = int((current.astimezone(UTC) - due).total_seconds())
    if not schedule.catch_up and delay >= 60:
        LOGGER.info("schedule check start=%s reason=catch_up_disabled", current.isoformat())
        return False
    # Persist BEFORE opening the browser: even a crash or unverified upload must not
    # cause repeated automatic uploads for this same backlog.
    if not dry_run:
        _write(path, schedule, current)
    LOGGER.info(
        "schedule slot=%s start=%s delay_seconds=%d reason=%s dry_run=%s",
        due.astimezone().isoformat(),
        current.isoformat(),
        delay,
        "past_due" if delay >= 60 else "due_minute",
        dry_run,
    )
    return True


def _latest_due(schedule: ScheduleConfig, now: datetime) -> datetime | None:
    if now.tzinfo is None:
        raise ValueError("schedule time must include a timezone")
    local_date = now.astimezone().date()
    candidates: list[datetime] = []
    # Two weeks also covers a weekly time skipped by a daylight-saving transition.
    # Runtime is bounded regardless of how long the machine was off.
    for offset in range(15):
        day = local_date - timedelta(days=offset)
        for rule in schedule.rules:
            if rule.days and DAY_NAMES[day.weekday()] not in rule.days:
                continue
            for value in rule.times:
                wall_time = datetime.combine(day, time.fromisoformat(value))
                candidate = wall_time.astimezone(UTC)
                if candidate.astimezone().replace(tzinfo=None) != wall_time:
                    continue  # Nonexistent local time during a DST spring-forward.
                if candidate <= now:
                    candidates.append(candidate)
    return max(candidates, default=None)


def _matches(state: dict[str, Any], schedule: ScheduleConfig) -> bool:
    # Older checkpoints always used catch-up.
    return state["rules"] == _rules(schedule) and state.get("catch_up", True) is schedule.catch_up


def _rules(schedule: ScheduleConfig) -> list[str]:
    return sorted(
        f"{day}@{value}"
        for rule in schedule.rules
        for day in (rule.days or DAY_NAMES)
        for value in rule.times
    )


def _read(path: Path) -> dict[str, Any]:
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(state, dict) or not isinstance(state.get("catch_up", True), bool):
            raise ValueError("invalid catch-up setting")
        if not isinstance(state["rules"], list):
            raise ValueError("invalid rules")
        checkpoint = datetime.fromisoformat(state["checked_through"])
        if checkpoint.tzinfo is None:
            raise ValueError("missing timezone")
        return state
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SchedulerError(
            "schedule checkpoint is unreadable; inspect local state and the last run "
            "before resetting it and reinstalling the schedule"
        ) from error


def _write(path: Path, schedule: ScheduleConfig, checked_through: datetime) -> None:
    if checked_through.tzinfo is None:
        raise ValueError("schedule checkpoint must include a timezone")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(
            {
                "rules": _rules(schedule),
                "catch_up": schedule.catch_up,
                "checked_through": checked_through.astimezone(UTC).isoformat(),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)
