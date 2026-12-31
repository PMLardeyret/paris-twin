# Comparaison simulé vs observé (v2)

## Verdict GO / NO-GO du secteur (ADR-009, PROGRAMME 2.8)

**NO-GO**. Jours de calage seuls ; stations tenues et jumelles des tenues jamais lues ; 27 séries ; 10 graines ; IC 95 % de Student sur les graines (calculé ici). Définitions : `pipeline/go_secteur.py`.

| Critère (définition ADR-009) | Valeur | Seuil GO | GO | Cible CLAUDE.md | Atteint |
|---|---|---|---|---|---|
| Somme horaire, chaque heure de pointe, moyenne des jours de calage | pire heure 19 h : -37,7 % (± 0,1) | < 10 % | non | < 5 % | non |
| GEH < 5, (série, heure de pointe, jour de calage) | 20,0 % (± 0,1 pts ; 6762 unités) | ≥ 55 % | non | ≥ 70 % | non |

Robustesse (information) : somme stable ; GEH stable.

### Somme horaire par heure de pointe (verdict)

| Heure | Séries | Σ C (moy. jours) | Σ M (moy. graines) | Écart | IC 95 % | GEH somme | Jours (min-max) | Jours communs | Écart jours communs (info) |
|---|---|---|---|---|---|---|---|---|---|
| 8 h | 27 | 12598 | 8271 | -34,3 % | ± 0,1 | 42,4 | 1-62 | 0 | n/d |
| 9 h | 27 | 12783 | 8130 | -36,4 % | ± 0,1 | 45,5 | 1-61 | 0 | n/d |
| 17 h | 27 | 12568 | 8056 | -35,9 % | ± 0,1 | 44,4 | 1-62 | 0 | n/d |
| 18 h | 27 | 13070 | 8278 | -36,7 % | ± 0,1 | 46,4 | 1-61 | 0 | n/d |
| 19 h | 27 | 13186 | 8216 | -37,7 % | ± 0,1 | 48,0 | 1-62 | 0 | n/d |

Pointe agrégée (information, pas un critère : ADR-009 p.3) : -36,2 % (± 0,0).

GEH < 5 sur la moyenne des jours de calage (information, lecture britannique, sans verdict) : 18,6 % (135 série-heures).

### Lignes à part (sans verdict)

| Ligne | Séries | GEH < 5 (sous-ensemble) | GEH < 5 (reste) |
|---|---|---|---|
| séries à ≤ 3 arêtes d'une entrée observée | 524, 525, 556, 1324, 1325, 1341, 1558 | 16,5 % | 21,0 % |
| jumelles K3 d'une hors score | 550, 1341, 4980 | 34,3 % | 17,8 % |

### Séries notées (ADR-009 p.5, ADR-010 p.16)

Fichiers : secteur noté `data/processed/secteur_magenta_score_v1.parquet` sha256 `5114b637fc3e713a91668e57526621b9edfe70417e78565e27f9f3b82badc7ae`; arêtes simulées `data/processed/secteur_magenta_simule_v1.parquet` sha256 `aaf8fc4fb8a842e813511e7a3b8707d7073a60952fc87372cf50a191331f004b`; bordure `data/processed/bordure_magenta_v3.parquet` sha256 `42c163dd65eab30d76a00b79bb7be3ce957a7966dec090bbfdd6744decd547ea`; capteurs `data/processed/sensor_edges_v4.parquet` sha256 `bc005847f8949920a2e7991091dd31f6aa4087be95176a81049b8642f0b534a6`; paires K3 `data/processed/doublons_k3_paires_v4.parquet` sha256 `617358add179d2f7aaa97a14806a29b2ee7440067368e6ee45592ad9badc9609`; réseau `data/processed/network_paris_v12c_v3.parquet` sha256 `d09e763889e82f15e17561d7feae7508b6f0a34a4421507750a8af8c91bf1074`; run `results/sim/GO_v2/edges_hourly.parquet` sha256 `8156d69045c10ca97ef7513a6383e296d63cb850a3132be14cb6a44c7bef8629`; splits (lu par splits_guard) `data/splits.json` sha256 `0f93cc6a2cddf444037484b755c05cc31e393601b14d2f37ebb648625d0cc8b4`

Séries appariées sans observation aux heures de pointe des jours de calage, hors score : 6743.

