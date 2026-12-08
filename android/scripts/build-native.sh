#!/usr/bin/env bash
# Build the engine's two Android libraries into vera-activity's jniLibs:
# libvera20k_android.so (the game) and libvera20k_mappic.so (the map-picture
# helper). Cargo runs in the engine checkout; only the output lands here.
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
  features=(--no-default-features)
fi

out=$android/vera-activity/src/main/jniLibs
cd "$engine"
# --platform 26 is required, not cosmetic: cpal's AAudio backend links
# -laaudio, which only exists in the NDK sysroot from API 26.
# ${a[@]+...}: an empty array is "unbound" to bash 3.2's set -u (macOS).
cargo ndk "${targets[@]}" --platform 26 -o "$out" build \
  --locked --profile "$profile" -p vera20k-android ${features[@]+"${features[@]}"}
# The map-picture helper in a run of its own: built beside the game's library
# it would get that library's Wasm engine and fonts.
cargo ndk "${targets[@]}" --platform 26 -o "$out" build \
  --locked --profile "$profile" -p vera20k-mappic
