"""Tests unitaires (python -m unittest discover -s tests -v)."""
import os
import random
import shutil
import sys
import tempfile
import unittest
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bd import (Catalogue, FiltreEgalite, FullScanDisque, FullScanTableMemoire,  # noqa: E402
                IndexHachage, JointureDoubleBoucle, JointureIndex,
                JointureTriFusion, Optimiseur, Projection, RechercheIndex,
                TableDisque, TableMemoire, Tuple)


def tout(op):
    op.open()
    res = []
    while (t := op.next()) is not None:
        res.append(t.att)
    op.close()
    return res


def table_mem(nb_att, lignes):
    t = TableMemoire(nb_att)
    for l in lignes:
        t.ajouter(l)
    return t


def jointure_reference(g, d, cg, cd):
    return [a + b for a in g for b in d if a[cg] == b[cd]]


class TestProjection(unittest.TestCase):
    def test_exemple_du_sujet(self):
        t = table_mem(4, [[12, 4, 8, 25]])
        self.assertEqual(tout(Projection(FullScanTableMemoire(t), [0, 2])), [[12, 8]])

    def test_ordre_et_doublons(self):
        t = table_mem(3, [[1, 2, 3], [1, 5, 3], [1, 2, 3]])
        self.assertEqual(tout(Projection(FullScanTableMemoire(t), [2, 0])),
                         [[3, 1], [3, 1], [3, 1]])          # pas de DISTINCT

    def test_table_vide_et_source_intacte(self):
        self.assertEqual(tout(Projection(FullScanTableMemoire(TableMemoire(3)), [0])), [])
        t = table_mem(2, [[7, 8]])
        tout(Projection(FullScanTableMemoire(t), [1]))
        self.assertEqual(t.valeurs[0].att, [7, 8])

    def test_open_close_transmis_et_reouverture(self):
        t = table_mem(2, [[1, 2], [3, 4]])
        p = Projection(FiltreEgalite(FullScanTableMemoire(t), 0, 3), [1])
        self.assertEqual(tout(p), [[4]])
        self.assertEqual(tout(p), [[4]])


class TestJointureDoubleBoucle(unittest.TestCase):
    def verifier(self, g, d, cg=1, cd=0):
        tg, td = table_mem(2, g), table_mem(2, d)
        j = JointureDoubleBoucle(FullScanTableMemoire(tg), FullScanTableMemoire(td), cg, cd)
        self.assertEqual(tout(j), jointure_reference(g, d, cg, cd))
        return j

    def test_cles_repetees_et_sans_correspondance(self):
        j = self.verifier([[1, 10], [2, 20], [3, 10], [4, 99]],
                          [[10, 1], [20, 2], [10, 5], [30, 3]])
        self.assertEqual(j.comparaisons, 16)                 # Ng x Nd

    def test_tables_vides(self):
        self.verifier([], [[1, 1]])
        self.verifier([[1, 1]], [])
        self.verifier([], [])

    def test_aucune_correspondance(self):
        self.verifier([[1, 1], [2, 2]], [[5, 0], [6, 0]])

    def test_aleatoire(self):
        random.seed(3)
        g = [[random.randrange(5), random.randrange(5)] for _ in range(40)]
        d = [[random.randrange(5), random.randrange(5)] for _ in range(30)]
        self.verifier(g, d)

    def test_reouverture(self):
        tg, td = table_mem(1, [[1], [2]]), table_mem(1, [[2], [1]])
        j = JointureDoubleBoucle(FullScanTableMemoire(tg), FullScanTableMemoire(td), 0, 0)
        self.assertEqual(tout(j), [[1, 1], [2, 2]])
        self.assertEqual(tout(j), [[1, 1], [2, 2]])


class AvecRepertoire(unittest.TestCase):
    def setUp(self):
        self.rep = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.rep)

    def disque(self, nom, nb_att, lignes):
        return TableDisque.creer(os.path.join(self.rep, nom), nb_att,
                                 [Tuple.depuis_liste(l) for l in lignes])


