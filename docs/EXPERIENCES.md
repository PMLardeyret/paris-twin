# Registre des expériences

ADR-007, règle 18 : pas de run long (> 15 min de mur) sans fiche écrite avant le lancement, accord PM, un seul run lourd à la fois, 2 h de mur au plus. Gabarit : annexe D d'ADR-007. Les fiches nouvelles s'ajoutent à la suite (EXP-022 et au-delà).

## Historique du 18 au 23 nov. 2026 (EXP-001 à EXP-021)

Reconstitué le 24 nov. depuis `docs/decisions/DEC-log.md`, `docs/reports/`, `docs/PERF.md`, `docs/INFRA.md`. Les champs Hypothèse et Prédiction n'ont pas été écrits à l'époque : « non écrite avant le run ». Les autres champs absents des rapports sont « non établi ». Les chiffres sont recopiés des rapports, jamais recalculés. Le seul run de l'historique avec tolérances écrites avant le lancement est P4 (EXP-021). Non lancé, faute d'accord PM : P1 critère de sortie (10 graines, environ 680 h-cœur, environ 68 h mur, `docs/INFRA.md`).

### EXP-001 — V1_diag : diagnostic du blocage de V1.6 (19 nov.)
Hypothèse : non écrite avant le run.
Prédiction : non écrite avant le run.
Configuration : demande V1.6 `demand/provisional.parquet`, `engine/core/tests/data/params_v1.json`, moteur inchangé depuis `7404aa7`, fenêtre 7-9 h et journée continue 0-9 h, graines 1-3, outil `diag2` hors dépôt (SHA du réseau : non établi).
Référence gelée : aucune : référence mouvante (contrôle de reproduction `w79_base` = CLI : arrivés 91 422 / 91 093 / 91 383, coincés 3 053 / 3 306 / 2 956, rotations 13 / 15 / 13).
Un seul changement : plusieurs variantes (retrait Gravelle, retrait au hasard, ×0,8, ×0,5, `stuck_time` 10 / 60 / 300 s).
Règle de décision : non écrite avant le run.
Coût maximal : non établi ; journée continue 173 s de mur (6,4 s par heure simulée, 18 fils).
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : anneau de files pleines vers 8 h 16-21 selon la graine (fenêtre 7-9 h) ; en continu 3 h 37 / 3 h 42 (graines 1, 2), 7 h 14 (graine 3). Rotations au rouge 13 / 15 / 13 (7-9 h), 27 / 24 / 17 (0-9 h). Retrait Gravelle : 3 672 véh-h contre 2 392 pour le témoin aléatoire (lecture du rapport : « à volume égal, la localisation décide » : REFUSÉ par le validator, D1 et D2, requalifié en hypothèse E1). Comparable à : aucun : référence mouvante. Rapport `V1_diag_blocage_v1_v2.md`.

### EXP-002 — B3/P1 : routage à capacité, journée 0-24 h (20 nov.)
Hypothèse : non écrite avant le run.
Prédiction : non écrite avant le run (critères de sortie exigés : anneaux de nuit 0, coincés en pointe < 1 %, variation des flux < 2 %).
Configuration : journée 0-24 h + 1 h, graine 1, `--assign`, 2 réaffectations ; SHA demande et réseau : non établi dans le rapport relu.
Référence gelée : aucune : référence mouvante.
Un seul changement : non établi (premier run avec réaffectation).
Règle de décision : non écrite avant le run.
Coût maximal : non établi ; 24 132 s de mur, 6,7 h-cœur (`docs/INFRA.md`).
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : anneaux de nuit 366 → 338 (0 exigé) ; coincés en pointe 2,70 → 2,36 % (< 1 % exigé) ; variation des flux 15,9 % (cible < 2 %). Critère non atteint. Comparable à : aucun : référence mouvante. Rapport `P1_routage_capacite_v1`.

### EXP-003 — P1-G / T1 / T2 : préchauffe et mémo de rotation (20 nov.)
Hypothèse : non écrite avant le run.
Prédiction : non écrite avant le run.
Configuration : 7-9 h + 1 h, 3 graines, 5 réaffectations, p = 0,5 ; SHA demande et réseau : non établi dans le rapport relu.
Référence gelée : « Réf » du même rapport (départ 7 h, étiqueté « préchauffe insuffisante », I2).
Un seul changement : T1 (mémo de rotation), puis T1 + T2.
Règle de décision : non écrite avant le run.
Coût maximal : non établi ; profil du pas 184,6-186,4 s → 55,9 s (0-9 h, graine 1).
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : anneaux à h8 : Réf 17,7 / T1 17,3 / T1+T2 22,7 ; coincés 3,4 % ; en route à 10 h : 25,5 / 22,1 / 23,1 % ; Edie h8 : 12,0 / 12,8 / 12,5 km/h ; T2 n'apporte rien dans cette version. Mémo de rotation ×3,3. Parquet `fec522b2…`. Comparable à : la référence du même rapport seulement. Rapports `P1G_T2_v1`, `v2`.

### EXP-004 — H1/H2 : arêtes courtes, stockage minimal, départ 5 h (20-21 nov.)
Hypothèse : non écrite avant le run.
Prédiction : non écrite avant le run.
Configuration : `--min-storage 3`, 1 graine pour H2 ; autres SHA : non établi.
Référence gelée : run sans stockage minimal du même rapport (SHA : non établi).
Un seul changement : stockage minimal (H1) ; départ 5 h (H2).
Règle de décision : non écrite avant le run.
Coût maximal : non établi.
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : H1 « non démontré » ; H2 : départ 5 h, 55 relevés avec anneau contre 13, Edie 8,45 contre 12,05 km/h. Comparable à : aucun : référence mouvante. Rapport `P1H_aretes_courtes_v2`.

