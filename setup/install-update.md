# Install, Update, And Uninstall

Resume Automation is installed with `pipx`, which owns a private environment and exposes
`resume-auto` globally on `PATH`.

## Install from PyPI

Use pipx with Python 3.12 or newer. Confirm the package and version on
[PyPI](https://pypi.org/project/resume-automation/) before installing.

- New setup: `pipx install resume-automation`, then [create a profile](README.md).
- Switch from a Git or wheel installation: `pipx install --force resume-automation`.
- Subsequent updates: `pipx upgrade resume-automation`.

Run outside your upload window, then [verify the version and refresh scheduled
profiles](#verify-and-refresh-scheduled-profiles). To pin a PyPI release, use
`pipx install --force "resume-automation==0.4.2"`. Earlier versions are GitHub-only.

## Install a published GitHub wheel

Use Python 3.12 or newer and pipx. See [Windows](windows.md) or [macOS and Linux](macos-linux.md).
The [latest release](https://github.com/Pulkit3108/resume-automation/releases/latest) lists the
wheel, SHA256SUMS and migration notes. Use the wheel URL for the version you want.

For a new installation, omit `--force` and follow the [profile guide](README.md).
For versions before 0.4.0, use this one-time upgrade outside a scheduled upload window.

```text
pipx install --force "https://github.com/Pulkit3108/resume-automation/releases/download/v0.4.2/resume_automation-0.4.2-py3-none-any.whl"
resume-auto --version
```

## Upgrade to the latest stable release

From version 0.4.0 onward, run `resume-auto check-update` to see the installed and published
versions. If an update is available, run the command for your shell.

PowerShell:

```powershell
pipx install --force (resume-auto check-update --install-url)
```

macOS or Linux:

```bash
url="$(resume-auto check-update --install-url)" && pipx install --force "$url"
```

The helper returns only the official release wheel URL with GitHub's SHA-256 digest
for pip. It exits with an error if GitHub is unavailable, the latest version is older
than your installation, or the expected wheel or digest is missing. Running the command
at the current version can reinstall that version. A pinned `pipx reinstall` reuses its
original source. The upload scheduler never changes your installation.

## Verify and refresh scheduled profiles

Keep your current profile name. Existing profile settings, credentials, linked paths,
logs and checkpoints live outside the installed package. Repeat the profile checks for
each scheduled profile. Confirm the source shown before refreshing its task.

```text
resume-auto --version
resume-auto profile show personal
resume-auto doctor --profile personal
resume-auto schedule install --profile personal
resume-auto schedule show --profile personal
```

Use `schedule install` only for an existing or intended schedule. It replaces that
profile's native job and refreshes the interpreter path. No manual upload is required.

## Optional notifications

`resume-auto check-update --notify personal` sends an update notice to that profile's
configured notification topic only when a newer release exists. Notifications must
already be enabled. Each invocation checks once and can send a notice. To check weekly,
schedule this command separately. No login, browser or résumé upload is involved.

## Verify a download or roll back

Compare the downloaded wheel's hash with SHA256SUMS on the same release using
`Get-FileHash -Algorithm SHA256 -LiteralPath ".\filename.whl"` in PowerShell or
`shasum -a 256 filename.whl` on macOS and Linux. Substitute the actual wheel filename.

To roll back, use the desired release's wheel URL with `pipx install --force` and repeat
the verification steps. Check the [changelog](../CHANGELOG.md) for compatibility first.
Versions before 0.4.0 have no wheel attached. For example, to return to 0.3.0 with Git:

```text
pipx install --force "git+https://github.com/Pulkit3108/resume-automation.git@v0.3.0"
```

Linked files require 0.2.8 or later. If you upgraded from an older release, review
[choosing a file](README.md#choose-the-upload-file) before relying on your schedule.

## Inspect Installation

```text
pipx list
resume-auto --version
resume-auto doctor --profile personal
```

## Uninstall The Application Only

Stop future native runs first, then uninstall the CLI:

```text
resume-auto schedule remove --profile personal
pipx uninstall resume-automation
```

Profile state remains on disk for a later reinstall.

## Remove Everything

```text
resume-auto profile remove personal
pipx uninstall resume-automation
```

The confirmed profile removal deletes managed local state and the keyring credential. It does not
delete the original source résumé.
