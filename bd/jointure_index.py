"""Étape 6 — jointure par index (index nested loop join)."""
from __future__ import annotations

from typing import Optional

from .index_hachage import IndexHachage
from .operateur import Operateur
from .tuple import Tuple


class JointureIndex(Operateur):
    """Pour chaque tuple de la relation externe (un Operateur quelconque) :
    lire sa clé, la chercher dans l'index de la relation interne, relire
    par accès direct les tuples internes aux positions trouvées et produire
    les concaténations. La relation interne n'est jamais parcourue en entier.

    Ordre des attributs du résultat : externe puis interne par défaut ;
    avec interne_a_gauche=True : interne puis externe (utilisé par
    l'optimiseur quand l'index est sur la table de GAUCHE d'une jointure,
    pour conserver le format « gauche puis droite »).

    Si l'index n'est pas encore construit, open() le construit : ce coût
    fait alors partie du coût de la jointure.
    """

    def __init__(self, op_externe: Operateur, index_interne: IndexHachage,
                 colonne_externe: int, interne_a_gauche: bool = False):
        if colonne_externe < 0:
            raise ValueError("la colonne de jointure doit être >= 0")
        self.ope = op_externe
        self.index = index_interne
        self.ce = colonne_externe
        self.interne_a_gauche = interne_a_gauche
        self.f = None
        self.courant: Optional[Tuple] = None
        self.positions: list[int] = []
        self.i = 0
        self.recherches = 0
        self.tuples_internes_lus = 0

    def open(self) -> None:
        self.close()                 # open() sans close() : pas de fuite de fichier
        self.index.assurer_a_jour()  # construit ou reconstruit si périmé
        self.ope.open()
        try:
            self.f = self.index.table.ouvrir_lecture()
        except Exception:
            self.ope.close()         # on ne laisse pas l'externe ouvert
            raise
        self.courant = None
        self.positions, self.i = [], 0
        self.recherches = 0
        self.tuples_internes_lus = 0

    def next(self) -> Optional[Tuple]:
        if self.f is None:
            raise RuntimeError("next() appelé avant open()")
        while self.i >= len(self.positions):      # plus de correspondant en attente
            self.courant = self.ope.next()
            if self.courant is None:
                return None
            self.positions = self.index.rechercher(self.courant.att[self.ce])
            self.i = 0
            self.recherches += 1
        interne = self.index.table.lire_tuple(self.f, self.positions[self.i])
        self.i += 1
        self.tuples_internes_lus += 1
        if self.interne_a_gauche:
            return Tuple.concat(interne, self.courant)
        return Tuple.concat(self.courant, interne)

    def close(self) -> None:
        self.ope.close()
        if self.f is not None:
            self.f.close()
            self.f = None
        self.courant = None
        self.positions, self.i = [], 0

    def __str__(self) -> str:
        return (f"JointureIndex({self.ope}, {self.index}, "
                f"E.A{self.ce}=I.A{self.index.attribut})")
