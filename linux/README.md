# Nameplate for Linux

Nameplate brands Linux machines in a remote-desktop fleet with the same stable identity as the macOS app. It draws a click-through colored frame, name-tag pill, translucent watermark, animated connect splash, and agent-attention cards over every monitor without modifying the wallpaper.

The X11 path is the primary target for xrdp and VNC fleets. Wayland layer-shell support is optional.

## Install

Homebrew on Linux installs Nameplate and its GTK4/X11 dependencies from source, then keeps it current with `brew upgrade`:

```sh
brew install steipete/tap/nameplate
```

Alternatively, download the `x86_64` or `arm64` Linux tarball from the [latest release](https://github.com/steipete/Nameplate/releases/latest). The tarball requires the system GTK4 and X11 runtime libraries.

## Build

Install Rust, a C compiler, `pkg-config`, GTK4 development headers, and X11 development headers. Package names vary by distribution; on Debian/Ubuntu they are typically:

```sh
sudo apt install build-essential pkg-config libgtk-4-dev libx11-dev libxi-dev
```

Build from this directory:

```sh
cargo build --release
```

The binary is `target/release/nameplate`. Runtime packages need GTK4 (`libgtk-4-1` on Debian/Ubuntu) and X11 libraries.

Core parity tests do not need GTK:

```sh
cargo test -p nameplate-core
```

## Run

Start the overlay daemon in the graphical session:

```sh
nameplate
```

Commands use JSON lines over `$XDG_RUNTIME_DIR/nameplate.sock`. If the socket is absent, the command starts a detached daemon and retries automatically:

```sh
nameplate splash
nameplate attention "Need 1Password approval" \
  --title "Agent needs attention" --duration 12 --color '#E24B30'
```

The daemon listens for monitor changes and rebuilds one GTK window per monitor per enabled layer.

Nameplate listens for logind `Unlock` signals only on its own session. If the systemd user manager starts it outside a login session, Nameplate uses the graphical session identified by the current user's [logind `Display` property](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.login1.html). When neither identifies a single session, Nameplate logs why it disabled unlock splashes. Other splash triggers still work.

The splash traces the colored perimeter, brings the identity plate into focus, and respects GTK's animation preference. A splash leaves an existing attention card and its original timeout intact. On X11, any mouse-button press dismisses an attention card without consuming the event; an optional timeout still works everywhere. Launching the daemon a second time leaves the running daemon's command socket intact.

## X11 and Wayland

On X11, Nameplate applies `_NET_WM_STATE_ABOVE`, skip-taskbar, and skip-pager window-manager hints, positions each window over its monitor, and gives every overlay an empty GDK input region. An XI2 raw-button observer sees attention-dismissal clicks without grabbing them, so the target application receives the same event.

Wayland compositors do not permit ordinary applications to position always-on-top windows. Build the optional integration when the distribution provides `gtk4-layer-shell` development files:

```sh
cargo build --release --features layer-shell
```

That feature anchors overlay-layer surfaces to each output through `gtk4-layer-shell`. Compositor support for the layer-shell protocol is required. The feature is not part of the default build and does not affect X11. Wayland intentionally blocks arbitrary global input observation, so click-anywhere dismissal is X11-only; use `--duration` for attention alerts on Wayland.

## Configuration

Fleet identity is read from `~/.config/nameplate/fleet.json`, or `$XDG_CONFIG_HOME/nameplate/fleet.json` when `XDG_CONFIG_HOME` is set. Its schema matches macOS: lowercase short hostnames map to entries whose fields are all optional.

```json
{
  "megaclaw": { "name": "MEGACLAW", "color": "#1D9E75", "glyph": "🦞" },
  "clawmac":  { "name": "clawmac",  "color": "#E24B30", "glyph": "🔥" },
  "studio-1": { "color": "#7F77DD" }
}
```

Local overrides and visual settings live beside it in `settings.json`. Unknown fields are ignored; omitted fields use Linux application defaults. Unreadable or malformed settings preserve the running settings; deleting the file restores defaults. Attention borders follow connected monitors as they are added, removed, moved or resized. If the monitor showing the card goes away, the card moves to a remaining monitor. The original timeout keeps running, even while no monitor is connected.

```json
{
  "name": "lab-linux-1",
  "color": "#378ADD",
  "glyph": "🐧",
  "useFleetFile": true,
  "frameEnabled": true,
  "frameThickness": 4,
  "frameOpacity": 1,
  "frameCornerRadius": 16,
  "frameRoundTopLeft": false,
  "frameRoundTopRight": false,
  "frameRoundBottomLeft": false,
  "frameRoundBottomRight": false,
  "tagEnabled": true,
  "tagCorner": "bottomLeft",
  "tagHorizontalOffset": 120,
  "tagVerticalOffset": 48,
  "tagShowsGlyph": true,
  "watermarkEnabled": false,
  "watermarkCorner": "bottomRight",
  "watermarkOpacity": 0.12,
  "splashEnabled": true,
  "splashDuration": 1.8
}
```

Linux defaults to square frame corners. Set any per-corner value to `true` to opt into rounding. Name tags support all four corners plus `topCenter`, `leftCenter`, `rightCenter`, and `bottomCenter` through the existing `tagCorner` key. Offsets on edge-anchored axes move inward; centered axes accept negative values (left/up) and positive values (right/down), in pixels. The old 400-pixel limit is removed and placement stays inside each display. For example, `"tagCorner": "rightCenter"` with `"tagVerticalOffset": -100` places the tag above the right-edge midpoint. See [Name-tag placement](../docs/configuration.md#name-tag-placement) for all values and offset rules.

Changes to either file are applied live, including editor/sync tools that replace files atomically. Fleet values take precedence over local identity values; missing values fall back to local settings and then hostname defaults.

## Identity parity

Unconfigured machines use the exact macOS palette and FNV-1a 64-bit mapping over the lowercased first DNS label. Three- and six-digit hex colors normalize to uppercase six-digit form. Pill foreground switches between black and white using the same WCAG relative-luminance calculation and `> 0.4` threshold as macOS.
