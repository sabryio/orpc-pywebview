//! System information — OS and architecture detection.

use chrono::Local;

use crate::domain::SystemInfo;

/// Collect system information.
pub fn collect_system_info() -> SystemInfo {
    SystemInfo {
        os: std::env::consts::OS.to_string(),
        arch: std::env::consts::ARCH.to_string(),
        timestamp: Local::now().to_rfc3339(),
        rust_version: "Compiled with Rust".to_string(),
    }
}
