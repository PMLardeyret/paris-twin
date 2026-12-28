# GO provisoire v1 : secteur Magenta à frontière figée (PROGRAMME 2.8, ADR-009, ADR-010 p.14-15)

28 déc. 2026, calibration-scientist. **PROVISOIRE. Verdict : NO-GO** (10 graines, jours de calage seuls, seuils par défaut 10 % / 55 %). Le chiffre est livré tel quel : aucun réglage après lecture. Le validator l'a signé avec réserves (`docs/reports/GO_validation_v1.md`).

| Critère du GO | Valeur (calculé ici) | Seuil GO | Cible CLAUDE.md |
|---|---|---|---|
| Somme horaire, chaque heure de pointe (moyenne des 62 jours de calage) | −41,4 % à −42,4 % (pire : 19 h, −42,4 % ± 0,1) | < 10 % | < 5 % |
| GEH < 5, (série, heure de pointe, jour de calage) | 19,4 % ± 0,1 pt (6 792 unités) | ≥ 55 % | ≥ 70 % |

**Trois points restent ouverts. Aucun ne renverse le verdict, mais chacun peut changer le chiffre ou le sens du test.**
1. **Doublon 1306 / 1308 (V-B1, ADR-002).**
   - Les deux séries sont une même mesure, et elles sont notées deux fois : sur les jours de calage, leurs 144 heures non nulles sont identiques. La règle K3 ne les relie pas.
   - Variante du validator sans 1308 : somme de −39,4 % à −40,7 % par heure, GEH 19,5 %.
2. **28 séries mesurées sur les 29 annoncées (V-B2, ADR-009 p.5).** La série 6743 n'a aucune donnée avant le 22 déc. 2025, donc aucun jour de calage, de validation ou de réserve. Après V-B1, il reste 27 séries distinctes. Le garde-fou « 29 » compte les séries appariées, pas les séries mesurées. Décision de PM requise.
3. **Cohérence du critère (V-B4).** PROGRAMME l. 47 fait juger au GO « le moteur, pas la demande ». Or ce test, déjà conduit sur le périmètre de repli (secteur à frontière figée), juge la demande et l'affectation : l'offre ne limite jamais le débit (§ Diagnostic 1). Un NO-GO n'a donc pas de conséquence définie. Contradiction avec un critère annoncé : décision de PM requise.

**Incertitude d'appariement**, à titre d'information et sans verdict :
- environ 5 pts sur la somme. Avec l'arête au plus fort débit au lieu de la moyenne de la chaîne (séries 5024, 4947, 1324), le validator trouve une somme de −36,8 % à −37,8 % et un GEH de 22,3 % (GO_validation_v1, R3) ;
- les IC ± 0,1 ne traduisent que l'aléa du moteur : les 10 graines partagent la même liste de trajets (R4).

**Entrées du run** :
- run `results/sim/S2_go` (sha256 `05b577f2…a034`) ;
- paramètres officiels : `params.json`, conversion du fichier verrouillé (`4231960d…`) ;
- feux : référence synthétique A (`be83478f…`, 92 nœuds) ;
- demande `c1755d40…` ; bordure v2 `42c163dd…` ;
- fenêtre 6 h + 14 h, vidange 1 h, graines 1 à 10.

Vérification V-R2 sur ce run (`data/processed/verif_demande_tenues_s2_go.json`) : **CONFORME**.

Plancher piéton des feux non appliqué (S2_feux_v1, décision de PM en attente). Les figures portent « PROVISOIRE » ; elles ne mentionnent pas « référence synthétique » (feux A).

Le texte qui suit, jusqu'à « Diagnostic », est la sortie de `calib_report --go-secteur` régénérée sur le même run, sans retouche.

---

# Comparaison simulé vs observé (v1)

## Verdict GO / NO-GO du secteur (ADR-009, PROGRAMME 2.8)

**NO-GO**. Jours de calage seuls ; stations tenues et jumelles des tenues jamais lues ; 29 séries ; 10 graines ; IC 95 % de Student sur les graines (calculé ici). Définitions : `pipeline/go_secteur.py`.

| Critère (définition ADR-009) | Valeur | Seuil GO | GO | Cible CLAUDE.md | Atteint |
|---|---|---|---|---|---|
| Somme horaire, chaque heure de pointe, moyenne des jours de calage | pire heure 19 h : -42,4 % (± 0,1) | < 10 % | non | < 5 % | non |
| GEH < 5, (série, heure de pointe, jour de calage) | 19,4 % (± 0,1 pts ; 6792 unités) | ≥ 55 % | non | ≥ 70 % | non |

Robustesse (information) : somme stable ; GEH stable.

### Somme horaire par heure de pointe (verdict)

| Heure | Séries | Σ C (moy. jours) | Σ M (moy. graines) | Écart | IC 95 % | GEH somme | Jours (min-max) | Jours communs | Écart jours communs (info) |
|---|---|---|---|---|---|---|---|---|---|
| 8 h | 28 | 12953 | 7573 | -41,5 % | ± 0,1 | 53,1 | 1-62 | 0 | n/d |
| 9 h | 28 | 13155 | 7614 | -42,1 % | ± 0,1 | 54,4 | 1-61 | 0 | n/d |
| 17 h | 28 | 13027 | 7633 | -41,4 % | ± 0,1 | 53,1 | 1-62 | 0 | n/d |
| 18 h | 28 | 13534 | 7938 | -41,4 % | ± 0,1 | 54,0 | 1-61 | 0 | n/d |
| 19 h | 28 | 13605 | 7830 | -42,4 % | ± 0,1 | 55,8 | 1-62 | 0 | n/d |

