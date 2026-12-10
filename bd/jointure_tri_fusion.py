"""Étape 6 bis (facultative) — jointure par tri-fusion (sort-merge join).

1. Préparation : chaque source est lue une fois et triée sur sa clé de
   jointure (ici en mémoire avec sorted ; un vrai SGBD ferait un tri
   externe par runs + fusion si la relation ne tient pas en mémoire).
   Aucun index n'est nécessaire ; un index ordonné (B+) ou une source déjà
   triée permettrait de sauter cette phase.
2. Fusion : deux curseurs avancent en parallèle ; quand les clés sont
   égales, on produit le produit cartésien des deux « paquets » de tuples
   portant cette clé (gestion des clés répétées).
Coût : O(Ng log Ng + Nd log Nd) pour le tri + O(Ng + Nd + résultat) pour la
fusion, contre O(Ng x Nd) pour la double boucle.
"""
from __future__ import annotations

from typing import Optional

from .operateur import Operateur
from .tuple import Tuple


class JointureTriFusion(Operateur):

    def __init__(self, op_gauche: Operateur, op_droite: Operateur,
                 colonne_gauche: int, colonne_droite: int):
        if colonne_gauche < 0 or colonne_droite < 0:
            raise ValueError("les colonnes de jointure doivent être >= 0")
        self.opg, self.opd = op_gauche, op_droite
        self.cg, self.cd = colonne_gauche, colonne_droite
        self.g: list[Tuple] = []
        self.d: list[Tuple] = []
        self.ig = self.id = 0               # curseurs de fusion
        self.resultats: list[Tuple] = []    # paquet courant de résultats
        self.ir = 0
        self.ouvert = False

    @staticmethod
    def _lire_trie(op: Operateur, col: int) -> list[Tuple]:
        op.open()
        try:
            tuples = []
            while (t := op.next()) is not None:
                tuples.append(t)
        finally:
            op.close()
        return sorted(tuples, key=lambda t: t.att[col])

    def open(self) -> None:
        self.g = self._lire_trie(self.opg, self.cg)
        self.d = self._lire_trie(self.opd, self.cd)
        self.ig = self.id = 0
        self.resultats, self.ir = [], 0     # paquet courant de résultats
        self.ouvert = True

    def next(self) -> Optional[Tuple]:
        if not self.ouvert:
            raise RuntimeError("next() appelé avant open()")
        while self.ir >= len(self.resultats):
            if not self._paquet_suivant():
                return None
        t = self.resultats[self.ir]
        self.ir += 1
        return t

    def _paquet_suivant(self) -> bool:
        """Avance jusqu'à la prochaine clé commune et prépare ses résultats."""
        g, d = self.g, self.d
        while self.ig < len(g) and self.id < len(d):
            kg, kd = g[self.ig].att[self.cg], d[self.id].att[self.cd]
            if kg < kd:
                self.ig += 1
            elif kg > kd:
                self.id += 1
            else:
                fg = self.ig
                while fg < len(g) and g[fg].att[self.cg] == kg:
                    fg += 1
                fd = self.id
                while fd < len(d) and d[fd].att[self.cd] == kd:
                    fd += 1
                self.resultats = [Tuple.concat(a, b)
                                  for a in g[self.ig:fg] for b in d[self.id:fd]]
                self.ir = 0
                self.ig, self.id = fg, fd
                return True
        return False

    def close(self) -> None:
        self.g, self.d, self.resultats = [], [], []
        self.ig = self.id = self.ir = 0
        self.ouvert = False

    def __str__(self) -> str:
        return (f"JointureTriFusion({self.opg}, {self.opd}, "
                f"G.A{self.cg}=D.A{self.cd})")
