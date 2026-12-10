"""Étape 3 — table stockée dans un fichier binaire.

Format (imposé par le sujet, documenté dans le README) :
  * fichier de données `<nom>.tbl` : les tuples les uns à la suite des autres,
    chaque attribut est un entier signé sur 4 octets, petit-boutiste
    (struct '<i'). Aucun en-tête : un tuple de A attributs occupe 4A octets
    et le tuple n°i (à partir de 0) commence à l'offset i * A * 4.
  * métadonnée `<nom>.tbl.meta` : un fichier texte contenant le nombre
    d'attributs A. Le nombre de tuples se déduit de la taille du fichier.

API choisie : objets fichiers binaires de Python (open(..., 'rb'/'wb'),
seek/read) + module struct pour (dé)sérialiser. C'est l'équivalent direct de
RandomAccessFile : lecture séquentielle ET accès direct par seek().
"""
from __future__ import annotations

import os
import struct
from typing import BinaryIO, Iterable, Optional

from .operateur import Operateur
from .tuple import Tuple

TAILLE_INT = 4  # octets par attribut


class TableDisque:

    def __init__(self, chemin: str, nb_att: Optional[int] = None):
        """Ouvre (nb_att=None : lu dans la métadonnée) ou décrit une table."""
        self.chemin = chemin
        if nb_att is None:
            with open(self.chemin_meta, "r", encoding="ascii") as f:
                nb_att = int(f.read().strip())
        if nb_att <= 0:
            raise ValueError("une table doit avoir au moins un attribut")
        self.nb_att = nb_att
        self.format = struct.Struct("<" + "i" * nb_att)  # un tuple complet
        self.lectures_directes = 0   # tuples relus par position (étape 6)

    # --- métadonnées --------------------------------------------------------
    @property
    def chemin_meta(self) -> str:
        return self.chemin + ".meta"

    @property
    def taille_tuple(self) -> int:
        """Taille d'un tuple en octets : 4A."""
        return self.nb_att * TAILLE_INT

    def offset(self, i: int) -> int:
        """offset(i) = i * A * 4."""
        return i * self.taille_tuple

    def nb_tuples(self) -> int:
        return os.path.getsize(self.chemin) // self.taille_tuple

    # --- écriture -----------------------------------------------------------
    @staticmethod
    def creer(chemin: str, nb_att: int,
              tuples: Iterable[Tuple] = ()) -> "TableDisque":
        """Crée (ou écrase) le fichier et y écrit les tuples donnés."""
        table = TableDisque(chemin, nb_att)
        with open(table.chemin_meta, "w", encoding="ascii") as f:
            f.write(str(nb_att))
        with open(chemin, "wb") as f:
            for t in tuples:
                f.write(table.encoder(t))
        return table

    @staticmethod
    def depuis_operateur(chemin: str, nb_att: int,
                         source: Operateur) -> "TableDisque":
        """Matérialise le flux d'un opérateur (ex. FullScanTableMemoire)."""
        def flux():
            source.open()
            try:
                while (t := source.next()) is not None:
                    yield t
            finally:
                source.close()
        return TableDisque.creer(chemin, nb_att, flux())

    def ajouter(self, t: Tuple) -> None:
        """Ajoute un tuple en fin de fichier."""
        with open(self.chemin, "ab") as f:
            f.write(self.encoder(t))

    # --- (dé)sérialisation --------------------------------------------------
    def encoder(self, t: Tuple) -> bytes:
        if len(t.att) != self.nb_att:
            raise ValueError(f"tuple de {len(t.att)} attributs, "
                             f"{self.nb_att} attendus")
        return self.format.pack(*t.att)

    def decoder(self, donnees: bytes, debut: int = 0) -> Tuple:
        """Reconstruit le tuple qui commence à l'octet `debut` de `donnees`."""
        return Tuple.depuis_liste(self.format.unpack_from(donnees, debut))

    # --- accès au fichier ---------------------------------------------------
    def ouvrir_lecture(self) -> BinaryIO:
        # buffering=0 : pas de tampon interne Python (8 Kio par défaut) ;
        # chaque read() de l'opérateur devient un appel système read, ce qui
        # rend le tampon de FullScanDisque seul responsable du regroupement.
        return open(self.chemin, "rb", buffering=0)

    def lire_tuple(self, f: BinaryIO, position: int) -> Tuple:
        """Accès direct : relit le tuple n°`position` (seek à son offset)."""
        f.seek(self.offset(position))
        donnees = f.read(self.taille_tuple)
        if donnees is None or len(donnees) != self.taille_tuple:
            raise IndexError(f"pas de tuple n°{position} dans {self.chemin}")
        self.lectures_directes += 1
        return self.decoder(donnees)

    def __str__(self) -> str:
        return f"TableDisque({os.path.basename(self.chemin)})"
