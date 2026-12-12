# Building the Switch homebrew shell

Clone the [VERA20K engine](https://github.com/YuriPlanet/vera20k) beside this repository. The shell requires the Horizon support in [engine PR #6198](https://github.com/YuriPlanet/vera20k/pull/6198). The lockfiles were checked against engine commit `df7c87098be31ce42daf9d34d51aa28694f515e6`.

Run commands from `vera20k-shell/switch` with Python 3.12+, Git, patch and rustup installed. Set `VERA_ENGINE_DIR` to an absolute path for another checkout of that revision.

## Host regression tests

```sh
python3 build.py --host-test
```

Set `VERA_SWITCH_RETAIL_DIR` to your own installation to include the live unit-selection, movement and production test. No Switch SDK is needed for host tests. Capture standard output in a file for the optional cross-platform state hash comparison.

## Cross-compiling

Install public devkitPro devkitA64, libnx, switch-tools and Switch portlibs for Mesa, libexpat, zstd, zlib and mbedTLS. Set `DEVKITPRO` if installed outside `/opt/devkitpro`. The client needs the localized Switch NVK archive for the final link. Python's pyelftools reads the completed ELF.

```sh
rustup toolchain install nightly-2026-10-04 --profile minimal --component rust-src
python3 -m venv target/venv
. target/venv/bin/activate
python -m pip install pyelftools==0.33
git clone https://github.com/JohnUzoka/bevy-horizon.git target/bevy-horizon
export VERA_SWITCH_UPSTREAM="$PWD/target/bevy-horizon"
git -C "$VERA_SWITCH_UPSTREAM" checkout --detach 3eac779b232ee47cd0eb957676c64386ac7b0f1d
cargo fetch --locked
cache="$(dirname "$(ls "${CARGO_HOME:-$HOME/.cargo}"/registry/cache/index.crates.io-*/wgpu-31.0.1.crate | head -1)")"
python build.py --client --crate-cache "$cache" --check
```

The `cargo fetch` line assumes the sibling layout. With an engine override, first run `python build.py --host-test` and use `cargo fetch --locked --manifest-path target/switch-build/host/Cargo.toml`. A registry mirror may put the six source archives in a different cache directory.

`--prepare-only` checks the dependency graph without compiling. The host and Horizon manifests are staged separately under `target/switch-build/`. The builder verifies the published crate archives against `Cargo.lock`, applies the local patches, and uses `Horizon.lock` with those sources. The target needs a private copy of the pinned Rust compiler and rust-src for the ARM64 libc ABI, device paths and file replacement. The original toolchain and the engine checkout are left unchanged.

Build NVK on Linux with Docker or Podman. Use the disposable checkouts below. The graphics patch must follow the pinned upstream series because it extends the shader cache key added there. The upstream script applies patches in filename order.

```sh
git clone https://github.com/danfromtico/mesa-switch.git target/mesa-switch
mesa="$PWD/target/mesa-switch"
git -C "$mesa" checkout --detach 606441c90e459028a50fca352daebfc20211f890
cp third_party/mesa-switch-graphics-ubo.patch "$VERA_SWITCH_UPSTREAM/patches/mesa-switch/0025-vera-graphics-ubo.patch"
docker build -t bevy-horizon-toolchain:local -f "$VERA_SWITCH_UPSTREAM/Containerfile" "$VERA_SWITCH_UPSTREAM"
(cd "$VERA_SWITCH_UPSTREAM" && scripts/build_nvk.sh "$mesa" && scripts/localize_nvk.sh)
export VERA_SWITCH_NVK_LIB="$VERA_SWITCH_UPSTREAM/nvk/lib"
python build.py --client --crate-cache "$cache"
python verify.py --probe client
```

Only copy the NRO to the SD card. See [the launch guide](README.en.md). No game data is part of the build.

## Diagnostic builds

| Flags | Output under dist/ | Purpose |
| --- | --- | --- |
| `--client` | `vera20k-client.nro` | Interactive engine |
| `--client --profile-sim` | `vera20k-client-profile.nro` | Separate profile with thread, clock and optional FPS service reporting |
| `--gpu` | `vera20k-gpu.nro` | Start an offline skirmish with the production renderer and count Vulkan presents |
| None | `vera20k-core.nro` | Check assets, simulation, threading and EGL without NVK |

Use a separate SD folder for each diagnostic. The profile build uses `switch/vera20k-profile/`, the GPU test uses `switch/vera20k-gpu/` and the core test writes its report in `switch/vera20k/`. The GPU test generates its own scenario and spawn.ini in its profile. Exit the skirmish normally and check `gpu-probe-nro.txt` there. The core test expects A followed by +.

`verify.py --probe client|client-profile|gpu|core` checks the ELF, TLS, NRO assets and metadata. Add `--report PATH` for an actual client log or diagnostic report. With the core report, `--host-log PATH` also compares both state hashes. A successful present proves a frame reached Vulkan. Check the image on the console as well.

The profile build logs ten-second presentation windows even without an external FPS service. Compare the same scene and duration with `python compare_frame_profiles.py before.log after.log`. These measurements include menus and loading.

## Hardware checks before distribution

- Start from Album and check both exits in the guide. Then use application mode, open a skirmish, select and move a unit, check sound and return to the menu.
- Save, exit, relaunch and load the save. Repeat with a different account and with no preselected account. Confirm each folder contains only its own files.
- Test touch, controller, keyboard and mouse. Check both handheld and docked mode.
- Record the engine and shell revisions, toolchain versions, hardware and observed results. Keep retail data and account identifiers private.

[Dependencies and licenses](UPSTREAM.md)

## Native host checks

```sh
python3 -m unittest discover -s tests
mkdir -p target/host-tests
for name in memory perf fps_report storage thread_reap; do
  cc -std=gnu2x -Wall -Wextra -Werror -Itests/include "tests/${name}_test.c" -o "target/host-tests/$name"
done
target/host-tests/memory
target/host-tests/perf
target/host-tests/storage
target/host-tests/thread_reap
for mode in local start retry session-limit stale-magic publish publish-offset; do
  target/host-tests/fps_report "$mode"
done
```
