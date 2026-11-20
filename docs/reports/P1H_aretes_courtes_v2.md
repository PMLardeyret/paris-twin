# P1-H : arêtes courtes, stockage minimal, départ à 5 h, parallélisme des itinéraires (v2)

sim-engineer, 2026-11-20. Décisions PM H1, H2 et H4 : fin de `docs/decisions/DEC-log.md`. Contexte : `docs/reports/P1G_T2_v2.md` et `docs/reports/P1G_validation_v1.md`.

**v2** : corrige les sur-conclusions relevées par le validator sur la v1 (`P1H_aretes_courtes_v1.md`, conservée). Changements :
- valeurs de p minimales corrigées ;
- n effectif des tests ;
- demi-tours requalifiés en phénomène local ;
- effet du plancher sur la vidange ;
- portée de H2 ;
- n et N des arêtes chargées corrigés ;
- provenance de `min_storage_veh` (code).

Limites générales :
- La demande est figée entre graines (même liste de trajets ; les injectés sont identiques) : seule la simulation varie.
- 3 graines, sans IC.
- La pointe reste bloquée dans toutes les variantes : Edie en vidange 1,35-1,94 km/h, 22-26 % des véhicules encore en route à 10 h.

## Résumé

- **H1, hypothèse des arêtes courtes : pas de preuve qu'elle explique les anneaux. Cela reste une absence de preuve, pas une réfutation.**
  - **Argument descriptif** (le plus solide) :
    - Longueur médiane des arêtes d'anneau en pointe : 56,6 à 70,4 m selon le groupe ; réseau : 67,5 m.
    - Stockage ≤ 2 : 6,5-11 % des arêtes d'anneau, contre 8,3 % dans le réseau.
    - Seule la nuit est plus courte : médiane 50,8 m.
  - **Tests.** Par rapport aux arêtes chargées, le p unilatéral minimal est 0,053 (nuit, heure 7, < 30 m) ; il vaut 0,058 sur toute la nuit. Mais le n effectif est le nombre d'anneaux distincts (4 à 9 par groupe), pas les 68-120 arêtes. La puissance est donc quasi nulle.
  - **Petits anneaux identifiés** (≤ 5 arêtes) : aucune de leurs arêtes n'a un stockage < 3. Le plancher ne peut donc pas les toucher directement.
  - **Stockage minimal 3** : les écarts restent dans l'étendue entre graines pour tous les critères, **sauf** les relevés avec anneau en vidange de la base : 46,7 [45-49] sans plancher, contre 38,0 [34-41] avec, étendues disjointes.
  - **Effet indirect du plancher** : avec T1 au départ de 7 h, l'anneau de 2 arêtes de la porte de Charenton (1788/1789) n'apparaît qu'avec le plancher. Il existe aussi sans plancher au départ de 8 h. Le plancher déplace les files, il ne les supprime pas.
- **Demi-tours : phénomène local, non général.**
  - En heure 8, à l'itération 5, tous les demi-tours d'anneau de `ref`, `t1` et `ref_ms3` sont **avenue de Gravelle**, dans le bois de Vincennes. Ce sont 4 ou 5 paires d'arêtes opposées selon le run (5 paires distinctes en tout, de 94 à 646 m). Entre 7 et 9 h, 0 à 24 trajets de la demande gravitaire partent de chacune, et 1 à 29 y arrivent.
  - `t1_ms3` y ajoute la porte de Charenton (1788/1789 et 20577/20579).
  - Les proportions d'anneaux avec demi-tour (67-90 % en heure 8) portent sur 6 à 8 anneaux distincts (hors t1_8h : 10/10, un seul anneau distinct), relevés de façon répétée : elles sont autocorrélées.
  - L'anneau de 2 arêtes « à 30 300 s » est une paire face à face de demi-tours à la porte de Charenton.
  - Le routage autorise le demi-tour à l'arête d'origine et à celle de destination ; **ce mécanisme n'est démontré que localement.**
- **H2 : le départ à 7 h commence trop tard.**
  - Avec 1 graine et la demande de base, le départ à 5 h donne en heure 8 :
    - 55 relevés avec anneau, contre 13 au départ à 7 h ;
    - un Edie de 8,45 km/h, contre 12,05.
  - Même sens avec T1.
  - Cela ne montre pas que 5 h suffit. Le préchargement vient en partie du goulot de nuit du 12e, qui est peut-être artificiel.
