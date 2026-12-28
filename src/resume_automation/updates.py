"""On-demand release lookup, independent of uploads and scheduled jobs."""

import json
import re
import sys
from http.client import HTTPException
from urllib.request import Request, urlopen

from resume_automation import __version__
from resume_automation.config import NotificationConfig
from resume_automation.notifications import send_update_notification

REPOSITORY = "Pulkit3108/resume-automation"
RELEASES = f"https://github.com/{REPOSITORY}/releases"
_VERSION = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}")


def version_key(version: str) -> tuple[int, ...]:
    if not _VERSION.fullmatch(version):
        raise ValueError("expected a numeric major.minor.patch version")
    return tuple(map(int, version.split(".")))


def wheel_url(tag: str, assets: object) -> str:
    """Construct the URL locally, never follow a URL provided in release notes."""
    name = f"resume_automation-{tag[1:]}-py3-none-any.whl"
    if not isinstance(assets, list):
        raise ValueError("missing assets")
    matches = [a for a in assets if isinstance(a, dict) and a.get("name") == name]
    if len(matches) != 1:
        raise ValueError("missing or ambiguous wheel")
    digest = matches[0].get("digest")
    if not isinstance(digest, str) or not re.fullmatch("sha256:[0-9a-f]{64}", digest):
        raise ValueError("missing or invalid GitHub asset digest")
    return f"{RELEASES}/download/{tag}/{name}#sha256={digest[7:]}"


def check_update(
    *, install_url: bool = False, notification: NotificationConfig | None = None
) -> int:
    request = Request(
        f"https://api.github.com/repos/{REPOSITORY}/releases/latest",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "resume-auto"},
    )
    if not install_url:
        print(f"Installed: {__version__}")
    try:
        with urlopen(request, timeout=5) as response:
            data = json.loads(response.read(1024 * 1024))
        tag = data.get("tag_name") if isinstance(data, dict) else None
        if not isinstance(tag, str) or not tag.startswith("v"):
            raise ValueError("missing release tag")
        latest = version_key(tag[1:])
        if data.get("draft") or data.get("prerelease"):
            raise ValueError("not a stable release")
        if install_url:
            if latest < version_key(__version__):
                raise ValueError("refusing to downgrade")
            print(wheel_url(tag, data.get("assets")))
            return 0
    except (HTTPException, OSError, ValueError):
        print(f"Could not verify the latest release. Check {RELEASES}", file=sys.stderr)
        return 1

    if latest > version_key(__version__):
        message = f"Update available: {tag}. See {RELEASES}/tag/{tag}"
        print(message)
        if notification and not send_update_notification(notification, message):
            print("Could not deliver update notification.", file=sys.stderr)
            return 1
    else:
        print(f"No newer release available. Latest release: {tag}")
    return 0
