# O5 v2 : ventilation des stations écartées dans la fenêtre Magenta

v1 conservé. Même fenêtre (652 500–654 000 ; 6 862 750–6 864 250), mêmes sources (`sensor_edges_v2`, `network_paris_v12c_v3`, `counts.parquet`). Accès aux splits uniquement via `splits_guard` (`restrict_stations`, `restrict_days`) ; aucun pli tenu lu ni listé.

## Les 44 de l'ADR
Ce sont des **stations** (iu_ac uniques : 44 stations = 44 iu_ac, 1 arête chacune dans la fenêtre), filtre `usable` + permanent + arête appariée. Toutes `observe=true`, aucune exclue K3 (k3_exclu = 0). Les 44 ont des observations dans `counts.parquet` (toutes dates). Aucune n'était donc déjà hors du jeu de calage pour cause de données manquantes.

## Ventilation des 35 écartées
| Cause | Effectif |
|---|---|
| (a) aucune observation (q ou k, usable) sur les jours d'apprentissage (62 jours de calage 2025) | 1 (43 stations sur 44 en ont ; min 162 lignes) |
| (b) sans arête appariée / observe=false / doublon K3 | 0 |
| (c) écartées par `splits_guard` (plis non retenus pour le calage) | 35 (dont possiblement la station de (a)) |

Calage utilisable : 9 stations (la station de (a) n'est pas parmi elles, ou l'est : le recouvrement n'est pas déterminable sans lister les plis). (a)+(b) n'expliquent pas l'écart ; c'est le split de stations.

## Contrôle global
Sur les 650 stations `usable` permanentes : 493 passent le filtre calage (76 %), 157 sont écartées (24 %, proche des ~20 % attendus pour les plis 4 et 7, ou plis plus stations non affectées). Dans la fenêtre : 9/44 (20 %). Le split n'est donc pas globalement déséquilibré : les plis 4 et 7 sont fortement concentrés spatialement dans Magenta (plis par blocs géographiques ?) ou les stations de la fenêtre sont absentes des plis. Le garde-fou ne permet pas de trancher ; **PM doit regarder la construction des plis (`tools/make_splits.py`)**.

Conclusion : 9 < 30, critère non atteint ; l'ADR-003 ne devrait pas être signé tel quel tant que ce point n'est pas éclairci (ou une autre fenêtre à tester sur les stations de calage).