| Série (iu_ac) | Arêtes notées | GEH < 5 | Σ jours-heures | M moy. | C moy. |
|---|---|---|---|---|---|
| 524 | 19475 | 0,0 % | 286 | 412 | 1015 |
| 525 | 19477, 19478, 19479 | 0,3 % | 297 | 360 | 932 |
| 527 | 21287 | 0,3 % | 298 | 384 | 848 |
| 529 | 15670 | 11,7 % | 303 | 192 | 376 |
| 550 | 8952, 21753 | 7,6 % | 302 | 498 | 798 |
| 556 | 9523, 11199 | 26,7 % | 243 | 342 | 427 |
| 559 | 18683, 18684, 18856, 18857 | 38,9 % | 308 | 317 | 415 |
| 1248 | 11820, 19669 | 0,0 % | 302 | 61 | 510 |
| 1299 | 5797, 5798 | 46,0 % | 303 | 78 | 135 |
| 1306 | 102 | 43,3 % | 30 | 285 | 414 |
| 1309 | 16620, 16621 | 65,1 % | 308 | 471 | 386 |
| 1322 | 10529, 21540 | 32,2 % | 298 | 226 | 349 |
| 1324 | 21531, 21533, 21535, 21537, 21539 | 0,0 % | 149 | 145 | 387 |
| 1325 | 21530, 21532, 21534, 21536, 21538 | 4,0 % | 5 | 201 | 335 |
| 1334 | 251, 254, 256 | 0,0 % | 300 | 950 | 357 |
| 1341 | 14215, 18243 | 52,2 % | 287 | 225 | 147 |
| 1345 | 20404, 22326 | 43,3 % | 291 | 131 | 192 |
| 1526 | 18858, 22483, 22484, 22485 | 61,3 % | 124 | 323 | 381 |
| 1547 | 3613, 11174 | 3,2 % | 305 | 296 | 576 |
| 1548 | 11885, 14206, 14207, 14948 | 5,4 % | 297 | 382 | 686 |
| 1554 | 10169, 10171, 10173, 10175, 10177, 10179, 10181, 10183, 14438 | 28,2 % | 34 | 317 | 397 |
| 1558 | 18891, 18892, 19030 | 13,7 % | 253 | 494 | 717 |
| 4947 | 9701, 9702, 21824 | 0,0 % | 241 | 270 | 558 |
| 4980 | 21184 | 44,3 % | 298 | 158 | 217 |
| 5024 | 10474, 10476, 10478, 17633 | 0,0 % | 293 | 91 | 289 |
| 6207 | 8884, 10714, 19029 | 3,1 % | 302 | 251 | 546 |
| 6208 | 10712 | 30,4 % | 305 | 332 | 448 |

Run : `lie_au_run` = vrai ; demande sha256 `c52027fd7dab4ae7d79c2a8e71156e2225b395f5889cb6d02e700e484850bbec` ; règle de bordure « S2 v2 : entrees observees min(M, capacite physique), autres a priori ; sorties au credit d'ecoulement, sans plafond exterieur ; roles topologiques » ; `border_k` = None ; feux `feux_secteur_refA_v3.parquet` (reference_synthetique_A, sha256 `8c9689845b5fbd7e7098531a0569ccc3649ebb5e65e6579ecc1a5144411efc24`) ; paramètres `params.json` sha256 `4231960df745b5c2de345db231a76fd3e3f3947ee5ce7f13cdb066bda24b937b` (officiels = conversion de params.toml : `4231960df745b5c2de345db231a76fd3e3f3947ee5ce7f13cdb066bda24b937b`) ; fenêtre 6 h + 14 h, vidange 1.0 h ; graines [1, 2, 3, 4, 5, 6, 7, 8, 9, 10] ; affectation statique {'bpr_alpha': 0.15, 'bpr_beta': 4.0, 'rel_gap': 0.001, 'max_iterations': 100} (protocole gelé : demande `provisional_couches_v2.parquet` sha256 `c52027fd7dab4ae7d79c2a8e71156e2225b395f5889cb6d02e700e484850bbec`, BPR α = 0.15, β = 4, ≥ 10 graines, vidange 1 h) ; 62 jours de calage ; entrées observées [3619, 9298, 10697, 12136, 17257, 21615].

## États du trafic, observé contre simulé : INFORMATION, sans effet sur le verdict

Déclaré à l'avance (ADR-010 p.27) ; définition : S6_protocole_go_v2_v2 § 1bis (reprise de S5_offre_audit_v1 § 1). Séries du GO avec occupation publiée : 24 sur 27 (sans occupation : [550, 1554, 6207]) ; 62 jours de calage ; pointe [8, 9, 17, 18, 19] h. Simulé : colonne `occupancy` du moteur (moyenne uniforme sur l'arête), moyenne des graines puis des arêtes notées de la série. Calculé ici.

