"""Read one bounded upload snapshot so the local fingerprint describes the sent bytes."""

import hashlib
import os
from dataclasses import dataclass, field
from pathlib import Path

from resume_automation.config import ConfigurationError

_MIME = {
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


@dataclass(frozen=True)
class ResumeFile:
    name: str
    content: bytes = field(repr=False)
    modified: float

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.content).hexdigest()

    @property
    def mime_type(self) -> str:
        return _MIME[Path(self.name).suffix.lower()]


def read_resume(path: Path, max_mb: int) -> ResumeFile:
    path = path.expanduser()
    if path.suffix.lower() not in _MIME or not path.is_file():
        raise ConfigurationError("select an existing PDF, DOC or DOCX file")
    limit = max_mb * 1024 * 1024
    try:
        with path.open("rb") as stream:
            before = os.fstat(stream.fileno())
            content = stream.read(limit + 1)
            after = path.stat()
    except OSError as exc:
        raise ConfigurationError("cannot read the selected résumé") from exc
    if not content or len(content) > limit:
        raise ConfigurationError(f"resume must be nonempty and at most {max_mb} MB")
    if (
        not os.path.samestat(before, after)
        or before.st_mtime_ns != after.st_mtime_ns
        or len(content) != before.st_size
        or len(content) != after.st_size
    ):
        raise ConfigurationError("resume changed while reading it; wait until saving finishes")
    if path.suffix.lower() == ".pdf" and b"%PDF-" not in content[:1024]:
        raise ConfigurationError("selected file has no PDF header")
    return ResumeFile(path.name, content, before.st_mtime)
