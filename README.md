<p align="center">
  <img src="assets/logo.png" alt="Make Me Online logo" width="96" />
</p>

<h1 align="center">Make Me Online</h1>

<p align="center">
  A lightweight Windows system tray app that smoothly nudges your mouse cursor when your PC is idle, so Microsoft Teams keeps showing you as <strong>Available</strong>.
</p>

---

It waits until there has been no keyboard or mouse input for a random time (30 to
90 seconds by default), glides the cursor out and back, and then picks a new random
wait time. While you are using the PC, it does nothing. It never clicks, types or
uses the network, and it doesn't need admin rights.

> **Before using this on a work PC,** check your employer's IT policy. Some
> organisations prohibit mouse jigglers or detect them.

## Architecture

```mermaid
flowchart LR
    User([User]) -->|Right-click / double-click| Tray[TrayApp\ntray.py]
    Tray -->|Load green/grey icon| Icon[AppIcon\nicon.py]
    Tray -->|Start / Pause / Apply| Engine[Engine\nengine.py]
    Tray <-->|Load / Save JSON| Store[SettingsStore\nsettings.py]
    App[Application\napp.py] -->|Wires dependencies| Tray
    Tray -->|Resource usage| Usage[UsageMonitor\nusage.py]
    Usage -->|CPU and memory| Group[ProcessGroup\nwin32.py]
    Group --> Win32
    App -->|--self-test| SelfTest[SelfTest\nself_test.py]
    Engine -->|Sleep until a nudge could be due| Desktop[WindowsDesktop\nwin32.py]
    SelfTest -->|Verify idle reset| Desktop
    Desktop -->|GetLastInputInfo\nSendInput\nSetThreadExecutionState| Win32[(Windows Win32 API)]
    Store <--> File[(%LOCALAPPDATA%\\MakeMeOnline\nsettings.json)]
```

### How a nudge works

1. A background thread runs `Engine.tick()`, then sleeps until the next nudge could be due. While paused, it sleeps until you select **Start**.
2. It checks whether the app is enabled, within active hours, and whether `GetLastInputInfo` reports idle time above the current random target.
3. When idle long enough, `WindowsDesktop.nudge()` sends an 8-step `SendInput` glide out and back (~0.25 s total), stopping immediately if you move the mouse yourself.
4. `SetThreadExecutionState` keeps the PC and display awake while active.

## Set up Teams on the web

By default, Teams on the web only notices activity inside its own tab. To let it
see activity across the whole PC:

1. In Teams, open **Settings > Notifications and Activity > Presence**.
2. Turn on **Keep my current status when I'm active outside of Teams**.
3. Select **Allow** when the browser asks for permission.

