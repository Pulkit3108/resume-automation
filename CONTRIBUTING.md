# Contributing

End users should install with `pipx`; see [`setup/`](setup/README.md). A repository virtual
environment is only for development and validation.

## Development Environment

Clone the repository, then create an isolated environment.

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
```

macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
```

## Validation

```bash
ruff check .
pytest
python -m unittest discover -s tests -v
python -m pip check
python -m scripts.check_release
npx --yes markdownlint-cli2@0.25.0 "*.md" "setup/*.md"
```

Default tests use test doubles and must not contact live job portals, browsers, keyrings, native
schedulers, notifications, or user data.

For the optional offline Instahyre test, set `RESUME_AUTO_TEST_BROWSER=1` and run
`python -m pytest tests/test_instahyre_browser.py`. This opens local Chrome with a
temporary profile and synthetic pages. No portal account or real résumé is needed.

The application version has one source in `resume_automation.__version__`; setuptools reads it
dynamically. Bump it for every user-facing release.

## Releases

1. Add user-facing changes under `## [Unreleased]` in [CHANGELOG.md](CHANGELOG.md).
   Use numeric `MAJOR.MINOR.PATCH` versions. Increment the patch for fixes and the minor
   for features. Document incompatible changes and migration steps explicitly.
   Reserve 1.0.0 for the stable CLI contract.
2. Update `src/resume_automation/__init__.py` once. Move the release notes into
   `## [X.Y.Z] - YYYY-MM-DD` below the empty Unreleased section. Include upgrade steps,
   compatibility and any actions needed for existing schedules.
3. Run the validation commands and `python -m scripts.check_release --tag vX.Y.Z`.
   Keep the version-specific wheel URL in the release notes. Run the Markdown lint
   command with Node.js 22 or newer. The test suite checks internal links and headings.
   Publish the reviewed commit to main and wait for checks.
4. With release approval, create an annotated tag on the verified main commit and push
   just that tag. For example, substitute the intended version and verified commit below.

   ```text
   git tag -a vX.Y.Z COMMIT -m "Resume Automation vX.Y.Z"
   git push origin refs/tags/vX.Y.Z
   ```

5. The workflow builds and tests the wheel on Linux, Windows and macOS. A tagged
   release publishes the tested Linux-built universal wheel, SHA256SUMS and release notes
   only after all three jobs pass. Verify both assets, the release notes and
   `resume-auto check-update --install-url`. If publication fails, inspect the workflow before retrying.
   Never move a published tag to a new commit.

## PyPI publication

Only the tag workflow's final job may request an OIDC token. It uses GitHub environment
`pypi` and publishes the same checked wheel as the GitHub release. Configure the trusted
publisher on PyPI for owner `Pulkit3108`, repository `resume-automation`, workflow
`release.yml` and environment `pypi`. Restrict the GitHub environment to version tags.
No PyPI API token belongs in GitHub or the repository.

Confirm the PyPI wheel digest matches SHA256SUMS. If the GitHub release succeeds but
PyPI fails, check whether the wheel already exists before rerunning just the failed job.
Never replace a published file. Use a new version for corrections.

## Change Boundaries

- Keep portal behavior in `providers/<name>.py` behind the provider contract.
- Keep profile, workflow, results, locks, notifications, and scheduler orchestration
  provider-neutral.
- Add focused tests for every behavior change.
- Never commit credentials, résumés, browser state, logs, screenshots, traces, results, or generated
  scheduler files.
- Do not commit or publish changes without explicit authorization.
