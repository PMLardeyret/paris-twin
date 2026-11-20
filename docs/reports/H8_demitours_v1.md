# H8 — Règle des demi-tours dans le routage (v1)

sim-engineer, 2026-11-20. Décision PM I3 (`docs/decisions/DEC-log.md`). Contexte : `docs/reports/P1H_aretes_courtes_v2.md` (anneaux = demi-tours locaux à Gravelle et Charenton). Rien n'est commité.

Limites générales :
- 3 graines, sans IC ; chaque nombre est donné en moyenne [min-max] entre graines ;
- la demande est `demand/provisional.parquet`, **contaminée, provisoire** ; même liste de trajets pour toutes les graines ;
- aucune réaffectation n'a convergé (plafond de 5 itérations, variation des flux finale 2,6-3,3 %) ;
- la pointe reste bloquée dans toutes les variantes (≈ 24-25 % des injectés encore en route à 10 h).

## Résumé

- Le routage interdit désormais les demi-tours par défaut. Ils sont permis seulement si OSM les permet (option `--uturns`) ou si le demi-tour est la seule sortie du nœud. `--uturns-legacy` restaure l'ancien routage, au SHA près.
- **Gravelle et Charenton 1788/1789** : ce sont des demi-tours sur un même tronçon à double sens, sans restriction. La règle OSM les **permet**. En mode OSM, les grands anneaux de pointe restent : plus grand anneau 79 [70-84] arêtes, contre 78 [70-82] en référence. Le seul demi-tour d'anneau P1H interdit par OSM est 20577/20579 (Charenton, chaussée séparée).
- **Tous interdits** (sans fichier) : plus grand anneau 42 [42-42], plus aucun anneau avec demi-tour, Edie à 8 h 9,22 [9,11-9,32] km/h contre 8,41 [8,37-8,45]. Mais **411 trajets ne sont plus routables** (0,2 %) et la règle contredit OSM sur 8 726 demi-tours permis.
- Les écarts référence / OSM restent dans l'étendue entre graines sur tous les indicateurs sauf les relevés avec anneau en heure 7, où les étendues se chevauchent aussi (5-8 contre 2-6). On ne conclut pas à un effet en mode OSM.

## 1. Définitions (choix faits sans PM, DEC-log H8)

- **Demi-tour** (graphe compilé) : enchaînement e → f au nœud aval(e), avec aval(f) = amont(e). Il y en a 9 277 au réseau.
- **Chaussée séparée** : e et f viennent de deux tronçons compilés distincts, tous deux à sens unique. C'est la convention OSM des chaussées séparées. Limite : le tour d'un îlot bordé de deux sens uniques reçoit le même classement.
- **Restrictions appliquées** : relations `type=restriction` à `via` nœud (`restriction`, `restriction:motorcar` ; `except` motorcar ignoré). On applique `no_u_turn` (e → f), et `only_*` vers un autre way (qui interdit le demi-tour).
- **Restrictions non appliquées** : `via` way (151 `no_u_turn` en IDF), conditionnelles, hgv. Les demi-tours géométriques par une traverse de terre-plein (deux nœuds distincts) ne sont pas des demi-tours au sens ci-dessus. Ils restent donc permis dans tous les modes.
- **Seule sortie** : un demi-tour qui est la seule sortie de son nœud est toujours permis, dans le moteur comme dans la table. Sans cette exception, 49 trajets n'étaient pas routables en mode OSM.
- **Reconnexion** (table OSM) : on prend la plus grande composante fortement connexe du graphe des enchaînements sans interdiction. Si des arêtes en sortent une fois les interdictions appliquées, les demi-tours interdits qui partent de ces arêtes ou y mènent sont réautorisés, jusqu'à stabilité.
  - Résultat : 1 passe, 25 réautorisés. 24 sont classés `chaussee_separee` (petites boucles à sens unique, raquettes) ; 1 est un `no_u_turn` (rue du Maréchal Leclerc).
  - Non routables en mode OSM : 17 sans reconnexion, 0 avec.

## 2. Table `data/processed/uturns_osm.parquet`

- Produite par `pipeline/pipeline/uturns.py`. Commande : `cd pipeline && PYTHONIOENCODING=utf-8 uv run python -m pipeline.uturns`.
- Source : extrait Geofabrik déjà présent dans `data/raw/osm` (PBF `5c68edbe…`), sans nouveau téléchargement. Le réseau est reconstruit depuis le PBF et vérifié identique au réseau compilé (`88080e16…`).
- Sortie : `07efedfe…`. Statistiques : `data/processed/uturns_osm_stats.json`.

