"""Étapes 3 et 4 — parcours séquentiel d'une TableDisque, lecture par blocs."""
from __future__ import annotations

from typing import BinaryIO, Optional

from .operateur import Operateur
from .table_disque import TableDisque
from .tuple import Tuple


class FullScanDisque(Operateur):
    """Parcours séquentiel avec un tampon de `taille_bloc` tuples.

    Fonctionnement : quand le tampon est consommé, on charge le groupe
    suivant de taille_bloc tuples (une seule lecture de taille_bloc * 4A
    octets). Le dernier bloc peut être plus petit.

    Compteurs (cumulés sur toute la vie de l'opérateur, y compris à travers
    les réouvertures — utile pour voir le coût d'une source parcourue
    plusieurs fois par une jointure ; reset_compteurs() les remet à zéro) :
      * appels_next     : appels à next() par le consommateur (y compris
                          l'appel final qui renvoie None) ;
      * tuples_decodes  : tuples reconstruits (désérialisés) depuis les
                          octets lus ;
      * blocs_charges   : chargements effectifs d'un groupe de tuples dans
                          le tampon (une lecture qui ne renvoie rien en fin
                          de fichier n'est pas comptée) ;
      * octets_lus      : volume de données lu (§4.4).
    Le décodage est paresseux : les octets d'un bloc sont gardés bruts et
    un tuple n'est reconstruit que lorsqu'il est demandé par next().
    """

    def __init__(self, table: TableDisque, taille_bloc: int = 1):
        if taille_bloc < 1:
            raise ValueError("taille_bloc doit être >= 1")
        self.table = table
        self.taille_bloc = taille_bloc
        self.f: Optional[BinaryIO] = None
        self.tampon = b""
        self.pos_tampon = 0      # offset (octets) du prochain tuple du tampon
        self.reset_compteurs()

    def reset_compteurs(self) -> None:
        self.appels_next = 0
        self.tuples_decodes = 0
        self.blocs_charges = 0
        self.octets_lus = 0

    def open(self) -> None:
        if self.f is not None:      # open() sans close() : on repart du début
            self.f.close()
        self.f = self.table.ouvrir_lecture()
        self.tampon = b""
        self.pos_tampon = 0

    def _charger_bloc(self) -> bool:
        """Charge le bloc suivant ; False si la fin du fichier est atteinte."""
        taille = self.taille_bloc * self.table.taille_tuple
        donnees = self.f.read(taille)
        if not donnees:
            return False
        # en lecture brute, read() peut renvoyer moins que demandé : on complète
        while len(donnees) < taille and (suite := self.f.read(taille - len(donnees))):
            donnees += suite
        if len(donnees) % self.table.taille_tuple != 0:
            raise IOError(f"{self.table.chemin} : tuple tronqué en fin de fichier")
        self.tampon = donnees
        self.pos_tampon = 0
        self.blocs_charges += 1
        self.octets_lus += len(donnees)
        return True

    def next(self) -> Optional[Tuple]:
        if self.f is None:
            raise RuntimeError("next() appelé avant open()")
        self.appels_next += 1
        if self.pos_tampon >= len(self.tampon):   # tampon entièrement consommé
            if not self._charger_bloc():
                return None
        t = self.table.decoder(self.tampon, self.pos_tampon)
        self.pos_tampon += self.table.taille_tuple
        self.tuples_decodes += 1
        return t

    def close(self) -> None:
        if self.f is not None:
            self.f.close()
            self.f = None
        self.tampon = b""
        self.pos_tampon = 0

    def compteurs(self) -> dict:
        return {"appels_next": self.appels_next,
                "tuples_decodes": self.tuples_decodes,
                "blocs_charges": self.blocs_charges,
                "octets_lus": self.octets_lus}

    def __str__(self) -> str:
        return f"FullScanDisque({self.table}, bloc={self.taille_bloc})"