Pointe agrégée (information, pas un critère : ADR-009 p.3) : -41,8 % (± 0,0).

GEH < 5 sur la moyenne des jours de calage (information, lecture britannique, sans verdict) : 16,9 % (140 série-heures).

### Lignes à part (sans verdict)

| Ligne | Séries | GEH < 5 (sous-ensemble) | GEH < 5 (reste) |
|---|---|---|---|
| séries à ≤ 3 arêtes d'une entrée observée | 524, 525, 556, 1324, 1325, 1341, 1558 | 17,7 % | 19,9 % |
| jumelles K3 d'une hors score | 550, 1341, 4980 | 33,1 % | 17,4 % |

### Séries notées (ADR-009 p.5)

Fichiers : secteur noté `data/processed/secteur_magenta_score_v1.parquet` sha256 `5114b637fc3e713a91668e57526621b9edfe70417e78565e27f9f3b82badc7ae`; arêtes simulées `data/processed/secteur_magenta_simule_v1.parquet` sha256 `aaf8fc4fb8a842e813511e7a3b8707d7073a60952fc87372cf50a191331f004b`; bordure `data/processed/bordure_magenta_v2.parquet` sha256 `42c163dd65eab30d76a00b79bb7be3ce957a7966dec090bbfdd6744decd547ea`; capteurs `data/processed/sensor_edges_v3.parquet` sha256 `5414cfbefdbcd833a8568d501325cddebb5366aae375117499819e1ddf25a11b`; paires K3 `data/processed/doublons_k3_paires_v3.parquet` sha256 `738534bfb219b46733a0771b0578ad077bd99c8b75522b6c37c549085a98d64b`; réseau `data/processed/network_paris_v12c_v3.parquet` sha256 `d09e763889e82f15e17561d7feae7508b6f0a34a4421507750a8af8c91bf1074`; run `results/sim/S2_go/edges_hourly.parquet` sha256 `05b577f2bc1cd56dabcc1e5442b9d3609c643c8805c5dcb03d5e0c6edcd2a034`; splits (lu par splits_guard) `data/splits.json` sha256 `0f93cc6a2cddf444037484b755c05cc31e393601b14d2f37ebb648625d0cc8b4`

| Série (iu_ac) | Arêtes notées | GEH < 5 | Σ jours-heures | M moy. | C moy. |
|---|---|---|---|---|---|
| 524 | 19475 | 0,0 % | 286 | 378 | 1015 |
| 525 | 19477, 19478, 19479 | 0,3 % | 297 | 339 | 932 |
| 527 | 21287 | 0,3 % | 298 | 367 | 848 |
| 529 | 15670 | 13,4 % | 303 | 196 | 376 |
| 550 | 8952, 21753 | 7,1 % | 302 | 493 | 798 |
| 556 | 9523, 11199 | 29,1 % | 243 | 359 | 427 |
| 559 | 18683, 18684, 18856, 18857 | 41,4 % | 308 | 313 | 415 |
| 1248 | 11820, 19669 | 0,0 % | 302 | 51 | 510 |
| 1299 | 5797, 5798 | 23,5 % | 303 | 60 | 135 |
| 1306 | 102 | 0,0 % | 30 | 230 | 414 |
| 1308 | 103, 104 | 0,0 % | 30 | 15 | 414 |
| 1309 | 16620, 16621 | 80,2 % | 308 | 426 | 386 |
| 1322 | 10529, 21540 | 19,0 % | 298 | 189 | 349 |
| 1324 | 21531, 21533, 21535, 21537, 21539 | 0,0 % | 149 | 140 | 387 |
| 1325 | 21530, 21532, 21534, 21536, 21538 | 8,0 % | 5 | 183 | 335 |
| 1334 | 251, 254, 256 | 0,0 % | 300 | 791 | 357 |
| 1341 | 14215, 18243 | 53,1 % | 287 | 225 | 147 |
| 1345 | 20404, 22326 | 41,1 % | 291 | 112 | 192 |
| 1526 | 18858, 22483, 22484, 22485 | 55,7 % | 124 | 321 | 381 |
| 1547 | 3613, 11174 | 2,0 % | 305 | 276 | 576 |
| 1548 | 11885, 14206, 14207, 14948 | 4,6 % | 297 | 355 | 686 |
| 1554 | 10169, 10171, 10173, 10175, 10177, 10179, 10181, 10183, 14438 | 26,5 % | 34 | 328 | 397 |
| 1558 | 18891, 18892, 19030 | 17,5 % | 253 | 501 | 717 |
| 4947 | 9701, 9702, 21824 | 0,0 % | 241 | 239 | 558 |
| 4980 | 21184 | 40,1 % | 298 | 144 | 217 |
| 5024 | 10474, 10476, 10478, 17633 | 0,0 % | 293 | 67 | 289 |
| 6207 | 8884, 10714, 19029 | 3,6 % | 302 | 265 | 546 |
| 6208 | 10712 | 45,2 % | 305 | 354 | 448 |
| 6743 | 21756, 21758 | n/d | 0 | nan | nan |

