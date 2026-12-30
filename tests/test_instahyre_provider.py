from unittest.mock import MagicMock

import pytest

from resume_automation.cli import build_parser
from resume_automation.paths import AppPaths
from resume_automation.profile_store import create_profile, load_profile
from resume_automation.providers import create_provider
from resume_automation.providers.base import (
    AuthenticationRequired,
    AuthState,
    PortalAccessDenied,
    ProfileNotReadyError,
    SiteContractError,
    UploadVerificationError,
)
from resume_automation.providers.instahyre import (
    CHALLENGE,
    EMAIL,
    LOGIN_URL,
    PASSWORD,
    PROFILE_URL,
    RESUME,
    SUBMIT,
    UPDATED,
    InstahyreProvider,
)
from resume_automation.resume_file import ResumeFile


def test_separate_linked_profiles(tmp_path):
    paths = AppPaths(tmp_path / "config", tmp_path / "data")
    source = tmp_path / "resume.pdf"
    source.write_bytes(b"%PDF-test")
    for name, options in (("first", []), ("second", ["--provider", "instahyre"])):
        args = build_parser().parse_args(["profile", "create", name, *options])
        create_profile(
            paths,
            name=name,
            username="candidate@example.test",
            resume_source=source,
            link=True,
            provider=args.provider,
        )
    first = load_profile(paths, "first")
    second = load_profile(paths, "second")
    assert first.provider == "naukri"
    assert second.provider == "instahyre"
    assert first.resume_path == second.resume_path == source
    assert paths.profile("first").browser_profile != paths.profile("second").browser_profile
    assert isinstance(create_provider(second.provider, None, timeout_seconds=1), InstahyreProvider)


@pytest.fixture
def page():
    page = MagicMock(url=LOGIN_URL)
    controls = {selector: MagicMock() for selector in (EMAIL, PASSWORD, SUBMIT)}
    page.locator.side_effect = lambda selector: controls.setdefault(selector, MagicMock())
    page.get_by_text.return_value.first.is_visible.return_value = False
    for control in controls.values():
        control.is_visible.return_value = True
    return page


def test_login_and_redirect_guard(page):
    provider = InstahyreProvider(page, timeout_seconds=1)
    assert provider.fill_login("candidate@example.test", "example")
    page.locator(EMAIL).fill.assert_called_once_with("candidate@example.test")
    page.locator(PASSWORD).fill.assert_called_once_with("example")
    assert provider.submit_login()
    page.locator(SUBMIT).click.assert_called_once()
    page.url = "https://www.instahyre.com.example.test/login/"
    assert not provider.fill_login("candidate@example.test", "example")
    assert not provider.submit_login()
    assert page.locator(PASSWORD).fill.call_count == 1


def test_session_expired(page):
    page.locator(CHALLENGE).first.is_visible.return_value = False
    provider = InstahyreProvider(page, timeout_seconds=1)
    assert provider.wait_for_auth_state() == AuthState.LOGIN_REQUIRED
    with pytest.raises(AuthenticationRequired):
        provider.open_profile()
    page.locator(PASSWORD).fill.assert_not_called()
    page.locator(SUBMIT).click.assert_not_called()


BEFORE = "Last updated on Jan 8, 2026 at 11:59:59 AM"
AFTER = "Last updated on Jan 8, 2026 at 12:00:00 PM"
PERSISTED = "Last updated on Jan 8, 2026 at 12:00:01 PM"
FILE = ResumeFile("new.pdf", b"%PDF-test", 0)


@pytest.fixture
def profile(page, monkeypatch):
    page.url = PROFILE_URL
    page.locator(CHALLENGE).first.is_visible.return_value = False
    page.locator(RESUME).count.return_value = 1
    page.locator(UPDATED).inner_text.return_value = BEFORE
    now = 0

    def advance(ms):
        nonlocal now
        now += ms

    monkeypatch.setattr("resume_automation.providers.instahyre.time.monotonic", lambda: now / 1000)
    page.wait_for_timeout.side_effect = advance
    return InstahyreProvider(page, timeout_seconds=1)


def test_dry_run_does_not_select_file(profile, page):
    profile.open_profile()
    page.goto.assert_called_once_with(PROFILE_URL, wait_until="domcontentloaded")
    profile.inspect_resume_section()
    page.locator(RESUME).set_input_files.assert_not_called()


@pytest.mark.parametrize("count", [0, 2])
def test_missing_or_ambiguous_input(profile, page, count):
    page.locator(RESUME).count.return_value = count
    with pytest.raises(ProfileNotReadyError):
        profile.inspect_resume_section()
    assert page.goto.call_count == 1
    page.locator(RESUME).set_input_files.assert_not_called()


def test_unknown_timestamp_stops_before_selection(profile, page):
    page.locator(UPDATED).inner_text.return_value = "Recently"
    with pytest.raises(SiteContractError):
        profile.upload_resume(FILE)
    page.locator(RESUME).set_input_files.assert_not_called()


def test_upload_waits_for_persisted_change(profile, page):
    page.locator(UPDATED).inner_text.side_effect = [BEFORE, BEFORE, AFTER, PERSISTED]
    profile.upload_resume(FILE)
    page.locator(RESUME).set_input_files.assert_called_once_with(
        {"name": FILE.name, "mimeType": "application/pdf", "buffer": FILE.content}
    )
    page.reload.assert_called_once()


@pytest.mark.parametrize("result", ["unchanged", "reverted", "timeout", "older"])
def test_no_repeat_selection_on_uncertain_result(profile, page, result):
    if result == "reverted":
        page.locator(UPDATED).inner_text.side_effect = [BEFORE, AFTER, BEFORE]
    elif result == "timeout":
        page.reload.side_effect = TimeoutError
        page.locator(UPDATED).inner_text.side_effect = [BEFORE, AFTER]
    elif result == "older":
        page.locator(UPDATED).inner_text.side_effect = [AFTER] + [BEFORE] * 5
    with pytest.raises(UploadVerificationError):
        profile.upload_resume(FILE)
    page.locator(RESUME).set_input_files.assert_called_once()


def test_challenge_stops_scheduled_login(profile, page):
    page.locator(CHALLENGE).first.is_visible.return_value = True
    assert profile.wait_for_login_result() == AuthState.CHALLENGE_REQUIRED
    with pytest.raises(AuthenticationRequired):
        profile.open_profile()
    page.locator(RESUME).set_input_files.assert_not_called()


def test_access_denied_takes_priority_over_profile(profile, page):
    page.get_by_text.return_value.first.is_visible.return_value = True
    with pytest.raises(PortalAccessDenied):
        profile.open_profile()


def test_disabled_input_never_selects_file(profile, page):
    page.locator(RESUME).is_enabled.return_value = False
    with pytest.raises(ProfileNotReadyError):
        profile.upload_resume(FILE)
    page.locator(RESUME).set_input_files.assert_not_called()


def test_waits_for_timestamp_text(profile, page):
    page.locator(UPDATED).inner_text.side_effect = ["", BEFORE]
    profile.inspect_resume_section()
    page.locator(RESUME).set_input_files.assert_not_called()


def test_redirect_to_unrelated_page_never_selects_file(profile, page):
    page.url = "https://www.instahyre.com/candidate/opportunities/"
    with pytest.raises(SiteContractError):
        profile.upload_resume(FILE)
    page.locator(RESUME).set_input_files.assert_not_called()
