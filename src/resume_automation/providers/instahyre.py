"""Instahyre candidate portal."""

import re
import time
from datetime import datetime
from typing import Any
from urllib.parse import urlsplit

from resume_automation.providers.base import (
    AuthenticationRequired,
    AuthState,
    PortalAccessDenied,
    ProfileNotReadyError,
    SiteContractError,
    UploadVerificationError,
)
from resume_automation.resume_file import ResumeFile

LOGIN_URL = "https://www.instahyre.com/login/"
PROFILE_URL = "https://www.instahyre.com/candidate/profile/"
RESUME = 'input#resume-input[type="file"]'
UPDATED = ".candidate-resume-uploaded-time"
REPLACE = 'label[for="resume-input"]:has(img[alt="Upload a different file"])'
EMAIL = 'form input#email[type="text"]'
PASSWORD = 'form input#password[type="password"]'
SUBMIT = 'form:has(input#password) button[type="submit"]:has-text("Log in")'
CHALLENGE = 'input[autocomplete="one-time-code"]:visible, iframe[title*="captcha" i]:visible'


class InstahyreProvider:
    def __init__(self, page: Any, *, timeout_seconds: int) -> None:
        self.page = page
        self.timeout_seconds = timeout_seconds

    def open_login(self) -> None:
        self.page.goto(LOGIN_URL, wait_until="domcontentloaded")

    def _on_portal(self) -> bool:
        url = urlsplit(self.page.url)
        return url.scheme == "https" and url.netloc == "www.instahyre.com"

    def _login_ready(self) -> bool:
        return (
            self._on_portal()
            and urlsplit(self.page.url).path == "/login/"
            and all(self.page.locator(s).is_visible() for s in (EMAIL, PASSWORD, SUBMIT))
        )

    def fill_login(self, username: str, password: str) -> bool:
        if not self._login_ready():
            return False
        self.page.locator(EMAIL).fill(username)
        if not self._login_ready():
            return False
        self.page.locator(PASSWORD).fill(password)
        return True

    def submit_login(self) -> bool:
        if not self._login_ready():
            return False
        self.page.locator(SUBMIT).click()
        return True

    def _wait(self, *, submitted: bool) -> AuthState:
        deadline = time.monotonic() + self.timeout_seconds
        while time.monotonic() < deadline:
            if self._on_portal():
                if self.page.get_by_text(re.compile(r"^access denied$", re.I)).first.is_visible():
                    return AuthState.ACCESS_DENIED
                if self.page.locator(CHALLENGE).first.is_visible():
                    return AuthState.CHALLENGE_REQUIRED
                if self._login_ready():
                    if not submitted:
                        return AuthState.LOGIN_REQUIRED
                    if self.page.get_by_text(
                        re.compile(r"(invalid|incorrect|wrong).*(password|credentials)", re.I)
                    ).first.is_visible():
                        return AuthState.INVALID_CREDENTIALS
                elif self.page.locator('a[href="/candidate/profile/"]:visible').count():
                    return AuthState.AUTHENTICATED
            self.page.wait_for_timeout(200)
        return AuthState.UNKNOWN

    def wait_for_auth_state(self) -> AuthState:
        return self._wait(submitted=False)

    def wait_for_login_result(self) -> AuthState:
        return self._wait(submitted=True)

    def open_profile(self) -> None:
        self.page.goto(PROFILE_URL, wait_until="domcontentloaded")
        state = self.wait_for_auth_state()
        if state == AuthState.ACCESS_DENIED:
            raise PortalAccessDenied
        if state in (AuthState.LOGIN_REQUIRED, AuthState.CHALLENGE_REQUIRED):
            raise AuthenticationRequired
        if state != AuthState.AUTHENTICATED:
            raise SiteContractError

    def _updated(self) -> datetime | None:
        if not self._on_portal() or urlsplit(self.page.url).path != "/candidate/profile/":
            raise SiteContractError
        stamp = self.page.locator(UPDATED)
        if not stamp.is_visible():
            return None
        text = stamp.inner_text().strip()
        if not text:
            return None
        try:
            return datetime.strptime(text, "Last updated on %b %d, %Y at %I:%M:%S %p")
        except ValueError as error:
            raise SiteContractError("unrecognized resume timestamp") from error

    def _ready(self) -> datetime:
        deadline = time.monotonic() + self.timeout_seconds
        while time.monotonic() < deadline:
            stamp = self._updated()
            control = self.page.locator(RESUME)
            if (
                stamp is not None
                and self.page.locator(REPLACE).is_visible()
                and control.count() == 1
                and control.is_enabled()
            ):
                return stamp
            self.page.wait_for_timeout(200)
        raise ProfileNotReadyError

    def inspect_resume_section(self) -> str:
        try:
            self._ready()
        except ProfileNotReadyError:
            self.open_profile()
            self._ready()
        return "resume replacement control is available"

    def upload_resume(self, resume: ResumeFile) -> str:
        before = self._ready()
        try:
            self.page.locator(RESUME).set_input_files(
                {"name": resume.name, "mimeType": resume.mime_type, "buffer": resume.content}
            )
            # The portal can retain the old display name and round the time on reload.
            deadline = time.monotonic() + self.timeout_seconds
            while time.monotonic() < deadline:
                updated = self._updated()
                if updated is not None and updated > before:
                    self.page.reload(wait_until="domcontentloaded")
                    if self._ready() > before:
                        return "newer resume timestamp persisted after reload"
                    break
                self.page.wait_for_timeout(200)
        except Exception as error:
            # File selection may have already submitted the upload. Never select it again.
            raise UploadVerificationError from error
        raise UploadVerificationError
