# L2 — sensor_edges v2 (K3 intégré à `usable`), v1

Décision PM L2 : groupe en calage confirmé (18 chevauchements calage / hors calage tranchés : le groupe reste en calage, la copie hors calage est exclue).
Code : `pipeline/pipeline/sensor_edges_v2.py` ; test `tests/test_sensor_edges_v2.py` (2 ok) ; garde-fou `tests/test_matching.py` (« l'aval ne lit que usable », 33 tests verts avec ce lot, **sans modification**).
Commande : `cd pipeline && uv run --offline python -m pipeline.sensor_edges_v2` (code 0).
Entrées : `sensor_edges.parquet` (v1, SHA 1c6d8e13…1b81, **intact**, identique à `interim/sensor_edges_v1.parquet`) ; `doublons_k3.parquet` (règle K3_doublons_v2, calage lu via `splits_guard` lors de sa production ; ce module ne lit aucun split).
Sortie : `data/processed/sensor_edges_v2.parquet` (SHA fa88fcec…8f95), nouveau nom : le CLI refuse d'écraser l'entrée.

## Règle
Un représentant par groupe (meilleur statut puis plus petit iu_ac, tous `matched` et `usable` en v1) ; tout autre membre (doublon de calage, copie hors calage) : `usable = False` et `usable_sensibilite = False` (donc `usable` => `usable_sensibilite` conservé). Colonnes ajoutées : `usable_v1`, `usable_sensibilite_v1`, `k3_groupe`, `k3_role`, `k3_exclu`.
**Choix** : `observe` et `status` ne sont pas modifiés. Le garde-fou interdit à tout module hors `matching.py` de les manipuler, et `usable` est le seul filtre aval : l'« observe=false » des doublons est porté par `usable=false` + `k3_exclu` (les colonnes `observe_calage` / `observe_ecart` restent dans `doublons_k3.parquet`). Conséquence : en v2, `usable` n'est plus égal à `matched & observe` (c'est volontaire, `usable_v1` l'est).

## Chiffres (9 652 lignes station x arc)
| | v1 | v2 |
|---|---|---|
| lignes `usable` | 2 485 | 1 852 (−633) |
| stations permanentes `usable` | 876 | 650 (−226 = 208 doublons de calage + 18 copies hors calage) |
| arcs distincts `usable` | 2 387 | 1 797 |
| `usable_sensibilite` (lignes) | 2 656 | 1 958 |

Stations de calage : 701 -> 493 (−208) ; groupes de calage 158 ; 0 représentant non `usable` en v1.
Lignes exclues : doublon_calage 590 lignes / 208 stations ; copie_hors_calage 43 lignes / 18 stations.

## Anomalies / à vérifier
- 34 arcs d'une station exclue restent observés par une autre station `usable` (arc partagé) ; aucune somme par arc n'est faite en aval (règle CLAUDE.md), à vérifier au calage.
- Le fichier de splits n'est pas recalculé : `make_splits.py` lit les stations `usable` de v1 ; si on le rejouait sur v2 le split changerait (hash 3D002526…AF9F figé) : ne pas le faire sans PM.
- Les consommateurs (calage, H9, web_export…) lisent encore `sensor_edges.parquet` (v1) par défaut ; le basculement vers v2 (option `--sensors` ou renommage) est à décider : non fait. 
- Le test K3 sur la structure des arcs consécutifs (R1) n'est pas refait.
