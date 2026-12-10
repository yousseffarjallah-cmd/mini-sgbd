from typing import Optional, Sequence

from .operateur import Operateur
from .tuple import Tuple


class Projection(Operateur):
    """Étape 1 — projection (sans DISTINCT : les doublons sont conservés).

    Pour chaque tuple de la source, construit un NOUVEAU tuple ne contenant
    que les attributs d'indices `indices`, dans l'ordre demandé.
    Exemple : [12, 4, 8, 25] projeté sur [0, 2] -> [12, 8].
    La source n'est connue que par son interface open/next/close : la
    projection fonctionne donc aussi bien sur un scan mémoire que disque.
    """

    def __init__(self, source: Operateur, indices: Sequence[int]):
        indices = list(indices)
        if not indices:
            raise ValueError("une projection doit conserver au moins un attribut")
        if any(not isinstance(i, int) or i < 0 for i in indices):
            raise ValueError(f"indices d'attributs invalides : {indices} "
                             "(entiers >= 0 attendus)")
        self.s = source
        self.indices = indices

    def open(self) -> None:
        self.s.open()

    def next(self) -> Optional[Tuple]:
        t = self.s.next()
        if t is None:
            return None
        # nouveau tuple : on ne modifie jamais le tuple de la source
        return Tuple.depuis_liste([t.att[i] for i in self.indices])

    def close(self) -> None:
        self.s.close()

    def __str__(self) -> str:
        return f"Projection({self.s}, {self.indices})"
