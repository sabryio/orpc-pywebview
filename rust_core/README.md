# Hello World Rust Core

High-performance Rust extension module for the Hello World desktop app using PyO3.

## Features

This demonstrates the same architecture as `openhop-python-bindings`:

- **State Management**: Thread-safe global state managed in Rust
- **String Processing**: Fast text analysis and formatting
- **JSON Operations**: High-performance JSON parsing and serialization
- **Mathematical Operations**: Statistical calculations, Fibonacci, etc.
- **System Utilities**: OS information and system-level operations
- **Batch Operations**: Efficient processing of collections

## Building

### Prerequisites

- Rust 1.70+ ([Install from rustup.rs](https://rustup.rs/))

### Build Commands

**Windows (PowerShell):**
```powershell
.\build.ps1
```

**Linux/macOS:**
```bash
chmod +x build.sh
./build.sh
```

**Manual:**
```bash
cargo build --release
```

The build will produce a `.pyd` (Windows) or `.so` (Linux) or `.dylib` (macOS) file in `target/release/`.

## Usage from Python

```python
import hello_core

# Initialize state
hello_core.init_state()

# Get current state
state = hello_core.get_state()
print(state)

# Increment counter (fast!)
count = hello_core.increment_counter()
print(f"Count: {count}")

# Format a message
msg = hello_core.format_message("World", count)
print(msg)

# Analyze text
analysis = hello_core.analyze_text("Hello world from Rust!")
print(analysis)

# Calculate statistics
stats = hello_core.calculate_stats([1.0, 2.0, 3.0, 4.0, 5.0])
print(stats)

# Get system info
info = hello_core.get_system_info()
print(info)

# Calculate fibonacci
fib = hello_core.fibonacci(20)
print(f"Fibonacci(20) = {fib}")

# Get version info
version = hello_core.version_info()
print(version)
```

## API Reference

### State Management

- `init_state() -> str` - Initialize application state, returns JSON
- `get_state() -> str` - Get current state as JSON
- `increment_counter() -> int` - Increment counter and return new value

### String Processing

- `format_message(name: str, count: int) -> str` - Format a greeting message
- `analyze_text(text: str) -> str` - Analyze text, returns JSON with stats
- `batch_uppercase(strings: list[str]) -> list[str]` - Convert strings to uppercase

### JSON Operations

- `parse_json(json_str: str) -> str` - Parse and pretty-print JSON

### Mathematical Operations

- `calculate_stats(numbers: list[float]) -> str` - Calculate statistics (mean, std dev, etc.)
- `fibonacci(n: int) -> int` - Calculate nth Fibonacci number (max n=93)
- `simple_hash(text: str) -> int` - Calculate hash of string

### System Utilities

- `get_system_info() -> str` - Get OS and architecture info as JSON
- `version_info() -> str` - Get library version and features as JSON

## Performance Benefits

Operations moved to Rust are significantly faster than pure Python:

- **String processing**: 10-100x faster for text analysis
- **JSON parsing**: 2-5x faster with serde_json
- **Mathematical operations**: 5-50x faster for intensive calculations
- **State management**: Thread-safe with minimal overhead

## Architecture

This follows the same pattern as `openhop-python-bindings`:

```
Python App (main.py)
    ↓
hello_core.pyd (PyO3 bindings)
    ↓
Rust Core Library (this crate)
```

All functions are simple 1:1 wrappers that:
1. Accept Python types
2. Convert to Rust types
3. Perform operations in Rust
4. Convert results back to Python types
5. Handle errors gracefully

## Comparison to openhop

Similar to how openhop uses `openhop_core.pyd`:

- **openhop**: Complex app state, RPC, database operations, system integration
- **hello_core**: Simple demonstration of the same architectural pattern

Both use PyO3 to expose Rust functionality to Python with minimal overhead.
