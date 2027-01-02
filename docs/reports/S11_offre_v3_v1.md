# S11 : offre v3, § 10.1 pts 4 et 5 (A0 à A4, puis B), v1

2 janv. 2027, calibration-scientist. Ce rapport couvre le protocole v3 signé (S10_protocole_go_v3_v3, § 3, § 4, § 8), l'ajout daté du 2 janv. et la décision du DEC-log du 2 janv. sur la relance.

Ce qui a été lu et fait :
- population par défaut : calage seul, sans bordure ;
- lecture des observations par `splits_guard` seulement : 62 jours de calage, 489 séries, 486 413 heures lues ; empreinte de `splits.json` `0f93cc6a2cddf444037484b755c05cc31e393601b14d2f37ebb648625d0cc8b4` ;
- aucune station ni aucun jour tenus, aucune variante, aucune sensibilité, pas de C, aucun run du moteur, aucun code modifié, rien de commité.

Tous les chiffres sont ceux des fichiers de sortie, rapportés tels quels et calculés ici. Une seule exception, l'étiquette de descente sur la topologie de Paris (§ 5) : calculée ici, avec les fonctions du module, sans observation.

## 1. Commandes (depuis `pipeline/`, HEAD 21add88 ; code : `offre_v3.py` d8544d9, `sorties_v3.py` 6aded62, `splits_guard.py` 4210b05, `feux_reference.py` 70ffb62)
- A : `uv run python -m pipeline.offre_v3 --audit /home/pm/projets/paris-twin/results/sim/V3_apriori/signals_audit_refA.csv --ubar 0.968458566319 --ubar-source /home/pm/projets/paris-twin/data/processed/offre_v3_ubar.json --voies-gen /home/pm/projets/paris-twin/data/processed/voies_generales_v2.parquet`. Lancée sans `--d-coupe` : D est actif, l'état de D se décide au 10 janv. Lancée aussi sans `--avec-bordure` ni `--force`.
- B : `uv run python -m pipeline.sorties_v3`. Il prend la population inscrite par A (`population` = ["calage"]).

## 2. Exécution interrompue et relance
- Exécution 1 : même commande, chemins relatifs (`../results/...`, `../data/processed/...`). Elle a échoué après le calcul, à l'écriture des empreintes : `offre_v3.py, line 976, in main: str(p.relative_to(ROOT))` → `ValueError: '../data/processed/voies_generales_v2.parquet' is not in the subpath of '/home/pm/projets/paris-twin'`. 56,72 s de mur, 60,43 s CPU.
- Les 4 Parquet écrits avant l'erreur ont été déplacés sans être lus dans `data/processed/offre_v3_run1_interrompu/`, empreintes inchangées. Décision : DEC-log, 2 janv.
- Exécution 2 : chemins absolus, sans `--force`, sortie 0. 56,53 s de mur, 60,12 s CPU.

| Fichier | Exécution 1 (interrompue) | Exécution 2 |
|---|---|---|
| `offre_v3_series.parquet` | `67feed9835f85462ace8434993ffd6205daec5e325b0dac6bce0afbe5c8f76a3` | identique |
| `offre_v3_aretes.parquet` | `516c496635f76234cbec79640fbef689430ccd638cb988407a1c37f6f7104a23` | identique |
| `surcharges_v3.parquet` | `ed2e2b8b933c7cebfaad1a2f57893ec7783ed48a839822f4ef0181a5403e78a3` | identique |
| `boucles_v3.parquet` | `69c2925bf6bcd84e62a314b232f4c888891f276cfc640b804ad0fc8309aa2322` | identique |

Les 4 empreintes étaient identiques avant l'ouverture du moindre fichier : la relance vaut (condition du DEC-log).

