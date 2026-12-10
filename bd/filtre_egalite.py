from typing import Optional

from .operateur import Operateur
from .tuple import Tuple


class FiltreEgalite(Operateur):

    def __init__(self, source: Operateur, attribut: int, valeur: int):
        self.s = source
        self.att = attribut
        self.test = valeur

    def next(self) -> Optional[Tuple]:
        while (res := self.s.next()) is not None:
            if res.att[self.att] == self.test:
                return res
        return None

    def open(self) -> None:
        self.s.open()

    def close(self) -> None:
        self.s.close()

    def __str__(self) -> str:
        return f"FiltreEgalite({self.s}, ATT{self.att}={self.test})"
