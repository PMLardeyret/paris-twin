# P1 voies_generales v1 (A0, ADR-013 p.2, S10 v3 § 3.0)

Module `pipeline/pipeline/voies_generales.py`, tests `tests/test_voies_generales.py`. Règle a_bas de S7 § A (a) reprise à l'identique de `tools/s7_capacite.py` (copie des fonctions, non modifiées). Entrées : `network_paris_v12c_v3.parquet` (d09e7638…1074), `paris_highways.osm` (d0e78ae3…edb0, SOURCES.md). Sortie `data/processed/voies_generales_v1.parquet` (sha256 7c3e12c3…01d6), deux exécutions identiques (même SHA, stats identiques). Aucun comptage lu.

Chiffres (22 594 arêtes, 13 329 ways dont 12 207 trouvés dans l'extrait OSM) :
- voies_reservees_retirees 1 192 ; aucune_voie_reservee 18 418 ; etiquette_absente 1 908 (way du réseau absent de l'extrait OSM, inchangé) ; busway_lateral_ignore_a_bas 1 067 (`busway*=lane` sans liste explicite : hors a_bas, a_haut seulement) ; reservees_sans_effet 9 (lanes <= réservées : inchangé).
- `voies_gen` < `lanes` : 1 192 arêtes, 1 194 voies retirées.
- Secteur simulé : 58 arêtes sur 580, S7 a_bas : 58. Écart 0.
- À noter : 1 908 arêtes sans étiquette OSM, donc A0 ne peut rien y retirer ; à ne pas confondre avec « sans voie réservée ».

## 10 ways tirés (graine 20270101, parmi les ways dont une arête change) ; étiquettes OSM brutes utiles → (arête : lanes, retirées, voies_gen)
1. 4039498 : lanes=3, oneway, psv:lanes=yes|yes|designated, bus:lanes idem, bicycle:lanes idem, busway:right=lane → (422 : 3, 1, 2)
2. 19924554 : lanes=4, oneway, psv:lanes=designated|yes|yes|yes → (5007 : 4, 1, 3)
3. 35587980 : lanes=4, oneway, psv:lanes=designated|yes|yes|yes → (9675 : 4, 1, 3)
4. 41804912 : lanes=2, oneway, bus:lanes=yes|designated, psv:lanes idem, busway:right=lane → (10222 : 2, 1, 1)
5. 132318108 : lanes=2, oneway, bicycle:lanes=yes|designated, psv:lanes idem, busway:right=lane → (13606 : 2, 1, 1)
6. 537428565 : lanes=4 (double sens), bicycle:lanes:backward=yes|designated, psv:lanes:backward idem, busway:left=track → (17482 fwd : 2, 0, 2) ; (17483 bwd : 2, 1, 1)
7. 666871299 : lanes=2, oneway, psv:lanes=yes|designated, busway:right=lane → (18780 : 2, 1, 1)
8. 1063223356 : lanes=2, oneway, bicycle:lanes, bus:lanes, psv:lanes = yes|designated, busway:right=lane → (14485 : 2, 1, 1)
9. 1293355150 : lanes=3, oneway, psv/bus/bicycle:lanes=yes|yes|designated, busway:right=lane → (1714 : 3, 1, 2)
10. 1354164577 : lanes=2, oneway, lanes:psv=1, busway:right=lane → (22060 : 2, 1, 1)

Points à relire : 6 (la voie réservée n'est retirée que dans le sens backward ; le fwd garde ses 2 voies) ; 4, 5, 7, 8, 10 (routes à 2 voies dont une réservée : il reste 1 voie générale, plancher non atteint) ; 3 et 2 (voie réservée en position 0 : la position n'a pas d'effet sur le compte).
Stats complètes et échantillon : `data/processed/voies_generales_v1_stats.json`.
