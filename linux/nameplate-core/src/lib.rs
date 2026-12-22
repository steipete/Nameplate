//! Platform-independent Nameplate identity, configuration, and IPC semantics.

use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::ffi::{CStr, c_char};

pub const PALETTE: [&str; 8] = [
    "#E24B30", "#EF9F27", "#8BC34A", "#1D9E75", "#22B8CF", "#378ADD", "#7F77DD", "#D4537E",
];

pub fn short_hostname(host: &str) -> String {
    let lowered = host.trim().to_lowercase();
    lowered
        .split('.')
        .next()
        .filter(|part| !part.is_empty())
        .unwrap_or(&lowered)
        .to_owned()
}

pub fn current_hostname() -> String {
    let mut buffer = [0 as c_char; 256];
    // SAFETY: writable fixed-size buffer; gethostname is capped below its capacity.
    if unsafe { libc_gethostname(buffer.as_mut_ptr(), buffer.len() - 1) } != 0 {
        return "linux".to_owned();
    }
    // SAFETY: buffer starts zeroed and the final byte remains zero.
    let host = unsafe { CStr::from_ptr(buffer.as_ptr()) }.to_string_lossy();
    if host.is_empty() {
        "linux".to_owned()
    } else {
        host.into_owned()
    }
}

#[cfg(unix)]
unsafe fn libc_gethostname(name: *mut c_char, len: usize) -> i32 {
    unsafe extern "C" {
        fn gethostname(name: *mut c_char, len: usize) -> i32;
    }
    // SAFETY: caller supplies a valid writable buffer of `len` bytes.
    unsafe { gethostname(name, len) }
}

#[cfg(not(unix))]
unsafe fn libc_gethostname(_name: *mut c_char, _len: usize) -> i32 {
    -1
}

pub fn palette_index(host: &str) -> usize {
    let mut hash = 0xcbf2_9ce4_8422_2325_u64;
    for byte in short_hostname(host).as_bytes() {
        hash ^= u64::from(*byte);
        hash = hash.wrapping_mul(0x0000_0100_0000_01b3);
    }
    (hash % PALETTE.len() as u64) as usize
}

pub fn default_color(host: &str) -> &'static str {
    PALETTE[palette_index(host)]
}

pub fn normalize_hex(raw: &str) -> Option<String> {
    let raw = raw.trim().strip_prefix('#').unwrap_or(raw.trim());
    if !raw.bytes().all(|byte| byte.is_ascii_hexdigit()) {
        return None;
    }
    match raw.len() {
        3 => {
            Some(format!("#{0}{0}{1}{1}{2}{2}", &raw[0..1], &raw[1..2], &raw[2..3]).to_uppercase())
        }
        6 => Some(format!("#{raw}").to_uppercase()),
        _ => None,
    }
}

pub fn rgb(hex: &str) -> Option<(f64, f64, f64)> {
    let normalized = normalize_hex(hex)?;
    let value = u32::from_str_radix(&normalized[1..], 16).ok()?;
    Some((
        f64::from((value >> 16) & 0xff) / 255.0,
        f64::from((value >> 8) & 0xff) / 255.0,
        f64::from(value & 0xff) / 255.0,
    ))
}

pub fn relative_luminance(hex: &str) -> f64 {
    let Some((red, green, blue)) = rgb(hex) else {
        return 0.0;
    };
    let channel = |value: f64| {
        if value <= 0.03928 {
            value / 12.92
        } else {
            ((value + 0.055) / 1.055).powf(2.4)
        }
    };
    0.2126 * channel(red) + 0.7152 * channel(green) + 0.0722 * channel(blue)
}

pub fn prefers_dark_text(hex: &str) -> bool {
    relative_luminance(hex) > 0.4
}

#[derive(Clone, Debug, Default, Deserialize, PartialEq, Eq, Serialize)]
pub struct FleetEntry {
    pub name: Option<String>,
    pub color: Option<String>,
    pub glyph: Option<String>,
}

pub type Fleet = HashMap<String, FleetEntry>;

pub fn parse_fleet(data: &[u8]) -> Result<Fleet, serde_json::Error> {
    let decoded: Fleet = serde_json::from_slice(data)?;
    Ok(decoded
        .into_iter()
        .map(|(key, value)| (short_hostname(&key), value))
        .collect())
}

