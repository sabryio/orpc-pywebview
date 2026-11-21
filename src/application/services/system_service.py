"""System information service."""

from ...domain.interfaces import ISystemInfoProvider
from ...domain.models import SystemInfo


class SystemService:
    """Service for system information."""
    
    def __init__(self, system_info_provider: ISystemInfoProvider):
        self._provider = system_info_provider
    
    def get_system_info(self) -> SystemInfo:
        """Get system information.
        
        Returns:
            SystemInfo with OS, architecture, and version details
        """
        return self._provider.get_system_info()