Run : `lie_au_run` = vrai ; demande sha256 `c1755d4060e703d297b5a62d2088e01d1edb3d648f9fb713d953d3c692d5bf96` ; règle de bordure « S2 v2 : entrees observees min(M, capacite physique), autres a priori ; sorties au credit d'ecoulement, sans plafond exterieur ; roles topologiques » ; `border_k` = None ; feux `feux_secteur_refA_v1.parquet` (reference_synthetique_A, sha256 `be83478f3d2865472476034f3c8907234a3736c8bb5a31eec243a2662bc86aa3`) ; paramètres `params.json` sha256 `4231960df745b5c2de345db231a76fd3e3f3947ee5ce7f13cdb066bda24b937b` (officiels = conversion de params.toml : `4231960df745b5c2de345db231a76fd3e3f3947ee5ce7f13cdb066bda24b937b`) ; fenêtre 6 h + 14 h ; 62 jours de calage ; entrées observées [3619, 9298, 10697, 12136, 17257, 21615].


> **demande PROVISOIRE (facteur 2,356, r=0,23), moteur 0.1.0 (routage figé, blocage partiel : ~2 % des arêtes selon docs/PERF.md V1.7 (mesure antérieure au split, non refaite avec la demande de calage) ; demi-tours permis seulement si la table OSM ne les interdit pas (`--uturns`, défaut du CLI depuis la décision PM J1) (table SHA-256 003c6d0b5020aa90…), arêtes isolées par la règle : 6, trajets non routables par graine : 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0), pas de calage, stations notées restreintes au secteur ; aucune conclusion.**

> Fichier de splits présent (SHA-256 0f93cc6a2cddf444) : jours et stations de calage seulement. Ce split est POSTÉRIEUR à V1.8 et P1, dont les choix (méthode, routage, facteur) ont vu tous les jours et stations : « avec split » ne veut pas dire « vierge » ; critères sur jours retenus non évalués ici ; SANS calage. Chiffres bruts. Toutes les valeurs : calculées ici (`pipeline/pipeline/calib_report.py`), sauf mention.

## En-tête

