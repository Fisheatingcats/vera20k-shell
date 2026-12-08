# VERA20K shells

Platform shells for the [VERA20K engine](https://github.com/YuriPlanet/vera20k):
everything a platform needs around the engine to become an installable app.

VERA20K 引擎的各平台壳程序：把引擎做成可安装应用所需的平台工程、平台语言运行时、
素材、打包、签名与发布。引擎仓库只提供 Rust 运行时与平台入口。

## What lives where

| | Engine ([YuriPlanet/vera20k](https://github.com/YuriPlanet/vera20k)) | Shell (this repository) |
|---|---|---|
| Code | The game, and each platform's Rust entry point and the native half of its bridge (Android: `android/lib_main`, `android/lib_mappic`, `src/util/android_*`) | The platform project (Gradle, Xcode, …) and the platform-language half of the bridge the engine's native code calls (Kotlin, Swift, ArkTS, …) |
| Output | Native libraries | Apps: APK, IPA, HAP, … |
| Assets | Game data the app bundles (`data/`) | Launcher icons, splash art, store metadata |
| Release | Desktop installers (Windows, macOS, Linux x64 and ARM64) | Each platform's app, built against an engine tag, signed and published here |

A shell builds against an engine checkout and never copies engine code. Other
shells, such as the VERA20K launcher's Android app, keep their own platform
runtime and depend on the engine, not on this repository.

### The bridge is a contract between two repositories

On Android the engine's `libvera20k_android.so` exports JNI methods bound to
class names (`Java_org_vera20k_VeraActivity_*`, `MapPictureService`,
`VeraHeadless`) and calls back into named Kotlin methods (`startFolderPicker`,
`installTouchHud`, `applyAppIcon`, …). Package, class and method names and
signatures must match on both sides. A change to the bridge lands in the
engine first, then here; CI builds against engine `main` unless told otherwise.
Comments in the platform code that name paths such as `android/lib_main/…`,
`src/…` or `docs/…` mean the engine repository.

## Platforms

| Platform | Folder | Status |
|---|---|---|
| Android (ARM64) | [`android/`](android/README.md) | Moved from the engine with its history |
| iOS | — | Planned |
| HarmonyOS | — | Planned |
| Linux on ARM handhelds and boards | — | Planned (the engine's Release already ships a desktop Linux ARM64 AppImage) |
| Nintendo Switch | — | Planned. Homebrew code (devkitPro, libnx) can live here; nothing from Nintendo's NDA SDK may, since this repository is public |

## Building

Clone the engine beside this repository (`../vera20k`) or point
`VERA_ENGINE_DIR` at a checkout, then follow the platform's README.

## License

GPLv3 ([LICENSE](LICENSE)), with VERA20K's branding artwork excepted; see
[LEGAL.md](LEGAL.md).
