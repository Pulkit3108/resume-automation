"""On-demand release lookup, independent of uploads and scheduled jobs."""

import json
import re
import sys
from http.client import HTTPException
from socket import gaierror
from ssl import SSLCertVerificationError
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from resume_automation import __version__
from resume_automation.config import NotificationConfig
from resume_automation.notifications import send_update_notification

PYPI = "https://pypi.org/pypi/resume-automation/json"
TIMEOUT = 10
REPOSITORY = "Pulkit3108/resume-automation"
RELEASES = f"https://github.com/{REPOSITORY}/releases"
GITHUB = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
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


def _fetch(url: str) -> dict:
    request = Request(url, headers={"Accept": "application/json", "User-Agent": "resume-auto"})
    with urlopen(request, timeout=TIMEOUT) as response:
        data = json.loads(response.read(1024 * 1024))
    if not isinstance(data, dict):
        raise ValueError("unexpected response")
    return data


def _failure(error: Exception) -> str:
    # Never print raw response bodies, local paths or proxy credentials.
    if isinstance(error, HTTPError):
        if error.code == 429 or (
            error.code == 403 and (error.headers or {}).get("X-RateLimit-Remaining") == "0"
        ):
            return f"HTTP {error.code} rate limit reached, try again later"
        return f"HTTP {error.code}"
    reason = error.reason if isinstance(error, URLError) else error
    if isinstance(reason, TimeoutError):
        return f"timed out after {TIMEOUT} seconds"
    if isinstance(reason, SSLCertVerificationError):
        return "TLS certificate verification failed"
    if isinstance(reason, gaierror):
        return "DNS lookup failed"
    if isinstance(reason, (ValueError, HTTPException)):
        return "invalid release response"
    return "connection failed, check your network or proxy"


def _version(data: dict, *, github: bool) -> str:
    if github:
        tag = data.get("tag_name")
        if not isinstance(tag, str) or not tag.startswith("v"):
            raise ValueError("missing release tag")
        if data.get("draft") or data.get("prerelease"):
            raise ValueError("not a stable release")
        return tag[1:]

    info = data.get("info")
    if not isinstance(info, dict) or info.get("name") != "resume-automation":
        raise ValueError("unexpected project")
    version = info.get("version")
    if not isinstance(version, str):
        raise ValueError("missing version")
    return version


def check_update(
    *, install_url: bool = False, notification: NotificationConfig | None = None
) -> int:
    if not install_url:
        print(f"Installed: {__version__}")
    for url in ([GITHUB] if install_url else [PYPI, GITHUB]):
        try:
            data = _fetch(url)
            version = _version(data, github=url == GITHUB)
            latest = version_key(version)
            break
        except (HTTPException, OSError, ValueError) as error:
            if url == PYPI:
                print(f"PyPI: {_failure(error)}. Trying GitHub.", file=sys.stderr)
            else:
                print(f"GitHub: {_failure(error)}. Check {RELEASES}", file=sys.stderr)
                return 1

    if url == PYPI and data["info"].get("yanked"):
        print("PyPI has withdrawn this release. Check the project page.", file=sys.stderr)
        return 1

    installed = version_key(__version__)
    tag = f"v{version}"
    if install_url:
        try:
            if latest < installed:
                raise ValueError("refusing to downgrade")
            asset_url = wheel_url(tag, data.get("assets"))
        except ValueError as error:
            print(f"GitHub: {error}. Check {RELEASES}", file=sys.stderr)
            return 1
        print(asset_url)
        return 0

    if latest > installed:
        page = (
            f"{RELEASES}/tag/{tag}"
            if url == GITHUB
            else f"https://pypi.org/project/resume-automation/{version}/"
        )
        message = f"Update available: {tag}. See {page}"
        print(message)
        if notification and not send_update_notification(notification, message):
            print("Could not deliver update notification.", file=sys.stderr)
            return 1
    else:
        print(f"No newer release available. Latest release: {tag}")
    return 0
