# Install, Update, And Uninstall

Resume Automation is installed with `pipx`, which owns a private environment and exposes
`resume-auto` globally on `PATH`.

## Install Latest Main

```text
pipx install git+https://github.com/Pulkit3108/resume-automation.git
```

Use the platform guide to install `pipx` first:

- [Windows](windows.md)
- [macOS and Linux](macos-linux.md)

## Install a specific release or roll back

Pick a tag from [GitHub Releases](https://github.com/Pulkit3108/resume-automation/releases).
For example, install the first version with linked files using the following command.
Omit `--force` on a new installation.

```text
pipx install --force "git+https://github.com/Pulkit3108/resume-automation.git@v0.2.8"
resume-auto --version
resume-auto doctor --profile personal
resume-auto schedule install --profile personal
```

Use the same steps with the desired tag to switch versions. Check the [changelog](../CHANGELOG.md)
before downgrading. Earlier versions may lack commands or support for newer settings.
A pinned pipx installation stays on that tag when reinstalled. To track main again,
use `pipx install --force git+https://github.com/Pulkit3108/resume-automation.git`
and repeat the verification and scheduler steps above.

## Update To The Latest Functionality

From 0.3.0 onward, `resume-auto check-update` prints the installed version and queries the
latest published GitHub release. It exits with code 1 if GitHub is unavailable or returns
an invalid release. `resume-auto --version` works offline.

For installations tracking main, run outside a scheduled execution window:

```text
pipx reinstall resume-automation
resume-auto --version
resume-auto doctor --profile personal
```

`pipx reinstall` reuses the original Git source and rebuilds the isolated environment. Profile
configuration, credentials, managed résumés, browser sessions, logs, artifacts, and schedule rules
live outside the installation and remain intact.

Reinstall each native scheduler job once after an application update so it records the current pipx
interpreter path:

```text
resume-auto schedule install --profile personal
```

The install replaces an existing native job in place; removal is not required first.

Version 0.2.8 supports [linking a résumé in place](README.md#choose-the-upload-file).
The upgrade preserves the active selection. To follow changes to the original document,
link it once and confirm its SHA-256 before the next scheduled upload.

Version 0.2.6 adds one catch-up attempt for missed schedule times. Reinstall the native schedule
after upgrading to enable its startup triggers and checkpoint. Existing unchanged rules retain
their checkpoint on later reinstalls. The first 0.2.6 installation begins tracking at that time;
it does not replay runs missed before the feature was installed.

Version 0.2.7 adds same-day upload verification and read-only [history](README.md#check-upload-history).
Existing logs and schedule checkpoints are compatible. Verify the first scheduled outcome before
considering a manual upload.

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
