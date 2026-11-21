# Hello World Desktop App

A desktop application demonstrating clean architecture with React, Python, and Rust:

- **Clean Architecture** - Layered design with Pydantic models
- **React + TypeScript** - Modern frontend with Vite
- **Python Backend** - Type-safe API with dependency injection
- **Rust Core (PyO3)** - High-performance operations (optional)
- **pywebview** - Cross-platform webview window
- **pystray** - System tray integration
- **Task** - Unified build automation

## Features

- ✨ Modern web UI with gradient background
- 🏗️ **Clean Architecture** with Pydantic models
- 🐍 Python backend with dependency injection
- 🦀 **Rust core for 10-100x performance boost**
- 📱 System tray icon with menu
- 🔔 Desktop notifications
- 💬 Bidirectional JavaScript ↔ Python communication
- ⚙️ Task-based build system

## Quick Start

```bash
# Install Task (if not installed)
# Windows: choco install go-task
# Or download from: https://taskfile.dev/installation/

# Install dependencies
task install

# Build everything and run
task dev

# Or just run (if already built)
task run
```

## Available Tasks

View all available tasks:

```bash
task --list
```

Common tasks:

```bash
# Development
task dev              # Build and run
task run              # Run without rebuilding
task watch            # Watch frontend for changes

# Building
task build            # Build all components
task build:rust       # Build Rust core only
task build:frontend   # Build frontend only
task build:exe        # Build standalone .exe

# Code Quality
task typecheck        # Type check all code
task lint             # Run linters
task format           # Format all code
task test             # Run tests

# Maintenance
task clean            # Clean all build artifacts

# Utilities
task check            # Check if tools are installed
task info             # Show project information
```

## Installation & Setup

### Prerequisites

