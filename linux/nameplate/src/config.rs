use crate::Event;
use gtk::gio;
use gtk::prelude::*;
use nameplate_core::{Fleet, FleetEntry, Identity, Settings};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::mpsc;

#[derive(Clone, Debug, PartialEq)]
pub struct LoadedConfig {
    pub settings: Settings,
    pub identity: Identity,
}

pub fn config_dir() -> PathBuf {
    std::env::var_os("XDG_CONFIG_HOME")
        .map(PathBuf::from)
        .or_else(|| std::env::var_os("HOME").map(|home| PathBuf::from(home).join(".config")))
        .unwrap_or_else(|| PathBuf::from(".config"))
        .join("nameplate")
}

pub fn load() -> LoadedConfig {
    load_keeping(None)
}

pub fn load_keeping(previous: Option<&Settings>) -> LoadedConfig {
    let directory = config_dir();
    let settings = read_settings(&directory.join("settings.json"), previous);
    let host = nameplate_core::current_hostname();
    let fleet: Option<Fleet> = fs::read(directory.join("fleet.json"))
        .ok()
        .and_then(|data| match nameplate_core::parse_fleet(&data) {
            Ok(fleet) => Some(fleet),
            Err(error) => {
                eprintln!("nameplate: malformed fleet.json: {error}");
                None
            }
        });
    let fleet_entry: Option<&FleetEntry> = fleet
        .as_ref()
        .and_then(|entries| entries.get(&nameplate_core::short_hostname(&host)));
    let identity = nameplate_core::resolve_identity(&host, &settings, fleet_entry);
    LoadedConfig { settings, identity }
}

fn read_settings(path: &Path, previous: Option<&Settings>) -> Settings {
    match fs::read(path) {
        Ok(bytes) => match serde_json::from_slice(&bytes) {
            Ok(settings) => settings,
            Err(error) => {
                eprintln!("nameplate: malformed settings.json: {error}");
                previous.cloned().unwrap_or_default()
            }
        },
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Settings::default(),
        Err(error) => {
            eprintln!("nameplate: cannot read settings.json: {error}");
            previous.cloned().unwrap_or_default()
        }
    }
}

pub fn watch_config(sender: mpsc::Sender<Event>) -> Result<gio::FileMonitor, gtk::glib::Error> {
    let directory = config_dir();
    if let Err(error) = fs::create_dir_all(&directory) {
        eprintln!("nameplate: cannot create {}: {error}", directory.display());
    }
    let monitor = gio::File::for_path(directory)
        .monitor_directory(gio::FileMonitorFlags::WATCH_MOVES, gio::Cancellable::NONE)?;
    monitor.connect_changed(move |_, file, other, _| {
        let relevant = |file: &gio::File| {
            file.basename()
                .and_then(|name| name.to_str().map(str::to_owned))
                .is_some_and(|name| name == "fleet.json" || name == "settings.json")
        };
        if relevant(file) || other.is_some_and(relevant) {
            let _ = sender.send(Event::Reload);
        }
    });
    Ok(monitor)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn real_file_reload_keeps_failed_reads_and_resets_deleted_files() {
        use std::os::unix::fs::DirBuilderExt;
        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let dir =
            std::env::temp_dir().join(format!("nameplate-settings-{}-{nonce}", std::process::id()));
        fs::DirBuilder::new().mode(0o700).create(&dir).unwrap();
        let path = dir.join("settings.json");
        let previous = Settings {
            name: Some("Kept".into()),
            tag_enabled: false,
            ..Settings::default()
        };
        fs::write(&path, "{").unwrap();
        assert_eq!(read_settings(&path, Some(&previous)), previous);
        assert_eq!(read_settings(&dir, Some(&previous)), previous);
        fs::write(&path, r#"{"name":"New"}"#).unwrap();
        assert_eq!(
            read_settings(&path, Some(&previous)).name.as_deref(),
            Some("New")
        );
        fs::remove_file(&path).unwrap();
        assert_eq!(read_settings(&path, Some(&previous)), Settings::default());
        fs::remove_dir(&dir).unwrap();
    }
}
