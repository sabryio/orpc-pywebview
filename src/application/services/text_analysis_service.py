"""Text analysis service."""

from ...domain.interfaces import ITextAnalyzer
from ...domain.models import BackendType, TextAnalysisResponse


class TextAnalysisService:
    """Service for text analysis operations."""
    
    def __init__(self, text_analyzer: ITextAnalyzer, backend_type: BackendType):
        self._analyzer = text_analyzer
        self._backend_type = backend_type
    
    def analyze_text(self, text: str) -> TextAnalysisResponse:
        """Analyze text and return statistics.
        
        Args:
            text: Text to analyze
            
        Returns:
            TextAnalysisResponse with analysis results
        """
        analysis = self._analyzer.analyze(text)
        return TextAnalysisResponse(
            analysis=analysis,
            backend=self._backend_type
        )
