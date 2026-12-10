# Projet mini-SGBD — version Python (package `bd`)

Opérateurs relationnels, stockage disque par blocs, index par hachage,
jointures et optimiseur simplifié. Étapes 1 à 6 réalisées, ainsi que les
étapes facultatives 6 bis (tri-fusion) et 7 (optimiseur).

## 1. Exécution

Python 3.9+ (testé avec 3.13), sans dépendance externe. Python n'a pas
d'étape de compilation : toutes les commandes se lancent **depuis ce dossier**.

| Commande | Rôle |
|---|---|
| `python -m bd.main1` | exemples d'exécution de tous les opérateurs (sortie : `exemples_execution.txt`) |
| `python -m unittest discover -s tests -v` | 23 tests unitaires (cas limites compris) |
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
| `optimiseur.py` | `Catalogue`, `Optimiseur` | 7 |

Tous les nouveaux opérateurs implémentent `Operateur` et ne consomment leurs
sources que par `open()/next()/close()`. On peut donc enchaîner, par exemple,
`Projection(FiltreEgalite(FullScanDisque(t), 0, 10), [1])`.

**Modifications des classes fournies** (toutes rétro-compatibles) :
- `Tuple` : ajout de `depuis_liste`, `concat` (format de jointure : gauche puis
  droite), `__eq__` et `__repr__`. Ces ajouts évitent de dupliquer du code et
  rendent les tests lisibles ; la représentation `att` est inchangée.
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
  petit-boutiste (`struct '<i'`). Un tuple de A attributs occupe 4A octets et
  le tuple n°i commence à **offset(i) = i × A × 4**.
- **`<nom>.tbl.meta`** : petit fichier texte qui contient A. Le nombre de
  tuples se déduit de la taille du fichier : taille / 4A.
- **`TableDisque`** :
  - `creer` / `depuis_operateur` / `ajouter` : écriture des tuples ;
  - `encoder` / `decoder` : (dé)sérialisation ;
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
  ±2³¹.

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

**Résultats : 10 000 tuples de 5 attributs (200 000 octets), médiane de 5 parcours**

| Tuples/bloc | Blocs attendus | Blocs chargés | Tuples décodés | Temps (ms) | Débit (tuples/s) |
|---:|---:|---:|---:|---:|---:|
| 1 | 10 000 | 10 000 | 10 000 | 31,8 | 314 000 |
| 10 | 1 000 | 1 000 | 10 000 | 9,7 | 1 033 000 |
| 100 | 100 | 100 | 10 000 | 7,6 | 1 310 000 |
| 500 | 20 | 20 | 10 000 | 7,0 | 1 429 000 |
| 1000 | 10 | 10 | 10 000 | 6,9 | 1 441 000 |

À titre de référence, le même parcours en mémoire (`FullScanTableMemoire`)
prend 1,5 ms. Les résultats sur 100 000 tuples sont dans
`resultats_blocs.txt`. Les temps varient d'une machine à l'autre ; les
compteurs, eux, sont exacts.

**Analyse :**
- Le nombre de tuples décodés reste 10 000 dans tous les cas. Le nombre de
  blocs vérifie exactement N_blocs = ⌈N_tuples / T⌉.
- Chaque chargement coûte un appel système et un appel Python, quelle que
  soit sa taille. Passer de 1 à 10 tuples par bloc divise donc le temps
  par 3,3.
- Au-delà d'environ 100 tuples par bloc, le gain devient marginal. Le temps
  est alors dominé par le décodage des tuples, qui reste fixé à N, et le
  fichier est déjà dans le cache du système d'exploitation.
- Sur un vrai disque sans cache, le gain des gros blocs serait bien plus
  marqué. En contrepartie, un bloc plus grand occupe plus de mémoire tampon.
- Le parcours disque reste environ 5 fois plus lent que le parcours mémoire,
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
total. Résultats avec 1000 × 1000 tuples et des blocs de 100
(`resultats_jointures.txt`) :

| Jointure | Clés dans [0,500[ : 1 985 résultats | Clés dans [0,10[ : 100 309 résultats |
|---|---:|---:|
| Double boucle (10 000 blocs internes, 10⁶ comparaisons) | 960 ms | 958 ms |
| Index : construction seule (1 parcours, 10 blocs) | 1,0 ms | 0,9 ms |
| Index : total, construction incluse | 10 ms | 405 ms |
| Tri-fusion (en mémoire) | 4,5 ms | 70 ms |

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
  `Optimiseur.optimiser(plan)` parcourt l'arbre récursivement et remplace
  chaque `JointureDoubleBoucle` dont un côté est un `FullScanDisque` indexé
  sur l'attribut de jointure par une `JointureIndex`.
  - Si l'index est à gauche, l'option `interne_a_gauche` conserve le format
    « gauche puis droite ».
  - Si les deux côtés sont indexés, la plus grande table devient la relation
    interne.
  - Les autres opérateurs sont reconstruits avec leurs enfants optimisés.
  - Les tests vérifient que le plan optimisé donne le même résultat que le
    plan initial.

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
  ne permet pas les recherches par intervalle.
- Il n'y a pas de gestionnaire de tampons partagé.
- Seuls des entiers 32 bits sont gérés, et un seul écrivain à la fois.
- La tri-fusion tient les relations en mémoire.
- L'optimiseur ne reconnaît que les index posés directement sur un
  `FullScanDisque` et n'a pas de modèle de coût.

## 10. Utilisation de l'IA

Le code, les tests et ce README ont été produits par un assistant IA
(Claude, d'Anthropic), à partir du sujet et du squelette fourni, soit environ
**100 % du code ajouté**. Le binôme doit relire, exécuter et comprendre
l'ensemble avant la démonstration, et **compléter cette section** avec ce
qu'il a lui-même vérifié, modifié ou réécrit, et les proportions
correspondantes.
