import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from socket import gaierror
from ssl import SSLCertVerificationError
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from resume_automation.cli import main
from resume_automation.config import NotificationConfig
from resume_automation.updates import GITHUB, PYPI, check_update, version_key
from scripts.check_release import release_notes

LOG = """# Changelog

## [Unreleased]

## [0.3.0] - 2026-12-28

New feature.

## [0.2.8] - 2026-12-27

Older change.
"""


class ReleaseTests(unittest.TestCase):
    def test_tagged_notes_are_scoped(self):
        self.assertEqual(release_notes(LOG, "0.3.0", "v0.3.0"), "New feature.")

    def test_version_and_tag_consistency(self):
        for version, tag in [("0.2.8", None), ("0.3.0", "v0.2.8"), ("0.3.0", "0.3.0")]:
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                release_notes(LOG, version, tag)

    def test_broken_history(self):
        for old, new in [
            ("0.2.8", "0.3.0"), ("0.2.8", "0.4.0"), ("0.2.8", "0.02.8"),
            ("2026-12-28", "2026-13-28"), ("New feature.", ""), ("Unreleased", "Unpublished"),
        ]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                release_notes(LOG.replace(old, new), "0.3.0")

    def test_pending_changes_allowed_only_before_tagging(self):
        pending = LOG.replace("[Unreleased]", "[Unreleased]\nPending")
        self.assertEqual(release_notes(pending, "0.3.0"), "New feature.")
        with self.assertRaises(ValueError):
            release_notes(pending, "0.3.0", "v0.3.0")

    def test_numeric_order(self):
        self.assertGreater(version_key("0.10.0"), version_key("0.9.9"))

    def check(self, *responses):
        def response(value):
            if isinstance(value, Exception):
                return value
            return io.BytesIO(value if isinstance(value, bytes) else json.dumps(value).encode())

        with (
            patch("resume_automation.updates.urlopen",
                  side_effect=[response(r) for r in responses]) as fetch,
            patch("resume_automation.updates.__version__", "0.9.0"),
            patch("resume_automation.cli.get_app_paths") as paths,
            redirect_stdout(io.StringIO()) as output,
            redirect_stderr(io.StringIO()) as errors,
        ):
            status = main(["check-update"])
            paths.assert_not_called()
            urls = [call.args[0].full_url for call in fetch.call_args_list]
            self.assertEqual(urls, [PYPI, GITHUB][:len(responses)])
            for call in fetch.call_args_list:
                self.assertEqual(call.kwargs["timeout"], 10)
            return status, output.getvalue(), errors.getvalue()

    def test_check_is_explicit_and_profile_free(self):
        for version in ("0.8.0", "0.9.0", "0.10.0"):
            status, output, errors = self.check(
                {"info": {"name": "resume-automation", "version": version}}
            )
            self.assertEqual((status, errors), (0, ""))
            if version == "0.10.0":
                self.assertIn("Update available: v0.10.0", output)
                self.assertIn("https://pypi.org/project/resume-automation/0.10.0/", output)
            else:
                self.assertIn("No newer release", output)

    def test_github_fallback(self):
        for failure in (TimeoutError(), b"bad JSON", [], {"info": {"name": "wrong"}},
                        {"info": {"name": "resume-automation", "version": "0.10.0rc1"}}):
            with self.subTest(failure=failure):
                status, output, errors = self.check(failure, {"tag_name": "v0.10.0"})
                self.assertEqual(status, 0)
                self.assertIn("Trying GitHub", errors)
                self.assertIn("releases/tag/v0.10.0", output)

    def test_withdrawn_release_is_not_recommended(self):
        status, output, errors = self.check(
            {"info": {"name": "resume-automation", "version": "0.10.0", "yanked": True}}
        )
        self.assertEqual(status, 1)
        self.assertNotIn("Update available", output)
        self.assertIn("withdrawn", errors)

    def test_network_errors_are_actionable_and_sanitized(self):
        for failure, reason in [
            (URLError(TimeoutError()), "timed out"),
            (URLError(gaierror()), "DNS lookup failed"),
            (URLError(SSLCertVerificationError()), "certificate verification failed"),
            (HTTPError(PYPI, 503, "private", {}, None), "HTTP 503"),
            (URLError("private"), "connection failed"),
        ]:
            limited = HTTPError(GITHUB, 403, "private", {"X-RateLimit-Remaining": "0"}, None)
            status, output, errors = self.check(failure, limited)
            self.assertEqual(status, 1)
            self.assertIn(reason, errors)
            self.assertIn("GitHub: HTTP 403 rate limit", errors)
            self.assertNotIn("private", output + errors)
            self.assertNotIn("No newer", output)

    def install_url(self, **fields):
        with (
            patch("resume_automation.updates.urlopen") as fetch,
            patch("resume_automation.updates.__version__", "0.9.0"),
            redirect_stdout(io.StringIO()) as output,
            redirect_stderr(io.StringIO()),
        ):
            fetch.return_value.__enter__.return_value.read.return_value = json.dumps(
                {"tag_name": "v0.10.0", **fields}
            ).encode()
            status = main(["check-update", "--install-url"])
            fetch.assert_called_once()
            self.assertEqual(fetch.call_args.args[0].full_url, GITHUB)
            return status, output.getvalue()

    def test_install_url_uses_only_release_name_and_digest(self):
        digest = "a" * 64
        asset = {
            "name": "resume_automation-0.10.0-py3-none-any.whl",
            "digest": f"sha256:{digest}",
            "browser_download_url": "https://example.invalid/wrong",
        }
        self.assertEqual(
            self.install_url(assets=[asset, {"name": "SHA256SUMS"}]),
            (0, "https://github.com/Pulkit3108/resume-automation/releases/download/"
             f"v0.10.0/{asset['name']}#sha256={digest}\n"),
        )
        for assets in ([], None, [asset, asset], [dict(asset, digest="sha256:bad")],
                       [dict(asset, name="wrong.whl")]):
            self.assertEqual(self.install_url(assets=assets), (1, ""))
        for flag in ("draft", "prerelease"):
            self.assertEqual(self.install_url(assets=[asset], **{flag: True}), (1, ""))
        older = dict(asset, name="resume_automation-0.8.0-py3-none-any.whl")
        self.assertEqual(self.install_url(assets=[older], tag_name="v0.8.0"), (1, ""))

    def test_notification_only_for_newer_versions(self):
        settings = NotificationConfig(enabled=True, topic="updates")
        with (
            patch("resume_automation.updates.urlopen") as fetch,
            patch("resume_automation.updates.send_update_notification") as send,
            patch("resume_automation.updates.__version__", "0.9.0"),
            redirect_stdout(io.StringIO()),
        ):
            read = fetch.return_value.__enter__.return_value.read
            read.return_value = b'{"info":{"name":"resume-automation","version":"0.9.0"}}'
            self.assertEqual(check_update(notification=settings), 0)
            send.assert_not_called()
            read.return_value = b'{"info":{"name":"resume-automation","version":"0.10.0"}}'
            self.assertEqual(check_update(notification=settings), 0)
            send.assert_called_once()
            self.assertIn("v0.10.0", send.call_args.args[1])

    def test_bad_response(self):
        for tag in (None, "bad", "v0.10.0-rc1", "v1.0.0/extra"):
            self.assertEqual(self.check({}, {"tag_name": tag})[0], 1)
        self.assertEqual(self.check(TimeoutError(), TimeoutError())[0], 1)