### EXP-005 — H4 : déterminisme entre nombres de fils (20-21 nov.)
Hypothèse : non écrite avant le run.
Prédiction : non écrite avant le run (attendu implicite : Parquet identique).
Configuration : mêmes entrées, 1 et 18 fils.
Référence gelée : run à 1 fil.
Un seul changement : nombre de fils.
Règle de décision : non écrite avant le run.
Coût maximal : non établi.
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : Parquet `e1f8bb9a…bdb7` identique à 1 et 18 fils (96,96 s contre 23,36 s) ; variante avec min-storage `eeaac6de…7bf5`. Comparable à : lui-même. La même vérification est refaite en M5 : graine 1, 5-9 h + 1 h, 2 itérations, 1 fil 662 s contre 18 fils 125 s, Parquet `217a2392…505c` identique (les deux runs ont tourné en même temps, temps perturbés).

### EXP-006 — H8 : demi-tours (20-21 nov., v1 à v4)
Hypothèse : non écrite avant le run.
Prédiction : non écrite avant le run.
Configuration : Paris 5-9 h + 1 h, graines 1-3, 5 réaffectations, 204 055 trajets, 18 fils ; v4 : table `003c6d0b…`, 8 715 permis, 28 permis contre OSM (15 reconnexions) ; SHA demande et réseau : non établi.
Référence gelée : `--uturns-legacy` (`e1f8bb9a…`).
Un seul changement : règle des demi-tours (legacy, OSM, tous interdits).
Règle de décision : non écrite avant le run.
Coût maximal : non établi ; 784 / 1 068 / 1 010 s de mur.
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : mode OSM (`6e655243…`) : pas d'effet détectable (anneau max 78 → 79, Edie h8 8,41 → 8,58 km/h) ; tous interdits (`3796bbca…`) : 42 arêtes, 9,22 km/h, 411 trajets perdus ; v4 Parquet `1cbbe7ae…e86c`. Comparable à : la référence legacy du même rapport.

