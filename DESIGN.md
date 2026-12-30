# Resume Automation Design

## Purpose

The application performs a verified one-shot résumé update against one configured job-portal
profile. The core workflow depends only on the portal
provider contract.
Manual and scheduled entry points use the same workflow. Native operating-system schedulers own
timing; the Python application never remains resident as a scheduling daemon.

User installation and commands belong in [`setup/`](setup/README.md). This document owns
architecture and durable design decisions.

## Core Principles

- Validate configuration and the selected résumé before opening a browser.
- Keep credentials exclusively in the OS keyring.
- Reuse private browser session data without keeping a browser process alive.
- Stop before upload during a dry run.
- Require fresh portal evidence tied to the current upload.
- Never retry an upload whose outcome is unknown.
- Use native, least-privileged, persistent schedulers.
- Prevent overlapping work at both scheduler and application layers.
- Keep logs and failure artifacts bounded and outside Git.

## System Flow

```text
Manual CLI or native scheduler
        |
        v
resolve named profile and platform paths
        |
        v
validate profile configuration
        |
        v
acquire per-profile process lock
        |
        v
read selected file into a bounded snapshot, then launch one browser context
        |
        +--> classify authentication
        +--> inspect résumé section
        +--> stop here for dry run
        +--> select the snapshot bytes with the original filename and MIME type
        +--> wait for any valid post-upload evidence
        |
        v
write structured result and rotating log
        |
        +--> retain bounded failure evidence when needed
        +--> attempt optional notification
        |
        v
close browser context and release lock
```

## Component Boundaries

| Component | Responsibility |
| --- | --- |
| `cli.py` | Command parsing, orchestration, readiness checks, and user-facing outcomes |
| `profile_cli.py` | Profile, credential, résumé, and cleanup lifecycle |
| `schedule_cli.py` | Schedule-rule commands and native scheduler orchestration |
| `profile_store.py` | Managed profile configuration and résumé storage |
| `config.py` | Typed configuration, schedule rules, validation, and TOML rendering |
| `credentials.py` | OS-keyring access without plaintext fallback |
| `browser_session.py` | Playwright lifecycle, persistent browser data, tracing, and cleanup |
| `providers/base.py` | Portal contract, authentication states, and shared provider errors |
| `providers/instahyre.py` | Candidate login, résumé replacement and timestamp verification |
| `providers/naukri.py` | Naukri URLs, selectors, authentication classification, and upload evidence |
| `workflow.py` | Locked dry-run/upload state machine and stable results |
| `run_lock.py` | Per-profile operating-system file lock |
| `resume_file.py` | Bounded file snapshots and SHA-256 fingerprints |
| `history.py` | Daily counts and file fingerprints from retained profile logs |
| `updates.py` | On-demand release lookup, wheel URL validation and update alerts |
| `result.py` | Stable outcomes, exit codes, and atomic result persistence |
| `notifications.py` | Optional best-effort sanitized notification delivery |
| `scheduling/base.py` | Shared native scheduler contract and errors |
| `scheduling/checkpoint.py` | Persistent per-profile missed-run coalescing under the run lock |
| `scheduling/` platform modules | Windows, macOS, and Linux job generation and management |

Portal-specific page behavior stays under `providers/`; platform scheduler behavior stays in the
matching scheduler module. Core profile, credentials, workflow, results, notifications, and
scheduling remain provider-neutral.

## Adding A Portal Provider

A new portal should require only additive work:

1. implement `PortalProvider` in `providers/<name>.py`;
2. register the identifier in `SUPPORTED_PROVIDERS` and `create_provider`;
3. add provider-focused selector, authentication, dry-run, and upload-verification tests;
4. document only provider-specific prerequisites or limitations.

Do not branch the workflow, credential store, profile lifecycle, scheduler, result model, or browser
lifecycle by provider unless the shared contract demonstrably cannot express a required behavior.

## Profile And Local Data Model

Each named profile owns:

- username or email;
- portal provider identifier;
- one linked file or managed copy plus optional inactive managed copies;
- browser channel and background, headed, or headless mode;
- timeout, retention, size, notification, and schedule settings;
- an OS-keyring entry keyed by profile name;
- a dedicated browser-data directory, log, result, artifacts, and lock;
- one native scheduler job.

Configuration lives in the platform configuration directory. Mutable and sensitive state lives in
the platform data directory. The repository contains neither runtime configuration nor user data.

Profile removal is a confirmed lifecycle operation. It verifies/removes the scheduler job, removes
the keyring credential, then deletes managed configuration and mutable state. It never deletes the
repository or an external linked file.

The profile stores the absolute selected path. The CLI reads the file once per due run and
passes the same immutable bytes to Playwright and SHA-256. Results and local history keep
the digest without sending it to notification services. No portal download is implied.

## Authentication State Machine

The login flow classifies the page as:

- authenticated;
- login required;
- invalid credentials;
- visible CAPTCHA/MFA challenge;
- portal access denied;
- unknown contract.

A recognized form may be filled and submitted from the keyring. Hidden CAPTCHA markup does not
count as an active challenge. Invalid credentials close cleanly with recovery guidance. Visible
CAPTCHA or MFA waits for manual completion. Unknown pages stop after a bounded timeout.
The login command disables Playwright tracing and skips screenshots to protect credentials.

The browser profile retains cookies and authentication state across runs. Credential values are
never written to configuration, arguments, logs, results, notifications, screenshots by the
application, or test fixtures.

## Upload Correctness

A dry run stops before file selection. During profile inspection the provider can reopen the
profile once if the page or file control is unavailable. Login, challenge and access-denial
states stop the attempt. There is no second submission after selection.

