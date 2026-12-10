from typing import Optional

from .operateur import Operateur
from .table_memoire import TableMemoire
from .tuple import Tuple


class FullScanTableMemoire(Operateur):

    def __init__(self, r: TableMemoire):
        self.r = r
        self.position = 0

    def open(self) -> None:
        self.position = 0

    def next(self) -> Optional[Tuple]:
        if self.position < len(self.r.valeurs):
            t = self.r.valeurs[self.position]
            self.position += 1
            return t
        return None

    def close(self) -> None:
        pass

    def __str__(self) -> str:
        return f"FullScan({self.r})"
