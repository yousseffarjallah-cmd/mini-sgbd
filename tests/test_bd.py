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
from bd.optimiseur import estimer_cardinalite  # noqa: E402


def tout(op):
    op.open()
    res = []
    try:
        while (t := op.next()) is not None:
            res.append(t.att)
    finally:
        op.close()          # même si next() lève (fichier tronqué, etc.)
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
            self.assertEqual(f.read(4), (1).to_bytes(4, "big", signed=True))  # gros-boutiste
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


class TestTuple(unittest.TestCase):
    def test_egalite_par_valeur_et_non_hachable(self):
        self.assertEqual(Tuple.depuis_liste([1, 2]), Tuple.depuis_liste([1, 2]))
        self.assertNotEqual(Tuple.depuis_liste([1, 2]), Tuple.depuis_liste([2, 1]))
        with self.assertRaises(TypeError):          # objet mutable : pas de hash
            hash(Tuple.depuis_liste([1]))
        self.assertEqual(Tuple.concat(Tuple.depuis_liste([1]), Tuple.depuis_liste([2, 3])).att,
                         [1, 2, 3])


class TestValidations(AvecRepertoire):
    def test_projection_indices_invalides(self):
        src = FullScanTableMemoire(table_mem(2, [[1, 2]]))
        for mauvais in ([], [-1], [0, -2], ["a"]):
            with self.assertRaises(ValueError):
                Projection(src, mauvais)

    def test_colonnes_de_jointure_negatives(self):
        a, b = FullScanTableMemoire(TableMemoire(1)), FullScanTableMemoire(TableMemoire(1))
        for classe in (JointureDoubleBoucle, JointureTriFusion):
            with self.assertRaises(ValueError):
                classe(a, b, -1, 0)
        t = self.disque("t.tbl", 1, [[1]])
        with self.assertRaises(ValueError):
            JointureIndex(a, IndexHachage(t, 0), -1)

    def test_valeur_hors_plage_et_ecriture_atomique(self):
        t = self.disque("t.tbl", 2, [[1, 2]])
        taille = os.path.getsize(t.chemin)
        for v in (2**31, -2**31 - 1):
            with self.assertRaises(ValueError):
                t.ajouter(Tuple.depuis_liste([0, v]))
        with self.assertRaises(ValueError):          # le 2e est invalide : rien n'est écrit
            t.ajouter_plusieurs([Tuple.depuis_liste([3, 4]), Tuple.depuis_liste([5, 2**31])])
        self.assertEqual(os.path.getsize(t.chemin), taille)

    def test_ajouter_plusieurs(self):
        t = self.disque("t.tbl", 2, [[1, 2]])
        t.ajouter_plusieurs(Tuple.depuis_liste([i, i]) for i in range(3, 6))
        self.assertEqual(tout(FullScanDisque(t, 2)), [[1, 2], [3, 3], [4, 4], [5, 5]])
        self.assertEqual(t.nb_tuples(), 4)

    def test_fichier_tronque_et_meta_illisible(self):
        t = self.disque("t.tbl", 2, [[1, 2], [3, 4]])
        with open(t.chemin, "ab") as f:
            f.write(b"\x00\x00")                     # 2 octets en trop
        with self.assertRaises(IOError):
            t.nb_tuples()
        with self.assertRaises(IOError):
            tout(FullScanDisque(t, 10))
        with open(t.chemin_meta, "w") as f:
            f.write("pas un nombre")
        with self.assertRaises(IOError):
            TableDisque(t.chemin)
        with self.assertRaises(IOError):
            TableDisque(os.path.join(self.rep, "absent.tbl"))

    def test_signature_change_a_l_ecriture(self):
        t = self.disque("t.tbl", 1, [[1]])
        avant = t.signature()
        t.ajouter(Tuple.depuis_liste([2]))
        self.assertNotEqual(avant, t.signature())