class TestTableDisque(AvecRepertoire):
    def test_format_binaire(self):
        t = self.disque("a.tbl", 3, [[1, -2, 3], [2**31 - 1, -2**31, 0]])
        self.assertEqual(os.path.getsize(t.chemin), 2 * 3 * 4)
        self.assertEqual(t.offset(1), 12)
        with open(t.chemin, "rb") as f:
            self.assertEqual(f.read(4), (1).to_bytes(4, "little", signed=True))
        self.assertEqual(TableDisque(t.chemin).nb_att, 3)   # métadonnée relue

    def test_fichier_vide_un_plusieurs(self):
        for lignes in ([], [[5, 6]], [[i, i * i] for i in range(57)]):
            t = self.disque("t.tbl", 2, lignes)
            for bloc in (1, 2, 10, 100):
                self.assertEqual(tout(FullScanDisque(t, bloc)), lignes)

    def test_reouverture_et_ajout(self):
        t = self.disque("t.tbl", 2, [[1, 2], [3, 4], [5, 6]])
        s = FullScanDisque(t, 2)
        self.assertEqual(tout(s), tout(s))
        t.ajouter(Tuple.depuis_liste([7, 8]))
        self.assertEqual(tout(s)[-1], [7, 8])

    def test_operateurs_sur_disque(self):
        t = self.disque("t.tbl", 3, [[1, 2, 3], [4, 2, 6], [7, 8, 9]])
        self.assertEqual(tout(Projection(FiltreEgalite(FullScanDisque(t, 2), 1, 2), [2, 0])),
                         [[3, 1], [6, 4]])

    def test_copie_depuis_memoire(self):
        random.seed(5)
        m = TableMemoire(4)
        m.randomize(123)
        t = TableDisque.depuis_operateur(os.path.join(self.rep, "m.tbl"), 4,
                                         FullScanTableMemoire(m))
        self.assertEqual(tout(FullScanDisque(t, 7)), [x.att for x in m.valeurs])

    def test_mauvaise_arite(self):
        t = self.disque("t.tbl", 2, [])
        with self.assertRaises(ValueError):
            t.ajouter(Tuple.depuis_liste([1, 2, 3]))


class TestCompteurs(AvecRepertoire):
    def test_blocs(self):
        t = self.disque("t.tbl", 2, [[i, 0] for i in range(1000)])
        for tb, attendu in ((1, 1000), (10, 100), (100, 10), (300, 4), (1000, 1), (5000, 1)):
            s = FullScanDisque(t, tb)
            tout(s)
            self.assertEqual(s.blocs_charges, attendu)
            self.assertEqual(s.tuples_decodes, 1000)
            self.assertEqual(s.appels_next, 1001)        # + l'appel final -> None
            self.assertEqual(s.octets_lus, 8000)

    def test_vide_et_arret_anticipe(self):
        s = FullScanDisque(self.disque("v.tbl", 2, []), 10)
        tout(s)
        self.assertEqual(s.compteurs(), {"appels_next": 1, "tuples_decodes": 0,
                                         "blocs_charges": 0, "octets_lus": 0})
        s = FullScanDisque(self.disque("t.tbl", 1, [[i] for i in range(50)]), 10)
        s.open()
        for _ in range(15):
            s.next()
        s.close()
        self.assertEqual((s.tuples_decodes, s.blocs_charges), (15, 2))


class TestIndex(AvecRepertoire):
    def test_recherche(self):
        lignes = [[12, 0], [1, 1], [2, 2], [3, 3], [12, 4], [5, 5],
                  [6, 6], [7, 7], [8, 8], [12, 9]]
        t = self.disque("t.tbl", 2, lignes)
        idx = IndexHachage(t, 0, 3).construire()
        self.assertEqual(idx.rechercher(12), [0, 4, 9])     # valeur répétée
        self.assertEqual(idx.rechercher(42), [])            # valeur absente
        self.assertEqual(idx.tuples_parcourus, 10)
        self.assertEqual(idx.blocs_construction, 4)
        self.assertEqual(tout(RechercheIndex(idx, 12)), [[12, 0], [12, 4], [12, 9]])
        self.assertEqual(tout(RechercheIndex(idx, 42)), [])

    def test_table_vide_et_attribut_invalide(self):
        t = self.disque("v.tbl", 2, [])
        self.assertEqual(IndexHachage(t, 1).construire().rechercher(0), [])
        with self.assertRaises(ValueError):
            IndexHachage(t, 2)
        with self.assertRaises(RuntimeError):
            IndexHachage(t, 0).rechercher(0)

    def test_equivalent_filtre(self):
        random.seed(9)
        lignes = [[random.randrange(20), i] for i in range(500)]
        t = self.disque("t.tbl", 2, lignes)
        idx = IndexHachage(t, 0).construire()
        for v in range(-1, 21):
            self.assertEqual(tout(RechercheIndex(idx, v)),
                             tout(FiltreEgalite(FullScanDisque(t, 50), 0, v)))


