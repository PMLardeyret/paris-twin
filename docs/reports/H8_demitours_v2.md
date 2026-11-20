# H8 — Règle des demi-tours dans le routage (v2)

sim-engineer, 2026-11-20. Décision PM I3 (`docs/decisions/DEC-log.md`). Contexte : `docs/reports/P1H_aretes_courtes_v2.md`. La v1 (`H8_demitours_v1.md`) est conservée. La validation est dans `H8_validation_v1.md` (SIGNÉ AVEC RÉSERVES). Rien n'est commité.

**Changements depuis la v1** :
- B1 : t5 réécrit, avec un domaine de surcharge déclaré par règle et asserté, et un passage par le chemin de production OSM ;
- B3 : nombre de couples de demi-tours corrigé ;
- `non_routables` est consigné dans la provenance ;
- `calib_report` affiche la règle des demi-tours ;
- les réserves du validator sont reprises (§7).

B2, le défaut du CLI, n'est **pas** tranché : décision PM.

Limites générales :
- 3 graines, sans IC. Chaque nombre est donné en moyenne [min-max] entre graines.
- La demande est `demand/provisional.parquet`, **contaminée, provisoire**. C'est la même liste de trajets pour toutes les graines.
- Aucune réaffectation n'a convergé (plafond de 5 itérations ; variation finale des flux 2,6-3,3 %).
- La pointe reste bloquée dans toutes les variantes : environ 24-25 % des injectés sont encore en route à 10 h.
- « Pas d'effet » se lit ici « effet non détecté » avec 3 graines.

## Résumé

- **Routage** : les demi-tours sont interdits par défaut. Ils sont permis si OSM ne les interdit pas (`--uturns`) ou si le demi-tour est la seule sortie du nœud. `--uturns-legacy` restaure l'ancien routage (même SHA).
- **Gravelle et Charenton 1788/1789** : ce sont des demi-tours sur un même tronçon à double sens, sans restriction. OSM ne les interdit pas, donc la règle OSM les permet.
  - En mode OSM, les grands anneaux de pointe restent : plus grand anneau sur 7-10 h, 79 [70-84] arêtes, contre 78 [70-82] en référence.
  - Le seul demi-tour d'anneau P1H qu'OSM interdit est 20577/20579 (Charenton, chaussée séparée).
  - L'idée que « les anneaux persistent parce qu'OSM permet leurs demi-tours » **n'est pas testée** : il faudrait interdire ces seuls couples et rejouer.
- **Tous interdits** (sans fichier) : plus grand anneau 42 [42-42], aucun anneau avec demi-tour, Edie à 8 h 9,22 [9,11-9,32] km/h contre 8,41 [8,37-8,45]. Mais 411 trajets ne sont pas routables (0,2 %), et ce mode contredit OSM.
- **Référence et OSM** : toutes les étendues entre graines se chevauchent. Aucun effet détecté.
- **t5 (non-blocage)** :
  - le critère nominal tient pour les 4 règles ;
  - en surcharge, le domaine tenu **se rétrécit avec les interdictions** : 11 800 trajets au lieu de 12 500. La rupture commence dès V/C a priori 1,048, contre environ 1,07 avec l'ancien routage. **À ratifier par PM.**

## 1. Définitions (choix faits sans PM, DEC-log H8)

- **Demi-tour** (graphe compilé) : enchaînement e → f au nœud aval(e), avec aval(f) = amont(e). Le réseau en compte 9 277.
- **Chaussée séparée** : e et f viennent de deux tronçons compilés distincts, tous deux à sens unique.
  - C'est la convention OSM des chaussées séparées.
  - Limite : le tour d'un îlot bordé de deux sens uniques est classé de la même façon (voir §7).
