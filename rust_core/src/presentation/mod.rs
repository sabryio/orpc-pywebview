//! Presentation layer — PyO3 module registration.
//!
//! Organizes all `#[pyfunction]` bindings into a single Python module.

use pyo3::prelude::*;

use crate::ffi::bindings;

/// Register all functions in the PyO3 module.
pub fn register(m: &Bound<'_, PyModule>) -> PyResult<()> {
    // State management
    m.add_function(wrap_pyfunction!(bindings::init_state, m)?)?;
    m.add_function(wrap_pyfunction!(bindings::get_state, m)?)?;
    m.add_function(wrap_pyfunction!(bindings::increment_counter, m)?)?;

    // String processing
    m.add_function(wrap_pyfunction!(bindings::format_message, m)?)?;
    m.add_function(wrap_pyfunction!(bindings::analyze_text, m)?)?;
    m.add_function(wrap_pyfunction!(bindings::batch_uppercase, m)?)?;

    // JSON operations
    m.add_function(wrap_pyfunction!(bindings::parse_json, m)?)?;

    // Mathematical operations
    m.add_function(wrap_pyfunction!(bindings::calculate_stats, m)?)?;
    m.add_function(wrap_pyfunction!(bindings::fibonacci, m)?)?;
    m.add_function(wrap_pyfunction!(bindings::simple_hash, m)?)?;

    // System utilities
    m.add_function(wrap_pyfunction!(bindings::get_system_info, m)?)?;
    m.add_function(wrap_pyfunction!(bindings::version_info, m)?)?;

    Ok(())
}
