from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BaseProvider(ABC):
    """Base interface for municipal data providers."""

    @abstractmethod
    async def get_municipalities(self) -> list[dict[str, str]]:
        """Return a list of municipalities with their profile URLs."""

    @abstractmethod
    async def get_contact_record(self, municipality: dict[str, str]) -> dict[str, Any]:
        """Return a normalized contact record for a municipality."""