- **Restrictions appliquées** : relations `type=restriction` à `via` nœud (`restriction`, `restriction:motorcar` ; l'exception `except` motorcar est ignorée).
  - `no_u_turn` interdit e → f.
  - `only_*` vers un autre way interdit le demi-tour.
- **Restrictions non appliquées** : `via` way (151 `no_u_turn` en IDF), conditionnelles, poids lourds (hgv).
- **Demi-tours géométriques** par une traverse de terre-plein (deux nœuds distincts) : ce ne sont pas des demi-tours au sens ci-dessus. Ils restent permis dans tous les modes.
- **« OSM les permet » veut dire « OSM ne les interdit pas »** : un tag absent vaut autorisation (voir §7).
- **Seule sortie** : un demi-tour qui est la seule sortie de son nœud est toujours permis, dans le moteur et dans la table.
- **Reconnexion** (table OSM) :
  - on considère la plus grande composante fortement connexe du graphe des enchaînements, sans interdiction ;
  - si des arêtes de cette composante en sortent une fois les interdictions appliquées, on réautorise les demi-tours interdits qui partent de ces arêtes ou y mènent ;
  - on répète jusqu'à stabilité : 1 passe, 25 demi-tours réautorisés.

## 2. Table `data/processed/uturns_osm.parquet`

- Producteur : `pipeline/pipeline/uturns.py`. Commande : `cd pipeline && PYTHONIOENCODING=utf-8 uv run python -m pipeline.uturns`.
- Source : extrait Geofabrik déjà présent (PBF `5c68edbe…`).
- Réseau reconstruit et vérifié identique au réseau compilé (`88080e16…`).
- Sortie `07efedfe…`. Statistiques dans `data/processed/uturns_osm_stats.json`.

| Statut | Motif | Nombre |
|---|---|---|
| permis | `permis_osm` (même tronçon à double sens, aucune restriction) | 8 114 |
| permis | `seule_sortie`, dont 13 `;chaussee_separee` et 1 `;no_u_turn` | 587 |
| permis | `reconnexion;chaussee_separee` / `reconnexion;no_u_turn` | 24 / 1 |
| interdit | `chaussee_separee` | 442 |
| interdit | `chaussee_separee` + `no_u_turn` / + `only` | 11 / 6 |
| interdit | `no_u_turn` | 72 |
| interdit | `only_autre_mouvement` | 20 |
| **total** | 8 726 permis, 551 interdits | 9 277 |

Relations à `via` nœud : 11 166 lues en IDF, 111 appliquées à Paris.

**Couples de demi-tours dans les anneaux de pointe** (corrigé, B3) :
- Définition : couple d'arêtes inverses dans un même anneau, relevés de 7 à 10 h, simulation finale, toutes graines.
- Nombre de couples : **21 en référence, 18 en OSM**.
- Tous sont `permis_osm`, sur l'avenue de Gravelle et l'avenue Daumesnil (bois de Vincennes).
- Couples présents en référence seulement (11) :
  - 8460/8461, 8462/8463, 8464/8465 ;
  - **8600/8601** ;
  - 13315/13316, 13648/13649, 13650/13651 ;
  - 18378/18379 ;
  - **18390/18391, 18392/18393** ;
  - 19814/19815.
- Couples présents en OSM seulement (8) : 19836/19837 à 19850/19851.
- Couples communs (10) : 8608-8613, 8673/8674, 19826-19835, 22486/22487.
- Sur 7-9 h seulement (heures 7 et 8) : 10 couples en référence, 18 en OSM.
- La v1 donnait 21 dans les deux modes : mon script de contrôle ne filtrait pas la simulation finale.
- Le passage du couple d'arêtes inverses au demi-tour effectif (chaînage dans l'anneau) est vérifié en P1H, **pas ici**.

## 3. Expérience avant / après

- **Commande** : `tools/h8_run.sh permis|osm|interdits`.
  - Paris 5-9 h + 1 h de vidange (départ à 5 h, standard I2).
  - Graines 1, 2, 3 ; `--assign --max-iterations 5` ; p_guided 0,5.
  - 204 055 trajets.
- **Analyse** : `tools/h8_demitours.py` (testé, couverture 97 %).
- **Sorties** : `results/sim/H8_demitours/`, analyse dans `h8_analyse.json`.
- Les runs H8 ont été lancés avant l'ajout de `non_routables` à la provenance : le chiffre vient de `log.txt`.

