"""Summarize retained profile logs without reading credentials or browser state."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from datetime import date, timedelta
from pathlib import Path

from resume_automation.result import Outcome

_EVENT = re.compile(
    r"^(\d{4}-\d{2}-\d{2}) \d\d:\d\d:\d\d,\d+ (?:INFO|WARNING) "
    r"resume_automation\.workflow (?:scheduled run skipped:|"
    r"automation run completed outcome=([A-Z_]+)\b)"
)


def daily_counts(lines: Iterable[str], *, today: date, days: int) -> dict[date, Counter[str]]:
    start = today - timedelta(days=days - 1)
    counts = defaultdict(Counter)
    for line in lines:
        match = _EVENT.match(line)
        if not match:
            continue
        try:
            day = date.fromisoformat(match[1])
            outcome = Outcome(match[2]) if match[2] else Outcome.NOT_DUE
        except ValueError:
            continue
        if not start <= day <= today:
            continue
        if outcome == Outcome.NOT_DUE:
            column = "skipped"
        elif outcome == Outcome.DRY_RUN_SUCCESS or line[match.end() :].startswith(" dry_run=True "):
            column = "dry"
        elif outcome == Outcome.SUCCESS:
            column = "verified"
        elif outcome == Outcome.UPLOAD_UNVERIFIED or (
            outcome == Outcome.UPLOAD_FAILED and "could not be verified" in line
        ):
            column = "unknown"
        elif outcome == Outcome.UPLOAD_FAILED:
            column = "rejected"
        else:
            column = "other"
        counts[day][column] += 1
    return counts


def _lines(logs: Path) -> Iterator[str]:
    for suffix in (".5", ".4", ".3", ".2", ".1", ""):
        path = logs / f"resume-auto.log{suffix}"
        try:
            with path.open(encoding="utf-8", errors="replace") as stream:
                yield from stream
        except FileNotFoundError:
            continue


def print_history(logs: Path, *, days: int, files: bool = False) -> None:
    if files:
        today = date.today()
        start = today - timedelta(days=days - 1)
        print("Local time           Outcome             Local SHA-256 (before upload)")
        for line in _lines(logs):
            match = _EVENT.match(line)
            if not match or not match[2] or not start.isoformat() <= match[1] <= today.isoformat():
                continue
            fingerprint = re.search(r" resume_sha256=([a-f0-9]{64}) ", line)
            digest = fingerprint[1] if fingerprint else "unavailable"
            print(f"{line[:19]}  {match[2]:<19} {digest}")
        return
    counts = daily_counts(_lines(logs), today=date.today(), days=days)
    if not counts:
        print("No retained run records for this period.")
        return
    columns = ("verified", "unknown", "rejected", "other", "dry", "skipped")
    print("Local date  " + "".join(f"{column:>10}" for column in columns))
    for day, row in sorted(counts.items(), reverse=True):
        print(f"{day}  " + "".join(f"{row[column]:10}" for column in columns))
    total = sum(counts.values(), Counter())
    print("Total       " + "".join(f"{total[column]:10}" for column in columns))
    verified = sum(row["verified"] > 0 for row in counts.values())
    print(f"Days with verified uploads: {verified} of {len(counts)} recorded days")
    print("Unknown = unverified upload. Other = remaining errors. Dry includes dry-run errors.")
