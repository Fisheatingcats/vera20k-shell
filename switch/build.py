#!/usr/bin/env python3
"""Build a standalone VERA20K homebrew NRO with devkitPro and Rust."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "target/switch-build"
TARGET = "aarch64-nintendo-horizon"
TOOLCHAIN = "nightly-2026-10-04"
UPSTREAM_COMMIT = "3eac779b232ee47cd0eb957676c64386ac7b0f1d"
PATCHES = ("libc", "rustix", "cpal", "raw-window-handle", "ring", "getrandom")
WGPU = ("wgpu", "wgpu-core", "wgpu-hal")
ARCH = ["-march=armv8-a+crc+crypto", "-mtune=cortex-a57", "-mtp=soft", "-fPIE"]


def run(*args, cwd=ROOT, **kwargs):
    return subprocess.run(list(map(str, args)), cwd=cwd, check=True, **kwargs)


def output(*args):
    return run(*args, stdout=subprocess.PIPE, text=True).stdout.strip()


def stage_project(project, engine, host):
    """Keep the original manifest, host lock and engine checkout read-only."""
    project.mkdir(parents=True, exist_ok=True)
    manifest = (ROOT / "Cargo.toml").read_text()
    # Quote paths as TOML strings, including paths with spaces or backslashes.
    package = tomllib.loads(manifest)
    for dep in (package["dependencies"] | package["dev-dependencies"]).values():
        if isinstance(dep, dict) and "path" in dep:
            path = dep["path"]
            absolute = engine / Path(path).relative_to("../../vera20k")
            if not (absolute / "Cargo.toml").is_file():
                raise SystemExit(f"Missing engine crate at {absolute}. Check VERA_ENGINE_DIR.")
            manifest = manifest.replace(json.dumps(path), json.dumps(str(absolute)))
    (project / "Cargo.toml").write_text(manifest)
    shutil.copyfile(ROOT / ("Cargo.lock" if host else "Horizon.lock"), project / "Cargo.lock")
    shutil.copyfile(ROOT / "build.rs", project / "build.rs")
    shutil.copytree(ROOT / "src", project / "src", dirs_exist_ok=True)
    if host:
        bindings = Path("winit-horizon/src/platform/bindings.rs")
        (project / bindings).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / bindings, project / bindings)


def extract_crate(cache, dest, name, version):
    """Unpack only a checksummed release from the host lock."""
    packages = tomllib.loads((ROOT / "Cargo.lock").read_text())["package"]
    pin = next(p for p in packages if p["name"] == name and p["version"] == version)
    stem = f"{name}-{version}"
    path = cache / f"{stem}.crate"
    if not path.is_file():
        raise SystemExit(f"Missing {path}. Run cargo fetch --locked in switch/ first.")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != pin["checksum"]:
        raise SystemExit(f"Invalid checksum for {path}")
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(dest, filter="data")
    (dest / stem).rename(dest / name)


def stage_patches(project, cache, upstream):
    # Export just the required sources from the pinned commit. A modified
    # checkout or an untracked build script must not affect the result.
    dest = project / "vendor"
    with tempfile.TemporaryDirectory(dir=project) as tmp:
        stage = Path(tmp)
        data = run("git", "-C", upstream, "archive", UPSTREAM_COMMIT,
                   *(f"patches/{name}" for name in PATCHES),
                   "patches/memmap2/src/horizon.rs", stdout=subprocess.PIPE).stdout
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            archive.extractall(stage, filter="data")
        extract_crate(cache, stage, "tempfile", "3.27.0")
        extract_crate(cache, stage, "zip", "9.8.1")
        extract_crate(cache, stage, "memmap2", "0.9.12")
        shutil.copyfile(stage / "patches/memmap2/src/horizon.rs", stage / "memmap2/src/horizon.rs")
        for name in WGPU:
            extract_crate(cache, stage, name, "31.0.1")
        for directory, name in [(stage / "tempfile", "tempfile-3.27.0"),
                                (stage / "zip", "zip-9.8.1"),
                                (stage / "memmap2", "memmap2-0.9.12"),
                                (stage, "wgpu-31.0.1")]:
            run("patch", "-p1", "-F", "0", "-i", ROOT / f"third_party/{name}-horizon.patch",
                cwd=directory, stdin=subprocess.DEVNULL)
        if dest.exists():
            shutil.rmtree(dest)
        stage.rename(dest)
    paths = {name: dest / "patches" / name for name in PATCHES}
    paths.update({name: dest / name for name in ("tempfile", "zip", "memmap2", *WGPU)})
    paths["winit"] = ROOT / "winit-horizon"
    config = project / ".cargo/config.toml"
    config.parent.mkdir(exist_ok=True)
    config.write_text("[patch.crates-io]\n" + "\n".join(
        f"{name} = {{ path = {json.dumps(str(path))} }}" for name, path in paths.items()
    ) + f"\n[target.{TARGET}]\n" + "rustflags = ['--cfg', 'getrandom_backend=\"custom\"', '-C', 'panic=abort']\n")


def stage_compiler(project):
    """build-std reads libc from a separate workspace in rust-src."""
    installed = Path(output("rustc", f"+{TOOLCHAIN}", "--print", "sysroot"))
    copy = project / TOOLCHAIN
    library = Path("lib/rustlib/src/rust/library")
    if not (installed / library / "Cargo.lock").is_file():
        raise SystemExit(f"Install rust-src for {TOOLCHAIN} first")
    if not copy.exists():
        with tempfile.TemporaryDirectory(dir=project) as tmp:
            # Follow links when copying so no subsequent write reaches rustup.
            shutil.copytree(installed, Path(tmp) / "rust")
            (Path(tmp) / "rust").rename(copy)
    rustc = copy / "bin/rustc"
    if Path(output(rustc, "--print", "sysroot")).resolve() != copy.resolve():
        raise SystemExit("Expected the private compiler sysroot")
    if copy.is_symlink() or copy.samefile(installed):
        raise SystemExit("Expected a separate, local copy of rust-src")
    for path in ["std/src/sys/paths/unix.rs", "std/src/sys/fs/unix.rs"]:
        shutil.copyfile(installed / library / path, copy / library / path)
    run("patch", "-p1", "-F", "0", "-i", ROOT / "third_party/rust-std-horizon.patch",
        cwd=copy / library, stdin=subprocess.DEVNULL)
    os.environ.update(RUSTC=str(rustc), RUSTDOC=str(copy / "bin/rustdoc"), RUSTUP_TOOLCHAIN=TOOLCHAIN)
    # Force the ARM64 newlib ABI in std as well as the application.
    lock = library / "Cargo.lock"
    original = (installed / lock).read_text()
    old = next(p for p in tomllib.loads(original)["package"] if p["name"] == "libc")
    if old["version"] == "0.2.190":
        (copy / lock).write_text(original)
    elif old["version"] == "0.2.189":
        pin = "\n".join(f'{key} = "{old[key]}"' for key in ("name", "version", "source", "checksum"))
        if original.count(pin) != 1:
            raise SystemExit("Unexpected rust-src lockfile")
        (copy / lock).write_text(original.replace(pin, 'name = "libc"\nversion = "0.2.190"'))
    else:
        raise SystemExit(f"Unexpected rust-src libc version: {old['version']}")


def native_env(sdk):
    tools = sdk / "devkitA64/bin"
    os.environ.update(DEVKITPRO=str(sdk), PATH=os.pathsep.join(
        (str(tools), str(sdk / "tools/bin"), os.environ["PATH"])))
    for key, tool in [("CC", "gcc"), ("CXX", "g++"), ("AR", "ar")]:
        os.environ.setdefault(key + "_aarch64_nintendo_horizon", str(tools / f"aarch64-none-elf-{tool}"))
    for key in ["CFLAGS", "CXXFLAGS"]:
        os.environ.setdefault(key + "_aarch64_nintendo_horizon", " ".join(ARCH))


def native_objects(sdk, mode, profile):
    files = ["runtime", "storage", "thread_reap"]
    flags = []
    if mode == "gpu":
        flags.append("-DVERA_GPU_PROBE")
    if mode != "core":
        flags.extend(["-DVERA_WGPU", "-DVERA_CLIENT"])
        files.append("guide")
    if profile:
        flags.append("-DVERA_PERF")
        files.extend(["perf", "fps_report", "memory"])
    objects = []
    for name in files:
        obj = WORK / f"{name}.o"
        run(os.environ["CC_aarch64_nintendo_horizon"],
            *os.environ["CFLAGS_aarch64_nintendo_horizon"].split(),
            *flags, "-std=gnu2x", "-O2", "-g", "-Wall", "-Wextra", "-Werror",
            "-D__SWITCH__", "-ffunction-sections", "-fdata-sections", "-I", sdk / "libnx/include",
            "-I", sdk / "portlibs/switch/include", "-c", f"{name}.c", "-o", obj)
        objects.append(obj)
    return objects


def package(sdk, mode, profile, objects):
    from verify import check_elf, check_nro
    artifact = "vera20k-" + ("client-profile" if profile else mode)
    settings = json.loads((ROOT / f"{TARGET}.json").read_text())
    # GNU ld resolves the self-referential LLD assertion before relaxation.
    # Page-align the data and verify the completed ELF's TLS segment instead.
    script = settings["link-script"].replace(
        ".tdata ALIGN(MAX(ALIGNOF(.tdata), ALIGNOF(.tbss)))", ".tdata ALIGN(0x1000)")
    (WORK / "switch.ld").write_text("\n".join(
        line for line in script.splitlines() if "ASSERT(ADDR(.tdata)" not in line) + "\n")
    specs = (sdk / "libnx/switch.specs").read_text()
    default_script = "%:getenv(DEVKITPRO /libnx/switch.ld)"
    if default_script not in specs:
        raise SystemExit("Unexpected devkitPro switch.specs")
    (WORK / "switch.specs").write_text(specs.replace(default_script, "switch.ld"))
    wrappers = ["-Wl,--wrap=threadCreate"]
    if profile:
        wrappers.append("-Wl,--wrap=threadClose")
    if mode == "core":
        libraries = ["-lEGL", "-lGLESv2", "-lglapi", "-ldrm_nouveau"]
    else:
        nvk = Path(os.environ.get("VERA_SWITCH_NVK_LIB", "")).resolve()
        if not (nvk / "libvulkan_bh.a").is_file():
            raise SystemExit("Set VERA_SWITCH_NVK_LIB to the directory containing libvulkan_bh.a")
        libraries = ["-L", nvk, "-lvulkan_bh", "-lexpat", "-lzstd", "-lz",
                     "-lmbedtls", "-lmbedx509", "-lmbedcrypto"]
    elf = WORK / f"{artifact}.elf"
    run(sdk / "devkitA64/bin/aarch64-none-elf-gcc", *ARCH, "-specs=switch.specs", *wrappers,
        "-g", *objects, WORK / f"cargo/{TARGET}/release/libvera20k_switch.a",
        "-L", sdk / "libnx/lib", "-L", sdk / "portlibs/switch/lib",
        "-Wl,--start-group", *libraries, "-lnx", "-lstdc++", "-lm", "-Wl,--end-group",
        "-o", elf, cwd=WORK)
    check_elf(elf, mode)
    nacp = WORK / f"{artifact}.nacp"
    suffix = " Profile" if profile else "" if mode == "client" else f" {mode.upper()} Probe"
    version = os.environ.get("VERA_SWITCH_VERSION") or tomllib.loads((ROOT / "Cargo.toml").read_text())["package"]["version"]
    run(sdk / "tools/bin/nacptool", "--create", "VERA20K" + suffix, "VERA20K", version, nacp)
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    nro = dist / f"{artifact}.nro"
    run(sdk / "tools/bin/elf2nro", elf, nro, f"--nacp={nacp}", f"--icon={ROOT / 'icon.jpg'}")
    check_nro(nro)
    print(nro)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--gpu", action="store_true", help="Build the GPU probe")
    mode.add_argument("--client", action="store_true", help="Build the interactive client")
    parser.add_argument("--profile-sim", action="store_true", help="Enable client diagnostics")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--host-test", action="store_true", help="Test on the host without an SDK")
    action.add_argument("--check", action="store_true", help="Compile C and check Rust, without linking")
    action.add_argument("--prepare-only", action="store_true", help="Stage sources without compiling")
    parser.add_argument("--crate-cache", type=Path, help="Directory holding the locked .crate archives")
    args = parser.parse_args()
    if args.profile_sim and not args.client:
        parser.error("--profile-sim requires --client")
    if args.host_test and (args.gpu or args.client):
        parser.error("--host-test runs the host probe and storage tests only")
    engine = Path(os.environ.get("VERA_ENGINE_DIR", ROOT.parent.parent / "vera20k")).resolve()
    os.environ["VERA_ENGINE_DIR"] = str(engine)
    project = WORK / ("host" if args.host_test else "horizon")
    stage_project(project, engine, args.host_test)
    if args.host_test:
        run("cargo", "test", "--lib", "--locked", "--", "--nocapture", cwd=project)
        return
    if not os.environ.get("VERA_SWITCH_UPSTREAM") or not args.crate_cache:
        parser.error("Set VERA_SWITCH_UPSTREAM and pass --crate-cache as described in README.en.md")
    sdk = Path(os.environ.get("DEVKITPRO", "/opt/devkitpro")).resolve()
    if not (sdk / "libnx/include/switch.h").is_file():
        raise SystemExit("Missing libnx headers. Check DEVKITPRO.")
    native_env(sdk)
    stage_patches(project, args.crate_cache.resolve(), Path(os.environ["VERA_SWITCH_UPSTREAM"]).resolve())
    stage_compiler(project)
    mode = "client" if args.client else "gpu" if args.gpu else "core"
    features = [] if mode == "core" else ["--features", "telemetry" if args.profile_sim else mode]
    target = ROOT / f"{TARGET}.json"
    if args.prepare_only:
        run("cargo", "metadata", "--locked", "--format-version=1", "--filter-platform", target,
            "-Zjson-target-spec", *features, stdout=subprocess.DEVNULL, cwd=project)
        print(project)
        return
    if args.profile_sim:
        os.environ["VERA_SWITCH_BUILD"] = output("git", "rev-parse", "--short=12", "HEAD")
    objects = native_objects(sdk, mode, args.profile_sim)
    action = ["check"] if args.check else ["build", "--release"]
    run("cargo", *action, "--lib", "--locked", *features, "--target", target,
        "--target-dir", WORK / "cargo", "-Zbuild-std=std,panic_abort", "-Zjson-target-spec", cwd=project)
    if not args.check:
        package(sdk, mode, args.profile_sim, objects)


if __name__ == "__main__":
    main()
