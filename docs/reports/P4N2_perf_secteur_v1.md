# P4N2 — Performance du secteur à frontière figée, demande avec couches, 1 à 20 cœurs (v1)
30 déc. 2026, sim-engineer. Branche `nuit-29dec` (ADR-011, étape 2), fiche EXP-022. **Mesure de temps seulement** : demande provisoire, entrées hors GO ; aucun chiffre de trafic n'est lu ni interprétable, aucune métrique de calage.

## Entrées (aucune entrée gelée ouverte, copiée ni hachée)
Construites par `tools/p4n2_entrees.py` (`ba2c3b13…b75e`), qui refuse tout chemin de `.usine/nuit_gelees.txt`. Manifeste complet : `data/processed/p4n2/manifeste.json` du worktree (non versionné, gardé pour l'étape AG).

| Entrée | Origine | SHA-256 |
|---|---|---|
| nœuds `p4n2_base/network_nodes.parquet` | `pipeline.network` sur `data/raw/osm/ile-de-france-latest.osm.pbf` (`5c68edbe…edc5`), 97 s | `d6114960…da86` |
| base `p4n2_base/network_paris.parquet`, `portes.parquet` | idem ; topologie (edge_id, u, v, geom_xy) identique à `network_paris.parquet` du parent, longueurs à 3e-9 m | `17ad9feb…cc72`, `00b58ba5…3724` |
| arêtes `network_paris_v12c_v2.parquet` | parent (topologie contrôlée égale à la base) | `6aed95dc…8b22` |
| carrefours `p4n2/intersections_v12c.parquet` | `pipeline.intersections` sur la base reconstruite | `95148489…9646` |
| secteur `p4n2/secteur_p4n2_simule.parquet` | `bordure.aretes_secteur` sur v12c_v2 (580 arêtes : 37 entrées, 1 entrée-sortie, 505 intérieures, 37 sorties) | `aaf8fc4f…004b` |
| paramètres `p4n2/params_p4n2.json` | `pipeline.params_json` sur `data/params.toml` (`343a953a…6c13`) | `4231960d…937b` |
| bordure `bordure_magenta_v2.parquet`, plans `feux_secteur_refA_v2.parquet`, demi-tours `uturns_osm.parquet` | parent | `42c163dd…47ea`, `03cf5a6a…a0e2`, `003c6d0b…8fbc` |
| demande `demand/provisional_couches_p4n2_s20261229.parquet` | `demand_couches.build`, graine 20261229, capteurs `sensor_edges_v3` (`5414cfbe…a11b`) et paires `doublons_k3_paires_v3` (`738534bf…d64b`), `counts.parquet` (`aa9fa399…fc5d`), MOBPRO (`faeda03d…ed7d`), compositions (`59b0250f…a935`) | `58d30b91…1547` |

Demande : 1 380 290 trajets par jour (car 724 046, motorcycle 255 513, van 219 072, taxi 99 391, bus 42 163, hgv 40 105) ; facteur d'échelle 1,228. Reconstruite deux fois : Parquet identique. Le moteur ne distingue pas les classes (pas d'équivalent véhicule particulier).

Les SHA du secteur et des paramètres reconstruits sont égaux à des valeurs déjà inscrites dans le dépôt (`bordure_magenta_v2_stats.json`, `docs/PERF.md`) : les deux constructions sont déterministes. Aucun fichier gelé n'a été comparé.

## Commandes
Binaire du worktree `e63a1e01…2e3c` (HEAD `3069f2b`, `cargo build --release --locked` sans recompilation). Script `tools/p4n2_perf.sh` (`98a2d4c3…cb95`) : `smoke`, `m1`, `m2`, `m3 1 2 4 8 12 16 20`, `m4`. Options communes : `--sector-edges`, `--border-flows`, `--signal-plans`, `--start-h 6 --hours 14 --drain-h 1`, routage à vide, demande figée (commande S2/S7). Fils fixés par `RAYON_NUM_THREADS`, `/usr/bin/time -v`, `timeout 900`. Tableau : `python3 tools/p4n2_perf_table.py --out results/perf/p4n2/perf_p4n2.json`.

Machine : Intel Core i7-14700, 20 cœurs visibles (8 P et 12 E, sans hyperthreading), 22 Go de RAM. 86 runs, tous `rc=0`, du 30 déc. 07:18 à 07:36 UTC, un lot à la fois. 3,87 h de CPU au total.

## Résultats
Une évaluation simule 14,09 h (6 h à 20 h 05, dernier véhicule arrivé). Elle compte 77 435 trajets dans le secteur et 0 coincé, sur tous les runs.

**M1 : fils d'un run** (1 graine, moyenne de 2 répétitions, écarts de mur ≤ 2 %)

| Fils | Mur (s) | Préparation : demande + routage de Paris (s) | Simulation du secteur (s) | CPU (s) |
|---|---|---|---|---|
| 1 | 27,32 | 26,41 | 0,60 | 27,2 |
| 2 | 14,34 | 13,45 | 0,59 | 27,2 |
| 4 | 7,86 | 6,96 | 0,60 | 27,3 |
| 8 | 4,98 | 4,08 | 0,60 | 30,5 |
| 12 | 4,21 | 3,31 | 0,60 | 35,8 |
| 16 | 3,78 | 2,88 | 0,60 | 40,3 |
| 20 | 3,43 | 2,52 | 0,60 | 43,2 |

Accélération à 20 fils : × 8,0. Seul le routage de Paris est parallèle. La simulation d'une graine est séquentielle : 0,60 s, soit 0,043 s par heure simulée. Le run complet à 20 fils prend 0,24 s par heure simulée.

**M2 : un processus, N graines, N fils** et **M3 : N processus simultanés à 1 fil**