**« h7-h9 » = heures de début 7, 8 et 9, soit 7 h-10 h. L'heure 9 est l'heure de vidange** : la fenêtre de demande s'arrête à 9 h, comme en H6.

| Indicateur | Référence (`--uturns-legacy`, `permis_tous`) | OSM (`--uturns`) | Tous interdits (défaut sans fichier) |
|---|---|---|---|
| Injectés | 204 055 | 204 055 | 203 644 (411 non routables) |
| Relevés avec anneau, heure 7 | 6,0 [5-8] | 3,3 [2-6] | 2,7 [0-5] |
| Relevés avec anneau, heure 8 | 50,0 [47-55] | 44,0 [41-46] | 48,7 [39-55] |
| Relevés avec anneau, heure 9 (vidange) | 47,0 [37-59] | 48,3 [45-55] | 57,3 [54-60] |
| Plus grand anneau, heures 7-8 (arêtes) | 74,0 [70-82] | 68,7 [66-70] | 42,0 [42-42] |
| Plus grand anneau, heures 7-9 (vidange comprise) | 78,0 [70-82] | 79,3 [70-84] | 42,0 [42-42] |
| Anneaux (relevé × anneau), heures 7-9 | 104,7 [91-123] | 99,0 [88-117] | 112,7 [97-123] |
| dont avec un couple d'arêtes inverses | 59,7 [56-64] | 62,7 [60-67] | 0 [0-0] |
| Edie, heure 8 (km/h) | 8,41 [8,37-8,45] | 8,58 [8,47-8,66] | 9,22 [9,11-9,32] |
| En route à 8 h | 26 195 [26 131-26 248] | 25 980 [25 680-26 386] | 25 021 [24 921-25 210] |
| En route à la fin (10 h) | 51 717 [51 466-51 862] | 51 292 [50 802-52 026] | 49 113 [48 843-49 570] |
| Coincés (véhicules distincts) | 6 074 [5 695-6 441] | 6 138 [5 616-6 471] | 4 792 [4 441-4 998] |
| Coincés / injectés | 2,98 % [2,79-3,16] | 3,01 % [2,75-3,17] | 2,35 % [2,18-2,45] |
| Relative gap, itération 5 | 2,36 [1,94-2,58] | 2,94 [2,67-3,32] | 2,82 [2,37-3,11] |

**Lecture**, sans conclure au-delà de 3 graines :

- **Référence → OSM** : les étendues se chevauchent pour tous les indicateurs. Aucun effet détecté.
- **Référence → tous interdits** : les étendues sont disjointes pour le plus grand anneau, l'Edie à 8 h, les véhicules en route et les coincés. Mais :
  - la demande n'est pas la même (411 trajets en moins) ;
  - les anneaux ne disparaissent pas : il y en a plus en heure 9, mais ils sont plus petits et sans demi-tour ;
  - c'est une borne, pas une règle conforme à OSM.
- **Anciens chiffres au départ de 7 h** (P1H/H2 : 13 relevés avec anneau en heure 8, Edie 12,05 km/h, 1 graine) : **« préchauffe insuffisante »**, non comparables.
  - La référence au départ de 5 h donne 50 [47-55] relevés et 8,41 km/h. C'est cohérent avec H2 au départ de 5 h : 55 relevés et 8,45 km/h, 1 graine.

## 4. t5 (non-blocage), réécrit pour B1

Fichier : `engine/core/tests/truth.rs`. Les règles de demi-tour sont décrites par `enum Regle` :
- `Permis` : ancien routage par nœuds ;
- `Interdits` : défaut ;
- `OsmBoulevards` : chemin de production. Les lignes 2 et 5 de la grille sont traitées comme des boulevards à chaussées séparées : on interdit le demi-tour entre deux arêtes horizontales de ces lignes, soit **28 demi-tours interdits sur 224** ;
- `OsmTous` : chemin de production, avec une liste qui permet tout.

