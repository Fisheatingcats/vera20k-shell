//! Keep homebrew data on the SD card. A title override has no VERA20K save mount.
use std::fs::{self, OpenOptions};
use std::io::{self, Write};
use std::path::{Path, PathBuf};

pub(crate) fn profile(root: &Path, uid: Option<[u64; 2]>) -> PathBuf {
    let name = match uid {
        Some([lo, hi]) if lo != 0 || hi != 0 => format!("{hi:016x}{lo:016x}"),
        _ => "local".to_owned(),
    };
    root.join("profiles").join(name)
}

/// A relative retail path works with libnx device prefixes. The four parents
/// of /switch/vera20k/profiles/<user> lead back to the root of the SD card.
pub(crate) fn prepare(dir: &Path) -> io::Result<()> {
    fs::create_dir_all(dir)?;
    let config = dir.join("config.toml");
    if config.try_exists()? {
        return Ok(());
    }
    let stage = dir.join("config.toml.new");
    let mut file = OpenOptions::new()
        .create(true)
        .truncate(true)
        .write(true)
        .open(&stage)?;
    file.write_all(b"[paths]\nra2_dir = \"../../../../game\"\nsettings_dir = \".\"\n")?;
    file.flush()?;
    drop(file);
    fs::rename(stage, config)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn both_halves_identify_the_account_and_no_selection_has_its_own_profile() {
        let root = Path::new("sdmc:/switch/vera20k");
        let a = profile(root, Some([1, 0]));
        assert_ne!(a, profile(root, Some([1, 1 << 32])));
        assert_ne!(a, profile(root, Some([0, 1])));
        assert_ne!(a, profile(root, None));
        assert_eq!(profile(root, None), profile(root, Some([0, 0])));
    }

    #[test]
    fn first_launch_uses_sd_data_and_preserves_existing_settings() {
        let root = std::env::temp_dir().join(format!("vera20k-profile-{}", std::process::id()));
        fs::create_dir(&root).unwrap();
        let card = fs::canonicalize(&root).unwrap();
        let game = card.join("game");
        fs::create_dir(&game).unwrap();
        let dir = profile(&card.join("switch/vera20k"), None);
        prepare(&dir).unwrap();
        let config = vera20k_core::util::config::GameConfig::load_from(
            &dir,
            &dir.join("vera20k-client.nro"),
        )
        .unwrap();
        assert_eq!(fs::canonicalize(config.paths.settings_dir()).unwrap(), dir);
        assert_eq!(fs::canonicalize(&config.paths.ra2_dir).unwrap(), game);
        fs::write(dir.join("config.toml"), "personal settings").unwrap();
        prepare(&dir).unwrap();
        assert_eq!(
            fs::read_to_string(dir.join("config.toml")).unwrap(),
            "personal settings"
        );
        fs::remove_dir_all(root).unwrap();
    }
}
