"""Backend parity — the Rust core and the Python fallback must answer identically.

Both implementations sit behind the same domain interfaces and are chosen at
runtime by the container, so a difference between them is a bug the user sees
as soon as the Rust core is (or stops being) available. These tests pin the
two implementations to each other instead of to hard-coded numbers.
"""

import pytest

from src.infrastructure.container import DependencyContainer
from src.infrastructure.repositories.python_repositories import (
    PythonMathCalculator,
    PythonTextAnalyzer,
)
from tests.conftest import RUST_AVAILABLE

pytestmark = pytest.mark.skipif(not RUST_AVAILABLE, reason="Rust core not available")

TEXTS = ["", "hello world", "hello\n", "مرحبا", "a\nb\n", "one two two", "  padded  "]
NUMBERS = [[1.0], [1.0, 2.0], [1.0, 2.0, 3.0, 4.0], [0.0, 0.0, 0.0]]


@pytest.fixture(scope="module")
def container() -> DependencyContainer:
    return DependencyContainer()


@pytest.mark.parametrize("text", TEXTS)
def test_text_analysis_matches(container: DependencyContainer, text: str) -> None:
    assert container.get_text_analyzer().analyze(text) == PythonTextAnalyzer().analyze(text)


@pytest.mark.parametrize("numbers", NUMBERS)
def test_statistics_match(container: DependencyContainer, numbers: list[float]) -> None:
    assert container.get_math_calculator().calculate_stats(
        numbers
    ) == PythonMathCalculator().calculate_stats(numbers)


@pytest.mark.parametrize("n", [0, 1, 2, 10, 35, 93])
def test_fibonacci_matches(container: DependencyContainer, n: int) -> None:
    assert container.get_math_calculator().fibonacci(n) == PythonMathCalculator().fibonacci(n)


def test_fibonacci_ceiling_matches(container: DependencyContainer) -> None:
    with pytest.raises(ValueError, match="too large"):
        PythonMathCalculator().fibonacci(94)
    with pytest.raises(ValueError, match="too large"):
        container.get_math_calculator().fibonacci(94)


def test_system_info_reports_python_version_on_both_backends(
    container: DependencyContainer,
) -> None:
    info = container.get_system_info_provider().get_system_info()
    assert info.python_version
