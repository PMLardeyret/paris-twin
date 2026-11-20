# H validation v1 — validator, 2026-11-20 (consigné par project-manager)

**Verdict : SIGNÉ AVEC RÉSERVES. H1 AVEC RÉSERVES · H4 VALIDÉ · H5 AVEC RÉSERVES · H6 AVEC RÉSERVES. Bloquants : aucun.**

## H1 — P1H_aretes_courtes_v2
Rejoué (binaire reconstruit) : `ref` SHA `3a11d432…` = P1-G ; tableau §4 (n, q50, p = 0,0531 / 0,0575, anneaux distincts 4/8/5/7) ; demi-tours 33/107, 43/53, 33/140, nuit 0/159 ; 5 paires de Gravelle ; §5 (`ref_ms3` vidange 38,0 [34-41] contre 46,7 [45-49]) ; §6 (départ 5 h : 55 relevés contre 13, Edie 8,45 contre 12,05, 204 055 injectés). Tout concorde. Sabotage du plancher : les 3 tests de `h1_min_storage.rs` échouent.
Réserves :
1. Scripts et JSON de tableaux (`tabh.py`, `uturn.py`, `pairs.py`, `an_*.json`) dans un scratchpad non versionné. T1, `t1_ms3`, `t1_8h`, H2 avec T1 non rejoués (SHA `33623ca2…` absent des rapports).
2. §4 « Ce n'est pas un effet des arêtes courtes » contredit « absence de preuve » → « non démontré ».
3. « Aucune arête du secteur » est vide de sens (attribut `secteur` vide partout) ; par rapport à la fenêtre provisoire zone 1 : 0 arête d'anneau, distance min 980 m (`ref`) / 1 102 m (nuit).
4. Demandes utilisées : `splits_sha256 = null`, étiquetées « contaminé » ; rien de ces runs ne va vers une comparaison aux comptages.
5. Gridlock persistant (Edie en vidange 0,80-1,94 km/h, 22-26 % en route à 10 h) : règle 2 non satisfaite, diagnostic seulement.
6. Seuil 0,5 des arêtes chargées non balayé ; 3 graines sans IC ; H2 = 1 graine ; plancher MATSim sans source.
7. `calib_report` ignore `min_storage_veh`.

## H4 — parallélisme : VALIDÉ
Aucun code parallèle ajouté (diff `sim.rs` = `ring_log`). Paris 8-9 h + 1 h, graine 1, 2 itérations : SHA `e1f8bb9a…bdb7` identique à 1 fil (93,4 s) et 18 fils (26,6 s). Test 1/6 fils réel mais sur grille jouet ; équivalence Paris vérifiée une fois à la main. PERF.md cohérent.

## H5 — G6, G2, G5b : AVEC RÉSERVES
Rien installé ni téléchargé de `data/raw/`. G2 : borne basse p_guided « ~0,2 » sans source ni dérivation (0,73 × 0,88 mélange deux bases). G6 : ~10 Go (issue #374) vaut pour les départements 38/73/74, pas l'IDF ; 21,7 % non sourcé dans G6 (recalculé 0,2173 depuis V1.6_demande_v3). G5b : « rien téléchargé » contredit « notice PDF téléchargée » ; `opendata_txt_2025.zip` confirme la couverture 2025 (contenu à vérifier).

## H6 — calib_report : AVEC RÉSERVES
Corrigé : libellés tirés de la provenance v2 (start_h, hours, drain_h), figures et `metrics_<stem>.json` suffixés `_2`, `_3`… jamais écrasés (test octet par octet), garde-fou splits intact, `conftest.py` ne fait que rediriger vers des chemins absents. 189 tests, couverture 97 % / 88 %.
Réserves :
1. Libellés ambigus : « 7-8 h » pour une fenêtre 7-9 h, « 8-9 h, 17-19 h » vs « 7-21 h » ailleurs ; tests valident la forme ambiguë. **À corriger avant tout rapport destiné au mémoire.**
2. `min_storage_veh` absent du `mode`.
3. Seul `demand/provisional.parquet` accepté (runs T1 refusés).
4. `--force` écrase encore un rapport versionné (règle 10).
5. `drain_h` lu mais non utilisé.

## Questions de jury
Pourquoi 3 graines et une demande figée suffiraient-elles à écarter le stockage minimal ? Plancher de 3 véh. sur 15 m = 5 m/véh. contre 7,5 m : densité physique ? Pourquoi un départ à 7 h si 5 h donne 4× plus d'anneaux à 8 h ? Goulot nocturne de Daumesnil (756 véh/h à 1 h) réel ? Que vaut p_guided = 0,2 sans source ? D'où le trafic de transit aux portes (eqasim ne produit pas d'extra-IDF) ?
