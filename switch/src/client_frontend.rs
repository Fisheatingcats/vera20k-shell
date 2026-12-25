//! Homebrew client. SD-only storage also works without a preselected account.
use anyhow::{Context, Result};
use std::path::Path;
use vera20k::app::frontend::launch::AppLaunchMode;

#[cfg(not(any(feature = "horizon-frame-profile", feature = "gpu")))]
const DIRECTORY: &str = "sdmc:/switch/vera20k";
#[cfg(feature = "gpu")]
const DIRECTORY: &str = "sdmc:/switch/vera20k-gpu";
#[cfg(all(feature = "horizon-frame-profile", not(feature = "gpu")))]
const DIRECTORY: &str = "sdmc:/switch/vera20k-profile";

#[cfg(feature = "horizon-frame-profile")]
#[unsafe(no_mangle)]
unsafe extern "C" fn platform_perf_log(message: *const std::ffi::c_char) {
    let message = unsafe { std::ffi::CStr::from_ptr(message) };
    log::info!(target: "switch::perf", "{}", message.to_string_lossy());
}

#[cfg(feature = "horizon-frame-profile")]
#[unsafe(no_mangle)]
unsafe extern "C" fn platform_fps_log(message: *const std::ffi::c_char) {
    let message = unsafe { std::ffi::CStr::from_ptr(message) };
    log::info!(target: "switch::fps", "{}", message.to_string_lossy());
    log::logger().flush();
}

unsafe extern "C" {
    #[cfg(feature = "horizon-frame-profile")]
    fn platform_fps_start();
    fn platform_console_init();
    fn platform_is_application() -> bool;
    fn platform_current_user_uid(words: *mut u64) -> bool;
    #[cfg(feature = "gpu")]
    fn platform_present_count() -> u64;
    fn platform_commit_sdmc() -> u32;
    fn vera20k_applet_guide();
}

fn run() -> Result<i32> {
    unsafe { platform_console_init() };
    if !unsafe { platform_is_application() } {
        unsafe { vera20k_applet_guide() };
        return Ok(0);
    }
    let mut uid = [0u64; 2];
    let selected = unsafe { platform_current_user_uid(uid.as_mut_ptr()) };
    let dir = crate::storage::profile(Path::new(DIRECTORY), selected.then_some(uid));
    crate::storage::prepare(&dir).context("prepare SD profile")?;
    #[cfg(feature = "gpu")]
    crate::scenario::prepare(&dir).context("prepare GPU test map")?;
    std::env::set_current_dir(&dir).context("enter SD profile")?;
    anyhow::ensure!(
        vera20k::util::platform_dir::set(std::env::current_dir()?),
        "SD profile already initialized"
    );
    let path = vera20k::entry::init_logging();
    vera20k::entry::log_banner(path.as_deref());
    #[cfg(feature = "horizon-frame-profile")]
    log::info!(target: "switch::perf", "Hardware profiling build={}", env!("VERA_SWITCH_BUILD"));
    #[cfg(feature = "horizon-frame-profile")]
    unsafe {
        platform_fps_start();
    }
    // Horizon's hbloader gives the main thread only a 1 MiB stack, which
    // overflows during App::accept_initialization_step. Run the shared client
    // on an 8 MiB stack to match desktop defaults.
    let status = std::thread::Builder::new()
        .name("vera20k-client".to_owned())
        .stack_size(8 * 1024 * 1024)
        .spawn(|| -> Result<i32> {
            let event_loop = winit::event_loop::EventLoop::new()?;
            event_loop.listen_device_events(winit::event_loop::DeviceEvents::Never);
            #[cfg(feature = "gpu")]
            let mode = AppLaunchMode::Spawn(Default::default());
            #[cfg(not(feature = "gpu"))]
            let mode = AppLaunchMode::Interactive(Default::default());
            vera20k::entry::run_with_loop(mode, false, event_loop)
        })
        .context("spawn client thread with 8 MiB stack")?
        .join()
        .map_err(|_| anyhow::anyhow!("client thread panicked"))??;
    #[cfg(feature = "gpu")]
    {
        let frames = unsafe { platform_present_count() };
        let report =
            format!("binary_format=nro\npresented_frames={frames}\nexit_status={status}\n");
        std::fs::write("gpu-probe-nro.txt", report)?;
        anyhow::ensure!(frames > 0, "Vulkan did not present a frame");
    }
    Ok(status)
}

#[unsafe(no_mangle)]
pub extern "C" fn rust_main() -> i32 {
    let status = match run() {
        Ok(status) => status,
        Err(error) => {
            log::error!("Client exited with an error: {error:#}");
            let _ = std::fs::create_dir_all(DIRECTORY);
            let _ = std::fs::write(
                format!("{DIRECTORY}/client.last-error.txt"),
                format!("{error:#}\n"),
            );
            1
        }
    };
    log::info!("Horizon client shutdown: status={status}");
    log::logger().flush();
    unsafe { platform_commit_sdmc() };
    status
}