### EXP-007 — H9 : audit de capacité (21 nov.)
Hypothèse : non écrite avant le run.
Prédiction : non écrite avant le run (seuil 10 % d'arêtes au-dessus de la capacité).
Configuration : audit statique du réseau ; SHA : non établi.
Référence gelée : aucune : référence mouvante.
Un seul changement : sans objet (audit).
Règle de décision : seuil 10 % cité dans le rapport ; antériorité non établie.
Coût maximal : non établi.
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : 13 / 1 934 arêtes (0,67 %) au-dessus de la capacité ; seuil 10 % non atteint ; 8 / 1 934 sur v12c v3. Comparable à : aucun : référence mouvante.

### EXP-008 — H10 : audit des phases de feux (21 nov.)
Hypothèse : non écrite avant le run.
Prédiction : non écrite avant le run.
Configuration : `results/sim/H10_phases/reference`, 5-9 h + 1 h, graines 1-3 ; SHA : non établi.
Référence gelée : aucune : référence mouvante.
Un seul changement : sans objet (audit).
Règle de décision : non écrite avant le run.
Coût maximal : non établi ; 482 s de mur.
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : 0 branche mal servie ; 0 % des arêtes d'anneau en aval (audit sans puissance selon le validator). Comparable à : aucun : référence mouvante.

### EXP-009 — M3 : référence V1.6, tL = 5 s, réseau v3 (21 nov.)
Hypothèse : non écrite avant le run.
Prédiction : non écrite avant le run.
Configuration : Paris 8-9 h + 1 h, graine 1, 2 réaffectations, demande V1.6 `35c90ace…` (1 407 740 trajets/jour), `results/sim/M3_reference/v3_v12c_t18`, SHA régénérés avec tL = 5 s : référence principale `56f04cd1ae97…`, ancienne configuration `f0965c88…`.
Référence gelée : celle-ci (devient la référence de N1).
Un seul changement : tL 4 → 5 s (L4) ; autres changements : non établis.
Règle de décision : non écrite avant le run.
Coût maximal : non établi ; mur 196,5 s à 1 fil, 33,6 s à 18 fils.
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : anneaux 0/60 à l'heure 8, Edie moteur 21,08 km/h (19,47 hors périphérique), en route à 9 h 26 647, GEH < 5 heure 8 : 16,8 % (Σ M/Σ C 0,61) sur 489 stations. Comparable à : N1 (même configuration).

### EXP-010 — M5 : départ 5 h, 3 graines, V1.7 (21 nov.)
Hypothèse : non écrite avant le run.
Prédiction : non écrite avant le run.
Configuration : départs 5-19 h + 1 h, graines 1-3, `--assign --max-iterations 5`, p_guided 0,5, 18 fils ; demande V1.7 `8f18e323…0c16` (1 216 880 trajets), binaire `8969fb55…7309`, réseau v3 `d09e7638…`, `intersections_v12c` `ad1467d2…`, `params.json` `4231960d…`, nœuds `45408912…`, demi-tours `003c6d0b…`.
Référence gelée : aucune : référence mouvante (M3 non comparable terme à terme : demande, préchauffe, itérations).
Un seul changement : non applicable (plusieurs changements depuis M3).
Règle de décision : non écrite avant le run.
Coût maximal : non établi ; 8 469 s de mur, 42,3 h-cœur.
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : réseau bloqué dès 7 h 18 (anneau 42 arêtes) ; 60/60 relevés avec anneau à l'heure 8 ; Edie moteur h8 8,50 / 8,48 / 8,35 km/h ; 78,3 % des injectés en route à 20 h ; coincés cumulés 2,66 % en moyenne ; GEH < 5 heure 8 : 17,7 %, heure 18 : 0,0 % ; variation finale des flux 7,7-8,7 % (non convergée). Non exploitable (diagnostic du moteur, pas un calage). Parquet `5309186a…bf07`. Comparable à : M3 avec réserves. Rapport `M5_run_depart5h_v1.md`.

### EXP-011 — M5 debug : cause de l'anneau (21 nov.)
Hypothèse : non écrite avant le run.
Prédiction : non écrite avant le run.
Configuration : agent debugger, sorties de M5 (SHA : non établi).
Référence gelée : M5 (EXP-010).
Un seul changement : demande V1.6 contre V1.7, départ 5 h.
Règle de décision : non écrite avant le run.
Coût maximal : non établi.
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : cause partielle ; l'anneau existe aussi avec V1.6 dès départ 5 h (12/60 relevés contre 55/60 avec V1.7). Comparable à : EXP-010. Rapport `M5_debug_anneau_v1`.

### EXP-012 — N1 : rotation d'un anneau plein après 30 s (22 nov.)
Hypothèse : non écrite avant le run.
Prédiction : non écrite avant le run.
Configuration : config M3 (Paris 8-9 h + 1 h, graine 1, `--assign --max-iterations 2`), binaire `5aa72341…16a4` ; Parquet `d05d82ad…380a` (v3 + v12c), base `13822da4…7ed6`.
Référence gelée : M3 (EXP-009).
Un seul changement : règle N1 (rotation après `cycle_stuck_time_s` = 30 s, défaut codé sans source).
Règle de décision : non écrite avant le run.
Coût maximal : non établi ; mur 202,1 s à 1 fil (M3 : 196,5), 40,5 s à 18 fils (M3 : 33,6).
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : rotations de cycle 3 contre 32 ; coincés base 3 519 / 2 544, v3 1 492 / 1 398 ; temps +11 à 25 % (validator). Critère « coincés » non comparable avant/après (R4). Comparable à : M3, même configuration. Rapport `N1_cycle_bloque_v2.md`.

### EXP-013 — N2 v2 : calage conjoint des échanges aux portes (22 nov.)
Hypothèse : non écrite avant le run.
Prédiction : non écrite avant le run (pré-enregistrement de λ non prouvable, validator R4).
Configuration : base V1.7 `8f18e323…0c16`, mobpro `03f2890d…`, demande produite `7397d751…4954`.
Référence gelée : V1.7 v2 (`8f18e323…`).
Un seul changement : non applicable (calage conjoint : échanges, navettes A-A, couche interne).
Règle de décision : non écrite avant le run.
Coût maximal : non établi ; relance du validateur 2 min 09 s, parquets identiques.
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : λ = 10⁵ retenu : k = 0,10, score LODO 0,773 (seuil 0,779) ; LODO λ = 10 : 0,742 ; échanges ÷10 ; k_aa 4,07 ; k_int 1,51. Critère ± 15 % non établi comme validation (artefact de diagnostic). Comparable à : V1.7 v2. Rapports `N2_echange_portes_v1`, `v2`, `v3`.

### EXP-014 — N3 run A : V1.7 + N1, départ 5 h (22-23 nov.)
Hypothèse : non écrite avant le run.
Prédiction : non écrite avant le run.
Configuration : binaire `5aa72341…16a4`, réseau `d09e7638…1074`, `intersections_v12c` `ad1467d2…0272`, nœuds `45408912…9ded`, demi-tours `003c6d0b…8fbc`, `params.json` `4231960d…`, `params.toml` `1961aeb8…`, demande `8f18e323…0c16`, 1 graine, 9 fils, `--start-h 5 --hours 14 --drain-h 1 --assign --max-iterations 5`.
Référence gelée : M5 graine 1 (EXP-010).
Un seul changement : N1 ajouté à V1.7 (M5 sans N1).
Règle de décision : non écrite avant le run.
Coût maximal : plafond 4 h annoncé ; 8 019 s de mur, code 0, environ 2,2-2,5 h-cœur.
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : Parquet `9a65d28b…`. 671 relevés avec anneau ; Edie 8 h 8,50 / 8,78 km/h ; en route à 20 h 936 822 (77,0 %) ; arrivés 280 058 ; GEH < 5 : 17,6 % (8 h), 0,0 % (18 h) ; coincés 54 699 (4,50 %), `rotations_cycle` 1 336 ; Σsim/Σobs 8 h : 0,778 près / 0,507 milieu / 0,431 loin. Comparable à : M5 graine 1 (758 relevés, 8,50 / 8,86, 950 033 en route, 30 216 coincés soit 2,48 %) ; coincés et rotations non comparables ; A hors plage M5 (3 graines). Rapport `N3_runs_depart5h_v1.md` (A et B v1), v3.

### EXP-015 — N3 run B v1 : perdu, garde-fou à 2 h (22 nov.)
Hypothèse : non écrite avant le run.
Prédiction : non écrite avant le run.
Configuration : comme EXP-014 avec la demande N2 v2 `7397d751…4954` ; lancé le 22/11 à 13:51, en parallèle de A.
Référence gelée : run A (EXP-014).
Un seul changement : demande N2 v2 (en plus de N1).
Règle de décision : non écrite avant le run.
Coût maximal : non établi ; arrêt par garde-fou à 7 297 s de mur (A : 7 298 s), environ 4 à 36 h-cœur selon l'hypothèse (CPU non mesuré).
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : aucune sortie ; itération atteinte inconnue. Perdu. Comparable à : aucun : référence mouvante.

### EXP-016 — N3 run B v2 : perdu, veille machine (22-23 nov.)
Hypothèse : non écrite avant le run.
Prédiction : non écrite avant le run.
Configuration : comme EXP-015 ; lancé le 22/11 à 15:55, plafond 4 h.
Référence gelée : run A (EXP-014).
Un seul changement : relance de v1.
Règle de décision : non écrite avant le run.
Coût maximal : plafond 4 h par garde-fou `sleep` (ne s'est pas déclenché, horloge figée) ; 64 289 s de mur (17 h 51), 3 h 13 de CPU, arrêté à la main par `taskkill` le 23/11 à 09:46.
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : aucune sortie. Veille machine Kernel-Power du 22/11 à 18:13:03 au 23/11 à 09:45:27 (établie, `N3_validation_v1` R1, erratum `N3_runs_depart5h_v4.md`). Perdu. Comparable à : aucun : référence mouvante.

### EXP-017 — P2 : run B v3 avec `progress.jsonl`, lancement détaché WMI (23 nov.)
Hypothèse : non écrite avant le run (attendu : le lancement détaché par WMI protège B).
Prédiction : non écrite avant le run.
Configuration : binaire `05cd64b7…c042`, entrées identiques à N3 (demande `7397d751…4954`, `params.json` `4231960d…`, réseau `d09e7638…1074`, `intersections_v12c` `ad1467d2…0272`, nœuds `45408912…9ded`, demi-tours `003c6d0b…8fbc`, `params.toml` `1961aeb8…`), 1 graine, 9 fils, mêmes options qu'EXP-014 ; démarrage 23/11 à 10:18:41, PID cli 15816.
Référence gelée : run A (EXP-014).
Un seul changement : lancement détaché et garde-fou de progression.
Règle de décision : non écrite avant le run.
Coût maximal : non établi.
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : dernière ligne à l'heure 10, 10:22:20 local (`wall_s` 218,5), sans `fin` ni `erreur`, machine éveillée (veille de 10:51 postérieure) ; cause inconnue. REFUSÉ comme run B par le validator. Compteurs v3 = v4 aux heures 5 à 8. Comparable à : aucun : référence mouvante. Rapport `P2_garde_fou_v1.md`.

### EXP-018 — P2 : run B v4 (23 nov.)
Hypothèse : non écrite avant le run.
Prédiction : non écrite avant le run.
Configuration : comme EXP-017 ; lancé le 23/11 à 11:09:21.
Référence gelée : run A (EXP-014).
Un seul changement : relance de v3.
Règle de décision : non écrite avant le run.
Coût maximal : non établi.
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : dernière ligne à l'heure 8, itération 0, 11:10:29 (`wall_s` 66,8) ; ni `fin` ni `erreur` ; aucun processus `cli` le 24/11 à 10:25 ; morts machine éveillée (veilles 10:51-11:05 et 11:24-12:20). Compteurs aux heures 5 à 8 : injectés 21 783 / 62 188 / 125 537 / 206 952 ; coincés 0 / 7 / 820 / 6 893. REFUSÉ comme run B. Comparable à : aucun : référence mouvante.

### EXP-019 — P2 : témoins bit à bit du garde-fou (23 nov.)
Hypothèse : non écrite avant le run (le garde-fou n'a aucun effet sur les sorties).
Prédiction : non écrite avant le run (attendu implicite : SHA identiques).
Configuration : ancien binaire `5aa72341…16a4`, nouveau `05cd64b7…c042`, entrées de A/B, graine 1.
Référence gelée : ancien binaire.
Un seul changement : ajout de `progress.jsonl`.
Règle de décision : non écrite avant le run.
Coût maximal : non établi ; 4 à 4,5 s par heure simulée, sans surcoût mesurable.
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : témoin (a) 5-7 h + 0,25 h, `--assign --max-iterations 1` : `e2aed2e9…6dad` (aussi à 9 fils) ; (p) 6-7 h + 0,1 h, graines 1-2, sans réaffectation : `adeefa3d…350a` ; (c) 6-9 h + 0,5 h : `235837dd…6f19`, rings `52e1530e…e940` ; tous identiques ancien et nouveau. SHA de A non rejoué (2,2 h). Comparable à : ancien binaire.

### EXP-020 — P3 : pourquoi N2 v2 divise-t-il les échanges par 10 ? (23-24 nov.)
Hypothèse : non écrite avant le run.
Prédiction : non écrite avant le run.
Configuration : lecture seule des artefacts `demand/provisional_v1.7*.parquet` et `results/N2v2/N2v2.json` ; script `p3.py` hors dépôt.
Référence gelée : V1.7 v2 `8f18e323…` (vraie base d'après le validator ; le rapport avait mélangé `39de0b82`).
Un seul changement : sans objet (analyse).
Règle de décision : non écrite avant le run.
Coût maximal : non établi ; aucun run moteur.
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : verdict INDÉTERMINÉ ; REFUSÉ par le validator. Chiffres corrects : entrants à 8 h 76 818 → 7 701 (÷9,98) ; journée 516 551 → 51 757 ; internes à 8 h 14 887 → 71 808 (×4,8). Aucune mesure indépendante aux portes. Comparable à : aucun : référence mouvante. Rapport `P3_echanges_div10_v1.md`.

### EXP-021 — P4 : sous-réseau Est à frontière figée (23 nov.)
Hypothèse : non écrite avant le run (tolérances T1 à T3 écrites avant le run, le 23/11 à 09:45 UTC : voir Règle de décision).
Prédiction : non écrite avant le run ; tolérances annoncées : T1 anneau à 7:23 ± 15 min, T2 Edie ± 15 %, T3 véhicules-km ± 15 % par heure de 5 h à 9 h.
Configuration : disque Lambert-93 centre (655 487,68 ; 6 858 980,22), rayon 2 735 m ; 3 005 arêtes, 284 plans de feux ; 5-10 h, sans vidange ; V1.7 `8f18e323…0c16` (75 565 trajets) ; 4 fils ; frontière issue de `edges_hourly.parquet` de A (`9a65d28b…4d45`) ; binaire final `3f1e1abf…2c5e`, réseau v12c v3, `params.json`.
Référence gelée : run A (EXP-014), `A_v17_s1_v2`.
Un seul changement : sous-réseau à frontière figée (une seule configuration lancée, aucun réglage après coup).
Règle de décision : fidèle si T1, T2 et T3 tiennent ; sinon arrêt, aucune conclusion.
Coût maximal : non établi ; runs 16 s, 32 s et 870 s de mur (dont pause machine 833 s), environ 0,09 h-cœur (0,13-0,16 avec les témoins).
Accord PM : sans objet (essai antérieur à l'ADR-007, fiche rétroactive)
Résultat : infidèle, T1, T2, T3 échouent, aucune conclusion. Premier anneau 28 800 s (8:00) contre 26 580 s (7:23). Écart d'Edie −25,7 / −50,1 / −66,5 / −67,0 / −75,4 % (5 à 9 h) ; véhicules-km −1,6 / −13,6 / −48,7 / −62,2 / −73,7 %. Plafond de sortie 7 893 → 2 888 véh/h ; 3 918 coincés libérés sur 75 565 (5,2 %). Déterminisme : Parquet `est_r2735_s1` = `_bis` = `9abc080a…03e6`. Témoin mode secteur (disque 1 000 m, 5-7 h) : Parquet `761fec35…0fb0` identique. Comparable à : run A, lui-même bloqué à 8 h (Edie 1,25 km/h) : pertinence contestée par les questions de jury du validator. Rapport `P4_sous_reseau_est_v1.md`.
Erratum (1er janv. 2027) : le plafond de sortie de P4 perdait le reliquat de crédit (0,4 à 7,4 % de capacité de sortie en moins selon l'heure) ; verdict inchangé, mais ce run ne prouve rien contre une frontière à plafonds horaires (V3_moteur_validation_v1, point 5).

### EXP-022 — P4-nuit-2 : performance du secteur à frontière figée, demande avec couches, 1 à 20 cœurs (29 déc.)
Hypothèse : le coût d'une évaluation du secteur à frontière figée (CLI complet) est dominé par la préparation sur Paris entier (lecture, routage de Paris, découpe à la bordure), pas par la simulation des 580 arêtes ; la simulation d'une graine est séquentielle, seul le routage utilise les fils.
Prédiction : d'après S2 (`docs/PERF.md`, demande sans couches) : par graine, simulation 0,5 à 1,5 s pour 6-20 h + 1 h, préparation 3 à 8 s à 20 fils et 20 à 40 s à 1 fil ; rapport préparation / simulation > 5. Si la simulation dépasse la moitié du temps d'une évaluation, l'hypothèse est fausse.
Configuration : HORS GO v2, aucune entrée gelée (`.usine/nuit_gelees.txt`). Binaire du worktree `e63a1e01…2e3c` (HEAD `3069f2b`) ; réseau `network_paris_v12c_v2` (parent) ; nœuds, base et portes reconstruits depuis `data/raw/` (`pipeline.network`) ; carrefours reconstruits (`pipeline.intersections`), secteur reconstruit (`bordure.aretes_secteur`, 580 arêtes), `params_p4n2.json` (`pipeline.params_json`), bordure `bordure_magenta_v2`, plans `feux_secteur_refA_v2`, demi-tours `uturns_osm` ; demande avec couches neuve `demand/provisional_couches_p4n2_s20261229.parquet` (graine 20261229, capteurs v3 ; 1 380 290 trajets par jour). SHA de chaque fichier : `data/processed/p4n2/manifeste.json` du worktree et `docs/reports/P4N2_perf_secteur_v1.md`. Fenêtre 6-20 h + 1 h de vidange, routage à vide (commande S2/S7), demande figée.
Mesures : M1 fils d'un run (1 graine, `RAYON_NUM_THREADS` 1, 2, 4, 8, 12, 16, 20, 2 répétitions) ; M2 débit d'un processus à N graines et N fils (N = 1, 2, 4, 8, 12, 16, 20) ; M3 débit de N processus simultanés à 1 fil (N limité par la mémoire : N × RSS ≤ 16 Go) ; M4 une fois, routage par affectation statique `--static-assign` (BPR 0,15 / 4, valeurs proposées non signées), 1 graine, 20 fils, pour le coût de préparation seul. Temps de mur, CPU (`/usr/bin/time -v`), RSS max, charge machine avant chaque run. Témoin : Parquet identique à 1 et 20 fils.
Référence gelée : PERF.md S2 v2 / 2.1 (580 arêtes, 6-20 h + 1 h, 0,19-0,20 s par heure simulée à 20 fils), autre demande : ordre de grandeur seulement.
Un seul changement : demande avec couches (et entrées reconstruites) ; aucun changement du moteur.
Règle de décision : aucune décision de recherche ; sortie = projection h-cœur et heures de mur de l'AG niveau 1 (50 × 100 × 9 = 45 000 évaluations) dans `docs/INFRA.md`, deux bornes (CLI complet par évaluation ; simulation seule, routes et bordure précalculées). Aucun chiffre de trafic n'est lu ni interprété (demande provisoire), aucune métrique de calage.
Coût maximal : 60 min de mur au total, 20 cœurs ; chaque run tué à 15 min (`timeout 900`) ; un run à la fois (M3 : un lot à la fois).
Accord PM : ADR-011 (run de nuit du 29 déc., étape 2)
Résultat : 86 runs, tous `rc=0`, le 30 déc. de 07:18 à 07:36 UTC, 3,87 h de CPU, 0 coincé.
- Évaluation (1 graine) : simulation 0,60 s quel que soit le nombre de fils ; préparation 26,4 s à 1 fil et 2,5 s à 20 fils ; mur 27,3 s et 3,4 s.
- Débit à 20 cœurs : 0,431 évaluation/s (un processus, 20 graines) et 0,316 (20 processus).
- Affectation statique : 420 s à 20 fils.
- Parquet identique de 1 à 20 fils.
- Prédictions : simulation et préparation à 1 fil tenues ; préparation à 20 fils plus rapide que la fourchette (2,5 s contre 3-8 s) ; rapport > 5 tenu en CPU, manqué en mur à 16-20 fils (4,8 ; 4,2). Hypothèse tenue : la simulation fait 17 % du mur.
- Projection de l'AG niveau 1 (45 000 évaluations) : CLI complet 29,0 h de mur et 580 h-cœur ; simulation seule avec itinéraires précalculés 0,38-0,68 h et 7,5-13,5 h-cœur (`docs/INFRA.md`).
- Rapport `docs/reports/P4N2_perf_secteur_v1.md`. Aucun chiffre de trafic interprété.

### EXP-023 — P4-nuit-3 : squelette de l'AG niveau 1, test de vérité de Webster et fumée du secteur (30 déc.)
Fiche et tolérances écrites et commitées AVANT tout run de l'AG (ADR-011, étape 3). Aucune tolérance ne sera assouplie après le run ; un échec est livré tel quel avec diagnostic.
Hypothèse : l'AG (variables par carrefour : cycle, partage du vert, décalage ; contraintes cycle [cycle_min_s, cycle_max_s] = [50, 90] s, jaune 3 s, vert minimal, plancher piéton, intervert fixe) trouve, sur deux carrefours isolés indépendants à demande de Poisson constante, le minimum de retard du moteur, et ce minimum est au cycle de Webster C0 = (1,5 L + 5) / (1 − Y).
Prédiction : pour chaque carrefour, cycle de l'AG à ± 10 % de C0 ; part de vert effectif de la phase 0 à ± 0,05 de y0 / Y = 0,55 ; retard de l'AG au plus 1 % au-dessus du minimum du balayage exhaustif.
Configuration (test de vérité, partie A) : réseau du test `t2` de `engine/core/tests/truth.rs` (branches de 1 000 m, 1 voie, 50 km/h), dupliqué en deux carrefours disjoints dans un même réseau ; paramètres `engine/core/tests/data/params_v1.json` (jaune 3 s, rouge intégral 2 s, temps perdu 5 s par phase, donc L = 10 s, vert minimal 7 s, saturation 1 800 véh/h/voie) ; carrefour 1 : Y = 0,65 (C0 = 57,14 s), carrefour 2 : Y = 0,75 (C0 = 80,00 s) ; y = (0,55 Y ; 0,45 Y) ; arrivées de Poisson sur 0-4 200 s, retard mesuré sur les départs ≥ 600 s, vidange jusqu'à 4 h ; 30 graines communes à tous les candidats (nombres aléatoires communs). Aucune largeur de traversée : pas de plancher piéton (contrainte testée à part, tests unitaires). AG : population 50, 100 générations, élitisme 10 % (5), tournoi de 3, croisement par carrefour (uniforme, p = 0,5), mutation gaussienne bornée, population initiale tirée au hasard (aucun individu de Webster), graine de l'AG 1. Balayage exhaustif du moteur par carrefour : cycle 50 à 90 s par pas de 1 s × part de vert effectif de la phase 0 de 0,30 à 0,80 par pas de 0,01, décalage 0, mêmes 30 graines.
Configuration (fumée, partie B) : **NON INTERPRÉTABLE (demande provisoire)**. Entrées de `docs/reports/P4N2_perf_secteur_v1.md` (aucune entrée gelée), 7-10 h + 1 h de vidange, graines 1, 2, 3, itinéraires et bordure calculés une fois par graine avec les plans de référence puis figés pendant l'AG ; population 20, 5 générations. Un seul run.
Référence gelée : partie A : formule de Webster (1958) et balayage du moteur ; partie B : aucune (fumée).
Un seul changement : nouveau module d'AG (`twin_core::ga`) et pilote ; moteur de simulation inchangé.
Règle de décision (partie A), pour CHACUN des deux carrefours, toutes requises :
- W1 (l'AG trouve le minimum du moteur) : retard de l'AG ≤ 1,01 × minimum du balayage ;
- W2 (cycle de Webster) : |C_AG − C0| ≤ 0,10 × C0 ;
- W3 (partage de Webster) : |part de vert effectif de la phase 0 − 0,55| ≤ 0,05 ;
- D (déterminisme) : journal de l'AG identique octet pour octet à 1 fil et à plusieurs fils.
Diagnostic sans verdict : cycle et part du minimum du balayage, rapport retard(C0, verts de Webster) / minimum du balayage. Si W2 échoue avec W1 tenu, l'écart est attribué au moteur ou à la formule, pas à l'AG.
Partie B : aucune règle de décision ; seuls comptent l'exécution, la conformité des plans (contraintes vérifiées sur chaque individu) et le temps.
Coût maximal : partie A ≤ 15 min de mur à 20 fils ; partie B ≤ 15 min de mur (arrêt à 900 s) ; un run à la fois.
Accord PM : ADR-011 (run de nuit du 29 déc., étape 3)
Résultat : partie A TENUE (W1, W2, W3, D). Y = 0,65 : C_AG 55,55 s contre C0 57,14 s, part 0,546, W1 0,9944. Y = 0,75 : C_AG 78,01 s contre C0 80,00 s, part 0,551, W1 0,9948. Le journal est identique à 1 et 20 fils (`33833125…a5d6`). Mur : 23,6 s à 20 fils. Diagnostics : courbe plate, bande à 2 % du minimum étendue sur 50-65 s et 76-90 s, non continue (57 s : 1,024). Hors échantillon (graines 31-60), l'AG est indiscernable de Webster mais fait moins bien que le minimum du balayage à Y = 0,65 (+0,58 s [0,20 ; 0,96]). Validation : P4N3_validation_v1 (signé avec réserves). Partie B : `rc=0`, 6,6 s, 110 évaluations conformes, non interprétable. Rapport `docs/reports/P4N3_ag_squelette_v1.md`.
Rejeu du 1er janv. 2027, partie A seule, avec le moteur corrigé (MOTEUR-R1, HEAD f7b8a55, `ga webster --params engine/core/tests/data/params_v1.json --ga-seed 1`). Critères et tolérances inchangés ; sortie en scratchpad. Résultat : **TENUE (W1, W2, W3, D)**.
- Y = 0,65 : C_AG 55,55 s, part 0,546, retard 19,311 s ; W1 0,9944, W2 0,0279, W3 0,0039. Minimum du balayage 19,420 s à 60 s ; Webster(C0) 19,726 s (19,701 avant).
- Y = 0,75 : C_AG 78,01 s, part 0,551, retard 28,177 s ; W1 0,9929 (0,9948 avant), W2 0,0249, W3 0,0012. Minimum du balayage 28,380 s à **90 s** (28,324 s à 85 s avant : creux du défaut) ; Webster(C0) 28,676 s.
- D : journal `33833125…a5d6`, identique à 1 et 20 fils et **identique à celui du 30 déc.** ; `meilleur_plan_1.parquet` (`f402e5c5…`), balayage et verdict identiques à 1 et 20 fils.
- **Plan et fitness identiques à ceux du 30 déc.** : fitness du meilleur individu 1 824 016,91 véh·s. L'AG n'avait pas exploité de minimum factice ; seul le balayage (référence de W1) change à Y = 0,75.
- Mur : 23,8 s à 20 fils, 4 min 57 s à 1 fil.

### EXP-024 — P4-nuit-4 : blocage de Paris en dynamique (portes de l'est), essai contrôlé et correctif proposé (30 déc.)
Fiche et règles de décision écrites et commitées AVANT tout run (ADR-011, étape 4). Correctif PROPOSÉ, non fusionné (décision 5 : correction officielle après le 19 janv.).
Hypothèse : (H-dem, cause primaire de S5) le blocage naît de la demande des portes du bois de Vincennes (P03, P14, P32, P36, P37), infaisable pour l'offre en aval ; (H-prio, mécanisme de rang 2 de S5) le modèle de nœud sans priorité, où les entrées d'origine prennent la place libérée avant les têtes amont et où l'ordre de service des branches est tiré au hasard, entretient les anneaux pleins.
Prédiction : H-dem : retirer les trajets des portes du bois (origine ou destination, environ 12 %) supprime presque tout le blocage, retirer le même nombre de trajets au hasard non. H-prio : `--origin-yield` et `--merge-priority` (seuls ou ensemble) retardent le premier anneau et réduisent les coincés ; effet plus net sans les portes du bois (anneau de Bercy, porte d'Italie).
Configuration : HORS GO v2, aucune entrée gelée (`.usine/nuit_gelees.txt`). Binaire du worktree (HEAD `66cf1c3`, options désactivées par défaut) ; témoin bit à bit : binaire de `0136c2d` compilé dans `engine/target/p4n4_ref/`. Réseau `network_paris_v12c_v2` (parent), nœuds `p4n2_base`, carrefours `p4n2/intersections_v12c` (tous `reconstructed`, sans `--signal-plans`, comme S5), demi-tours `uturns_osm`, `params_p4n2.json`. Demande NON gelée `demand/provisional_couches_p4n2_s20261229.parquet` (`58d30b91…`) et deux dérivées de diagnostic hors dépôt (scratchpad, SHA dans le rapport) : `sans_bois` (trajets dont la zone d'origine ou de destination est P03, P14, P32, P36 ou P37) et `alea_meme_n` (même nombre de trajets retirés au hasard, graine 1). Paris entier, routage à vide (pas de `--assign`), départs 6-10 h, vidange 0,5 h, `--ring-log`, `--summary`, 20 fils, `timeout 900`.
Runs : R0 témoin `0136c2d`, base ; R1 base ; R2 `--origin-yield` ; R3 `--merge-priority` ; R4 les deux ; R5 `sans_bois` ; R6 `alea_meme_n` ; R7 `sans_bois` + les deux. Puis graines 2 et 3 pour R1, R4, R5, R7 (et R2/R3 seulement si leur graine 1 passe la règle H-prio).
Mesures (fin de l'heure 9) : injectés, arrivés, en cours, coincés cumulés, heure du premier anneau, plus grand anneau ; conservation par heure.
Référence gelée : R1 (base, même binaire) ; S5 pour l'ordre de grandeur seulement (autre demande, autre réseau).
Un seul changement par run : l'option de nœud ou le filtre de demande.
Règles de décision (toutes avec graines 1, 2, 3 ; même sens sur les 3 graines) :
- B (bit à bit) : Parquet de R0 = Parquet de R1. Sinon le correctif n'est pas « désactivé par défaut » et rien d'autre n'est conclu.
- H-dem démontrée si coincés(R5) ≤ 0,10 × coincés(R1) ET coincés(R6) ≥ 0,50 × coincés(R1). Sinon « non démontrée » sur cette demande.
- H-prio démontrée pour une option si, sur la base OU sur `sans_bois`, coincés(option) ≤ 0,50 × coincés(sans option) OU premier anneau retardé d'au moins 30 min (ou supprimé). Sinon « non démontrée ».
- Correctif recommandable seulement si H-prio démontrée ET tests 1 à 5 verts avec l'option active ET arrivés(option) ≥ arrivés(sans option) − 1 %.
Coût maximal : environ 15 runs de 2 à 5 min, au total ≤ 90 min de mur ; un run à la fois ; chaque run tué à 15 min.
Avenant (30 déc. 08:33 UTC, après les runs de graine 1, avant les graines 2 et 3 ; aucune règle de décision changée) : la règle H-dem porte aussi sur R6 aux graines 2 et 3 (oubli de la liste des runs) ; deux runs de diagnostic sans verdict, graine 1 : R8 `sans_bois` + `--origin-yield`, R9 `sans_bois` + `--merge-priority`, pour séparer les deux options sur `sans_bois` (R7 y est pire que R5).
Accord PM : ADR-011 (run de nuit du 29 déc., étape 4)
Résultat : 23 runs, tous `rc=0`, le 30 déc. de 08:26 à 08:37 UTC, environ 10 min de mur. B tenu : Parquet R0 = R1 = `85d068b6…0e64` ; secteur sans option `335cea80…` identique. H-dem NON DÉMONTRÉE au seuil (coincés R5/R1 = 0,126 / 0,135 / 0,152 > 0,10 ; témoin R6/R1 = 0,86 / 0,82 / 0,90 tenu ; −85 à −87 % de coincés, environ +55 000 arrivées à volume égal) ; reste un foyer secondaire (Malesherbes, porte d'Italie, 9 h 23-9 h 25). H-prio NON DÉMONTRÉE : `origin_yield` sans effet (R2 +7 %, R8 −12 %) ; `merge_priority` retarde l'anneau de 11-25 min sur la base mais multiplie les coincés par 4,4-5,4 sur `sans_bois` (anneau porte de La Chapelle vers 8 h 23) et supprime l'aléa du moteur (graines identiques). Correctif non recommandable ; options laissées désactivées par défaut. Rapport `docs/reports/P4N4_blocage_v1.md`.

EXP-025 — GO v2 gelé (31 déc. 2026, ADR-012 p.4, protocole S6_protocole_go_v2_v2, binaire `9ed25b26…`, demande `c52027fd…`, 10 graines, 6 h + 14 h + 1 h) : **NO-GO** ; pire heure de pointe 19 h −37,7 % (seuil < 10 %), GEH < 5 20,0 % (seuil ≥ 55 %) ; bordure § 4bis 11/11 OK ; V-R2 CONFORME ; 5 min 24 s de mur, 4,5 Go, 20 fils ; variante avec Rivoli (sensibilité, sans verdict) −37,0 % / 20,3 %, 5 min 25 s ; rapport `docs/reports/GO_provisoire_v2.md`.
EXP-026 — MOTEUR-R1, non-régression après le correctif du crédit au rouge (1er janv. 2027, V3_moteur_validation_v2 § 5 point 2, ADR-013 p.9 ; run court, < 15 min) : S2_go rejoué à HEAD 8baa64e, binaire `aad6d7d8…1f32`, `provisional_v3` (`c1755d40…`), `uturns_osm`, 10 graines. Empreinte de référence **changée** : nouvelle `03a75630…e499d` à 1 et à 20 fils, au lieu de l'ancienne `05b577f2…a034` (binaire d'avant `ae5ff9b3…`). 10 bilans de bordure identiques, 10 881 352 sorties, 0 coincé. Identités E1, E2 (plafond 10⁹) et E3 : même nouvelle empreinte. Mur : 23,5 s à 20 fils, 4 min 31 s à 1 fil. Effet sur les chiffres du GO v1 : à mesurer par `calib_report` (coordinateur). Détail dans `docs/PERF.md`.

EXP-027 — Protocole v3, § 10.1 pt 3 : bordure a priori, incidence, audit des feux, ū (2 janv. 2027 ; run court, < 15 min) : binaire `d9aafad7…cd39` (après la correction de l'audit, 153d0ec), demande `c52027fd…`, 10 graines. Fichiers a priori identiques octet à octet à S6_bordure_v2 ; incidence `04de9815…` ; audit avec refA `4f39531c…` (214 lignes sur les 92 nœuds du plan) ; ū = 0,968458566319 (outil `ubar_v3`, uvp du commit 659e0de). Mur 5 min 32 s, 1,79 h-cœur. Rapport : `docs/reports/S11_apriori_v3_v1.md`. Non relu par le validator (relecture avec l'offre).
