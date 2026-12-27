"""Regression tests for the Play build's identity and installable content."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from android.release import check_play


def launcher(name, enabled):
    return f"""<activity-alias android:name="org.vera20k.{name}" android:enabled="{enabled}"
            android:exported="true" android:targetActivity="org.vera20k.VeraActivity">
        <intent-filter>
            <action android:name="android.intent.action.MAIN"/>
            <category android:name="android.intent.category.LAUNCHER"/>
        </intent-filter>
    </activity-alias>"""


MANIFEST = f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="org.vera20k" android:versionCode="219287715" android:versionName="0.5.0">
    <uses-sdk android:minSdkVersion="26" android:targetSdkVersion="36" />
    <application>
        {launcher("LauncherRetail", "false")}
        {launcher("LauncherVera", "true")}
    </application>
</manifest>"""


class PlayTests(unittest.TestCase):
    def test_release_identity_and_both_existing_icons_are_required(self):
        def check(manifest):
            check_play.check_manifest(manifest, "0.5.0", 219287715)

        check(MANIFEST)
        for old, new in [
            ('package="org.vera20k"', 'package="org.vera20k.play"'),
            ("219287715", "207"),
            ("0.5.0", "0.4.9"),
            ('targetSdkVersion="36"', 'targetSdkVersion="35"'),
            ('minSdkVersion="26"', 'minSdkVersion="31"'),
            ("<application>", '<application android:debuggable="true">'),
            ("LauncherRetail", "Removed"),
            ("android.intent.category.LAUNCHER", "android.intent.category.DEFAULT"),
            ('exported="true"', 'exported="false"'),
            ('enabled="false"', 'enabled="true"'),
        ]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                check(MANIFEST.replace(old, new))

    def test_installs_need_16kb_pages_and_every_language(self):
        def config(alignment="PAGE_ALIGNMENT_16K", **language):
            return {"optimizations": {
                "splitsConfig": {"splitDimension": [{"value": "ABI"}, {"value": "LANGUAGE", **language}]},
                "uncompressNativeLibraries": {"enabled": True, "alignment": alignment},
            }}

        check_play.check_config(config(negate=True))
        for wrong in (config(), config("PAGE_ALIGNMENT_4K", negate=True), {}):
            with self.subTest(config=wrong), self.assertRaises(ValueError):
                check_play.check_config(wrong)

    def test_import_needs_the_exact_export_in_the_packaged_engine(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "play.aab"
            with zipfile.ZipFile(bundle, "w") as archive:
                archive.writestr("base/" + check_play.GAME, b"engine")
            with patch.object(check_play.subprocess, "check_output") as symbols:
                symbols.return_value = check_play.IMPORT_BRIDGE.encode() + b"\n"
                check_play.check_import_bridge(bundle, "llvm-nm")
                self.assertEqual(symbols.call_args.kwargs["input"], b"engine")
                symbols.return_value = check_play.IMPORT_BRIDGE.encode() + b"Different\n"
                with self.assertRaisesRegex(ValueError, "nativeSelectImportedGame"):
                    check_play.check_import_bridge(bundle, "llvm-nm")

    def test_same_apk_payload_with_no_retail_icon_or_signature(self):
        helper = "lib/arm64-v8a/libvera20k_mappic.so"
        # Current engines draw map previews in the game library. Older tags
        # ship a helper, which the bundle must neither lose nor gain.
        self.check_payload_against_apk({}, (f"base/{helper}", b"stale helper"))
        self.check_payload_against_apk({helper: b"map"}, (f"base/{helper}", None))

    def check_payload_against_apk(self, helper, helper_change):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = helper | {
                "lib/arm64-v8a/libvera20k_android.so": b"game",
                "assets/README.txt": b"source and licenses",
                "assets/vera_ice.mix": b"terrain",
            }
            with zipfile.ZipFile(root / "direct.apk", "w") as archive:
                for name, data in files.items():
                    archive.writestr(name, data)
                archive.writestr("assets/dexopt/baseline.prof", b"profile")
                archive.writestr("res/mipmap-xhdpi/ic_launcher_retail.png", b"direct icon")

            def check(**changes):
                with zipfile.ZipFile(root / "play.aab", "w", zipfile.ZIP_DEFLATED) as archive:
                    for name, data in ({f"base/{k}": v for k, v in files.items()} | changes).items():
                        if data is not None:
                            archive.writestr(name, data)
                check_play.check_payload(root / "play.aab", root / "direct.apk")

            check()
            for name, value in [
                ("base/lib/arm64-v8a/libvera20k_android.so", b"other build"),
                ("base/lib/arm64-v8a/libvera20k_android.so", None),
                helper_change,
                ("base/assets/README.txt", None),
                ("base/assets/vera_ice.mix", b"different terrain"),
                ("base/assets/ra2.mix", b"unexpected data"),
                ("base/res/mipmap-xxhdpi-v4/ic_launcher_retail_foreground.png", b"icon"),
                ("META-INF/UPLOAD.RSA", b"signature"),
            ]:
                with self.subTest(name=name, helper=bool(helper)), self.assertRaises(ValueError):
                    check(**{name: value})
