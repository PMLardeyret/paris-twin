# L2 — sensor_edges v2 : rapport révisé (v3 du rapport ; `L2_sensor_edges_v2.md` conservé)

Corrections suite à `docs/reports/L1_L4_H11_validation_v1.md`. Le fichier `data/processed/sensor_edges_v2.parquet` est inchangé (SHA fa88fcec…8f95) ; code `pipeline/pipeline/sensor_edges_v2.py`, tests `tests/test_sensor_edges_v2.py` ; garde-fou `tests/test_matching.py` valide sans modification.

## Corrections
1. **SHA de v1** : `1c6d8e1330c3961e94c13df6e7c1313b4541d05957ef89892da503036fc1eb81` (finit par **eb81**, pas 1b81). v1 est `data/processed/sensor_edges.parquet`, identique à la copie `data/processed/interim/sensor_edges_v1.parquet` (même SHA) ; v1 est donc conservée à ces deux chemins (et non à la racine de `data/processed` seulement).
2. **« usable ⇒ usable_sensibilite » est faux dans les données** (je l'avais écrit à tort) : lignes `usable` et non `usable_sensibilite` : **43 en v1 (17 stations, toutes permanentes `matched`)**, **31 en v2 (12 stations)**. Cet écart existe déjà en v1 (la règle assouplie choisit un autre représentant) ; v2 ne le crée pas. `usable` reste le seul filtre aval ; `usable_sensibilite` ne doit pas être lu comme un sur-ensemble.
3. **Arcs : permanents vs totaux.** Arcs distincts `usable` permanents : 2 387 (v1) -> 1 797 (v2) ; avec les 23 arcs multimodaux (`kind` multimodal, inchangés) : 2 399 -> 1 811. Lignes `usable` : permanentes 2 462 -> 1 829, multimodales 23 -> 23, total 2 485 -> 1 852. Stations permanentes `usable` : 876 -> 650.

## Impact sur l'évaluation tenue à l'écart (critère GEH < 5 >= 60 %)
Stations `usable` hors calage (lues via `splits_guard.calage_scope`, qui ne sépare pas plis tenus à l'écart et réserve) : **175 en v1 -> 157 en v2 (−18, −10,3 %)** ; stations de calage 701 -> 493 (−208). Les 18 retirées sont des copies exactes (règle K3) de stations de calage : les garder aurait compté deux fois la même série, et surtout évalué un modèle calé sur la station jumelle. Conséquences : le critère « >= 60 % des heures-capteurs » repose sur 157 stations (au lieu de 175) ; sa précision statistique baisse un peu, mais il ne contient plus de fuite par duplication. Le critère n'a pas été recalculé (aucun calage fait).

## Inchangé / à vérifier
34 arcs d'une station exclue restent observés par une autre station `usable` ; consommateurs encore branchés sur v1 ; `make_splits.py` ne doit pas être rejoué sur v2 (hash du split figé).
