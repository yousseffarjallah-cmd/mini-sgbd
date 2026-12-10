"""Exemples d'exécution de tous les opérateurs (python -m bd.main1).

Les tables de démonstration sont petites et fixées (random.seed) pour que
la sortie soit lisible et reproductible.
"""
import os
import random
import tempfile

from .filtre_egalite import FiltreEgalite
from .full_scan_disque import FullScanDisque
from .full_scan_table_memoire import FullScanTableMemoire
from .index_hachage import IndexHachage, RechercheIndex
from .jointure_double_boucle import JointureDoubleBoucle
from .jointure_index import JointureIndex
from .jointure_tri_fusion import JointureTriFusion
from .operateur import Operateur
from .optimiseur import Catalogue, Optimiseur
from .projection import Projection
from .table_disque import TableDisque
from .table_memoire import TableMemoire


def executer(titre: str, req: Operateur, afficher: bool = True) -> int:
    print(f"\n=== {titre}\n{req}")
    n = 0
    req.open()
    while (res := req.next()) is not None:
        n += 1
        if afficher:
            print("  ", res)
    req.close()
    print(f"  -> {n} tuple(s)")
    return n


def main() -> None:
    random.seed(2026)

    # --- Code fourni : filtres sur une table mémoire -----------------------
    r = TableMemoire(5)
    r.randomize(500)
    t = FullScanTableMemoire(r)
    g = FiltreEgalite(FiltreEgalite(t, 2, 5), 3, 4)
    executer("Filtres A2=5 puis A3=4 (code fourni)", g)

    # --- Étape 1 : projection ----------------------------------------------
    p = TableMemoire(4)
    for v in ([12, 4, 8, 25], [1, 2, 3, 4], [12, 9, 8, 0]):
        p.ajouter(v)
    executer("Étape 1 : projection sur [0, 2] (doublons conservés)",
             Projection(FullScanTableMemoire(p), [0, 2]))
    executer("Étape 1 : projection sur [3, 0] (ordre demandé)",
             Projection(FullScanTableMemoire(p), [3, 0]))
    executer("Étape 1 : projection d'un filtre (A2=5 puis A3=4) sur [0, 4]",
             Projection(FiltreEgalite(FiltreEgalite(FullScanTableMemoire(r), 2, 5), 3, 4),
                        [0, 4]))

    # --- Étape 2 : jointure double boucle ----------------------------------
    emp = TableMemoire(2)      # (id_employe, id_service)
    for v in ([1, 10], [2, 20], [3, 10], [4, 99]):
        emp.ajouter(v)
    serv = TableMemoire(2)     # (id_service, etage)
    for v in ([10, 1], [20, 2], [10, 5], [30, 3]):
        serv.ajouter(v)
    executer("Étape 2 : Emp JOIN Serv sur Emp.A1 = Serv.A0 "
             "(clé 10 répétée, 99 et 30 sans correspondance)",
             JointureDoubleBoucle(FullScanTableMemoire(emp),
                                  FullScanTableMemoire(serv), 1, 0))

    # --- Étapes 3 à 6 : stockage disque -------------------------------------
    with tempfile.TemporaryDirectory() as rep:
        emp_d = TableDisque.depuis_operateur(os.path.join(rep, "emp.tbl"), 2,
                                             FullScanTableMemoire(emp))
        serv_d = TableDisque.depuis_operateur(os.path.join(rep, "serv.tbl"), 2,
                                              FullScanTableMemoire(serv))
        print(f"\nFichier emp.tbl : {os.path.getsize(emp_d.chemin)} octets "
              f"= {emp_d.nb_tuples()} tuples x {emp_d.taille_tuple} octets")

        scan = FullScanDisque(serv_d, taille_bloc=3)
        executer("Étape 3 : FullScanDisque(serv), blocs de 3 tuples", scan)
        print("   compteurs :", scan.compteurs())
        executer("Étape 3 : même scan rouvert, projeté sur [1]",
                 Projection(scan, [1]))
        print("   compteurs cumulés :", scan.compteurs())

        executer("Étape 3 : filtre A0=10 sur le scan disque",
                 FiltreEgalite(FullScanDisque(serv_d, 2), 0, 10))

        idx = IndexHachage(serv_d, 0).construire()
        print(f"\nÉtape 5 : index sur serv.A0 = {idx.index}")
        print("   rechercher(10) ->", idx.rechercher(10),
              "| rechercher(99) ->", idx.rechercher(99))
        executer("Étape 5 : sélection A0=10 par l'index", RechercheIndex(idx, 10))

        executer("Étape 2 sur disque : double boucle Emp JOIN Serv",
                 JointureDoubleBoucle(FullScanDisque(emp_d, 2),
                                      FullScanDisque(serv_d, 2), 1, 0))
        ji = JointureIndex(FullScanDisque(emp_d, 2), idx, 1)
        executer("Étape 6 : jointure indexée Emp JOIN Serv (index sur Serv.A0)", ji)
        print(f"   recherches dans l'index : {ji.recherches}, "
              f"tuples internes relus : {ji.tuples_internes_lus}")

        executer("Étape 6 bis : jointure tri-fusion Emp JOIN Serv",
                 JointureTriFusion(FullScanDisque(emp_d, 2),
                                   FullScanDisque(serv_d, 2), 1, 0))

        cat = Catalogue()
        cat.enregistrer(idx)
        plan = Projection(JointureDoubleBoucle(FullScanDisque(emp_d, 2),
                                               FullScanDisque(serv_d, 2), 1, 0),
                          [0, 3])
        opt = Optimiseur(cat)
        nouveau = opt.optimiser(plan)
        print("\n=== Étape 7 : optimiseur")
        print("   plan initial :", plan)
        print("   plan optimisé:", nouveau)
        executer("Étape 7 : exécution du plan optimisé (id_employe, etage)", nouveau)


if __name__ == "__main__":
    main()
