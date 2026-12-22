# CLI reference

Homebrew links the macOS helper from inside `Nameplate.app`. On Windows and Linux, run commands with the tray app or overlay daemon executable.

For a direct macOS app install, run `/Applications/Nameplate.app/Contents/Helpers/nameplate` directly or link it into `~/bin`. To use the short command in future shells, also add the last line to your shell profile if `~/bin` is missing from `PATH`.

```sh
mkdir -p ~/bin
ln -s /Applications/Nameplate.app/Contents/Helpers/nameplate ~/bin/nameplate
export PATH="$HOME/bin:$PATH"
```

## Platform support

| Command or option | macOS | Windows | Linux |
| --- | --- | --- | --- |
| `--version` | ✓ | ✓ | ✓ |
| `splash` | ✓ | ✓ | ✓ |
| `attention --title --duration --color` | ✓ | ✓ | ✓ |
| `attention --wait --timeout` | ✓ | — | — |
| `settings` | ✓ | — | — |
| `dismiss` | ✓ | — | — |

## Common commands

Run `nameplate --version` to print the installed version without starting the app or contacting a running instance. The unbundled macOS development helper reports `nameplate dev`.

Windows ships a GUI executable. In PowerShell, run `.\nameplate.exe --version | Out-Host` from its directory so the shell waits for the output before showing the next prompt. In Command Prompt, use `start "" /wait nameplate.exe --version`.

Replay the identity splash:

```sh
nameplate splash
```

Ask for the user's attention:

```sh
nameplate attention "Need approval before release" \
  --title "Agent needs attention" --duration 30 --color "#E24B30"
```

Use a finite number of seconds for `--duration`. Without `--duration`, the card remains until a mouse click. On X11, Windows, and macOS the click dismisses the card without consuming the click intended for the underlying control. Wayland does not allow global click observation, so use `--duration` there.

## macOS commands

The macOS CLI adds acknowledgement and lifecycle commands:

```text
nameplate attention <message> [--title <title>] [--duration <seconds>] [--color <hex>]
  [--wait] [--timeout <seconds>]
nameplate splash
nameplate settings
nameplate dismiss
```

`--wait` blocks for up to 600 seconds by default. `--timeout` changes that limit and requires `--wait`.

| Exit code | Outcome |
| --- | --- |
| `0` | The user clicked to dismiss the alert. |
| `3` | Nameplate dismissed the alert without a click. |
| `4` | The wait timed out, the request expired, or a newer state superseded it. |

Concurrent alerts queue in order. `nameplate dismiss` clears active and queued alerts without quitting the app. Each dismissed `--wait` command exits with code `3`, including requests the app has yet to read. The CLI starts Nameplate when needed.

## macOS scripting hooks

Darwin notifications work from an SSH session without activating the app:

```sh
notifyutil -p com.steipete.nameplate.splash
notifyutil -p com.steipete.nameplate.settings
```

The `nameplate://splash` and `nameplate://settings` URLs are also registered. Darwin notifications are the more dependable path for a menu-bar-only app.

The repository includes a [Nameplate attention skill](../skills/nameplate-attention/SKILL.md) for agents that need a structured human-approval handoff.