## 3. SHA-256
Entrées :
- `network_paris_v12c_v3.parquet` `d09e763889e82f15e17561d7feae7508b6f0a34a4421507750a8af8c91bf1074`
- `secteur_magenta_simule_v1.parquet` `aaf8fc4fb8a842e813511e7a3b8707d7073a60952fc87372cf50a191331f004b`
- `secteur_magenta_score_v1.parquet` `5114b637fc3e713a91668e57526621b9edfe70417e78565e27f9f3b82badc7ae`
- `sensor_edges_v4.parquet` `bc005847f8949920a2e7991091dd31f6aa4087be95176a81049b8642f0b534a6`
- `counts.parquet` `aa9fa3996e103d9d0d0a653d1fff90a89c007e858484e05c5aa8d76b423bfc5d`
- `doublons_k3_paires_v4.parquet` `617358add179d2f7aaa97a14806a29b2ee7440067368e6ee45592ad9badc9609`
- `params.json` `4231960df745b5c2de345db231a76fd3e3f3947ee5ce7f13cdb066bda24b937b`
- `voies_generales_v2.parquet` `07a2ad4d0f964737d574f440c9596f8125cfabad52d9246f772176bf266f8176`
- audit `signals_audit_refA.csv` `4f39531c7d692aeca4a54a447f28e66021c92d1aaf49ff6068dba0eaada6a06e`
- `offre_v3_ubar.json` `f335a6bb10e60196a0272dec927978f75fc3a30efedaad84630e4a69f1474349`, ū = 0,968458566319 (S11_apriori_v3_v1)

Sorties :
- les 4 Parquet de A : table du § 2 ;
- `offre_v3_classes.json` `6d72738ee110bdb1e687dcf71b9313170580e8684841cc776990c5ea396e4e3b` ;
- `sorties_v3.parquet` `37057e34d405a5b781311eb9bc89245ee3653d2089c43e7308b47fd0a738b653` ;
- `sorties_v3_stats.json` `803252eea72151e78af002ee1b1ae801a0fcf46bfc94673fd65e6332b7fb7c76`.

## 4. A1 : séries (§ 3.1), calage seul

Statut des 489 séries :

| Groupe | Saturantes | Censurées | Non estimables | Total |
|---|---|---|---|---|
| G1 | 75 | 116 | 78 | 269 |
| G2 | 49 | 86 | 29 | 164 |
| G3 | 7 | 31 | 18 | 56 |
| Total | 131 | 233 | 125 | 489 (364 estimables) |

- Occupation suspecte (NF_nuit ≥ 5 %) : 16 séries, toutes censurées. Elles figurent dans le tableau ci-dessous avec leur NF_nuit ; sont dans le secteur 1547 (0,1152) et 1548 (0,2717).

| Séries suspectes et NF_nuit | | | | | | | |
|---|---|---|---|---|---|---|---|
| 238 : 0,0870 | 417 : 0,0875 | 462 : 0,2304 | 714 : 0,6402 | 835 : 0,0697 | 1547 : 0,1152 | 1548 : 0,2717 | 1648 : 1,0000 |
| 1906 : 0,0694 | 4213 : 0,2933 | 4433 : 0,3306 | 4633 : 0,0766 | 4735 : 0,0669 | 4915 : 0,1435 | 4927 : 0,1844 | 4960 : 0,0598 |

- Bootstrap : 30 séries estimables ont au moins un tirage non estimable (colonne `boot_non_estimables`).
- k_crit,s hors de 10-25 % : 187 séries estimables sur 364, dont 89 dans la population de A3.
- Séries du secteur : 28, dont 11 saturantes, 11 censurées et 6 non estimables (550, 1306, 1325, 1554, 6207, 6743). Les 28 chaînes sont contiguës.