class TestCyclesDeVie(AvecRepertoire):
    """open() sans close() ne doit pas fuir de fichier ; next() avant open() échoue."""

    def operateurs(self):
        g = self.disque("g.tbl", 2, [[1, 1], [2, 2]])
        d = self.disque("d.tbl", 2, [[1, 5], [2, 6]])
        idx = IndexHachage(d, 0)
        return {
            "scan": FullScanDisque(g, 1),
            "recherche": RechercheIndex(idx, 1),
            "jointure_index": JointureIndex(FullScanDisque(g, 1), idx, 0),
            "tri_fusion": JointureTriFusion(FullScanDisque(g, 1), FullScanDisque(d, 1), 0, 0),
        }

    def test_next_avant_open(self):
        for nom, op in self.operateurs().items():
            with self.subTest(nom), self.assertRaises(RuntimeError):
                op.next()

    def test_double_open_ferme_l_ancien_fichier(self):
        ops = self.operateurs()
        for nom in ("scan", "recherche", "jointure_index"):
            op = ops[nom]
            op.open()
            premier = op.f
            op.open()                      # pas de close() entre les deux
            self.assertTrue(premier.closed, nom)
            self.assertFalse(op.f.closed, nom)
            op.close()
            self.assertIsNone(op.f, nom)

    def test_reutilisation_apres_close(self):
        for nom, op in self.operateurs().items():
            premier = tout(op)
            self.assertEqual(premier, tout(op), nom)


class TestFraicheurIndex(AvecRepertoire):
    def test_index_perime_reconstruit_par_les_operateurs(self):
        t = self.disque("t.tbl", 2, [[1, 10], [2, 20]])
        idx = IndexHachage(t, 0).construire()
        self.assertFalse(idx.est_perime())
        t.ajouter(Tuple.depuis_liste([1, 30]))
        self.assertTrue(idx.est_perime())
        self.assertEqual(tout(RechercheIndex(idx, 1)), [[1, 10], [1, 30]])   # reconstruit
        self.assertFalse(idx.est_perime())
        self.assertFalse(idx.assurer_a_jour())                                # déjà à jour

    def test_jointure_index_voit_les_ajouts(self):
        g = self.disque("g.tbl", 1, [[1], [2]])
        d = self.disque("d.tbl", 1, [[1]])
        idx = IndexHachage(d, 0)
        ji = JointureIndex(FullScanDisque(g, 2), idx, 0)
        self.assertEqual(tout(ji), [[1, 1]])
        d.ajouter(Tuple.depuis_liste([2]))
        self.assertEqual(tout(ji), [[1, 1], [2, 2]])

    def test_rechercher_renvoie_une_copie(self):
        t = self.disque("t.tbl", 1, [[5], [5]])
        idx = IndexHachage(t, 0).construire()
        idx.rechercher(5).append(99)
        idx.rechercher(5).clear()
        self.assertEqual(idx.rechercher(5), [0, 1])


