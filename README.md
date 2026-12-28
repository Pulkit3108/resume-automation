# Resume Automation

A cross-platform Python CLI that safely updates a selected résumé on a configured job-portal profile
and exits. Naukri is the first provider; additional portals can be added behind the provider
contract without changing profile, scheduling, credential, result, or browser lifecycle code.
Native operating-system schedulers provide persistent execution without keeping a Python daemon or
browser process running all day.

## Install with pipx

Use Python 3.12 or newer. For a first install, check that the
[PyPI project](https://pypi.org/project/resume-automation/) links to this repository.

```text
pipx install resume-automation
resume-auto --version
```

Use `pipx upgrade resume-automation` for PyPI installations. Existing Git or wheel
users can [switch to PyPI](https://github.com/Pulkit3108/resume-automation/blob/main/setup/install-update.md#install-from-pypi) or stay on GitHub.

## Versions and updates

[Release notes](https://github.com/Pulkit3108/resume-automation/releases) ·
[Changelog](https://github.com/Pulkit3108/resume-automation/blob/main/CHANGELOG.md) · [Install, upgrade or roll back](https://github.com/Pulkit3108/resume-automation/blob/main/setup/install-update.md)

```text
resume-auto --version
resume-auto check-update
```

The first command is offline. The second queries GitHub on demand without sending profile
data. For an optional alert, use `resume-auto check-update --notify personal` with a
notification-enabled profile. Scheduled uploads never check for or install updates.

For version 0.4.0 and later, upgrade to the latest published wheel in PowerShell with
`pipx install --force (resume-auto check-update --install-url)`.
Follow the [upgrade guide](https://github.com/Pulkit3108/resume-automation/blob/main/setup/install-update.md) to verify the installation and refresh
native jobs. Earlier versions need the first wheel installation described there.

## Keep the uploaded file current

Use `resume-auto resume link "/path/to/resume.pdf" --profile personal` once to use the
original file on each run. Replace that file at the same path whenever you revise it.
Existing profiles keep their managed copies until you explicitly switch. Check
`resume-auto profile show personal` for the active path, source, modification time and SHA-256.
See [choosing a file](https://github.com/Pulkit3108/resume-automation/blob/main/setup/README.md#choose-the-upload-file) for verification and rollback.

## What It Provides

- isolated named profiles with separate credentials, résumés, browser sessions, logs, and schedules;
- explicit portal-provider selection with isolated provider-specific browser behavior;
- passwords stored only in Windows Credential Manager, macOS Keychain, or a secure Linux keyring;
- interactive login with automatic recognized-form submission and manual CAPTCHA/MFA handling;
- side-effect-free readiness checks and dry runs;
- one-shot résumé uploads with post-upload verification and no blind retries;
- independent everyday and selected-weekday schedule rules with multiple local times;
- native persistent scheduling through Windows Task Scheduler, macOS `launchd`, or Linux
  `systemd --user`;
- one catch-up attempt after login for missed schedules, without replaying an offline backlog;
- daily execution summaries with `resume-auto history --profile personal --days 30`;
- compact status output, opt-in native diagnostics, rotating logs, and bounded failure artifacts;
- background browser mode that keeps a regular rendered browser outside the visible desktop;
- confirmed profile cleanup that leaves the repository and original source résumé untouched.

## Supported Platforms

| Platform | Manual runs | Persistent scheduler | Credential storage |
| --- | --- | --- | --- |
| Windows 11 | Yes | Task Scheduler | Windows Credential Manager |
| macOS | Yes | Per-user `launchd` agent | macOS Keychain |
| Linux with systemd | Yes | Per-user systemd timer | Secret Service-compatible keyring |

Python 3.12 or newer and an installed Google Chrome browser are the defaults. Microsoft Edge and a
Playwright-managed Chromium browser are optional alternatives.

## Get Started

Choose the operating-system guide:

- [Windows setup](https://github.com/Pulkit3108/resume-automation/blob/main/setup/windows.md)
- [macOS and Linux setup](https://github.com/Pulkit3108/resume-automation/blob/main/setup/macos-linux.md)

After installation, use the shared [profile, upload, scheduling, update, and cleanup workflow](https://github.com/Pulkit3108/resume-automation/blob/main/setup/README.md).

For upgrades or removal, see [install, update, and uninstall](https://github.com/Pulkit3108/resume-automation/blob/main/setup/install-update.md).

## Documentation

| Document | Scope |
| --- | --- |
| [Setup and usage](https://github.com/Pulkit3108/resume-automation/blob/main/setup/README.md) | Cross-platform commands and lifecycle |
| [Windows setup](https://github.com/Pulkit3108/resume-automation/blob/main/setup/windows.md) | Native Python, PowerShell, and Task Scheduler |
| [macOS and Linux setup](https://github.com/Pulkit3108/resume-automation/blob/main/setup/macos-linux.md) | Keyring, `launchd`, and systemd user setup |
| [Install, update, and uninstall](https://github.com/Pulkit3108/resume-automation/blob/main/setup/install-update.md) | pipx application lifecycle |
| [Design](https://github.com/Pulkit3108/resume-automation/blob/main/DESIGN.md) | Architecture, safety invariants, concurrency, and resource lifecycle |
| [Contributing](https://github.com/Pulkit3108/resume-automation/blob/main/CONTRIBUTING.md) | Clone-based development and verification |
| [Example configuration](https://github.com/Pulkit3108/resume-automation/blob/main/config.example.toml) | Generated profile configuration shape |

## Safety Summary

- A real `run` changes the configured remote portal profile; use `--dry-run` before the first upload on a
  machine or account.
- Passwords never belong in source, TOML, environment files, command arguments, logs, or
  notifications.
- Upload verification uses fresh UI evidence or a confirmed profile update tied to the selected
  upload. Check an uncertain result before taking any manual action.
- An unknown upload outcome is never retried automatically.
- Browser profiles, cookies, résumés, logs, screenshots, traces, and results remain outside Git.

## License

Starting with v0.4.1, Resume Automation is licensed under the
[GNU General Public License, version 3 only](https://github.com/Pulkit3108/resume-automation/blob/main/LICENSE) (`GPL-3.0-only`).

Some earlier releases contained inconsistent license notices. See the
[changelog](https://github.com/Pulkit3108/resume-automation/blob/main/CHANGELOG.md) for the correction.
