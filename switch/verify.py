#!/usr/bin/env python3
"""Check an NRO and its ELF. Validate device output only when supplied."""
import argparse
from pathlib import Path
import re
import struct

ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def check_nro(path):
    with path.open("rb") as source:
        header = source.read(0x80)
        require(len(header) == 0x80 and header[0x10:0x14] == b"NRO0", "Invalid NRO header")
        size = struct.unpack_from("<I", header, 0x18)[0]
        require(size >= 0x80 and size % 4096 == 0, "Invalid NRO size")
        source.seek(size)
        assets = source.read(56)
        require(len(assets) == 56 and assets[:4] == b"ASET", "Missing NRO assets")
        icon, length, nacp, control_size, _, romfs = struct.unpack_from("<6Q", assets, 8)
        require(icon >= 56 and length > 0 and nacp >= icon + length, "Invalid NRO icon")
        require(control_size == 0x4000 and romfs == 0, "Unexpected NRO control data or RomFS")
        source.seek(size + icon)
        require(source.read(length) == (ROOT / "icon.jpg").read_bytes(), "Unexpected NRO icon")
        source.seek(size + nacp)
        data = source.read(control_size)
        require(len(data) == control_size, "Truncated NRO control data")
        require(data.startswith(b"VERA20K") and data[0x200:0x208] == b"VERA20K\0",
                "Unexpected title or publisher")


def check_elf(path, mode):
    from elftools.elf.elffile import ELFFile
    with path.open("rb") as source:
        image = ELFFile(source)
        require(image["e_machine"] == "EM_AARCH64", "Expected ARM64 ELF")
        symbols = image.get_section_by_name(".symtab")
        require(symbols is not None, "Missing ELF symbol table")
        graphics = ["platform_graphics_init", "platform_graphics_present",
                    "eglInitialize", "glDrawArrays"] if mode == "core" else [
                        "platform_window_init", "vkGetInstanceProcAddr"]
        for name in ["rust_main", "nwindowGetDefault", *graphics]:
            matches = symbols.get_symbol_by_name(name) or []
            require(any(s["st_shndx"] != "SHN_UNDEF" for s in matches), f"Missing linked symbol {name}")
        tls = next(image.iter_segments(type="PT_TLS"), None)
        require(tls and tls["p_align"] and tls["p_vaddr"] % tls["p_align"] == 0, "Missing or misaligned TLS")
        loads = [seg for seg in image.iter_segments(type="PT_LOAD") if seg["p_filesz"]]
        require(len(loads) == 3 and all(
            seg["p_align"] >= 4096 and seg["p_offset"] % seg["p_align"] == seg["p_vaddr"] % seg["p_align"]
            for seg in loads), "Expected three page-aligned load segments")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", choices=["client", "client-profile", "core", "gpu"], default="client")
    parser.add_argument("--report", type=Path, help="Device log or probe report from the SD card")
    parser.add_argument("--host-log", type=Path, help="Compare core report against a host test log")
    args = parser.parse_args()
    if args.host_log and (not args.report or args.probe != "core"):
        parser.error("--host-log requires --probe core and --report")
    stem = f"vera20k-{args.probe}"
    check_elf(ROOT / f"target/switch-build/{stem}.elf", args.probe)
    check_nro(ROOT / f"dist/{stem}.nro")
    print(f"{stem}.nro passed the package and ARM64 ELF checks")
    if not args.report:
        return
    report = args.report.read_text()
    if args.probe.startswith("client"):
        require("Horizon client shutdown: status=0" in report, "Missing clean client shutdown")
        print("The client log records a clean shutdown")
        return
    require("binary_format=nro" in report, "Report format mismatch")
    if args.probe == "gpu":
        frames = re.search(r"(?m)^presented_frames=(\d+)$", report)
        require(frames and int(frames.group(1)) > 0, "Missing Vulkan presentation")
        require(re.search(r"(?m)^exit_status=0$", report), "The GPU test exited with an error")
        print(f"GPU report recorded {frames.group(1)} presented frames")
        return
    for field in ["mix_file_load", "ini_parse", "timestamp_format", "rayon", "simulation_construct",
                  "core_probe_passed", "graphics_context", "normal_exit"]:
        require(re.search(r"(?m)^" + field + r"=true\b", report), f"Missing or failed check {field}")
    presses = re.search(r"(?m)^a_button_presses=(\d+)$", report)
    require(presses and int(presses.group(1)) > 0, "Input not tested")
    require(re.search(r"(?m)^retail_assets_present=(true|false)\b", report),
            "Missing retail asset discovery result")
    require(re.search(r"(?m)^retail_rules_lookup=true\b", report)
            or "retail_assets_present=false" in report,
            "Retail archives found but rulesmd.ini lookup failed")
    print("Core report passed")
    if not args.host_log:
        return
    host = args.host_log.read_text()
    require("test result: ok." in host, "Host probe did not pass")
    for stage in ["simulation_construct=true", "simulation_frames=16"]:
        pattern = re.escape(stage) + r" state_hash=([0-9a-f]{16})"
        actual, expected = re.search(pattern, report), re.search(pattern, host)
        require(actual and expected and actual.group(1) == expected.group(1), f"Host/ARM64 mismatch: {stage}")
        print(f"Host/ARM64 match: {stage} {actual.group(1)}")


if __name__ == "__main__":
    main()
