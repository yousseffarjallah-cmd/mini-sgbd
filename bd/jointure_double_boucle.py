from typing import Optional

from .operateur import Operateur
from .tuple import Tuple


class JointureDoubleBoucle(Operateur):
    """Étape 2 — équi-jointure par boucles imbriquées (nested loop join).

    Résultat : attributs du tuple gauche puis attributs du tuple droit.
    Le protocole n'a pas de rewind() : pour recommencer le parcours de la
    source droite, on la ferme puis on la rouvre (open() remet nos scans au
    début, en mémoire comme sur disque).
    Coût : Ng x Nd comparaisons, et la source droite est parcourue Ng fois.
    """

    def __init__(self, op_gauche: Operateur, op_droite: Operateur,
                 colonne_gauche: int, colonne_droite: int):
        if colonne_gauche < 0 or colonne_droite < 0:
            raise ValueError("les colonnes de jointure doivent être >= 0")
        self.opg = op_gauche
        self.opd = op_droite
        self.cg = colonne_gauche
        self.cd = colonne_droite
        self.courant_g: Optional[Tuple] = None  # tuple gauche en cours
        self.comparaisons = 0                    # instrumentation

    def open(self) -> None:
        self.opg.open()
        self.opd.open()
        self.courant_g = None
        self.comparaisons = 0

    def next(self) -> Optional[Tuple]:
        while True:
            if self.courant_g is None:
                self.courant_g = self.opg.next()
                if self.courant_g is None:
                    return None          # gauche épuisée : fin de la jointure
            d = self.opd.next()
            if d is None:
                # droite épuisée : on la "rembobine" et on passe au gauche suivant
                self.opd.close()
                self.opd.open()
                self.courant_g = None
                continue
            self.comparaisons += 1
            if self.courant_g.att[self.cg] == d.att[self.cd]:
                return Tuple.concat(self.courant_g, d)

    def close(self) -> None:
        self.opg.close()
        self.opd.close()
        self.courant_g = None

    def __str__(self) -> str:
        return (f"JointureDoubleBoucle({self.opg}, {self.opd}, "
                f"G.A{self.cg}=D.A{self.cd})")
