# V1-diag : blocage persistant du moteur sous demande V1.6 (v2)

Agent : sim-engineer, 2026-11-19. Deuxième passage après le refus partiel du validator (`docs/reports/V1_diag_validation_v1.md` : a), b), c) signés avec réserves, d) refusé, motifs B1, B2, B3). La v1 (`V1_diag_blocage_v1.md`) reste intacte. Cette v2 la remplace pour d), et pour les réserves R1-R9.
Périmètre : aucune modification de `engine/`, de `demand/provisional.parquet`, de `data/params.toml`, des jours ou des stations. Les sensibilités de demande sont des **filtres en mémoire** dans un outil hors dépôt : aucune copie de la demande n'est écrite. Elles sont étiquetées `scale:f`, `dropedges` ou `droprandom`, et ce sont des expériences de diagnostic, pas des scénarios.

## Ce qui change par rapport à la v1

| Point v1 | v2 |
|---|---|
| d)4 « la règle à 300 s referme l'anneau » ; P5 « 10 s supprime l'anneau » | **Retiré** (B1). L'anneau existe aussi avec stuck_time 10 s : `out10/log.txt`, t = 32 100, et 71/90/93 rotations, qui supposent un cycle fermé. stuck_time ne règle que la vitesse de rotation d'un anneau déjà formé. Le détecteur v1 était aveugle après chaque rotation, car `blocked_since` est remis à zéro. |
| d)2 « un seul foyer » | Ne vaut que pour la fenêtre froide [7 ; 9). En journée continue (D7), un premier grand anneau se ferme à 3 h 37-3 h 42 (graines 1 et 2), côté porte de Vincennes (B2, ci-dessous). Ces deux foyers partagent toutefois un même noyau, l'avenue Daumesnil (arête 8464). |
| d)6 « pas un problème de volume de demande » | **Retiré** (B3). Les expériences montrent que le volume **et** la concentration de l'affectation comptent (§ 3). « Une affectation sensible à la capacité suffirait » reste une **hypothèse** : aucun run d'affectation n'a été fait. |
| Détecteur de cycle | v2 structurel : succ(e) = arête suivante de la tête de e si cette arête est pleine (file ≥ stockage). Il ne dépend plus de `blocked_since`, et il est relevé toutes les **60 s**. Un cycle de succ est un anneau de files pleines. |

## Méthode et reproductibilité

- Outil `diag2` : crate hors dépôt qui dépend de `twin-core` par chemin et n'utilise que son API publique. Sa source et ses sorties sont dans `results/diag/V1_diag_blocage/v2/` (non versionné, `results/` est ignoré). Usage : `diag2 <out> <params.json> <trips.parquet> <h0> <h1> <instantanés> <mode>`. Graines 1, 2, 3. Le tirage `scale` et `droprandom` utilise un splitmix64 de graine fixe 20 261 119 par indice de trajet.
- Paramètres : `engine/core/tests/data/params_v1.json`. Demande : `demand/provisional.parquet`. Moteur : `engine/` inchangé depuis `7404aa7`.
- Contrôle de reproduction : `w79_base` donne les mêmes arrivés, coincés et rotations que la CLI (91 422 / 91 093 / 91 383 ; 3 053 / 3 306 / 2 956 ; 13 / 15 / 13) et que la v1.

| Commande (dans le scratchpad, sorties copiées dans `v2/`) | Code de sortie | Mur |
|---|---|---|
| `cargo build --release --offline` (diag2) | 0 | 7 s (dépendances déjà compilées) |
| `diag2 w79_base … 7 9 8,9 none` | 0 | 17,8 s |
| `diag2 w79_dropgrav … dropedges:gravelle_ids.txt` (60 arêtes « Avenue de Gravelle ») | 0 | ≈ 18 s |
| `diag2 w79_droprand … droprandom:13786` | 0 | ≈ 18 s |
| `diag2 w79_scale_0.8 … scale:0.8` ; `w79_scale_0.5 … scale:0.5` | 0 / 0 | ≈ 18 s chacun |
| `diag2 c09_none … 0 9 3,4,5,6,7,8,9 none` (journée continue D7) | 0 | 173 s, soit **6,4 s par heure simulée** (3 graines, 18 fils, détection de cycle toutes les 60 s) |
| `diag2 c09_scale_0_8` ; `c09_scale_0_5` | 0 / 0 | 40 s / 18 s |
| `python -I diag2_an.py <run>` (8 runs), `diag2_little.py`, `diag2_nuit.py`, `diag2_noyau.py` | 0 | < 30 s |
| `python -I diag_tree.py` (v1 corrigée : alias de colonnes) | **0** ; la version v1 (`diag_tree_v1.py`) sortait en **1** (`DuplicateError`, dernière ligne), après ses lignes utiles (R6) | |