| Série | Groupe | Voies | n h | Statut | c_s (IC 95 %) | k_crit % (IC) | n_cong / jours | NF_nuit | ρ_s | τ_s (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| 524 | G2 | 2 | 585 | censurée | 1404,0 (1284,7-1424,0) | 15 (11-15) | 3 / 2 | 0 | 0,4715 | 0,6054 |
| 525 | G2 | 2 | 1422 | saturante | 1183,4 (1170,0-1314,0) | 17 (13-25) | 313 / 54 | 0 | 0,7825 | 0,6872 |
| 527 | G1 | 2 | 1424 | censurée | 1085,0 (1031,0-1192,8) | 21 (15-21) | 4 / 3 | 0 | 0,7300 | 0,7505 |
| 529 | G2 | 3 | 1451 | saturante | 584,2 (554,7-638,0) | 9 (9-15) | 232 / 47 | 0 | 0,4451 | 1,7949 |
| 556 | G2 | 2 | 1163 | saturante | 1019,2 (879,2-1047,0) | 53 (13-61) | 138 / 10 | 0,0308 | 0,5622 | 1,2221 |
| 559 | G2 | 1 | 1477 | saturante | 543,0 (536,0-599,7) | 19 (13-25) | 43 / 22 | 0 | 0,5580 | 0,7699 |
| 1248 | G2 | 2 | 1457 | censurée | 763,0 (728,9-778,0) | 13 (11-13) | 7 / 5 | 0 | 0,6055 | 0,9857 |
| 1299 | G3 | 1 | 1449 | censurée | 234,25 (187,1-270,3) | 11 (5-17) | 6 / 2 | 0 | 1,0822 | 1,2390 |
| 1309 | G3 | 2 | 1478 | saturante | 480,8 (457,1-508,0) | 5 (3-23) | 76 / 35 | 0 | 0,6957 | 0,8233 |
| 1322 | G3 | 1 | 1194 | censurée | 487,2 (475,5-569,0) | 19 (7-43) | 25 / 13 | 0 | 0,7328 | 0,7113 |
| 1324 | G3 | 2 | 708 | saturante | 431,0 (426,1-481,0) | 3 (3-13) | 41 / 20 | 0 | 0,7309 | 0,4993 |
| 1334 | G1 | 1 | 1456 | censurée | 456,3 (438,9-479,0) | 33 (25-33) | 3 / 2 | 0 | 0,6750 | 0,8620 |
| 1341 | G1 | 1 | 788 | censurée | 291,4 (265,2-310,0) | 9 (7-9) | 5 / 2 | 0 | 0,7001 | 1,0645 |
| 1345 | G2 | 1 | 1404 | censurée | 321,3 (284,1-335,0) | 7 (5-7) | 1 / 1 | 0 | 0,7470 | 0,6111 |
| 1526 | G2 | 2 | 597 | saturante | 686,0 (633,4-752,2) | 13 (5-13) | 38 / 14 | 0 | 0,5904 | 0,6009 |
| 1547 | G2 | 2 | 1448 | censurée (suspecte) | 748,45 (739,2-849,0) | 15 (11-51) | 248 / 46 | 0,1152 | 0,7028 | aucune |
| 1548 | G1 | 4 | 1090 | censurée (suspecte) | 954,25 (909,0-1028,6) | 13 (11-35) | 728 / 46 | 0,2717 | 0,7294 | aucune |
| 1558 | G1 | 3 | 1214 | saturante | 960,8 (922,2-999,6) | 27 (21-33) | 292 / 50 | 0,0199 | 0,7114 | 1,2096 |
| 4947 | G3 | 1 | 1149 | saturante | 702,2 (669,8-789,5) | 7 (3-11) | 135 / 35 | 0,0417 | 0,4059 | 0,4140 |
| 4980 | G3 | 2 | 1370 | saturante | 359,35 (332,1-401,0) | 47 (27-50,05) | 231 / 42 | 0 | 0,4814 | 1,3331 |
| 5024 | G2 | 2 | 1402 | censurée | 353,4 (344,2-357,5) | 7 (5-7) | 12 / 10 | 0 | 0,8404 | 1,0408 |
| 6208 | G1 | 2 | 1469 | saturante | 558,2 (551,0-584,2) | 9 (5-21) | 357 / 60 | 0 | 0,7793 | 0,6682 |

Les 6 séries non estimables du secteur ont n h = 0 (550, 1554, 6207, 6743), 141 (1306) et 22 (1325). Le détail des 489 séries est dans `offre_v3_series.parquet`.

## 5. A2 : arêtes de contrôle (§ 3.2)
- Cas de descente (22 séries estimables du secteur) : feu dans la chaîne 12 ; feu atteint par descente 2 (1334, 6208) ; repli par bifurcation 4 ; repli par convergence 4 ; repli par longueur 0 ; « repli_sans_successeur » 0.
- Deux étiquettes, topologie du secteur simulé (celle du module) et topologie de Paris entier (calculée ici, mêmes nœuds à feux) :
  - pour les 22 séries estimables, elles sont identiques ;
  - sur les 28 séries, E*(s) est identique entre les deux topologies (28 sur 28) ;
  - seule étiquette qui change : 550, non estimable, « repli_sans_successeur » dans le secteur, « repli_convergence » dans Paris ;
  - 4980 : « feu_dans_chaine » dans les deux topologies (avec l'audit refA).
- Arêtes portées par une série : 32 ; arêtes de la règle de classe : 548. Aucune arête n'est réclamée par deux séries (`n_series_candidates` = 1 partout).
- φ_e : aucune arête plafonnée (φ_brut ≤ 1 partout), donc aucun écart de plafond à lister. 120 arêtes sur 580 ont φ < 0,44. φ des 580 arêtes : minimum 0,1048, maximum 0,4856.

| Source | Groupe final | Arêtes | dont à feux | φ min | φ médian | φ max |
|---|---|---|---|---|---|---|
| série saturante | G1 | 3 | 3 | 0,2386 | 0,3614 | 0,4034 |
| série saturante | G2+G3 | 15 | 9 | 0,1048 | 0,1845 | 0,4658 |
| série censurée | G1 | 5 | 4 | 0,4420 | 0,4420 | 0,4420 |
| série censurée | G2+G3 | 7 | 6 | 0,4772 | 0,4772 | 0,4856 |
| série suspecte | G1 / G2+G3 | 1 / 1 | 1 / 1 | 0,4420 / 0,4772 | | |
| classe | G1 | 97 | 37 | 0,4420 | 0,4420 | 0,4420 |
| classe | G2+G3 | 451 | 127 | 0,4772 | 0,4772 | 0,4772 |

- Les φ_e, γ_e et capacités par arête sont dans `offre_v3_aretes.parquet` (colonnes `gamma`, `c_s`, `phi_brut`, `phi`, `capacite_vph`).
- Le fichier de surcharges a 580 lignes : `lanes` = `voies_gen`, et `capacity_factor` = φ (D actif). 59 arêtes du secteur ont `voies_gen` différent des `lanes` du réseau.

## 6. A3 : Kaplan-Meier par groupe (§ 3.3)
- Effectifs au calcul (population : estimables, homogènes, ≤ 30 km/h, non suspectes ; 186 séries) : G1 68 séries (32 événements) ; G2 93 (38) ; G3 25 (7).
- Fusion par la règle : G3 (25 < 30, 7 < 10) est fusionné avec G2. Groupes finaux : G1 et G2+G3.

| Groupe | n | Événements | Part censurée | ĉ_g (véh/h/voie) | IC 95 % | Tirages sans médiane | Médiane des saturantes | γ̄_g | φ_g | Alerte 0,44 | Variante écrêtée 0,44 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| G1 | 68 | 32 | 0,5294 | 593,3 | 508,6-670,4 | 0 / 2 000 | 470,9 | 0,7222 | 0,441990 | oui | 0,444444 |
| G2+G3 | 118 | 45 | 0,6186 | 640,6 | 575,0-702,2 | 1 / 2 000 | 396,8 | 0,7222 | 0,477227 | non | 0,477227 |

- Capacité de classe identifiée dans les deux groupes. Médiane des k_crit : G1 15 %, G2+G3 13 %, sans alerte k_crit.
- Repère publié sans effet et non comparable directement : 395 et 357 (Natterer et al. 2024, § 4, tableau 4).
- Variante normalisée par le γ de chaque série (S10-R2) : sensibilité, non calculée (hors mandat).

## 7. A4 : τ et occupation critique (§ 3.4)
- τ n'a pas de fusion : les trois groupes ont ≥ 10 séries.
- Séries de la population sans τ_s (moins de 200 heures fluides) : 319, 1949 et 5550 (G1), 1163 et 5690 (G2).

| Groupe | n (τ_s) | τ_g (s) | v_b (km/h) | Alerte v_b | ĉ_g × τ_g ÷ 3 600 |
|---|---|---|---|---|---|
| G1 | 65 | 0,713084 | 27,77 | non | 0,1175 |
| G2 | 91 | 0,687186 | 28,81 | non | 0,1223 (ĉ de G2+G3) |
| G3 | 25 | 0,801797 | 24,69 | non | 0,1427 (ĉ de G2+G3) |

- IC de τ_g : le module ne le produit pas (le § 3.4 n'en prescrit pas). Non calculé ici, pour ne pas faire une seconde estimation.
- Boucles virtuelles : 28 séries du secteur, 78 lignes. Position au milieu de la chaîne, plus 20, 40 et 80 m (`boucles_v3.parquet`).

## 8. B : plafond des sorties (§ 4)
- 38 sorties, heures 6 à 20, 570 lignes. Une sortie observée : 21185 (série 4980, 1 candidate), 15 lignes. Les 555 autres lignes suivent la règle de classe.
- Repli de q̃ sur 21185 :

  | Niveau de q̃ | Heures | Nombre |
  |---|---|---|
  | heure | 8 à 20 | 13 |
  | tranche | 6 et 7 | 2 |
  | toutes heures | aucune | 0 |
  | p mis à 0 | aucune | 0 |

- Séries-heures imposées (p > 0 ; série 4980, arête 21185), p par heure :

  | 7 h | 8 h | 9 h | 10 h | 11 h | 12 h | 13 h | 14 h | 15 h | 16 h | 17 h | 18 h | 19 h | 20 h |
  |---|---|---|---|---|---|---|---|---|---|---|---|---|---|
  | 0,0345 | 0,5088 | 0,5789 | 0,6182 | 0,6731 | 0,7885 | 0,7636 | 0,7273 | 0,75 | 0,7931 | 0,7119 | 0,6034 | 0,3 | 0,2034 |

- Plafond de 21185 : C_e = 359,35 véh/h. Réduction par heure, de 6 à 20 h :

  | 6 h | 7 h | 8 h | 9 h | 10 h | 11 h | 12 h | 13 h | 14 h | 15 h | 16 h | 17 h | 18 h | 19 h | 20 h |
  |---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
  | 0 | 0,0151 | 0,2072 | 0,2728 | 0,3042 | 0,3191 | 0,3277 | 0,2696 | 0,2021 | 0,2627 | 0,2965 | 0,2800 | 0,2542 | 0,1723 | 0,1046 |

  13 alertes de réduction supérieure à 10 %, toutes sur 21185 (heures 8 à 20).
- Règle de classe :
  - effectifs (séries avec `k`, séries de ρ) : G1 68 et 22 ; G2 93 et 24 ; G3 25 et 2 ;
  - fusion par la règle : groupes finaux de B = G1 et G2+G3, les mêmes que ceux de A3 (τ n'est pas fusionné) ;
  - ρ_g : G1 0,754710 (22 séries) ; G2+G3 0,740663 (26 séries) ; aucun cas ρ_g > 1 ;
  - réduction maximale 0,0325, aucune alerte.

| π_{g,h} | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| G1 | 0,0182 | 0,0533 | 0,0879 | 0,0865 | 0,0853 | 0,0863 | 0,0856 | 0,0815 | 0,0872 | 0,0890 | 0,1324 | 0,1207 | 0,1060 | 0,0868 | 0,0415 |
| G2+G3 | 0,0053 | 0,0326 | 0,0920 | 0,1031 | 0,0918 | 0,0984 | 0,1071 | 0,0821 | 0,0824 | 0,0894 | 0,0959 | 0,0932 | 0,0864 | 0,0799 | 0,0352 |

## 9. Réserves à lire avec ces chiffres
- **4842** (V3P2-R1 : 3 voies → 1, devient homogène) : censurée, c_s 435,6, τ_s 0,5243, hors secteur. Elle entre dans la population de A3 : Kaplan-Meier de G2 fusionné, poids 1 sur 118, comme censure. Elle entre aussi dans τ_g de G2 (1 sur 91, médiane) et dans π de G2+G3 (1 sur 118, moyenne). Elle n'est pas dans ρ_g (censurée).
- **6596** (V3P2-R2 : voies de BD TOPO, contresens probablement compté ; 3 voies) : censurée, c_s 677,15, τ_s 1,0055, hors secteur. Elle entre dans Kaplan-Meier de G2+G3 par G3 (1 sur 118, censure), dans τ_g de G3 (1 sur 25) et dans π de G2+G3 (1 sur 118). Elle n'est pas dans ρ_g.
- **430** (V3P2-R2) : non estimable (0 heure), dans aucune population.
- **427** (V3P2-R3 : non homogène par un défaut du réseau de base) : non estimable (12 heures) et non homogène, dans aucune population.
- **P1-R1** : les 1 908 arêtes sans way gardent `lanes`. D'après la réserve, aucune n'est dans le secteur ni sur une série de calage. Non recompté ici.
- **V3P-R** :
  - « repli_sans_successeur » recompté avec l'audit refA, et publié avec les deux étiquettes (§ 5) ;
  - groupes finaux de B publiés à côté de ceux de A (§ 8) ;
  - `--ubar-source` est obligatoire et a été utilisé ;
  - autres points (extrait OSM du 9 oct. contre PBF du 17 nov. ; 108 arêtes à liste de voies de longueur différente ; 114 arêtes du secteur à plusieurs ways) : non traités ici.
- Protocole § 3.3 : l'effectif de G3 attendu avant A0 et exclusions était 29 ; il est de 25 au calcul, et G3 fusionne par la règle.

## 10. Temps
- A, exécution 1 (interrompue) : 56,72 s de mur, 60,43 s CPU, pic 0,54 Go.
- A, exécution 2 : 56,53 s de mur, 60,12 s CPU, pic 0,54 Go.
- B : 0,57 s de mur, 4,18 s CPU, pic 0,74 Go.
- Total : 0,035 h-cœur.

---
## Erratum et compléments du 2 janv. 2027 (project-manager, d'après `V3_offre_validation_v1.md` : SIGNÉ AVEC RÉSERVES, aucun bloquant)
- **Erratum (V3O-R2)** : « 120 arêtes sur 580 ont φ < 0,44 » est faux tel qu'écrit. Le code compare au seuil du protocole, 800 ÷ 1 800 = 0,444444 : 120 arêtes sont sous 0,444444, et 17 sous 0,44 (chiffres du validator). φ_g(G1) = 0,441990 est sous 0,444444 et au-dessus de 0,44 : l'alerte de G1 n'existe qu'avec la fraction. Le seuil 0,444444 date du code commité le 1er janv. (feccf63), avant les données ; la variante publiée est à 0,444444.
- **Heure de la décision de relance (V3O-R3)** : la ligne du DEC-log a été écrite à 10 h 29 UTC (sortie de commande de la session du project-manager), la relance s'est terminée à 10 h 30 min 28 s ; la ligne n'était pas commitée et le fichier a été réécrit à 10 h 35 par un autre agent. L'antériorité n'est donc pas prouvable sur disque ni dans git. La condition posée (4 empreintes identiques) est remplie et vérifiée par le validator.
- **Étanchéité (V3O-R4)** : ce rapport ne cite pas les empreintes de la preuve ×3 et ×1,5 sur données ; elles n'existent que comme tests synthétiques. La preuve sur données est la liste des séries et des jours lus, établie par le validator : 422 séries, 62 jours, tous de calage.
- **τ_g, v_b et occupation critique (V3O-R5)** : publiés sans intervalle de confiance.
- **Séries saturantes à faible k_crit (V3O-R1)** : 7 des 11 séries saturantes du secteur ont k_crit hors de 10-25 % (1324 : 3 ; 1309 : 5 ; 4947 : 7 ; 529 et 6208 : 9 ; 4980 : 47 ; 556 : 53). Sur 1324, 34 des 41 heures dites congestionnées sont sous 15 % d'occupation. Sur ces séries, la capacité calée est plausiblement limitée par la demande : φ_e descend à 0,105 (529), 0,116 (1324), 0,129 (1309), soit environ 195 à 240 véh/h par voie. Calcul conforme au protocole signé, non modifié ; à lire avec S10-R1 (bloquante pour la porte de 4.1) et à publier dans le rapport GO.