**Assertions :**
- **Nominal** (9 000 trajets, V/C a priori dans [0,7 ; 0,9)) pour les 4 règles : 0 coincé, 0 rotation au rouge, tout le monde arrive.
- **Surcharge, référence** : 12 500 trajets, assertions d'origine inchangées.
- **Surcharge, OSM tous permis** à 12 500 : vidange complète, et **Parquet identique octet à octet à la référence** pour chaque graine.
- **Surcharge, `Interdits` et `OsmBoulevards`** à **11 800 trajets** : V/C dans [1,0 ; 1,09], vidange complète en ≤ 3 h pour chaque graine, compteurs vérifiés.
  - Ce domaine est déclaré par la même règle que la référence (DEC-log du 2026-11-18, « domaine réellement tenu ») : le plus grand point d'un balayage au pas de 200 trajets où les 10 graines vidangent, un pas sous la première rupture. La référence suit la même règle : 12 500, avec rupture à 12 700.
  - C'est un domaine plus étroit qu'en référence, pas une garantie. **À ratifier par PM.**
- **Constat imprimé** à 12 500, avec les compteurs vérifiés : `Interdits` 5/10 graines vidangées (graine 2 bloquée à V/C **1,093**, et non 1,11 comme écrit en v1), `OsmBoulevards` 8/10.

**Balayage** : `PT_REGLE=<permis|interdits|osm_boulevards|osm_tous> PT_N=11800,12000,12500 cargo test --release --test truth balayage_surcharge_grille -- --ignored --nocapture`. Sans `PT_REGLE`, on obtient l'ancien routage, comparable à PERF.md. Ce test prenait silencieusement la règle par défaut depuis H8.

| Règle | 11 800 | 12 000 | 12 500 |
|---|---|---|---|
| permis (réf.) | 10/10, V/C 0,972-1,025, 0 coincé | 10/10, 0,991-1,040, 0 coincé | 10/10, 1,033-1,089, ≤ 1 042 coincés |
| osm tous permis | identique à permis | identique | identique |
| interdits | 10/10, 1,019-1,082, 0 coincé | **8/10** (graines 2 à V/C 1,048 et 7 à 1,091) | **5/10** (graines 2, 7, 8, 9, 10 ; V/C 1,093-1,146) |
| osm boulevards | 10/10, 1,008-1,060, ≤ 1 487 coincés | **9/10** (graine 7 à V/C 1,065) | **8/10** (graines 2 à 1,115 et 8 à 1,083) |

**Lecture** :
- Avec des interdictions de demi-tour, des graines bloquent à un V/C a priori plus bas (1,048) que la rupture de référence (environ 1,07).
- Le V/C a priori de l'arête critique ne capte pas les tours de pâté de maisons ajoutés : +4,2 % de véhicule-km en mode interdits à 12 500 trajets.
- À charge égale (interdits à 12 000 trajets ≈ véhicule-km de la référence à 12 500), on a encore 8/10 graines vidangées. L'écart ne vient donc pas seulement du surcroît de charge.

**Sabotage** (`turn_allowed` forcé à vrai) : **6 tests échouent**, les 5 tests h8 et t5 (la grille OSM boulevards n'a plus d'interdit). La v1 annonçait 4 : c'est faux. Code restauré, identique à la copie d'avant le sabotage (`cmp`).

## 5. Code

- `engine/core/src/network.rs` :
  - `UturnMode { Interdits (défaut), Osm, PermisTous }`, libellés de provenance `interdits` / `osm` / `permis_tous` ;
  - `turn_allowed` ;
  - `load_osm_uturns` exige la liste complète ;
  - `subnetwork` conserve la règle **et recalcule la « seule sortie »** (voir §7).