## 1. Fermeture des anneaux (R2) et rôle de stuck_time (B1)

- Fenêtre [7 ; 9), détecteur v2 au pas de 60 s, premier anneau de files pleines : **8 h 21 / 8 h 16 / 8 h 17** (graines 1/2/3). Ses tailles successives sont 62 à 66 arêtes, avec l'avenue Daumesnil, l'avenue de Gravelle, le boulevard Poniatowski, la place Édouard-Renard, l'avenue de Saint-Maurice et l'avenue de la Porte de Charenton. L'anneau final de 42 arêtes (Bercy, Robert-Etlin, périphérique) s'établit vers 8 h 32-8 h 35.
- Un anneau n'est pas statique. Après une rotation, la nouvelle tête peut viser une autre arête : l'anneau se défait puis se reforme, ce qui explique les absences ponctuelles. Les rotations de h8 ont lieu sur plusieurs anneaux successifs (66, 64, 62, puis 42 arêtes). Par rue : Gravelle 15, Poniatowski 13, quai de Bercy 4, Robert-Etlin 4 (3 graines). Cela confirme R3 : 6-8 des 13-15 rotations se produisent hors de l'anneau final.
- stuck_time : retiré comme cause. 300 s, 60 s et 10 s donnent tous des anneaux. stuck_time ne fixe que la cadence de rotation, soit 13-15, 45-53 ou 71-93 rotations par heure.

## 2. Journée continue 0-9 h, configuration D7 (B2)

Source : `v2/c09_none` (`diag2_an.py`, `diag2_nuit.py`).

| Heure | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|---|
| Trajets partis (demande V1.6) | 40 116 | 27 588 | 18 948 | 13 175 | 13 348 | 21 561 | 39 842 | 62 436 | 80 216 |
| Arêtes à v/c affecté > 1 (tout-ou-rien) | 24 | 3 | 2 | 0 | 0 | 2 | 23 | 91 | 150 |
| Rotations au rouge g1/g2/g3 | 0/0/0 | 0/0/0 | 0/0/0 | 4/6/0 | 12/12/0 | 12/12/1 | 16/14/1 | 19/18/13 | 27/24/17 |
| Coincés g1/g2/g3 | 14/14/18 | 115/195/192 | 479/461/424 | 1 062/1 276/435 | 2 243/2 092/224 | 2 523/2 144/437 | 3 135/2 175/1 434 | 3 843/3 451/3 753 | 5 192/5 129/4 549 |

- **Mécanisme nocturne : hystérésis, pas demande de 3 h.** L'heure 0 compte 40 116 départs, la moitié de h8, sur un réseau vide à 0 h. Dès h0, l'affectation tout-ou-rien place v/c 2,51 sur l'avenue Daumesnil (8464 : secondary, 1 voie, part de vert 0,42, capacité 756 véh/h) et 2,40 sur Gravelle (22487). Les files s'accumulent de 0 h à 3 h. À 3 h (graine 1), 358 arêtes sont pleines (Gravelle 38, Soult 27, Poniatowski 20). Un grand anneau (80 arêtes et 7,1 km pour la graine 1) se ferme à **3 h 42 / 3 h 37** (graines 1/2 ; la graine 3 en diffère, voir « Métastabilité »). Il comprend : avenue Daumesnil (16 arêtes), boulevard Soult (15), avenue des Minimes (12), cours des Maréchaux, rond-point et avenue de la Porte de Vincennes, place Édouard-Renard. Le v/c affecté des départs de h3 n'y dépasse pas 0,82 : l'anneau est le reliquat de h0-h2. Une fois fermé, il ne se vide que par rotation et persiste quand la demande baisse.
- **Noyau commun.** L'arête 8464 (Daumesnil) appartient à 552 des 566 observations-minute de grands cycles (≥ 10 arêtes) en journée continue, à 35 sur 111 en fenêtre froide et à 166 sur 180 à ×0,8 (`diag2_noyau.py`). Les foyers « porte de Vincennes » et « Gravelle-Bercy » sont donc deux anneaux accrochés au même couloir surchargé, Daumesnil, Édouard-Renard et Gravelle. « Un seul foyer » est faux pour la journée continue, mais « un seul noyau » tient sur les 6 runs où des cycles existent.
- **Métastabilité (R1, B2).** La graine 3 ne ferme qu'un cycle de 4 arêtes à 3 h 38 et pas de grand anneau avant 7 h 14. Résultat : 111 714 véhicules en route à 9 h, contre 134 475 et 136 465 pour les graines 1 et 2 (−17 %), à demande identique (`--trips` : même demande pour toutes les graines). La fermeture d'un anneau absorbant dépend de l'ordre de service, si bien que l'issue est bimodale. Le « même anneau pour les 3 graines » de la fenêtre froide prouve une robustesse à l'ordre de service, pas à la demande (R1).

