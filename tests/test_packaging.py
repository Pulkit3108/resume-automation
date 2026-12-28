from __future__ import annotations

import tomllib
import unittest
from pathlib import Path

from resume_automation import __version__


class PackagingTests(unittest.TestCase):
    def test_license_matches_readme_and_bundled_text(self) -> None:
        project = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))["project"]
        self.assertEqual("GPL-3.0-only", project["license"])
        self.assertEqual(["LICENSE"], project["license-files"])
        readme = Path("README.md").read_text(encoding="utf-8").partition("## License")[2]
        self.assertIn("GPL-3.0-only", readme)
        self.assertIn(
            "](https://github.com/Pulkit3108/resume-automation/blob/main/LICENSE)", readme
        )
        self.assertNotIn("MIT License", readme)
        lines = Path("LICENSE").read_text(encoding="utf-8").splitlines()
        self.assertEqual("GNU GENERAL PUBLIC LICENSE", lines[0].strip())
        self.assertEqual("Version 3, 29 June 2007", lines[1].strip())

    def test_package_description_links_are_absolute(self) -> None:
        readme = Path("README.md").read_text(encoding="utf-8")
        self.assertNotRegex(readme, r"\]\((?!https://)")

    def test_distribution_version_and_cli_entry_point_are_consistent(self) -> None:
        document = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
        project = document["project"]
        setuptools = document["tool"]["setuptools"]

        self.assertEqual("resume-automation", project["name"])
        self.assertRegex(__version__, r"^[0-9]+\.[0-9]+\.[0-9]+$")
        self.assertIn("version", project["dynamic"])
        self.assertEqual(
            "resume_automation.__version__",
            setuptools["dynamic"]["version"]["attr"],
        )
        self.assertEqual("resume_automation.cli:main", project["scripts"]["resume-auto"])
        self.assertNotIn("naukri-auto", project["scripts"])
        self.assertEqual(
            "https://github.com/Pulkit3108/resume-automation",
            project["urls"]["Source"],
        )


if __name__ == "__main__":
    unittest.main()