- **Paramètres du moteur : hors fixture (`params.json`).**
- Run : `results/sim/S2_go/edges_hourly.parquet` (sha256/16 `05b577f2bc1cd56d`), commit `0a55e52`.
- Moteur : binaire NON CONSIGNÉ (`cmd.txt` absent du dossier du run), secteur à frontière figée (`secteur_magenta_simule_v1.parquet`), heures présentes dans la sortie : 6-20 h (heures de début), graines [1, 2, 3, 4, 5, 6, 7, 8, 9, 10] ; commande et journal du run en annexe ; paramètres `params.json` cités par le run (sha256/16 du run `4231960df745b5c2`). Mode : moteur 0.1.0 (routage figé, blocage partiel : ~2 % des arêtes selon docs/PERF.md V1.7 (mesure antérieure au split, non refaite avec la demande de calage) ; demi-tours permis seulement si la table OSM ne les interdit pas (`--uturns`, défaut du CLI depuis la décision PM J1) (table SHA-256 003c6d0b5020aa90…), arêtes isolées par la règle : 6, trajets non routables par graine : 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0).
- Fenêtre du run (provenance du run (start_h, hours, drain_h)) : départs 6-19 h (14 h), heure(s) de vidange 20 h exclue(s) de la pointe, de l'observé comparé et de la vitesse ; pointe retenue : 8-9 h, 17-19 h.
- Demande : `demand/provisional.parquet`, PROVISOIRE (facteur d'échelle sur 501 stations et 62 jours, lus dans les stats de la demande), même liste de trajets pour toutes les graines (redraw = faux) ; provenance v2 du run : statut terminé, Parquet du run apparié (out_sha256), demande identique au fichier cité (sha256/16 `c1755d4060e703d2`).
- Observé : `data/processed/counts.parquet`, lignes `usable`, 62 jours de CALAGE, sous-ensemble des 104 jours de référence (mardis-jeudis 2025 hors fériés et vacances zone C) (`demand_provisional.jours_retenus`, même liste que V1.6) ; moyenne par (station, heure locale de début).
- Jointure : `sensor_edges.usable` seul filtre ; 29 stations permanentes usable, 78 arêtes ; valeur simulée d'une station = moyenne simple sur ses arêtes (règle V1.6). Les 19 stations multimodales usable n'ont pas d'`iu_ac` ni de série dans `counts.parquet` : absentes de la comparaison. Résultat : 391 station-heures, 28 stations.
- Exclues du score (fichier de splits) : 7 stations de bordure (débits imposés en entrée, jamais cibles) et 4 stations des plis `plis_hors_score` (option a d'ADR-008).
- Jumelles K3 des tenues notées sorties du calage (ADR-010 point 15) : 12 stations.
- Réseau (longueurs, voies : vitesse d'Edie) : `data/processed/network_paris_v12c_v3.parquet` (sha256/16 `d09e763889e82f15`, 22 594 arêtes, Σ voies 33 964).
- Capteurs : `data/processed/sensor_edges_v3.parquet` (sha256/16 `5414cfbefdbcd833`) ; rôles K3 datés du split courant (sensor_edges_v3_stats.json), 1837 paires K3 (`doublons_k3_paires_v3.parquet`), aucune paire notée deux fois.
- **Secteur** : `/home/pm/projets/paris-twin/data/processed/secteur_magenta_score_v1.parquet` (530 arêtes, sha256/16 `5114b637fc3e713a`) ; règle des stations « au_moins_une » (choisie en option, non tranchée : audit R3) : 29 stations notées ; toutes arêtes dans le secteur : 27, au moins une : 29 ; 2 arête(s) des stations retenues hors du secteur (comptées si présentes dans le run).
- Agrégation des graines : métriques sur la moyenne des graines ; IC 95 % (Student, n = 10) sur les métriques calculées graine par graine. Moins de 10 graines : voir « Écarts et causes probables ».
- **SQV non calculé** : formule, facteur f et seuils non vérifiés dans la source primaire (Friedrich et al. 2019 inaccessible, `docs/reports/SQV_source_v1.md`).

## Critères du CLAUDE.md (cibles inchangées)

| Critère | Cible | Obtenu | Verdict |
|---|---|---|---|
| Somme horaire des débits, arcs instrumentés du secteur | écart < 5 % | stations de calage du secteur (règle « au_moins_une », 29 stations), pointe agrégée : -41,8 % ; heures sous le seuil : 0/14 | information (pointe agrégée) ; verdict heure par heure : § Verdict GO |
| GEH < 5, heures-capteurs de pointe, stations de calage | ≥ 70 % | 17,1 % sur 8-9 h, 17-19 h (stations de calage du secteur (règle « au_moins_une », 29 stations) ; avec split, jours et stations de calage) | information (moyenne des jours) ; verdict : § Verdict GO / NO-GO |
| GEH < 5, stations et jours tenus à l'écart | ≥ 60 % | avec split, jours et stations de calage | non évaluable |
| État de trafic (4 classes d'occupation) | ≥ 2/3 bien classés | 72,2 % (14 h) ; 73,6 % (pointe) ; kappa de Cohen 0,026 (14 h) ; non fluides bien classées 4/93 = 4,3 % ; référence naïve « toujours fluide » 73,4 % (14 h), 74,4 % (pointe) | **NON INFORMATIF** (exactitude sous la référence naïve ; kappa 0,026) |
| Vitesse moyenne intra-muros 7-21 h | 9,6 km/h ± 15 % (8,16-11,04) | 25,67 km/h calculée sur les heures 7-19 h (graines 25,66-25,69), arêtes instrumentées hors périphérique ; en complément 24,84 tout réseau (avec périphérique) | non évaluable sur cette fenêtre (heures 7-19 h au lieu de 7-21 h) |
| JO 2024 reproduits par l'évaporation | −18 % ± 5 pts | hors V1 | non évalué |
| Gain du meilleur plan | conservé (...) | hors V1 | non évalué |

## GEH et bandes TAG par tranche horaire (stations de calage du secteur (règle « au_moins_une », 29 stations) ; avec split, jours et stations de calage)

| Tranche | station-heures | stations | GEH < 5 (moy. graines) | GEH < 5 par graine (IC 95 %) | GEH médian | TAG (moy. graines) | TAG par graine (IC 95 %) | Σ M / Σ C |
|---|---|---|---|---|---|---|---|---|
| pointe matin (8-10 h) | 56 | 28 | 21,4 % | 20,0 % ± 0,81 | 11,4 | 28,6 % | 28,4 % ± 1,12 | 0,582 |
| creux (10-16 h) | 167 | 28 | 18,0 % | 17,9 % ± 0,32 | 9,1 | 26,9 % | 26,9 % ± 0,38 | 0,610 |
| pointe soir (17-20 h) | 84 | 28 | 14,3 % | 14,9 % ± 0,45 | 10,6 | 26,2 % | 26,7 % ± 0,44 | 0,583 |
| nuit (20-7 h) (heures du run : 6 h) | 28 | 28 | 28,6 % | 27,9 % ± 1,08 | 9,8 | 42,9 % | 42,9 % ± 0,00 | 0,482 |
| hors tranche (7 h, 16 h) | 56 | 28 | 16,1 % | 16,8 % ± 0,66 | 10,7 | 28,6 % | 28,4 % ± 0,40 | 0,565 |
| pointe (8-10 h + 17-20 h) | 140 | 28 | 17,1 % | 16,9 % ± 0,34 | 11,1 | 27,1 % | 27,4 % ± 0,54 | 0,582 |
| 14 h | 391 | 28 | 18,2 % | 18,1 % ± 0,19 | 9,5 | 28,4 % | 28,4 % ± 0,27 | 0,587 |

Calage / retenus : jours et stations de calage seulement ; retenus non évalués ici (avec split, jours et stations de calage). Les 7 h et 16 h ne sont dans aucune tranche de la consigne : rapportées à part.

Bandes TAG M3.1, 14 h, par classe de débit observé :

| Débit observé (véh/h) | Tolérance | station-heures | dans la bande |
|---|---|---|---|
| < 700 | ± 100 | 327 | 33,9 % |
| 700-2 700 | ± 15 % | 64 | 0,0 % |
| > 2 700 | ± 400 | 0 | n/a |

## Somme horaire sur les stations instrumentées (stations de calage du secteur (règle « au_moins_une », 29 stations))

| Heure | stations | Σ observé | Σ simulé (moy.) | min-max graines | écart | GEH de la somme |
|---|---|---|---|---|---|---|
| 6 | 28 | 7 921 | 3 818 | 3 794-3 836 | -51,8 % | 53,6 |
| 7 | 28 | 11 133 | 5 960 | 5 936-5 989 | -46,5 % | 56,0 |
| 8 | 28 | 12 953 | 7 573 | 7 550-7 606 | -41,5 % | 53,1 |
| 9 | 28 | 13 155 | 7 614 | 7 567-7 650 | -42,1 % | 54,4 |
| 10 | 28 | 12 559 | 7 715 | 7 682-7 744 | -38,6 % | 48,1 |
| 11 | 28 | 12 552 | 7 737 | 7 710-7 776 | -38,4 % | 47,8 |
| 12 | 27 | 12 235 | 7 582 | 7 537-7 606 | -38,0 % | 46,7 |
| 13 | 28 | 12 429 | 7 504 | 7 459-7 550 | -39,6 % | 49,3 |
| 14 | 28 | 12 671 | 7 759 | 7 715-7 793 | -38,8 % | 48,6 |
| 15 | 28 | 12 744 | 7 541 | 7 503-7 572 | -40,8 % | 51,7 |
| 16 | 28 | 12 803 | 7 571 | 7 544-7 597 | -40,9 % | 51,8 |
| 17 | 28 | 13 027 | 7 633 | 7 617-7 648 | -41,4 % | 53,1 |
| 18 | 28 | 13 534 | 7 938 | 7 903-7 973 | -41,4 % | 54,0 |
| 19 | 28 | 13 605 | 7 830 | 7 794-7 852 | -42,4 % | 55,8 |

Pointe agrégée (5 heure(s) : 8-9 h, 17-19 h) : Σ observé 66 275, Σ simulé 38 588, écart -41,8 %. Chaque ligne du tableau ci-dessus est une heure seule (par exemple la ligne 8 = heure 8-9 h seulement) ; l'écart de pointe du tableau des critères est celui de la pointe agrégée.

## États de trafic (occupation de boucle virtuelle, colonne `occupancy`)

14 h, 349 station-heures, exactitude 72,2 % (par graine : 72,2 %, 72,2 %, 72,2 %, 72,2 %, 72,2 %, 72,2 %, 72,2 %, 72,2 %, 72,2 %, 72,2 %) :

| observé \ simulé | fluide | pré-saturé | saturé | bloqué | total |
|---|---|---|---|---|---|
| fluide | 248 | 8 | 0 | 0 | 256 |
| pré-saturé | 61 | 4 | 0 | 0 | 65 |
| saturé | 25 | 0 | 0 | 0 | 25 |
| bloqué | 3 | 0 | 0 | 0 | 3 |

Pointe, 125 station-heures, exactitude 73,6 % :

| observé \ simulé | fluide | pré-saturé | saturé | bloqué | total |
|---|---|---|---|---|---|
| fluide | 90 | 3 | 0 | 0 | 93 |
| pré-saturé | 21 | 2 | 0 | 0 | 23 |
| saturé | 8 | 0 | 0 | 0 | 8 |
| bloqué | 1 | 0 | 0 | 0 | 1 |

**Lecture.** Kappa de Cohen : 0,026 (14 h), 0,052 (pointe). Station-heures observées non fluides bien classées : 4/93 = 4,3 % (14 h), 2/32 = 6,2 % (pointe). Référence naïve « toujours fluide » (classe observée majoritaire) : 73,4 % (14 h), 74,4 % (pointe), contre 72,2 % et 73,6 % pour le simulé : l'exactitude brute ne mesure ici que la prépondérance de la classe fluide. Verdict : **NON INFORMATIF** (exactitude sous la référence naïve ; kappa 0,026).

**Réserve sur l'observé.** La classe observée est celle de l'occupation MOYENNE sur les 62 jours de calage : une station saturée certains jours et fluide les autres tombe dans une classe moyenne ; la moyenne écrase les jours saturés et sous-représente les classes saturé et bloqué.

**Station-heures sans occupation observée** : 391 station-heures jointes, 349 avec une occupation observée ; les 42 autres (3 stations) n'ont aucune valeur de `k` non nulle sur les jours de référence (la station publie le débit `q` sans le taux d'occupation dans `counts.parquet`). Elles comptent pour le GEH et les sommes, pas pour les états.


**Plafond 0,73.** L'occupation de boucle simulée est uniforme sur l'arête et vaut au plus 5,5 / 7,5 = 0,733 pour une arête pleine (longueur effective / espacement à l'arrêt, `params_v1.json`) ; maximum observé dans ce run : 0,274 : 0 arêtes-heures sur 81200 (0 arêtes, dont 0 instrumentées) dépassent 0,733, toutes avec débordement (`overflow_veh_s` > 0 : n/a) ; cause probable, non vérifiée dans le moteur : véhicules hors stock comptés sur l'arête (à confirmer par sim-engineer). La classe « bloqué » (> 50 %) n'est donc atteignable par le simulé que sur ]0,50 ; 0,73] ; les observations au-dessus de 0,73 (moyennes station-heure : 0,0 % ; > 50 % : 0,9 %) sont hors d'atteinte du moteur. Colonne `etat_trafic` de la Ville non utilisée.

## Vitesse moyenne, heures 7-19 h (critère 7-21 h) (Edie : véh-km sortis / véh-h présents)

- **Critère non évaluable sur cette fenêtre** : le critère porte sur 7-21 h, le run couvre 6-19 h (vitesse calculée sur 7-19 h, vidange exclue). Les valeurs ci-dessous sont celles de la fenêtre réelle, jamais comparées à la cible.

- **Définition retenue pour le critère** : intra-muros hors périphérique, sur les axes instrumentés. Raison : la cible 9,6 km/h et le profil horaire de la Ville sont publiés pour l'intra-muros sur les 210 km d'axes instrumentés, le périphérique étant rapporté à part (Bilan 2025 circulation, `docs/CALAGE_RESEARCH.md` l. 32-51). Valeur : **25,67 km/h**, IC 95 % ± 0,01 (graines : 25,66, 25,69, 25,66, 25,66, 25,68, 25,66, 25,66, 25,67, 25,67, 25,67 ; 78 arêtes `sensor_edges.usable` de stations permanentes hors périphérique). Verdict : non évaluable sur cette fenêtre (heures 7-19 h au lieu de 7-21 h). Pondération de la Ville (véh-km par km orienté) non reproduite exactement : Edie = Σ véh-km / Σ véh-h.
- Complément, tout le réseau simulé avec périphérique (22 594 arêtes) : 24,84 km/h, IC 95 % ± 0,01 (graines : 24,84, 24,84, 24,82, 24,83, 24,84, 24,84, 24,83, 24,84, 24,83, 24,84).
- Complément, tout le réseau hors périphérique : 24,84 km/h, IC 95 % ± 0,01 (graines : 24,84, 24,84, 24,82, 24,83, 24,84, 24,84, 24,83, 24,84, 24,83, 24,84).
- Vitesse du moteur (`speed_kmh`, moyenne harmonique pondérée par les véh-km, tout le réseau) : 24,84 km/h, IC 95 % ± 0,00, soit environ 1,0 fois la vitesse d'Edie. Explication probable, non vérifiée dans le moteur : `speed_kmh` ne porte que sur les véhicules SORTIS de l'arête, alors qu'Edie compte aussi le temps des véhicules encore en route ou coincés en fin de fenêtre. Edie est retenue (temps passé par tous les véhicules présents).

## Enveloppes FHWA (INFORMATIF, avec split, jours et stations de calage)

σ = écart-type jour à jour observé par station-heure sur les jours de calage seulement. 378 station-heures : simulé dans ± 1 σ : 14,0 % (cible skill 2/3), dans ± 1,96 σ : 38,9 % (cible 95 %). Informatif : les critères sur jours retenus ne sont pas évalués ici.

## Sensibilité à l'état initial (heures 7-9 h, mêmes stations)

| Run | graines | station-heures | GEH < 5 | TAG | Σ M / Σ C | états bien classés | vitesse d'Edie (mêmes heures) |
|---|---|---|---|---|---|---|---|
| run principal (`results/sim/S2_go/edges_hourly.parquet`) | [1, 2, 3, 4, 5, 6, 7, 8, 9, 10] | 84 | 20,2 % | 28,6 % | 0,568 | 74,7 % | 24,84 km/h |

## Figures

- carte : `docs/figures/GO_provisoire_v1_geh_stations.svg`
- nuage : `docs/figures/GO_provisoire_v1_debit_occupation.svg`
- profil : `docs/figures/GO_provisoire_v1_profil_horaire.svg`

## Écarts et causes probables

1. **Demande provisoire non calée** (un seul facteur d'échelle 2,356, corrélation r = 0,23 entre charges affectées et comptages journaliers sur 501 stations, lus dans les stats de la demande). La structure spatiale des charges n'est pas portée par l'a priori : c'est la cause attendue d'un GEH < 5 de pointe à 17,1 % (sur la moyenne des jours, information ; GEH du verdict, par jour : 19,4 %, § Verdict) ; Σ M / Σ C de pointe = 0,582.
2. **Routage figé et blocage partiel** (moteur 0.1.0 (routage figé, blocage partiel : ~2 % des arêtes selon docs/PERF.md V1.7 (mesure antérieure au split, non refaite avec la demande de calage) ; demi-tours permis seulement si la table OSM ne les interdit pas (`--uturns`, défaut du CLI depuis la décision PM J1) (table SHA-256 003c6d0b5020aa90…), arêtes isolées par la règle : 6, trajets non routables par graine : 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0) ; part des trajets de 8-9 h touchant une porte : n/d (absente des stats)). Effet attendu sous routage figé : débits nuls ou faibles en aval des files bloquées, occupations au plafond en amont ; vitesse sur les heures 7-19 h (critère 7-21 h non évaluable) = 25,67 km/h. Non diagnostiqué.
3. **Plafond d'occupation 0,73** (5,5 / 7,5) : la classe « bloqué » n'est atteignable que sur ]0,50 ; 0,73] ; 0,0 % des station-heures observées dépassent 0,73. Occupation simulée uniforme sur l'arête (pas de position de boucle).
4. **Correspondance station-arêtes** : valeur simulée = moyenne simple des arêtes de la chaîne usable (règle V1.6) ; une chaîne qui traverse un carrefour mélange des débits d'arêtes différentes. 0 arêtes sont partagées par plusieurs stations usable : chaque station reçoit la même valeur simulée (jamais de somme par arête).
5. **Demande voiture seule** (trafic total : MOBPRO TRANS=5 × 2,356) : 2RM, utilitaires, taxis, bus, PL et transit absents ; seul le facteur d'échelle les absorbe en volume, pas en structure ni en profil.
6. **Feux et paramètres** : Feux : plans externes `feux_secteur_refA_v1.parquet` (`reference_synthetique_A` ; nœuds par étiquette : reference_synthetique_A : 92) ; les autres feux du réseau simulé restent `reconstructed` ; paramètres `params.json` cités par le run.
7. **Réplications** : 10 graines (consigne ≥ 3) ; ≥ 10 graines lancées (10 graines, fenêtre de départs 6-19 h) ; même liste de trajets pour toutes les graines (redraw = faux).
8. **Split présent** (SHA-256 0f93cc6a2cddf444) : jours et stations de calage seulement ; les critères « retenus » ne sont pas évalués dans ce rapport.
Ce qui a été essayé : rien (pas de calage à ce jalon, consigne V1.8). Écart de la somme de pointe : -41,8 %.


## Annexe : commande et journal du run

`cmd.txt` : absent.

`cli.log` : absent. Commande réelle : `results/sim/S2_go/cmd_run_go.sh` (5 runs, dont les sensibilités ; commande de S2_feux_v1 § « Commande pour 2.8 », avec `--params data/processed/params.json` et `--signal-plans data/processed/feux_secteur_refA_v1.parquet`). Journal de chaque run : `results/sim/S2_go*/run.log`.

---


## Diagnostic (sans verdict, ajouté à la main après la génération)

Source : `tools/go_diagnostic.py --run results/sim/S2_go/edges_hourly.parquet`, qui écrit `results/calibration/GO_provisoire_v1_diagnostic.json`. Mêmes jours, mêmes 29 séries et mêmes définitions que le verdict. Tous les chiffres sont calculés ici.

### 1. L'offre ne limite pas le débit (R1, confirmée par la mesure)
- **v/c sur les arêtes notées** (heures de pointe, moyenne des graines, 390 arêtes-heures) : v/c = débit simulé / (1 800 × voies × g/C du plan A).
  - Médiane 0,08 ; maximum 0,56 ; aucune arête-heure au-dessus de 0,9.
  - Le g/C du plan A n'est connu que sur 174 des 530 arêtes notées ; ailleurs on a pris g/C = 1.
  - Avec g/C = 0,5 partout, le maximum resterait sous 1,2 et la médiane sous 0,2.
- **Débit de saturation** : les sensibilités s = 1 150 et s = 2 000 (§ 4) ne changent rien, à ±0,2 pt près. Le débit simulé est fixé par la demande chargée, pas par le moteur ni par les feux.
- **États de trafic** : 97 % des station-heures simulées sont fluides, contre 73 % des observées (kappa 0,026).
- **Vitesse** : Edie donne 24,8 km/h sur le réseau, contre 9,6 km/h publiés. La fenêtre n'est pas la même (7-21 h) : comparaison sans verdict.
- **Conséquence** : ce GO provisoire juge la demande et l'affectation, pas le moteur.

### 2. M/C par série et par heure de pointe (moyenne des graines et des jours de calage)
| Série | 8 h | 9 h | 17 h | 18 h | 19 h | M moy. | C moy. | M/C | Jours (min) |
|---|---|---|---|---|---|---|---|---|---|
| 524 | 0,35 | 0,35 | 0,38 | 0,41 | 0,39 | 378 | 1 016 | 0,37 | 56 |
| 525 | 0,34 | 0,37 | 0,37 | 0,38 | 0,36 | 339 | 932 | 0,36 | 59 |
| 527 | 0,41 | 0,43 | 0,43 | 0,45 | 0,44 | 367 | 848 | 0,43 | 59 |
| 529 | 0,41 | 0,46 | 0,64 | 0,59 | 0,56 | 196 | 376 | 0,52 | 60 |
| 550 | 0,64 | 0,62 | 0,62 | 0,59 | 0,62 | 493 | 798 | 0,62 | 60 |
| 556 | 0,88 | 0,92 | 0,81 | 0,76 | 0,86 | 359 | 427 | 0,84 | 48 |
| 559 | 0,76 | 0,68 | 0,75 | 0,84 | 0,74 | 313 | 415 | 0,75 | 61 |
| 1248 | 0,13 | 0,12 | 0,09 | 0,08 | 0,10 | 51 | 512 | 0,10 | 59 |
| 1299 | 0,63 | 0,44 | 0,34 | 0,40 | 0,48 | 60 | 135 | 0,45 | 60 |
| 1306 | 0,65 | 0,57 | 0,52 | 0,49 | 0,59 | 230 | 414 | 0,56 | 6 |
| 1308 | 0,04 | 0,04 | 0,03 | 0,03 | 0,04 | 15 | 414 | 0,04 | 6 |
| 1309 | 1,02 | 1,21 | 1,28 | 0,91 | 1,14 | 426 | 386 | 1,10 | 61 |
| 1322 | 0,57 | 0,47 | 0,61 | 0,53 | 0,53 | 189 | 349 | 0,54 | 57 |
| 1324 | 0,40 | 0,35 | 0,34 | 0,38 | 0,34 | 140 | 387 | 0,36 | 29 |
| 1325 | 0,74 | 0,66 | 0,45 | 0,55 | 0,39 | 183 | 335 | 0,55 | 1 |
| 1334 | 2,08 | 2,08 | 2,23 | 2,39 | 2,34 | 791 | 357 | 2,22 | 59 |
| 1341 | 1,49 | 1,54 | 1,53 | 1,47 | 1,59 | 225 | 148 | 1,52 | 56 |
| 1345 | 0,78 | 0,91 | 0,46 | 0,47 | 0,52 | 112 | 193 | 0,58 | 57 |
| 1526 | 0,79 | 0,68 | 0,88 | 1,07 | 0,86 | 321 | 381 | 0,84 | 24 |
| 1547 | 0,42 | 0,42 | 0,56 | 0,53 | 0,49 | 276 | 577 | 0,48 | 60 |
| 1548 | 0,46 | 0,51 | 0,67 | 0,52 | 0,47 | 356 | 687 | 0,52 | 58 |
| 1554 | 0,75 | 0,65 | 0,78 | 1,27 | 0,89 | 329 | 394 | 0,83 | 6 |
| 1558 | 0,61 | 0,65 | 0,76 | 0,80 | 0,69 | 501 | 718 | 0,70 | 50 |
| 4947 | 0,39 | 0,50 | 0,49 | 0,35 | 0,43 | 239 | 558 | 0,43 | 47 |
| 4980 | 0,78 | 0,68 | 0,60 | 0,60 | 0,66 | 144 | 217 | 0,66 | 59 |
| 5024 | 0,27 | 0,22 | 0,21 | 0,22 | 0,23 | 67 | 289 | 0,23 | 58 |
| 6207 | 0,53 | 0,61 | 0,43 | 0,46 | 0,43 | 265 | 546 | 0,49 | 59 |
| 6208 | 0,80 | 0,76 | 0,76 | 0,87 | 0,76 | 354 | 448 | 0,79 | 60 |
| 6743 | n/d | n/d | n/d | n/d | n/d | 375 | aucune | n/d | 0 |

- **Déficit général** : il est uniforme d'une heure à l'autre et touche 22 des 28 séries mesurées (M/C < 0,8). M/C médian : 0,54.
- **Excès** : trois séries dépassent 1, à savoir 1334 (2,2), 1341 (1,5) et 1309 (1,1). Cause probable, non vérifiée : concentration des itinéraires (routage figé, pas de `--assign` en S2).
- **Couverture** : la série 6743 n'a aucune heure de pointe utilisable sur les jours de calage. Le verdict porte donc sur 28 séries mesurées, et non 29. La série 1325 n'a qu'un jour ; 1306, 1308 et 1554 en ont 6.
- **1306 et 1308** : une même mesure notée deux fois (preuve du validator, V-B1 : 144 heures identiques sur 144) ; leurs M diffèrent d'un facteur 15 (arcs 102 et 103-104). Variante sans 1308 : somme −39,4 à −40,7 %, GEH 19,5 % (en tête).
- **Incertitude d'appariement** (validator, R3) : le débit varie fortement le long de la chaîne pour 5024 (×66), 4947 (×18) et 1324 (×4). Avec l'arête au plus fort débit au lieu de la moyenne, la somme passe à −36,8 / −37,8 % et le GEH à 22,3 %. L'incertitude est d'environ 5 pts sur la somme.
- **R8** : aucune des 23 séries à plusieurs arêtes n'a deux arêtes de sens opposés (écart de cap > 135°, cap calculé sur les nœuds). La moyenne des arêtes n'est donc pas faussée d'un facteur 2 par une confusion de sens. Pour 1334, une somme des arêtes aggraverait l'écart.

### 3. Entrées sans capteur (a priori)
- **Volumes aux heures de pointe** (moyenne des 10 graines, bilans `bordure_s*.csv`) : 32 entrées a priori injectent 13 467 véhicules ; 6 entrées observées en injectent 9 136. Les entrées a priori portent 60 % des véhicules entrés par la bordure. Les entrées observées reçoivent leur M sans écrêtement (0 entrée-heure bornée).
- **Cause probable du déficit** : la demande a priori (eqasim × 2,356) et son affectation chargent trop peu le secteur, aux entrées sans capteur comme pour les origines intérieures.
- **Près des entrées observées** : les 7 séries situées à 3 arêtes au plus d'une entrée observée ne font pas mieux (GEH 17,7 %, contre 19,9 % pour le reste). Une part du déficit tient donc aussi à la répartition en aval de ces entrées. Ce point n'a pas été vérifié plus avant.
- **Ordre de grandeur** (sans verdict) : une correction bornée à +30 % (ROADMAP 5a, hors chemin du sprint) porterait au mieux le M/C médian de 0,54 à 0,71. Elle ne suffirait pas, seule, à passer sous le seuil de 10 %.

### 4. Sensibilités (étiquetées SENSIBILITÉ par `calib_report`, sans verdict)
| Run (10 graines) | Libellé produit | GEH < 5 par jour | Somme 8 / 9 / 17 / 18 / 19 h | GEH sur la moyenne des jours (information) |
|---|---|---|---|---|
| Officiel `S2_go` (référence A, s = 1 800) | NO-GO | 19,4 % | −41,5 / −42,1 / −41,4 / −41,4 / −42,4 % | 16,9 % |
| Référence C (feux reconstruits, sans `--signal-plans`) | SENSIBILITÉ (feux) | 11,6 % | −40,4 / −41,0 / −40,3 / −40,2 / −41,1 % | 9,9 % |
| `--border-k 2.3558` | SENSIBILITÉ (--border-k) | 17,1 % | −43,4 / −44,6 / −44,8 / −43,7 / −46,4 % | 16,6 % |
| `params_sens_offre_s1150_kcrit_refA.json` | SENSIBILITÉ (paramètres) | 19,4 % | −41,7 / −42,1 / −41,4 / −41,4 / −42,4 % | 16,9 % |
| `params_sens_offre_s2000_fhwa_ideal.json` | SENSIBILITÉ (paramètres) | 19,4 % | −41,5 / −42,1 / −41,4 / −41,4 / −42,4 % | 16,9 % |

Rapports : `results/calibration/S2_go_sens_{refC,borderk,s1150,s2000}/report_v1.md`. Aucune sensibilité ne renverse le résultat.

### 5. Ce qui a été essayé et ce qui ne l'a pas été
- **Essayé** : référence C, borne k sur la bordure, deux débits de saturation. L'écart bouge de 5 pts au plus (borne k : −46,4 % à 19 h).
- **Non essayé, volontairement** (aucun réglage après lecture du chiffre) : correction OD bornée (ROADMAP 5a), affectation dynamique en S2, plancher piéton, variante B des feux.