#[derive(Clone, Copy, Debug, Default, Deserialize, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub enum Corner {
    TopLeft,
    TopRight,
    #[default]
    BottomLeft,
    BottomRight,
}

/// Name-tag anchors; existing `tagCorner` values still deserialize unchanged.
#[derive(Clone, Copy, Debug, Default, Deserialize, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub enum TagPosition {
    TopLeft,
    TopCenter,
    TopRight,
    LeftCenter,
    RightCenter,
    #[default]
    BottomLeft,
    BottomCenter,
    BottomRight,
}

impl TagPosition {
    /// Local top-left origin. Edge offsets move inward; centered offsets are signed.
    pub fn origin(
        self,
        width: f64,
        height: f64,
        tag_width: f64,
        tag_height: f64,
        inset: f64,
        horizontal_offset: f64,
        vertical_offset: f64,
    ) -> (f64, f64) {
        let horizontal = match self {
            Self::TopLeft | Self::LeftCenter | Self::BottomLeft => -1,
            Self::TopCenter | Self::BottomCenter => 0,
            _ => 1,
        };
        let vertical = match self {
            Self::TopLeft | Self::TopCenter | Self::TopRight => -1,
            Self::LeftCenter | Self::RightCenter => 0,
            _ => 1,
        };
        (
            tag_axis_origin(horizontal, width, tag_width, inset, horizontal_offset),
            tag_axis_origin(vertical, height, tag_height, inset, vertical_offset),
        )
    }
}

fn tag_axis_origin(anchor: i8, extent: f64, item: f64, inset: f64, offset: f64) -> f64 {
    let finite = |value: f64| if value.is_finite() { value } else { 0.0 };
    let available = (finite(extent) - finite(item).max(0.0)).max(0.0);
    let inset = finite(inset).clamp(0.0, available / 2.0);
    let offset = finite(offset);
    let proposed = match anchor {
        -1 => inset + offset.max(0.0),
        0 => available / 2.0 + offset,
        _ => available - inset - offset.max(0.0),
    };
    proposed.clamp(inset, available - inset)
}

#[derive(Clone, Debug, Deserialize, PartialEq, Serialize)]
#[serde(default, rename_all = "camelCase")]
pub struct Settings {
    pub name: Option<String>,
    pub color: Option<String>,
    pub glyph: Option<String>,
    pub use_fleet_file: bool,
    pub frame_enabled: bool,
    pub frame_thickness: f64,
    pub frame_opacity: f64,
    pub frame_corner_radius: f64,
    pub frame_round_top_left: bool,
    pub frame_round_top_right: bool,
    pub frame_round_bottom_left: bool,
    pub frame_round_bottom_right: bool,
    pub tag_enabled: bool,
    pub tag_corner: TagPosition,
    pub tag_horizontal_offset: f64,
    pub tag_vertical_offset: f64,
    pub tag_shows_glyph: bool,
    pub watermark_enabled: bool,
    pub watermark_corner: Corner,
    pub watermark_opacity: f64,
    pub splash_enabled: bool,
    pub splash_duration: f64,
}

