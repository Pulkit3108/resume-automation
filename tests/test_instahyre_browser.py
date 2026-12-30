"""Opt-in browser contract test. All portal pages are synthetic and served offline."""

import os
from contextlib import contextmanager
from datetime import datetime, timedelta
from hashlib import sha256
from unittest.mock import patch

import pytest

from resume_automation.browser_session import BrowserSession
from resume_automation.cli import _login
from resume_automation.paths import AppPaths
from resume_automation.profile_store import create_profile
from resume_automation.providers.instahyre import LOGIN_URL, PROFILE_URL
from resume_automation.result import Outcome
from resume_automation.scheduling.checkpoint import initialize_checkpoint
from resume_automation.workflow import execute

pytestmark = pytest.mark.skipif(
    os.getenv("RESUME_AUTO_TEST_BROWSER") != "1", reason="requires a local Chrome installation"
)

LOGIN = """
<form onsubmit="event.preventDefault(); localStorage.setItem('signed-in','1');
                location.href='/candidate/profile/'">
<input id="email" type="text" required><input id="password" type="password" required>
<button type="button">Show</button><button type="submit"><span>Log in</span></button>
</form>
"""
PROFILE = """
<script>if (!localStorage.getItem('signed-in')) location.replace('/login/')</script>
<a href="/candidate/profile/">PROFILE</a>
<input type="file" id="image-input"><input type="file" id="attachments">
<label for="resume-input"><img alt="Upload a different file">Edit</label>
<input id="resume-input" type="file" hidden>
<span class="candidate-resume-uploaded-time"></span>
<script>
const stamp = document.querySelector('.candidate-resume-uploaded-time');
const previous = 'Last updated on Jan 8, 2026 at 11:59:59 AM';
const current = 'Last updated on Jan 8, 2026 at 12:00:01 PM';
setTimeout(() => stamp.innerText = localStorage.getItem('stamp') || previous, 150);
document.addEventListener('change', async event => {
  const file = event.target.files[0];
  await selected(event.target.id, file.name, file.type, await file.text());
  localStorage.setItem('stamp', current);
  stamp.innerText = 'Last updated on Jan 8, 2026 at 12:00:00 PM';
});
</script>
"""


def test_offline_browser_session_and_scheduled_replacement(tmp_path):
    source = tmp_path / "sample resume.pdf"
    source.write_bytes(b"%PDF-before")
    config, paths = create_profile(
        AppPaths(tmp_path / "config", tmp_path / "data"),
        name="second",
        provider="instahyre",
        username="candidate@example.test",
        resume_source=source,
        link=True,
    )
    selections = []
    expired = False

    def serve(route):
        if route.request.url == LOGIN_URL:
            route.fulfill(content_type="text/html", body=LOGIN)
        elif route.request.url == PROFILE_URL:
            route.fulfill(
                content_type="text/html",
                body=PROFILE if not expired else "<script>location.replace('/login/')</script>",
            )
        else:
            route.abort()

    @contextmanager
    def offline(directory, **kwargs):
        with BrowserSession(directory, **kwargs) as session:
            session.context.set_offline(True)
            session.context.route("**/*", serve)
            session.page.expose_function("selected", lambda *args: selections.append(args))
            yield session

    with (
        patch("resume_automation.cli.sys.stdin.isatty", return_value=True),
        patch("resume_automation.cli.BrowserSession", offline),
        patch(
            "resume_automation.cli.CredentialStore.get", return_value=os.urandom(16).hex()
        ) as get,
    ):
        assert _login(paths.config_file, paths, config.profile_name) == 0
        get.assert_called_once_with(config.profile_name)

    checkpoint = paths.data_dir / "schedule-state.json"
    initialize_checkpoint(
        config.schedule, checkpoint, now=datetime.now().astimezone() - timedelta(days=2)
    )

    def run(**options):
        return execute(config, paths, browser_factory=offline, scheduled=True, **options)

    assert run(dry_run=True).outcome == Outcome.DRY_RUN_SUCCESS
    assert selections == []
    source.write_bytes(b"%PDF-after")
    result = run()
    assert result.outcome == Outcome.SUCCESS
    assert result.resume_sha256 == sha256(source.read_bytes()).hexdigest()
    assert run().outcome == Outcome.NOT_DUE
    expired = True
    failure = execute(config, paths, browser_factory=offline)
    assert failure.outcome == Outcome.AUTH_REQUIRED
    assert "resume-auto login --profile second" in failure.message
    assert selections == [("resume-input", source.name, "application/pdf", "%PDF-after")]
