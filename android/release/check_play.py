"""Check an unsigned Google Play bundle against its verified direct APK."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET
import zipfile


ANDROID = "{http://schemas.android.com/apk/res/android}"
GAME = "lib/arm64-v8a/libvera20k_android.so"
IMPORT_BRIDGE = "Java_org_vera20k_VeraActivity_nativeSelectImportedGame"


def check_manifest(xml, version, code):
    root = ET.fromstring(xml)
    if (root.get("package"), root.get(ANDROID + "versionName"), root.get(ANDROID + "versionCode")) != (
            "org.vera20k", version, str(code)):
        raise ValueError(f"Expected package org.vera20k version {version} ({code})")
    sdk = root.find("uses-sdk")
    if (sdk is None or sdk.get(ANDROID + "minSdkVersion") != "26"
            or int(sdk.get(ANDROID + "targetSdkVersion", "0")) < 36):
        raise ValueError("Expected minSdk 26 and targetSdk 36 or newer")
    app = root.find("application")
    if app is None or app.get(ANDROID + "debuggable", "false") != "false":
        raise ValueError("Expected a non-debuggable Play application")
    # Android retains component overrides across upgrades. Dropping the
    # alternate alias can leave a player with no launcher entry at all.
    aliases = {}
    for alias in app.findall("activity-alias"):
        if (alias.get(ANDROID + "exported") != "true"
                or alias.get(ANDROID + "targetActivity") != "org.vera20k.VeraActivity"
                or not any(
                    intent.find(f"action[@{ANDROID}name='android.intent.action.MAIN']") is not None
                    and intent.find(f"category[@{ANDROID}name='android.intent.category.LAUNCHER']") is not None
                    for intent in alias.findall("intent-filter")
                )):
            raise ValueError("Both launcher aliases must open the game")
        aliases[alias.get(ANDROID + "name")] = alias.get(ANDROID + "enabled", "true")
    if aliases != {"org.vera20k.LauncherVera": "true", "org.vera20k.LauncherRetail": "false"}:
        raise ValueError("Expected both launcher aliases and the original default")


def check_config(config):
    optimizations = config.get("optimizations", {})
    libs = optimizations.get("uncompressNativeLibraries", {})
    if not libs.get("enabled") or libs.get("alignment") != "PAGE_ALIGNMENT_16K":
        raise ValueError("Play must generate uncompressed, 16 KB aligned native libraries")
    # The player picks the game's language in the game, so every install needs
    # all HUD translations. Bundletool splits languages unless told not to.
    splits = optimizations.get("splitsConfig", {}).get("splitDimension", [])
    if not any(split.get("value") == "LANGUAGE" and split.get("negate") for split in splits):
        raise ValueError("Play must install every language, not only the phone's")


def payload(archive, prefix):
    """Compare uncompressed bytes. AGP puts the baseline profile outside the bundle's assets."""
    files = {}
    for entry in archive.infolist():
        name = entry.filename.removeprefix(prefix)
        if (entry.is_dir() or not entry.filename.startswith(prefix)
                or not name.startswith(("lib/", "assets/"))
                or name in ("assets/dexopt/baseline.prof", "assets/dexopt/baseline.profm")):
            continue
        if name in files:
            raise ValueError(f"Duplicate payload entry: {name}")
        digest = hashlib.sha256()
        with archive.open(entry) as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        files[name] = digest.digest()
    return files


def check_payload(bundle, apk):
    with zipfile.ZipFile(bundle) as play, zipfile.ZipFile(apk) as direct:
        for name in play.namelist():
            if name.startswith("META-INF/") and name.upper().endswith((".SF", ".RSA", ".DSA", ".EC")):
                raise ValueError("Expected an unsigned Play bundle")
            if "/ic_launcher_retail" in name and name.endswith(".png"):
                raise ValueError(f"Retail launcher artwork in Play bundle: {name}")
        # The APK verifier already checks each library's ARM64 ELF header, segment
        # alignment and which one provides the map preview: the game itself, or a
        # separate helper on older engine tags. The bundle must hold the same set.
        # It can compress libraries that its APKs must store.
        actual = payload(play, "base/")
        expected = payload(direct, "")
        if not {GAME, "assets/README.txt"}.issubset(actual):
            raise ValueError("Play bundle is missing the game or release README")
        if actual != expected:
            changed = sorted(k for k in actual.keys() | expected.keys() if actual.get(k) != expected.get(k))
            raise ValueError(f"Play libraries or assets differ from the APK: {', '.join(changed)}")


def check_import_bridge(bundle, nm):
    # Older engines can build and launch but have no JNI entry point to
    # select the imported game in VERA.INI. Inspect the actual exported symbols.
    with zipfile.ZipFile(bundle) as play:
        symbols = subprocess.check_output(
            [nm, "-D", "--defined-only", "--format=just-symbols", "-"], input=play.read("base/" + GAME)
        )
    if IMPORT_BRIDGE.encode() not in symbols.splitlines():
        raise ValueError("This engine lacks nativeSelectImportedGame. Use a matching Android shell.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--apk", type=Path, required=True, help="Direct APK already checked by apk.py")
    parser.add_argument("--bundletool", type=Path, required=True)
    parser.add_argument("--nm", default="llvm-nm", help="Path to the NDK's llvm-nm")
    parser.add_argument("--version", required=True)
    parser.add_argument("--version-code", type=int, required=True)
    args = parser.parse_args()
    tool = ["java", "-jar", args.bundletool]
    bundle = f"--bundle={args.bundle}"
    try:
        subprocess.run([*tool, "validate", bundle], check=True, stdout=subprocess.DEVNULL)
        manifest = subprocess.check_output([*tool, "dump", "manifest", bundle])
        check_manifest(manifest, args.version, args.version_code)
        check_config(json.loads(subprocess.check_output([*tool, "dump", "config", bundle])))
        check_payload(args.bundle, args.apk)
        check_import_bridge(args.bundle, args.nm)
    except (OSError, ValueError, ET.ParseError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Google Play bundle: {error}\n")


if __name__ == "__main__":
    main()