Teams can then be in the background, but keep its tab open. See
[Microsoft's instructions](https://support.microsoft.com/en-us/teams/notifications-settings/change-your-status-in-microsoft-teams).

If the setting is missing or your browser doesn't support it, keep the Teams tab
visible and leave the cursor resting over it.

The Teams desktop app doesn't need this setup.

## Use the app

Run `MakeMeOnline.exe`. A green cursor badge appears in the system tray, possibly
behind the **^** arrow. Green means active and grey means paused. Hover to see the
current state and interval, double-click to toggle, or right-click for the menu:

| Menu item | What it does |
| --- | --- |
| Make Me Online v0.1.0 - Active/Paused | Shows the current version and state |
| Pause / Start | Turns nudging off or on |
| Interval | Sets how long the PC must be idle before a nudge |
| Only 09:00-17:30 on active days | Limits nudging to your active hours |
| Open settings file | Opens `settings.json` |
| Reload settings | Applies changes made to the file |
| Resource usage | Shows the CPU and memory used since the app started |
| About | Shows version and active interval |
| Exit | Closes the app |

To start it when you sign in, press **Win+R**, enter `shell:startup`, and put a
shortcut to the `.exe` in that folder.

## Settings

Settings are stored in `%LOCALAPPDATA%\MakeMeOnline\settings.json`.

| Setting | Default | Meaning |
| --- | --- | --- |
| `min_interval_seconds` | `30` | Shortest idle time before a nudge (at least 5) |
| `max_interval_seconds` | `90` | Longest idle time before a nudge (at most 240) |
| `max_nudge_pixels` | `80` | Largest movement in each direction (2 to 400). Windows pointer speed can change the actual distance |
| `keep_awake` | `true` | Stops the PC and display from sleeping while the app is on |
| `start_active` | `true` | Starts nudging when the app opens |
| `active_hours_enabled` | `false` | Only nudges during active hours |
| `active_hours_start` | `"09:00"` | Start time |
| `active_hours_end` | `"17:30"` | End time. If earlier than the start, the period runs overnight |
| `active_days` | `[0, 1, 2, 3, 4]` | Active days, from Monday (`0`) to Sunday (`6`) |

## Resource usage

Right-click the tray icon and select **Resource usage** to see the average CPU use
since the app started and its current memory use. The result is also written to the
log. CPU is a percentage of one core, so it reads higher than in Task Manager, which
uses all cores.

Developers can measure more precisely in PowerShell, from the repo folder:

```powershell
uv run python tools/measure.py                               # the running app
uv run python tools/measure.py --exe dist\MakeMeOnline.exe   # start, measure, stop
```

Add `--seconds 180` for a steadier result (the default is 60). To compare two builds,
use the same duration and leave the PC alone, because nudges also use some CPU. The
app must not already be running when you use `--exe`.

Both methods include the small launcher process that a one-file `.exe` needs.

## Limits

- **Locking the PC sets Teams to Away.** The app can't change that.
- **It can stop the PC from locking itself.** Nudges count as activity, so lock the
  PC yourself (**Win+L**) when you leave it.
- **Closing a laptop lid** or choosing Sleep still puts the PC to sleep.
- **A status you set yourself**, or one from your calendar or a call, still applies.
- **Windows may block nudges** while a program running as administrator is in front.

## Troubleshooting

The log is at `%LOCALAPPDATA%\MakeMeOnline\make-me-online.log`. Run the app with
`--verbose` to log every nudge.

To check that nudges reset the Windows idle timer, run this in PowerShell and leave
the mouse and keyboard alone for a few seconds:

```powershell
$p = Start-Process .\dist\MakeMeOnline.exe --self-test -Wait -PassThru
$p.ExitCode   # 0 = passed, 1 = failed, 2 = the PC was in use
```

The `.exe` isn't signed, so SmartScreen or antivirus software may warn about it. If
so, you can build it yourself or run it from source.

## Develop

You need [uv](https://docs.astral.sh/uv/) 0.12 or later. It installs Python 3.14 and
the dependencies for you. In PowerShell, from the repo folder:

```powershell
uv sync                                # create the environment
uv run make-me-online                  # run from source
uv run ruff format                     # format
uv run ruff check                      # lint
uv run ty check                        # type-check
uv run pytest                          # test
uv run pyinstaller MakeMeOnline.spec   # build dist\MakeMeOnline.exe
```

Formatting, linting, type-checking and tests also work in WSL. Running the app and
building the `.exe` need Windows.

### Makefile commands

If you have GNU `make` (e.g. in WSL or via MSYS2/Chocolatey on Windows), you can use
the `Makefile` shortcuts instead:

| Command | What it does |
| --- | --- |
| `make help` | List all available targets (default) |
| `make sync` | Create or update the virtual environment (`uv sync`) |
| `make run` | Run the app from source (Windows) |
| `make format` | Format code with `ruff` |
| `make format-check` | Check formatting without modifying files |
| `make lint` | Lint code with `ruff` |
| `make typecheck` | Type-check code with `ty` |
| `make test` | Run the test suite with `pytest` |
| `make check` | Run `format-check`, `lint`, `typecheck`, and `test` |
| `make build` | Build `dist/MakeMeOnline.exe` with PyInstaller (Windows) |
| `make icons` | Regenerate tray and app icons via `tools/render_icons.py` |
| `make measure` | Measure CPU and memory usage of the running app (Windows) |
| `make clean` | Remove `build/`, `dist/`, `.pytest_cache/`, and `.ruff_cache/` |

### Use one checkout from both WSL and Windows

Windows and Linux can't share a `.venv`. If the repo is in WSL, give Windows its own
environment before running `uv` in PowerShell:

```powershell
$env:UV_PROJECT_ENVIRONMENT = "$env:LOCALAPPDATA\MakeMeOnline-dev\venv"
```

### Code layout

The code is object-oriented: each class has one job and receives the objects it needs
through its constructor.

| File | Main class | Job |
| --- | --- | --- |
| `app.py` | `Application` | Reads the command line and connects everything |
| `tray.py` | `TrayApp` | Tray icon and menu |
| `icon.py` | `AppIcon` | Loads the tray icons |
| `usage.py` | `UsageMonitor` | Calculates CPU and memory use |
| `engine.py` | `Engine` | Decides when to nudge |
| `settings.py` | `Settings`, `SettingsStore` | Setting values and the JSON file |
| `win32.py` | `WindowsDesktop`, `ProcessGroup` | Windows API calls |
| `self_test.py` | `SelfTest` | The `--self-test` check |

When debugging, start with `Engine.tick()`: it makes every decision about
nudging. `Engine.seconds_until_next_check()` decides how long to sleep in between.

To change the logo, edit `tools/render_icons.py` and run
`uv run python tools/render_icons.py`.
