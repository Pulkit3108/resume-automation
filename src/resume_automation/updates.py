"""Explicit, read-only release check. Never invoked by an upload or scheduler."""

import json
import re
import sys
from http.client import HTTPException
from urllib.request import Request, urlopen

from resume_automation import __version__

REPOSITORY = "Pulkit3108/resume-automation"
RELEASES = f"https://github.com/{REPOSITORY}/releases"
_VERSION = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}")


def version_key(version: str) -> tuple[int, ...]:
    if not _VERSION.fullmatch(version):
        raise ValueError("expected a numeric major.minor.patch version")
    return tuple(map(int, version.split(".")))


def check_update() -> int:
    request = Request(
        f"https://api.github.com/repos/{REPOSITORY}/releases/latest",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "resume-auto"},
    )
    print(f"Installed: {__version__}")
    try:
        with urlopen(request, timeout=5) as response:
            data = json.loads(response.read(1024 * 1024))
        tag = data.get("tag_name") if isinstance(data, dict) else None
        if not isinstance(tag, str) or not tag.startswith("v"):
            raise ValueError("missing release tag")
        latest = version_key(tag[1:])
    except (HTTPException, OSError, ValueError):
        print(f"Could not verify the latest release. Check {RELEASES}", file=sys.stderr)
        return 1

    if latest > version_key(__version__):
        print(f"Update available: {tag}. See {RELEASES}/tag/{tag}")
    else:
        print(f"No newer release available. Latest release: {tag}")
    return 0
