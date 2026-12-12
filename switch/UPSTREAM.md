# Switch dependencies

The ARM64 target, libnx linker layout and thread-local storage bridge are adapted from [bevy-horizon](https://github.com/JohnUzoka/bevy-horizon/tree/3eac779b232ee47cd0eb957676c64386ac7b0f1d) under its [MIT license](third_party/bevy-horizon-LICENSE-MIT). The build exports the pinned source of its libc, rustix, cpal, ring, raw-window-handle and getrandom ports. These retain the notices in their respective source trees.

The shell's [winit backend](winit-horizon/) adapts the winit 0.30.12 API under Apache-2.0 and declares version 0.30.13 to match the engine dependency. The Vulkan patch adapts the bevy-horizon VI surface and static NVK entry point to the published wgpu, wgpu-core and wgpu-hal 31.0.1 crates. The memmap2 patch combines the published 0.9.12 crate with the pinned port’s heap-backed file reader. Both sets of crate releases are verified against Cargo.lock before patching. They retain their MIT or Apache-2.0 notices.

[The Mesa patch](third_party/mesa-switch-graphics-ubo.patch) targets [mesa-switch](https://github.com/danfromtico/mesa-switch) commit `606441c90e459028a50fca352daebfc20211f890`. It enables graphics constant buffers when `NVK_SWITCH_GRAPHICS_UBO_CBUF` is set and includes this setting in the shader cache key. The shell sets it for Vulkan builds. The patch is distributed under GPL-3.0-or-later.

The public [libnx](https://github.com/switchbrew/libnx) headers and devkitPro toolchain provide the console runtime. No proprietary SDK files or game assets are included.

The zip 9.8.1 patch returns an unsupported-operation error for filesystem extraction routines that require no-follow semantics unavailable on Horizon. The engine can still read archive entries and apply its own checks. The crate's MIT license is included in its source archive.

The private Rust standard library patch supplies the NRO executable path, presents the active SD device as a Unix root and uses the shell's replacement helper for ordinary renames. The tempfile 3.27.0 patch uses libnx's native no-replace rename when a fresh name is required. Rust and tempfile retain their upstream MIT and Apache-2.0 notices. The replacement and detached worker helpers follow the pinned bevy-horizon compatibility code under its MIT license. The worker cleanup uses libnx's newlib adapter, which places the libnx Thread first in each pthread allocation.