impl Default for Settings {
    fn default() -> Self {
        Self {
            name: None,
            color: None,
            glyph: None,
            use_fleet_file: true,
            frame_enabled: true,
            frame_thickness: 4.0,
            frame_opacity: 1.0,
            frame_corner_radius: 16.0,
            frame_round_top_left: false,
            frame_round_top_right: false,
            frame_round_bottom_left: false,
            frame_round_bottom_right: false,
            tag_enabled: true,
            tag_corner: TagPosition::BottomLeft,
            tag_horizontal_offset: 0.0,
            tag_vertical_offset: 0.0,
            tag_shows_glyph: true,
            watermark_enabled: false,
            watermark_corner: Corner::BottomRight,
            watermark_opacity: 0.12,
            splash_enabled: true,
            splash_duration: 1.8,
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Identity {
    pub name: String,
    pub color: String,
    pub glyph: String,
    pub hostname: String,
}

pub fn resolve_identity(host: &str, settings: &Settings, fleet: Option<&FleetEntry>) -> Identity {
    let fleet = settings.use_fleet_file.then_some(fleet).flatten();
    let default_name = short_hostname(host);
    let name = fleet
        .and_then(|entry| entry.name.as_deref())
        .or(settings.name.as_deref())
        .map(str::trim)
        .filter(|name| !name.is_empty())
        .unwrap_or(default_name.as_str())
        .to_owned();
    let configured_color = fleet
        .and_then(|entry| entry.color.as_deref())
        .or(settings.color.as_deref());
    let color = configured_color
        .and_then(normalize_hex)
        .unwrap_or_else(|| default_color(host).to_owned());
    let glyph = fleet
        .and_then(|entry| entry.glyph.as_deref())
        .or(settings.glyph.as_deref())
        .unwrap_or_default()
        .trim()
        .to_owned();
    Identity {
        name,
        color,
        glyph,
        hostname: host.to_owned(),
    }
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(tag = "command", rename_all = "lowercase")]
pub enum DaemonCommand {
    Splash,
    Attention {
        message: String,
        title: Option<String>,
        duration: Option<f64>,
        color: Option<String>,
    },
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum AttentionRole {
    Frame,
    Card,
}

/// One attention window after the monitor set changes.
/// `window` is an index into the windows still showing, or `None` to open one.
/// Indexes that do not appear are no longer on a connected monitor.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct AttentionPlacement {
    pub window: Option<usize>,
    pub role: AttentionRole,
    pub monitor: usize,
}

/// Match a showing attention request to `monitors`.
///
/// Callers apply this to the windows already on screen. Missing indexes must
/// be closed. An empty plan means no monitor is left. This does not start a
/// new request, so the original deadline stays in force.
pub fn plan_attention_monitors<M: PartialEq>(
    windows: &[(M, AttentionRole)],
    monitors: &[M],
) -> Vec<AttentionPlacement> {
    if monitors.is_empty() {
        return Vec::new();
    }

    let mut used = vec![false; windows.len()];
    let mut plan = Vec::with_capacity(monitors.len() + 1);
    for (monitor_index, monitor) in monitors.iter().enumerate() {
        let window = windows
            .iter()
            .enumerate()
            .find(|(index, window)| {
                window.1 == AttentionRole::Frame && !used[*index] && &window.0 == monitor
            })
            .map(|(index, _)| {
                used[index] = true;
                index
            });
        plan.push(AttentionPlacement {
            window,
            role: AttentionRole::Frame,
            monitor: monitor_index,
        });
    }

    let live_card = windows.iter().enumerate().find(|(_, window)| {
        window.1 == AttentionRole::Card && monitors.iter().any(|candidate| &window.0 == candidate)
    });
    let card = if let Some((index, window)) = live_card {
        AttentionPlacement {
            window: Some(index),
            role: AttentionRole::Card,
            monitor: monitors
                .iter()
                .position(|candidate| &window.0 == candidate)
                .unwrap_or(0),
        }
    } else if let Some(index) = windows
        .iter()
        .position(|window| window.1 == AttentionRole::Card)
    {
        AttentionPlacement {
            window: Some(index),
            role: AttentionRole::Card,
            monitor: 0,
        }
    } else {
        AttentionPlacement {
            window: None,
            role: AttentionRole::Card,
            monitor: 0,
        }
    };
    plan.push(card);
    plan
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum AttentionChange {
    Keep(usize),
    Replace {
        window: usize,
        role: AttentionRole,
        monitor: usize,
    },
    Open {
        role: AttentionRole,
        monitor: usize,
    },
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct AttentionUpdate {
    pub changes: Vec<AttentionChange>,
    pub close: Vec<usize>,
    /// True when a window was opened or replaced. Kept windows are not presented.
    pub present: bool,
}

/// `Leave` is not an empty update. An inactive request must stay as it is,
/// even when the monitor list would otherwise open new windows.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum AttentionSync {
    Leave,
    Update(AttentionUpdate),
}

pub fn apply_attention_monitors<M: PartialEq>(
    active: bool,
    windows: &[(M, AttentionRole)],
    monitors: &[M],
) -> AttentionSync {
    if !active {
        return AttentionSync::Leave;
    }
    let plan = plan_attention_monitors(windows, monitors);
    let mut used = vec![false; windows.len()];
    let mut changes = Vec::with_capacity(plan.len());
    let mut present = false;
    for placement in plan {
        if monitors.get(placement.monitor).is_none() {
            continue;
        }
        match placement.window {
            Some(index)
                if windows
                    .get(index)
                    .is_some_and(|window| window.0 == monitors[placement.monitor]) =>
            {
                used[index] = true;
                changes.push(AttentionChange::Keep(index));
            }
            Some(index) if windows.get(index).is_some() => {
                used[index] = true;
                present = true;
                changes.push(AttentionChange::Replace {
                    window: index,
                    role: placement.role,
                    monitor: placement.monitor,
                });
            }
            _ => {
                present = true;
                changes.push(AttentionChange::Open {
                    role: placement.role,
                    monitor: placement.monitor,
                });
            }
        }
    }
    let close = (0..windows.len()).filter(|index| !used[*index]).collect();
    AttentionSync::Update(AttentionUpdate {
        changes,
        close,
        present,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn color_parity_vectors() {
        let vectors = [
            ("megaclaw", 0),
            ("clawmac", 5),
            ("studio-1", 1),
            ("win-fleet-07", 6),
            ("ubuntu", 2),
            ("desktop-3xk9", 5),
            ("peters-mac-studio-1", 7),
        ];
        for (host, expected) in vectors {
            assert_eq!(palette_index(host), expected, "{host}");
        }
    }

    #[test]
    fn hostname_shortening_matches_macos() {
        assert_eq!(short_hostname(" Megaclaw.local \n"), "megaclaw");
        assert_eq!(short_hostname("CLAWMAC.fritz.box"), "clawmac");
        assert_eq!(short_hostname("ubuntu"), "ubuntu");
        assert_eq!(short_hostname(""), "");
    }

    #[test]
    fn fleet_parses_and_normalizes_keys() {
        let fleet = parse_fleet(
            r##"{"MEGACLAW.local":{"name":"MEGACLAW","color":"#1D9E75","glyph":"🦞"}}"##.as_bytes(),
        )
        .unwrap();
        assert_eq!(fleet["megaclaw"].name.as_deref(), Some("MEGACLAW"));
    }

    #[test]
    fn malformed_fleet_is_an_error() {
        assert!(parse_fleet(br#"{"megaclaw": "#).is_err());
        assert!(parse_fleet(br#"[]"#).is_err());
    }

    #[test]
    fn fleet_unknown_fields_are_ignored() {
        let fleet = parse_fleet(br#"{"ubuntu":{"name":"Ubuntu","site":"lab"}}"#).unwrap();
        assert_eq!(fleet["ubuntu"].name.as_deref(), Some("Ubuntu"));
    }

    #[test]
    fn hex_normalization() {
        assert_eq!(normalize_hex(" #3fA \n").as_deref(), Some("#33FFAA"));
        assert_eq!(normalize_hex("33ffaa").as_deref(), Some("#33FFAA"));
        assert_eq!(normalize_hex("#12345"), None);
        assert_eq!(normalize_hex("#xyz"), None);
        assert_eq!(normalize_hex(""), None);
    }

    #[test]
    fn luminance_text_decision_matches_macos() {
        assert!(!prefers_dark_text("#E24B30"));
        assert!(prefers_dark_text("#EF9F27"));
        assert!(prefers_dark_text("#8BC34A"));
        assert!(!prefers_dark_text("#1D9E75"));
        assert!(!prefers_dark_text("#378ADD"));
        assert!(prefers_dark_text("#FFFFFF"));
        assert!(!prefers_dark_text("#000000"));
    }

    #[test]
    fn settings_default_to_square_frame_corners() {
        let settings: Settings = serde_json::from_str("{}").unwrap();

        assert!(!settings.frame_round_top_left);
        assert!(!settings.frame_round_top_right);
        assert!(!settings.frame_round_bottom_left);
        assert!(!settings.frame_round_bottom_right);
        assert_eq!(settings.tag_horizontal_offset, 0.0);
        assert_eq!(settings.tag_vertical_offset, 0.0);
    }

    #[test]
    fn tag_offsets_deserialize_from_settings() {
        let settings: Settings =
            serde_json::from_str(r#"{"tagHorizontalOffset":120,"tagVerticalOffset":48}"#).unwrap();

        assert_eq!(settings.tag_horizontal_offset, 120.0);
        assert_eq!(settings.tag_vertical_offset, 48.0);
    }

    #[test]
    fn shared_tag_placement_vectors() {
        #[derive(Deserialize)]
        #[serde(rename_all = "camelCase")]
        struct Vector {
            name: String,
            position: TagPosition,
            width: f64,
            height: f64,
            tag_width: f64,
            tag_height: f64,
            inset: f64,
            horizontal_offset: f64,
            vertical_offset: f64,
            x: f64,
            y: f64,
        }
        let vectors: Vec<Vector> =
            serde_json::from_str(include_str!("../../../Tests/Fixtures/tag-placement.json"))
                .unwrap();
        for vector in vectors {
            assert_eq!(
                vector.position.origin(
                    vector.width,
                    vector.height,
                    vector.tag_width,
                    vector.tag_height,
                    vector.inset,
                    vector.horizontal_offset,
                    vector.vertical_offset
                ),
                (vector.x, vector.y),
                "{}",
                vector.name
            );
        }
    }

    #[test]
    fn tag_positions_and_signed_offsets_round_trip() {
        for position in [
            "topLeft",
            "topCenter",
            "topRight",
            "leftCenter",
            "rightCenter",
            "bottomLeft",
            "bottomCenter",
            "bottomRight",
        ] {
            let json = format!(
                r#"{{"tagCorner":"{position}","tagHorizontalOffset":1200,"tagVerticalOffset":-600}}"#
            );
            let settings: Settings = serde_json::from_str(&json).unwrap();
            assert_eq!(settings.tag_horizontal_offset, 1200.0);
            assert_eq!(settings.tag_vertical_offset, -600.0);
            let round_trip: Settings =
                serde_json::from_str(&serde_json::to_string(&settings).unwrap()).unwrap();
            assert_eq!(settings, round_trip);
            assert_eq!(settings.watermark_corner, Corner::BottomRight);
        }
    }

    #[test]
    fn non_finite_tag_offsets_are_neutral() {
        assert_eq!(
            TagPosition::RightCenter.origin(
                1000.0,
                700.0,
                100.0,
                30.0,
                20.0,
                f64::NAN,
                f64::INFINITY
            ),
            (880.0, 335.0)
        );
    }

    #[test]
    fn fleet_identity_precedes_local_settings() {
        let settings = Settings {
            name: Some("Local".into()),
            color: Some("#fff".into()),
            glyph: Some("L".into()),
            ..Settings::default()
        };
        let fleet = FleetEntry {
            name: Some("Fleet".into()),
            color: Some("#123456".into()),
            glyph: Some("F".into()),
        };
        let identity = resolve_identity("Ubuntu.local", &settings, Some(&fleet));
        assert_eq!(identity.name, "Fleet");
        assert_eq!(identity.color, "#123456");
        assert_eq!(identity.glyph, "F");
    }

    #[test]
    fn attention_plan_keeps_windows_when_the_monitor_set_is_unchanged() {
        let windows = [
            ("a", AttentionRole::Frame),
            ("b", AttentionRole::Frame),
            ("a", AttentionRole::Card),
        ];
        assert_eq!(
            plan_attention_monitors(&windows, &["a", "b"]),
            vec![
                AttentionPlacement {
                    window: Some(0),
                    role: AttentionRole::Frame,
                    monitor: 0,
                },
                AttentionPlacement {
                    window: Some(1),
                    role: AttentionRole::Frame,
                    monitor: 1,
                },
                AttentionPlacement {
                    window: Some(2),
                    role: AttentionRole::Card,
                    monitor: 0,
                },
            ]
        );
    }

    #[test]
    fn attention_plan_matches_monitors_by_identity_when_order_changes() {
        let windows = [
            ("a", AttentionRole::Frame),
            ("b", AttentionRole::Frame),
            ("a", AttentionRole::Card),
        ];
        assert_eq!(
            plan_attention_monitors(&windows, &["b", "a"]),
            vec![
                AttentionPlacement {
                    window: Some(1),
                    role: AttentionRole::Frame,
                    monitor: 0,
                },
                AttentionPlacement {
                    window: Some(0),
                    role: AttentionRole::Frame,
                    monitor: 1,
                },
                AttentionPlacement {
                    window: Some(2),
                    role: AttentionRole::Card,
                    monitor: 1,
                },
            ]
        );
    }

    #[test]
    fn attention_plan_drops_a_removed_monitor_frame_and_keeps_the_card() {
        let windows = [
            ("a", AttentionRole::Frame),
            ("b", AttentionRole::Frame),
            ("a", AttentionRole::Card),
        ];
        assert_eq!(
            plan_attention_monitors(&windows, &["a"]),
            vec![
                AttentionPlacement {
                    window: Some(0),
                    role: AttentionRole::Frame,
                    monitor: 0,
                },
                AttentionPlacement {
                    window: Some(2),
                    role: AttentionRole::Card,
                    monitor: 0,
                },
            ]
        );
    }

    #[test]
    fn attention_plan_opens_a_frame_for_a_new_monitor() {
        let windows = [("a", AttentionRole::Frame), ("a", AttentionRole::Card)];
        assert_eq!(
            plan_attention_monitors(&windows, &["a", "b"]),
            vec![
                AttentionPlacement {
                    window: Some(0),
                    role: AttentionRole::Frame,
                    monitor: 0,
                },
                AttentionPlacement {
                    window: None,
                    role: AttentionRole::Frame,
                    monitor: 1,
                },
                AttentionPlacement {
                    window: Some(1),
                    role: AttentionRole::Card,
                    monitor: 0,
                },
            ]
        );
    }

    #[test]
    fn attention_plan_moves_the_card_when_its_monitor_is_gone() {
        let windows = [
            ("gone", AttentionRole::Frame),
            ("stays", AttentionRole::Frame),
            ("gone", AttentionRole::Card),
        ];
        assert_eq!(
            plan_attention_monitors(&windows, &["added", "stays"]),
            vec![
                AttentionPlacement {
                    window: None,
                    role: AttentionRole::Frame,
                    monitor: 0,
                },
                AttentionPlacement {
                    window: Some(1),
                    role: AttentionRole::Frame,
                    monitor: 1,
                },
                AttentionPlacement {
                    window: Some(2),
                    role: AttentionRole::Card,
                    monitor: 0,
                },
            ]
        );
    }

    #[test]
    fn attention_plan_closes_everything_when_no_monitor_remains() {
        let windows = [("a", AttentionRole::Frame), ("a", AttentionRole::Card)];
        assert!(plan_attention_monitors(&windows, &[] as &[&str]).is_empty());
    }

    #[test]
    fn attention_plan_reopens_when_the_request_outlived_every_monitor() {
        let plan = plan_attention_monitors(&[] as &[(&str, AttentionRole)], &["new"]);
        assert_eq!(
            plan,
            vec![
                AttentionPlacement {
                    window: None,
                    role: AttentionRole::Frame,
                    monitor: 0,
                },
                AttentionPlacement {
                    window: None,
                    role: AttentionRole::Card,
                    monitor: 0,
                },
            ]
        );
    }

    #[test]
    fn attention_plan_accepts_non_copy_monitor_ids() {
        let windows = [
            ("a".to_owned(), AttentionRole::Frame),
            ("a".to_owned(), AttentionRole::Card),
        ];
        let monitors = ["a".to_owned()];
        let plan = plan_attention_monitors(&windows, &monitors);
        assert_eq!(plan[0].window, Some(0));
        assert_eq!(plan[0].role, AttentionRole::Frame);
        assert_eq!(plan[1].window, Some(1));
        assert_eq!(plan[1].monitor, 0);
    }

    #[test]
    fn attention_plan_keeps_the_card_when_a_monitor_is_inserted_before_it() {
        let windows = [("a", AttentionRole::Frame), ("a", AttentionRole::Card)];
        assert_eq!(
            plan_attention_monitors(&windows, &["b", "a"]),
            vec![
                AttentionPlacement {
                    window: None,
                    role: AttentionRole::Frame,
                    monitor: 0,
                },
                AttentionPlacement {
                    window: Some(0),
                    role: AttentionRole::Frame,
                    monitor: 1,
                },
                AttentionPlacement {
                    window: Some(1),
                    role: AttentionRole::Card,
                    monitor: 1,
                },
            ]
        );
    }

    #[test]
    fn attention_plan_replaces_a_monitor_set_that_shares_no_ids() {
        let windows = [("old", AttentionRole::Frame), ("old", AttentionRole::Card)];
        assert_eq!(
            plan_attention_monitors(&windows, &["n1", "n2"]),
            vec![
                AttentionPlacement {
                    window: None,
                    role: AttentionRole::Frame,
                    monitor: 0,
                },
                AttentionPlacement {
                    window: None,
                    role: AttentionRole::Frame,
                    monitor: 1,
                },
                AttentionPlacement {
                    window: Some(1),
                    role: AttentionRole::Card,
                    monitor: 0,
                },
            ]
        );
    }

    #[test]
    fn attention_plan_reopens_a_frame_and_card_on_every_new_monitor() {
        assert_eq!(
            plan_attention_monitors(&[] as &[(&str, AttentionRole)], &["n1", "n2"]),
            vec![
                AttentionPlacement {
                    window: None,
                    role: AttentionRole::Frame,
                    monitor: 0,
                },
                AttentionPlacement {
                    window: None,
                    role: AttentionRole::Frame,
                    monitor: 1,
                },
                AttentionPlacement {
                    window: None,
                    role: AttentionRole::Card,
                    monitor: 0,
                },
            ]
        );
    }

    #[test]
    fn attention_plan_finds_a_frame_that_is_not_listed_first() {
        let windows = [("a", AttentionRole::Card), ("a", AttentionRole::Frame)];
        assert_eq!(
            plan_attention_monitors(&windows, &["a"]),
            vec![
                AttentionPlacement {
                    window: Some(1),
                    role: AttentionRole::Frame,
                    monitor: 0,
                },
                AttentionPlacement {
                    window: Some(0),
                    role: AttentionRole::Card,
                    monitor: 0,
                },
            ]
        );
    }

    #[test]
    fn attention_plan_opens_a_card_when_only_a_frame_is_showing() {
        let windows = [("a", AttentionRole::Frame)];
        assert_eq!(
            plan_attention_monitors(&windows, &["a"]),
            vec![
                AttentionPlacement {
                    window: Some(0),
                    role: AttentionRole::Frame,
                    monitor: 0,
                },
                AttentionPlacement {
                    window: None,
                    role: AttentionRole::Card,
                    monitor: 0,
                },
            ]
        );
    }

    #[test]
    fn attention_apply_leaves_an_inactive_request_alone() {
        assert_eq!(
            apply_attention_monitors(false, &[] as &[(&str, AttentionRole)], &["a", "b"]),
            AttentionSync::Leave
        );
        assert_eq!(
            apply_attention_monitors(
                false,
                &[("a", AttentionRole::Frame), ("a", AttentionRole::Card),],
                &["b"],
            ),
            AttentionSync::Leave
        );
    }

    #[test]
    fn attention_can_resume_from_no_outputs_only_until_dismissal_or_timeout() {
        let windows = [("a", AttentionRole::Frame), ("a", AttentionRole::Card)];
        let AttentionSync::Update(disconnected) = apply_attention_monitors(true, &windows, &[])
        else {
            panic!("an active alert must release disconnected windows");
        };
        assert!(disconnected.changes.is_empty());
        assert_eq!(disconnected.close, [0, 1]);

        let AttentionSync::Update(restored) = apply_attention_monitors(true, &[], &["b"]) else {
            panic!("an active alert must return on reconnect");
        };
        assert_eq!(
            restored.changes,
            [
                AttentionChange::Open {
                    role: AttentionRole::Frame,
                    monitor: 0
                },
                AttentionChange::Open {
                    role: AttentionRole::Card,
                    monitor: 0
                },
            ]
        );
        assert_eq!(
            apply_attention_monitors(false, &[], &["b"]),
            AttentionSync::Leave
        );
    }

    #[test]
    fn attention_apply_keeps_every_window_without_presenting() {
        let windows = [
            ("a", AttentionRole::Frame),
            ("b", AttentionRole::Frame),
            ("a", AttentionRole::Card),
        ];
        assert_eq!(
            apply_attention_monitors(true, &windows, &["a", "b"]),
            AttentionSync::Update(AttentionUpdate {
                changes: vec![
                    AttentionChange::Keep(0),
                    AttentionChange::Keep(1),
                    AttentionChange::Keep(2),
                ],
                close: vec![],
                present: false,
            })
        );
    }

    #[test]
    fn attention_apply_replaces_a_card_whose_monitor_is_gone() {
        let windows = [
            ("gone", AttentionRole::Frame),
            ("stays", AttentionRole::Frame),
            ("gone", AttentionRole::Card),
        ];
        assert_eq!(
            apply_attention_monitors(true, &windows, &["added", "stays"]),
            AttentionSync::Update(AttentionUpdate {
                changes: vec![
                    AttentionChange::Open {
                        role: AttentionRole::Frame,
                        monitor: 0,
                    },
                    AttentionChange::Keep(1),
                    AttentionChange::Replace {
                        window: 2,
                        role: AttentionRole::Card,
                        monitor: 0,
                    },
                ],
                close: vec![0],
                present: true,
            })
        );
    }
}
