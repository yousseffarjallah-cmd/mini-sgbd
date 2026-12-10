"""Étape 5 — index par hachage en mémoire sur un attribut d'une TableDisque.

Représentation des positions : le NUMÉRO du tuple dans le fichier (0, 1, 2…),
utilisé partout de façon cohérente ; l'offset en octets s'en déduit par
TableDisque.offset(i) = i * A * 4 au moment de relire le tuple.
"""
from __future__ import annotations

import time
from typing import Optional

from .full_scan_disque import FullScanDisque
from .operateur import Operateur
from .table_disque import TableDisque
from .tuple import Tuple


class IndexHachage:

    def __init__(self, table: TableDisque, attribut: int, taille_bloc: int = 100):
        if not 0 <= attribut < table.nb_att:
            raise ValueError(f"attribut {attribut} hors de [0, {table.nb_att}[")
        self.table = table
        self.attribut = attribut
        self.taille_bloc = taille_bloc
        self.index: dict[int, list[int]] = {}
        self.construit = False
        self._signature = None   # état du fichier au moment de la construction
        # coût de construction (à prendre en compte dans l'analyse, étape 6)
        self.tuples_parcourus = 0
        self.blocs_construction = 0
        self.temps_construction = 0.0
        self.recherches = 0

    def construire(self) -> "IndexHachage":
        """Un seul parcours séquentiel de la table (par blocs)."""
        debut = time.perf_counter()
        self.index = {}
        signature = self.table.signature()   # avant le parcours
        scan = FullScanDisque(self.table, self.taille_bloc)
        scan.open()
        position = 0
        while (t := scan.next()) is not None:
            self.index.setdefault(t.att[self.attribut], []).append(position)
            position += 1
        scan.close()
        self.tuples_parcourus = scan.tuples_decodes
        self.blocs_construction = scan.blocs_charges
        self.temps_construction = time.perf_counter() - debut
        self.construit = True
        self._signature = signature
        return self

    def est_perime(self) -> bool:
        """Vrai si le fichier a changé depuis la construction (ex. ajout d'un
        tuple) : les positions de l'index ne sont alors plus fiables."""
        return self.construit and self.table.signature() != self._signature

    def assurer_a_jour(self) -> bool:
        """Construit l'index s'il n'existe pas ou s'il est périmé. Renvoie True
        si une (re)construction a eu lieu : son coût fait alors partie du
        coût de l'opérateur qui l'a demandée."""
        if not self.construit or self.est_perime():
            self.construire()
            return True
        return False

    def rechercher(self, valeur: int) -> list[int]:
        """Recherche par égalité : positions des tuples (liste vide si absente).
        Renvoie une COPIE : modifier le résultat ne peut pas corrompre l'index."""
        if not self.construit:
            raise RuntimeError("index non construit : appeler construire()")
        self.recherches += 1
        return list(self.index.get(valeur, ()))

    def nb_cles(self) -> int:
        return len(self.index)

    def __str__(self) -> str:
        return f"IndexHachage({self.table}, A{self.attribut})"


class RechercheIndex(Operateur):
    """Sélection par égalité via l'index (équivalent indexé de
    FullScanDisque + FiltreEgalite) : seuls les tuples trouvés sont relus."""

    def __init__(self, index: IndexHachage, valeur: int):
        self.index = index
        self.valeur = valeur
        self.f = None
        self.positions: list[int] = []
        self.i = 0

    def open(self) -> None:
        self.close()                 # open() sans close() : pas de fuite de fichier
        self.index.assurer_a_jour()  # construit ou reconstruit si périmé
        self.f = self.index.table.ouvrir_lecture()
        self.positions = self.index.rechercher(self.valeur)
        self.i = 0

    def next(self) -> Optional[Tuple]:
        if self.f is None:
            raise RuntimeError("next() appelé avant open()")
        if self.i >= len(self.positions):
            return None
        t = self.index.table.lire_tuple(self.f, self.positions[self.i])
        self.i += 1
        return t

    def close(self) -> None:
        if self.f is not None:
            self.f.close()
            self.f = None
        self.positions, self.i = [], 0

    def __str__(self) -> str:
        return f"RechercheIndex({self.index}, ={self.valeur})"
