# Changelog

## [Unreleased]

## [0.5.0] - 2026-12-31

### Instahyre and per-profile scheduling

- Add Instahyre candidate résumé replacement with a dedicated browser session.
  Verify that the new update timestamp persists after reload. Naukri remains the
  default provider. [Set up Instahyre](https://github.com/Pulkit3108/resume-automation/blob/v0.5.0/setup/README.md#instahyre-candidate-profiles).
- Copy schedules between profiles with `schedule set --from-profile` and choose
  `--catch-up` or `--no-catch-up` per profile. Existing profiles keep catch-up enabled.
- Preserve the virtual environment interpreter in macOS and Linux scheduler commands.
  Reinstall each changed schedule to refresh the native job.
- Include the affected profile in the sign-in command when a session expires.
- Keep login screenshots and traces disabled. After an upload, suggest reviewing the
  current schedule to preserve custom times.

### Upgrade to 0.5.0

Existing profiles and credentials carry over. For PyPI installations, run
`pipx upgrade resume-automation`. To switch from a pinned Git commit or wheel
to PyPI, run `pipx install --force "resume-automation==0.5.0"`.

For a pinned GitHub wheel, run the following command.

```text
pipx install --force "https://github.com/Pulkit3108/resume-automation/releases/download/v0.5.0/resume_automation-0.5.0-py3-none-any.whl"
```

[Verify the installation and refresh each installed schedule](https://github.com/Pulkit3108/resume-automation/blob/v0.5.0/setup/install-update.md#verify-and-refresh-scheduled-profiles).
Reinstalling unchanged rules and catch-up preferences preserves missed-run tracking.

## [0.4.4] - 2026-12-28

### More reliable update checks

- Check PyPI first and try GitHub once if the first lookup fails.
- Allow a 10-second socket timeout per source. Show useful network and release errors
  without printing raw responses or local connection details.
- Keep GitHub wheel selection and checksum validation separate from version checks.
  Scheduled uploads, profile settings and credentials are unchanged.

### Upgrade to 0.4.4

For PyPI installations run `pipx upgrade resume-automation`. For a pinned GitHub wheel:

```text
pipx install --force "https://github.com/Pulkit3108/resume-automation/releases/download/v0.4.4/resume_automation-0.4.4-py3-none-any.whl"
```

[Verify the installation and refresh existing schedules](https://github.com/Pulkit3108/resume-automation/blob/v0.4.4/setup/install-update.md#verify-and-refresh-scheduled-profiles).

## [0.4.3] - 2026-12-28

### Documentation and discovery

- Clarify Naukri support, link the PyPI listing to the setup guide and add status badges.
- Consolidate installation and upgrades, correct Linux catch-up guidance and check
  Markdown syntax and internal documentation links in CI.
- No runtime changes or migration required.

### Upgrade to 0.4.3

For PyPI installations use `pipx upgrade resume-automation`. For a pinned GitHub wheel:

```text
pipx install --force "https://github.com/Pulkit3108/resume-automation/releases/download/v0.4.3/resume_automation-0.4.3-py3-none-any.whl"
```

[Verify your installation and refresh existing schedules](https://github.com/Pulkit3108/resume-automation/blob/v0.4.3/setup/install-update.md#verify-and-refresh-scheduled-profiles).

## [0.4.2] - 2026-12-28

### Python package distribution

- Add PyPI Trusted Publishing for the same verified wheel published on GitHub.
- Validate package metadata and README links before publication.
- No changes to profiles, scheduling, stored credentials or upload behavior.

### Upgrade to 0.4.2

After the [PyPI listing](https://pypi.org/project/resume-automation/0.4.2/) is live,
use `pipx install --force resume-automation` to switch an existing Git or wheel install.
For a first install use `pipx install resume-automation`. Future PyPI updates use
`pipx upgrade resume-automation`.

For the GitHub wheel instead:

```text
pipx install --force "https://github.com/Pulkit3108/resume-automation/releases/download/v0.4.2/resume_automation-0.4.2-py3-none-any.whl"
```

After upgrading, [verify your profile and refresh scheduled jobs](https://github.com/Pulkit3108/resume-automation/blob/v0.4.2/setup/install-update.md#verify-and-refresh-scheduled-profiles).

## [0.4.1] - 2026-12-28

### License consistency

- From this release onward, the README and package metadata specify
  `GPL-3.0-only` and the wheel includes the original GNU GPL version 3 license.
  Some earlier releases carried conflicting MIT labels alongside that license file.
  The previously published tags and downloads are unchanged.
- Release checks now compare the built wheel's license declaration and bundled
  license with the source repository.
- No changes to upload behavior, credentials, profiles or schedules.

### Upgrade to 0.4.1

```text
pipx install --force "https://github.com/Pulkit3108/resume-automation/releases/download/v0.4.1/resume_automation-0.4.1-py3-none-any.whl"
resume-auto --version
```

For existing scheduled installations, follow the
[verification steps](https://github.com/Pulkit3108/resume-automation/blob/v0.4.1/setup/install-update.md#verify-and-refresh-scheduled-profiles).

## [0.4.0] - 2026-12-28

### Release packages

- Each release includes a Python wheel and SHA256SUMS. Windows, macOS and Linux
  must all pass before publication.
- `resume-auto check-update --install-url` prints the latest stable wheel URL with
  its SHA-256 hash for pipx. It refuses older, incomplete or ambiguous releases.
- `resume-auto check-update --notify personal` sends a notice only when a newer
  version exists and that profile has notifications enabled. Neither option runs
  during scheduled uploads.

### Installing this release

From a previous version, run the following outside your upload window. Omit
`--force` for a fresh installation. Existing profiles and linked files stay in place.

```text
pipx install --force "https://github.com/Pulkit3108/resume-automation/releases/download/v0.4.0/resume_automation-0.4.0-py3-none-any.whl"
resume-auto --version
resume-auto doctor --profile personal
resume-auto schedule install --profile personal
```

Repeat the last two commands for each scheduled profile. Fresh installations
should create a profile first. See the [upgrade and rollback guide](https://github.com/Pulkit3108/resume-automation/blob/v0.4.0/setup/install-update.md).

## [0.3.0] - 2026-12-28

### Added

- Run `resume-auto check-update` to compare the installed version with the latest
  GitHub release. Only this command contacts GitHub for updates.
- Release checks compare the CLI, package metadata, changelog and release tag.
  Tagged releases use the matching changelog entry as their release notes.

### Upgrade

For an existing pipx installation tracking the default Git branch, run these commands
outside the scheduled upload window. Replace `personal` with your profile name.

```text
pipx reinstall resume-automation
resume-auto --version
resume-auto doctor --profile personal
resume-auto schedule install --profile personal
```

Repeat the last two commands for each scheduled profile. No profile migration is
required. Existing credentials, selected files, schedules and history remain in place.
Pinned installations stay pinned on reinstall. See the
[upgrade and rollback guide](https://github.com/Pulkit3108/resume-automation/blob/v0.3.0/setup/install-update.md).

## [0.2.8] - 2026-12-28

### Linked files and fingerprints

- Link a file in place with `resume-auto resume link` to pick up replacements on the
  next run. Existing profiles keep using their managed copies until explicitly linked.
- Inspect local SHA-256 fingerprints with `profile show` and `history --files`.

### Upload consistency

- Select the exact bytes used for the local fingerprint. Stop on missing or invalid
  files and preserve existing managed copies when a replacement fails.

## [0.2.7] - 2026-12-24

### History

- Summarize daily upload and scheduling outcomes with `resume-auto history`.

### Upload verification

- Recognize same-day updates using matching file and profile responses and
  distinguish rejected uploads from unverified results.

## [0.2.6] - 2026-11-16

### Catch-up scheduling

- Attempt one catch-up after missed schedules at login without replaying a backlog.
  Reinstall the schedule to enable the new triggers.

## [0.2.5] - 2026-10-30

### Windows console fix

- Suppress the Playwright driver console during Windows background runs.

## [0.2.4] - 2026-10-29

### Windows background mode

- Hide scheduled browser activity on Windows. Reinstall existing schedules to
  refresh the Python launcher.

## [0.2.3] - 2026-10-29

### Run locking

- Use operating-system file locks to prevent overlapping runs and release locks
  automatically on exit.

## [0.2.2] - 2026-10-28

### Windows reliability

- Improve Windows background execution and scheduled browser reliability.

## [0.2.1] - 2026-10-25

### Setup guidance

- Publish the guided setup and schedule instructions with a version bump.

## [0.2.0] - 2026-10-25

### CLI and packaging

- Rename the CLI to `resume-auto`, separate portal providers from the workflow
  and read the package version from the application.

## [0.1.0] - 2026-09-20

### Initial automation

- Introduce Naukri résumé automation, readiness checks and named profiles.
- Subsequent changes during the 0.1.0 series added native scheduling, login
  recovery, profile cleanup and Windows task fixes.

---

Versions through 0.2.8 were reconstructed from Git history. Dates mark when
each version first appeared in source.