class TestJointures(AvecRepertoire):
    CAS = [
        ([[1, 10], [2, 20], [3, 10], [4, 99]], [[10, 1], [20, 2], [10, 5], [30, 3]]),
        ([], [[1, 1]]), ([[1, 1]], []), ([], []),
        ([[1, 1], [2, 2]], [[5, 0], [6, 0]]),
    ]

    def setUp(self):
        super().setUp()
        random.seed(11)
        self.CAS = self.CAS + [(
            [[random.randrange(30), random.randrange(30)] for _ in range(200)],
            [[random.randrange(30), random.randrange(30)] for _ in range(150)])]

    def test_jointure_index_et_tri_fusion(self):
        for g, d in self.CAS:
            ref = jointure_reference(g, d, 1, 0)
            tg, td = self.disque("g.tbl", 2, g), self.disque("d.tbl", 2, d)
            ji = JointureIndex(FullScanDisque(tg, 4), IndexHachage(td, 0), 1)
            self.assertEqual(tout(ji), ref)                 # même ordre que la NLJ
            self.assertEqual(ji.tuples_internes_lus, len(ref))
            self.assertEqual(ji.recherches, len(g))
            self.assertEqual(tout(ji), ref)                 # réouverture
            tf = JointureTriFusion(FullScanDisque(tg, 4), FullScanDisque(td, 4), 1, 0)
            self.assertEqual(Counter(map(tuple, tout(tf))), Counter(map(tuple, ref)))
            nlj = JointureDoubleBoucle(FullScanDisque(tg, 4), FullScanDisque(td, 4), 1, 0)
            self.assertEqual(tout(nlj), ref)

    def test_index_cote_gauche(self):
        g, d = self.CAS[-1]
        tg, td = self.disque("g.tbl", 2, g), self.disque("d.tbl", 2, d)
        ji = JointureIndex(FullScanDisque(td, 4), IndexHachage(tg, 1), 0,
                           interne_a_gauche=True)
        self.assertEqual(Counter(map(tuple, tout(ji))),
                         Counter(map(tuple, jointure_reference(g, d, 1, 0))))


class TestOptimiseur(AvecRepertoire):
    def test_reecriture(self):
        random.seed(4)
        g = [[random.randrange(10), random.randrange(10)] for _ in range(60)]
        d = [[random.randrange(10), random.randrange(10)] for _ in range(80)]
        tg, td = self.disque("g.tbl", 2, g), self.disque("d.tbl", 2, d)

        def plan():
            return Projection(FiltreEgalite(JointureDoubleBoucle(
                FullScanDisque(tg, 8), FullScanDisque(td, 8), 1, 0), 0, 3), [0, 3])
        ref = tout(plan())

        # aucun index : plan inchangé
        opt = Optimiseur(Catalogue())
        self.assertNotIn("JointureIndex", str(opt.optimiser(plan())))

        # index à droite
        cat = Catalogue()
        cat.enregistrer(IndexHachage(td, 0))
        p = Optimiseur(cat).optimiser(plan())
        self.assertIn("JointureIndex", str(p))
        self.assertEqual(tout(p), ref)

        # index à gauche seulement : format gauche puis droite conservé
        cat = Catalogue()
        cat.enregistrer(IndexHachage(tg, 1))
        p = Optimiseur(cat).optimiser(plan())
        self.assertIn("JointureIndex", str(p))
        self.assertEqual(Counter(map(tuple, tout(p))), Counter(map(tuple, ref)))

        # index sur un mauvais attribut : pas de réécriture
        cat = Catalogue()
        cat.enregistrer(IndexHachage(td, 1))
        self.assertNotIn("JointureIndex", str(Optimiseur(cat).optimiser(plan())))


if __name__ == "__main__":
    unittest.main()
