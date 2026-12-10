# Préparation de la soutenance — mini-SGBD

Objectif : que chacun de nous deux maîtrise **sa moitié en profondeur**, le
**tronc commun** parfaitement, et l'autre moitié **dans les grandes lignes**.
Le prof demande que « chaque membre explique au moins une partie » et qu'on
sache « modifier un paramètre et prévoir l'effet » : les deux sont préparés ici.

> Version à jour après la fusion de la branche `corrections-robustesse-optimiseur`
> (Baouab) : format gros-boutiste, index périmé détecté, optimiseur à base de
> coût, 42 tests. Les temps cités sont ceux du README (machine de Baouab) ;
> ils changent d'une machine à l'autre, **les compteurs, eux, sont exacts**.

| | Youssef | Baouab |
|---|---|---|
| Tronc commun (§1) | ✅ | ✅ |
| Étapes | 1, 2, 3, 4 : opérateurs mémoire, stockage disque, blocs | 5, 6, 6 bis, 7 : index, jointures, optimiseur |
| Fichiers | `tuple.py`, `projection.py`, `jointure_double_boucle.py`, `table_disque.py`, `full_scan_disque.py`, `experience_blocs.py` | `index_hachage.py`, `jointure_index.py`, `jointure_tri_fusion.py`, `optimiseur.py`, `experience_jointures.py` |
| Démo à lancer | `python -m bd.main1` (début) + `python -m bd.experience_blocs` | `python -m bd.main1` (fin) + `python -m bd.experience_jointures` + `python -m bd.experience_jointures 1000 1000 10` |
| Tests à connaître | `TestProjection`, `TestJointureDoubleBoucle`, `TestTableDisque`, `TestCompteurs`, `TestTuple`, `TestValidations` | `TestIndex`, `TestJointures`, `TestOptimiseur`, `TestCyclesDeVie`, `TestFraicheurIndex`, `TestOptimiseurCout` |

Méthode conseillée (≈ 2 h chacun) : lire ses fichiers ligne à ligne avec ce
guide ouvert → lancer sa démo → répondre **à voix haute** aux questions de
sa partie sans regarder les réponses → s'interroger mutuellement (chacun pose
à l'autre les questions « croisées » du §4).

---

## 1. Tronc commun (les DEUX doivent le savoir par cœur)

### 1.1 Le modèle itérateur open / next / close
- `open()` : prépare l'exécution (remet un curseur à 0, ouvre un fichier,
  construit ou reconstruit un index si besoin) et **se propage aux sources**.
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
  `__eq__` (comparaison par valeur, pour les tests). La représentation n'a
  pas changé.
