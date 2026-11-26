# P1 — Validation de la levée des réserves R-002, R-044, R-045, R-048 (v1)

validator, 2026-11-26 ; recopié par le project-manager (le validator est en lecture seule). Objet : `P1_reserves_v1.md`, `ADR003_fiche_secteur_v3.md`, `tools/p1_bordure_r3r4.py`, diff de `splits_guard.py`, `calib_report.py`, `tests/test_calib_report.py`.

```
VERDICT : SIGNÉ AVEC RÉSERVES
Bloquants (à corriger avant d'aller plus loin) :
- B1 : docs/reports/ADR003_fiche_secteur_v3.md § d (R5) et § f, et docs/reports/P1_reserves_v1.md § 2, contredisent ADR-008 tel que signé (432b0e1).
  La fiche écrit « validation temporelle 37 × 41 jours × 5 h = 7 585 ; les 41 jours incluent les 20 de réserve ».
  L'ADR signé dit 37 × 21 × 5 = 3 885, et les 20 jours de réserve restent intacts jusqu'à l'évaluation finale.
  Le fichier signé contient bien les lots calage 62, validation 21, réserve 20.
  R5 doit dire « entrées observées imposées les 21 jours de validation ». C'est un chiffre : la correction repasse par moi.
Réserves (à documenter dans le mémoire) :
- R-002 : la v4 de N3 se contredit. L'en-tête dit la veille « établie » ; les l. 7 et 10 disent « non vérifiée dans les journaux Windows » et « mise en veille probable ». Correction de rédaction, sans nouvelle relecture.
- R-045 (reste ouvert) : l'extension de verif_fuite_split.py n'est pas traitée. PM doit reformuler la réserve ou la faire traiter (il y a maintenant 4 plis tenus : 4, 7, 13, 14).
- N1 : la définition des entrées dépend de la source des coordonnées.
  4 642 arêtes ont une extrémité de géométrie à plus de 1 m de son nœud network_nodes (jusqu'à 29 m).
  Entrées par géométrie : 38. Entrées par nœuds : 40 (différence symétrique de 2 arêtes, toutes deux portant une station).
  Effet sur les rôles : entrées 8 → 9, bordure 10 → 11 (station ajoutée hors fenêtre) ; fenêtre, pool, calage et tenues inchangés.
  Le mode secteur du moteur, qui n'est pas encore codé (frozen.rs = P4), doit imposer exactement la définition de la fiche, ou bien re-mesurer.
- N2 : splits_guard._plis_bordure lit la bordure par le préfixe « secteur : bordure ». Il échoue de façon explicite s'il n'y a aucun libellé, mais il est silencieux si l'un de plusieurs plis de bordure est mal libellé.
  La clé explicite stations.plis_bordure est déjà prise en charge et prioritaire, mais rien ne vérifie qu'elle concorde avec le libellé. À PM au prochain fichier de splits.
  Les tests recopient les libellés à la main au lieu de prendre la sortie de make_splits_adr008.
- N3 (ADR, à PM) : le § 3 d'ADR-008 se contredit (« 41 jours hors calage (37 × 21 × 5 = 3 885) … consomme ce lot »). La base spatiale « 1 × 41 × 5 = 205 » lit les jours de réserve. Il faut un amendement de PM.
- N4 : 728 et 126 sont des effectifs du fichier de splits. Effectivement notables (usable, permanentes, appariées en v2) : calage 520, tenues 114, bordure 10, hors score 6. Les rapports doivent publier la base effective.
- N5 : avant l'étape 7, il faut une restriction aux 21 jours de validation dans splits_guard et le branchement de score_stations("tenues"). Aujourd'hui, restrict_days ne connaît que le calage.
- N6 (procédure, à PM) : l'incident de hook du producteur a été contourné en lisant le fichier avec Read, contrairement à la règle du DEC-log du 24 nov. Je n'ai été bloqué par aucun hook.
- R9 (ADR-008 renvoie à ADR008_splits_v1) : relève de PM, non traité.
Vérifié par moi (commandes relancées, chiffres recalculés) :
- `uv run python ../tools/p1_bordure_r3r4.py` : code 0. Sorties identiques au rapport : 1 829/1 829 observe, 650 stations, 38 entrées dont 7 avec station, rôles 44/8/40/2/10/3/35, 0 traversante, 0 changement.
- Recodage indépendant, sans make_splits_adr008 ni shapely : découpage de Liang-Barsky par segment. Résultat : 0 traversante, 580 arêtes coupant la fenêtre, 38 entrées, 41 sorties, 0 arête intérieur-extérieur-intérieur.
- R3 : sur tout sensor_edges_v2, usable ⇒ observe (1 852/1 852, toutes natures). 8 stations d'entrée, toutes observe.
- R6, recompté seul : 46 paires, 27 stations de la fenêtre, 35 externes distinctes. 3 vers usable (2 hors score, 1 bordure), 43 vers non usable (0 usable d'une autre nature), dont 10 k3_exclu (10 stations distinctes).
- K3, Paris entier : 14 paires visible↔tenue notée, mais aucune tenue usable en v2, donc jamais notée.
- score_scope sur le fichier signé : 728/126/10/12, intersections nulles. Plis : 37/10/1/12 ; total 876 ; visibles 738 ; tenus 4+7+13+14 = 138. SHA 0f93cc6a…c8b4.
- tools/fiche_secteur_1.py rejoué : 44/44, calage 43 / hors calage 1, K3 12 internes / 46 externes / 27, 530 arêtes, 38 entrées (7 avec station), 8 stations d'entrée dont 4 dans les 44.
- Liens à 200 m tenue↔visible (milieux v2) : 2 paires sur 1 tenue (= V-R4). Même arête ou arête inverse : 0.
- pytest test_calib_report : 83 passed, code 0. Sous-ensemble splits (5 fichiers) : 121 passed, code 0. ruff check et format : propres.
- R-002 : `git diff 64e04f1 HEAD` et `git diff HEAD` sur N3 v2 sont vides ; v1 à v3 ont été commités dans 64e04f1, la v4 dans 6a230d3.
- Non vérifié : la suite complète (292 tests, 441 s), non relancée.
Questions qu'un jury poserait sur ce résultat :
- Votre validation temporelle impose les débits d'entrée observés le jour même : que mesure-t-elle au-delà de la propagation interne ?
- Une entrée n'existe que selon la coordonnée de nœud choisie (38 ou 40) : pourquoi la bordure serait-elle robuste ?
- 27 des 44 séries du secteur ont une jumelle exacte ailleurs : combien de mesures indépendantes calez-vous vraiment ?
- Avec une seule station tenue dans le secteur (205 h-capteurs), quelle puissance a la validation spatiale ?
- Les 20 jours de réserve sont-ils réellement intacts, alors que l'ADR et la fiche disent l'inverse l'un de l'autre ?
```

## Seconde lecture (26 nov., B1)
Fiche v3 l. 48 et 59, P1_reserves_v1 l. 23 relues : 21 jours, 37 × 21 × 5 = 3 885 h-capteurs, réserve intacte ; calcul juste. **B1 levé.** Reste : l. 59 garde la base spatiale 1 × 41 × 5 = 205, qui contredit « réserve intacte » ; vient d'ADR-008, amendement de PM (N3). **Verdict global : SIGNÉ AVEC RÉSERVES, aucun bloquant.**

Verdicts par réserve : R-002 levée (réserve de rédaction sur N3 v4) ; R-044 levée ; R-045 partiellement levée (extension de `verif_fuite_split.py` non faite) ; R-048 levée avec réserves (R5 dépend de B1, R9 à PM).
