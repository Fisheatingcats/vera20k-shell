"""Small host checks. Run with python3 -m unittest discover -s tests."""
from pathlib import Path
import struct
import tempfile
import tomllib
import unittest

import build
import verify


class BuildTests(unittest.TestCase):
    def test_engine_override_reaches_all_path_dependencies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            engine = root / "my engine"
            original = tomllib.loads((build.ROOT / "Cargo.toml").read_text())
            for dep in (original["dependencies"] | original["dev-dependencies"]).values():
                if isinstance(dep, dict) and "path" in dep:
                    folder = engine / Path(dep["path"]).relative_to("../../vera20k")
                    folder.mkdir(parents=True, exist_ok=True)
                    (folder / "Cargo.toml").touch()
            for host in (True, False):
                project = root / ("host" if host else "cross")
                build.stage_project(project, engine, host)
                staged = tomllib.loads((project / "Cargo.toml").read_text())
                for dep in (staged["dependencies"] | staged["dev-dependencies"]).values():
                    if isinstance(dep, dict) and "path" in dep:
                        self.assertTrue(Path(dep["path"]).is_relative_to(engine))
                        self.assertTrue((Path(dep["path"]) / "Cargo.toml").is_file())
                lock = "Cargo.lock" if host else "Horizon.lock"
                self.assertEqual((project / "Cargo.lock").read_bytes(), (build.ROOT / lock).read_bytes())

    def test_untrusted_archive_is_rejected_before_extraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "wgpu-31.0.1.crate").write_bytes(b"bad")
            with self.assertRaisesRegex(SystemExit, "checksum"):
                build.extract_crate(root, root, "wgpu", "31.0.1")
            self.assertFalse((root / "wgpu").exists())

    def test_control_data_and_icon_are_required(self):
        header = bytearray(4096)
        struct.pack_into("<4sII", header, 16, b"NRO0", 0, len(header))
        icon = (build.ROOT / "icon.jpg").read_bytes()
        control = bytearray(0x4000)
        control[:7] = control[0x200:0x207] = b"VERA20K"
        assets = struct.pack("<4sI6Q", b"ASET", 0, 56, len(icon), 56 + len(icon), len(control), 0, 0)
        data = header + assets + icon + control
        with tempfile.TemporaryDirectory() as tmp:
            nro = Path(tmp) / "sample.nro"
            nro.write_bytes(data)
            verify.check_nro(nro)
            for damaged in (data[:16], data[:-1], data.replace(b"VERA20K", b"INVALID")):
                nro.write_bytes(damaged)
                with self.assertRaises(SystemExit):
                    verify.check_nro(nro)
