"""Étape 3 — table stockée dans un fichier binaire.

Format (imposé par le sujet, documenté dans le README) :
  * fichier de données `<nom>.tbl` : les tuples les uns à la suite des autres,
    chaque attribut est un entier signé sur 4 octets, gros-boutiste
    (struct '>i', « ordre réseau », celui de RandomAccessFile/DataOutputStream
    en Java : un fichier écrit par la version Java se relit tel quel en
    Python). Aucun en-tête : un tuple de A attributs occupe 4A octets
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
ORDRE_OCTETS = ">"  # gros-boutiste, comme Java ; "<" donnerait du petit-boutiste
INT_MIN, INT_MAX = -2**31, 2**31 - 1


class TableDisque:

    def __init__(self, chemin: str, nb_att: Optional[int] = None):
        """Ouvre (nb_att=None : lu dans la métadonnée) ou décrit une table."""
        self.chemin = chemin
        if nb_att is None:
            try:
                with open(self.chemin_meta, "r", encoding="ascii") as f:
                    nb_att = int(f.read().strip())
            except (OSError, ValueError) as e:
                raise IOError(f"métadonnée illisible : {self.chemin_meta} ({e})") from e
        if nb_att <= 0:
            raise ValueError("une table doit avoir au moins un attribut")
        self.nb_att = nb_att
        self.format = struct.Struct(ORDRE_OCTETS + "i" * nb_att)  # un tuple complet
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
        taille = os.path.getsize(self.chemin)
        if taille % self.taille_tuple != 0:
            raise IOError(f"{self.chemin} : {taille} octets, ce n'est pas un "
                          f"multiple de {self.taille_tuple} (fichier tronqué ?)")
        return taille // self.taille_tuple

    def signature(self) -> tuple:
        """(taille, date de modification) du fichier : change dès qu'on y écrit.
        Sert aux index à détecter qu'ils sont périmés."""
        st = os.stat(self.chemin)
        return (st.st_size, st.st_mtime_ns)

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
        self.ajouter_plusieurs([t])

    def ajouter_plusieurs(self, tuples: Iterable[Tuple]) -> None:
        """Ajoute plusieurs tuples en fin de fichier avec une seule ouverture.
        Tout est encodé (donc validé) avant d'écrire : si un tuple est
        invalide, rien n'est écrit."""
        donnees = b"".join(self.encoder(t) for t in tuples)
        with open(self.chemin, "ab") as f:
            f.write(donnees)

    # --- (dé)sérialisation --------------------------------------------------
    def encoder(self, t: Tuple) -> bytes:
        if len(t.att) != self.nb_att:
            raise ValueError(f"tuple de {len(t.att)} attributs, "
                             f"{self.nb_att} attendus")
        try:
            return self.format.pack(*t.att)
        except struct.error as e:
            raise ValueError(f"valeur hors de [{INT_MIN}, {INT_MAX}] dans "
                             f"{t.att}") from e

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
