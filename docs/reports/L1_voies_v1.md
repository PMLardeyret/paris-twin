# L1 — Nombre de voies : règle OSM prioritaire (v1)

Décision PM L1 (`docs/decisions/DEC-log.md`). Données seules, aucun run moteur. Code : `pipeline/pipeline/voies_bdtopo.py` (`enrichir_l1`, `accord_osm`, option `--regle l1`), test `tests/test_voies_bdtopo.py::test_enrichir_l1_classes_et_regle`.
Commande : `cd pipeline && uv run --offline python -m pipeline.voies_bdtopo --date 2026-11-21 --regle l1 --reuse-appariement --out ../data/processed/network_paris_v12c_v2.parquet` (code 0). Appariement BD TOPO réutilisé tel quel (`bdtopo_appariement_v12c.parquet`).
Sortie : `data/processed/network_paris_v12c_v2.parquet` (SHA 6aed95dc…8b22). **Ancienne version conservée** : `network_paris_v12c.parquet` (SHA 98a0a719…8abb) et `network_paris.parquet` intacts ; le CLI refuse d'écraser le nom v1 en mode `l1`. Colonne `source_voies` = osm / regle_1_voie / bdtopo / defaut.

## Règle appliquée
1. Valeur OSM présente : conservée. La BD TOPO ne la modifie jamais, donc « jamais au-delà de OSM + 1 » est vrai par construction (interprétation de ma part : voir « Choix »).
2. Sans valeur OSM, `residential` et `living_street` : 1 voie par sens (`regle_1_voie`).
3. Sans valeur OSM, `trunk`, `primary`, `secondary`, `tertiary` (hors `_link`) et appariement BD TOPO `ok` : valeur BD TOPO (`bdtopo`).
4. Sinon : défaut par classe (`defaut`).

## Résultats (22 594 arêtes)
| source_voies | arêtes | % | km |
|---|---|---|---|
| osm | 11 808 | 52,3 | 1 030 |
| regle_1_voie (residential / living_street) | 8 917 | 39,5 | 826 |
| bdtopo (primary 195, secondary 340, tertiary 668) | 1 203 | 5,3 | 91 |
| **defaut** | **666** | **2,9** | 50 |

- **Part par défaut : 2,9 % (cible < 10 % atteinte).** Réserve de lecture : `regle_1_voie` vaut le défaut précédent (1) mais devient une règle décidée, plus un « défaut » ; les arêtes sans valeur OSM sont donc 9 583 (42,4 %) dont 93 % en règle. Reste en défaut : unclassified 253, `_link` 115, primary 69, secondary 109, tertiary 120 (BD TOPO aucun / ambigu / sans voies ; 3 sans voies).
- **Arêtes modifiées** : 622 vs `network_paris` d'origine (+1 : 472, +2 : 82, +3 : 25, +4 : 6, +5 : 2, +7 : 2 ; −1 : 33) ; 3 892 vs v12c v1 (essentiellement residential / living_street ramenées à 1 voie, plus les `_link` et unclassified revenus au défaut). Voies-km : 2 759 (origine) ; 3 180 (v12c v1) ; **2 803 (v2)**, soit +1,6 % contre +15 % en v1.
- **Accord BD TOPO / OSM** (arêtes avec valeur OSM ET appariement `ok`, diagnostic seulement, la BD TOPO n'écrase rien) : 4 classes autorisées, 7 299 arêtes, **accord 68,5 %** ; BD TOPO supérieure 1 563, inférieure 734 ; **BD > OSM + 1 : 169** (le plafond aurait joué sur ces cas si la BD TOPO avait pu corriger OSM). Residential/living_street : 1 634 arêtes, accord de la BD TOPO avec OSM 61,6 % ; 222 de ces arêtes ont une valeur OSM ≠ 1 (conservée). Détail par classe : `accord_osm()`.
- Note : le recomptage v1 (7,7 % défaut, accord 67 %) portait sur toutes les classes ; l'accord n'est pas directement comparable.

## H9 rejoué (sensibilité ; défaut inchangé)
`tools/h9_capacite.py --network data/processed/network_paris_v12c_v2.parquet` avec sorties sous `results/audit/L1/` (CSV SHA 42aea8da…b20), code 0. Les entrées par défaut (`network_paris.parquet`, CSV de référence H9 v1) ne sont pas touchées.
Arêtes dont le P99 observé dépasse la capacité : **8 / 1 934 (0,41 %)** (v12c v1 : 8 ; défaut : 13 ; seuil PM 10 %). Les arêtes à valeur par défaut : 1 / 183. Même réserve que V1.2c : test unilatéral, une baisse est attendue quand on ajoute des voies.

## Choix faits sans PM
- « Sans dépasser OSM + 1 » : lu comme « OSM prioritaire, la BD TOPO ne corrige jamais une valeur OSM » (cas 1). Si PM voulait au contraire que la BD TOPO puisse relever OSM d'au plus 1, 1 563 arêtes seraient concernées (dont 169 plafonnées) : dis-le et je bascule.
- `_link` exclus des classes BD TOPO (la décision cite les 4 classes sans suffixe) : 115 arêtes de bretelles restent au défaut.
- Étiquette séparée `regle_1_voie` pour residential/living_street sans valeur OSM.

## Non vérifié
Aucun run moteur ; le réseau v2 n'est pas branché (L6). Fidélité des voies BD TOPO au terrain non vérifiée (bus, stationnement possibles).