- `engine/core/src/routing.rs` : Dijkstra par arêtes, statique et dépendant du temps. `PermisTous` garde l'ancien code.
- `engine/cli/src/main.rs` : options `--uturns FICHIER` et `--uturns-legacy`. Défaut inchangé : tous les demi-tours interdits (B2, décision PM).
- `engine/core/src/provenance.rs` : champs `uturn_mode`, `uturns` (nom et SHA-256) et **`non_routables`** (par graine, simulation finale, écrit à la fin du run ; `null` tant que le run tourne).
- `pipeline/pipeline/calib_report.py` :
  - lit `uturn_mode` et `non_routables` dans la provenance ;
  - les affiche dans le libellé du moteur (`moteur_txt`, et `moteur_court` pour la règle) ;
  - pour un run antérieur à H8, affiche « règle des demi-tours non consignée (run antérieur à H8) », jamais une valeur supposée.
  - Test : `test_regle_des_demi_tours_affichee`.

## 6. Vérifications (2026-11-20, toutes avec code de sortie 0)

- `cargo fmt --check` : OK. `cargo clippy --all-targets -- -D warnings` : OK.
- `cargo test --release` : 53 passés, 0 échec, 4 ignorés.
  - cli 4 ; lib 6 ; assign 9 ; h1 3 ; h8_uturns 7 ; sector 6 ; t2 7 ; truth 11 + 1 ignoré ; paris 3 ignorés.
- Les 5 tests de vérité passent : conservation, Webster, diagramme fondamental, déterminisme, pas de blocage (t5 réécrit).
- Python : pytest 200 passés ; `ruff check` et `ruff format --check` propres.
- Déterminisme, même SHA à 1 et 18 fils (Paris 8-9 h + 1 h, graine 1, 2 itérations) :
  - référence `e1f8bb9a…bdb7` ;
  - OSM `6e655243…9602`, rejoué avec la table finale ;
  - tous interdits `3796bbca…362f`, à 18 fils seulement en revérification validator.
- Test `routage_identique_a_1_et_n_fils`.

## 7. Réserves du validator (H8_validation_v1), reprises

1. **39 demi-tours permis contre OSM** : 14 « seule sortie » avec un motif d'interdiction, plus 25 « reconnexion ». Parmi eux, **2 contredisent un `no_u_turn` explicite** : Maréchal Leclerc 9583 → 9584 et Gambetta 21068 → 21069. **À ratifier par PM.** Par ailleurs, 145 des 587 « seule sortie » sont des nœuds de bordure, c'est-à-dire des impasses créées par la découpe de Paris.
2. **« Permis » veut dire « non interdit »** : 1 809 des 8 114 `permis_osm` (22 %) sont hors carrefour, dont 1 069 à des feux. Exemple : Charenton 1788/1789, lignes d'arrêt de feux directionnels sur une voie à double sens. Le demi-tour s'y fait en pleine voie.
3. **Tours d'îlot classés « chaussée séparée »** : 73 interdits avec une distance de Hausdorff > 20 m, et 75 qui relient des rues de noms différents. Environ 15 % seraient donc des tours d'îlot. S'y ajoutent les 151 `no_u_turn` à `via` way, non appliqués.
4. **`subnetwork` recalcule la « seule sortie »** : en recherche sur le secteur (frontière figée), des demi-tours interdits dans Paris deviennent permis aux impasses créées par la découpe. La règle diffère donc entre les deux temps de l'AG. Non corrigé : à trancher (garder la règle de Paris dans le sous-réseau, au risque de trajets non routables).
5. **Heure 9 = vidange**, désormais explicite au §3.
6. **« Pas d'effet en mode OSM » veut dire « non détecté »** : 3 graines, même liste de trajets, pas d'IC.
7. **Explication non testée** : « les anneaux persistent parce qu'OSM permet leurs demi-tours ».
8. Sabotage : 6 tests échouent, et non 4 (§4).

## 8. Points ouverts pour PM

- **B2** : quel défaut pour le CLI ? Aujourd'hui, sans fichier, tous les demi-tours sont interdits et 411 trajets sont non routables. L'alternative est le mode OSM, conforme à I3. Non tranché ici.
- Ratifier le domaine de surcharge de t5 par règle (11 800 trajets avec interdictions).
- Ratifier les 2 demi-tours qui contredisent un `no_u_turn` explicite.
- Trancher la règle de demi-tour à appliquer dans le sous-réseau (point 4 du §7).
