"""Étape 4.3 — parcours complet d'une table de 10 000 tuples avec plusieurs
tailles de blocs (python -m bd.experience_blocs [nb_tuples] [repetitions]).

Le temps affiché est la médiane de plusieurs parcours (le premier parcours
peut subir des effets de cache du système d'exploitation).
"""
import math
import os
import random
import statistics
import sys
import tempfile
import time

from .full_scan_disque import FullScanDisque
from .full_scan_table_memoire import FullScanTableMemoire
from .table_disque import TableDisque
from .table_memoire import TableMemoire

TAILLES_BLOCS = [1, 10, 100, 500, 1000]


def parcourir(op) -> int:
    n = 0
    op.open()
    while op.next() is not None:
        n += 1
    op.close()
    return n


def main(nb_tuples: int = 10_000, repetitions: int = 5) -> None:
    random.seed(1)
    mem = TableMemoire(5)
    mem.randomize(nb_tuples)
    with tempfile.TemporaryDirectory() as rep:
        table = TableDisque.depuis_operateur(os.path.join(rep, "r.tbl"), 5,
                                             FullScanTableMemoire(mem))
        print(f"Table : {nb_tuples} tuples de 5 attributs "
              f"({os.path.getsize(table.chemin)} octets)")
        temps_mem = statistics.median(
            _chrono(lambda: parcourir(FullScanTableMemoire(mem)))
            for _ in range(repetitions))
        print(f"Référence mémoire (FullScanTableMemoire) : {temps_mem*1000:.2f} ms\n")
        print("| Tuples/bloc | Blocs attendus | Blocs chargés | Tuples décodés "
              "| Appels next() | Octets lus | Temps (ms) | Débit (tuples/s) |")
        print("|---:|---:|---:|---:|---:|---:|---:|---:|")
        for tb in TAILLES_BLOCS:
            temps = []
            for _ in range(repetitions):
                scan = FullScanDisque(table, tb)
                debut = time.perf_counter()
                n = parcourir(scan)
                temps.append(time.perf_counter() - debut)
            assert n == nb_tuples == scan.tuples_decodes
            attendu = math.ceil(nb_tuples / tb)
            assert scan.blocs_charges == attendu
            t = statistics.median(temps)
            print(f"| {tb} | {attendu} | {scan.blocs_charges} | "
                  f"{scan.tuples_decodes} | {scan.appels_next} | "
                  f"{scan.octets_lus} | {t*1000:.2f} | {nb_tuples/t:,.0f} |")


def _chrono(f) -> float:
    debut = time.perf_counter()
    f()
    return time.perf_counter() - debut


if __name__ == "__main__":
    args = [int(a) for a in sys.argv[1:]]
    main(*args)
