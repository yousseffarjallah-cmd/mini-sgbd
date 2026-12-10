# Préparation de la soutenance — mini-SGBD

Objectif : que chacun de nous deux maîtrise **sa moitié en profondeur**, le
**tronc commun** parfaitement, et l'autre moitié **dans les grandes lignes**.
Le prof demande que « chaque membre explique au moins une partie » et qu'on
sache « modifier un paramètre et prévoir l'effet » : les deux sont préparés ici.

| | Youssef | Baouab |
|---|---|---|
| Tronc commun (§1) | ✅ | ✅ |
| Étapes | 1, 2, 3, 4 : opérateurs mémoire, stockage disque, blocs | 5, 6, 6 bis, 7 : index, jointures, optimiseur |
| Fichiers | `projection.py`, `jointure_double_boucle.py`, `table_disque.py`, `full_scan_disque.py`, `experience_blocs.py` | `index_hachage.py`, `jointure_index.py`, `jointure_tri_fusion.py`, `optimiseur.py`, `experience_jointures.py` |
| Démo à lancer | `python -m bd.main1` (début) + `python -m bd.experience_blocs` | `python -m bd.main1` (fin) + `python -m bd.experience_jointures` + `python -m bd.experience_jointures 1000 1000 10` |
| Tests à connaître | classes `TestProjection`, `TestJointureDoubleBoucle`, `TestTableDisque`, `TestCompteurs` | classes `TestIndex`, `TestJointures`, `TestOptimiseur` |

Méthode conseillée (≈ 2 h chacun) : lire ses fichiers ligne à ligne avec ce
guide ouvert → lancer sa démo → répondre **à voix haute** aux questions de
sa partie sans regarder les réponses → s'interroger mutuellement (chacun pose
à l'autre les questions « croisées » du §4).

---

## 1. Tronc commun (les DEUX doivent le savoir par cœur)

### 1.1 Le modèle itérateur open / next / close
- `open()` : prépare l'exécution (remet un curseur à 0, ouvre un fichier,
  construit un index si besoin) et **se propage aux sources**.
