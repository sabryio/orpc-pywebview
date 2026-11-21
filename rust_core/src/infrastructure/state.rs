//! State management — thread-safe global state.

use std::sync::Mutex;

use crate::domain::AppState;

/// Thread-safe global state.
static STATE: Mutex<Option<AppState>> = Mutex::new(None);

/// Acquire the state lock.
///
/// Returns a guard that must be held while accessing the state.
pub fn lock() -> Result<std::sync::MutexGuard<'static, Option<AppState>>, String> {
    STATE
        .lock()
        .map_err(|e| format!("Failed to acquire lock: {e}"))
}
