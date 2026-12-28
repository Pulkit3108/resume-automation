# Install, Update, And Uninstall

Resume Automation is installed with `pipx`, which owns a private environment and exposes
`resume-auto` globally on `PATH`.

## Install from PyPI

Use Python 3.12 or newer. For pipx prerequisites, see [Windows](windows.md#install-pipx)
or [macOS and Linux](macos-linux.md#install-pipx).

```text
pipx install resume-automation
resume-auto --version
```

Next, [create a profile](README.md#step-1-create-a-profile). If you already installed
from Git or a wheel, switch once with `pipx install --force resume-automation` and
[verify your existing profile](#verify-and-refresh-scheduled-profiles).

## Upgrade to the latest stable release

Run outside your upload window. Use `resume-auto check-update` to compare your installed
version with PyPI. If PyPI is unavailable or returns malformed data, the CLI tries
GitHub once. Each request has a 10-second socket timeout. A fallback notice identifies
the failed source. If both fail, check your connection or proxy and try again later.
Scheduled uploads do not depend on this check.

Choose the command for your installation source.

| Source | Upgrade command |
| --- | --- |
| [PyPI](https://pypi.org/project/resume-automation/) | `pipx upgrade resume-automation` |
| GitHub wheel on PowerShell | `pipx install --force (resume-auto check-update --install-url)` |
| GitHub wheel on macOS or Linux | `url="$(resume-auto check-update --install-url)" && pipx install --force "$url"` |

The wheel helper requires 0.4.0 or later. It queries GitHub directly for the wheel and SHA-256 digest.
It rejects older releases, missing wheels and invalid digests. For older installations
or a specific version, [choose a release manually](#install-a-published-github-wheel).
A pinned `pipx reinstall` reuses the original source. Scheduled runs never install updates.

## Install a published GitHub wheel

Choose the wheel from [GitHub Releases](https://github.com/Pulkit3108/resume-automation/releases).
Releases since 0.4.0 include a wheel and SHA256SUMS. Use `pipx install` with the wheel URL
for a new installation or add `--force` to switch an existing one. Review the
[verification steps](#verify-a-download-or-roll-back).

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

Check the [changelog](../CHANGELOG.md) for compatibility first. To pin a PyPI version,
substitute your desired version in `pipx install --force "resume-automation==0.4.2"`.
Versions before 0.4.2 are GitHub-only. For a GitHub rollback, supply the previous
wheel URL to `pipx install --force`. Then [verify your profiles](#verify-and-refresh-scheduled-profiles).
Versions before 0.4.0 have no wheel attached. For example, to return to 0.3.0 with Git:

```text
pipx install --force "git+https://github.com/Pulkit3108/resume-automation.git@v0.3.0"
```

Linked files require 0.2.8 or later. If you upgraded from an older release, review
[choosing a file](README.md#choose-the-upload-file) before relying on your schedule.

## Uninstall

Run `pipx list` to check your installation. Choose what to keep before uninstalling the CLI.

- **Keep profile data.** [Remove each native schedule](README.md#later-manage-scheduling) first.
- **Delete profile data.** [Remove each profile](README.md#remove-a-profile-completely) while the CLI is still installed.

Then run `pipx uninstall resume-automation`.
