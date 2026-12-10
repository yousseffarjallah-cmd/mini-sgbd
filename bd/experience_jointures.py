"""Étape 6 — comparaison double boucle / jointure indexée / tri-fusion sur
disque (python -m bd.experience_jointures [Ng] [Nd] [nb_valeurs]).

R(A0, A1) JOIN S(A0, A1) sur R.A1 = S.A0, clés tirées dans [0, nb_valeurs[.
Le coût de construction de l'index est mesuré séparément ET inclus dans le
total de la jointure indexée.
"""
import os
import random
import sys
import tempfile
import time

from .full_scan_disque import FullScanDisque
from .full_scan_table_memoire import FullScanTableMemoire
from .index_hachage import IndexHachage
from .jointure_double_boucle import JointureDoubleBoucle
from .jointure_index import JointureIndex
from .jointure_tri_fusion import JointureTriFusion
from .table_disque import TableDisque
from .table_memoire import TableMemoire

BLOC = 100


def executer(op) -> tuple[int, float]:
    debut = time.perf_counter()
    n = 0
    op.open()
    while op.next() is not None:
        n += 1
    op.close()
    return n, time.perf_counter() - debut


def main(ng: int = 1000, nd: int = 1000, nb_valeurs: int = 500) -> None:
    random.seed(7)
    r, s = TableMemoire(2), TableMemoire(2)
    r.randomize(ng, nb_valeurs)
    s.randomize(nd, nb_valeurs)
    with tempfile.TemporaryDirectory() as rep:
        rd = TableDisque.depuis_operateur(os.path.join(rep, "r.tbl"), 2,
                                          FullScanTableMemoire(r))
        sd = TableDisque.depuis_operateur(os.path.join(rep, "s.tbl"), 2,
                                          FullScanTableMemoire(s))
        print(f"R : {ng} tuples, S : {nd} tuples, clés dans [0, {nb_valeurs}[, "
              f"blocs de {BLOC} tuples\n")

        sg, sdr = FullScanDisque(rd, BLOC), FullScanDisque(sd, BLOC)
        nlj = JointureDoubleBoucle(sg, sdr, 1, 0)
        n1, t1 = executer(nlj)

        idx = IndexHachage(sd, 0, BLOC)
        ext = FullScanDisque(rd, BLOC)
        ji = JointureIndex(ext, idx, 1)    # open() construit l'index
        n2, t2 = executer(ji)

        n3, t3 = executer(JointureTriFusion(FullScanDisque(rd, BLOC),
                                            FullScanDisque(sd, BLOC), 1, 0))
        assert n1 == n2 == n3

        print("| Stratégie | Résultats | Tuples lus (R / S) | Blocs (R / S) "
              "| Comparaisons ou recherches | Temps (ms) |")
        print("|---|---:|---:|---:|---:|---:|")
        print(f"| Double boucle | {n1} | {sg.tuples_decodes} / {sdr.tuples_decodes} "
              f"| {sg.blocs_charges} / {sdr.blocs_charges} "
              f"| {nlj.comparaisons} comparaisons | {t1*1000:.1f} |")
        print(f"| Index (construction) | – | – / {idx.tuples_parcourus} "
              f"| – / {idx.blocs_construction} | {idx.nb_cles()} clés "
              f"| {idx.temps_construction*1000:.1f} |")
        print(f"| Index (total, construction incluse) | {n2} "
              f"| {ext.tuples_decodes} / {idx.tuples_parcourus + ji.tuples_internes_lus} "
              f"| {ext.blocs_charges} / {idx.blocs_construction} + "
              f"{ji.tuples_internes_lus} accès directs "
              f"| {ji.recherches} recherches | {t2*1000:.1f} |")
        print(f"| Tri-fusion (mémoire) | {n3} | {ng} / {nd} | – | – | {t3*1000:.1f} |")


if __name__ == "__main__":
    main(*[int(a) for a in sys.argv[1:]])
