# Changelog

## 0.6.1 - Unreleased

- Update Sparkle to 2.11.1 for safer handling of macOS delta updates and signature data.

## 0.6.0 - 2026-12-22

**Highlights:** On macOS and Linux, attention alerts follow the monitors you plug in or unplug without resetting the timer. Thanks @SebTardif! On all three platforms, `nameplate --version` reports the installed version and the CLI rejects invalid alert durations. Windows now ships with .NET 10 LTS.

- Fixed (Linux): plugging or unplugging a monitor moves the attention card and frames to the current displays without restarting the attention timeout. Thanks @SebTardif (#67).
- Fixed (macOS): keep one pulsing border per connected display without restarting the alert or its timer. Thanks @SebTardif (#68, #69).
- Added: `nameplate --version` reports the installed version on macOS, Windows and Linux without launching the app.
- Fixed: reject non-finite attention durations before sending an alert, avoiding sticky alerts on Linux and serialization failures on Windows and macOS.
- Fixed (website): point Windows and Linux previews to their configuration guides and link to the latest release in About.
- Maintenance (Windows): build the self-contained app with .NET 10 LTS now that .NET 8 is out of support.

## 0.5.4 - 2026-12-21

**Highlights:** On Linux, unlocking another session no longer triggers a splash on your desktop. Releases now update the Homebrew cask and Linux formula directly.

- Fixed (Linux): show the unlock splash only for the current session, including when the systemd user manager starts Nameplate. Thanks @SebTardif (#52).
- Maintenance: update the Homebrew cask and Linux formula directly after publication so releases can finish with a Contents-only tap token.

## 0.5.3 - 2026-12-21

**Highlights:** Attention cards keep their timers across display changes on Windows and Linux. On macOS, dismissing a queued request now unblocks the waiting CLI, and Sparkle 2.11.0 includes security fixes for update paths and release-note links.

- Fixed (Windows): preserve active attention cards and their original timeout across settings and display changes; keep sticky cards dismissible if the global mouse hook fails, with click-through outside the card. Thanks @SebTardif (#56, #57).
- Fixed (Linux): follow monitor geometry changes for decorations and active attention without restarting its timeout. Thanks @SebTardif (#59).
- Fixed (macOS): `nameplate dismiss` now acknowledges queued `--wait` requests even before the app picks them up.
- Fixed (Linux): a second start no longer deletes the active daemon's command socket, and connect splashes preserve unacknowledged attention cards and their dismissal timers. Thanks @SebTardif (#50, #51).
- Fixed (Windows/Linux): retain running preferences when settings cannot be read or parsed; deleting settings still restores defaults. Thanks @SebTardif (#58).
- Maintenance: update Sparkle to 2.11.0 and refresh six Linux dependency pins while keeping Rust 1.92.
- Maintenance: refresh eleven additional compatible Linux dependency pins, retaining Rust 1.92.
- Maintenance: update the Windows test SDK to 18.13.0 and its Visual Studio runner to 4.0.2.
- Maintenance: refresh ten compatible Linux dependencies, including GTK bindings, while retaining Rust 1.92 support.

## 0.5.2 - 2026-11-15

**Highlights:** Update Sparkle with fixes for update installation and release-note handling, plus refreshed Linux and Windows dependencies.

- Maintenance: update Sparkle to 2.10.1, Microsoft.NET.Test.Sdk to 18.12.0, and compatible Rust dependencies while retaining Rust 1.92 and .NET 8 support.

## 0.5.1 - 2026-10-23

**Highlights:** Windows commands now reach the calling session, with pipe access restricted to the signed-in user even when elevated.

- Fixed (Windows): route commands to the calling session, restrict pipe access to the signed-in user even when elevated, and explain how to restart an older tray after updating. Thanks @SebTardif!
- Maintenance: update the Linux system-deps build dependency to 9.0.1 while retaining Rust 1.92 support.
- Maintenance: update the Linux libc dependency to 0.2.191 while retaining Rust 1.92 support.
- Maintenance: move macOS CI and release builds to the Apple silicon `xcode-27` runner while preserving macOS 15 support.

## 0.5.0 - 2026-10-16

**Highlights:** Anchor name tags at the center of any screen edge on macOS, Windows, and Linux, with precise offsets and improved macOS overlay visibility.

- Name tags can anchor to the center of any screen edge on macOS, Windows, Linux, and the website demo, with signed offsets on centered axes, display-bounded placement, and numeric offset entry/reset in macOS settings and the demo. Thanks @Czaruno!
- Fixed (macOS): floating overlay panels retain their requested window level, keeping name tags and splashes above regular windows. Thanks @Czaruno!
- Maintenance: build and verify all release artifacts in GitHub Actions, with signed tags, notarization, Sparkle feed publication, checksums, and a Homebrew update handoff.
- Maintenance: update four compatible Rust dependencies, Microsoft.NET.Test.Sdk to 18.11.0, and the pinned artifact download action to 8.0.2 while retaining Rust 1.92 and .NET 8 support.
- Maintenance: update eight compatible Rust dependencies, the xUnit Visual Studio runner to 4.0.1 (fixing test-thread limiting while retaining .NET 8 support), and the pinned artifact upload action to 7.0.2.
- Maintenance: update Sparkle to 2.10.0, Microsoft.NET.Test.Sdk to 18.10.1, compatible Rust dependencies, and pinned CI setup/artifact actions while preserving the supported runtime floors.

## 0.4.0 - 2026-09-13

**Highlights:** Move name tags inward from any corner with configurable horizontal and vertical offsets on macOS, Windows, and Linux.

- Name-tag horizontal and vertical offsets can now move the tag inward from its selected corner on macOS, Windows, and Linux. Thanks @Czaruno!
- Maintenance: update Sparkle, Linux dependencies, Windows test tooling, and GitHub Actions checkout.

## 0.3.1 - 2026-07-16

- Overlay visibility changes now fade smoothly on macOS, Windows, and Linux, with reduced-motion settings respected.

## 0.3.0 - 2026-07-15

- macOS: attention alerts now dismiss on any mouse click without consuming it, so the intended control underneath still receives the click.
- Website: the connect-splash demo now mirrors the native frame trace, glow, identity plate, exit timing, and Reduce Motion behavior; its attention demo also preserves the clicked control.
- Windows/Linux: connect splashes now match the macOS frame trace, glow, identity-plate entrance, exit timing, and reduced-motion behavior; attention alerts dismiss on any mouse click without consuming it (X11 on Linux).
- macOS: connect splash now traces the identity-colored screen perimeter, springs the nameplate into focus, dissolves smoothly, respects Reduce Motion, and plays when Nameplate launches.
- Fixed (macOS): remote-only overlays now use dedicated-port and process signals for best-effort TeamViewer and AnyDesk session detection. Thanks @abhinavgautam01!
- Linux: install Nameplate with `brew install steipete/tap/nameplate` and keep it current with `brew upgrade`. Thanks @officiallymarky!
- Fixed (macOS): imported config links now preserve watermark opacity values through the full Settings range instead of silently clamping them to 30%. Thanks @abhinavgautam01!
- Fixed (macOS): `nameplate attention --color` now rejects invalid values and normalizes valid hex colors before handing requests to the app. Thanks @abhinavgautam01!
- Fixed (macOS): Settings window placement now persists across app restarts. Thanks @abhinavgautam01!
- Fixed (macOS): rapid attention requests now queue and display in order instead of overwriting each other, while legacy handoffs still migrate. Thanks @abhinavgautam01!
- Fixed (macOS): attention cards now stay visibly bounded and click-through until presentation succeeds, recover safely across display and Space changes, and can be cleared with `nameplate dismiss` without quitting the app.
- Fixed (macOS): Sparkle now stays disabled for Homebrew-managed installs even when the app lives directly in `/Applications`. Thanks @abhinavgautam01!
- macOS: `nameplate attention --wait` now blocks until the human clicks, app-driven dismissal, request expiry, or wait timeout, with scriptable exit codes and FIFO behavior for concurrent alerts. Thanks @mvanhorn!
- Optional name-tag info lines show the current IP address, uptime, macOS version, and location without opening the menu. Thanks @mvanhorn!

## 0.2.5 - 2026-07-09

- Changed (Windows/Linux): new and unconfigured installs now default to square frame corners; macOS keeps its rounded bottom-corner default.
- Fixed: the DMG installer window no longer clips the bottom of the drag-to-install background (window height now accounts for the title bar).

## 0.2.4 - 2026-07-09

- Fixed (Windows): DPI-correct overlay sizing so frame corners aren't clipped on scaled displays.
- Fixed: overlay frames now track display size changes reliably — screen frames are re-synced after display reconfiguration settles (remote-session window resizes reported stale sizes before). Sticky attention borders and the card re-anchor too.

## 0.2.3 - 2026-07-08

- Attention alerts now stay on screen until clicked by default (all platforms); pass `--duration <seconds>` for the old auto-dismiss behavior.
- The attention card clamps to the visible screen area so it stays fully readable on small displays.

## 0.2.2 - 2026-07-08

- Fixed: fleet-file watcher no longer triggers status/overlay redraws every 15 s when `fleet.json` is absent. Thanks @abhinavgautam01!
- Fixed: `nameplate://` deep links now match case-insensitively (`Nameplate://Config` works). Thanks @abhinavgautam01!
- Fixed: future-dated attention requests (clock drift, spoofed handoff) are rejected by the freshness filter. Thanks @abhinavgautam01!
- Status menu falls back to a routable IPv6 address when no IPv4 is available (IPv6-only/NAT64 networks). Thanks @abhinavgautam01!
- Website: "Summon me" demo fires a real attention alert (card + pulsating frame) on the page; one subtle frame-pulse hint per session when the agents section scrolls into view — never uninvited.

## 0.2.1 - 2026-07-07

- Windows port in `windows/` (C#/.NET 8 WPF): click-through frame/tag/watermark/splash overlays per monitor, real remote-connect splash via WTS session events, tray dashboard, named-pipe CLI (`nameplate attention|splash`), fleet.json compatibility, and hostname-color parity with macOS. Verified on Windows 11 (21 core tests + on-VM overlay/attention proof).
- Linux port in `linux/` (Rust + GTK4): the same overlay set for X11 (xrdp/VNC fleets; Wayland renders best-effort), unix-socket CLI, logind unlock splash, fleet.json compatibility, and color parity. Verified on Ubuntu 26.04 (8 core tests + on-VM overlay/attention proof).
- Releases now ship per-platform artifacts: `Nameplate-Windows-{x64,arm64}.zip` and `Nameplate-Linux-{x86_64,arm64}.tar.gz` alongside the Mac zip/DMG, with stable `releases/latest` download URLs.
- Website: cross-platform — the live settings window auto-adopts your OS's chrome (macOS / Windows 11 / GNOME) with a manual OS toggle, and the download button targets your platform.
- Releases now ship a notarized DMG with a branded drag-to-install background, plus stable `Nameplate.dmg` / `Nameplate.zip` download URLs via `releases/latest`; website and README link the DMG.
- Per-Mac location: optional `location` field (fleet file or Settings) shown in the status menu, connect splash, and identity.

## 0.2.0 - 2026-07-07

- `nameplate://config` URL: opens a floating confirmation panel summarizing the proposed identity/layer settings with Cancel/Apply — the website's live settings window sends its state here via "Apply on this Mac".
- Homebrew cask: `brew install --cask steipete/tap/nameplate` (installs the app and links the `nameplate` CLI).
- Website: the settings screenshot is now a live interactive remake of the Settings window — tabs work, and Identity/Layers/Splash/General controls restyle the nameplate the page itself wears; "Apply on this Mac" hands the config to the app, and the site ships a social card.

## 0.1.1 - 2026-07-07

- Project website in `docs/`, served at [nameplate.sh](https://nameplate.sh) via GitHub Pages.
- Fixed: the rounded-corner toggle tiles in Settings → Layers only accepted clicks on their border; the whole tile is now clickable.

## 0.1.0 - 2026-07-07

- Initial release: frame, name tag, watermark, and connect-splash overlays with per-host default colors.
- Status menu doubles as a dashboard: uptime, IP address (click to copy), CPU load, RAM, free disk, and layer toggles.
- Frame corner rounding is configurable per corner (radius slider + corner toggles); default rounds only the bottom corners.
- Agent skill for attention alerts ships in `skills/nameplate-attention/`.
- Decoration visibility mode: show frame/tag/watermark/splash always, or only when viewed remotely (virtual display detected or Screen Sharing/VNC connected); attention alerts are exempt.
- Native grouped settings (System Settings style): Identity, Layers, Splash, General, and About panes with a live preview.
- Fleet file support (`~/.config/nameplate/fleet.json`) to brand every Mac from one synced dotfile.
- Bundled `nameplate` CLI: `attention` (topmost message card + pulsating borders for agents that need the human), `splash`, and `settings`.
- Sparkle auto-updates for Developer ID release builds (disabled for dev and Homebrew installs).
- Designed app icon: dark glass screen with a glowing jade frame and nameplate pill.
- Start at login, menu bar name toggle, hideable menu bar icon, and `nameplate://splash` URL scheme.
