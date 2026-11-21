# K3 : séries de comptage dupliquées (v1)

Script : `pipeline/pipeline/doublons.py` (test `tests/test_doublons.py`, 2 ok). Sortie : `data/processed/doublons_k3.parquet` (local), liste versionnée `docs/reports/K3_doublons_v1.csv`. Le partage calage/écart n'est lu que via `pipeline/splits_guard.py` (`calage_scope`), jamais le fichier lui-même, et rien n'y est modifié.

## Méthode
Empreinte SHA-256 exacte de la série (t, q) (heures usable, q non nul) sur les 62 jours de calage, pour toutes les stations ; groupe = empreintes identiques ; retenu s'il contient une station de calage (701 stations).

## Constats
- Parmi les stations de calage : **93 groupes, 117 stations redondantes** (72 groupes de 2, 18 de 3, 3 de 4), chiffre du validator retrouvé. Chaque groupe a un représentant `matched`.
- Les 117 paires sont identiques aussi sur les jours hors calage (recouvrement 100 %, aucune divergence) : vraies copies. Elles ne diffèrent que par quelques heures manquantes, d'où l'empreinte annuelle distincte de `matching.q_groups`, qui ne les a pas fusionnées.
- **Chevauchement calage / tenus à l'écart : OUI, 10 groupes.** Une station hors calage (observe=true, usable ; tenue à l'écart ou hors partage, `splits_guard` ne distingue pas) a la même série qu'une station de calage : son GEH n'est pas indépendant. iu_ac hors calage concernés : 1378, 807, 1395, 1359, 1916, 6013, 4818, 6425, 4990, 6633 (CSV, colonne `candidat_ecart`). 499 autres membres hors calage de groupes de calage sont déjà `observe=false` (doublons annuels écartés par `matching`) : sans effet.
- Séries courtes : 38 h minimum sur calage (groupes 279, 283), 3 groupes sous 300 h ; séries variables, coïncidence peu plausible.

## Règle (écrite au DEC-log)
1. Une seule série par groupe en calage : représentant = membre de calage au meilleur statut (matched < ambiguous < unmatched), puis plus petit iu_ac ; les autres membres de calage : `observe_calage=false`.
2. Un groupe qui contient une station de calage reste en calage : ses copies hors calage sont `observe_ecart=false` (10 stations exclues de l'évaluation tenue à l'écart).
Effet (stations de calage usable observe) : 701 -> 584 stations, 1 945 -> 1 637 arcs observés (-308).

## À faire / non vérifié
- Non appliqué : `sensor_edges.parquet` n'est pas modifié ; le calage doit lire `doublons_k3.parquet` (ou PM décide de réécrire `observe`). Le choix « le groupe reste en calage » est à confirmer par PM (10 chevauchements).
- Test arc par arc (arcs consécutifs de même sens, validator R1) non refait. Les 308 arcs des copies perdent leur observation propre.