- **Python 3.9+** with uv ([Install uv](https://docs.astral.sh/uv/getting-started/installation/))
- **Rust** (optional, for performance) ([Install from rustup.rs](https://rustup.rs/))
- **Bun** (for frontend) ([Install from bun.sh](https://bun.sh/))
- **Task** (build automation) ([Install from taskfile.dev](https://taskfile.dev/installation/))

### Quick Setup

```bash
# Install all dependencies
task install

# Build everything
task build

# Run the app
task dev
```

## How It Works

1. **WebView Window**: Uses `pywebview` to create a native window with HTML/CSS/JS content
2. **Python API**: The `Api` class is exposed to JavaScript via `pywebview.api`
3. **Rust Core**: Performance-critical operations delegated to Rust via PyO3 bindings
4. **Tray Icon**: `pystray` creates a system tray icon with a menu
5. **Communication**: JavaScript ↔ Python ↔ Rust bidirectional communication

## Architecture

### Clean Architecture Layers

```
src/
├── domain/           # Business logic & models (innermost)
│   ├── models/      # Pydantic data models
│   └── interfaces/  # Repository contracts (ABC)
├── application/      # Use cases & services
│   └── services/    # Business logic orchestration
├── infrastructure/   # External implementations (outermost)
│   ├── repositories/ # Rust/Python implementations
│   ├── ui/          # System tray integration
│   └── container.py # Dependency injection
└── presentation/     # API controllers
    └── api.py       # WebView API

See src/README.md for detailed architecture documentation.
```

### System Architecture

```
┌─────────────────────────────────────┐
│  React + TypeScript + Vite          │  ← Frontend
│  (Built to dist/)                   │
├─────────────────────────────────────┤
│  PyWebView Bridge                   │  ← React ↔ Python
│  window.pywebview.api               │
├─────────────────────────────────────┤
│  Presentation Layer (API)           │  ← Controllers
│  • Type-safe endpoints              │
│  • Pydantic serialization           │
├─────────────────────────────────────┤
│  Application Layer (Services)       │  ← Business Logic
│  • MessageService                   │
│  • MathService                      │
│  • TextAnalysisService              │
├─────────────────────────────────────┤
│  Infrastructure Layer               │  ← Implementations
│  • RustRepository (fast)            │
│  • PythonRepository (fallback)      │
│  • DependencyContainer (DI)         │
├─────────────────────────────────────┤
│  Domain Layer                       │  ← Core Models
│  • Pydantic models                  │
│  • Repository interfaces (ABC)      │
└─────────────────────────────────────┘
```

## Performance Comparison

When Rust core is built and available:

| Operation     | Pure Python | With Rust | Speedup   |
| ------------- | ----------- | --------- | --------- |
| Fibonacci(35) | ~150ms      | ~0.1ms    | **1500x** |
| Text Analysis | ~5ms        | ~0.05ms   | **100x**  |
| JSON Parsing  | ~2ms        | ~0.5ms    | **4x**    |
| Statistics    | ~3ms        | ~0.2ms    | **15x**   |

_Times are approximate and vary by system_

## Key Concepts from openhop

This example demonstrates the same architectural patterns used in openhop:

1. **PyO3 Bindings**: Rust extension module via PyO3 (like `openhop_core.pyd`)
2. **API Class Pattern**: Backend logic exposed through a class (like `AvatarControlApi`)
3. **HTML UI**: Full web stack for the UI (like openhop's `src/ui/`)
4. **System Tray**: Background presence with tray icon (like `openhop_tray.py`)
5. **Threading**: Tray icon runs in a separate daemon thread
6. **Notifications**: Desktop notifications via tray icon
7. **Performance**: Critical paths optimized in Rust, exposed to Python

## Project Structure

```
hello_world_example/
├── src/                    # Clean Architecture layers
│   ├── domain/            # Business models & interfaces
│   │   ├── models/       # Pydantic models
│   │   └── interfaces/   # Repository contracts
│   ├── application/       # Use cases & services
│   │   └── services/
│   ├── infrastructure/    # External implementations
│   │   ├── repositories/ # Rust/Python repos
│   │   ├── ui/          # Tray icon
│   │   └── container.py # Dependency injection
│   └── presentation/      # API controllers
│       └── api.py
├── frontend/               # React + TypeScript
│   ├── src/
│   │   ├── App.tsx        # Main component
│   │   └── main.tsx       # Entry point
│   └── package.json
├── rust_core/              # Rust extension module
│   ├── src/lib.rs         # PyO3 bindings
│   └── Cargo.toml
├── dist/                   # Built frontend (generated)
├── main.py                 # Entry point
├── Taskfile.yml            # Build automation
└── pyproject.toml          # Python dependencies
```

## Key Files

- **Taskfile.yml**: Build automation (replaces PowerShell scripts)
- **src/**: Clean architecture implementation
  - **domain/models/responses.py**: Pydantic response models
  - **domain/interfaces/repositories.py**: Repository contracts
  - **application/services/**: Business logic services
  - **infrastructure/container.py**: Dependency injection
  - **presentation/api.py**: WebView API controller
- **frontend/src/App.tsx**: React component with TypeScript
- **main.py**: Entry point, initializes DI and starts app
- **rust_core/src/lib.rs**: High-performance Rust functions
- **hello_core.pyd**: Compiled Rust extension (generated)

## Next Steps

To extend this application:

1. **Add new features** - Follow clean architecture patterns in `src/README.md`
2. **Database integration** - Add repository for SQLite/PostgreSQL
3. **More Rust functions** - Extend `rust_core/src/lib.rs` for I/O, networking
4. **Window management** - Frameless window, custom title bar
5. **Settings persistence** - Add configuration service
6. **Auto-update** - Implement update checking and installation

## Troubleshooting

**"Rust core not found"**

```bash
task build:rust
```

**"Task not found"**

- Install Task: https://taskfile.dev/installation/
- Windows: `choco install go-task`

**"cargo not found"**

- Install Rust from https://rustup.rs/

**"bun not found"**

- Install bun from https://bun.sh/

**"uv not found"**

```powershell
irm https://astral.sh/uv/install.ps1 | iex
```

## Build for Distribution

Package as a standalone executable:

```bash
task build:exe
```

This creates `hello-world.exe` that bundles:

- ✅ Python runtime embedded
- ✅ All dependencies (pywebview, pystray, etc.)
- ✅ React frontend
- ✅ Rust core (if available)
- ✅ **No Python installation needed!**

Simply distribute the `.exe` file.