- **H4 : tout calcul d'itinéraire est déjà parallèle.**
  - Parquet identique à 1 et 18 fils (SHA `e1f8bb9a…bdb7`, le même qu'en P1-G).
  - Gap : 24 s à 1 fil, 2,2 s à 18 fils, par itération. La simulation reste séquentielle : environ 5 s par itération.

## 1. Ce qui a changé dans le moteur

- **Stockage minimal.**
  - Paramètre `engine.min_storage_veh`, option CLI `--min-storage M`. **Désactivé par défaut** : absent = 1, comportement de référence ; 0 est refusé.
  - Stockage d'une arête = max(M, floor(longueur × voies / jam_spacing_m)).
  - Fichiers :
    - `engine/core/src/params.rs` ;
    - `engine/core/src/network.rs` (`EdgeConsts::new`) ;
    - `engine/cli/src/main.rs`.
  - Valeur de test 3, non sourcée : `docs/params_proposal.toml`.
- **Journal des anneaux** (diagnostic, sans effet sur la dynamique).
  - `SimOutput::ring_log` (`RingSample { t_s, rings }`), relevé toutes les 60 s comme les compteurs existants.
  - Option `--ring-log FICHIER.csv`, colonnes `seed,iteration,t_s,ring,size,edge_id`. `iteration` vaut `0` pour l'itération 0 et `final` pour la sortie finale ; les arêtes sont dans l'ordre du cycle.
  - Ce journal remplace la sauvegarde des itinéraires, demandée « si nécessaire » : il donne directement les arêtes de chaque anneau, à toute itération.
  - Absence d'effet vérifiée : les Parquet de `ref` et `t1` (7-9 h + 1 h, 3 graines) ont le même SHA que leurs runs P1-G :
    - `3a11d432…`, `67cdfbfd…` ;
    - et, au départ de 8 h, `33623ca2…`.
- **Provenance** : clé `min_storage_veh` ajoutée ; le schéma reste `provenance_run_v2`.
  - v2 : la clé enregistre la **valeur effective**, c'est-à-dire celle de `--min-storage` si l'option est donnée (elle remplace le fichier), sinon celle du fichier de paramètres. En v1, elle enregistrait seulement l'option CLI.
  - Vérifié sur un petit run Paris (2 000 trajets synthétiques) : `null` par défaut, `3` avec `--min-storage 3`.
  - Le Parquet par défaut est identique bit à bit avant et après ce changement : `067b91f5…`. Il n'y a donc aucun effet sur les SHA des runs existants.
  - Les fichiers `provenance_demande.json` des runs P1-H, produits avant la correction, portaient l'option CLI. C'est la même valeur, puisque `params_v1.json` ne définit pas la clé.
- **Tests** : `engine/core/tests/h1_min_storage.rs` (3 tests).
- **Outils d'analyse** :
  - `tools/h1_anneaux_courts.py` (ruff propre) ;
  - scripts de tableau dans le scratchpad : `tabh.py` et `uturn.py`.

## 2. Choix de l'option testée (H1) : stockage minimal 3, pas de fusion

Ce que chaque option change physiquement :

- **Stockage minimal M = 3.**
  - Il ne change que le nombre de véhicules qu'une arête peut contenir. Temps à vide, capacité d'écoulement, feux, topologie et appariement des capteurs sont inchangés.
  - Il ajoute du stockage « virtuel » aux arêtes où longueur × voies < 3 × 7,5 = 22,5 m. 13,1 % des arêtes ont un stockage ≤ 3, et 8,3 % un stockage ≤ 2.
  - Physiquement, cela revient à admettre qu'un véhicule engagé dans un lien interne de carrefour peut s'y serrer davantage (3 véhicules sur 15 m, soit 5 m par véhicule au lieu de 7,5 m), ou à prêter à l'arête une partie du stock du carrefour. La densité de blocage locale est donc surestimée sur ces arêtes.
  - Des simulateurs de files imposent un plancher de ce type (MATSim : stockage au moins égal au débit d'un pas). Source à vérifier, voir `docs/params_proposal.toml`.
- **Fusion des arêtes < 20 m avec leur voisine.**
  - Elle n'est propre qu'aux nœuds de degré 2 : une entrée, une sortie.
  - À Paris, les arêtes courtes sont surtout des liens internes de carrefours, de places et d'échangeurs, sur des nœuds de degré ≥ 3. Les fusionner supprimerait des nœuds de décision.
  - Cela modifie la topologie, donc les feux (`intersections.parquet`), l'appariement des capteurs, les arêtes d'origine et de destination des trajets et la définition du secteur.
  - Autrement dit, la fusion touche aux données (rôle de `data-engineer`), pas seulement au moteur.

Décision (sans PM) : implémenter le stockage minimal. **La fusion n'est pas implémentée** : coût élevé, hors du périmètre `engine/`.

## 3. Méthode de l'analyse

- **Runs.** Ils sont tous rejoués avec `--ring-log`. Paramètres `engine/core/tests/data/params_v1.json` ; réseau `data/processed/network_paris.parquet` (22 594 arêtes).
  - `nuit` : demande de base, 0-7 h + 1 h, graine 1, liste figée, sans réaffectation.
    - Pour les heures 0 à 6, elle est identique au préfixe du run 0-24 h de P1 : mêmes relevés, même plus grand anneau, mêmes coincés.
    - Le soir 20-24 h n'est pas rejoué, pour des raisons de temps de calcul.
  - Pointe 7-9 h + 1 h, graines 1, 2 et 3, 5 réaffectations, p_guided = 0,5, en quatre runs :
    - `ref` : demande de base `demand/provisional.parquet` ;
    - `t1` : demande T1 `demand/provisional_portes_capteurs_v1.parquet` ;
    - `ref_ms3` et `t1_ms3` : mêmes demandes, avec `--min-storage 3`.
    - L'itération 0 est relevée à part (`it0`), en plus de la sortie finale (`it5`).
  - `t1_8h` : T1, départ à 8 h, mêmes options. Ce run de P1-G contient les anneaux Porte Brancion et « 2 arêtes à 30 300 s ».
  - Les runs `g\` et `v2cr\` de P1-G n'ont pas de journal des anneaux ; leurs cas sont couverts par ces rejeux. Les SHA sont identiques, donc ce sont les mêmes simulations.
- **Stockage** : floor(longueur × voies / 7,5), au moins 1 (référence), selon le code de `EdgeConsts::new`.
- **Test statistique.** Test exact unilatéral, hypergéométrique, équivalent au test de Fisher.
  - Question : parmi les n arêtes distinctes des anneaux d'un groupe (run × itération × heure), le nombre k d'arêtes de moins de 20 m (ou de 30 m) dépasse-t-il ce qu'on attendrait en tirant n arêtes au hasard dans une base de N arêtes, dont K courtes ?
  - Deux bases :
    - le **réseau entier** (N = 22 594 ; K = 2 294 de moins de 20 m, 4 904 de moins de 30 m) ;
    - les **arêtes chargées**, dont le remplissage du stock atteint au moins 0,5 sur au moins une heure × graine du groupe, d'après le Parquet du même run. C'est le bon témoin : un anneau ne peut se former que sur des arêtes pleines.
  - **Limite majeure : le n effectif.**
    - Les arêtes d'un anneau ne sont pas des tirages indépendants : elles sont contiguës et sélectionnées en bloc par le même anneau.
    - L'unité indépendante est plutôt l'anneau distinct (même ensemble d'arêtes). Il y en a 4 à 9 par groupe : 4 à 9 en pointe (9 pour T1, it5, h9), 7 sur la nuit, alors que n compte 68 à 120 arêtes.
    - Les valeurs de p sont donc très optimistes, et la puissance pour détecter une sur-représentation est quasi nulle.
    - Un p élevé est une **absence de preuve**, pas une preuve d'absence. L'argument le plus solide est descriptif : comparaison des médianes et des parts de stockage faible.

## 4. Résultats H1 : anneaux et arêtes courtes

Réseau entier (n = 22 594) :

| Quantiles de longueur | Valeur |
|---|---|
| q10 | 19,9 m |
| q25 | 33,7 m |
| q50 | 67,5 m |
| q75 | 117,5 m |
| q90 | 177,3 m |

Parts dans le réseau : < 20 m 10,2 % ; < 30 m 21,7 %. Stockage ≤ 1 : 0,18 % ; ≤ 2 : 8,3 % ; ≤ 3 : 13,1 %. Stockage médian : 10.

Arêtes distinctes des anneaux. Le rapport compare k observé à k attendu. Les valeurs de p sont unilatérales.

| Groupe | n anneau | q50 (m) | < 20 m | < 30 m | stock ≤ 2 | rapport < 20 m (réseau ; chargées) | p < 20 m (réseau ; chargées) | rapport < 30 m (réseau ; chargées) | p < 30 m (réseau ; chargées) |
|---|---|---|---|---|---|---|---|---|---|
| nuit, 3-7 h | 108 | 50,8 | 17,6 % | 38,0 % | 6,5 % | 1,73 ; 1,10 | 0,012 ; 0,35 | 1,75 ; 1,23 | 9e-5 ; 0,058 |
| base it0 h8 | 100 | 66,1 | 9,0 % | 23,0 % | 8,0 % | 0,89 ; 0,51 | 0,70 ; 1,0 | 1,06 ; 0,70 | 0,41 ; 0,99 |
| base it5 h8 | 104 | 69,7 | 8,7 % | 22,1 % | 7,7 % | 0,85 ; 0,50 | 0,74 ; 1,0 | 1,02 ; 0,68 | 0,50 ; 0,99 |
| base it5 h9 (vidange) | 103 | 62,4 | 9,7 % | 24,3 % | 7,8 % | 0,96 ; 0,63 | 0,61 ; 0,97 | 1,12 ; 0,82 | 0,30 ; 0,91 |
| T1 it0 h8 | 71 | 70,4 | 14,1 % | 29,6 % | 11,3 % | 1,39 ; 0,65 | 0,18 ; 0,96 | 1,36 ; 0,83 | 0,075 ; 0,88 |
| T1 it5 h8 | 82 | 67,0 | 14,6 % | 31,7 % | 11,0 % | 1,44 ; 0,73 | 0,12 ; 0,92 | 1,46 ; 0,91 | 0,023 ; 0,75 |
| T1 it5 h9 (vidange) | 120 | 56,6 | 16,7 % | 30,8 % | 8,3 % | 1,64 ; 1,03 | 0,018 ; 0,48 | 1,42 ; 1,01 | 0,012 ; 0,51 |

Source : `an_nuit.json`, `an_ref.json` et `an_t1.json` (scratchpad H), produits par `tools/h1_anneaux_courts.py` avec `--fill-min 0.5`. Pour les lignes du tableau, base « chargées » :
- arêtes d'anneau retenues, c'est-à-dire présentes parmi les chargées : n = 68 à 112 en pointe, 108 la nuit ;
- arêtes chargées : N = 850 à 1 424 en pointe, 1 262 la nuit.

Anneaux distincts par ligne :

| Ligne | Anneaux distincts |
|---|---|
| nuit | 7 |
| base it0 h8 | 4 |
| base it5 h8 | 8 |
| base it5 h9 | 5 |
| T1 it0 h8 | 7 |
| T1 it5 h8 | 8 |
| T1 it5 h9 | 9 |

Lecture (n effectif faible, voir section 3) :

- **Réseau entier.** La part d'arêtes courtes est plus élevée la nuit (rapport 1,7 ; p ≈ 0,01 au sens des arêtes) et avec T1 en vidange. Elle ne l'est pas avec la demande de base en pointe (rapport 0,85-1,1).
- **Arêtes chargées.** Rapport 0,5-1,2. Le plus petit p est 0,053 : nuit, heure 7 seule, < 30 m (`an_nuit.json`). Sur toute la nuit, il vaut 0,058. En pointe, p ≥ 0,48.
  - Lecture compatible avec : « les arêtes courtes sont plus fréquentes parmi les arêtes pleines (carrefours, places), pas spécifiquement dans les anneaux ». La puissance des tests ne permet pas de l'affirmer.
- **Descriptif** (argument principal) :
  - Longueur médiane des arêtes d'anneau : 56,6-70,4 m en pointe, contre 67,5 m dans le réseau ; 50,8 m la nuit.
  - Stockage ≤ 2 : 6,5-11 % des arêtes d'anneau, contre 8,3 % dans le réseau. Le stockage n'est pas nettement plus faible dans les anneaux.
- **Petits anneaux (≤ 5 arêtes) identifiés.** Aucun ne contient d'arête de stockage < 3.

| Anneau | Arêtes (`edge_id`, longueur, voies, stockage) | Où, quand | Mécanisme |
|---|---|---|---|
| Porte Brancion (15e) | 16386 trunk_link 15 m 2 v. st. 4 ; 8856 30,5 m st. 4 ; 12738 26,2 m st. 3 | T1, it0, h8 : 15 relevés (départ 7 h et 8 h) | boucle de 3 sens uniques d'échangeur ; pas de demi-tour |
| Carrefour de la Pyramide (bois de Vincennes) | 6710 22,7 m st. 3 ; 19196 26,4 m st. 3 ; 19211 33,7 m st. 4 | base et T1, h7, 4-9 relevés | boucle de 3 sens uniques, nœuds de degré 2 |
| **« 2 arêtes à 30 300 s »** = avenue de la Porte de Charenton (12e) | 1788 et 1789, 42 m, 1 voie, st. 5, sens opposés entre les nœuds 10975 et 10976 | T1 départ 8 h, it5, 10 relevés (graines 1 et 2, 5 chacune, dès 30 300 s), sans plancher ; T1 départ 7 h : seulement avec plancher (`t1_ms3`, it5, h8), absent de `t1` | **deux demi-tours face à face** : la tête de 1788 veut 1789, et la tête de 1789 veut 1788 |
| Avenue de Gravelle (bois de Vincennes) | 22486/22487, 512,8 m, st. 68 | base, it5, h8, 1 relevé | demi-tours face à face |

- Effet du stockage minimal sur ces anneaux :
  - Porte Brancion : présent avec ou sans `--min-storage 3`, 15 relevés dans les deux cas à l'itération 0. Attendu : stockage déjà 3-4.
  - Carrefour de la Pyramide : présent aussi avec le stockage minimal (5 à 9 relevés).
- Les grands anneaux de pointe (≥ 20 arêtes : 50 à 52 des 52 à 53 anneaux de l'heure 8, it5) se trouvent tous dans le **12e et le bois de Vincennes**. Arêtes les plus présentes : avenue de Gravelle (34-36), boulevard Poniatowski, avenue Daumesnil, avenue de Saint-Maurice, Porte de Charenton.
  - Aucune arête de rond-point. (L'attribut `secteur` est vide partout : on ne peut rien en dire. Par rapport à la fenêtre provisoire de la zone 1, 0 arête d'anneau, distance minimale 980 m en pointe et 1 102 m la nuit.)
  - L'anneau de nuit (80 arêtes, dès 3 h 42) est voisin : avenue Daumesnil, boulevard Soult, avenue des Minimes, Porte de Vincennes.
  - Dès 0-1 h, les arêtes de l'avenue Daumesnil sont à 700-760 véh/h et presque pleines (remplissage 0,86-1,0).
- **Hypothèse transmise à data-engineer et calibration-scientist** : il y a un goulot local au 12e / Porte Dorée. C'est soit une demande injectée trop forte la nuit, soit une capacité trop faible. Un effet des arêtes courtes n'est pas démontré (absence de preuve, pas réfutation). Les demandes utilisées ont `splits_sha256 = null` (étiquette « contaminé ») : aucune comparaison aux comptages n'en découle.

**Demi-tours** (`uturn.py` ; demi-tour = arête suivie de son inverse dans l'anneau ; le chaînage aval → amont est vérifié sur 100 % des anneaux) :

| Run | it0 h8 : anneaux avec ≥ 1 demi-tour / anneaux | it5 h8 | it5 h9 |
|---|---|---|---|
| nuit (3-7 h) | 0 / 159 sur toute la nuit | | |
| base | 33 / 107 | 43 / 53 | 33 / 140 |
| base + stockage 3 | 50 / 110 | 44 / 49 | 43 / 114 |
| T1 | 57 / 98 | 35 / 52 | 17 / 54 |
| T1 + stockage 3 | 49 / 94 | 41 / 59 | 12 / 56 |
| T1 départ 8 h | 0 / 15 | 10 / 10 | |

- **Mécanisme dans le code** (`engine/core/src/routing.rs`, `build_path`). L'itinéraire est construit ainsi : [arête d'origine o] + plus court chemin par nœuds de aval(o) à amont(d) + [arête de destination d].
  - Rien n'interdit au chemin de commencer par l'inverse de o (demi-tour au départ), ni de finir par l'inverse de d (demi-tour à l'arrivée). Au milieu du chemin, c'est impossible : un nœud n'y est jamais revisité.
  - 9 167 arêtes sur 22 594 ont une inverse.
  - Dans la pointe, 31-34 % des trajets partent d'une arête bidirectionnelle, et 32-35 % y arrivent. Aucun trajet n'a pour destination l'inverse exacte de son origine.
  - Non mesuré : la part des itinéraires qui contiennent effectivement un demi-tour (le CLI n'exporte pas les itinéraires).
- **Localisation** (heure 8, it5 ; pour chaque paire d'arêtes opposées, nombre de relevés d'anneau qui contiennent ce demi-tour ; script `pairs.py`) :

| Run | Anneaux distincts | Paires de demi-tours (relevés) |
|---|---|---|
| `ref` | 8 | Gravelle 8610/8611, 646 m (18) ; 8608/8609, 245 m (9) ; 8673/8674, 579 m (8) ; 8612/8613, 94 m (4) ; 22486/22487, 513 m (4) |
| `t1` | 8 | Gravelle 8673/8674 (21) ; 8608/8609 (5) ; 8610/8611 (5) ; 22486/22487 (4) |
| `ref_ms3` | 6 | Gravelle 8608/8609 (13) ; 8673/8674 (11) ; 8610/8611 (10) ; 22486/22487 (8) ; 8612/8613 (2) |
| `t1_ms3` | 6 | Gravelle 8673/8674 (25) ; 22486/22487 (8) ; 8608/8609 (3) ; **porte de Charenton** 1788/1789, 42 m (5) ; 20577/20579, 20-35 m (4) |
| `t1_8h` | 1 | porte de Charenton 1788/1789 (10) |

- **Demande sur ces arêtes.** Entre 7 et 9 h, les 10 arêtes de l'avenue de Gravelle portent 139 origines et 141 destinations (base), 135 et 144 (T1). Par arête : 0 à 24 origines, 1 à 29 destinations. Ces trajets viennent tous de la demande gravitaire : `source` = `provisoire_mobpro_gravitaire_v1` (base) ou `…_portes_capteurs` (T1).
- **Lecture.**
  - Les demi-tours d'anneau sont un **phénomène local** : l'avenue de Gravelle, route à double sens du bois de Vincennes, faite d'arêtes longues, avec des origines et destinations gravitaires réparties sur ses arêtes ; plus la porte de Charenton dans `t1_ms3` et `t1_8h`.
  - Les proportions d'anneaux avec demi-tour (67-90 % en heure 8 à it5, 31-58 % à it0) portent sur 6 à 8 anneaux distincts (hors t1_8h : 10/10, un seul anneau distinct), relevés à chaque minute. Elles sont fortement autocorrélées et ne mesurent pas un phénomène général.
  - Hypothèse non testée : la réaffectation déplace des trajets vers ces demi-tours quand les files s'allongent.
  - Le rôle causal des demi-tours dans la formation des grands anneaux (≥ 20 arêtes) n'est pas démontré. Ils pourraient n'être qu'un maillon d'un anneau qui se formerait de toute façon.

## 5. Avant/après : stockage minimal 3 (H1)

Protocole : 7-9 h + 1 h de vidange, graines 1, 2 et 3, 5 réaffectations, p_guided = 0,5. Valeurs en moyenne [min-max] sur 3 graines, sans IC. Source : `summary.json` de chaque run, script `tabh.py`.

| Critère | base | base + stockage 3 | T1 | T1 + stockage 3 |
|---|---|---|---|---|
| it5 : relevés avec anneau, h8 | 17,7 [13-26] | 16,3 [13-23] | 17,3 [16-19] | 19,7 [13-24] |
| it5 : relevés avec anneau, h9 (vidange) | 46,7 [45-49] | 38,0 [34-41] | 18,0 [16-20] | 18,7 [7-27] |
| it5 : plus grand anneau h8 (arêtes) | 68,0 [66-70] | 68,7 [68-70] | 65,3 [62-68] | 65,3 [64-68] |
| it5 : Edie h8 (km/h) | 12,01 [11,87-12,09] | 12,05 [11,95-12,12] | 12,76 [12,69-12,82] | 12,78 [12,53-13,10] |
| it5 : Edie h9, vidange (km/h) | 1,35 [1,35-1,35] | 1,37 [1,36-1,38] | 1,94 [1,87-2,05] | 1,94 [1,75-2,07] |
| it5 : en route à 10 h ÷ injectés (%) | 25,53 [25,37-25,76] | 25,41 [25,33-25,54] | 22,09 [21,97-22,14] | 21,93 [21,27-22,53] |
| it5 : coincés cumulés ÷ injectés (%) | 3,44 [3,35-3,53] | 3,48 [3,46-3,50] | 3,42 [3,22-3,73] | 3,40 [3,25-3,53] |
| it0 : relevés avec anneau, h8 | 35,7 [31-38] | 36,7 [34-39] | 29,7 [28-33] | 30,7 [22-38] |
| it0 : relevés avec anneau, h9 | 53,7 [52-57] | 54,7 [48-60] | 23,3 [20-25] | 33,3 [17-46] |
| it0 : Edie h8 (km/h) | 9,61 | 9,65 | 10,19 | 10,21 |
| it0 : coincés ÷ injectés (%) | 3,13 | 3,24 | 3,52 | 3,63 |
| relative gap, it0 → it5 | 5,09 → 3,52 | 6,35 → 3,86 | 5,12 → 4,89 | 4,42 → 4,89 |
| variation des flux, dernière it. (%) | 3,01 | 3,12 | 3,52 | 3,42 |
| injectés | 142 652 | 142 652 | 142 697 | 142 697 |

Lecture :

- **Exception** : relevés avec anneau en vidange, demande de base. Avec le plancher, 38,0 [34-41] ; sans, 46,7 [45-49]. Les étendues sont disjointes, sur 3 graines. Cet effet n'apparaît pas avec T1 : 18,7 [7-27] contre 18,0 [16-20].
- Les autres différences restent dans l'étendue entre graines : anneaux en heure 8, plus grand anneau, Edie, part en route, coincés et gap.
- **Effet indirect** : le plancher change la dynamique ailleurs que sur les arêtes courtes. Avec T1 au départ de 7 h, l'anneau de demi-tours de la porte de Charenton n'apparaît qu'avec le plancher.
- Le stockage minimal ne supprime pas les anneaux de pointe : ils restent présents en heure 8 dans les quatre variantes.
- **Avis** : ne pas l'adopter sur cette base. Il ajoute une constante non sourcée, et son seul effet net (la vidange de la base) n'est établi que sur 3 graines, sans IC, avec une demande figée.
- Le critère H3 (« plus d'anneaux en pointe ») n'est pas atteint.
- La pointe reste bloquée dans les quatre variantes :
  - Edie en vidange : 1,35-1,94 km/h ;
  - 22-26 % des injectés encore en route à 10 h.

## 6. H2 : départ à 5 h contre départ à 7 h (graine 1)

5-9 h + 1 h contre 7-9 h + 1 h, graine 1, 5 réaffectations, p = 0,5. État pendant l'heure 8 et à 9 h. Une seule graine : pas d'étendue.

| Critère (it5 sauf mention) | base, départ 7 h | base, départ 5 h | T1, départ 7 h | T1, départ 5 h |
|---|---|---|---|---|
| en route à 8 h (fin h7) | 17 578 | 26 248 | 16 812 | 24 157 |
| coincés cumulés à 8 h | 127 | 1 001 | 55 | 795 |
| relevés avec anneau h7 | 0 | 5 | 0 | 6 (plus grand anneau : 64 arêtes) |
| relevés avec anneau h8 | 13 | 55 | 17 | 49 |
| plus grand anneau h8 | 70 | 82 | 68 | 68 |
| Edie h7 (km/h) | 24,30 | 16,09 | 25,00 | 17,51 |
| **Edie h8 (km/h)** | **12,05** | **8,45** | **12,77** | **9,14** |
| en route à 9 h (fin h8) | 44 644 | 58 905 | 41 876 | 54 400 |
| coincés cumulés à 9 h | 2 626 | 3 977 | 2 487 | 4 038 |
| relevés avec anneau h9 (vidange) | 45 | 59 | 20 | 38 |
| en route à 10 h | 36 190 | 51 823 | 31 599 | 46 209 |
| it0 : relevés avec anneau h7 / h8 | 0 / 31 | 20 / 34 | 0 / 28 | 23 / 42 |
| it0 : Edie h8 (km/h) | 9,66 | 6,57 | 10,23 | 6,61 |
| gap, dernière it. | 3,23 | 2,58 | 5,05 | 3,36 |
| injectés | 142 652 | 204 055 | 142 697 | 204 127 |

Lecture :

- À 8 h, le départ à 5 h porte 44 à 49 % de véhicules en route de plus que le départ à 7 h.
- En heure 8, il compte 3 à 4 fois plus de relevés avec anneau et un Edie inférieur de 3,6 km/h.
- Les heures 5 et 6 sont sans anneau : Edie 33 puis 28 km/h.
- **Le départ à 7 h commence trop tard pour représenter l'état de l'heure 8.** Il sous-estime nettement la congestion (1 graine).
- **Cela ne montre pas que le départ à 5 h suffit.** Aucun départ plus précoce (0 h, journée entière) n'a été comparé dans cette tâche.
- Le préchargement des heures 5-6 comprend la file du 12e, présente dès la nuit (section 4). Ce goulot est peut-être un artefact de la demande ou de la capacité. S'il l'est, le départ à 5 h surestime la congestion de l'heure 8 autant que le départ à 7 h la sous-estime.
- Conséquence proposée : mesurer les critères de pointe avec un départ plus précoce que 7 h, et examiner d'abord le goulot du 12e. Décision à PM. Coût observé : environ 2 000 s mur par run de 1 graine, sous contention.

## 7. H4 : parallélisme des itinéraires

- **Lecture du code.** Tous les calculs de plus court chemin sont parallèles (rayon) :
  - `routing::shortest_routes` (`par_iter` par nœud source, `routing.rs`) ;
  - la réaffectation (`td_route` par trajet recalculé) ;
  - le relative gap (`td_route_timed`) dans `assign.rs`.
  - Les agrégations (coûts de Little, variation des flux, critères) sont séquentielles, avec un ordre fixe. Ce ne sont pas des calculs d'itinéraire.
  - **Aucune parallélisation ajoutée.**
- **Mesure.** Paris 8-9 h + 1 h, graine 1, `--assign --max-iterations 2`, base, machine sans autre charge, binaire `cli_h1.exe` :

| Variante | Fils | Mur total (s) | Par itération : simulation / gap / routage (s) | Parquet SHA-256 |
|---|---|---|---|---|
| référence | 1 | 96,96 | 5,9 / 24,1 / 1,3 | `e1f8bb9a…bdb7` |
| référence | 18 | 23,36 | 5,6 / 2,2 / 0,1 | `e1f8bb9a…bdb7` |
| stockage 3 | 1 | 93,97 | 5,3 / 23,0 / 1,2 | `eeaac6de…7bf5` |
| stockage 3 | 18 | 23,28 | 5,2 / 2,3 / 0,1 | `eeaac6de…7bf5` |

- Avec le stockage minimal 3, le SHA est aussi identique à 1 et 18 fils.
- Pour la référence, le SHA est identique à 1 et 18 fils, et identique à P1-G (100,7 s et 26,8 s à l'époque). La modification du moteur ne change ni les sorties par défaut ni les temps.
- Le gap gagne un facteur 11 à 18 fils. Le temps mur est désormais dominé par la simulation séquentielle : environ 2,6 s par heure simulée, Paris entier, à 80 000 trajets.

## 8. Tests

- `cargo fmt` ; `cargo clippy --all-targets -- -D warnings` : aucun warning.
- v2 : après le changement de provenance (`engine/cli/src/main.rs`), relancés : fmt OK, clippy sans warning, mêmes résultats de tests.
- `cargo test --release` : 46 passés, 0 échec, 4 ignorés (3 de `paris.rs`, `balayage_surcharge_grille`, ignorés comme avant). Détail :
  - `truth.rs` : conservation à chaque pas, Webster C0, diagramme fondamental, déterminisme bit à bit, pas de blocage à demande nominale, et le reste ;
  - `assign.rs` ;
  - `sector.rs` ;
  - `t2_criteria.rs` ;
  - `h1_min_storage.rs` (3) ;
  - tests de lib et du CLI.
- Les 3 nouveaux tests échouent quand on neutralise le stockage minimal dans `EdgeConsts::new` : sabotage vérifié, puis code restauré. Ils couvrent :
  - stockage par défaut inchangé, plancher appliqué aux seules arêtes courtes, 0 refusé ;
  - anneau de 4 arêtes de 8 m : 11 relevés avec anneau et 7 coincés en référence, 0 et 0 avec stockage 3 ; conservation à chaque pas ; journal cohérent avec les compteurs horaires ;
  - grille 8 × 8 à arêtes de 12 m, 3 000 trajets, 4 réaffectations : Parquet, itinéraires, journal et anneaux identiques à 1, 1 et 6 fils ; conservation ; Parquet différent de la référence.

## 9. Choix faits sans PM

1. Stockage minimal plutôt que fusion ; la fusion n'est pas implémentée (section 2).
2. Journal des anneaux (`ring_log`, `--ring-log`) au lieu de sauvegarder les itinéraires. C'est un ajout au moteur, sans effet sur la dynamique (SHA identiques).
3. `min_storage_veh` ajouté à la provenance, avec sa valeur effective (v2).
4. Base de comparaison « arêtes chargées » = remplissage ≥ 0,5 sur au moins une heure × graine. Ce seuil est arbitraire et n'a pas été balayé.
5. Nuit rejouée sur 0-7 h seulement (préfixe identique au 0-24 h). Le soir 20-24 h n'est pas analysé.
6. Analyse des demi-tours ajoutée, hors demande. Aucune modification du routage : c'est une décision qui revient à PM.

## 10. Points à relire par le validator

- Tests hypergéométriques : le n effectif est de 4 à 9 anneaux distincts, donc la puissance est quasi nulle. La conclusion H1 repose sur le descriptif ; c'est une absence de preuve.
- Définition et seuil des arêtes chargées (0,5).
- Égalité des SHA avant et après pour les runs par défaut : `ref`, `t1`, `t1_8h` et H4.
- Lecture des demi-tours : vérifier sur `routing.rs` (`build_path`) que les demi-tours ne peuvent venir que de l'origine ou de la destination.
- H2 sur une seule graine.
- Le goulot du 12e / Porte Dorée dès minuit (demande ou capacité) : à confier à data-engineer.

## 11. Suite proposée (décisions PM)

- **Demi-tours, hypothèse à documenter avant tout changement de routage.**
  - D'abord un diagnostic local de l'avenue de Gravelle et de la porte de Charenton : itinéraires des trajets gravitaires qui y partent ou y arrivent, et part de demi-tours parmi eux. Il faut pour cela exporter les itinéraires (petit ajout CLI).
  - Ensuite, éventuellement, un test localisé : demi-tour interdit sur ces seules paires, ou retrait des origines et destinations gravitaires sur ces arêtes (data-engineer). Mesurer alors les anneaux du 12e.
  - Une interdiction générale du demi-tour n'est pas justifiée par ces données.
- **Goulot du 12e la nuit.** Diagnostic des injections aux portes de Vincennes et de Charenton, et de la capacité de l'avenue Daumesnil (data-engineer).
- **Critères de pointe** à mesurer avec un départ plus précoce que 7 h, une fois le goulot du 12e examiné (H2).
