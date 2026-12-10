import random

from .tuple import Tuple


class TableMemoire:

    nb_tables = 0  # compteur partagé (équivalent du champ static Java)

    def __init__(self, nb_att: int):
        self.nb_att = nb_att
        self.valeurs: list[Tuple] = []
        self.name = f"Table {TableMemoire.nb_tables}"
        TableMemoire.nb_tables += 1

    def randomize(self, nb_lignes: int, max_valeur: int = 10) -> None:
        """Ajoute nb_lignes tuples aléatoires, valeurs dans [0, max_valeur[.

        Ajout : le paramètre max_valeur (10 par défaut, comme le code fourni)
        permet de régler la sélectivité des jointures dans les expériences.
        """
        for _ in range(nb_lignes):
            t = Tuple(self.nb_att)
            for j in range(self.nb_att):
                t.att[j] = random.randrange(max_valeur)
            self.valeurs.append(t)

    def ajouter(self, valeurs: list[int]) -> None:
        """Ajoute un tuple donné explicitement (utile pour les tests)."""
        if len(valeurs) != self.nb_att:
            raise ValueError(f"{len(valeurs)} valeurs pour {self.nb_att} attributs")
        self.valeurs.append(Tuple.depuis_liste(valeurs))

    def __str__(self) -> str:
        return self.name
