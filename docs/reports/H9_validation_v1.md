# H9 validation v1 — validator, 2026-11-21 (consigné par project-manager)

**Verdict : SIGNÉ AVEC RÉSERVES, 0 bloquant pour H9.** R1 bloque toute validation sur stations tenues à l'écart tant qu'elle n'est pas instruite.

## Vérifié
- Script relancé : code 0 ; SHA identiques (CSV f2598f78…, JSON 865e25a4…, SVG bab90ee2…) ; pytest 210 (dont 7 H9), ruff propre.
- Aucune fuite : `splits_guard` seul ; 62 jours et 701 stations de calage ; 0/698 station hors calage ; test piège exclu.
- P99 recalculé (numpy) sur 18 arêtes : identique. g/C Webster réimplémenté depuis `signals.rs` sur 12 nœuds : écart de capacité 0,0 véh/h.
- Recalcul depuis le CSV : 13/1 934 (0,67 %) ; default 6/183, osm 7/1 751 ; 1 voie 10/667 ; à feu 13/664.
- Constante s = 1 800 = celle du moteur du run H8 (fixture `params_v1.json`, SHA 0e2d9d72…).

## Réserves
- **R1 (amont)** : séries en double réelles. Méthode du validator (empreinte exacte) : 93 groupes / 117 stations redondantes (rapport : 158 / 208, seuils non sourcés). 3 paires citées identiques à 100 % (1 475, 830, 785 h), `q_group` distincts, arêtes consécutives de même sens. Si un doublon chevauche calage et tenus à l'écart, le GEH tenu à l'écart n'est plus indépendant : **non vérifié**, à instruire (data-engineer) avant l'étape 7.
- **R2** : unité = arc OSM, pas mesure (698 stations sur 1 934 arêtes, pseudo-réplication). Niveau station : 1,86 % ; dédoublonné : 9/1 387. Citer 0,67 % avec ces variantes.
- **R3** : « non déclenché » ≠ « capacité validée » : test unilatéral (ratio médian 0,24), conditionné à 100 % par les y de Webster non sourcés, sans remontées de file, secteur vide, résidentiel quasi absent (49 arêtes). s ≤ 889 = ordre de grandeur.
- **R4** : `data/params.toml` sans `[supply]` ni `[signals]` : un résultat repose sur une fixture de test. PM doit verrouiller ces sections.
- **R5** : `results/` ignoré : JSON de provenance (17 Ko) à versionner ; CSV (650 Ko) : empreinte + commande dans le rapport.
- **R6** : commentaire « 75 arêtes partagées » → 60 (corrigé).
- Faiblesse du test piège : ne couvre pas une arête partagée entre station de calage et station tenue à l'écart.

## Questions de jury
Pourquoi des arcs OSM plutôt que des mesures indépendantes ? Comment savez-vous que la capacité n'est pas trop haute ? D'où viennent y = 0,30 / 0,35 ? Vos plis de validation contiennent-ils des jumeaux de stations de calage ?
