# P1-G : critères G1, coût (G4) et test T2 = P4 (G3) — v1

sim-engineer, 2026-11-20. Décisions PM G1-G5 : `docs/decisions/DEC-log.md`. Choix faits sans PM : section « P1-G — sim-engineer » du même fichier.

## 1. Ce qui a changé (engine/)

| Fichier | Changement |
|---|---|
| `core/src/sim.rs` | `SimConfig.no_block_box` (T2) ; coincés cumulés et injectés cumulés par heure (`HourDiag`) ; `stuck_vehicles` (véhicules distincts sur le run) ; profil du pas par phase (`StepProfile`) ; recherche de rotation mémoïsée de façon exacte (époques) et raccourci « arête non pleine » |
| `core/src/criteria.rs` (nouveau) | `p1_criteria` : (a) anneaux par heure, vidange comprise ; (b) coincés cumulés ÷ injectés cumulés ; (c) Edie de pointe (heures 8, 9, 17, 18, 19 simulées) |
| `core/src/routing.rs` | `td_route_timed` (durée du plus court chemin dépendant du temps) ; `td_path_time` (durée d'un itinéraire donné sur les mêmes coûts) |
| `core/src/assign.rs` | (d) `relative_gap` à chaque itération (tous et guidés, cas non FIFO comptés), parallèle et déterministe ; critères G1 par itération dans `IterLog` ; `RunSummary.criteria` et `criteria_iter0` |
| `cli/src/main.rs` | `--p-guided` vaut 0,5 par défaut (G2), 1 en référence explicite ; `--max-iterations` ; `--no-block-box` (désactivé par défaut) ; affichage des critères par itération |
| `cli/src/sha256.rs` (nouveau) + `main.rs` | Provenance : au lancement, `provenance_demande.json` (`trips`, `trips_sha256` 64 hex) écrit dans le dossier de `--out`, hash affiché ; SHA-256 FIPS 180-4 codé sans crate (vecteurs officiels en test) |
| `core/tests/t2_criteria.rs` (nouveau) | 5 tests : T2 sur une chaîne, T2 sur une grille 8×8 (conservation à chaque pas, pas de blocage généralisé), déterminisme T2 à 1 et 6 fils, critères sur un anneau, relative gap |

### Définitions

- **T2 (`--no-block-box`)** : la règle du coincé ne peut plus forcer un véhicule sur une arête de sortie pleine (passage S+1 supprimé). La rotation d'un interblocage circulaire est conservée. Elle avance chaque véhicule d'un cycle de files pleines d'une arête à la fois, sans dépasser aucun stockage. C'est désormais la seule soupape contre les anneaux. Choix fait sans PM.
- **Relative gap** : RG = Σᵢ (Cᵢ(itinéraire courant) − Cᵢ*) / Σᵢ Cᵢ*.
  - Il est calculé à départ fixé, sur les coûts de l'itération qu'on vient de simuler (Little : max(c0, N/X), pas de 900 s, dernier pas prolongé au-delà de l'horizon).
  - Cᵢ* = min(plus court chemin dépendant du temps, itinéraire courant). Les trajets dont l'itinéraire courant bat le Dijkstra (coûts non FIFO) sont comptés (`gap_non_fifo`).
  - La forme est celle des DTA (Chiu et al. 2011, *DTA: A Primer*, TRB E-C153), à confirmer par le validator.
- **Coincé cumulé** : un véhicule compte une fois, dès sa première application de la règle (passage forcé ou rotation).

## 2. Tests (`cargo test --release`, exit 0)

- `cargo fmt` et `cargo clippy --all-targets --release -- -D warnings` : exit 0, aucun warning.
- `cargo test --release` : 40 tests passés (dont 2 nouveaux pour SHA-256), 3 ignorés (échelle Paris, inchangés), 0 échec.
- Les 5 tests de vérité (`tests/truth.rs`) : conservation, Webster, diagramme fondamental, déterminisme, pas de blocage généralisé. Tous verts, inchangés (le défaut `no_block_box = false` garde la dynamique de référence).
- T2 (`tests/t2_criteria.rs`) :
  - chaîne à arête lente : en référence, 1 coincé et 1 dépassement de stockage ; avec T2, 0 et 0, et le second véhicule attend la libération (≥ 750 s) ;
  - grille 8×8 (9 000 trajets, 4 h de vidange) : conservation vérifiée à chaque pas, 9 000/9 000 arrivés dans les deux modes, 0 dépassement avec T2 ;
  - déterminisme : sorties identiques sur deux runs à 1 fil et un run à 6 fils, T2 actif, p_guided 0,5, 4 itérations.
- Sondage hors test (grille 8×8 à 100 m) :
  - le régime bascule entre 11 600 trajets (tous arrivés, 0 coincé) et 11 800 trajets (anneaux et blocage persistant), dans les deux modes ;
  - au-delà du seuil, T2 réduit les coincés de 5 à 35 % sans supprimer les anneaux.
- Paris réel, `--assign --max-iterations 2`, graine 1 : Parquet identique à 1 et 18 fils (SHA `e1f8bb9a…bdb7`).
- Provenance : `provenance_demande.json` du run T1 = `123dc49b…7887` (identique à `sha256sum`) ; `calib_report.run_demand_provenance` renvoie `verifiee` avec la demande T1 et refuse (ValueError) avec `provisional.parquet`.

## 3. Coût (G4) : voir `docs/PERF.md`, section P1-G

- Profil du pas sous blocage :
  - avant : 80 % du temps dans la recherche de cycle (21,7 M recherches pour 91 rotations) ;
  - après le mémo exact : ×3,3 sur Paris 0-9 h (20,7 → 6,2 s par heure simulée) ;
  - Parquet identique (SHA `fec522b2…`, et `5a265361…` sur 8-9 h + 1 h).
- Le relative gap coûte 24 s-cœur par itération et par graine sur 8-10 h, soit 4 fois la simulation.
- La projection NAS (28 fils) est dans PERF.md, avec l'hypothèse d'un rapport de vitesse entre cœurs, non mesuré.

## 4. Test T2 contre la référence (G3)

Paris, demande provisoire (`demand/provisional.parquet`, pas T1), 8-9 h + 1 h de vidange, graines 1, 2 et 3, `--assign --max-iterations 5`. Valeurs à la dernière itération (5e réaffectation) : moyenne [min-max] sur 3 graines. Sorties brutes : scratchpad `g/T2_{ref,t2}_p{0.5,1}.{json,log,parquet}`.

| Critère (G1) | Réf. p = 0,5 | T2 p = 0,5 | Réf. p = 1 | T2 p = 1 |
|---|---|---|---|---|
| (a) relevés avec anneau, itération 0 (même routage initial) | 41 [39-43] | 43,7 [42-46] | 41 [39-43] | 43,7 [42-46] |
| (a) relevés avec anneau, it. 5, heure 8 | 0 [0-0] | 0,3 [0-1] | 0 [0-0] | 0 [0-0] |
| (a) relevés avec anneau, it. 5, heure 9 (vidange, sans départs) | 35,7 [26-41] | 35,7 [32-40] | 15,0 [9-22] | 10,7 [2-22] |
| (b) coincés cumulés ÷ injectés (80 216), % | 2,02 [1,91-2,09] | 0,61 [0,58-0,65] | 1,57 [1,38-1,80] | 0,28 [0,01-0,43] |
| (c) Edie pointe 8-10 h, km/h | 13,84 [13,68-13,93] | 13,25 [13,08-13,49] | 15,52 [15,39-15,77] | 15,36 [15,21-15,57] |
| Edie heure 8 seule, km/h | 21,93 [21,90-21,99] | 21,84 [21,73-21,93] | 23,80 [23,74-23,86] | 23,68 [23,55-23,74] |
| (d) relative gap, it. 0 | 14,3 [12,0-16,3] | 10,5 [7,7-13,3] | 14,3 [12,0-16,3] | 10,5 [7,7-13,3] |
| (d) relative gap, it. 5 | 7,6 [7,2-7,9] | 6,7 [3,8-8,7] | 5,6 [3,6-9,0] | 7,1 [2,6-10,6] |
| Véhicules encore en route à 10 h | 13 008 [12 741-13 437] | 14 505 [14 037-14 913] | 11 204 [10 742-11 596] | 11 366 [11 061-11 760] |
| Variation des flux, dernière it., % | 3,3 [2,9-3,7] | 3,3 [3,0-3,8] | 5,3 [5,0-5,6] | 5,2 [4,5-6,0] |
| Premier anneau (s depuis minuit) | 33 180 [32 580-34 140] | 32 540 [31 380-33 660] | 33 960 [33 180-35 040] | 33 480 [33 000-33 960] |

Lecture (chiffres ci-dessus seulement, 3 graines, aucun IC) :

- **(a) T2 ne supprime pas les anneaux.**
  - À itinéraires identiques (itération 0), T2 en compte autant ou un peu plus (43,7 contre 41).
  - Après 5 réaffectations, il reste 36 relevés avec anneau à p = 0,5 dans les deux modes. À p = 1, il en reste 11 contre 15, mais les étendues se chevauchent (2-22 contre 9-22).
  - Dans toutes les variantes, les anneaux naissent entre 8 h 43 et 9 h 44, puis vivent dans l'heure de vidange. L'heure 8 en est presque exempte.
  - La condition de G5 (« T1/T2 suppriment les anneaux de pointe ») n'est **pas** remplie par T2 seul, dans cette version de T2.
- **(b) La baisse des coincés avec T2 est en partie mécanique.**
  - T2 interdit le passage forcé. Il ne reste comme coincés que les véhicules tournés dans un anneau. Le critère passe sous 1 % par construction.
  - Le nombre de véhicules encore en route à 10 h ne baisse pas : 14 505 contre 13 008 à p = 0,5, et 11 366 contre 11 204 à p = 1.
- **(c) Edie** : T2 ne change rien au-delà de 0,6 km/h. La réaffectation à p = 1 gagne environ 1,7 km/h sur p = 0,5.
  - La pointe 8-10 h inclut l'heure 9, qui est ici une vidange sans départs.
  - L'heure 8 seule donne 22 à 24 km/h. Ce n'est pas comparable à la cible de 9,6 km/h, qui porte sur 7-21 h.
- **(d) Relative gap** : c'est un **rapport**, pas un pourcentage : 14,3 signifie que le coût courant dépasse le coût minimal de 1 430 %. Il est calculé sur des coûts de Little max(c0, N/X), qui explosent sur une arête bloquée (§ 5 point 3). Il est très élevé (2,6 à 19,7) et non monotone d'une itération à l'autre. Les flux ne se stabilisent pas à 2 % en 5 itérations : il reste 3 à 6 % de variation.

## 4 bis. T1 (portes pondérées par les capteurs) et T1+T2 contre la référence (demande du coordinateur)

**Avertissement : T1 est contaminée.** La pondération des portes par les capteurs utilise toutes les stations et tous les jours, sans le split calage/validation/réserve. Ses résultats ne peuvent servir ni de validation ni de critère d'acceptation ; ils indiquent seulement une sensibilité.

Demande T1 : `demand/provisional_portes_capteurs_v1.parquet`, SHA-256 `123dc49ba0bf04d3a09ce1e3baeaaa6dd59d11aa7420602c0fd6a7e98fac7887` (enregistré par le run dans `provenance_demande.json`). Même protocole : 8-9 h + 1 h de vidange, graines 1, 2 et 3, `--assign --max-iterations 5`. Commandes dans `g/{t1,t1t2}_p{0.5,1}/cmd.txt` (scratchpad). Code de sortie 0 pour les 4 runs. 81-86 s mur par run (PC, 18 fils).

### p_guided = 0,5 (run principal, G2)

Valeurs : moyenne [min-max] sur 3 graines ; « it. 5 » = après la 5e réaffectation ; h9 = heure de vidange, sans départs.

| Critère | Réf. | T2 | T1 | T1+T2 |
|---|---|---|---|---|
| (a) anneaux it. 0 | 41.0 [39.0-43.0] | 43.7 [42.0-46.0] | 5.0 [5.0-5.0] | 9.0 [6.0-13.0] |
| (a) anneaux it. 5, h8 | 0.0 [0.0-0.0] | 0.3 [0.0-1.0] | 3.3 [0.0-5.0] | 0.0 [0.0-0.0] |
| (a) anneaux it. 5, h9 | 35.7 [26.0-41.0] | 35.7 [32.0-40.0] | 0.0 [0.0-0.0] | 4.3 [4.0-5.0] |
| (b) coinces % | 2.02 [1.91-2.09] | 0.61 [0.58-0.65] | 1.06 [0.92-1.19] | 0.13 [0.08-0.23] |
| (c) Edie pointe | 13.84 [13.68-13.93] | 13.25 [13.08-13.49] | 15.55 [15.32-15.69] | 14.94 [14.84-15.01] |
| Edie h8 | 21.93 [21.90-21.99] | 21.84 [21.73-21.93] | 22.56 [22.37-22.66] | 22.53 [22.48-22.56] |
| (d) gap it0 | 14.3 [12.0-16.3] | 10.5 [7.7-13.3] | 7.7 [6.2-8.5] | 13.2 [3.8-18.4] |
| (d) gap it5 | 7.6 [7.2-7.9] | 6.7 [3.8-8.7] | 1.5 [1.2-1.7] | 4.0 [2.2-6.2] |
| en route 10 h | 13008 [12741-13437] | 14505 [14037-14913] | 8941 [8676-9303] | 10246 [9869-10533] |
| dflux % | 3.3 [2.9-3.7] | 3.3 [3.0-3.8] | 3.3 [3.0-3.5] | 3.7 [3.3-4.4] |
| 1er anneau s | 33180 [32580-34140] | 32540 [31380-33660] | 30300 [30300-30300] (2/3 graines) | 34740 [34020-35280] |


### p_guided = 1 (référence d'équilibre, option explicite)

| Critère | Réf. | T2 | T1 | T1+T2 |
|---|---|---|---|---|
| (a) anneaux it. 0 | 41.0 [39.0-43.0] | 43.7 [42.0-46.0] | 5.0 [5.0-5.0] | 9.0 [6.0-13.0] |
| (a) anneaux it. 5, h8 | 0.0 [0.0-0.0] | 0.0 [0.0-0.0] | 2.7 [1.0-5.0] | 9.3 [5.0-18.0] |
| (a) anneaux it. 5, h9 | 15.0 [9.0-22.0] | 10.7 [2.0-22.0] | 2.0 [0.0-4.0] | 16.7 [0.0-50.0] |
| (b) coinces % | 1.57 [1.38-1.80] | 0.28 [0.01-0.43] | 0.75 [0.63-0.90] | 0.06 [0.00-0.11] |
| (c) Edie pointe | 15.52 [15.39-15.77] | 15.36 [15.21-15.57] | 17.73 [17.38-17.91] | 16.88 [16.50-17.25] |
| Edie h8 | 23.80 [23.74-23.86] | 23.68 [23.55-23.74] | 24.20 [23.99-24.33] | 23.99 [23.73-24.34] |
| (d) gap it0 | 14.3 [12.0-16.3] | 10.5 [7.7-13.3] | 7.7 [6.2-8.5] | 13.2 [3.8-18.4] |
| (d) gap it5 | 5.6 [3.6-9.0] | 7.1 [2.6-10.6] | 0.7 [0.6-1.0] | 1.9 [0.7-2.6] |
| en route 10 h | 11204 [10742-11596] | 11366 [11061-11760] | 7283 [6891-7689] | 8473 [8222-8712] |
| dflux % | 5.3 [5.0-5.6] | 5.2 [4.5-6.0] | 4.7 [3.9-5.9] | 4.8 [4.5-5.3] |
| 1er anneau s | 33960 [33180-35040] | 33480 [33000-33960] | 31640 [30300-32340] | 31060 [30300-31560] |

- À p = 1, T1 donne le meilleur résultat des quatre variantes :
  - 7 283 véhicules en route à 10 h ;
  - relative gap de 0,7 ;
  - Edie de pointe de 17,7 km/h ;
  - coincés à 0,75 %.
- Il garde pourtant de petits anneaux (3 arêtes au plus) dans l'heure 8 pour les 3 graines (1 à 5 relevés). Le critère (a) n'est donc pas tenu.
- Avec T1+T2, la graine 2 garde un anneau de 4 arêtes pendant 18 relevés en heure 8 et 50 en vidange. Sans passage forcé, seule la rotation peut le défaire, et elle n'y suffit pas toujours : T2 peut figer un petit anneau.

Lecture (3 graines, aucun IC) :

- **T1 réduit fortement le blocage.** À l'itération 0, on passe de 41 à 5 relevés avec anneau. Les itinéraires initiaux ne sont **pas** identiques : T1 change la demande (origines et destinations aux portes), donc les itinéraires de l'itération 0. Après 5 réaffectations :
  - aucun anneau dans l'heure de vidange ;
  - 8 941 véhicules encore en route à 10 h, contre 13 008 ;
  - relative gap de 1,5 contre 7,6 ;
  - Edie de pointe de 15,6 contre 13,8 km/h.
- **Le critère (a) = 0 n'est pas tenu strictement.** Deux graines sur trois gardent un anneau de 2 arêtes pendant 5 relevés, à partir de 8 h 25.
  - Correction (v2) : le premier anneau de T1 à l'itération 0, à 30 240 s (8 h 24) pour les 3 graines, est identifié. C'est une boucle de **3 arêtes courtes à la Porte Brancion** (15e) : `edge_id` 16386 (OSM way 362885190, trunk_link, 15 m, stockage 4), 8856 (way 31614833, avenue de la Porte Brancion, 30,5 m, stockage 4) et 12738 (way 84796907, avenue de la Porte Brancion, 26,2 m, stockage 3). Elle est identique pour les graines 1 et 2 : c'est un artefact déterministe d'une petite boucle d'échangeur, pas un conflit de carrefour. L'anneau de 2 arêtes à 30 300 s de l'itération 5 n'est pas identifié, car il faudrait rejouer les itinéraires de l'itération 5 (outil : `paris_premier_anneau` dans `engine/core/tests/paris.rs`, itération 0 seulement).
- **(b) reste au voisinage de 1 %** (0,92-1,19).
- **T1+T2 n'améliore pas T1**, dans cette version de T2 seulement (passage forcé supprimé, rotation conservée ; § 5 point 1). Une autre règle de non-blocage pourrait donner un autre résultat.
  - Il supprime les anneaux de l'heure 8, mais en crée en vidange (4,3 relevés, un anneau de 50 arêtes pour la graine 1).
  - Il laisse plus de véhicules en route (10 246 contre 8 941).
  - L'Edie baisse de 0,6 km/h.
  - La baisse de (b), à 0,13 %, est en partie mécanique (§ 5, point 2).
- **La condition de G5** (« T1/T2 suppriment les anneaux de pointe ») est presque remplie par T1 seul à p = 0,5, sans l'être strictement. Décision à PM.

### Demande par porte, avant (base) et après (T1), départs entre 8 h et 9 h

Calculé sur les deux Parquet de demande (`origin_zone` et `dest_zone` commençant par « P ») ; étiquettes reprises de `results/portes_controle/T1_portes_avant_apres.parquet` (data-engineer). Journée entière : `docs/reports/T1_portes_v1.md`.

Trajets partant entre 8 h et 9 h : base 80216, T1 80192.

| Porte | Voie | entrées 8-9 h base | T1 | sorties 8-9 h base | T1 | étiquette E/S |
|---|---|---|---|---|---|---|
| P00 | Tunnel Ambroise Paré | 1077 | 113 | 0 | 0 | capteurs/inutilisable |
| P01 | (sans nom OSM) | 1077 | 873 | 1524 | 535 | capteurs/capteurs |
| P02 | Avenue du Président Wilson | 2508 | 364 | 2287 | 355 | capteurs/capteurs |
| P03 | Autoroute de l’Est | 1075 | 1072 | 0 | 0 | repli_voies/inutilisable |
| P04 | Avenue de Joinville | 1788 | 1785 | 381 | 380 | repli_voies/repli_voies |
| P05 | Quai Marcel Boyer | 2505 | 610 | 2288 | 932 | capteurs/capteurs |
| P06 | Boulevard Henri Sellier | 1075 | 1073 | 1143 | 1146 | repli_voies/repli_voies |
| P07 | Avenue Charles de Gaulle | 1430 | 2019 | 1527 | 1920 | capteurs/capteurs |
| P08 | (sans nom OSM) | 1431 | 924 | 1146 | 1485 | capteurs/capteurs |
| P09 | Rue de Paris | 358 | 953 | 381 | 951 | capteurs/capteurs |
| P10 | (sans nom OSM) | 1790 | 425 | 1527 | 764 | capteurs/capteurs |
| P11 | Boulevard Bineau | 716 | 1884 | 762 | 1127 | capteurs/capteurs |
| P12 | Avenue Jean Lolive | 717 | 675 | 761 | 1003 | capteurs/capteurs |
| P13 | Avenue du Général Leclerc | 357 | 589 | 384 | 949 | capteurs/capteurs |
| P14 | Avenue des Canadiens | 1791 | 1792 | 1907 | 1908 | repli_voies/repli_voies |
| P15 | Quai du Quatre Septembre | 716 | 715 | 762 | 763 | repli_voies/repli_voies |
| P16 | Avenue de Fontainebleau | 718 | 920 | 765 | 1412 | capteurs/capteurs |
| P17 | Quai du Point du Jour | 1430 | 1454 | 1527 | 1389 | capteurs/capteurs |
| P18 | Boulevard du Général Kœnig | 1074 | 1073 | 767 | 764 | repli_voies/repli_voies |
| P19 | Avenue Aristide Briand | 1074 | 1480 | 1527 | 855 | capteurs/capteurs |
| P20 | Route de la Reine | 714 | 1528 | 759 | 842 | capteurs/capteurs |
| P21 | Avenue Gabriel Péri | 356 | 374 | 383 | 362 | capteurs/capteurs |
| P22 | Avenue Jean Jaurès | 717 | 412 | 762 | 541 | capteurs/capteurs |
| P23 | Avenue Pierre Brossolette | 359 | 1329 | 763 | 1276 | capteurs/capteurs |
| P24 | Avenue de Paris | 717 | 1167 | 760 | 698 | capteurs/capteurs |
| P25 | Boulevard Gambetta | 358 | 1092 | 380 | 696 | capteurs/capteurs |
| P26 | Avenue Victor Hugo | 356 | 683 | 382 | 583 | capteurs/capteurs |
| P27 | Avenue Édouard Vaillant | 716 | 1572 | 764 | 1089 | capteurs/capteurs |
| P28 | Avenue Michelet | 358 | 505 | 382 | 746 | capteurs/capteurs |
| P30 | Boulevard Jean Jaurès | 1072 | 797 | 1146 | 760 | capteurs/capteurs |
| P31 | Avenue de Verdun | 716 | 951 | 381 | 1510 | capteurs/capteurs |
| P32 | Autoroute de l’Est | 0 | 0 | 1906 | 1907 | inutilisable/repli_voies |
| P33 | Rue de Paris | 358 | 309 | 380 | 362 | capteurs/capteurs |
| P34 | Rue Ernest Renan | 0 | 0 | 764 | 1041 | inutilisable/capteurs |
| P35 | Rue Rouget de Lisle | 1072 | 1049 | 1145 | 1378 | capteurs/capteurs |
| P36 | Avenue Saint-Maurice du Valais | 360 | 360 | 760 | 769 | repli_voies/repli_voies |
| P37 | Avenue Georges Clemenceau | 1074 | 1074 | 761 | 763 | repli_voies/repli_voies |
| P38 | Avenue de Paris | 717 | 718 | 765 | 761 | repli_voies/repli_voies |
| Total | | 34727 | 34713 | 34709 | 34722 | |

- Les portes de l'Est (A4, Gravelle, Vincennes : P03, P04, P14, P32, P36, P37, P38) sont inchangées, en repli sur les voies.
- Le gain de T1 vient donc du rééquilibrement des portes avec capteurs, pas d'un délestage de l'Est. Exemples : P00, P02, P05 et P10 baissent de 4 à 10 fois en entrée ; P11, P20, P23, P25 et P27 montent de 2 à 4 fois.
- Lien causal avec les anneaux non établi : aucune comparaison arête par arête des anneaux n'a été faite.

## 5. Points à relire par le validator

1. **Interprétation de T2**. Passage forcé supprimé, rotation conservée : est-ce bien la « règle de non-blocage de carrefour » voulue par PM (G3) ? L'alternative, qui retient aussi en amont, ne s'engager que si l'arête de sortie a de la place au moment de l'entrée sur le carrefour, n'est pas codée.
2. **Critère (b) sous T2**. Il change de sens : les passages forcés n'existent plus, donc le ratio n'est pas comparable entre les modes. Les véhicules encore en route sont un meilleur témoin.
3. **Ordre de grandeur du relative gap**. Le coût de Little d'une arête bloquée (X ≈ 0) vaut N, soit jusqu'à des milliers de secondes. Ce coût est prolongé au-delà de l'horizon (dernier pas de 900 s), donc quelques trajets bloqués dominent la somme. Il faut juger si le gap ne devient lisible qu'une fois les anneaux supprimés, ou s'il faut un plafond, un horizon plus long ou une médiane par trajet. Non fait : ce serait un choix de définition.
4. **Définition de la pointe**. Avec `--start-h 8 --hours 1 --drain-h 1`, l'heure 9 (vidange) est comptée en pointe. L'heure 8 seule est donnée à part.
5. **Mémo de la rotation**. Il est exact par argument d'invariance : un échec reste un échec tant qu'aucune file ne bouge. C'est vérifié par SHA identiques sur deux fenêtres, pas prouvé formellement. Relire `find_cycle`, `try_rotate` et les incréments de `rot_epoch` dans `sim.rs`.
6. **Provenance**. `provenance_demande.json` est écrit dans le dossier de `--out`. Deux runs dans le même dossier l'écrasent : il faut un run par dossier, comme le suppose `calib_report`. L'implémentation SHA-256 maison est vérifiée par les vecteurs FIPS et par `sha256sum` sur la demande T1.
7. **T1, anneaux résiduels de 2-3 arêtes dès 8 h 25 ; T1+T2 graine 2 à p = 1, anneau de 4 arêtes persistant 68 relevés**. Il faut identifier ces arêtes et dire s'il s'agit d'un artefact du réseau (paire d'arêtes courtes face à face) ou d'un vrai conflit. Fait en partie (v2) : le premier anneau de T1 à l'itération 0 est la boucle de 3 arêtes de la Porte Brancion (§ 4 bis). Les autres ne sont pas identifiés.
8. **Projection NAS**. Le rapport de vitesse entre cœurs P et E est une hypothèse non mesurée. Mesure à faire quand PM le dira (DEC-log D6).

## 6. Non fait (consignes)

La campagne 10 graines n'est pas lancée. T1 a été lancé sur demande expresse du coordinateur, après la livraison de T2 (§ 4 bis). Aucune constante nouvelle ; `docs/params_proposal.toml` n'est pas touché.
