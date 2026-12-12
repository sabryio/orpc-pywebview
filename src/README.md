# Clean Architecture Structure

This project follows **Clean Architecture** principles with clear separation of concerns across layers.

## Architecture Layers

```
src/
├── domain/           # Business logic & contracts (innermost layer)
│   ├── models/      # Pydantic data models
│   │   ├── enums.py         # Enumerations (BackendType)
│   │   ├── requests.py      # Request DTOs
│   │   └── responses.py     # Response DTOs (MessageResponse, etc.)
│   └── interfaces/  # Repository contracts
│       └── repositories.py  # Abstract interfaces (ICounterRepository, etc.)
│
├── application/      # Use cases & business rules
│   └── services/    # Application services
│       ├── message_service.py      # Message generation logic
│       ├── text_analysis_service.py # Text analysis logic
│       ├── math_service.py          # Mathematical calculations
│       └── system_service.py        # System information
│
├── infrastructure/   # External implementations (outermost layer)
│   ├── repositories/
│   │   ├── rust_repositories.py    # Rust-based implementations
│   │   └── python_repositories.py  # Python fallback implementations
│   ├── ui/
│   │   └── tray_icon.py            # System tray UI
│   └── container.py                # Dependency injection container
│
└── presentation/     # API/Controllers
    └── api.py       # WebView API controller
```

## Dependency Flow

```
Presentation → Application → Domain ← Infrastructure
     ↓                           ↑
     └──────── Container ────────┘
```

**Key Principle**: Dependencies point inward. Domain has no dependencies. Infrastructure depends on Domain interfaces.

## Design Patterns Used

### 1. **Dependency Injection**
- `DependencyContainer` provides concrete implementations
- Services receive dependencies through constructor injection
- Easy to swap implementations (Rust ↔ Python)

### 2. **Repository Pattern**
- Domain defines interfaces (`ICounterRepository`, `ITextAnalyzer`, etc.)
- Infrastructure provides implementations (`RustCounterRepository`, `PythonCounterRepository`)
- Business logic doesn't know about implementation details

### 3. **Strategy Pattern**
- Backend selection (Rust vs Python) handled at runtime
- Same interface, different implementations based on availability

### 4. **Service Layer**
- Application services orchestrate business operations
- Keep domain models pure, services handle workflows
- Single responsibility per service

## Models (Pydantic)

All data transfer objects use **Pydantic** for:
- **Type validation** - Runtime type checking
- **Serialization** - `.model_dump()` for JSON conversion
- **Documentation** - Self-documenting with type hints
- **Data integrity** - Ensures data consistency across layers

### Example Models

```python
class MessageResponse(BaseModel):
    message: str
    timestamp: str
    backend: BackendType
    count: int
    state: Optional[dict[str, Any]] = None
```

## How to Extend

### Adding a New Feature

1. **Domain Layer**: Define models and interface
   ```python
   # src/domain/interfaces/repositories.py
   class INewFeature(ABC):
       @abstractmethod
       def do_something(self) -> Result:
           pass
   ```

2. **Infrastructure Layer**: Implement for Rust and Python
   ```python
   # src/infrastructure/repositories/rust_repositories.py
   class RustNewFeature(INewFeature):
       def do_something(self) -> Result:
           return self._core.do_something()
   ```

3. **Application Layer**: Create service
   ```python
   # src/application/services/new_service.py
   class NewService:
       def __init__(self, feature: INewFeature):
           self._feature = feature
   ```

4. **Presentation Layer**: Expose via API
   ```python
   # src/presentation/api.py
   def new_endpoint(self) -> dict:
       response = self._new_service.do_something()
       return response.model_dump()
   ```

5. **Container**: Wire dependencies
   ```python
   # src/infrastructure/container.py
   def get_new_feature(self) -> INewFeature:
       if self.rust_available:
           return RustNewFeature(self._rust_core)
       return PythonNewFeature()
   ```

## Benefits

✅ **Testability** - Mock interfaces for unit testing  
✅ **Maintainability** - Clear boundaries between layers  
✅ **Flexibility** - Easy to swap implementations  
✅ **Type Safety** - Pydantic models catch errors early  
✅ **Scalability** - Add features without touching existing code  

## Running the App

```powershell
# Install dependencies
uv sync

# Run the application
python main.py
```

The `main.py` entry point initializes the DI container and wires everything together.
