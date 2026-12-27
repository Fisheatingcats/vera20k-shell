# Android shell

The stand-alone VERA20K APK and Google Play bundle (`org.vera20k`). The engine's
[Android notes](https://github.com/YuriPlanet/vera20k/blob/main/docs/en/android.md)
describe how the port works; this file covers building and releasing the app.
See [Google Play preparation](play/README.md) for the unsigned bundle,
store listing drafts, signing decisions and device checks.

## Layout

| Path | What it is |
|---|---|
| `vera-activity/` | The Kotlin runtime as a library module (`com.android.library`, namespace `org.vera20k`): `VeraActivity`, the touch HUD, the helpers and their JVM tests, the resources, the manifest entries with `android:process="${veraGameProcess}"`, and `src/main/jniLibs/`, where the engine's shared native library lands (generated, git-ignored). It also packages the engine's `data/Maps` and `data/Terrain`. |
| `app/` | The installable application over `:vera-activity`: `applicationId` `org.vera20k`, the version, the launcher-icon activity aliases, signing, the ABI list, and `src/release/assets/NOTICE-Android`. |
| `scripts/build-native.sh` | Builds `libvera20k_android.so` with cargo-ndk in the engine checkout, into `vera-activity/src/main/jniLibs`. |
| `release/` | The release signer and verifier (`apk.py`, the official certificate's SHA-256 in `certificate.sha256`), the Play bundle check (`check_play.py`), their tests, the cargo-about notices configuration, and the APK's README template. |
| `play/` | Google Play preparation and the English store listing drafts. |
| `tools/` | Launcher-icon generator and on-device regression scripts. |

The engine checkout is found the same way everywhere: `-PveraEngineDir` (Gradle
only), else `VERA_ENGINE_DIR` (an absolute path), else `vera20k/` beside this
repository. Gradle
reads the version from its `Cargo.toml` and the bundled map and terrain from its
`data/`.

## Building

The game, launcher commands and HD map preview service all load
`libvera20k_android.so`. The service keeps its own `:mappic` process. The
build script and Gradle select the separate helper only for older engine
tags without `android/lib_main/src/map_picture.rs`. The package check
verifies the preview JNI export and rejects a redundant helper library.

Prerequisites: `platforms;android-36`, `build-tools;36.1.0`,
`ndk;28.2.13676358`, `cargo-ndk`, the `aarch64-linux-android` Rust target, and a
JDK 17+ that `JAVA_HOME` and `PATH` agree on. The Gradle wrapper is committed.

```bash
export VERA_ENGINE_DIR=/absolute/path/to/vera20k   # if it is not ../vera20k
export ANDROID_NDK_HOME=$ANDROID_HOME/ndk/28.2.13676358

# 0. Once per checkout: AGP's debug keystore lives in the checkout
#    (android/.android/ is git-ignored).
mkdir -p android/.android
keytool -genkeypair -keystore android/.android/debug.keystore \
  -storepass android -alias androiddebugkey -keypass android \
  -keyalg RSA -keysize 2048 -validity 10000 \
  -dname "CN=Android Debug,O=Android,C=US"

# 1. The engine's shared library. shipping is the release recipe (symbols
#    stripped, dev overlays off); use --profile fast for iteration.
android/scripts/build-native.sh --profile shipping

# 2. Package.
./android/gradlew -p android :app:assembleDebug
```

Add `--abi x86_64` to step 1 for the emulator (install `x86_64-linux-android`
first). Remove `android/app/build/outputs/apk` and
`android/app/build/intermediates/merged_native_libs` when a rebuild must
repackage a native library: Gradle otherwise keeps the previous `.so`.

For a test build without a local toolchain, run **Android ARM64 APK** in
GitHub Actions (optionally with an engine branch, tag or commit) and download
`vera20k-android-arm64-debug.apk` from the run. Each run uses a fresh debug
signing key, so switching between these builds means uninstalling the previous
copy, which removes its app data, including imported game files.

## Releasing

The engine's Release workflow builds only the desktop installers. After it has
published a build, release the APK for that tag from here:

```bash
gh workflow run android-release.yml -R YuriPlanet/vera20k-shell -f engine_ref=v0.4.8
```

`engine_ref` must be the tag of a published engine release (`vX.Y.Z`, or a dev
build's `vX.Y.Z-YYYYMMDD-HHMMSS`) whose commit is on the engine's `main`;
anything else stops before a build, so the official key only signs reviewed
engine code. `android-release.yml` then writes the Rust crates' license
notices, builds an unsigned release APK against the tag's exact commit
(`android-apk.yml`), signs it in the `android-signing` environment, attests its
build provenance and creates release `android-v<version>-<stamp>` of this
repository. A dev build's tag gives a published pre-release, and supplies the
build stamp from which `apk.py` derives the versionCode, so APKs order with the
builds they package. A stable tag gives a **draft**: install it over an older
official build on an ARM64 device (fresh install, game-file import, a match, an
update that keeps imported files and a save), then publish it with
`gh release edit <tag> -R YuriPlanet/vera20k-shell --draft=false --latest`.

Add `-f include_play=true` to also build an unsigned Google Play bundle with the
same version and versionCode. It stays a workflow artifact, `android-play-unsigned`,
and never reaches the release page. The APK is still signed and released as above.

`android-apk.yml` also runs daily against engine `main`, with a license check
of the Android crate's dependencies, so a break shows up before a release.

The `android-signing` environment must allow only `main` and hold two secrets:
`ANDROID_SIGNING_KEYSTORE` (the PKCS#12 keystore, base64, alias `vera20k`) and
`ANDROID_SIGNING_PASSWORD`. `release/certificate.sha256` pins the certificate
the verifier accepts; signing with any other key fails before anything is
published.

## Device checks

With a debug build on a device and `adb` on `PATH`:

- `python android/tools/test_clean_exit.py`: Exit Game ends the process normally (Android 11+).
- `python android/tools/test_jni_refs.py`: JNI local references stay bounded while the main menu animates for two minutes (Android 14).

## Launcher icons

`python android/tools/make_launcher_icons.py` (Pillow) renders the shared VERA
icon from the engine's `src/app/title_bar_logo@2x.png` into `vera-activity/src/main/res`.
The optional retail PNGs from `.github/release/icon.png` go into `src/direct/res`
for debug and direct release APKs only. Play uses the same launcher entries
with the VERA emblem on radar or crimson backgrounds. See
[LEGAL.md](../LEGAL.md) for what may be done with them.
