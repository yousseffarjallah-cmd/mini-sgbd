"""Étape 7 (facultative) — optimiseur simplifié par réécriture de l'arbre.

Le catalogue enregistre les index disponibles : (fichier de table, attribut)
-> IndexHachage. L'optimiseur parcourt récursivement l'arbre d'opérateurs et,
pour chaque JointureDoubleBoucle dont un côté est DIRECTEMENT un FullScanDisque
d'une table indexée sur l'attribut de jointure, COMPARE les coûts estimés :

  * garder la double boucle ;
  * JointureIndex avec l'index de droite (la gauche est la relation externe) ;
  * JointureIndex avec l'index de gauche (la droite est la relation externe,
    option interne_a_gauche pour garder le format « gauche puis droite »).

Il ne réécrit que si l'index est strictement moins coûteux (« lorsque cela est
possible ET pertinent », comme le demande le sujet). Les autres opérateurs sont
reconstruits à l'identique avec leurs enfants optimisés ; les anciens arbres
ne sont jamais modifiés.

Modèle de coût (unité : « un tuple lu séquentiellement et comparé ») :

  double boucle   Ng x Nd                       (chaque couple est comparé)
  jointure index  Next                          (parcours de l'externe)
                + Nint x Next / V x C_ALEA      (résultats : un accès direct chacun)
                + Nint                          (construction, si l'index n'existe pas encore)

  où V est le nombre de clés distinctes de l'index, Next x Nint / V le nombre
  estimé de correspondances (valeurs uniformes), et C_ALEA = 4 : un accès direct
  (seek + read + décodage) coûte environ 4 tuples d'un parcours par blocs.
  Ce coefficient vient des mesures de resultats_jointures.txt : par exemple
  1 813 ms / 10⁶ comparaisons ≈ 1,8 µs pour la double boucle et 461 ms /
  100 309 correspondances ≈ 4,6 µs pour l'index, soit un rapport de 2,5 à 4
  selon la machine. On prend 4, côté prudent : à égalité on préfère la
  double boucle, qui ne dépend d'aucun index.

Limites : l'index doit être posé directement sur un FullScanDisque (un filtre
intercalé le masque) ; les cardinalités sous les filtres et les jointures sont
des heuristiques ; seules la double boucle et la jointure indexée sont
comparées (le tri-fusion reste un choix explicite de l'utilisateur).
"""
from __future__ import annotations

from typing import Optional

from .filtre_egalite import FiltreEgalite
from .full_scan_disque import FullScanDisque
from .full_scan_table_memoire import FullScanTableMemoire
from .index_hachage import IndexHachage, RechercheIndex
from .jointure_double_boucle import JointureDoubleBoucle
from .jointure_index import JointureIndex
from .jointure_tri_fusion import JointureTriFusion
from .operateur import Operateur
from .projection import Projection

COUT_ACCES_DIRECT = 4.0      # C_ALEA : un accès direct ≈ 4 tuples séquentiels
SELECTIVITE_FILTRE = 0.1     # heuristique : un filtre d'égalité garde 10 %
CARDINALITE_INCONNUE = 1000.0


class Catalogue:
    """Registre des index disponibles. Il inspecte les feuilles du plan
    (FullScanDisque.table), ce qui est le rôle d'un catalogue : c'est le seul
    endroit où l'on regarde sous l'interface Operateur."""

    def __init__(self):
        self.index: dict[tuple[str, int], IndexHachage] = {}

    def enregistrer(self, idx: IndexHachage) -> None:
        self.index[(idx.table.chemin, idx.attribut)] = idx

    def chercher(self, op: Operateur, colonne: int) -> Optional[IndexHachage]:
        if isinstance(op, FullScanDisque):
            return self.index.get((op.table.chemin, colonne))
        return None


def estimer_cardinalite(op: Operateur) -> float:
    """Nombre de tuples attendu en sortie de op (heuristiques simples)."""
    if isinstance(op, FullScanDisque):
        return float(op.table.nb_tuples())
    if isinstance(op, FullScanTableMemoire):
        return float(len(op.r.valeurs))
    if isinstance(op, FiltreEgalite):
        return estimer_cardinalite(op.s) * SELECTIVITE_FILTRE
    if isinstance(op, Projection):
        return estimer_cardinalite(op.s)
    if isinstance(op, RechercheIndex):
        return op.index.table.nb_tuples() * SELECTIVITE_FILTRE
    if isinstance(op, (JointureDoubleBoucle, JointureTriFusion)):
        ng, nd = estimer_cardinalite(op.opg), estimer_cardinalite(op.opd)
        return ng * nd / max(ng, nd, 1.0)      # hypothèse clé / clé étrangère
    if isinstance(op, JointureIndex):
        ne = estimer_cardinalite(op.ope)
        ni = float(op.index.table.nb_tuples())
        return ne * ni / max(op.index.nb_cles(), 1)
    return CARDINALITE_INCONNUE


