import json
import os
import plistlib
import xml.etree.ElementTree as ET
from dataclasses import replace
from datetime import datetime
from functools import partial
from unittest.mock import MagicMock, patch

import pytest

from resume_automation.cli import main
from resume_automation.config import ConfigurationError, ScheduleConfig
from resume_automation.paths import get_app_paths
from resume_automation.profile_store import create_profile, load_profile, set_default_profile
from resume_automation.result import Outcome
from resume_automation.scheduling.base import SchedulerError
from resume_automation.scheduling.checkpoint import claim_due_run, initialize_checkpoint
from resume_automation.scheduling.linux import LinuxScheduler
from resume_automation.scheduling.macos import MacOSScheduler
from resume_automation.scheduling.windows import build_task_xml
from resume_automation.workflow import execute


def local(value):
    return datetime.fromisoformat(value).astimezone()


@pytest.fixture
def profiles(tmp_path, monkeypatch):
    monkeypatch.setenv("RESUME_AUTO_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.setenv("RESUME_AUTO_DATA_DIR", str(tmp_path / "data"))
    paths = get_app_paths()
    for user in ("alex", "sam"):
        resume = tmp_path / f"{user}.pdf"
        resume.write_bytes(b"%PDF-" + user.encode())
        for provider in ("naukri", "instahyre"):
            create_profile(
                paths,
                name=f"{user}-{provider}",
                username=f"{user}@example.test",
                provider=provider,
                resume_source=resume,
                link=True,
            )
    set_default_profile(paths, "alex-naukri")
    return paths


def schedule(name, *options):
    assert main(["schedule", "set", "--profile", name, *options]) == 0


def test_four_profiles_keep_independent_settings_and_claims(profiles):
    names = ["alex-naukri", "alex-instahyre", "sam-naukri", "sam-instahyre"]
    for name, hour in zip(names, ("08", "09", "10", "11"), strict=True):
        schedule(name, "--times", f"{hour}:00")
    assert [load_profile(profiles, n).schedule.rules[0].times for n in names] == [
        ("08:00",),
        ("09:00",),
        ("10:00",),
        ("11:00",),
    ]
    schedule("alex-instahyre", "--from-profile", "alex-naukri")
    schedule("sam-instahyre", "--no-catch-up")
    assert load_profile(profiles, "sam-instahyre").schedule.rules[0].times == ("11:00",)
    for name in names:
        config = load_profile(profiles, name)
        paths = profiles.profile(name)
        initialize_checkpoint(
            config.schedule, paths.data_dir / "schedule-state.json", now=local("2026-01-01T06:00")
        )
        browser, provider = MagicMock(), MagicMock()
        factory = MagicMock(return_value=provider)

        attempt = partial(
            execute,
            config,
            paths,
            scheduled=True,
            browser_factory=browser,
            provider_factory=factory,
        )

        with patch(
            "resume_automation.workflow.claim_due_run",
            side_effect=lambda s, p, **kw: claim_due_run(s, p, now=local("2026-02-01T15:00"), **kw),
        ):
            if name == "sam-instahyre":
                assert attempt().outcome == Outcome.NOT_DUE
                browser.assert_not_called()
                continue
            assert attempt().outcome == Outcome.SUCCESS
            assert attempt().outcome == Outcome.NOT_DUE
        assert factory.call_args.args[0] == name.split("-")[1]
        assert browser.call_args.args[0] == paths.browser_profile
        provider.upload_resume.assert_called_once()
        assert provider.upload_resume.call_args.args[0].name == name.split("-")[0] + ".pdf"


def test_schedule_copy_is_a_snapshot_and_never_copies_account_data(profiles):
    target = "sam-instahyre"
    original = load_profile(profiles, target)
    schedule("alex-naukri", "--times", "08:00,13:00", "--days", "MON", "--no-catch-up")
    assert main(["schedule", "add", "--profile", "alex-naukri", "--times", "17:15"]) == 0
    copied = load_profile(profiles, "alex-naukri").schedule
    assert len(copied.rules) == 2 and not copied.catch_up
    schedule(target, "--from-profile", "alex-naukri")
    assert load_profile(profiles, target) == replace(original, schedule=copied)
    schedule(target, "--from-profile", "alex-naukri", "--catch-up")
    schedule("alex-naukri", "--times", "10:00")
    assert load_profile(profiles, target).schedule == replace(copied, catch_up=True)
    assert not load_profile(profiles, "alex-naukri").schedule.catch_up


@pytest.mark.parametrize(
    "options",
    [
        [],
        ["--days", "MON"],
        ["--from-profile", "missing"],
        ["--from-profile", "sam-naukri", "--times", "19:00"],
        ["--from-profile", "../invalid"],
    ],
)
def test_bad_edits_preserve_profile(profiles, options):
    path = profiles.profile("alex-naukri").config_file
    before = path.read_bytes()
    assert main(["schedule", "set", "--profile", "alex-naukri", *options]) == 2
    assert main(["schedule", "set", "--from-profile", "sam-naukri"]) == 2
    assert path.read_bytes() == before


def test_old_profiles_and_checkpoints_default_on(profiles):
    path = profiles.profile("alex-naukri").config_file
    path.write_text(path.read_text().replace("catch_up = true\n", ""))
    rules = load_profile(profiles, "alex-naukri").schedule
    assert rules.catch_up
    state = path.with_name("checkpoint.json")
    initialize_checkpoint(rules, state, now=local("2026-01-01T08:00"))
    old = json.loads(state.read_text())
    del old["catch_up"]
    state.write_text(json.dumps(old))
    assert claim_due_run(rules, state, now=local("2026-01-01T10:00"))
    path.write_text(path.read_text().replace("[schedule]", '[schedule]\ncatch_up = "false"'))
    with pytest.raises(ConfigurationError):
        load_profile(profiles, "alex-naukri")


def test_opt_out_skips_late_callbacks_but_keeps_normal_runs(tmp_path):
    state = tmp_path / "state.json"
    off = ScheduleConfig(catch_up=False)
    initialize_checkpoint(off, state, now=local("2026-01-01T08:00"))
    assert not claim_due_run(off, state, now=local("2026-01-01T09:01"))
    assert claim_due_run(off, state, now=local("2026-01-02T09:00:59"))
    assert not claim_due_run(off, state, now=local("2026-01-02T09:00:59"))
    on = ScheduleConfig()
    with pytest.raises(SchedulerError):
        claim_due_run(on, state, now=local("2026-01-10T10:00"))
    initialize_checkpoint(on, state, now=local("2026-01-10T10:00"))
    assert not claim_due_run(on, state, now=local("2026-01-10T10:01"))
    assert claim_due_run(on, state, now=local("2026-01-11T12:00"))


def test_opt_out_native_definitions_keep_calendar_only(tmp_path):
    off = ScheduleConfig(catch_up=False)
    python = tmp_path / "venv" / "python"
    if os.name != "nt":
        python.parent.mkdir()
        python.symlink_to(tmp_path / "system-python")
    args = dict(profile_name="sam-instahyre", python_executable=python, working_directory=tmp_path)
    task = ET.fromstring(build_task_xml(off, user_id="example", **args))
    assert task.find(".//{*}CalendarTrigger") is not None
    assert task.find(".//{*}LogonTrigger") is None
    assert task.findtext(".//{*}StartWhenAvailable") == "false"
    mac = MacOSScheduler("sam-instahyre", home=tmp_path, uid=501)
    linux = LinuxScheduler("sam-instahyre", home=tmp_path)
    with patch("subprocess.run"), patch.object(mac, "_run"), patch.object(linux, "_run"):
        for scheduler in (mac, linux):
            scheduler.install_schedule(off, data_directory=tmp_path, **args)
    plist = plistlib.loads(mac.plist_path.read_bytes())
    assert not plist["RunAtLoad"] and plist["StartCalendarInterval"]
    assert plist["ProgramArguments"][0] == str(python)
    timer = linux.timer_path.read_text()
    assert "OnActiveSec" not in timer and "Persistent=true" not in timer
    assert "OnCalendar=" in timer
    assert str(python).replace("\\", "\\\\") in linux.service_path.read_text()
