//! FFI bindings — PyO3 `#[pyfunction]` wrappers.
//!
//! Each function delegates to application services or infrastructure,
//! converting `Result<T, String>` into `PyResult<T>`.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use serde::Serialize;

use crate::application;
use crate::infrastructure;

/// Convert a string error into a PyValueError.
fn py_err(msg: String) -> PyErr {
    PyValueError::new_err(msg)
}

/// Serialize a value to a JSON string, wrapping serde errors as PyValueError.
fn to_json<T: Serialize>(value: &T) -> PyResult<String> {
    serde_json::to_string(value).map_err(|e| PyValueError::new_err(format!("Failed to serialize: {e}")))
}

// --- State management ---

/// Initialize the application state.
#[pyfunction]
pub fn init_state() -> PyResult<String> {
    let mut state = infrastructure::state::lock().map_err(py_err)?;
    let new_state = application::new_state();
    let json = to_json(&new_state)?;
    *state = Some(new_state);
    Ok(json)
}

/// Get current state as JSON.
#[pyfunction]
pub fn get_state() -> PyResult<String> {
    let state = infrastructure::state::lock().map_err(py_err)?;
    match &*state {
        Some(s) => to_json(s),
        None => Ok("{}".to_string()),
    }
}

/// Increment counter and return new value.
#[pyfunction]
pub fn increment_counter() -> PyResult<u64> {
    let mut state = infrastructure::state::lock().map_err(py_err)?;
    match &mut *state {
        Some(s) => Ok(application::increment_counter(s)),
        None => Err(PyValueError::new_err("State not initialized")),
    }
}

// --- String processing ---

/// Generate a formatted greeting message.
#[pyfunction]
pub fn format_message(name: String, count: u64) -> PyResult<String> {
    let mut state = infrastructure::state::lock().map_err(py_err)?;
    if let Some(s) = &mut *state {
        application::record_message_sent(s);
    }
    Ok(application::format_greeting(&name, count))
}

/// Analyze text: count words, characters, lines.
#[pyfunction]
pub fn analyze_text(text: String) -> PyResult<String> {
    let analysis = application::analyze_text(&text);
    to_json(&analysis)
}

/// Batch convert strings to uppercase.
#[pyfunction]
pub fn batch_uppercase(strings: Vec<String>) -> PyResult<Vec<String>> {
    Ok(application::batch_uppercase(&strings))
}

// --- JSON operations ---

/// Parse and validate JSON, returning pretty-printed output.
#[pyfunction]
pub fn parse_json(json_str: String) -> PyResult<String> {
    application::parse_and_format_json(&json_str).map_err(py_err)
}

// --- Mathematical operations ---

/// Calculate statistics for a list of numbers.
#[pyfunction]
pub fn calculate_stats(numbers: Vec<f64>) -> PyResult<String> {
    let stats = application::compute_stats(&numbers).map_err(py_err)?;
    to_json(&stats)
}

/// Calculate the nth Fibonacci number (max 93).
#[pyfunction]
pub fn fibonacci(n: u32) -> PyResult<u64> {
    application::fibonacci(n).map_err(py_err)
}

/// Hash a string using the default hasher.
#[pyfunction]
pub fn simple_hash(text: String) -> PyResult<u64> {
    Ok(application::simple_hash(&text))
}

// --- System utilities ---

/// Get system information.
#[pyfunction]
pub fn get_system_info() -> PyResult<String> {
    let info = infrastructure::system::collect_system_info();
    to_json(&info)
}

/// Get library version and build info.
#[pyfunction]
pub fn version_info() -> PyResult<String> {
    let info = application::build_version_info();
    to_json(&info)
}