class Optimiseur:
    def __init__(self, catalogue: Catalogue):
        self.catalogue = catalogue
        self.reecritures: list[str] = []   # remplacements effectués
        self.decisions: list[str] = []     # toutes les comparaisons de coût

    # --- coûts ---------------------------------------------------------------
    @staticmethod
    def cout_double_boucle(n_g: float, n_d: float) -> float:
        return n_g * n_d

    @staticmethod
    def cout_index(n_externe: float, idx: IndexHachage, deja_construit: bool) -> float:
        n_interne = float(idx.table.nb_tuples())
        correspondances = n_externe * n_interne / max(idx.nb_cles(), 1)
        construction = 0.0 if deja_construit else n_interne
        return n_externe + correspondances * COUT_ACCES_DIRECT + construction

    def _preparer(self, idx: Optional[IndexHachage]) -> tuple[bool, bool]:
        """Rend l'index utilisable pour l'estimation (il faut connaître V).
        Renvoie (index présent, était déjà construit et à jour)."""
        if idx is None:
            return False, False
        etait_pret = idx.construit and not idx.est_perime()
        if not etait_pret:
            idx.construire()   # collecte de statistiques ; coût compté ci-dessous
        return True, etait_pret

    # --- réécriture ----------------------------------------------------------
    def optimiser(self, op: Operateur) -> Operateur:
        if isinstance(op, JointureDoubleBoucle):
            return self._jointure(op)
        if isinstance(op, FiltreEgalite):
            return FiltreEgalite(self.optimiser(op.s), op.att, op.test)
        if isinstance(op, Projection):
            return Projection(self.optimiser(op.s), op.indices)
        if isinstance(op, JointureIndex):
            return JointureIndex(self.optimiser(op.ope), op.index, op.ce,
                                 op.interne_a_gauche)
        if isinstance(op, JointureTriFusion):
            return JointureTriFusion(self.optimiser(op.opg), self.optimiser(op.opd),
                                     op.cg, op.cd)
        return op  # feuilles (scans) et opérateurs inconnus : inchangés

    def _jointure(self, op: JointureDoubleBoucle) -> Operateur:
        g, d = self.optimiser(op.opg), self.optimiser(op.opd)
        n_g, n_d = estimer_cardinalite(g), estimer_cardinalite(d)
        idx_d = self.catalogue.chercher(d, op.cd)
        idx_g = self.catalogue.chercher(g, op.cg)

        # candidats : (coût, plan) ; la double boucle gagne les égalités
        meilleur_cout = self.cout_double_boucle(n_g, n_d)
        meilleur = JointureDoubleBoucle(g, d, op.cg, op.cd)
        details = [f"double boucle={meilleur_cout:.0f}"]

        present, pret = self._preparer(idx_d)
        if present:
            c = self.cout_index(n_g, idx_d, pret)
            details.append(f"index droite={c:.0f}")
            if c < meilleur_cout:
                meilleur_cout, meilleur = c, JointureIndex(g, idx_d, op.cg)
        present, pret = self._preparer(idx_g)
        if present:
            c = self.cout_index(n_d, idx_g, pret)
            details.append(f"index gauche={c:.0f}")
            if c < meilleur_cout:
                meilleur_cout = c
                meilleur = JointureIndex(d, idx_g, op.cd, interne_a_gauche=True)

        choix = "jointure indexée" if isinstance(meilleur, JointureIndex) \
            else "double boucle conservée"
        self.decisions.append(f"G.A{op.cg}=D.A{op.cd} (Ng≈{n_g:.0f}, Nd≈{n_d:.0f}) : "
                              f"{', '.join(details)} => {choix}")
        if isinstance(meilleur, JointureIndex):
            self.reecritures.append(f"{op}  =>  {meilleur}")
        return meilleur
