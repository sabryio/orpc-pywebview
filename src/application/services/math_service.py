"""Mathematical calculation service."""

import time

from ...domain.interfaces import IMathCalculator
from ...domain.models import BackendType, FibonacciResponse, StatisticsResponse


class MathService:
    """Service for mathematical calculations."""
    
    def __init__(self, calculator: IMathCalculator, backend_type: BackendType):
        self._calculator = calculator
        self._backend_type = backend_type
    
    def calculate_fibonacci(self, n: int) -> FibonacciResponse:
        """Calculate nth Fibonacci number with timing.
        
        Args:
            n: Fibonacci sequence position
            
        Returns:
            FibonacciResponse with result and timing
        """
        start = time.perf_counter()
        result = self._calculator.fibonacci(n)
        elapsed_ms = (time.perf_counter() - start) * 1000
        
        return FibonacciResponse(
            result=result,
            time_ms=elapsed_ms,
            backend=self._backend_type
        )
    
    def calculate_statistics(self, numbers: list[float]) -> StatisticsResponse:
        """Calculate statistics for a list of numbers.
        
        Args:
            numbers: List of numbers to analyze
            
        Returns:
            StatisticsResponse with statistical analysis
        """
        stats = self._calculator.calculate_stats(numbers)
        return StatisticsResponse(
            stats=stats,
            backend=self._backend_type
        )
