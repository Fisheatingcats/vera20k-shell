//! Locate the engine's existing diagnostic fixture without copying its sources.
use std::path::PathBuf;

fn main() {
    println!("cargo:rerun-if-env-changed=VERA_ENGINE_DIR");
    println!("cargo:rustc-check-cfg=cfg(getrandom_backend, values(\"custom\"))");
    let engine = std::env::var_os("VERA_ENGINE_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../vera20k"));
    let map = engine.join("tools/map_observation/examples/ai_dred_bombard.map");
    println!("cargo:rerun-if-changed={}", map.display());
    println!("cargo:rustc-env=VERA_SWITCH_PROBE_MAP={}", map.display());
}
