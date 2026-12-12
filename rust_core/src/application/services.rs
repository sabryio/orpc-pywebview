//! Application services — pure business logic.
//!
//! No PyO3 types here. Functions take domain types and return
//! `Result<T, String>` so they can be unit-tested without Python.

use chrono::Local;

use crate::domain::{AppState, Stats, TextAnalysis, VersionInfo};

// --- State services ---

/// Create a fresh AppState with zeroed counters.
pub fn new_state() -> AppState {
    AppState {
        counter: 0,
        messages_sent: 0,
        start_time: Local::now().format("%Y-%m-%d %H:%M:%S").to_string(),
    }
}

/// Increment the counter and return the new value.
pub fn increment_counter(state: &mut AppState) -> u64 {
    state.counter += 1;
    state.counter
}

// --- Text services ---

/// Format a greeting message.
pub fn format_greeting(name: &str, count: u64) -> String {
    let timestamp = Local::now().format("%H:%M:%S");
    format!("🚀 Hello, {name}! You've clicked {count} times. [{timestamp}]")
}

/// Analyze text and return word/character/line statistics.
///
/// The counts are defined to match the pure-Python fallback exactly:
/// - `characters` counts Unicode scalar values, not UTF-8 bytes;
/// - `lines` counts newline-separated lines, so `""` is one empty line and a
///   trailing newline opens a new line;
/// - `avg_word_length` averages word lengths in characters.
pub fn analyze_text(text: &str) -> TextAnalysis {
    let words: Vec<&str> = text.split_whitespace().collect();
    let word_count = words.len();
    let unique_words: std::collections::HashSet<&str> = words.iter().cloned().collect();
    let total_word_length: usize = words.iter().map(|w| w.chars().count()).sum();
    let avg_word_length = if word_count > 0 {
        total_word_length as f64 / word_count as f64
    } else {
        0.0
    };
    TextAnalysis {
        characters: text.chars().count(),
        words: word_count,
        lines: text.split('\n').count(),
        unique_words: unique_words.len(),
        avg_word_length,
    }
}

/// Batch convert strings to uppercase.
pub fn batch_uppercase(strings: &[String]) -> Vec<String> {
    strings.iter().map(|s| s.to_uppercase()).collect()
}

// --- Math services ---

/// Calculate statistics for a slice of numbers.
pub fn compute_stats(numbers: &[f64]) -> Result<Stats, String> {
    if numbers.is_empty() {
        return Err("Empty list".to_string());
    }
    let sum: f64 = numbers.iter().sum();
    let count = numbers.len() as f64;
    let mean = sum / count;
    // Sample standard deviation (n - 1), matching Python's statistics.stdev.
    // A single value has no spread, so it reports 0.0 instead of NaN.
    let std_dev = if numbers.len() > 1 {
        let variance: f64 =
            numbers.iter().map(|&x| (x - mean).powi(2)).sum::<f64>() / (count - 1.0);
        variance.sqrt()
    } else {
        0.0
    };
    Ok(Stats {
        count: numbers.len(),
        sum,
        mean,
        std_dev,
        min: numbers.iter().cloned().fold(f64::INFINITY, f64::min),
        max: numbers.iter().cloned().fold(f64::NEG_INFINITY, f64::max),
    })
}

/// Compute the nth Fibonacci number (0-indexed, max 93).
pub fn fibonacci(n: u32) -> Result<u64, String> {
    if n > 93 {
        return Err("Number too large (max 93)".to_string());
    }
    Ok(fib(n))
}

fn fib(n: u32) -> u64 {
    match n {
        0 => 0,
        1 => 1,
        _ => {
            let mut a = 0u64;
            let mut b = 1u64;
            for _ in 2..=n {
                let temp = a + b;
                a = b;
                b = temp;
            }
            b
        }
    }
}

/// Hash a string using the default hasher.
pub fn simple_hash(text: &str) -> u64 {
    use std::collections::hash_map::DefaultHasher;
    use std::hash::{Hash, Hasher};
    let mut hasher = DefaultHasher::new();
    text.hash(&mut hasher);
    hasher.finish()
}

// --- JSON services ---

/// Parse JSON and return pretty-printed output.
pub fn parse_and_format_json(json_str: &str) -> Result<String, String> {
    let value: serde_json::Value = serde_json::from_str(json_str)
        .map_err(|e| format!("Invalid JSON: {e}"))?;
    serde_json::to_string_pretty(&value).map_err(|e| format!("Failed to serialize: {e}"))
}

// --- Info services ---

/// Build version info from compile-time constants.
pub fn build_version_info() -> VersionInfo {
    VersionInfo {
        version: env!("CARGO_PKG_VERSION").to_string(),
        rust_edition: "2021".to_string(),
        pyo3_version: "0.30".to_string(),
        features: vec![
            "Fast JSON processing".to_string(),
            "String operations".to_string(),
            "Statistical calculations".to_string(),
            "System information".to_string(),
        ],
    }
}