- `next()` : renvoie **un** tuple, ou `None` quand c'est fini. C'est le
  consommateur (le haut de l'arbre) qui « tire » les tuples : modèle *pull*.
- `close()` : libère les ressources (fermer le fichier) et se propage.
- Intérêt : on compose les opérateurs comme des briques ; **pipeline** : un
  tuple traverse tout l'arbre sans que les résultats intermédiaires soient
  stockés (sauf pour le tri-fusion, qui doit tout lire pour trier).

### 1.2 L'arbre d'exécution
Exemple de `main1` : `Projection(FiltreEgalite(FiltreEgalite(FullScan(r), 2, 5), 3, 4), [0, 4])`.
Le `next()` de la projection appelle le `next()` du filtre, qui appelle
celui du filtre du dessous, qui appelle le scan. Les feuilles sont toujours
des scans (mémoire ou disque) ou un accès par index.

### 1.3 Le Tuple
- Un tableau d'entiers `att` ; attribut n°0 = `att[0]`.
- Ajouts que nous avons faits (à savoir justifier, le sujet le demande) :
  `depuis_liste`, `concat` (format de jointure : gauche puis droite),
  `__eq__` (pour comparer dans les tests). La représentation n'a pas changé.

### 1.4 La règle d'architecture du sujet
« Un opérateur ne doit pas accéder directement aux structures internes de
sa source. » → la projection, le filtre, les jointures n'appellent que
`open/next/close` sur leurs sources. Seuls les **scans** (et l'index)
connaissent le stockage. C'est pour ça qu'un même filtre marche en mémoire
et sur disque.

### 1.5 Les chiffres clés à connaître
| Quoi | Valeur |
|---|---|
| Taille d'un tuple de A attributs | 4A octets |
| Offset du tuple n°i | i × A × 4 |
| Blocs pour N tuples, T par bloc | ⌈N / T⌉ |
| Appels à `next()` pour un parcours complet de N tuples | N + 1 (le dernier renvoie `None`) |
| Comparaisons de la double boucle | Ng × Nd |
| Blocs lus par la double boucle sur disque | ⌈Ng/T⌉ + Ng × ⌈Nd/T⌉ |
| Jointure indexée | construction ⌈Nd/T⌉ blocs + Ng recherches + 1 accès direct par résultat |
| Expérience : 10 000 tuples, bloc 1 → 1000 | 10 000 → 10 blocs ; 31,8 ms → 6,9 ms |
| Jointures 1000 × 1000 (clés dans [0,500[) | double boucle ≈ 960 ms, index ≈ 10 ms |

### 1.6 Usage de l'IA
Le sujet impose de le documenter (section 10 du README). Soyez honnêtes à
l'oral : le prof évalue surtout votre **compréhension**. Phrase type :
« Le code a été généré avec une IA ; nous l'avons relu, exécuté, testé et
nous sommes capables d'en expliquer chaque partie et ses limites. »
**Complétez la section 10 ensemble avant de rendre.**

---

## 2. Partie YOUSSEF — étapes 1 à 4

### 2.1 `Projection` (`bd/projection.py`)
- Constructeur : une source + une liste d'indices.
- `next()` (l.24) : lit un tuple de la source ; s'il est `None` → `None` ;
  sinon crée un **nouveau** tuple `[t.att[i] for i in indices]`.
- `open/close` : transmis à la source.

**Questions probables du prof**
1. *Pourquoi créer un nouveau tuple au lieu de modifier celui de la source ?*
   → `FullScanTableMemoire` renvoie les objets **stockés dans la table**
   (pas des copies). Modifier `t.att` corromprait la table. Le test
   `test_table_vide_et_source_intacte` le vérifie.
2. *Votre projection élimine-t-elle les doublons ?* → Non, ce n'est pas un
   DISTINCT. `[[1,2,3],[1,5,3]]` projeté sur `[2,0]` donne deux fois `[3,1]`.
   Pour faire un DISTINCT il faudrait un ensemble (`set`) des tuples déjà vus
   ou trier : ce serait un opérateur **bloquant** / coûteux en mémoire.
3. *Projection sur `[3, 0]` ?* → l'ordre demandé est respecté : `[25, 12]`.
4. *Que se passe-t-il avec un indice trop grand ?* → `IndexError` Python au
   premier tuple (pas de vérification au constructeur car la projection ne
   connaît pas l'arité de sa source : limite assumée).
5. *Coût ?* → O(N × k) avec k le nombre d'attributs gardés ; aucune mémoire
   supplémentaire (pipeline).

### 2.2 `JointureDoubleBoucle` (`bd/jointure_double_boucle.py`)
Lire `next()` (l.32) avec ce schéma :
```
boucle :
  si pas de tuple gauche courant : le lire ; si None -> FIN
  lire un tuple droit
  si None (droite épuisée) : close() + open() la droite, oublier le gauche, recommencer
  comparer ; si égal -> renvoyer concat(gauche, droit)
```
- L'état (`courant_g`) est gardé **entre deux appels** à `next()` : c'est ce
  qui permet de renvoyer un résultat puis de reprendre là où on s'était arrêté.
- Compteur `comparaisons` = Ng × Nd (vérifié : 16 pour 4 × 4).

**Questions probables**
1. *Il n'y a pas de `rewind()`, comment recommencez-vous la droite ?* →
   `close()` puis `open()` : nos scans repartent du début à `open()`
   (mémoire : `position = 0` ; disque : on rouvre le fichier).
   Limite : ça ne marche que si la source droite est « rejouable ».
2. *Coût ?* → Ng × Nd comparaisons ; sur disque la droite est relue Ng fois :
   mesuré 10 000 blocs pour 1000 × 1000 avec T = 100. Quadratique.
3. *Cas limites ?* → gauche vide : fin immédiate ; droite vide : chaque
   tuple gauche déclenche un close/open de la droite puis rien (résultat
   vide, Ng réouvertures inutiles — amélioration possible : détecter qu'elle
   est vide) ; clé sans correspondance : simplement pas de résultat ; clés
   répétées : toutes les combinaisons sont produites (10 → 2 × 2 = 4 résultats).
4. *Format du résultat ?* → attributs gauches puis droits : arité Ag + Ad.
   Emp(1,10) ⋈ Serv(10,1) → `[1, 10, 10, 1]`.
5. *Quelle table mettre à gauche ?* → la plus petite à gauche réduit le
   nombre de relectures de la droite (en blocs : Ng × ⌈Nd/T⌉) ; le nombre de
   comparaisons, lui, reste Ng × Nd.
6. *Ordre des résultats ?* → ordre des tuples gauches, puis pour chacun
   l'ordre des tuples droits.

### 2.3 `TableDisque` (`bd/table_disque.py`)
- Format : fichier `.tbl` sans en-tête, entiers signés 4 octets
  petit-boutistes (`struct "<i"`), tuples à la suite. Métadonnée dans
  `.tbl.meta` (texte : le nombre d'attributs A).
- `nb_tuples()` = taille du fichier / 4A → pas besoin de stocker N.
- `creer` (écrase et écrit), `depuis_operateur` (matérialise n'importe
  quel flux, ex. un scan mémoire → copie sur disque), `ajouter` (append).
- `encoder` / `decoder` : `struct.Struct("<iiiii").pack/unpack_from`.
- `lire_tuple(f, i)` (l.107) : `seek(offset(i))` puis lecture de 4A octets
  → **accès direct**, utilisé par l'index (partie de Baouab).
- `ouvrir_lecture` : `open(..., "rb", buffering=0)`.

**Questions probables**
1. *Pourquoi ce format est simple ?* → taille fixe ⇒ position calculable :
   offset(i) = i × A × 4. Ex. A = 5, tuple n°42 → 840.
2. *Pourquoi un fichier `.meta` plutôt qu'un en-tête ?* → garder exactement
   la formule du sujet (pas de décalage) ; le nombre de tuples se déduit de
   la taille du fichier. Alternative valable : un en-tête de 4 octets et
   offset(i) = 4 + i × 4A.
3. *Pourquoi `struct` / équivalent Java ?* → convertir des entiers en octets
   binaires de taille fixe ; `<` = little-endian, `i` = int 32 bits signé.
   En Java : `RandomAccessFile` (seek + readInt) ou `DataInputStream`.
4. *Pourquoi `buffering=0` ?* → par défaut Python lit par paquets de 8 Kio
   même si on demande 20 octets : notre compteur de blocs ne voudrait plus
   rien dire. Sans tampon Python, **chaque bloc = un vrai appel système**.
   Conséquence : `read()` peut rendre moins d'octets que demandé, d'où la
   boucle qui complète (`full_scan_disque.py` l.63).
5. *Limites ?* → que des entiers 32 bits (valeur > 2³¹−1 → erreur struct),
   pas de suppression/mise à jour, pas d'accès concurrent, pas de pages
   avec en-tête comme un vrai SGBD.
6. *Comment avez-vous vérifié ?* → relecture identique à l'écriture (fichier
   vide, 1 tuple, 57 tuples, tailles de bloc 1/2/10/100), valeurs extrêmes
   ±2³¹, taille du fichier = N × 4A, premier entier lu octet par octet.

### 2.4 `FullScanDisque` (`bd/full_scan_disque.py`) — le cœur de l'étape 4
- Tampon `tampon` (octets bruts d'un bloc) + `pos_tampon` (où on en est).
- `next()` (l.73) : `appels_next += 1` ; si le tampon est consommé →
  `_charger_bloc()` ; si fin de fichier → `None` ; sinon décoder **un**
  tuple à `pos_tampon` (`tuples_decodes += 1`) et avancer de 4A.
- `_charger_bloc()` (l.56) : lit T × 4A octets ; si vide → `False` (et
  **pas** de `blocs_charges += 1`) ; sinon `blocs_charges += 1`,
  `octets_lus += len`.
- Compteurs **cumulés** à travers les réouvertures (choix), `reset_compteurs()`.

**Les 3 compteurs — question n°4 et n°6 du sujet, à savoir parfaitement**
| Compteur | Quand il augmente | Parcours complet de N tuples |
|---|---|---|
| `appels_next` | à chaque appel du consommateur | N + 1 |
| `tuples_decodes` | à chaque tuple reconstruit depuis les octets | N |
| `blocs_charges` | à chaque remplissage **non vide** du tampon | ⌈N/T⌉ |

- *Que représente exactement le compteur de blocs ?* → le nombre de lectures
  faites par **notre opérateur** pour remplir son tampon. **Pas** le nombre
  d'accès physiques au disque : le système d'exploitation garde le fichier
  en cache (et un disque lit par secteurs/pages).
- *Pourquoi décoder « paresseusement » ?* → on ne paie le décodage que des
  tuples réellement demandés. Ex. si le consommateur s'arrête après 15
  tuples avec T = 10 : 2 blocs chargés, 15 décodés (test
  `test_vide_et_arret_anticipe`). C'est ce qui rend les compteurs
  « décodés » et « blocs » vraiment différents.
- *Pourquoi les compteurs sont cumulés ?* → dans une double boucle la droite
  est rouverte Ng fois : le cumul montre le vrai coût (10 000 blocs).

### 2.5 L'expérience (`bd/experience_blocs.py`, résultats dans le README §5)
| T | 1 | 10 | 100 | 500 | 1000 |
|---|---:|---:|---:|---:|---:|
| Blocs | 10 000 | 1 000 | 100 | 20 | 10 |
| Temps (ms) | 31,8 | 9,7 | 7,6 | 7,0 | 6,9 |

**Interprétation à savoir dire :**
- Tuples décodés constant (10 000), blocs = ⌈N/T⌉ exactement.
- Chaque chargement a un **coût fixe** (appel système + appel Python) : en
  regroupant, on le paie ⌈N/T⌉ fois au lieu de N → ×3,3 plus rapide de 1 à 10.
- Au-delà de ~100 le temps plafonne : il est dominé par le décodage des
  10 000 tuples (incompressible) et le fichier est en cache mémoire.
- Sur un vrai disque (sans cache, avec latence), l'écart serait bien plus
  grand. Inconvénient des gros blocs : mémoire du tampon, lecture inutile si
  on s'arrête tôt.
- Mémoire vs disque : 1,5 ms contre ~7 ms : coût de la lecture + désérialisation.
- On prend la **médiane** de 5 parcours pour lisser le bruit et le 1er
  parcours « à froid ».

**« Modifiez un paramètre et prévoyez l'effet » (le prof aime ça) :**
- T = 7, N = 10 000 → ⌈10000/7⌉ = **1429** blocs, 10 000 décodés, 10 001 next.
- T = 20 000 > N → **1** bloc.
- N = 0 → 0 bloc, 0 décodé, 1 appel à next.
- Filtre `A0 = 3` au-dessus du scan : les compteurs **du scan** ne changent
  pas (le filtre lit tout) ; seul le nombre de résultats baisse.
- A = 10 au lieu de 5 : même nombre de blocs, mais chaque bloc fait 2× plus
  d'octets (`octets_lus` double).

---

## 3. Partie BAOUAB — étapes 5, 6, 6 bis, 7

### 3.1 `IndexHachage` (`bd/index_hachage.py`)
- Structure : `dict[int, list[int]]` = valeur de l'attribut → **numéros**
  des tuples qui ont cette valeur. Ex. du main : `{10: [0, 2], 20: [1], 30: [3]}`.
- `construire()` (l.34) : **un seul** parcours `FullScanDisque` (blocs de
  100), un compteur `position` qui avance de 1 par tuple,
  `index.setdefault(valeur, []).append(position)`. Mesure temps, tuples, blocs.
- `rechercher(v)` (l.51) : `index.get(v, [])` → liste vide si absente.
- `RechercheIndex` : opérateur de **sélection par index** (équivalent de
  scan + filtre, mais ne relit que les tuples trouvés par `lire_tuple`).

**Questions probables**
1. *Comment l'index retrouve-t-il les tuples ?* (question 7 du sujet) → on
   hache la clé (le `dict` Python est une table de hachage) → accès en O(1)
   en moyenne à la liste des numéros → pour chaque numéro i on fait
   `seek(i × A × 4)` et on lit 4A octets.
2. *Position = numéro ou offset ?* → numéro (plus petit, indépendant de A) ;
   l'offset se calcule à la relecture. L'important : être **cohérent** partout.
3. *Valeur présente plusieurs fois ? absente ?* → liste de toutes les
   positions (12 → [0, 4, 9]) ; absente → `[]`, pas d'exception (tests).
4. *Pourquoi tenir compte du coût de construction ?* (question 8) → il faut
   lire **toute** la table une fois (10 blocs ici) et occuper de la mémoire.
   Pour une seule recherche, autant faire un scan + filtre ! L'index est
   rentable s'il sert à beaucoup de recherches (ex. Ng recherches d'une
   jointure) ou est réutilisé entre requêtes.
5. *Collisions ?* → gérées par le `dict` Python ; deux tuples avec la même
   valeur ne sont pas une collision mais une entrée avec plusieurs positions.
6. *Hachage vs B+ ?* → hachage : égalité seulement, O(1). B+ : arbre
   équilibré, feuilles triées et chaînées → égalité en O(log n) **et
   intervalles** (`A0 BETWEEN 5 AND 9`, `<`), parcours trié. Le hachage ne
   permet pas `WHERE A0 < 5`.
7. *Limites ?* → index en mémoire, perdu à la fin du programme (non
   persistant) ; **pas mis à jour** si on fait `table.ajouter()` après sa
   construction (il faut le reconstruire) ; un seul attribut.

### 3.2 `JointureIndex` (`bd/jointure_index.py`)
- `open()` (l.39) : construit l'index s'il ne l'est pas (coût inclus),
  ouvre la source externe et le fichier interne.
- `next()` (l.49) : tant qu'il n'y a plus de position en attente → lire un
  tuple externe, chercher sa clé dans l'index (`recherches += 1`) ; puis
  relire **un** tuple interne par `lire_tuple` (accès direct) et renvoyer la
  concaténation. Les positions restantes sont gardées pour les appels suivants.
- `interne_a_gauche` : sert à l'optimiseur pour garder « gauche puis droite »
  quand l'index est sur la table de gauche.

**Questions probables**
1. *Principe ?* → les 5 étapes du sujet : parcourir l'externe, lire la clé,
   chercher dans l'index de l'interne, relire les positions, concaténer.
2. *Comment ça remplace le parcours complet de l'interne ?* → au lieu de
   relire les Nd tuples pour chaque tuple externe, on ne lit que les M
   tuples qui correspondent. Coût : construction (⌈Nd/T⌉ blocs) + Ng
   recherches O(1) + M accès directs, contre Ng × Nd comparaisons.
3. *Est-ce toujours plus rapide ?* → **Non** (le sujet insiste) :
   | Cas (1000 × 1000) | double boucle | index (construction incluse) |
   |---|---:|---:|
   | clés dans [0,500[, 1 985 résultats | 960 ms | 10 ms |
   | clés dans [0,10[, 100 309 résultats | 958 ms | 405 ms |
   Avec peu de valeurs distinctes, chaque clé a ~100 correspondances : on
   fait 100 309 **accès aléatoires** (seek + petite lecture), bien plus chers
   qu'une lecture séquentielle par blocs. Sur un vrai disque ce serait pire.
   Aussi : si l'externe est minuscule (1 tuple), construire l'index coûte
   plus que de parcourir l'interne une fois.
4. *Quelle table indexer ?* → l'**interne**, celle qu'on cherche ; en
   général la plus grande, et on parcourt la plus petite.
5. *Ordre des résultats ?* → le même que la double boucle (positions
   croissantes) — le test le vérifie avec `assertEqual`.
6. *Compteurs ?* → `recherches` = Ng ; `tuples_internes_lus` = nombre de
   résultats (5 dans le main : 4 recherches, 5 relectures).

### 3.3 `JointureTriFusion` (`bd/jointure_tri_fusion.py`) — facultatif
- `open()` : lit **toute** chaque source et la trie sur sa clé (`sorted`).
- `_paquet_suivant()` (l.55) : deux curseurs `ig`, `id` ; clé gauche <
  clé droite → avancer gauche ; > → avancer droite ; égales → délimiter le
  paquet de tuples de même clé de chaque côté et produire **leur produit
  cartésien** (gère les clés répétées).

**Questions probables**
1. *Un index est-il indispensable ?* → **Non**. Il suffit que les deux
   relations soient triées sur la clé : on les trie avant la fusion (ici en
   mémoire ; un SGBD fait un **tri externe** : runs triés écrits sur disque
   puis fusion). Un index B+ (ordonné) ou des données déjà triées
   permettent de **sauter le tri**. Un index par hachage ne sert à rien
   pour le tri.
2. *Coût ?* → sans index : tri O(Ng log Ng + Nd log Nd) + fusion
   O(Ng + Nd + résultat) ; chaque relation n'est lue qu'**une** fois. Avec
   index ordonné : seulement la fusion, linéaire.
3. *Défaut de votre implémentation ?* → elle est **bloquante** (rien n'est
   produit avant d'avoir tout lu et trié) et tient tout en mémoire.
4. *Ordre des résultats ?* → trié par clé (différent de la double boucle :
   les tests comparent donc des multiensembles avec `Counter`).

### 3.4 `Optimiseur` (`bd/optimiseur.py`) — facultatif
- `Catalogue` : dictionnaire (fichier de la table, attribut) → index.
- `optimiser(op)` (l.46) : **récursif**. Pour une `JointureDoubleBoucle` :
  optimiser d'abord les deux enfants ; chercher un index sur
  (table droite, cd) et (table gauche, cg) ; si les deux existent, la plus
  grande table devient interne ; remplacer par `JointureIndex` (avec
  `interne_a_gauche=True` si l'index est à gauche). Pour un filtre / une
  projection / autre jointure : reconstruire avec les enfants optimisés.
- Exemple du main : `Projection(JointureDoubleBoucle(emp, serv, 1, 0), [0,3])`
  devient `Projection(JointureIndex(emp, index(serv.A0), 1), [0,3])`, même
  résultat.

**Questions probables**
1. *Comment détecter qu'un index est utilisable ?* → l'enfant doit être
   **directement** un `FullScanDisque` et le catalogue doit avoir un index
   sur **cette table et cet attribut** de jointure (index sur un autre
   attribut → pas de réécriture, testé).
2. *Pourquoi `interne_a_gauche` ?* → la `JointureIndex` met l'externe
   d'abord ; si on indexe la gauche, l'externe est la droite, il faut
   inverser pour que le plan optimisé produise **exactement** le même
   format de tuple (les projections au-dessus utilisent des indices !).
3. *Limites ?* → pas de modèle de coût (on remplace dès que possible, même
   dans le cas peu sélectif où ce n'est pas rentable — cf. 405 ms), ne voit
   pas un index si un filtre est entre la jointure et le scan, ne réordonne
   pas les jointures, ne pousse pas les sélections vers le bas.
4. *Comment vérifier qu'il est correct ?* → exécuter le plan initial et le
   plan optimisé et comparer les résultats (`TestOptimiseur`).

### 3.5 Les tests (`tests/test_bd.py`)
23 tests. Principe : comparer chaque jointure à une **référence** écrite en
une ligne (`jointure_reference` : double compréhension de listes), sur des
cas fixés **et** sur des tables aléatoires (graine fixée pour la
reproductibilité). Lancer : `python -m unittest discover -s tests -v`.

---

## 4. Questions croisées (chacun pose celles-ci à l'autre)

À Baouab (sur la partie de Youssef) :
1. Différence entre un appel à `next()`, un tuple décodé et un bloc chargé ?
2. Combien de blocs pour 10 000 tuples avec 7 tuples par bloc ? (1429)
3. Offset du tuple n°42 si A = 5 ? (840)
4. Coût de la double boucle ? (Ng × Nd)

À Youssef (sur la partie de Baouab) :
1. Que contient l'index pour la table serv du main ? (`{10:[0,2], 20:[1], 30:[3]}`)
2. Pourquoi la jointure indexée n'est-elle pas toujours plus rapide ?
3. Le tri-fusion a-t-il besoin d'un index ? (non, d'un tri)
4. Que fait l'optimiseur si l'index est sur la mauvaise colonne ? (rien)

## 5. Questions « pièges » que le prof peut poser à n'importe qui
- *Pourquoi `next()` renvoie `None` et pas une exception ?* → convention du
  sujet (Java : `null`) ; le consommateur boucle `while (t := op.next()) is not None`.
- *Que se passe-t-il si on appelle `next()` avant `open()` ?* → mémoire :
  marche par hasard (position initialisée à 0) ; disque : `RuntimeError`
  explicite.
- *Peut-on parcourir deux fois ?* → oui, `open()` remet au début (testé).
- *Pourquoi la double boucle doit-elle rouvrir la droite alors que la
  gauche n'est lue qu'une fois ?* → la gauche est la boucle externe.
- *Où est le « pipeline » cassé ?* → tri-fusion (bloquant), construction de
  l'index (lit tout avant de produire).
- *Que mesure vraiment votre temps ?* → temps « mur » (`perf_counter`) d'un
  parcours, médiane de 5, fichier probablement en cache OS : ce n'est pas
  le temps d'accès disque réel.
- *Améliorations possibles ?* → gestionnaire de tampons partagé (LRU), index
  B+ persistant, jointure par hachage (construire une table de hachage sur
  la petite relation à la volée), modèle de coût dans l'optimiseur.

## 6. Déroulé de démo proposé (≈ 5 min)
1. **Youssef** : `python -m bd.main1` → montrer filtre, projection
   (doublons, ordre), double boucle (clé 10 répétée, 99 sans
   correspondance), scan disque et ses compteurs (2 blocs pour 4 tuples,
   T = 3 ; cumul après réouverture). Puis `python -m bd.experience_blocs` et
   commenter le tableau.
2. **Baouab** : suite de la sortie de `main1` → index, `RechercheIndex`,
   jointure indexée (4 recherches, 5 relectures), tri-fusion, plan optimisé.
   Puis `python -m bd.experience_jointures` et
   `python -m bd.experience_jointures 1000 1000 10` pour montrer que
   l'index n'est pas toujours rentable.
3. Les deux : `python -m unittest discover -s tests -v` (23 OK).