- Un `Tuple` est volontairement **non hachable** (`__hash__ = None`) : il est
  modifiable et comparé par valeur ; si son hash changeait quand `att`
  change, il « disparaîtrait » d'un `set` ou d'un `dict`. Pour compter des
  tuples, on utilise `tuple(t.att)` (c'est ce que font les tests).

### 1.4 La règle d'architecture du sujet
« Un opérateur ne doit pas accéder directement aux structures internes de
sa source. » → la projection, le filtre, les jointures n'appellent que
`open/next/close` sur leurs sources. Seuls les **scans** (et l'index)
connaissent le stockage. C'est pour ça qu'un même filtre marche en mémoire
et sur disque. Exception assumée : l'**optimiseur** et le **catalogue**
inspectent l'arbre (`op.table`, `op.opg`…) — c'est justement leur rôle.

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
| Expérience : 10 000 tuples, bloc 1 → 1000 | 10 000 → 10 blocs ; 36,0 ms → 15,1 ms |
| Jointures 1000 × 1000 (clés dans [0,500[) | double boucle ≈ 1 780 ms, index ≈ 13,5 ms |
| Tests | 42, tous OK |

### 1.6 Usage de l'IA
Le sujet impose de le documenter. La section 10 du README contient la
déclaration et un **tableau « à remplir »** (relu / modifié / part de notre
travail) : **remplissez-le ensemble avant de rendre**, honnêtement. À l'oral,
le prof évalue surtout votre **compréhension**. Phrase type : « Le code a été
généré avec une IA ; nous l'avons relu, exécuté, testé et nous sommes
capables d'en expliquer chaque partie et ses limites. »

---

## 2. Partie YOUSSEF — étapes 1 à 4

### 2.1 `Projection` (`bd/projection.py`)
- Constructeur : une source + une liste d'indices. Il **refuse** une liste
  vide ou un indice négatif / non entier (`ValueError`).
- `next()` (l.30) : lit un tuple de la source ; s'il est `None` → `None` ;
  sinon crée un **nouveau** tuple `[t.att[i] for i in indices]`.
- `open/close` : transmis à la source.

**Questions probables du prof**
1. *Pourquoi créer un nouveau tuple au lieu de modifier celui de la source ?*
   → `FullScanTableMemoire` renvoie les objets **stockés dans la table**
   (pas des copies). Modifier `t.att` corromprait la table. Le test
   `test_table_vide_et_source_intacte` le vérifie.
2. *Votre projection élimine-t-elle les doublons ?* → Non, ce n'est pas un
   DISTINCT. `[[1,2,3],[1,5,3]]` projeté sur `[2,0]` donne deux fois `[3,1]`.
   Pour faire un DISTINCT il faudrait un ensemble des tuples déjà vus
   (`set` de `tuple(t.att)`) ou un tri : opérateur **bloquant** / coûteux en
   mémoire.
3. *Projection sur `[3, 0]` ?* → l'ordre demandé est respecté : `[25, 12]`.
4. *Indice invalide ?* → négatif ou liste vide : refusé **au constructeur**.
   Indice trop grand (ex. 9 pour 4 attributs) : `IndexError` au premier
   tuple, car la projection ne connaît pas l'arité de sa source (elle ne
   voit que `next()`) — limite assumée.
5. *Coût ?* → O(N × k) avec k le nombre d'attributs gardés ; aucune mémoire
   supplémentaire (pipeline).

### 2.2 `JointureDoubleBoucle` (`bd/jointure_double_boucle.py`)
Lire `next()` (l.34) avec ce schéma :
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
- Colonnes de jointure négatives refusées au constructeur.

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
  **gros-boutistes** (`struct ">i"`), tuples à la suite. Métadonnée dans
  `.tbl.meta` (texte : le nombre d'attributs A).
- `nb_tuples()` = taille du fichier / 4A → pas besoin de stocker N ; si la
  taille n'est pas un multiple de 4A → `IOError` (fichier tronqué).
- Écriture : `creer` (écrase et écrit), `depuis_operateur` (matérialise
  n'importe quel flux, ex. un scan mémoire → copie sur disque), `ajouter` et
  `ajouter_plusieurs` (tout est encodé **avant** d'écrire : si un tuple est
  invalide, rien n'est écrit → pas de fichier à moitié modifié).
- `encoder` / `decoder` : `struct.Struct(">iiiii").pack/unpack_from` ; une
  valeur hors de [−2³¹, 2³¹−1] → `ValueError`.
- `lire_tuple(f, i)` (l.135) : `seek(offset(i))` puis lecture de 4A octets
  → **accès direct**, utilisé par l'index (partie de Baouab).
- `signature()` : (taille, date de modification) du fichier — sert à
  l'index pour savoir si la table a changé (partie de Baouab).
- `ouvrir_lecture` : `open(..., "rb", buffering=0)`.

**Questions probables**
1. *Pourquoi ce format est simple ?* → taille fixe ⇒ position calculable :
   offset(i) = i × A × 4. Ex. A = 5, tuple n°42 → 840.
2. *Pourquoi un fichier `.meta` plutôt qu'un en-tête ?* → garder exactement
   la formule du sujet (pas de décalage) ; le nombre de tuples se déduit de
   la taille du fichier. Alternative valable : un en-tête de 4 octets et
   offset(i) = 4 + i × 4A.
3. *Pourquoi `struct` / équivalent Java ?* → convertir des entiers en octets
   binaires de taille fixe ; `>` = gros-boutiste, `i` = int 32 bits signé.
   En Java : `RandomAccessFile` (seek + readInt) ou `DataInputStream`.
4. *Gros-boutiste, pourquoi ?* → c'est l'ordre de `RandomAccessFile` /
   `DataOutputStream` en Java : un fichier écrit par la version Java se relit
   tel quel. Le sujet n'impose pas l'ordre ; il se change en une ligne
   (`ORDRE_OCTETS`). Ex. : 1 s'écrit `00 00 00 01` (gros) et `01 00 00 00`
   (petit). Il faut juste être **cohérent** en lecture et en écriture.
5. *Pourquoi `buffering=0` ?* → par défaut Python lit par paquets de 8 Kio
   même si on demande 20 octets : notre compteur de blocs ne voudrait plus
   rien dire. Sans tampon Python, **chaque bloc = un vrai appel système**.
   Conséquence : `read()` peut rendre moins d'octets que demandé, d'où la
   boucle qui complète (`full_scan_disque.py` l.63).
6. *Limites ?* → que des entiers 32 bits, pas de suppression/mise à jour,
   un seul écrivain à la fois, pas de pages avec en-tête comme un vrai SGBD.
7. *Comment avez-vous vérifié ?* → relecture identique à l'écriture (fichier
   vide, 1 tuple, 57 tuples, tailles de bloc 1/2/10/100), valeurs extrêmes
   ±2³¹, valeur hors plage refusée, fichier tronqué, métadonnée illisible,
   taille du fichier = N × 4A.

### 2.4 `FullScanDisque` (`bd/full_scan_disque.py`) — le cœur de l'étape 4
- Tampon `tampon` (octets bruts d'un bloc) + `pos_tampon` (où on en est).
- `next()` (l.73) : `appels_next += 1` ; si le tampon est consommé →
  `_charger_bloc()` ; si fin de fichier → `None` ; sinon décoder **un**
  tuple à `pos_tampon` (`tuples_decodes += 1`) et avancer de 4A.
  `next()` avant `open()` → `RuntimeError`.
- `_charger_bloc()` (l.56) : lit T × 4A octets ; si vide → `False` (et
  **pas** de `blocs_charges += 1`) ; sinon `blocs_charges += 1`,
  `octets_lus += len`.
- `open()` rappelé sans `close()` : l'ancien fichier est fermé d'abord.
- Compteurs **cumulés** à travers les réouvertures (choix), `reset_compteurs()`.

**Les 3 compteurs — questions n°4 et n°6 du sujet, à savoir parfaitement**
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
| Temps (ms) | 36,0 | 16,9 | 15,4 | 15,1 | 15,1 |

**Interprétation à savoir dire :**
- Tuples décodés constant (10 000), blocs = ⌈N/T⌉ exactement.
- Chaque chargement a un **coût fixe** (appel système + appel Python) : en
  regroupant, on le paie ⌈N/T⌉ fois au lieu de N → ×2,1 plus rapide de 1 à 10
  (×3,3 sur une autre machine : 31,8 → 9,7 ms ; l'**allure** est la même).
- Au-delà de ~100 le temps plafonne : il est dominé par le décodage des
  10 000 tuples (incompressible) et le fichier est en cache mémoire.
- Sur un vrai disque (sans cache, avec latence), l'écart serait bien plus
  grand. Inconvénient des gros blocs : mémoire du tampon, lecture inutile si
  on s'arrête tôt.
- Mémoire vs disque : 4,2 ms contre ~15 ms (≈ 3,5×) : coût de la lecture +
  désérialisation.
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
- `construire()` (l.35) : **un seul** parcours `FullScanDisque` (blocs de
  100), un compteur `position` qui avance de 1 par tuple,
  `index.setdefault(valeur, []).append(position)`. Mesure temps, tuples,
  blocs, et mémorise la `signature()` du fichier.
- `rechercher(v)` (l.68) : renvoie une **copie** de la liste (`[]` si
  absente) : l'appelant ne peut pas corrompre l'index.
- `est_perime()` (l.54) : vrai si la signature du fichier a changé depuis la
  construction. `assurer_a_jour()` (l.59) : construit ou **reconstruit**
  l'index si besoin ; appelé par `open()` de `RechercheIndex` et `JointureIndex`.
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
5. *Et si on ajoute un tuple après avoir construit l'index ?* → les
   positions deviennent incomplètes ; `est_perime()` le voit (taille et date
   de modification du fichier ont changé) et l'opérateur reconstruit tout
   l'index à son `open()` (test `test_jointure_index_voit_les_ajouts`).
   Limites : reconstruction **complète** (pas de mise à jour incrémentale) ;
   un appel direct à `rechercher()` sur un index périmé ne reconstruit pas ;
   la signature repose sur la date du système de fichiers.
6. *Collisions ?* → gérées par le `dict` Python ; deux tuples avec la même
   valeur ne sont pas une collision mais une entrée avec plusieurs positions.
7. *Hachage vs B+ ?* → hachage : égalité seulement, O(1). B+ : arbre
   équilibré, feuilles triées et chaînées → égalité en O(log n) **et
   intervalles** (`A0 BETWEEN 5 AND 9`, `<`), parcours trié. Le hachage ne
   permet pas `WHERE A0 < 5`.
8. *Autres limites ?* → index en mémoire, perdu à la fin du programme (non
   persistant) ; un seul attribut.

### 3.2 `JointureIndex` (`bd/jointure_index.py`)
- `open()` (l.41) : ferme d'abord un éventuel ancien fichier, construit ou
  reconstruit l'index si besoin (coût inclus), ouvre la source externe et
  le fichier interne (si l'ouverture du fichier échoue, l'externe est
  refermée).
- `next()` (l.55) : tant qu'il n'y a plus de position en attente → lire un
  tuple externe, chercher sa clé dans l'index (`recherches += 1`) ; puis
  relire **un** tuple interne par `lire_tuple` (accès direct) et renvoyer la
  concaténation. Les positions restantes sont gardées pour les appels
  suivants. `next()` avant `open()` → `RuntimeError`.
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
   | clés dans [0,500[, 1 985 résultats | 1 779 ms | 13,5 ms |
   | clés dans [0,10[, 100 309 résultats | 1 813 ms | 461 ms |
   Avec peu de valeurs distinctes, chaque clé a ~100 correspondances : on
   fait 100 309 **accès aléatoires** (seek + petite lecture), bien plus chers
   qu'une lecture séquentielle par blocs. Sur un vrai disque ce serait pire.
   Aussi : si l'externe est minuscule, construire l'index coûte plus que de
   parcourir l'interne une fois.
4. *Quelle table indexer ?* → l'**interne**, celle qu'on cherche ; en
   général la plus grande, et on parcourt la plus petite.
5. *Ordre des résultats ?* → le même que la double boucle (positions
   croissantes) — le test le vérifie avec `assertEqual`.
6. *Compteurs ?* → `recherches` = Ng ; `tuples_internes_lus` = nombre de
   résultats (5 dans le main : 4 recherches, 5 relectures).

### 3.3 `JointureTriFusion` (`bd/jointure_tri_fusion.py`) — facultatif
- `open()` (l.48) : lit **toute** chaque source et la trie sur sa clé
  (`sorted`) ; la source est refermée même en cas d'erreur (`try/finally`).
- `_paquet_suivant()` (l.65) : deux curseurs `ig`, `id` ; clé gauche <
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

### 3.4 `Optimiseur` (`bd/optimiseur.py`) — facultatif, à base de coût
- `Catalogue` : dictionnaire (fichier de la table, attribut) → index ;
  `chercher(op, col)` ne trouve un index que si `op` est **directement** un
  `FullScanDisque`.
- `optimiser(op)` (l.126) : **récursif** ; reconstruit filtres, projections
  et jointures avec leurs enfants optimisés, sans modifier l'arbre d'origine.
- `_jointure(op)` (l.141), pour chaque `JointureDoubleBoucle` : estime
  Ng et Nd, puis compare **trois plans** et garde le moins cher (la double
  boucle gagne les égalités) :

| Plan | Coût estimé (unité : 1 tuple lu séquentiellement et comparé) |
|---|---|
| double boucle | Ng × Nd |
| index à droite (gauche = externe) | Ng + (Ng × Nd / V) × 4 (+ Nd si l'index est à construire) |
| index à gauche (droite = externe, `interne_a_gauche`) | Nd + (Nd × Ng / V) × 4 (+ Ng si à construire) |

  V = nombre de clés distinctes de l'index ; Next × Nint / V = nombre estimé
  de résultats (valeurs supposées uniformes) ; **4** = coût d'un accès direct
  par rapport à un tuple lu en séquentiel (`COUT_ACCES_DIRECT`).
- `estimer_cardinalite` (l.75) : scan → taille réelle ; filtre → 10 % de sa
  source ; projection → inchangé ; jointure → Ng × Nd / max(Ng, Nd).
- `decisions` garde toutes les comparaisons chiffrées, `reecritures` les
  remplacements faits.

**Les trois cas du `main1` (à savoir refaire au tableau) :**
| Cas | Double boucle | Index | Décision |
|---|---:|---:|---|
| 4 × 4 tuples, V = 3 | 16 | 4 + 4×4/3×4 ≈ 25 | double boucle conservée |
| 300 × 300, clés dans [0,30[ (index pas encore construit) | 90 000 | 300 + 300×300/30×4 + 300 = 12 600 | jointure indexée |
| 100 × 100, une seule clé | 10 000 | 100 + 100×100/1×4 + 100 = 40 200 | double boucle conservée |

**Questions probables**
1. *D'où vient le coefficient 4 ?* → des mesures : double boucle 1 813 ms
   pour 10⁶ comparaisons ≈ 1,8 µs par comparaison ; index 461 ms pour
   100 309 résultats ≈ 4,6 µs par accès direct → rapport ≈ 2,5 à 4 selon la
   machine ; on prend 4, **prudent** (on préfère la double boucle en cas de
   doute, elle ne dépend d'aucun index).
2. *Pourquoi ne pas toujours prendre l'index ?* → le sujet dit « lorsque
   c'est possible **et pertinent** » ; les mesures montrent que l'index perd
   quand la clé est peu sélective (beaucoup de correspondances = beaucoup
   d'accès aléatoires) ou quand les tables sont minuscules.
3. *Comment l'optimiseur connaît-il V ?* → il lui faut l'index construit :
   `_preparer` le construit si besoin (ce sont les « statistiques » d'un vrai
   SGBD) et compte alors Nint en plus dans le coût. Effet de bord à
   signaler : optimiser peut lancer une construction d'index.
4. *Pourquoi `interne_a_gauche` ?* → la `JointureIndex` met l'externe
   d'abord ; si on indexe la gauche, l'externe est la droite, il faut
   inverser pour que le plan optimisé produise **exactement** le même
   format de tuple (les projections au-dessus utilisent des indices !).
5. *Limites ?* → cardinalités heuristiques (10 % par filtre, uniformité) ;
   un index n'est vu que s'il est **directement** sous la jointure (un
   filtre intercalé le masque) ; ne compare pas le tri-fusion ; ne réordonne
   pas les jointures ; ne pousse pas les sélections vers le bas.
6. *Comment vérifier qu'il est correct ?* → exécuter le plan initial et le
   plan optimisé et comparer les résultats (`TestOptimiseur`, et le main
   vérifie 2 958 tuples des deux côtés pour 300 × 300) ; `TestOptimiseurCout`
   vérifie les décisions dans les deux sens.

### 3.5 Les tests (`tests/test_bd.py`)
42 tests. Principe : comparer chaque jointure à une **référence** écrite en
une ligne (`jointure_reference` : double compréhension de listes), sur des
cas fixés **et** sur des tables aléatoires (graine fixée pour la
reproductibilité). S'y ajoutent : validations (indices, colonnes, valeurs
hors plage), cycles de vie (`next` avant `open`, double `open`, réutilisation
après `close`), fraîcheur de l'index, décisions de l'optimiseur.
Lancer : `python -m unittest discover -s tests -v`.

---

## 4. Questions croisées (chacun pose celles-ci à l'autre)

À Baouab (sur la partie de Youssef) :
1. Différence entre un appel à `next()`, un tuple décodé et un bloc chargé ?
2. Combien de blocs pour 10 000 tuples avec 7 tuples par bloc ? (1429)
3. Offset du tuple n°42 si A = 5 ? (840)
4. Coût de la double boucle ? (Ng × Nd)
5. Comment s'écrit l'entier 1 dans le fichier ? (`00 00 00 01`, gros-boutiste)

À Youssef (sur la partie de Baouab) :
1. Que contient l'index pour la table serv du main ? (`{10:[0,2], 20:[1], 30:[3]}`)
2. Pourquoi la jointure indexée n'est-elle pas toujours plus rapide ?
3. Le tri-fusion a-t-il besoin d'un index ? (non, d'un tri)
4. Pourquoi l'optimiseur garde la double boucle sur les tables 4 × 4 ? (16 < 25)
5. Que se passe-t-il si on ajoute un tuple après avoir construit l'index ?
   (index périmé détecté, reconstruit à l'`open()`)

## 5. Questions « pièges » que le prof peut poser à n'importe qui
- *Pourquoi `next()` renvoie `None` et pas une exception ?* → convention du
  sujet (Java : `null`) ; le consommateur boucle `while (t := op.next()) is not None`.
- *Que se passe-t-il si on appelle `next()` avant `open()` ?* → scan disque,
  jointure indexée, tri-fusion, recherche par index : `RuntimeError`
  explicite. Scan mémoire fourni : marche par hasard (position initialisée
  à 0 dans le constructeur).
- *Peut-on parcourir deux fois ?* → oui, `open()` remet au début (testé).
- *Et si on appelle `open()` deux fois sans `close()` ?* → l'ancien fichier
  est fermé d'abord : pas de fuite de descripteurs (testé).
- *Pourquoi la double boucle doit-elle rouvrir la droite alors que la
  gauche n'est lue qu'une fois ?* → la gauche est la boucle externe.
- *Où est le « pipeline » cassé ?* → tri-fusion (bloquant), construction de
  l'index (lit tout avant de produire).
- *Que mesure vraiment votre temps ?* → temps « mur » (`perf_counter`) d'un
  parcours, médiane de 5, fichier probablement en cache OS : ce n'est pas
  le temps d'accès disque réel. D'où des chiffres différents selon la machine.
- *Améliorations possibles ?* → gestionnaire de tampons partagé (LRU), index
  B+ persistant et mis à jour incrémentalement, jointure par hachage
  (construire une table de hachage sur la petite relation à la volée),
  statistiques plus fines (histogrammes) pour l'optimiseur.

## 6. Déroulé de démo proposé (≈ 5 min)
1. **Youssef** : `python -m bd.main1` → montrer filtre, projection
   (doublons, ordre), double boucle (clé 10 répétée, 99 sans
   correspondance), scan disque et ses compteurs (2 blocs pour 4 tuples,
   T = 3 ; cumul après réouverture). Puis `python -m bd.experience_blocs` et
   commenter le tableau.
2. **Baouab** : suite de la sortie de `main1` → index, `RechercheIndex`,
   jointure indexée (4 recherches, 5 relectures), tri-fusion, puis les
   **trois décisions de l'optimiseur** (16 vs 25 : on garde ; 90 000 vs
   12 600 : index ; 10 000 vs 40 200 : on garde). Puis
   `python -m bd.experience_jointures` et
   `python -m bd.experience_jointures 1000 1000 10` pour montrer que
   l'index n'est pas toujours rentable — ce qui justifie le modèle de coût.
3. Les deux : `python -m unittest discover -s tests -v` (42 OK).
