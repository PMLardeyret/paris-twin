# L1 — Nombre de voies, v2 (remplace la lecture de v1 ; v1 du rapport conservée)

Décision PM (via coordinateur, suite à `docs/reports/L1_L4_H11_validation_v1.md`) : **la BD TOPO peut corriger OSM jusqu'à OSM + 1 là où OSM a une valeur**. Données seules, aucun run moteur.
Code : `pipeline/pipeline/voies_bdtopo.py` (`enrichir_v3`, `--regle v3`) ; test `test_enrichir_v3_corrige_osm_plafonne_a_plus_un` (6 tests du fichier verts, couverture du module ≥ 85 %).
Commande : `cd pipeline && uv run --offline python -m pipeline.voies_bdtopo --date 2026-11-21 --regle v3 --out ../data/processed/network_paris_v12c_v3.parquet` (code 0).
Sortie : `data/processed/network_paris_v12c_v3.parquet` (SHA d09e7638…1074). **v2 (`network_paris_v12c_v2.parquet`, SHA 6aed95dc…) et v1 (`network_paris_v12c.parquet`) conservées** ; le CLI refuse d'écraser v1 et v2.

## Règle v3
- trunk / primary / secondary / tertiary, valeur OSM + appariement BD TOPO `ok` : BD TOPO > OSM => `min(BD, OSM + 1)` (`osm_bdtopo`) ; BD TOPO <= OSM => OSM (`osm`), jamais en dessous d'OSM.
- Sans valeur OSM et appariement `ok` : valeur BD TOPO (`bdtopo`) ; classes ci-dessus **et `trunk_link`** (règle trunk, demandée).
- residential / living_street sans valeur OSM : 1 voie par sens (`regle_1_voie`). Autres classes : OSM conservé ; défaut sinon (`defaut`).

## Chiffres (22 594 arêtes)
| source_voies | arêtes | km |
|---|---|---|
| osm (inchangé) | 10 245 | 910 |
| osm_bdtopo (corrigé, +1 à +n plafonné) | 1 563 | 120 |
| bdtopo (sans valeur OSM) | 1 224 | 92 |
| regle_1_voie | 8 917 | 826 |
| defaut | 645 (2,9 %) | 48 |
- **Arêtes sans valeur OSM : 10 786** (corrige les « 9 583 » de v1 du rapport, erreur de ma part). Elles se répartissent en 8 917 règle, 1 224 BD TOPO, 645 défaut.
- **Le recul du défaut à 2,9 % vient surtout de l'étiquette** : les 8 917 `regle_1_voie` valaient déjà 1 (défaut de la classe) ; seules 1 224 arêtes reçoivent une vraie information BD TOPO (la part « sans valeur observée » reste à 10 786 − 1 224 = 9 562 arêtes, 42,3 %).
- Arêtes modifiées vs `network_paris.parquet` : **2 191** (+1 : 2 036 ; +2 : 83 ; +3 : 25 ; +4 : 7 ; +5 : 2 ; +7 : 2 ; −1 : 36). Voies-km : 2 759 -> **2 922 (+5,9 %)** (v1 de V1.2c : 3 180 ; v2 : 2 803).
- **BD TOPO contre OSM**, arêtes avec valeur OSM et appariement `ok` : 4 classes (7 299 arêtes) BD > OSM **21,4 %** (1 563), BD < OSM **10,1 %**, égal 68,5 % ; 169 des 1 563 sont plafonnées à OSM + 1 (BD > OSM + 1). Toutes classes (9 257) : > 24,0 %, < 8,8 %, = 67,2 %. Les 10,1 % où la BD TOPO est inférieure ne sont pas appliqués (OSM gardé).
- **trunk_link (67 arêtes au défaut dans le réseau d'origine, bretelles du périphérique)** : 21 reçoivent la valeur BD TOPO (règle trunk), **46 restent au défaut 2** (38 appariements `ambigu`, 8 `aucun`) : liste des edge_id : `trunk_link` avec `source_voies = 'defaut'` dans le parquet v3 (`pl.col("highway") == "trunk_link"`). Signalé : 21 `trunk_link` avec valeur OSM ont une BD TOPO supérieure, **non modifiés** (hors règle « trunk » car OSM non vide) ; à trancher.
- Reste au défaut hors trunk_link : unclassified 253, primary 69, secondary 109, tertiary 120, autres `_link` 48.

## H9 rejoué sur v3 (défaut inchangé)
`tools/h9_capacite.py --network data/processed/network_paris_v12c_v3.parquet`, sorties `results/audit/L1v3/` (CSV SHA e582df97…e3e9), code 0. Arêtes de calage dont le P99 observé dépasse la capacité : **8 / 1 934 (0,41 %)** (défaut 13 ; v1 et v2 : 8 ; sensibilité « couloir » 1,03 %). Seuil PM 10 % non atteint. Test unilatéral : plus de voies baisse mécaniquement les dépassements ; il ne valide pas la BD TOPO (accord seulement 67-68 % ; comptage de voies de bus ou de stationnement possible).

## Non vérifié
Aucun run moteur ; v3 non branché. Les 1 563 corrections ne sont pas vérifiées sur le terrain.
