# Projet mini-SGBD — version Python (package `bd`)

Opérateurs relationnels, stockage disque par blocs, index par hachage,
jointures et optimiseur simplifié. Étapes 1 à 6 réalisées, ainsi que les
étapes facultatives 6 bis (tri-fusion) et 7 (optimiseur à base de coût).

## 1. Exécution

Python 3.9+ (testé avec 3.13), sans dépendance externe. Python n'a pas
d'étape de compilation : toutes les commandes se lancent **depuis ce dossier**.

| Commande | Rôle |
|---|---|
| `python -m bd.main1` | exemples d'exécution de tous les opérateurs (sortie : `exemples_execution.txt`) |
| `python -m unittest discover -s tests -v` | 42 tests unitaires (cas limites, erreurs, fuites de fichiers, index périmé, optimiseur) |
| `python -m bd.experience_blocs [N] [répétitions]` | expérience 4.3 (N = 10 000 par défaut ; sortie : `resultats_blocs.txt`) |
| `python -m bd.experience_jointures [Ng] [Nd] [nb_clés]` | comparaison des jointures (sortie : `resultats_jointures.txt`) |

Sous Windows, si la console affiche mal les accents : `$env:PYTHONIOENCODING="utf-8"`.

## 2. Organisation du code

| Fichier | Contenu | Étape |
|---|---|---|
| `operateur.py`, `tuple.py`, `table_memoire.py`, `full_scan_table_memoire.py`, `filtre_egalite.py` | code fourni | – |
| `projection.py` | `Projection(source, indices)` | 1 |
| `jointure_double_boucle.py` | `JointureDoubleBoucle` complétée | 2 |
| `table_disque.py` | `TableDisque` : fichier, métadonnée, (dé)sérialisation, accès direct | 3 |
| `full_scan_disque.py` | `FullScanDisque` : scan par blocs et compteurs | 3, 4 |
| `index_hachage.py` | `IndexHachage`, `RechercheIndex` (sélection par l'index) | 5 |
| `jointure_index.py` | `JointureIndex` | 6 |
| `jointure_tri_fusion.py` | `JointureTriFusion` | 6 bis |
| `optimiseur.py` | `Catalogue`, `Optimiseur` (modèle de coût), `estimer_cardinalite` | 7 |

Tous les nouveaux opérateurs implémentent `Operateur` et ne consomment leurs
sources que par `open()/next()/close()`. On peut donc enchaîner, par exemple,
`Projection(FiltreEgalite(FullScanDisque(t), 0, 10), [1])`.

**Modifications des classes fournies** (toutes rétro-compatibles) :
- `Tuple` : ajout de `depuis_liste`, `concat` (format de jointure : gauche puis
  droite), `__eq__` et `__repr__`. Ces ajouts évitent de dupliquer du code et
  rendent les tests lisibles ; la représentation `att` est inchangée. Comme un
  `Tuple` est mutable et comparé par valeur, il n'est volontairement **pas
  hachable** (`__hash__ = None`) : un hash qui change avec `att` corromprait
  un `set` ou un `dict`. Pour compter des tuples, on utilise `tuple(t.att)`.
- `TableMemoire` : `randomize(n, max_valeur=10)` sert à régler la sélectivité
  dans les expériences ; `ajouter(liste)` sert à construire des cas de test précis.

## 3. Étapes 1 et 2 : projection et double boucle

- **Projection** : crée un nouveau tuple avec les attributs demandés, dans
  l'ordre demandé, sans DISTINCT (les doublons restent). Le tuple source
  n'est jamais modifié.
- **Double boucle** : garde un tuple gauche courant et lit la droite.
  Quand la droite est épuisée, on la ferme puis on la rouvre (pas de
  `rewind()`) et on passe au tuple gauche suivant. On s'arrête quand la
  gauche est épuisée.
- **Coût** : Ng × Nd comparaisons, et la droite est relue Ng fois. Sur disque,
  avec des blocs de T tuples, cela fait Ng × ⌈Nd/T⌉ chargements de blocs
  (mesuré : 1000 × 10 = 10 000 blocs dans `resultats_jointures.txt`).

## 4. Format de fichier et `TableDisque` (étape 3)

- **`<nom>.tbl`** : les tuples sont écrits les uns à la suite des autres,
  sans en-tête. Chaque attribut est un entier signé de 4 octets,
  **gros-boutiste** (`struct '>i'`), l'ordre de `RandomAccessFile` et de
  `DataOutputStream` en Java : un fichier écrit par la version Java se relit
  tel quel ici. Le sujet n'impose pas l'ordre ; il se change en une ligne
  (`ORDRE_OCTETS` dans `table_disque.py`). Un tuple de A attributs occupe 4A octets et
  le tuple n°i commence à **offset(i) = i × A × 4**.
- **`<nom>.tbl.meta`** : petit fichier texte qui contient A. Le nombre de
  tuples se déduit de la taille du fichier : taille / 4A.
- **`TableDisque`** :
  - `creer` / `depuis_operateur` / `ajouter` / `ajouter_plusieurs` : écriture
    des tuples (`ajouter_plusieurs` n'ouvre le fichier qu'une fois et n'écrit
    rien si un tuple est invalide) ;
  - `encoder` / `decoder` : (dé)sérialisation ; une valeur hors de
    [−2³¹, 2³¹−1] lève `ValueError` ;
  - `signature()` : (taille, date de modification), pour détecter qu'un
    fichier a changé ; `nb_tuples()` et `FullScanDisque` lèvent `IOError` si
    la taille n'est pas un multiple de 4A (fichier tronqué) ;
  - `ouvrir_lecture` : ouverture du fichier en lecture ;
  - `lire_tuple(f, i)` : accès direct par `seek(offset(i))`.
- **Choix de l'API** : objets fichiers binaires et module `struct`.
  - `seek`/`read` donnent à la fois la lecture séquentielle et l'accès
    direct, comme `RandomAccessFile` en Java.
  - Un seul `struct.Struct` précompilé décode un tuple entier.
  - Le fichier est ouvert avec `buffering=0` : sinon Python lit par paquets
    de 8 Kio, ce qui fausserait l'expérience de l'étape 4.
- **Tests** : fichier vide, fichier d'un tuple, fichier de plusieurs tuples,
  tuples relus identiques aux tuples écrits, réouverture, valeurs extrêmes
  ±2³¹, valeur hors plage, fichier tronqué, métadonnée illisible.

## 5. Lecture par blocs et instrumentation (étape 4)

`FullScanDisque(table, taille_bloc)` lit d'un coup `taille_bloc × 4A` octets
dans un tampon. Le dernier bloc peut être plus court. Les trois compteurs :
- **`appels_next`** : nombre de demandes du consommateur. L'appel final qui
  renvoie `None` est compté, d'où N + 1 pour un parcours complet.
- **`tuples_decodes`** : nombre de tuples reconstruits depuis les octets. Le
  décodage est paresseux, au moment de `next()`.
- **`blocs_charges`** : incrémenté seulement quand un groupe non vide est lu
  dans le tampon. Il mesure les chargements faits par l'opérateur, pas les
  accès physiques : le cache du système peut servir les lectures.

Un compteur `octets_lus` mesure le volume lu (§4.4). Les compteurs sont
cumulés d'une réouverture à l'autre, ce qui montre le coût d'une source
relue par une jointure ; `reset_compteurs()` les remet à zéro.

**Résultats : 10 000 tuples de 5 attributs (200 000 octets), médiane de 5 parcours** (Python 3.9, `resultats_blocs.txt`)

| Tuples/bloc | Blocs attendus | Blocs chargés | Tuples décodés | Temps (ms) | Débit (tuples/s) |
|---:|---:|---:|---:|---:|---:|
| 1 | 10 000 | 10 000 | 10 000 | 36,0 | 278 000 |
| 10 | 1 000 | 1 000 | 10 000 | 16,9 | 592 000 |
| 100 | 100 | 100 | 10 000 | 15,4 | 650 000 |
| 500 | 20 | 20 | 10 000 | 15,1 | 663 000 |
| 1000 | 10 | 10 | 10 000 | 15,1 | 664 000 |

À titre de référence, le même parcours en mémoire (`FullScanTableMemoire`)
prend 4,2 ms. Les résultats sur 100 000 tuples sont dans
`resultats_blocs.txt`. Les temps varient d'une machine à l'autre ; les
compteurs, eux, sont exacts.

**Analyse :**
- Le nombre de tuples décodés reste 10 000 dans tous les cas. Le nombre de
  blocs vérifie exactement N_blocs = ⌈N_tuples / T⌉.
- Chaque chargement coûte un appel système et un appel Python, quelle que
  soit sa taille. Passer de 1 à 10 tuples par bloc divise donc le temps
  par 2,1.
- Au-delà d'environ 100 tuples par bloc, le gain devient marginal. Le temps
  est alors dominé par le décodage des tuples, qui reste fixé à N, et le
  fichier est déjà dans le cache du système d'exploitation.
- Sur un vrai disque sans cache, le gain des gros blocs serait bien plus
  marqué. En contrepartie, un bloc plus grand occupe plus de mémoire tampon.
- Le parcours disque reste environ 3,5 fois plus lent que le parcours mémoire,
  à cause de la lecture et de la désérialisation.

## 6. Index par hachage et jointure indexée (étapes 5 et 6)

**Index** : `IndexHachage(table, attribut)` est un `dict` en mémoire qui
associe une valeur à la liste des **numéros** de tuples qui la contiennent.
- Le numéro est la représentation de position retenue partout ; l'offset se
  calcule à la relecture.
- L'index se construit en **un seul parcours** `FullScanDisque` par blocs.
- `rechercher(v)` renvoie la liste des positions, ou une liste vide si la
  valeur est absente.
- Le temps, les tuples et les blocs de construction sont mesurés.
- `RechercheIndex(index, v)` est un opérateur de sélection qui ne relit que
  les tuples trouvés.

**Jointure indexée** : `JointureIndex(externe, index_interne, colonne)`.
1. Pour chaque tuple externe, chercher sa clé dans l'index.
2. Relire par accès direct (`seek`) uniquement les tuples internes trouvés.
3. Produire les concaténations.

La relation interne n'est plus jamais parcourue en entier. Au lieu de Ng
parcours complets, soit Ng × Nd comparaisons, on fait Ng recherches en O(1)
et autant de relectures que de résultats.

Si l'index n'existe pas, `open()` le construit et ce coût est compté dans le
total. Si le fichier a changé depuis la construction (tuple ajouté), l'index
est **périmé** : `est_perime()` le détecte (signature du fichier) et
`open()` le reconstruit, pour ne jamais lire de mauvaises positions.
`rechercher` renvoie une copie : l'appelant ne peut pas corrompre l'index. Résultats avec 1000 × 1000 tuples et des blocs de 100
(`resultats_jointures.txt`) :

| Jointure | Clés dans [0,500[ : 1 985 résultats | Clés dans [0,10[ : 100 309 résultats |
|---|---:|---:|
| Double boucle (10 000 blocs internes, 10⁶ comparaisons) | 1 779 ms | 1 813 ms |
| Index : construction seule (1 parcours, 10 blocs) | 1,9 ms | 1,8 ms |
| Index : total, construction incluse | 13,5 ms | 461 ms |
| Tri-fusion (en mémoire) | 7,5 ms | 147 ms |

**Analyse :**
- Le coût de la double boucle ne dépend pas de la sélectivité.
- Le coût de la jointure indexée suit le nombre de correspondances, car
  chaque résultat demande un accès direct séparé.
- Quand la clé est peu sélective, les 100 309 accès aléatoires coûtent
  cher. Ce serait encore plus vrai sur un vrai disque : un parcours
  séquentiel ou un tri-fusion devient alors préférable.
- La construction de l'index (un parcours complet de la table interne) doit
  être comptée. Elle est rentable si l'index sert plusieurs fois ou si Ng
  est grand. Pour une seule recherche, elle coûte autant qu'un parcours
  séquentiel, donc l'index n'apporte rien.

## 7. Étapes facultatives

- **Tri-fusion (6 bis)** : on lit et on trie chaque relation sur sa clé,
  puis deux curseurs avancent en parallèle. Pour chaque clé commune, on
  produit le produit cartésien des deux paquets de tuples, ce qui gère les
  clés répétées.
  - **Aucun index n'est nécessaire** : il suffit de trier les relations au
    préalable. Ici le tri se fait en mémoire ; un vrai SGBD ferait un tri
    externe par runs, puis une fusion.
  - **Coût sans index** : O(N log N) pour le tri + O(Ng + Nd + résultat)
    pour la fusion.
  - **Coût avec un index ordonné (B+)** ou des relations déjà triées : on
    saute le tri et il ne reste que la fusion linéaire.
- **Optimiseur (7)** : un `Catalogue` enregistre les index disponibles.
  `Optimiseur.optimiser(plan)` parcourt l'arbre récursivement. Pour chaque
  `JointureDoubleBoucle` dont un côté est un `FullScanDisque` indexé sur
  l'attribut de jointure, il **compare les coûts estimés** de trois plans
  (double boucle, index à droite, index à gauche avec `interne_a_gauche`
  pour garder le format « gauche puis droite ») et ne réécrit que si l'index
  est strictement moins cher : c'est le « possible **et pertinent** » du
  sujet. Il ne modifie jamais l'arbre d'origine ; `reecritures` liste les
  remplacements et `decisions` toutes les comparaisons chiffrées.
  - **Modèle de coût** (unité : un tuple lu séquentiellement et comparé) :
    double boucle = Ng × Nd ; jointure indexée = Next + Next × Nint / V × 4
    (+ Nint si l'index doit être construit). V est le nombre de clés de
    l'index, donc Next × Nint / V le nombre estimé de résultats ; 4 est le
    coût relatif d'un accès direct, tiré de `resultats_jointures.txt`
    (rapport mesuré de 2,5 à 4 selon la machine ; on prend 4, côté prudent).
  - **Cardinalités** : taille réelle d'un scan ; un filtre garde 10 % ;
    une projection garde tout ; une jointure ≈ Ng × Nd / max(Ng, Nd).
    Ce sont des heuristiques.
  - **Ce que le modèle prédit** (voir `exemples_execution.txt`) : sur
    4 × 4 tuples, la double boucle (16) bat l'index (25) et le plan est
    conservé ; sur 300 × 300 tuples avec 30 clés, l'index (12 600) bat la
    double boucle (90 000) ; si toutes les lignes ont la même clé, l'index
    (40 200) perd contre la double boucle (10 000), comme le montrent les
    mesures à faible sélectivité.
  - Les tests vérifient que le plan optimisé donne le même résultat que le
    plan initial, et les choix du modèle dans les deux sens.

## 8. Réponses aux questions de synthèse

1. `open()` prépare l'exécution (ouverture du fichier, remise à zéro) et se
   propage aux sources. `next()` produit un tuple à la demande (modèle
   pull), ou `None` en fin de flux. `close()` libère les ressources.
2. Un filtre ou une projection ne connaît sa source que par l'interface
   `Operateur`. Le format de stockage est encapsulé dans le scan.
3. Pour chaque tuple gauche, on parcourt toute la droite : Ng × Nd
   comparaisons, et la droite est relue Ng fois.
4. `next()` est une demande du consommateur. Le décodage reconstruit un
   tuple à partir d'octets. Le chargement d'un bloc est une lecture du
   fichier dans le tampon. Un chargement sert T appels à `next()`.
5. Une seule lecture ramène T tuples : le coût fixe d'une lecture (appel
   système, positionnement) est payé ⌈N/T⌉ fois au lieu de N fois.
6. C'est le nombre de lectures non vides faites par `_charger_bloc`, donc
   le nombre de remplissages du tampon. Ce n'est pas le nombre d'accès
   physiques au disque.
7. On hache la clé pour trouver directement la liste des numéros de tuples,
   en O(1) en moyenne. On relit ensuite chaque tuple à l'offset i × A × 4.
8. La construction exige un parcours complet de la table et de la mémoire.
   Si l'index ne sert qu'une ou deux recherches, elle coûte plus qu'elle ne
   rapporte.

## 9. Limites

- L'index est en mémoire et non persistant ; c'est du hachage, donc il
  ne permet pas les recherches par intervalle. Un index périmé est
  reconstruit en entier (pas de mise à jour incrémentale).
- Il n'y a pas de gestionnaire de tampons partagé.
- Seuls des entiers 32 bits sont gérés (une valeur hors plage est refusée),
  et un seul écrivain à la fois.
- La tri-fusion tient les relations en mémoire.
- L'optimiseur ne reconnaît que les index posés directement sur un
  `FullScanDisque` (un filtre intercalé les masque) ; ses cardinalités sont
  des heuristiques ; il ne compare que double boucle et jointure indexée.
- Architecture : les opérateurs n'utilisent leurs sources que par
  `open/next/close`. Seuls le `Catalogue` et l'`Optimiseur`, dont le rôle est
  d'inspecter et de reconstruire l'arbre, lisent des attributs d'opérateurs
  (`op.table`, `op.opg`, `op.s`…). Les jointures indexées lisent aussi la table
  interne, mais par l'index, comme le prévoit le sujet.

## 10. Utilisation de l'IA

**Déclaration (le sujet l'exige dans le compte-rendu avant la démonstration).**
Le code, les tests, les expériences et ce README ont été produits par un
assistant IA (Claude, d'Anthropic) à partir du sujet et du squelette fourni,
en deux passes : une réalisation des étapes 1 à 7, puis une passe de
correction (robustesse des fichiers ouverts, index périmé, validations,
optimiseur à base de coût, tests supplémentaires). Cela représente
**environ 100 % du code ajouté**. L'IA a exécuté les tests et les
expériences ; les résultats chiffrés viennent de ces exécutions.

**À compléter par le binôme avant la démonstration.** Seules des personnes
peuvent dire ce qu'elles ont relu, exécuté, modifié ou réécrit ; ce tableau
est volontairement laissé vide.

| Partie | Écrit par l'IA | Relu / exécuté par nous | Modifié ou réécrit par nous | Part de notre travail |
|---|---|---|---|---|
| Projection, double boucle (1-2) | oui | à remplir | à remplir | à remplir |
| `TableDisque`, `FullScanDisque` (3-4) | oui | à remplir | à remplir | à remplir |
| Index, jointure indexée (5-6) | oui | à remplir | à remplir | à remplir |
| Tri-fusion, optimiseur (6 bis, 7) | oui | à remplir | à remplir | à remplir |
| Tests et expériences | oui | à remplir | à remplir | à remplir |

## 11. Pour la démonstration

Chaque membre doit pouvoir expliquer au moins une partie, justifier les
compteurs, prévoir l'effet d'un changement de paramètre et citer les limites
(§9). Repères vérifiables avec `python -m bd.experience_blocs` :

- Si la taille de bloc T passe de 10 à 100 sur 10 000 tuples : blocs chargés
  1 000 → 100 (⌈N/T⌉) ; tuples décodés inchangés (10 000) ; `appels_next`
  inchangé (10 001) ; octets lus inchangés (200 000) ; temps un peu plus
  court, le gain se tasse vite car le décodage domine.
- `appels_next` vaut N + 1 car l'appel qui renvoie `None` est compté.
- Une jointure double boucle de Ng × Nd tuples relit la droite Ng fois :
  Ng × ⌈Nd/T⌉ blocs. Passer T de 100 à 1000 sur 1 000 × 1 000 tuples fait
  tomber ces blocs de 10 000 à 1 000.
- L'index n'est pas toujours gagnant : avec peu de clés distinctes, chaque
  résultat coûte un accès direct (le test `test_cle_unique_double_boucle_conservee`
  le montre), et l'optimiseur le sait.
