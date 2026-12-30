# Resume Automation

[![PyPI version](https://img.shields.io/pypi/v/resume-automation)](https://pypi.org/project/resume-automation/)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)](https://github.com/Pulkit3108/resume-automation/blob/main/pyproject.toml)
[![Release checks](https://github.com/Pulkit3108/resume-automation/actions/workflows/release.yml/badge.svg?branch=main)](https://github.com/Pulkit3108/resume-automation/actions/workflows/release.yml)
[![GPL-3.0-only](https://img.shields.io/pypi/l/resume-automation)](https://github.com/Pulkit3108/resume-automation/blob/main/LICENSE)

Update your résumé on **Naukri** or **Instahyre** on Windows, macOS or Linux.
The CLI opens a browser for each run, checks for upload confirmation and exits.
Your operating system handles the schedule, so you can close your terminal.

Instahyre, schedule copying and optional catch-up are available on `main` and are
not included in the 0.4.4 package. Check `resume-auto profile create --help` for
`instahyre` before starting setup.

## Quick start

With Python 3.12 or newer, pipx and Chrome installed, run the following command.

```text
pipx install resume-automation
```

Follow the [setup guide](https://github.com/Pulkit3108/resume-automation/blob/main/setup/README.md) to create a profile, sign in,
try a dry run and schedule uploads. A real run changes the selected portal profile.

| Platform | Scheduler | Credential storage |
| --- | --- | --- |
| [Windows 11](https://github.com/Pulkit3108/resume-automation/blob/main/setup/windows.md) | Task Scheduler | Windows Credential Manager |
| [macOS](https://github.com/Pulkit3108/resume-automation/blob/main/setup/macos-linux.md) | launchd | Keychain |
| [Linux](https://github.com/Pulkit3108/resume-automation/blob/main/setup/macos-linux.md#linux-scheduling) | systemd user timer | Secret Service keyring |

## Everyday use

- [Choose a file](https://github.com/Pulkit3108/resume-automation/blob/main/setup/README.md#choose-the-upload-file). Link the original to pick up edits at the same path, or import a managed copy to keep it independent.
- [Set a schedule](https://github.com/Pulkit3108/resume-automation/blob/main/setup/README.md#step-6-configure-and-install-scheduling). Pick daily or weekday times. Catch-up is optional per profile.
- [Check upload history](https://github.com/Pulkit3108/resume-automation/blob/main/setup/README.md#check-upload-history). Compare local file fingerprints and review portal confirmations before retrying an uncertain upload.

Use [separate profiles](https://github.com/Pulkit3108/resume-automation/blob/main/setup/README.md#multiple-people-and-portals)
for each person and portal. Each has its own credentials, browser state and logs. Complete CAPTCHA and
multi-factor challenges yourself. Keep browser sessions, traces and credentials private.
The OS keyring stores passwords. Never put them in configuration files or shell commands.

## Documentation

- [Install, upgrade, roll back or uninstall](https://github.com/Pulkit3108/resume-automation/blob/main/setup/install-update.md)
- [Release notes](https://github.com/Pulkit3108/resume-automation/releases) and [changelog](https://github.com/Pulkit3108/resume-automation/blob/main/CHANGELOG.md)
- [Design and provider architecture](https://github.com/Pulkit3108/resume-automation/blob/main/DESIGN.md)
- [Development and release process](https://github.com/Pulkit3108/resume-automation/blob/main/CONTRIBUTING.md)
- [Example profile configuration](https://github.com/Pulkit3108/resume-automation/blob/main/config.example.toml)

## License

Starting with v0.4.1, Resume Automation is licensed under the
[GNU General Public License, version 3 only](https://github.com/Pulkit3108/resume-automation/blob/main/LICENSE) (`GPL-3.0-only`).

Some earlier releases contained inconsistent license notices. See the
[changelog](https://github.com/Pulkit3108/resume-automation/blob/main/CHANGELOG.md) for the correction.