| Pointe, calage | n | fluide < 15 % | pré-saturé 15-30 % | saturé 30-50 % | bloqué > 50 % | non fluide |
|---|---|---|---|---|---|---|
| Observé, heures-capteurs-jours | 6147 | 76,2 % | 13,1 % | 6,5 % | 4,1 % | 23,8 % |
| Observé, moyenne des jours | 120 | 73,3 % | 19,2 % | 6,7 % | 0,8 % | 26,7 % |
| Simulé, moyenne des graines (occupation d'arête) | 120 | 95,8 % | 4,2 % | 0,0 % | 0,0 % | 4,2 % |

Part non fluide par heure (observé jours / observé moyenne des jours / simulé) : 8 h 25,5 % / 29,2 % / 4,2 % ; 9 h 32,9 % / 41,7 % / 4,2 % ; 17 h 21,1 % / 20,8 % / 4,2 % ; 18 h 20,2 % / 20,8 % / 4,2 % ; 19 h 19,2 % / 20,8 % / 4,2 %. Occupation simulée maximale : 23,9 %.

| Base | n | bien classés | non fluides bien classés | kappa | référence « toujours fluide » |
|---|---|---|---|---|---|
| heures-capteurs-jours | 6147 | 74,7 % | 94 / 1461 (6,4 %) | 0,06 | 76,2 % |
| moyenne des jours | 120 | 72,5 % | 2 / 32 (6,2 %) | 0,05 | 73,3 % |

Cible CLAUDE.md (≥ 2/3 bien classés) rappelée pour information : la référence « toujours fluide » peut la dépasser seule (V6-R1) ; la ligne utile est celle des non fluides bien classés. Aucune correction d'offre (ADR-010 p.24).


> **demande PROVISOIRE (facteur 1,255, r=0,24), moteur 0.1.0 (routage figé, blocage partiel : ~2 % des arêtes selon docs/PERF.md V1.7 (mesure antérieure au split, non refaite avec la demande de calage) ; demi-tours permis seulement si la table OSM ne les interdit pas (`--uturns`, défaut du CLI depuis la décision PM J1) (table SHA-256 003c6d0b5020aa90…), arêtes isolées par la règle : 6, trajets non routables par graine : 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0), pas de calage, stations notées restreintes au secteur ; aucune conclusion.**

> Fichier de splits présent (SHA-256 0f93cc6a2cddf444) : jours et stations de calage seulement. Ce split est POSTÉRIEUR à V1.8 et P1, dont les choix (méthode, routage, facteur) ont vu tous les jours et stations : « avec split » ne veut pas dire « vierge » ; critères sur jours retenus non évalués ici ; SANS calage. Chiffres bruts. Toutes les valeurs : calculées ici (`pipeline/pipeline/calib_report.py`), sauf mention.

## En-tête

- **Paramètres du moteur : hors fixture (`params.json`).**
- Run : `results/sim/GO_v2/edges_hourly.parquet` (sha256/16 `8156d69045c10ca9`), commit `d3348ad`.
- Moteur : binaire NON CONSIGNÉ (`cmd.txt` absent du dossier du run), secteur à frontière figée (`secteur_magenta_simule_v1.parquet`), heures présentes dans la sortie : 6-20 h (heures de début), graines [1, 2, 3, 4, 5, 6, 7, 8, 9, 10] ; commande et journal du run en annexe ; paramètres `params.json` cités par le run (sha256/16 du run `4231960df745b5c2`). Mode : moteur 0.1.0 (routage figé, blocage partiel : ~2 % des arêtes selon docs/PERF.md V1.7 (mesure antérieure au split, non refaite avec la demande de calage) ; demi-tours permis seulement si la table OSM ne les interdit pas (`--uturns`, défaut du CLI depuis la décision PM J1) (table SHA-256 003c6d0b5020aa90…), arêtes isolées par la règle : 6, trajets non routables par graine : 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0).
- Fenêtre du run (provenance du run (start_h, hours, drain_h)) : départs 6-19 h (14 h), heure(s) de vidange 20 h exclue(s) de la pointe, de l'observé comparé et de la vitesse ; pointe retenue : 8-9 h, 17-19 h.
- Demande : `demand/provisional.parquet`, PROVISOIRE (facteur d'échelle sur 490 stations et 62 jours, lus dans les stats de la demande), même liste de trajets pour toutes les graines (redraw = faux) ; provenance v2 du run : statut terminé, Parquet du run apparié (out_sha256), demande identique au fichier cité (sha256/16 `c52027fd7dab4ae7`).
- Observé : `data/processed/counts.parquet`, lignes `usable`, 62 jours de CALAGE, sous-ensemble des 104 jours de référence (mardis-jeudis 2025 hors fériés et vacances zone C) (`demand_provisional.jours_retenus`, même liste que V1.6) ; moyenne par (station, heure locale de début).
- Jointure : `sensor_edges.usable` seul filtre ; 28 stations permanentes usable, 76 arêtes ; valeur simulée d'une station = moyenne simple sur ses arêtes (règle V1.6). Les 19 stations multimodales usable n'ont pas d'`iu_ac` ni de série dans `counts.parquet` : absentes de la comparaison. Résultat : 377 station-heures, 27 stations.
- Exclues du score (fichier de splits) : 7 stations de bordure (débits imposés en entrée, jamais cibles) et 3 stations des plis `plis_hors_score` (option a d'ADR-008).
- Jumelles K3 des tenues notées sorties du calage (ADR-010 point 15) : 12 stations.
- Réseau (longueurs, voies : vitesse d'Edie) : `data/processed/network_paris_v12c_v3.parquet` (sha256/16 `d09e763889e82f15`, 22 594 arêtes, Σ voies 33 964).
- Capteurs : `data/processed/sensor_edges_v4.parquet` (sha256/16 `bc005847f8949920`) ; rôles K3 datés du split courant (sensor_edges_v4_stats.json), 2092 paires K3 (`doublons_k3_paires_v4.parquet`), aucune paire notée deux fois.
- **Secteur** : `/home/pm/projets/paris-twin/data/processed/secteur_magenta_score_v1.parquet` (530 arêtes, sha256/16 `5114b637fc3e713a`) ; règle des stations « au_moins_une » (choisie en option, non tranchée : audit R3) : 28 stations notées ; toutes arêtes dans le secteur : 26, au moins une : 28 ; 2 arête(s) des stations retenues hors du secteur (comptées si présentes dans le run).
- Agrégation des graines : métriques sur la moyenne des graines ; IC 95 % (Student, n = 10) sur les métriques calculées graine par graine. Moins de 10 graines : voir « Écarts et causes probables ».
- **SQV non calculé** : formule, facteur f et seuils non vérifiés dans la source primaire (Friedrich et al. 2019 inaccessible, `docs/reports/SQV_source_v1.md`).

## Critères du CLAUDE.md (cibles inchangées)

| Critère | Cible | Obtenu | Verdict |
|---|---|---|---|
| Somme horaire des débits, arcs instrumentés du secteur | écart < 5 % | stations de calage du secteur (règle « au_moins_une », 28 stations), pointe agrégée : -36,2 % ; heures sous le seuil : 0/14 | information (pointe agrégée) ; verdict heure par heure : § Verdict GO |
| GEH < 5, heures-capteurs de pointe, stations de calage | ≥ 70 % | 18,5 % sur 8-9 h, 17-19 h (stations de calage du secteur (règle « au_moins_une », 28 stations) ; avec split, jours et stations de calage) | information (moyenne des jours) ; verdict : § Verdict GO / NO-GO |
| GEH < 5, stations et jours tenus à l'écart | ≥ 60 % | avec split, jours et stations de calage | non évaluable |
| État de trafic (4 classes d'occupation) | ≥ 2/3 bien classés | 71,3 % (14 h) ; 72,5 % (pointe) ; kappa de Cohen 0,039 (14 h) ; non fluides bien classées 5/93 = 5,4 % ; référence naïve « toujours fluide » 72,2 % (14 h), 73,3 % (pointe) | **NON INFORMATIF** (exactitude sous la référence naïve ; kappa 0,039) |
| Vitesse moyenne intra-muros 7-21 h | 9,6 km/h ± 15 % (8,16-11,04) | 25,18 km/h calculée sur les heures 7-19 h (graines 25,17-25,20), arêtes instrumentées hors périphérique ; en complément 24,35 tout réseau (avec périphérique) | non évaluable sur cette fenêtre (heures 7-19 h au lieu de 7-21 h) |
| JO 2024 reproduits par l'évaporation | −18 % ± 5 pts | hors V1 | non évalué |
| Gain du meilleur plan | conservé (...) | hors V1 | non évalué |

## GEH et bandes TAG par tranche horaire (stations de calage du secteur (règle « au_moins_une », 28 stations) ; avec split, jours et stations de calage)

| Tranche | station-heures | stations | GEH < 5 (moy. graines) | GEH < 5 par graine (IC 95 %) | GEH médian | TAG (moy. graines) | TAG par graine (IC 95 %) | Σ M / Σ C |
|---|---|---|---|---|---|---|---|---|
| pointe matin (8-10 h) | 54 | 27 | 24,1 % | 24,8 % ± 0,93 | 10,9 | 33,3 % | 34,4 % ± 0,93 | 0,646 |
| creux (10-16 h) | 161 | 27 | 21,7 % | 22,2 % ± 0,59 | 8,0 | 31,7 % | 31,7 % ± 0,69 | 0,654 |
| pointe soir (17-20 h) | 81 | 27 | 14,8 % | 14,4 % ± 1,02 | 8,7 | 24,7 % | 24,7 % ± 0,42 | 0,632 |
| nuit (20-7 h) (heures du run : 6 h) | 27 | 27 | 33,3 % | 33,7 % ± 0,84 | 10,9 | 44,4 % | 44,4 % ± 0,00 | 0,513 |
| hors tranche (7 h, 16 h) | 54 | 27 | 24,1 % | 23,5 % ± 0,64 | 9,1 | 31,5 % | 32,2 % ± 0,93 | 0,624 |
| pointe (8-10 h + 17-20 h) | 135 | 27 | 18,5 % | 18,6 % ± 0,68 | 8,9 | 28,1 % | 28,6 % ± 0,45 | 0,638 |
| 14 h | 377 | 27 | 21,8 % | 21,9 % ± 0,30 | 8,7 | 31,3 % | 31,6 % ± 0,28 | 0,637 |

Calage / retenus : jours et stations de calage seulement ; retenus non évalués ici (avec split, jours et stations de calage). Les 7 h et 16 h ne sont dans aucune tranche de la consigne : rapportées à part.

Bandes TAG M3.1, 14 h, par classe de débit observé :

| Débit observé (véh/h) | Tolérance | station-heures | dans la bande |
|---|---|---|---|
| < 700 | ± 100 | 313 | 37,7 % |
| 700-2 700 | ± 15 % | 64 | 0,0 % |
| > 2 700 | ± 400 | 0 | n/a |

## Somme horaire sur les stations instrumentées (stations de calage du secteur (règle « au_moins_une », 28 stations))

| Heure | stations | Σ observé | Σ simulé (moy.) | min-max graines | écart | GEH de la somme |
|---|---|---|---|---|---|---|
| 6 | 27 | 7 798 | 3 998 | 3 986-4 020 | -48,7 % | 49,5 |
| 7 | 27 | 10 865 | 6 453 | 6 412-6 478 | -40,6 % | 47,4 |
| 8 | 27 | 12 598 | 8 271 | 8 236-8 300 | -34,3 % | 42,4 |
| 9 | 27 | 12 783 | 8 130 | 8 088-8 175 | -36,4 % | 45,5 |
| 10 | 27 | 12 194 | 8 145 | 8 111-8 188 | -33,2 % | 40,2 |
| 11 | 27 | 12 164 | 8 040 | 8 002-8 071 | -33,9 % | 41,0 |
| 12 | 26 | 11 853 | 7 712 | 7 660-7 760 | -34,9 % | 41,9 |
| 13 | 27 | 12 035 | 7 865 | 7 844-7 907 | -34,6 % | 41,8 |
| 14 | 27 | 12 263 | 7 918 | 7 893-7 948 | -35,4 % | 43,3 |
| 15 | 27 | 12 295 | 7 940 | 7 918-7 980 | -35,4 % | 43,3 |
| 16 | 27 | 12 355 | 8 040 | 8 020-8 066 | -34,9 % | 42,7 |
| 17 | 27 | 12 568 | 8 056 | 8 019-8 079 | -35,9 % | 44,4 |
| 18 | 27 | 13 070 | 8 278 | 8 238-8 321 | -36,7 % | 46,4 |
| 19 | 27 | 13 186 | 8 216 | 8 186-8 261 | -37,7 % | 48,0 |

Pointe agrégée (5 heure(s) : 8-9 h, 17-19 h) : Σ observé 64 206, Σ simulé 40 951, écart -36,2 %. Chaque ligne du tableau ci-dessus est une heure seule (par exemple la ligne 8 = heure 8-9 h seulement) ; l'écart de pointe du tableau des critères est celui de la pointe agrégée.

## États de trafic (occupation de boucle virtuelle, colonne `occupancy`)

14 h, 335 station-heures, exactitude 71,3 % (par graine : 71,3 %, 71,3 %, 71,3 %, 71,3 %, 71,3 %, 71,3 %, 71,3 %, 71,3 %, 71,3 %, 71,3 %) :

| observé \ simulé | fluide | pré-saturé | saturé | bloqué | total |
|---|---|---|---|---|---|
| fluide | 234 | 8 | 0 | 0 | 242 |
| pré-saturé | 60 | 5 | 0 | 0 | 65 |
| saturé | 25 | 0 | 0 | 0 | 25 |
| bloqué | 3 | 0 | 0 | 0 | 3 |

Pointe, 120 station-heures, exactitude 72,5 % :

| observé \ simulé | fluide | pré-saturé | saturé | bloqué | total |
|---|---|---|---|---|---|
| fluide | 85 | 3 | 0 | 0 | 88 |
| pré-saturé | 21 | 2 | 0 | 0 | 23 |
| saturé | 8 | 0 | 0 | 0 | 8 |
| bloqué | 1 | 0 | 0 | 0 | 1 |

**Lecture.** Kappa de Cohen : 0,039 (14 h), 0,049 (pointe). Station-heures observées non fluides bien classées : 5/93 = 5,4 % (14 h), 2/32 = 6,2 % (pointe). Référence naïve « toujours fluide » (classe observée majoritaire) : 72,2 % (14 h), 73,3 % (pointe), contre 71,3 % et 72,5 % pour le simulé : l'exactitude brute ne mesure ici que la prépondérance de la classe fluide. Verdict : **NON INFORMATIF** (exactitude sous la référence naïve ; kappa 0,039).

**Réserve sur l'observé.** La classe observée est celle de l'occupation MOYENNE sur les 62 jours de calage : une station saturée certains jours et fluide les autres tombe dans une classe moyenne ; la moyenne écrase les jours saturés et sous-représente les classes saturé et bloqué.

**Station-heures sans occupation observée** : 377 station-heures jointes, 335 avec une occupation observée ; les 42 autres (3 stations) n'ont aucune valeur de `k` non nulle sur les jours de référence (la station publie le débit `q` sans le taux d'occupation dans `counts.parquet`). Elles comptent pour le GEH et les sommes, pas pour les états.


**Plafond 0,73.** L'occupation de boucle simulée est uniforme sur l'arête et vaut au plus 5,5 / 7,5 = 0,733 pour une arête pleine (longueur effective / espacement à l'arrêt, `params_v1.json`) ; maximum observé dans ce run : 0,343 : 0 arêtes-heures sur 81200 (0 arêtes, dont 0 instrumentées) dépassent 0,733, toutes avec débordement (`overflow_veh_s` > 0 : n/a) ; cause probable, non vérifiée dans le moteur : véhicules hors stock comptés sur l'arête (à confirmer par sim-engineer). La classe « bloqué » (> 50 %) n'est donc atteignable par le simulé que sur ]0,50 ; 0,73] ; les observations au-dessus de 0,73 (moyennes station-heure : 0,0 % ; > 50 % : 0,9 %) sont hors d'atteinte du moteur. Colonne `etat_trafic` de la Ville non utilisée.

## Vitesse moyenne, heures 7-19 h (critère 7-21 h) (Edie : véh-km sortis / véh-h présents)

- **Critère non évaluable sur cette fenêtre** : le critère porte sur 7-21 h, le run couvre 6-19 h (vitesse calculée sur 7-19 h, vidange exclue). Les valeurs ci-dessous sont celles de la fenêtre réelle, jamais comparées à la cible.

- **Définition retenue pour le critère** : intra-muros hors périphérique, sur les axes instrumentés. Raison : la cible 9,6 km/h et le profil horaire de la Ville sont publiés pour l'intra-muros sur les 210 km d'axes instrumentés, le périphérique étant rapporté à part (Bilan 2025 circulation, `docs/CALAGE_RESEARCH.md` l. 32-51). Valeur : **25,18 km/h**, IC 95 % ± 0,01 (graines : 25,18, 25,18, 25,17, 25,17, 25,17, 25,17, 25,19, 25,18, 25,19, 25,20 ; 76 arêtes `sensor_edges.usable` de stations permanentes hors périphérique). Verdict : non évaluable sur cette fenêtre (heures 7-19 h au lieu de 7-21 h). Pondération de la Ville (véh-km par km orienté) non reproduite exactement : Edie = Σ véh-km / Σ véh-h.
- Complément, tout le réseau simulé avec périphérique (22 594 arêtes) : 24,35 km/h, IC 95 % ± 0,00 (graines : 24,34, 24,34, 24,34, 24,35, 24,35, 24,34, 24,35, 24,35, 24,34, 24,35).
- Complément, tout le réseau hors périphérique : 24,35 km/h, IC 95 % ± 0,00 (graines : 24,34, 24,34, 24,34, 24,35, 24,35, 24,34, 24,35, 24,35, 24,34, 24,35).
- Vitesse du moteur (`speed_kmh`, moyenne harmonique pondérée par les véh-km, tout le réseau) : 24,35 km/h, IC 95 % ± 0,00, soit environ 1,0 fois la vitesse d'Edie. Explication probable, non vérifiée dans le moteur : `speed_kmh` ne porte que sur les véhicules SORTIS de l'arête, alors qu'Edie compte aussi le temps des véhicules encore en route ou coincés en fin de fenêtre. Edie est retenue (temps passé par tous les véhicules présents).

## Enveloppes FHWA (INFORMATIF, avec split, jours et stations de calage)

σ = écart-type jour à jour observé par station-heure sur les jours de calage seulement. 364 station-heures : simulé dans ± 1 σ : 13,5 % (cible skill 2/3), dans ± 1,96 σ : 43,7 % (cible 95 %). Informatif : les critères sur jours retenus ne sont pas évalués ici.

## Sensibilité à l'état initial (heures 7-9 h, mêmes stations)

| Run | graines | station-heures | GEH < 5 | TAG | Σ M / Σ C | états bien classés | vitesse d'Edie (mêmes heures) |
|---|---|---|---|---|---|---|---|
| run principal (`results/sim/GO_v2/edges_hourly.parquet`) | [1, 2, 3, 4, 5, 6, 7, 8, 9, 10] | 81 | 24,7 % | 32,1 % | 0,631 | 75,0 % | 24,25 km/h |

## Figures

- carte : `docs/figures/GO_provisoire_v2_geh_stations.svg`
- nuage : `docs/figures/GO_provisoire_v2_debit_occupation.svg`
- profil : `docs/figures/GO_provisoire_v2_profil_horaire.svg`

## Écarts et causes probables

1. **Demande provisoire non calée** (un seul facteur d'échelle 1,255, corrélation r = 0,24 entre charges affectées et comptages journaliers sur 490 stations, lus dans les stats de la demande). La structure spatiale des charges n'est pas portée par l'a priori : c'est la cause attendue d'un GEH < 5 de pointe à 18,5 % (sur la moyenne des jours, information ; GEH du verdict, par jour : 20,0 %, § Verdict) ; Σ M / Σ C de pointe = 0,638.
2. **Routage figé et blocage partiel** (moteur 0.1.0 (routage figé, blocage partiel : ~2 % des arêtes selon docs/PERF.md V1.7 (mesure antérieure au split, non refaite avec la demande de calage) ; demi-tours permis seulement si la table OSM ne les interdit pas (`--uturns`, défaut du CLI depuis la décision PM J1) (table SHA-256 003c6d0b5020aa90…), arêtes isolées par la règle : 6, trajets non routables par graine : 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0) ; part des trajets de 8-9 h touchant une porte : n/d (absente des stats)). Effet attendu sous routage figé : débits nuls ou faibles en aval des files bloquées, occupations au plafond en amont ; vitesse sur les heures 7-19 h (critère 7-21 h non évaluable) = 25,18 km/h. Non diagnostiqué.
3. **Plafond d'occupation 0,73** (5,5 / 7,5) : la classe « bloqué » n'est atteignable que sur ]0,50 ; 0,73] ; 0,0 % des station-heures observées dépassent 0,73. Occupation simulée uniforme sur l'arête (pas de position de boucle).
4. **Correspondance station-arêtes** : valeur simulée = moyenne simple des arêtes de la chaîne usable (règle V1.6) ; une chaîne qui traverse un carrefour mélange des débits d'arêtes différentes. 0 arêtes sont partagées par plusieurs stations usable : chaque station reçoit la même valeur simulée (jamais de somme par arête).
5. **Demande voiture seule** (trafic total : MOBPRO TRANS=5 × 1,255) : 2RM, utilitaires, taxis, bus, PL et transit absents ; seul le facteur d'échelle les absorbe en volume, pas en structure ni en profil.
6. **Feux et paramètres** : Feux : plans externes `feux_secteur_refA_v3.parquet` (`reference_synthetique_A` ; nœuds par étiquette : reference_synthetique_A : 92) ; les autres feux du réseau simulé restent `reconstructed` ; paramètres `params.json` cités par le run.
7. **Réplications** : 10 graines (consigne ≥ 3) ; ≥ 10 graines lancées (10 graines, fenêtre de départs 6-19 h) ; même liste de trajets pour toutes les graines (redraw = faux).
8. **Split présent** (SHA-256 0f93cc6a2cddf444) : jours et stations de calage seulement ; les critères « retenus » ne sont pas évalués dans ce rapport.
Ce qui a été essayé : rien (pas de calage à ce jalon, consigne V1.8). Écart de la somme de pointe : -36,2 %.


## Annexe : commande et journal du run

`cmd.txt` : absent.

`cli.log` : absent.

## Limites et mesures déclarées

Section ajoutée à la main le 31 déc. 2026 (calibration-scientist), après la génération. Le texte qui précède sort tel quel de `calib_report --go-secteur` (sha256 du rapport généré, avant cet ajout : `9084b02c016b052a1e463da88f33f3ecb5cf140851b5dda592286d3289801788`). Rien de ce qui suit ne change le verdict.

**Conditions du run (calculées ici).**
- Le run est lancé le 31 déc. 2026 (ADR-012 p.4 : GO v2 gelé lancé tel quel, pour mémoire). Les commandes sont exactement celles de S6_protocole_go_v2_v1 § 4 et S6_protocole_go_v2_v2 § 4. Mur : 5 min 24 s ; 4,31 Gio de mémoire ; 20 fils.
- Le binaire `engine/target/release/cli` a pour sha256 `9ed25b26186050c292c23bb2081badd8c2e253aed91bba72047735c9817f38a3`, vérifié avant le run. Ce contrôle remplace la mention « binaire NON CONSIGNÉ » de l'en-tête généré, qui vient de l'absence de `cmd.txt`.
- Les 15 empreintes d'entrée de S6 v2 § 2 sont conformes. `engine/` et `pipeline/` sont identiques à `e2c44c7`.
- Contrôle de bordure de S6 v2 § 4bis : `sha256sum -c --strict` donne 11/11 OK (code 0).
- V-R2 sur le run : CONFORME (`results/sim/GO_v2/verif_demande_tenues.json`, sha256 `8f74712c…`).
- Affectation statique : les 15 heures convergent (écart relatif max 9,75e-4).

**Limites.**
1. **Pas d'étape 2.3** (population synthétique ; ADR-010 p.36, ADR-012 p.4-5). La demande est l'a priori provisoire avec couches (`provisional_couches_v2.parquet`).
2. **Les intervalles ne reflètent que les graines du moteur** (10 graines, même liste de trajets, `redraw` = faux). L'incertitude sur la demande n'est pas couverte, car l'outil de tirage est inutilisable à frontière figée (ADR-010 p.42, S9-R1).
3. **Aucune correction d'offre** (ADR-010 p.24). Le modèle ne peut pas reproduire les heures non fluides : l'occupation simulée maximale est de 23,9 %, et, sur une même base, 4,2 % des série-heures sont non fluides en simulation contre 26,7 % à l'observé (base b, 120 série-heures), ou 4,9 % contre 23,8 % (base a, 6 147 heures-jours ; chiffres du validator, GO_v2_validation_v1 R1). La comparaison des états n'est donnée qu'à titre d'information. Son exactitude (74,7 % en base a, 72,5 % en base b) reste sous la référence « toujours fluide » (76,2 % et 73,3 %). Rappel des non fluides : 94 / 1 461 (6,4 %) et 2 / 32 (6,2 %). Les heures non fluides observées sont donc manquées.
4. **Le texte généré garde des mentions héritées**, sans effet sur les chiffres :
   - « Demande : `demand/provisional.parquet` » : l'empreinte citée est bien celle de `provisional_couches_v2.parquet` ;
   - la cause 5, « Demande voiture seule » : les couches sont présentes, mais le moteur ne lit pas `classe` (S6 v2 § 2).
   Le rapport généré n'a pas été corrigé ici.
5. **Écarts observés, diagnostic court (non vérifié ici).** Σ M / Σ C de pointe vaut 0,64. C'est cohérent avec les entrées a priori à 0,64 de l'observé (ADR-012, diagnostic 4). La capacité du modèle est d'environ 1 460 véh/h/voie, contre 200-620 observés sur les séries qui saturent (ADR-012, diagnostic 1). C'est cohérent avec l'absence d'états saturés ; ce diagnostic n'est pas testé sur ce run.

**Mesure déclarée (1) de S8_declaration_v2 : occupation à la position du capteur, borne haute `proxy_stock`.**
- Information, sans verdict. Calculée ici après le verdict (`results/sim/GO_v2/proxy_stock.json`, sha256 `c47dee3e…`).
- Jours et séries de calage seulement (`splits_guard`). Séries : les 24 séries du GO avec occupation, avec la même liste que § 1bis.
- Règle de S8 l. 25 : la boucle à d est tenue pour atteinte quand `storage_fill` × L ≥ d. `storage_fill` est la moyenne des 10 graines, par (arête, heure de pointe).
- **Choix technique fait ici, à contre-vérifier** :
  - d est compté depuis la ligne d'arrêt aval de la chaîne des arêtes notées, de l'aval vers l'amont ;
  - le test porte sur l'arête qui contient d, avec d moins la distance de sa ligne d'arrêt ;
  - la mesure n'est donc pas monotone en d ;
  - une chaîne plus courte que d ramène d à la longueur de la chaîne (S8 l. 9).
- Le proxy compte aussi les véhicules en mouvement, et la moyenne horaire masque les cycles. C'est une borne haute.
- Position principale : milieu de la rue, L/2 de l'arc Ville (ADR-010 p.39 ; notice des capteurs permanents, Ville de Paris, 7 juin 2019, § 1.2). Les positions 20, 40 et 80 m de la ligne d'arrêt sont des sensibilités, sans verdict.

**CORRECTION du 31 déc. (GO_v2_validation_v1, B1 et B2) : les lignes 20 m et 40 m ci-dessous sont RETIRÉES.** Elles viennent de la règle de chaîne choisie ici (test d'une arête amont sur un reste de 0,6 à 2,7 m, remplie à 2-4 %), qui contredit le modèle de file de S8 (file prolongée en amont seulement quand l'arête aval est pleine). Avec la règle de S8, la file n'atteint le capteur à aucune position (0 partout, recalcul du validator, script hors dépôt). Ne citer ni « 21,8 % » ni « précision 58 % ». La mesure sera refaite avec la boucle virtuelle du protocole v3.

| Position | Série-heures où la file atteint d (sur 120) | (a) rappel des non fluides | (a) précision | (b) rappel | (b) précision | d ramené à la chaîne |
|---|---|---|---|---|---|---|
| **L/2 (principale)** | 0 | 0 / 1 461 (0,0 %) | n/d | 0 / 32 (0,0 %) | n/d | 4980 |
| ~~20 m (sensibilité)~~ | ~~8~~ | ~~110 / 1 461 (7,5 %)~~ | ~~22,8 %~~ | ~~2 / 32 (6,2 %)~~ | ~~25,0 %~~ | ~~aucune~~ |
| ~~40 m (sensibilité)~~ | ~~12~~ | ~~319 / 1 461 (21,8 %)~~ | ~~49,8 %~~ | ~~7 / 32 (21,9 %)~~ | ~~58,3 %~~ | ~~529~~ |
| 80 m (sensibilité) | 0 | 0 / 1 461 (0,0 %) | n/d | 0 / 32 (0,0 %) | n/d | 529, 6208 |

Bases : (a) heures-capteurs-jours, n = 6 147 ; (b) moyenne des jours, n = 120. Observé non fluide : k ≥ 15 %. Les effectifs de (a) et (b) sont identiques à ceux de § 1bis. Les 4 états via k_b(d) ne sont pas calculés : il faudrait Q(d), qui demande l'option moteur `--virtual-loops`, hors du run gelé (S8 l. 23).

**Provenance à relire par le validator (V7-R1).** Valeurs lues dans `results/sim/GO_v2/provenance_demande.json` (sha256 `5d179104…`) :
- `redraw` = faux, `demand_seed` = null ;
- `min_storage_veh` = null ;
- `no_block_box` = faux ;
- `static_assign.cfg.rel_gap` = 0,001 ;
- `static_assign.cfg.max_iterations` = 100 ;
- en plus : `assign` = faux, `cycle_stuck_time_s` = 30, `uturn_mode` = osm, `rayon_threads` = 20.

Ces options ne font pas partie des motifs de sensibilité du code ; leur conformité reste à confirmer par le validator.

**Variante AVEC Rivoli (information, sans verdict).** Voir `docs/reports/GO_provisoire_v2_variante_rivoli.md`, classée SENSIBILITÉ par le code. Run `results/sim/GO_v2_avec_rivoli/`, sha256 `bc479d0d…`, V-R2 CONFORME.
- Pire heure 19 h : −37,0 % ; pointe agrégée : −35,4 % ; GEH < 5 : 20,3 %.
- États : chiffres identiques à ceux de la demande principale.

