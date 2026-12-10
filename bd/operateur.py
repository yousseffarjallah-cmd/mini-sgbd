from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from .tuple import Tuple


class Operateur(ABC):
    """Interface commune à tous les opérateurs (modèle itérateur open/next/close)."""

    @abstractmethod
    def next(self) -> Optional[Tuple]:
        ...

    @abstractmethod
    def open(self) -> None:
        ...

    @abstractmethod
    def close(self) -> None:
        ...
