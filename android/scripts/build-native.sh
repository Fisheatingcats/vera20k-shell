#!/usr/bin/env bash
# Build the game and HD preview entry points into libvera20k_android.so.
# Cargo runs in the engine checkout. Only the output lands in jniLibs.
#
#   android/scripts/build-native.sh [--profile shipping|fast|dev] [--abi arm64-v8a|x86_64]...
#
# Env: VERA_ENGINE_DIR  engine checkout, an absolute path (default: vera20k/ beside this repository)
#      CARGO_TARGET_DIR Cargo's output, as usual (keep it off a small disk)
#
# shipping (the default) is the release recipe: symbols stripped and the
# engine's dev overlays off. fast and dev keep the overlays, for iteration.
set -euo pipefail

android=$(cd "$(dirname "$0")/.." && pwd)
engine=${VERA_ENGINE_DIR:-$android/../../vera20k}
[[ -f $engine/android/lib_main/Cargo.toml ]] \
  || { echo "$engine is not a vera20k engine checkout: set VERA_ENGINE_DIR" >&2; exit 1; }
engine=$(cd "$engine" && pwd)

profile=shipping
abis=()
while (($#)); do
  case $1 in
    --profile) profile=$2; shift 2 ;;
    --abi) abis+=("$2"); shift 2 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done
((${#abis[@]})) || abis=(arm64-v8a)
targets=()
for abi in "${abis[@]}"; do targets+=(-t "$abi"); done

features=()
if [[ $profile == shipping ]]; then
  # An unstripped Rust .so is commonly 100 MB+.
  export CARGO_PROFILE_SHIPPING_STRIP=symbols
  # Fat LTO of the whole game no longer fits a 16 GiB hosted runner: the link
  # runs out of memory and the runner shuts down. The desktop release links its
  # ARM64 Linux build the same way.
  export CARGO_PROFILE_SHIPPING_LTO=thin
  features=(--no-default-features)
fi

out=$android/vera-activity/src/main/jniLibs
cd "$engine"
# --platform 26 is required, not cosmetic: cpal's AAudio backend links
# -laaudio, which only exists in the NDK sysroot from API 26.
# ${a[@]+...}: an empty array is "unbound" to bash 3.2's set -u (macOS).
cargo ndk "${targets[@]}" --platform 26 -o "$out" build \
  --locked --profile "$profile" -p vera20k-android ${features[@]+"${features[@]}"}
# Published tags before the shared entry point still need their helper.
# Keep this in sync with vera-activity/build.gradle.kts.
if [[ ! -f android/lib_main/src/map_picture.rs ]]; then
  cargo ndk "${targets[@]}" --platform 26 -o "$out" build \
    --locked --profile "$profile" -p vera20k-mappic
fi
