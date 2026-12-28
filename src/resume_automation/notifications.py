from __future__ import annotations

import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime

from resume_automation import __version__
from resume_automation.config import NotificationConfig
from resume_automation.result import RunResult

LOGGER = logging.getLogger(__name__)


def send_notification(config: NotificationConfig, result: RunResult) -> bool:
    if not config.enabled:
        return True

    return _send(config, result.outcome.value, result.message, result.timestamp_utc)


def send_update_notification(config: NotificationConfig, message: str) -> bool:
    if not config.enabled:
        return False
    return _send(config, "UPDATE_AVAILABLE", message, datetime.now(UTC).isoformat())


def _send(config: NotificationConfig, outcome: str, message: str, timestamp: str) -> bool:
    url = f"{config.base_url.rstrip('/')}/{urllib.parse.quote(config.topic, safe='')}"
    payload = {
        "outcome": outcome,
        "message": message,
        "timestamp_utc": timestamp,
        "version": __version__,
    }
    request = urllib.request.Request(
        url,
        data=(json.dumps(payload) + "\n").encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "User-Agent": f"resume-automation/{__version__}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return 200 <= response.status < 300
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        LOGGER.warning("notification delivery failed: %s", type(error).__name__)
        return False
