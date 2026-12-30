from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path

from resume_automation.config import (
    ConfigurationError,
    ScheduleConfig,
    ScheduleRule,
    load_config,
    write_config,
)
from resume_automation.paths import ProfilePaths, get_app_paths
from resume_automation.profile_store import load_profile
from resume_automation.run_lock import RunLock
from resume_automation.scheduling import scheduler_for_profile
from resume_automation.scheduling.checkpoint import initialize_checkpoint
from resume_automation.workflow import execute


def add_schedule_parser(
    commands: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    schedule = commands.add_parser("schedule", help="configure and manage the native scheduler")
    schedule_commands = schedule.add_subparsers(dest="schedule_command", required=True)
    for name in ("set", "add"):
        command = schedule_commands.add_parser(name)
        command.add_argument("--profile")
        if name == "set":
            command.add_argument(
                "--from-profile", help="copy another profile's schedule once"
            )
            command.add_argument(
                "--catch-up", action=argparse.BooleanOptionalAction,
                help="combine missed times into one attempt (default on)",
            )
        command.add_argument("--times", required=name == "add", help="comma-separated HH:MM times")
        command.add_argument("--days", help="comma-separated MON,TUE,...; omit for every day")
    install = schedule_commands.add_parser("install")
    install.add_argument("--profile")
    install.add_argument("--yes", action="store_true", help="skip confirmation")
    for name in ("list", "run-now", "remove"):
        command = schedule_commands.add_parser(name)
        command.add_argument("--profile")
    show = schedule_commands.add_parser("show")
    show.add_argument("--profile")
    show.add_argument("--verbose", action="store_true", dest="schedule_verbose")


def handle_schedule(
    args: argparse.Namespace,
    config_path: Path,
    paths: ProfilePaths,
    profile_name: str,
    *,
    python_executable: Path,
) -> int:
    if args.schedule_command == "run-now":
        result = execute(load_config(config_path), paths)
        print(f"{result.outcome.value}: {result.message}")
        return result.exit_code
    if args.schedule_command == "remove":
        scheduler = scheduler_for_profile(profile_name)
        if scheduler.is_installed():
            scheduler.remove()
            print(f"Schedule removed for profile: {profile_name}")
        else:
            print(f"Schedule is already absent for profile: {profile_name}")
        return 0

    config = load_config(config_path)
    if args.schedule_command == "show":
        scheduler = scheduler_for_profile(profile_name)
        print(f"Profile: {profile_name}")
        print(f"Schedule: {schedule_summary(config.schedule)}")
        if not scheduler.is_installed():
            print("Status: Not installed")
            print(f"Next: resume-auto schedule install --profile {profile_name}")
            return 0
        if args.schedule_verbose:
            print(scheduler.show(verbose=True))
        else:
            print(scheduler.show())
        return 0
    if args.schedule_command in {"set", "add"}:
        updated = replace(config, schedule=_updated_schedule(args, config.schedule))
        write_config(updated, config_path)
        print(f"Schedule saved: {schedule_summary(updated.schedule)}")
        print(f"Next: resume-auto schedule install --profile {profile_name}")
        return 0
    if args.schedule_command == "list":
        print(f"Schedule: {schedule_summary(config.schedule)}")
        return 0

    scheduler = scheduler_for_profile(profile_name)
    print(f"Install schedule: {schedule_summary(config.schedule)}")
    if not args.yes and not _prompt_yes_no("Continue", False):
        print("Schedule installation cancelled.")
        return 1
    with RunLock(paths.run_lock):
        initialize_checkpoint(config.schedule, paths.data_dir / "schedule-state.json")
    scheduler.install_schedule(
        config.schedule,
        python_executable=python_executable,
        working_directory=paths.config_dir,
        data_directory=paths.data_dir,
        profile_name=profile_name,
    )
    print(f"Schedule installed for profile: {profile_name}")
    print(f"Schedule: {schedule_summary(config.schedule)}")
    print(f"Next: resume-auto schedule show --profile {profile_name}")
    return 0


def _updated_schedule(args: argparse.Namespace, schedule: ScheduleConfig) -> ScheduleConfig:
    if args.schedule_command == "add":
        rule = _schedule_rule(args.times, args.days)
        return replace(schedule, rules=(*schedule.rules, rule))

    if args.days is not None and args.times is None:
        raise ConfigurationError("--days requires --times")
    if args.from_profile is not None:
        if not args.profile or args.times is not None:
            raise ConfigurationError("--from-profile needs --profile and excludes --times")
        source = load_profile(get_app_paths(), args.from_profile, require_resume=False)
        schedule = source.schedule
    elif args.times is not None:
        schedule = replace(schedule, rules=(_schedule_rule(args.times, args.days),))
    elif args.catch_up is None:
        raise ConfigurationError("specify --times, --from-profile or a catch-up option")
    if args.catch_up is not None:
        schedule = replace(schedule, catch_up=args.catch_up)
    return schedule


def schedule_summary(schedule: ScheduleConfig) -> str:
    rules = "; ".join(
        f"{','.join(rule.days) if rule.days else 'every day'} at {','.join(rule.times)}"
        for rule in schedule.rules
    )
    return f"{rules} | catch-up {'on' if schedule.catch_up else 'off'}"


def _schedule_rule(times_value: str, days_value: str | None) -> ScheduleRule:
    times = tuple(value.strip() for value in times_value.split(",") if value.strip())
    days = tuple(
        value.strip().upper() for value in (days_value or "").split(",") if value.strip()
    )
    return ScheduleRule(times=times, days=days)


def _prompt_yes_no(label: str, default: bool) -> bool:
    default_text = "Y/n" if default else "y/N"
    value = input(f"{label} [{default_text}]: ").strip().lower()
    if not value:
        return default
    if value in {"y", "yes"}:
        return True
    if value in {"n", "no"}:
        return False
    raise ConfigurationError(f"invalid yes/no response for {label}")