## 3. Expériences contrefactuelles de demande (B3)

Source : `diag2_little.py`. « Référence fluide » = trajets dont départ + coût de routage dépasse la fin de fenêtre (graine 1). Elle est optimiste, sans retard de file (R9).

| Run | Trajets | En route à la fin g1/g2/g3 | Référence fluide | Rapport (g1) | Rotations g1/g2/g3 | Têtes bloquées menant à un anneau (g1/g2/g3) |
|---|---|---|---|---|---|---|
| Fenêtre [7 ; 9), 100 % | 142 652 | 51 230 / 51 559 / 51 269 | 13 735 | 3,73 | 13 / 15 / 13 | 1 789 / 1 811 / 1 801 |
| − trajets passant par Gravelle (−13 786, −9,7 %) | 128 866 | 28 394 / 28 429 / 28 782 | 11 724 | 2,42 | **0 / 1 / 0** | **0 / 24 / 0** |
| − 13 786 trajets au hasard (témoin, même volume) | 128 866 | 42 701 / 43 252 / 43 014 | 12 377 | 3,45 | 10 / 15 / 14 | 1 410 / 524 / 0 |
| × 0,8 | 114 097 | 35 431 / 35 073 / 34 904 | 10 971 | 3,23 | 13 / 13 / 13 | 0 / 1 124 / 0 |
| × 0,5 | 71 232 | 13 204 / 13 356 / 13 373 | 6 863 | 1,92 | 0 / 0 / 0 | 0 / 0 / 0 |
| Journée continue 0-9 h, 100 % | 317 230 | 134 475 / 136 465 / 111 714 | 13 735 | 9,79 | 90 / 86 / 32 | 5 973 / 6 005 / 5 078 |
| Journée continue × 0,8 | 253 862 | 52 085 / 54 186 / 52 802 | 11 024 | 4,72 | 16 / 25 / 19 | 2 033 / 854 / 0 |
| Journée continue × 0,5 | 158 573 | 15 334 / 15 139 / 15 012 | 6 860 | 2,24 | 0 / 2 / 0 | 0 / 0 / 0 |

Lecture, sous la seule réserve de ces 8 runs à 3 graines :
- **À volume égal, la localisation décide.** Retirer les 9,7 % de trajets qui empruntent Gravelle supprime les anneaux et ramène les véhicules en route de 51 k à 28 k. En retirer autant au hasard laisse les rotations intactes (10-15) et 43 k véhicules en route.
- **Le volume compte aussi.** À ×0,8, la journée continue n'a plus de blocage nocturne (0 rotation de 0 h à 6 h), mais les anneaux reviennent à 7 h 43-7 h 55 sur Gravelle et Daumesnil. À ×0,5, il n'y a quasiment plus de cycle. La v1 l'excluait à tort.
- **Le blocage ne se réduit pas aux anneaux.** Sans Gravelle, le rapport à la référence reste à 2,4, avec 772 têtes bloquées et 5,5 k véhicules en attente d'origine. À ×0,5, il vaut encore 1,9-2,2. Une partie de cet écart tient au caractère optimiste de la référence. Le reste, une saturation diffuse, n'est pas localisé dans ce passage.
- **Hypothèse, non testée** : une affectation sensible à la capacité (P1) dissiperait le couloir Daumesnil-Gravelle (v/c 2,5-5 en tout-ou-rien). Elle n'est appuyée que par l'expérience « − Gravelle », qui retire des trajets au lieu de les réaffecter. Elle pourrait aussi ne faire que déplacer le premier anneau (question 5 du validator). Expérience qui trancherait : P1 implémentée, puis même tableau.