| Statut | Motif | Nombre |
|---|---|---|
| permis | `permis_osm` (même tronçon à double sens, sans restriction) | 8 114 |
| permis | `seule_sortie` (dont 13 `;chaussee_separee`, 1 `;no_u_turn`) | 587 |
| permis | `reconnexion;chaussee_separee` / `reconnexion;no_u_turn` | 24 / 1 |
| interdit | `chaussee_separee` | 442 |
| interdit | `chaussee_separee` + `no_u_turn` / + `only` | 11 / 6 |
| interdit | `no_u_turn` | 72 |
| interdit | `only_autre_mouvement` | 20 |
| **total** | 8 726 permis, 551 interdits | 9 277 |

Relations à `via` nœud : 11 166 lues en IDF, 111 appliquées à Paris.

Demi-tours présents dans les anneaux de pointe (couple d'arêtes inverses dans un même anneau, 7-10 h, simulation finale, toutes graines) :
- référence et OSM : 21 couples chacun ;
- **tous `permis_osm`** : avenue de Gravelle et avenue Daumesnil, dans le bois de Vincennes ;
- référence seule : Daumesnil 8460-8465, 13315/13316, 13648-13651, 18378/18379, 19814/19815 ;
- OSM seule : Gravelle 19836-19851 ;
- script jetable de contrôle (scratchpad, non versionné) ; à refaire par `validator` à partir de `rings.csv` et de la table.

## 3. Expérience avant / après

`tools/h8_run.sh permis|osm|interdits` :
- Paris 5-9 h + 1 h de vidange (départ à 5 h, standard I2) ;
- graines 1, 2, 3 ; `--assign --max-iterations 5` ; p_guided 0,5 (défaut du CLI) ;
- demande provisoire, 204 055 trajets ;
- sorties dans `results/sim/H8_demitours/<variante>/` (`summary.json`, `rings.csv`, `edges_hourly.parquet`, `log.txt`).

Analyse : `tools/h8_demitours.py` (testé par `tests/test_h8_demitours.py`, couverture 97 %), sortie `results/sim/H8_demitours/h8_analyse.json`.

| Indicateur | Référence (permis, `--uturns-legacy`) | OSM (`--uturns`) | Tous interdits (défaut sans fichier) |
|---|---|---|---|
| Injectés | 204 055 | 204 055 | 203 644 (411 non routables) |
| Relevés avec anneau, h7 | 6,0 [5-8] | 3,3 [2-6] | 2,7 [0-5] |
| Relevés avec anneau, h8 | 50,0 [47-55] | 44,0 [41-46] | 48,7 [39-55] |
| Relevés avec anneau, h9 | 47,0 [37-59] | 48,3 [45-55] | 57,3 [54-60] |
| Plus grand anneau h7-h9 (arêtes) | 78,0 [70-82] | 79,3 [70-84] | 42,0 [42-42] |
| Anneaux (relevé × anneau) h7-h9 | 104,7 [91-123] | 99,0 [88-117] | 112,7 [97-123] |
| dont avec un couple d'arêtes inverses | 59,7 [56-64] | 62,7 [60-67] | 0 [0-0] |
| Edie heure 8 (km/h) | 8,41 [8,37-8,45] | 8,58 [8,47-8,66] | 9,22 [9,11-9,32] |
| En route à 8 h | 26 195 [26 131-26 248] | 25 980 [25 680-26 386] | 25 021 [24 921-25 210] |
| En route à la fin (10 h) | 51 717 [51 466-51 862] | 51 292 [50 802-52 026] | 49 113 [48 843-49 570] |
| Coincés cumulés | 6 074 [5 695-6 441] | 6 138 [5 616-6 471] | 4 792 [4 441-4 998] |
| Coincés / injectés | 2,98 % [2,79-3,16] | 3,01 % [2,75-3,17] | 2,35 % [2,18-2,45] |
| Relative gap, itération 5 | 2,36 [1,94-2,58] | 2,94 [2,67-3,32] | 2,82 [2,37-3,11] |

Lecture, sans conclure au-delà de 3 graines :
- **Référence → OSM** : toutes les étendues se chevauchent. La règle OSM ne change presque rien ici, parce que les demi-tours des anneaux sont permis par OSM.
- **Référence → tous interdits** : étendues disjointes pour le plus grand anneau, Edie à 8 h, en route à 8 h et à la fin, et coincés. Mais la demande n'est pas la même (411 trajets en moins), et la réduction des en-route à la fin (−2 600) dépasse les 411 trajets perdus.
  - Les anneaux ne disparaissent pas : relevés en h9 plus nombreux, 57 [54-60] contre 47 [37-59]. Ils sont plus petits et sans demi-tour.
  - Ce mode n'est pas une règle conforme à OSM : c'est une borne.
- **Anciens chiffres au départ à 7 h** (P1H, H2 : 13 relevés avec anneau en h8, Edie 12,05 km/h, 1 graine, demande de base) : étiquetés **« préchauffe insuffisante »**. Ils ne sont pas comparables. La référence au départ à 5 h donne ici 50 [47-55] et 8,41 km/h, cohérents avec H2 au départ à 5 h (55 ; 8,45 km/h, 1 graine).

## 4. Code

- `engine/core/src/network.rs` :
  - `UturnMode { Interdits (défaut), Osm, PermisTous }` ;
  - `turn_allowed(e, f)` : demi-tour permis si seule sortie, ou si listé en mode OSM ;
  - `load_osm_uturns` exige la liste complète des demi-tours du réseau et refuse une liste d'un autre réseau ;
  - `subnetwork` conserve la règle.
- `engine/core/src/routing.rs` : Dijkstra par arêtes, statique et dépendant du temps, avec départage (coût, arête). `PermisTous` garde l'ancien Dijkstra par nœuds.
- `engine/cli/src/main.rs` : options `--uturns FICHIER` et `--uturns-legacy` (exclusives) ; ligne `demi-tours : …` dans le log.
- `engine/core/src/provenance.rs` : provenance v2 avec `uturn_mode` (`interdits` / `osm` / `permis`) et `uturns` (nom + SHA-256), comme `min_storage_veh`.
- `calib_report` ne lit pas encore `uturn_mode`.

## 5. Vérifications

Toutes les commandes sont lancées le 2026-11-20 et sortent avec le code 0.

- **Rust** : `cargo fmt --check` OK ; `cargo clippy --all-targets -- -D warnings` OK.
- **`cargo test --release`** : 53 passés, 0 échec, 4 ignorés. Détail :
  - cli 4 ; lib 6 ; assign 9 ; h1 3 ; h8_uturns 7 ; sector 6 ; t2 7 ;
  - truth 11 + 1 ignoré ;
  - paris : 3 ignorés.
- **Tests de vérité** (`truth.rs`) : conservation, Webster, diagramme fondamental, déterminisme et pas de blocage sont verts.
- **t5, point de surcharge** (12 500 trajets, domaine V/C 1,03-1,09 déclaré avec l'ancien routage) :
  - en référence, assertions inchangées ;
  - en mode par défaut, V/C ≈ 1,11 et 5/10 graines non vidangées en 3 h : c'est **imprimé comme constat** et non asserté. Le domaine est à redéclarer par PM.
  - Le critère nominal est asserté dans les deux modes.
- **Test qui échoue si l'interdiction est neutralisée** : `turn_allowed` forcé à `true`, 4 tests h8 échouent. Code restauré.
- **Même SHA à 1 et N fils** (Paris 8-9 h + 1 h, graine 1, 2 itérations) :
  - référence `e1f8bb9a…bdb7` (identique à H4/P1-G) ;
  - OSM `6e655243…9602` (rejoué avec la table finale : 199,8 s à 1 fil, 35,6 s à 18 fils) ;
  - tous interdits `3796bbca…362f`.
  - Test `routage_identique_a_1_et_n_fils`.
- **Python** :
  - pytest : 199 passés ;
  - `ruff check` et `ruff format --check` propres ;
  - couverture : `uturns.py` 98 %, `h8_demitours.py` 97 %.

## 6. Performance (`docs/PERF.md`, section H8)

- Le routage par arêtes multiplie environ par 2 le coût des plus courts chemins (gap ×2,1).
- La simulation est inchangée (≈ 2,6 s par heure simulée, 80 000 trajets, 1 itération).
- Expérience H8, à 18 fils, les trois variantes lancées en concurrence : 52,3 (référence) / 71,2 (OSM) / 67,3 (interdits) s mur par heure simulée.

## 7. Points pour `validator`

1. Définition de la chaussée séparée (tour d'îlot inclus) et restrictions non appliquées (`via` way, traverses de terre-plein).
2. Exceptions « seule sortie » (587 permis) et « reconnexion » (25, dont 1 `no_u_turn` qui contredit OSM).
3. Le mode par défaut sans fichier laisse 411 trajets non routables. Le CLI les compte (`non_routables`) sans les injecter. Faut-il faire du mode OSM le défaut des campagnes ? Décision à PM.
4. t5 : le domaine de surcharge reste établi avec l'ancien routage ; à redéclarer.
5. Couples de demi-tours d'anneau, tous `permis_osm` (§2) : à recontrôler à partir de `rings.csv`.
6. Le rapprochement « couple d'arêtes inverses dans un anneau » vaut demi-tour : chaînage vérifié en P1H, **non revérifié ici**.
7. `calib_report` n'affiche pas `uturn_mode`.