The Naukri provider observes the browser's own POST requests during a single selection.
A successful file validation returns a key with a file URL. The subsequent profile update
must send that key in `textCV.fileKey` and return a successful HTTP response with boolean
`status: true`. This works for an unchanged filename and upload date. Keys, request bodies
and response bodies stay out of application logs. Browser traces are sensitive private data.

When the known endpoints are absent, a fresh success message or changed résumé update
text can supply UI evidence. A local filename alone cannot establish success. Once a known
request starts, wait for the correlated profile result. A rejected request
produces `UPLOAD_FAILED`. An ambiguous response, interruption or timeout after selection
produces `UPLOAD_UNVERIFIED`. Both retain diagnostics and neither triggers a retry.

Instahyre targets only the candidate résumé input. The display name can stay unchanged.
After selection, the résumé timestamp must advance and remain newer than the baseline
after one read-only reload. The two readings can differ by a second. An uncertain outcome
returns `UPLOAD_UNVERIFIED` without selecting the file again.

## Scheduling Architecture

Schedules contain independent rules. Each rule has one or more local `HH:MM` times and either all
days or selected weekdays. Overlapping day/time occurrences are rejected. The total is bounded by
47 calendar triggers, reserving the remaining Windows trigger for a current-user logon check.

| Platform | Implementation | Persistence model |
| --- | --- | --- |
| Windows | Task Scheduler XML | Current interactive user task |
| macOS | `~/Library/LaunchAgents` plist | Per-user GUI LaunchAgent |
| Linux | `~/.config/systemd/user` service and timer | Enabled user timer |

Windows task XML includes the current user, interactive-token logon, least privilege, an absolute
`pythonw.exe` path, an absolute working directory, `IgnoreNew`, battery-safe behavior, optional
wake, and a 30-minute execution limit. Import XML is written as UTF-16 bytes with a matching
declaration and BOM. Windows background browser windows use the documented tool-window style so
they do not remain in the taskbar. Playwright's bundled driver process is created with the Windows
no-console flag during background startup.

Installed jobs survive terminal closure and reboot. The user session must be signed in so the
keyring and dedicated browser profile are available. Screen lock and display sleep do not prevent a
background run. A powered-off machine cannot execute work. With catch-up enabled, Windows enables `StartWhenAvailable`
and a 30-second delayed current-user logon trigger; macOS enables `RunAtLoad`; Linux uses a
persistent timer plus a 30-second activation check. These all invoke `run --scheduled`.

`scheduling/checkpoint.py` coalesces missed local calendar occurrences into one attempt. A private
per-profile `schedule-state.json` stores normalized rules, catch-up preference and a UTC watermark.
Legacy profiles and checkpoints default to catch-up enabled. Disabling it removes startup
checks and limits execution to the scheduled minute, including after sleep. Changing this
preference resets the baseline on installation. Schedule copies are independent snapshots. First
installation establishes a baseline; reinstalling identical rules preserves it, while installing
changed rules establishes a new baseline. The due-slot search is bounded to two weeks regardless
of the length of an outage and respects selected weekdays and local DST transitions.

The workflow checks and atomically advances the watermark under the existing profile run lock,
before opening a browser. Thus queued startup/calendar callbacks, repeated logins, and uncertain
upload outcomes cannot replay the same due work. No new occurrence returns `NOT_DUE` without a
browser, notification, or overwrite of the last upload result. Missing, mismatched, or corrupt
checkpoint state fails closed. Dry runs never advance it. A failed attempt is not an automatic
retry queue; later scheduled occurrences are independent. Explicit manual `run` and
`schedule run-now` bypass this gate and do not advance the schedule checkpoint.

## Concurrency And Resource Lifecycle

Two independent controls prevent overlap:

1. the native scheduler refuses or ignores a second instance for the same job;
2. the per-profile lock protects manual and scheduled entry points.

The operating system owns the file lock and releases it when the process exits, including abnormal
termination. Diagnostic owner metadata remains in the lock file, but PID reuse and stale metadata
do not affect lock ownership.

Every run starts one browser process and persistent-data context. The process and context close in
the context-manager cleanup path on success or failure. Cookies and session data persist; browser
processes do not. Successful traces are stopped and discarded. Failure screenshots and traces are
retained only under the profile artifacts directory and are pruned by retention policy.

Application logs rotate at 1 MB with five backups. Result writes use a temporary file and atomic
replacement. Optional notification failure never changes a verified upload into a failure.

## Results And Diagnostics

Stable outcomes are:

- `SUCCESS`
- `DRY_RUN_SUCCESS`
- `CONFIG_ERROR`
- `AUTH_REQUIRED`
- `ACCESS_DENIED`
- `SITE_CHANGED`
- `PROFILE_NOT_READY`
- `UPLOAD_FAILED`
- `UPLOAD_UNVERIFIED`
- `NETWORK_ERROR`
- `ALREADY_RUNNING`
- `DEPENDENCY_ERROR`
- `INTERNAL_ERROR`

Each result contains a UTC timestamp, sanitized message, optional private artifact path, and stable
exit code. Logs record outcome categories and exception types without credentials, cookies, résumé
contents, or full page bodies.

## Official References

- [Playwright Python](https://playwright.dev/python/docs/library)
- [Playwright persistent contexts](https://playwright.dev/python/docs/api/class-browsertype#browser-type-launch-persistent-context)
- [Microsoft Task Scheduler](https://learn.microsoft.com/en-us/windows/win32/api/_taskschd/)
- [Apple timed jobs with launchd](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/ScheduledJobs.html)
- [systemd timers](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html)
- [Python keyring](https://keyring.readthedocs.io/en/stable/)
