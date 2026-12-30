# First-Time Setup And Usage

Start with the [installation guide](install-update.md). The examples use the profile name
`personal`. Substitute your own name and file path throughout.

## Step 1: Create A Profile

```text
resume-auto profile create personal --provider naukri --username you@example.com --resume /absolute/path/resume.pdf
```

On Windows, use a quoted path such as `"C:\Users\you\Documents\resume.pdf"`. The password is
collected through a hidden prompt and stored in the OS keyring. The résumé is copied into managed
profile storage by default. Add `--link` to use the original file in place instead.
The first profile automatically becomes the default. Do not run `profile default`
unless you later create additional profiles.

Check the displayed source, path and fingerprint before continuing.

### Instahyre candidate profiles

Use a separate profile for Instahyre. To follow the same PDF as another linked profile,
supply the same absolute path. Use your Instahyre email and password. The CLI uses its
own browser session, separate from your everyday browser.

```text
resume-auto profile create instahyre --provider instahyre --username you@example.com --resume "/absolute/path/resume.pdf" --link
resume-auto doctor --profile instahyre
resume-auto login --profile instahyre
resume-auto run --profile instahyre --dry-run --headed
```

This supports replacement of an existing résumé with a visible English update timestamp.
A real run submits the file immediately. Instahyre can keep the previous display name.
The CLI checks for a newer timestamp that persists after reload. This does not verify
the stored file byte for byte. Check the [portal terms](https://www.instahyre.com/terms/)
before scheduling. Use `--profile instahyre` in subsequent commands for this account.

## Choose The Upload File

A managed copy is independent of its original. Replacing the original leaves the copy
unchanged. To follow a file in place on an existing profile, use this PowerShell example
with your actual file path. No login, upload or schedule change occurs during linking.

```powershell
$file = "$HOME\Documents\Resume.pdf"
Get-FileHash -Algorithm SHA256 -LiteralPath $file
resume-auto resume link "$file" --profile personal
resume-auto profile show personal
resume-auto resume list --profile personal
```

Confirm that the source is linked and the path and SHA-256 match. Keep this file in a
trusted folder accessible to the scheduled user. Each run reads a fresh snapshot. Changes
after that read take effect on the next run. If you rename or move the file, link it again.
A missing, unreadable or invalid selection stops the upload without using an older copy.
Keep cloud-synced files available offline. Anyone who can replace the linked file can change
what the job uploads.

To switch back, run `resume-auto resume select Resume.pdf --profile personal` using a managed
filename from the list. To refresh a managed copy explicitly, use
`resume-auto resume add "/path/to/Resume.pdf" --replace --select --profile personal`.
Removing the profile leaves an external linked file intact.

## Step 2: Check Readiness

```text
resume-auto doctor --profile personal
```

This is read-only. Continue only when every check passes and the final line begins with `READY`.

## Step 3: Establish Login

```text
resume-auto login --profile personal
```

The command fills and submits a recognized login form. CAPTCHA and MFA remain manual. Invalid
credentials produce recovery commands. Login stops on unknown pages without recording
screenshots or traces.

Continue when the command reports `Login confirmed` or `Already authenticated`.

## Step 4: Run The Safe Dry Run

```text
resume-auto run --profile personal --dry-run --headed
```

The dry run checks authentication and the résumé control, then stops before selecting or uploading
a file. `--headed` keeps this first validation visible. Continue only after `DRY_RUN_SUCCESS`.

## Step 5: Perform One Controlled Upload

```text
resume-auto run --profile personal --headed
```

This changes the remote portal profile. Success requires fresh portal evidence. Never retry an unknown
outcome without checking the portal and private diagnostics first.

Continue only after `SUCCESS`.

## Step 6: Configure And Install Scheduling

Set the daily times first, using a 24-hour local clock. This example runs at 09:00 and 18:00.

```text
resume-auto schedule set --profile personal --times 09:00,18:00
```

Optionally add a second rule before installation. The example adds a 13:30 run on
Monday, Wednesday and Friday.

```text
resume-auto schedule add --profile personal --days MON,WED,FRI --times 13:30
```

Use any combination of `MON,TUE,WED,THU,FRI,SAT,SUN`. Overlapping occurrences are
rejected. A profile supports up to 47 calendar triggers, plus an optional Windows logon trigger.

Install the saved rules to activate them. Review the schedule and enter `y` to confirm.
Repeat this step after changing rules.

```text
resume-auto schedule install --profile personal
```

### Multiple people and portals

Create one profile per person and portal using Step 1. Choose distinct names on the
computer, especially for Windows task names. Each profile starts with a daily 09:00
rule and catch-up enabled. Scheduling begins only after installation. Two profiles can
use the same times and link to the same PDF. Use separate OS accounts if people need
privacy from each other. Profiles in one OS account share that account's access.

Here are four independent schedules for existing profiles.

```text
resume-auto schedule set --profile alex-naukri --times 09:00,13:00
resume-auto schedule set --profile alex-instahyre --times 10:00
resume-auto schedule set --profile sam-naukri --times 08:30
resume-auto schedule set --profile sam-instahyre --times 16:00 --no-catch-up
```

To reuse a schedule, specify the destination with `--profile`. This copies all rules,
the wake setting and catch-up preference once. Account details, files, history and
browser sessions stay separate. Later edits affect only the selected profile.

```text
resume-auto schedule set --profile alex-instahyre --from-profile alex-naukri
resume-auto schedule list --profile alex-instahyre
resume-auto schedule install --profile alex-instahyre
```

Add `--no-catch-up` or `--catch-up` to override a copied preference. You can also
change just this preference while keeping all existing times and days.

```text
resume-auto schedule set --profile sam-instahyre --catch-up
resume-auto schedule install --profile sam-instahyre
```

Run `schedule install` separately for each changed profile after reviewing its rules.
A change to times, days or catch-up starts a new baseline at installation.

## Step 7: Verify The Installed Schedule

```text
resume-auto schedule show --profile personal
```

Check the saved rules and native job status. For scheduler diagnostics, add `--verbose` to the command above.

Setup is complete. The installed job survives terminal closure and reboot. Remain signed into the
same OS account before a scheduled time; a locked screen or inactive display is supported. By default, times
missed while powered off are coalesced into one catch-up attempt after your next login or timer
activation. For example, with `09:00,13:00`, logging in at `10:00` catches up once, then runs
normally at `13:00`. A week offline still produces only one catch-up attempt. Windows logon
checks and Linux timer activation checks have a 30-second startup delay; native scheduling may
introduce additional delay.

Each profile tracks missed times independently. Four eligible profiles can make four
attempts after login, even if they all use the same times. With `--no-catch-up`, only
callbacks during the scheduled local minute can run. For example, 09:00:59 qualifies
for 09:00, but 09:01:00 skips it. This also applies to delays after sleep.

Tracking begins at installation. Reinstalling unchanged rules preserves progress.
Installing changed rules starts a new baseline. A skipped duplicate reports `NOT_DUE` without
opening the browser or replacing the last upload result.

Catch-up records an **attempt**, not a guarantee of upload success. Login, network, browser,
and portal checks still apply. Once an attempt starts, failures or unknown upload outcomes are
not automatically replayed on the next login. Inspect the result and use an intentional manual
run if necessary. A regular `--dry-run` does not consume scheduled work. Manual `run` and
`schedule run-now` remain explicit uploads and are independent of schedule deduplication.

## Later: Update Profile Data

Create a separate profile to switch accounts. Editing the username only changes the
next login attempt. An existing signed-in browser session still belongs to its original account.

These are maintenance actions, not first-time setup steps:

```text
# Change username or email
resume-auto profile edit personal --username new-login@example.com

# Replace the password through a hidden prompt
resume-auto credentials update --profile personal

# Choose browser execution mode
resume-auto profile edit personal --background
resume-auto profile edit personal --headed
resume-auto profile edit personal --headless
```

To change your résumé, [choose the upload file](#choose-the-upload-file). Use `resume remove` for inactive managed copies.

## Later: Manage Scheduling

```text
# Show saved rules
resume-auto schedule list --profile personal

# Remove future scheduled runs but retain profile and rules
resume-auto schedule remove --profile personal
```

To reactivate the schedule, [install the saved rules](#step-6-configure-and-install-scheduling)
and [check the scheduler status](#step-7-verify-the-installed-schedule).

## Check Upload History

```text
resume-auto history --profile personal --days 30
resume-auto history --profile personal --days 7 --files
```

With `--files`, compare the local SHA-256 for each run with your intended file. The digest
identifies the bytes selected locally, including on dry runs. A portal confirmation does
not verify the bytes of a later download. Older entries and runs without a snapshot show
`unavailable`. Skipped schedule checks have no file and are omitted from this view.

This read-only command uses local calendar dates and the profile's current log plus up to
five rotations. The default is 30 days including today. Days without retained entries are
omitted. A recorded day can contain only skips or dry runs. Earlier versions did not label
failed dry runs, so those may appear under other errors.

- **Verified** counts confirmed uploads. A matching file and profile response can verify a
  same-day update even when the displayed filename and date stay the same.
- **Unknown** includes `UPLOAD_UNVERIFIED` (exit 11) and earlier ambiguous verification
  failures. Check the portal before deciding whether a manual update is needed.
- **Rejected** counts explicit `UPLOAD_FAILED` results (exit 5).
- **Other** includes login, network and readiness errors. `PROFILE_NOT_READY` (exit 12)
  means the profile or upload control was unavailable after one pre-upload refresh.
- **Dry** counts checks without an upload. **Skipped** counts scheduled checks with no due slot.

On Windows, the default log path is
`%LOCALAPPDATA%\ResumeAutomation\profiles\personal\logs\resume-auto.log`.
Replace `personal` with the profile name. A custom `RESUME_AUTO_DATA_DIR` replaces the
default data root. Scheduled checks log the latest due slot, actual check time with offset,
and delay in seconds. `due_minute` means less than 60 seconds late. `past_due` means a
later catch-up check. Timing alone cannot identify which native scheduler trigger fired.

## Diagnostics And Resource Behavior

- Native scheduling and a per-profile operating-system file lock prevent overlap. The operating
  system releases the lock when a process exits, including after a crash.
- Background mode runs a regular rendered browser outside the visible desktop; headed mode remains
  available for diagnosis, and headless mode remains available for portals that accept it.
- Each run reuses cookies/session data but creates and closes one browser process and context.
- Successful traces are discarded; failure artifacts follow the configured retention period.
- Logs rotate at 1 MB with five backups. Windows jobs have a 30-minute limit.
- Stable outcomes include `SUCCESS`, `DRY_RUN_SUCCESS`, `CONFIG_ERROR`, `AUTH_REQUIRED`,
  `ACCESS_DENIED`, `SITE_CHANGED`, `PROFILE_NOT_READY`, `UPLOAD_FAILED`, `UPLOAD_UNVERIFIED`,
  `NETWORK_ERROR`, `ALREADY_RUNNING`,
  `DEPENDENCY_ERROR`, and `INTERNAL_ERROR`.

## Remove A Profile Completely

```text
resume-auto profile remove personal
```

After confirmation, this removes the native scheduler job, keyring credential, managed résumé
copies, browser session, configuration, logs, results, artifacts, lock, and default-profile pointer.
It does not remove the original source résumé.

For application updates and uninstall, see [install, update, and uninstall](install-update.md).
