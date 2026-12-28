"""Check relative links and the GitHub links used by the PyPI README offline."""

import re
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
MAIN = "https://github.com/Pulkit3108/resume-automation/blob/main/"


def prose(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    return re.sub(r"^(```|~~~).*?^\1[ \t]*$", "", text, flags=re.M | re.S)


def anchors(path: Path) -> set[str]:
    result = set()
    for title in re.findall(r"^#{1,6} (.+)$", prose(path), re.M):
        slug = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
        name = slug
        suffix = 0
        while name in result:
            suffix += 1
            name = f"{slug}-{suffix}"
        result.add(name)
    return result


class DocumentationTests(unittest.TestCase):
    def test_documentation_links(self):
        for doc in [*ROOT.glob("*.md"), *ROOT.glob("setup/*.md")]:
            for url in re.findall(r"\]\(([^)\s]+)\)", prose(doc)):
                with self.subTest(page=doc.name, url=url):
                    base = ROOT if url.startswith(MAIN) else doc.parent
                    link = urlsplit(url.removeprefix(MAIN))
                    if link.scheme or link.netloc:
                        continue
                    target = (base / unquote(link.path)).resolve() if link.path else doc
                    self.assertTrue(target.is_relative_to(ROOT))
                    self.assertTrue(target.is_file(), f"Missing file: {target.name}")
                    if link.fragment:
                        self.assertIn(unquote(link.fragment), anchors(target))
