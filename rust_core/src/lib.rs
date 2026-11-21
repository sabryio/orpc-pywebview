//! Fast Rust core library for the Hello World desktop app.
//!
//! Clean architecture layers:
//! - `domain` — serializable data models (no external deps beyond serde)
//! - `application` — pure business logic services (no PyO3)
//! - `infrastructure` — state management and system-level operations
//! - `ffi` — PyO3 `#[pyfunction]` bindings (thin wrappers)
//! - `presentation` — PyO3 module registration
//!
//! Dependency flow: `domain` ← `application` ← `infrastructure` ← `ffi` ← `presentation` ← `lib`

pub mod application;
pub mod domain;
pub mod ffi;
pub mod infrastructure;
pub mod presentation;

use pyo3::prelude::*;

/// PyO3 module entry point.
///
/// The module name `_native` matches the Python import path
/// `from src.hello_core import _native`.
#[pymodule]
fn _native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    presentation::register(m)
}
