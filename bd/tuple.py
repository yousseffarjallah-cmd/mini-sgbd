from __future__ import annotations

from typing import Iterable


class Tuple:

    def __init__(self, nb_att: int):
        self.att = [0] * nb_att

    # --- Ajouts (étapes 1 à 3) -------------------------------------------
    # Ces méthodes utilitaires ne changent pas la représentation (un tableau
    # d'entiers att) : elles évitent de dupliquer du code dans les opérateurs
    # et rendent les tests lisibles (comparaison par valeur).

    @staticmethod
    def depuis_liste(valeurs: Iterable[int]) -> "Tuple":
        """Construit un tuple à partir d'une liste d'entiers."""
        valeurs = list(valeurs)
        t = Tuple(len(valeurs))
        t.att = valeurs
        return t

    @staticmethod
    def concat(gauche: "Tuple", droite: "Tuple") -> "Tuple":
        """Tuple résultat d'une jointure : attributs gauches puis droits."""
        return Tuple.depuis_liste(gauche.att + droite.att)

    def __eq__(self, autre: object) -> bool:
        return isinstance(autre, Tuple) and self.att == autre.att

    # Objet mutable comparé par valeur : il n'est donc volontairement PAS
    # hachable (un hash qui change avec att corromprait set/dict). Pour
    # compter ou ensembler des tuples, utiliser tuple(t.att).
    __hash__ = None  # type: ignore[assignment]

    def __repr__(self) -> str:
        return f"Tuple({self.att})"

    def __str__(self) -> str:
        return "".join(f"A{i} : {v} " for i, v in enumerate(self.att))