| N | M2 mur (s) | M2 évaluations/s | M2 CPU (s) | M2 RSS (Go) | M2 simulation moy. (s) | M3 mur du lot (s) | M3 évaluations/s | M3 CPU (s) | M3 RSS total (Go) | M3 simulation moy. (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 27,32 | 0,037 | 27,2 | 0,47 | 0,60 | 27,22 | 0,037 | 27,1 | 0,47 | 0,59 |
| 2 | 27,55 | 0,073 | 54,6 | 0,90 | 0,60 | 27,39 | 0,073 | 54,5 | 0,93 | 0,61 |
| 4 | 27,88 | 0,143 | 109,9 | 1,6 | 0,61 | 27,73 | 0,144 | 109,9 | 1,9 | 0,61 |
| 8 | 30,91 | 0,259 | 243,0 | 3,0 | 0,72 | 35,26 | 0,227 | 251,6 | 3,7 | 0,67 |
| 12 | 38,87 | 0,309 | 447,3 | 3,9 | 0,74 | 43,04 | 0,279 | 437,2 | 5,6 | 0,70 |
| 16 | 43,68 | 0,366 | 677,6 | 5,3 | 0,85 | 52,67 | 0,304 | 696,2 | 7,5 | 0,74 |
| 20 | 46,37 | 0,431 | 892,8 | 6,5 | 1,08 | 63,33 | 0,316 | 1 016,6 | 9,3 | 0,83 |

Le débit croît presque linéairement jusqu'à 4. Au-delà, le CPU par évaluation passe de 27 s à 45 s (M2) ou 51 s (M3). Cause probable, non séparée par cette mesure : cœurs E plus lents, bande passante mémoire, baisse de fréquence. M2 (graines dans un seul processus) donne le meilleur débit : × 1,36 sur M3 à N = 20.

**M4 : affectation statique** (`--static-assign`, BPR 0,15 / 4 proposées, non signées ; 1 graine, 20 fils) : 421,7 s de mur, dont 420,0 s d'affectation (15 heures, convergées 15/15). 8 380 s de CPU, soit 2,33 h-cœur ; RSS 1,9 Go ; simulation 0,58 s.

**Déterminisme** : Parquet `335cea80…6a69` identique sur les 15 runs à 1 graine (1 à 20 fils, deux répétitions, essai). M3 graine 1 (`m3_n1_p1`, `m3_n2_p1`) : même SHA.

**Prédictions de la fiche** :
- simulation 0,5-1,5 s : tenu (0,60 s) ;
- préparation 20-40 s à 1 fil : tenu (26,4 s) ;
- préparation 3-8 s à 20 fils : manqué, 2,52 s, plus rapide que prévu ;
- rapport préparation / simulation > 5 : tenu en CPU (44 à 1 fil, environ 70 à 20 fils) et jusqu'à 12 fils en temps de mur (5,5) ; manqué à 16 et 20 fils en temps de mur (4,8 ; 4,2).

Hypothèse (simulation < moitié de l'évaluation) : tenue, la simulation fait 17 % du temps de mur à 20 fils.

## Projection : AG niveau 1 (50 × 100 × 9 = 45 000 évaluations, une évaluation = le run ci-dessus, 14,1 h simulées)

| Variante | Base de mesure | Mur sur cette machine (20 cœurs) | h-cœur (20 cœurs × mur) | CPU mesuré |
|---|---|---|---|---|
| A. CLI complet par évaluation (routage de Paris refait) | M2, N = 20 : 0,431 évaluation/s | **29,0 h** | **580** | 558 h |
| A'. idem, M3 (20 processus) | 0,316 évaluation/s | 39,6 h | 792 | 635 h |
| B. routes et bordure calculées une fois, simulation du secteur seule | 0,60 s (seule) à 1,08 s (20 en parallèle, M2) par évaluation | **0,38 à 0,68 h** | **7,5 à 13,5** | idem |
| préparation unique de B | M1 20 fils ; M4 si routes d'équilibre statique | 3,4 s ; 7 min | négligeable ; 2,3 | |

Lecture :
- A dépasse le plafond de 2 h de mur par run (règle 18) : il faudrait environ 15 runs de 2 h.
- B tient en un seul run. Il suppose un pilote d'AG qui garde réseau, itinéraires et bordure en mémoire et ne relance que `Sim` (étape 3, non écrit ; le CLI actuel refait tout le routage).
- B suppose aussi que les plans du secteur ne modifient pas les itinéraires. Dans le CLI actuel, les coûts du routage de Paris incluent le retard aux feux (`routing_costs`). Figer les itinéraires est donc un choix de modèle à déclarer, pas un détail de performance.
- Les 9 évaluations sont prises comme 9 runs complets de 6 h à 20 h. Pour une autre fenêtre, multiplier par le nombre d'heures simulées : 0,043 à 0,077 s par heure simulée pour B, 0,16 s par heure simulée (mur à 20 cœurs, M2) pour A.
- Hors périmètre : le rejeu des 50 meilleurs plans dans Paris entier avec adaptation (Paris bloqué en dynamique, étape 4), la mémoire d'un pilote en un seul processus (M2 : 0,33 Go par graine en plus).

## Limites
- Une seule machine, cœurs hétérogènes. Le placement P / E n'est pas contrôlé ; la charge à 1 min affichée avant un run est celle des runs précédents (aucun autre calcul pendant la mesure, non garanti au-delà).
- Demande et bordure provisoires, hors GO. Le coût de simulation croît avec la congestion (P4, `docs/PERF.md`) : ici 0 coincé et aucun anneau. Une demande calée plus chargée peut coûter plus cher.
- M3 N = 20 : 9,3 Go de RSS au total sur 22 Go ; l'usage du swap n'a pas été mesuré pendant les lots.
