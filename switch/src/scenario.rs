//! One authored scenario for the host regression and the on-device GPU test.
use std::path::Path;

#[cfg(any(test, feature = "gpu"))]
pub fn prepare(dir: &Path) -> std::io::Result<()> {
    write_interactive_map(dir)?;
    // The engine reads the loose scenario beside spawn.ini. Only the probe
    // profile owns these generated files.
    std::fs::write(
        dir.join("spawn.ini"),
        "[Settings]
Name=Player
Scenario=switch-command.map
PlayerCount=1
Side=0
Color=0
AIPlayers=1
SpecialHouseIsAlly=No
Bases=no
UnitCount=0
ShortGame=no
[HouseHandicaps]
Multi2=1
[HouseCountries]
Multi2=5
[HouseColors]
Multi2=1
",
    )
}

pub fn write_interactive_map(directory: &Path) -> Result<std::path::PathBuf, std::io::Error> {
    std::fs::create_dir_all(directory)?;
    let source = include_str!(env!("VERA_SWITCH_PROBE_MAP"));
    let mut section = None;
    let mut map = String::with_capacity(source.len());
    for line in source.lines() {
        if line.starts_with('[') {
            if section == Some("units") {
                // Land south of the harbor, clear of the building footprints.
                // An ordinary HTNK exercises independent hull, turret and barrel.
                // The local AMCV is the authored source of the local base; the
                // native reader admits it and `DeployMcv` converts it into a
                // Construction Yard.
                map.push_str("4=<human player>,AMCV,256,40,40,64,Guard,None,0,-1,0,-1,1,1\n");
                map.push_str("5=<human player>,HTNK,256,40,43,64,Guard,None,0,-1,0,-1,1,1\n");
            }
            section = line.eq_ignore_ascii_case("[Units]").then_some("units");
            section = section.or_else(|| {
                line.eq_ignore_ascii_case("[Structures]")
                    .then_some("structures")
            });
        }
        // The loader resolves the generated human House's scenario name,
        // "<human player>". "Player" is its internal key, not its map name.
        // Keep the authored Structures with the generated Computer House:
        // nonzero-game-mode loading intentionally skips current-House
        // buildings, and an empty AI House would reach the multiplayer defeat
        // gate during the command regression.
        if section == Some("units") {
            map.push_str(&line.replacen("=Computer,", "=<human player>,", 1));
        } else {
            map.push_str(line);
        }
        map.push('\n');
    }
    let path = directory.join("switch-command.map");
    std::fs::write(&path, map)?;
    Ok(path)
}

#[test]
fn gpu_scenario_opens_as_an_offline_skirmish() {
    use vera20k_app_services::app::frontend::cncnet_spawn::{SpawnGame, SpawnRequest};
    let root = std::env::temp_dir().join(format!("vera20k-gpu-{}", std::process::id()));
    std::fs::create_dir(&root).unwrap();
    prepare(&root).unwrap();
    let request = SpawnRequest::read(&root.join("spawn.ini")).expect("GPU launch file");
    let SpawnGame::Skirmish(session) = request.game else {
        panic!("expected offline skirmish")
    };
    let map = session.selected_map_file.expect("loose probe scenario");
    assert_eq!(
        Path::new(&map).canonicalize().unwrap(),
        root.join("switch-command.map").canonicalize().unwrap()
    );
    assert_eq!(session.opponents.len(), 1);
    std::fs::remove_dir_all(root).unwrap();
}
