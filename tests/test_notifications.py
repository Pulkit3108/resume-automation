from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from resume_automation.config import NotificationConfig
from resume_automation.notifications import send_notification, send_update_notification
from resume_automation.result import Outcome, RunResult


class NotificationTests(unittest.TestCase):
    def test_disabled_notification_does_not_open_network(self) -> None:
        result = RunResult.create(Outcome.SUCCESS, "ok")

        with patch("urllib.request.urlopen") as urlopen:
            delivered = send_notification(NotificationConfig(enabled=False), result)

        self.assertTrue(delivered)
        urlopen.assert_not_called()

    def test_release_notice_uses_the_configured_topic_only(self) -> None:
        config = NotificationConfig(
            enabled=True, base_url="https://notify.example.test", topic="updates"
        )
        with patch("urllib.request.urlopen") as fetch:
            fetch.return_value.__enter__.return_value.status = 200
            self.assertTrue(send_update_notification(config, "Update available: v1.0.0"))
        request = fetch.call_args.args[0]
        self.assertEqual(request.full_url, "https://notify.example.test/updates")
        self.assertIn(b'"outcome": "UPDATE_AVAILABLE"', request.data)

    def test_enabled_notification_posts_sanitized_json(self) -> None:
        response = MagicMock()
        response.status = 200
        response.__enter__.return_value = response
        result = RunResult.create(Outcome.SUCCESS, "resume upload verified")
        config = NotificationConfig(
            enabled=True,
            base_url="https://notify.example.test",
            topic="status",
        )

        with patch("urllib.request.urlopen", return_value=response) as urlopen:
            delivered = send_notification(config, result)

        self.assertTrue(delivered)
        request = urlopen.call_args.args[0]
        body = request.data.decode("utf-8")
        self.assertIn('"outcome": "SUCCESS"', body)
        self.assertNotIn("cookie", body.lower())


if __name__ == "__main__":
    unittest.main()
