//! Domain models — serializable data structures.
//!
//! These types have no dependencies on PyO3 or application logic.

use serde::{Deserialize, Serialize};

/// Counter state managed in Rust.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AppState {
    pub counter: u64,
    pub messages_sent: u64,
    pub start_time: String,
}

/// Statistical analysis results.
#[derive(Serialize)]
pub struct Stats {
    pub count: usize,
    pub sum: f64,
    pub mean: f64,
    pub std_dev: f64,
    pub min: f64,
    pub max: f64,
}

/// Text analysis results.
#[derive(Serialize)]
pub struct TextAnalysis {
    pub characters: usize,
    pub words: usize,
    pub lines: usize,
    pub unique_words: usize,
    pub avg_word_length: f64,
}

/// System information.
#[derive(Serialize)]
pub struct SystemInfo {
    pub os: String,
    pub arch: String,
    pub timestamp: String,
    pub rust_version: String,
}

/// Library version and build info.
#[derive(Serialize)]
pub struct VersionInfo {
    pub version: String,
    pub rust_edition: String,
    pub pyo3_version: String,
    pub features: Vec<String>,
}
