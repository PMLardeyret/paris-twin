# S11 : a priori v3, § 10.1 pt 3 (run `--border-only`, audit des feux, ū), v1

2 janv. 2027, calibration-scientist. Ce rapport couvre le protocole v3 signé (S10_protocole_go_v3_v3, § 1, § 6, § 9.1 E6, § 10.1 pt 3, et l'ajout daté du 2 janv., pt 1). Aucun estimateur n'a été lancé (ni A, ni B, ni C), aucun comptage lu, aucune station ni aucun jour tenus à l'écart touchés. Aucun fichier suivi n'a été modifié, rien n'a été commité. Tous les chiffres sont calculés ici.

## Binaire et commandes
- Moteur reconstruit depuis `engine/` au HEAD 43e53a0 (audit corrigé en 153d0ec). SHA-256 : `d9aafad7c05ca0860d20a497efcb8f8d4925a2506a54437b4e15aaa05b37cd39`, égal à PERF.md. Copie exécutée : `results/sim/V3_apriori/cli`, même SHA-256.
- Run a priori, lancé depuis la racine du dépôt : `/usr/bin/time -v results/sim/V3_apriori/cli --network data/processed/network_paris_v12c_v3.parquet --nodes data/processed/network_nodes.parquet --intersections data/processed/intersections_v12c.parquet --params data/processed/params.json --trips demand/provisional_couches_v2.parquet --signal-plans data/processed/feux_secteur_refA_v3.parquet --sector-edges data/processed/secteur_magenta_simule_v1.parquet --border-flows data/processed/bordure_magenta_v3.parquet --static-assign --bpr-alpha 0.15 --bpr-beta 4 --bpr-source "BPR 1964, signes PM : ADR-010 p.25" --border-only --start-h 6 --hours 14 --drain-h 1 --seeds 1,2,3,4,5,6,7,8,9,10 --out results/sim/V3_apriori/edges_hourly.parquet`. C'est la commande de S6_bordure_v2 (son `run.log`), avec le binaire copié. Sortie : 0 ; mur 5 min 31,97 s.
- Audit : `results/sim/V3_apriori/cli --network data/processed/network_paris_v12c_v3.parquet --nodes data/processed/network_nodes.parquet --intersections data/processed/intersections_v12c.parquet --params data/processed/params.json --signal-plans data/processed/feux_secteur_refA_v3.parquet --signals-audit results/sim/V3_apriori/signals_audit_refA.csv --out results/sim/V3_apriori/audit_feux/sans_sortie.parquet`. L'audit est lancé seul, sans demande. Il compte 5 059 approches et 2 126 plans, dont 92 de `reference_synthetique_A`. Les 214 lignes des 92 nœuds refA portent le `cycle_s` du fichier refA (214 sur 214).
- ū : depuis `pipeline/`, `uv run python -m pipeline.ubar_v3 --incidence ../results/sim/V3_apriori/incidence.parquet --proposition ../docs/params_proposal.toml --out ../data/processed/offre_v3_ubar.json`. La proposition est au commit `659e0deed2ef7896d7651d3f2d89b69342278174` (dernier commit du fichier, arbre propre).

## SHA-256
- Entrées (provenance du run, identiques à S6_bordure_v2) :
  - réseau `d09e763889e82f15e17561d7feae7508b6f0a34a4421507750a8af8c91bf1074` ; nœuds `45408912c054fe7012088c3d5dac558c8c39672a48b6336e85c006b497c39ded` ;
  - intersections `ad1467d2c48970aa7b3bfc0b1d6a4b4f14f97fac2ec995f1bf8b282edfcb0272` ; `params.json` `4231960df745b5c2de345db231a76fd3e3f3947ee5ce7f13cdb066bda24b937b` ;
  - demande `c52027fd7dab4ae7d79c2a8e71156e2225b395f5889cb6d02e700e484850bbec` ; feux refA `8c9689845b5fbd7e7098531a0569ccc3649ebb5e65e6579ecc1a5144411efc24` ;
  - secteur `aaf8fc4fb8a842e813511e7a3b8707d7073a60952fc87372cf50a191331f004b` ; bordure `42c163dd65eab30d76a00b79bb7be3ce957a7966dec090bbfdd6744decd547ea` ;
  - demi-tours `003c6d0b5020aa90b86f37922c38a2cfa22d4f6479b188aa7623c0423d248fbc`.
- Sorties : incidence `04de981505ab74b85a4689389dbdda308948a18a634e15b61a14836db7e64239` (1 467 391 lignes, égale à celle du run E6 de PERF.md) ; audit `4f39531c7d692aeca4a54a447f28e66021c92d1aaf49ff6068dba0eaada6a06e` ;
  fichier de ū `f335a6bb10e60196a0272dec927978f75fc3a30efedaad84630e4a69f1474349` ; proposition `d0b1427c52f58b141caf79273bbf82a67be5d9291d725357704d69e44db23992`.

## Contrôle 2 (fichiers a priori contre `results/sim/S6_bordure_v2/`)
Réussi. Identiques octet à octet : les 10 `bordure_s*.csv`, les 10 `affectation_statique_discret_s*.json` et `affectation_statique_flux.parquet`. Hors motif, `affectation_statique.json` ne diffère que par les temps de mur (`secs`, `mur_s`). La provenance ne diffère que par le bloc `incidence`.
U-R1 : les graines de l'incidence sont {1, …, 10}. Ce sont les `seeds` de la provenance et celles des 10 bilans `bordure_s1` à `bordure_s10` contrôlés ci-dessus.

## ū (règle du 2 janv., pt 1)
- ū = **0,968458566319**. Repère, sans seuil : 0,9639 sur la demande entière.
- N_c (h_entree 6 à 19, 10 graines, toutes sources) : bus 325 360 ; car 5 424 995 ; hgv 331 464 ; motorcycle 1 978 259 ; taxi 669 149 ; van 1 806 296. Total 10 535 523. Aucune ligne hors fenêtre, aucune classe hors table.
- Variante « bordure, une fois » (lignes `edge_id` = `source`), publiée sans usage : ū = 0,970637886901. N_c : bus 15 905 ; car 263 485 ; hgv 16 210 ; motorcycle 94 146 ; taxi 32 254 ; van 87 432. Total 509 432, égal à Σ R des bilans ci-dessous.

## Part des départs nés sur une entrée
Source : 10 bilans a priori, heures 6 à 19, colonnes `reserve` (R) et `origine` (O) seules, P = R + O. Détail par entrée : `results/sim/V3_apriori/part_origine_entrees.csv` (`c1488171d265a33ce04ddf00e34835572830b78abf719845e68202a6fe13f75f`).
- Total sur les 38 entrées : Σ O ÷ Σ P = 14 630 ÷ 524 062 = **0,027917**.
- Σ O ÷ Σ P par entrée : 1873 : 0,2233 ; 1897 : 0,4188 ; 1910 : 0,2553 ; 3372 : 0,2203 ; 3619 : 0,0290 ; 3655 : 0,0015 ; 4142 : 0,1187 ; 4608 : 0,0493 ; 5947 : 0,0109 ; 8310 : 0,2721 ; 9298 : 0,0477 ; 9337 : 0,0046 ; 10450 : 0,1421 ; 10467 : 0,0049 ; 10490 : 0,0321 ; 10643 : 0,0235 ; 10681 : 0,3071 ; 10697 : 0,0498 ; 10704 : 0,4124 ;
  11449 : 0,4146 ; 11484 : 0,0269 ; 11650 : 0,0660 ; 12136 : 0,0126 ; 13325 : 0,0549 ; 13604 : 0,4495 ; 15029 : 0,4149 ; 15725 : 0,0327 ; 16423 : 0,1905 ; 17257 : 0,0070 ; 18488 : 0,0257 ; 19475 : 0,0164 ; 19674 : 0,4407 ; 20155 : 0,0460 ; 20807 : 0,2615 ; 20858 : 0,0284 ; 21288 : 0,0842 ; 21614 : 0,0390 ; 21615 : 0,0056.

## Temps
- Run : 5 min 31,97 s de mur, 20 fils, 1,79 h-cœur (6 441,71 s user et 2,88 s sys), pic 2,0 Go. L'affectation statique prend 322,7 s (S6 : 340,9 s).
- Audit seul : moins d'une seconde.