## 4. Réserves du validator

- R4 : la médiane 1,04 ne porte que sur les trajets arrivés. Parmi les départs de 7 h-7 h 30 (graine 1, fenêtre froide), 3 016 sur 31 204 (9,7 %) ne sont pas arrivés à 9 h, dont 3 005 ont une référence < 30 min. En comptant leur temps jusqu'à 9 h (borne inférieure), la médiane passe à 1,05, q75 à 1,17 et **q90 à ≥ 3,94** (contre 1,42 sur les seuls arrivés). La conclusion « perte concentrée » tient, avec une queue plus lourde que ce qu'annonçait la v1.
- R5 : dans le moteur, une « tête bloquée » est une tête dont `blocked_since` est défini. Cet état survit au rouge, et le seuil de 300 s mesure le temps depuis le premier blocage sans sortie, pas un blocage continu (sémantique proche du stuck de MATSim). 25/26/23 têtes sur environ 1 970 (1,3 %) ont un aval non plein. Le détecteur v2 n'utilise que le remplissage de l'aval.
- R6 : `diag_tree.py` est corrigé (exit 0), et la v1 conservée sous `diag_tree_v1.py` (exit 1). L'archive `results/diag/V1_diag_blocage/` n'est pas versionnée : faut-il versionner les preuves ? La décision revient à PM.
- R7 : l'encadrement d'Edie [9,53 ; 9,92] et le « ≤ 3 % » valent pour h8, graine 1 seulement. Ils ne sont pas démontrés pour 7-21 h.
- R8 : l'artefact S+1 entre dans `occupancy`, que le critère « état de trafic » (classe bloqué > 50 %) compare aux boucles. Il faut trancher P3 et P6 avant tout usage de ce critère.
- `docs/STATUS.md` l. 8 cite « fermé dès 8 h 25 ». C'est à corriger par PM en « 8 h 16-8 h 21 selon la graine (fenêtre froide), 3 h 37-3 h 42 en journée continue (graines 1-2) ».

## Conclusion d) révisée

Le blocage est un **interblocage absorbant** : des anneaux de files pleines, que seule la rotation (un véhicule par arête et par stuck_time) peut drainer, si bien qu'ils persistent après la baisse de la demande. Les anneaux s'accrochent dans tous les runs au couloir Daumesnil (8464) / Édouard-Renard / Gravelle (22487), que l'affectation tout-ou-rien sur coûts à vide charge à v/c 2,4-5. Ils se forment dès 3 h 37 en journée continue (graines 1 et 2 ; 7 h 14 pour la graine 3), à cause de la demande de h0 (40 k départs) et de l'hystérésis, et vers 8 h 16-8 h 21 en fenêtre froide. Leur fermeture dépend de l'ordre de service (issue à −17 % sur une graine). Concentration et volume y contribuent tous deux : à volume égal, la concentration domine. Qu'une affectation sensible à la capacité suffise reste une hypothèse.

## Corrections proposées (non faites ; accord PM requis)

| # | Proposition | Statut v2 |
|---|---|---|
| P1 | Réaffectation itérative du brief (`p_guided`, `reassign_frac`), puis rejouer le tableau du § 3 | Hypothèse à tester ; c'est l'expérience décisive |
| P2 | Exporter `veh_time_s` (Edie par arête) ; ne plus agréger `speed_kmh` | inchangé |
| P3 | `occupancy` : documenter ou plafonner le surnombre S+1 ; indicateur « arête à S+1 toute l'heure » | inchangé, à trancher avant le critère état de trafic (R8) |
| P4 | Règle de non-blocage de carrefour ou priorités aux nœuds sans feu (ADR) | renforcé : c'est elle qui vise la formation des anneaux absorbants |
| P5 | ~~stuck_time 10 s supprime l'anneau~~ | **retiré** (B1) ; stuck_time ne règle que la cadence de rotation |
| P6 | Plafond 0,733 (paire 7,5 / 5,5) à revoir par PM | inchangé |
| P7 | data-engineer : voies et classe de Daumesnil 8464 (1 voie, secondary) et de Gravelle ; origine des 40 116 départs de h0 (moitié de h8), qui sont la cause directe du blocage nocturne | étendu |
| P8 | Mesurer la variance inter-graines (bimodalité de fermeture des anneaux) avant toute comparaison de plans de feux | nouveau |
