"""Étape 7 (facultative) — optimiseur simplifié par réécriture de l'arbre.

Le catalogue enregistre les index disponibles : (fichier de table, attribut)
-> IndexHachage. L'optimiseur parcourt récursivement l'arbre d'opérateurs et
remplace chaque JointureDoubleBoucle dont un côté est DIRECTEMENT un
FullScanDisque d'une table indexée sur l'attribut de jointure par une
JointureIndex (l'autre côté devient la relation externe). Le format du
résultat (gauche puis droite) est conservé.
Choix « pertinent » : si les deux côtés sont indexés, on prend comme
relation interne la plus grande table (la plus petite est parcourue).
Les autres opérateurs sont reconstruits à l'identique avec leurs enfants
optimisés.
"""
from __future__ import annotations

from typing import Optional

from .filtre_egalite import FiltreEgalite
from .full_scan_disque import FullScanDisque
from .index_hachage import IndexHachage
from .jointure_double_boucle import JointureDoubleBoucle
from .jointure_index import JointureIndex
from .jointure_tri_fusion import JointureTriFusion
from .operateur import Operateur
from .projection import Projection


class Catalogue:
    def __init__(self):
        self.index: dict[tuple[str, int], IndexHachage] = {}

    def enregistrer(self, idx: IndexHachage) -> None:
        self.index[(idx.table.chemin, idx.attribut)] = idx

    def chercher(self, op: Operateur, colonne: int) -> Optional[IndexHachage]:
        if isinstance(op, FullScanDisque):
            return self.index.get((op.table.chemin, colonne))
        return None


class Optimiseur:
    def __init__(self, catalogue: Catalogue):
        self.catalogue = catalogue
        self.reecritures: list[str] = []

    def optimiser(self, op: Operateur) -> Operateur:
        if isinstance(op, JointureDoubleBoucle):
            g, d = self.optimiser(op.opg), self.optimiser(op.opd)
            idx_d = self.catalogue.chercher(d, op.cd)
            idx_g = self.catalogue.chercher(g, op.cg)
            if idx_d and idx_g:   # les deux indexés : interne = la plus grande
                if idx_g.table.nb_tuples() > idx_d.table.nb_tuples():
                    idx_d = None
                else:
                    idx_g = None
            if idx_d:
                nouv = JointureIndex(g, idx_d, op.cg)
            elif idx_g:
                nouv = JointureIndex(d, idx_g, op.cd, interne_a_gauche=True)
            else:
                return JointureDoubleBoucle(g, d, op.cg, op.cd)
            self.reecritures.append(f"{op}  =>  {nouv}")
            return nouv
        if isinstance(op, FiltreEgalite):
            return FiltreEgalite(self.optimiser(op.s), op.att, op.test)
        if isinstance(op, Projection):
            return Projection(self.optimiser(op.s), op.indices)
        if isinstance(op, JointureIndex):
            return JointureIndex(self.optimiser(op.ope), op.index, op.ce,
                                 op.interne_a_gauche)
        if isinstance(op, JointureTriFusion):
            return JointureTriFusion(self.optimiser(op.opg), self.optimiser(op.opd),
                                     op.cg, op.cd)
        return op  # feuilles (scans) et opérateurs inconnus : inchangés
