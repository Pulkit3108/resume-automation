"""Validate the release record and extract only the requested version's notes."""

import argparse
import re
from datetime import date
from pathlib import Path

from resume_automation import __version__
from resume_automation.updates import RELEASES, version_key


def release_notes(text: str, version: str, tag: str | None = None) -> str:
    if tag is not None and tag != f"v{version}":
        raise ValueError(f"expected release tag v{version}")
    sections = re.split(r"^## ", text, flags=re.MULTILINE)[1:]
    if not sections or sections[0].partition("\n")[0] != "[Unreleased]":
        raise ValueError("missing Unreleased section")
    if tag and sections[0].partition("\n")[2].strip():
        raise ValueError("move unreleased changes into the release notes before tagging")

    versions = []
    for entry in sections[1:]:
        header, _, body = entry.partition("\n")
        match = re.fullmatch(r"\[([0-9.]+)\] - (\d{4}-\d{2}-\d{2})", header)
        if not match or not body.strip():
            raise ValueError(f"invalid or empty changelog entry: {header}")
        date.fromisoformat(match[2])
        versions.append(version_key(match[1]))
    if not versions or versions[0] != version_key(version):
        raise ValueError(f"newest changelog entry must be {version}")
    if versions != sorted(set(versions), reverse=True):
        raise ValueError("changelog versions must be unique and newest first")
    return sections[1].partition("\n")[2].strip()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", help="require this exact tag and no pending release notes")
    args = parser.parse_args()
    try:
        changelog = Path("CHANGELOG.md").read_text(encoding="utf-8")
        notes = release_notes(changelog, __version__, args.tag)
        wheel = f"resume_automation-{__version__}-py3-none-any.whl"
        url = f"{RELEASES}/download/v{__version__}/{wheel}"
        if url not in notes:
            raise ValueError("missing current wheel URL in release notes")
        for guide in ("windows.md", "macos-linux.md", "install-update.md"):
            if url not in (Path("setup") / guide).read_text(encoding="utf-8"):
                raise ValueError(f"missing current wheel URL in {guide}")
        print(notes)
    except ValueError as error:
        parser.error(str(error))