class TestOptimiseurCout(AvecRepertoire):
    def tables(self, g, d):
        return self.disque("g.tbl", 2, g), self.disque("d.tbl", 2, d)

    @staticmethod
    def plan(tg, td, filtre=False):
        sg = FullScanDisque(tg, 8)
        if filtre:
            sg = FiltreEgalite(sg, 0, 1)
        return JointureDoubleBoucle(sg, FullScanDisque(td, 8), 1, 0)

    def test_tres_petites_tables_double_boucle_conservee(self):
        tg, td = self.tables([[1, 10], [2, 20], [3, 10], [4, 99]],
                             [[10, 1], [20, 2], [10, 5], [30, 3]])
        cat = Catalogue()
        cat.enregistrer(IndexHachage(td, 0))
        opt = Optimiseur(cat)
        p = opt.optimiser(self.plan(tg, td))
        self.assertIsInstance(p, JointureDoubleBoucle)
        self.assertEqual(opt.reecritures, [])
        self.assertIn("double boucle conservée", opt.decisions[0])

    def test_cle_unique_double_boucle_conservee(self):
        tg, td = self.tables([[0, 7]] * 100, [[7, 0]] * 100)   # 10 000 résultats
        cat = Catalogue()
        cat.enregistrer(IndexHachage(td, 0))
        opt = Optimiseur(cat)
        self.assertIsInstance(opt.optimiser(self.plan(tg, td)), JointureDoubleBoucle)

    def test_selective_jointure_indexee_et_resultats_identiques(self):
        random.seed(8)
        tg, td = self.tables([[i, random.randrange(50)] for i in range(300)],
                             [[random.randrange(50), i] for i in range(300)])
        cat = Catalogue()
        cat.enregistrer(IndexHachage(td, 0))
        opt = Optimiseur(cat)
        original = self.plan(tg, td)
        avant = str(original)
        p = opt.optimiser(original)
        self.assertIsInstance(p, JointureIndex)
        self.assertEqual(len(opt.reecritures), 1)
        self.assertEqual(str(original), avant)                  # arbre initial intact
        self.assertEqual(tout(p), tout(original))

    def test_deux_index_choix_du_moins_cher(self):
        random.seed(2)
        g = [[i, 3] for i in range(60)]                          # G.A1 : 1 seule valeur
        d = [[random.randrange(20), i] for i in range(80)]       # D.A0 : 20 valeurs
        tg, td = self.tables(g, d)
        cat = Catalogue()
        cat.enregistrer(IndexHachage(tg, 1))
        cat.enregistrer(IndexHachage(td, 0))
        p = Optimiseur(cat).optimiser(self.plan(tg, td))
        self.assertIsInstance(p, JointureIndex)
        self.assertEqual(p.index.table.chemin, td.chemin)        # interne = D (V=20)
        self.assertFalse(p.interne_a_gauche)

        g = [[i, random.randrange(20)] for i in range(60)]       # symétrique : G a V=20…
        d = [[3, i] for i in range(80)]                          # …et D.A0 n'a qu'une valeur
        tg, td = self.tables(g, d)
        cat = Catalogue()
        cat.enregistrer(IndexHachage(tg, 1))
        cat.enregistrer(IndexHachage(td, 0))
        p = Optimiseur(cat).optimiser(self.plan(tg, td))
        self.assertIsInstance(p, JointureIndex)
        self.assertEqual(p.index.table.chemin, tg.chemin)        # interne = G
        self.assertTrue(p.interne_a_gauche)

    def test_filtre_intercale_masque_l_index_mais_resultat_correct(self):
        random.seed(6)
        tg, td = self.tables([[random.randrange(3), random.randrange(10)] for _ in range(200)],
                             [[random.randrange(10), i] for i in range(200)])
        cat = Catalogue()
        cat.enregistrer(IndexHachage(td, 0))
        opt = Optimiseur(cat)
        # l'index est sur la droite, directement sous la jointure : réécrit
        # même si la gauche est un filtre
        p = opt.optimiser(self.plan(tg, td, filtre=True))
        self.assertEqual(Counter(map(tuple, tout(p))),
                         Counter(map(tuple, tout(self.plan(tg, td, filtre=True)))))
        # mais un index sur la gauche, masquée par le filtre, n'est pas vu
        cat = Catalogue()
        cat.enregistrer(IndexHachage(tg, 1))
        p = Optimiseur(cat).optimiser(self.plan(tg, td, filtre=True))
        self.assertIsInstance(p, JointureDoubleBoucle)

    def test_estimation_des_cardinalites(self):
        t = self.disque("t.tbl", 2, [[i, i % 5] for i in range(100)])
        m = table_mem(1, [[i] for i in range(40)])
        self.assertEqual(estimer_cardinalite(FullScanDisque(t, 10)), 100)
        self.assertEqual(estimer_cardinalite(FullScanTableMemoire(m)), 40)
        self.assertEqual(estimer_cardinalite(Projection(FullScanDisque(t, 10), [0])), 100)
        self.assertAlmostEqual(estimer_cardinalite(FiltreEgalite(FullScanDisque(t, 10), 1, 0)), 10)


if __name__ == "__main__":
    unittest.main()
