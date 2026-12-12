//! Switch controller bindings and camera samples exposed by Horizon.
#[path = "bindings.rs"]
mod bindings;
pub use crate::platform_impl::{CameraPan, TouchPan};
pub use bindings::*;
