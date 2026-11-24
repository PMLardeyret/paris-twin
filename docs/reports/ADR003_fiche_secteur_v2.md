# Fiche secteur ADR-003 (Magenta) — v2, 24 nov. 2026

> v2 : scripts versés dans `tools/` (la v1 les citait dans un scratchpad) ; comptages manuels ajoutés au relevé (§ e) ; décisions PM du 24 nov. : option A + C (ADR-008), définition des arêtes de bordure acceptée sous réserve du validator. Chiffres inchangés par rapport à la v1 (non encore revalidés).

Tâche 2.5 (ADR-007 déc. 5), calibration-scientist. Lecture seule, aucun run. Fenêtre : L93 [652 500 ; 654 000[ × [6 862 750 ; 6 864 250[ ; point station = moyenne des milieux de ses arêtes (`pipeline/sectors.py`). Sources : `sensor_edges_v2`, `network_paris_v12c_v3`, `intersections(_v12c)`, `doublons_k3_paires`, `counts` (`data/processed/`). Plis lus **uniquement** par `splits_guard.restrict_stations/restrict_days` ; aucun identifiant de pli ou de station tenue ici. Scripts rejouables : `tools/fiche_secteur_1.py` (stations, K3, plis, bordure), `tools/fiche_secteur_2.py` (suite, charge `_1`), `tools/fiche_secteur_3.py` (re-tirage du pool intérieur, options A/B). Sauf mention, tout est « calculé ici ».

## (a) Stations usable — (b) après K3 et règle 200 m
| Étape | Effectif |
|---|---|
| usable + permanent + arête appariée, dans la fenêtre | **44** stations = 44 `iu_ac` (Paris : 650) |
| dont `observe=true` / `k3_exclu` / avec débit `usable` dans `counts` / dans la base des plis (`usable` v1) | 44 / 0 / 44 / 44 |
| paires K3 internes (séries identiques, jours de calage) | 12 paires ; groupes > 1 : 3, 3, 2 ×6 |
| **séries indépendantes après K3** | **34** |
| paires K3 vers des stations usable hors fenêtre | 3 (à 79, 276, 444 m) |
| groupes « même arête, arêtes inverses, milieux ≤ 200 m, K3 » (règle `tools/make_splits.py`, réseau v3) | **7** groupes : 27, 7, 6, 1, 1, 1, 1 |

## (c) Répartition par pli actuel (`splits_guard`)
Jours : 62 de calage (`restrict_days`, O5 v2) ; 41 hors calage = 103 − 62 (103 : docstring `make_splits.py`). Heures de pointe : 5 par station-jour.
| Catégorie | Calage | Hors calage (plis tenus) |
|---|---|---|
| 44 stations | 9 | 35 |
| sur une arête d'entrée (4) | 1 | 3 |
| intérieures, sorties comprises (40) | 8 | 32 |
Les 7 groupes 200 m sont purs (tout calage ou tout hors calage), conforme à la construction des plis. « Hors calage » = plis tenus à l'écart, présumé (les 44 sont dans la base des plis ; le garde-fou ne distingue pas un pli tenu d'une station hors split).

## (d) Arêtes de bordure (extrémités de géométrie de part et d'autre du bord ; 530 arêtes intérieures, 43,7 km)
| | Arêtes | Longueur | Avec station | Sans station |
|---|---|---|---|---|
| Entrée | 38 | 4 613 m | 7 (834 m) | 31 (3 779 m) : 21 residential, 3 living_street, 3 tertiary, 3 primary, 1 secondary |
| Sortie | 41 | 5 403 m | 4 (410 m) | 37 (4 993 m) |
Entrées observées : Voltaire, Réaumur, Parmentier, Magenta, Villette, République, Oberkampf ; 8 stations usable portent une arête d'entrée (4 parmi les 44, 4 dont le point tombe hors fenêtre). **Entrées primaires/secondaires sans station : Fbg Saint-Martin, Bd de Bonne-Nouvelle, un second arc du Bd de la Villette, Bd du Temple** : leur débit viendra de l'a priori, complété par les comptages manuels du relevé (§ e). Définition de la bordure : acceptée par PM le 24 nov. sous réserve du validator (aucune n'est fixée par V1.7).

## (e) Carrefours à feux
**75 confirmés** (`intersections.parquet`, fichier de `sectors.py` ; 4 `loin`). Version v12c : 76 (1 `loin`). Axe majeur, nœuds à feux (`intersections_v12c` × arêtes nommées) : Bd de Magenta 10 dans la fenêtre (16 sur tout Paris) ; Magenta ∪ Fbg Saint-Martin ∪ Bd de Strasbourg = **16, tous dans le secteur** : proposition de relevé (option B). Variante : Magenta entier (16, dont 6 hors secteur, inutiles au calage). Stations sur ces axes : Magenta 5, Fbg Saint-Martin 2, Strasbourg 2.
**Comptages manuels (PM, décision du 24 nov.)** : 15 min sur chacune des 4 entrées principales sans capteur (Fbg Saint-Martin, Bd de Bonne-Nouvelle, Bd de la Villette, Bd du Temple), le jour du relevé ; protocole du skill `field-survey`, tranche horaire de pointe notée, sens entrant seul. Ils servent à échelonner les entrées imposées (tâche 2.2), pas de cible de calage.

## (f) Proposition pour la décision 5 (retenue par PM : A + C, ADR-008)
**Avec 9 de calage, la validation n'est pas tenable** : 8 cibles intérieures en 4 groupes pour 530 arêtes (une station pèse 12,5 pts du critère GEH ≥ 70 %), et le groupe de 27 stations tenues est à 52 m d'une entrée observée (la validation lirait en partie un débit imposé).
Re-tirage dans le pool intérieur (40), règle 200 m : 7 groupes 25, 6, 5, 1, 1, 1, 1. Distance minimale à une arête d'entrée observée : 25 → 52 m ; 6 et 5 → 0 m (sens inverse d'une entrée) ; singletons → 55, 289, 456, 532 m. 2 paires K3 relient le pool à une station d'entrée.
- **Bordure (entrées imposées, jamais cibles)** : les 8 stations d'entrée, plus les stations du pool en paire K3 avec elles (2 paires).
- **Option A (retenue)** : tenues à l'écart = groupes à > 200 m de toute entrée observée = 3 singletons (règle déterministe, pas de tirage) ; calage ≈ 35 stations (≤ 34 séries après K3). Le critère « tenus à l'écart ≥ 60 % » est rapporté sur deux bases : 3 stations × 41 jours × 5 h = 615 heures-capteurs (spatial, faible) et les ≈ 35 cibles de calage × 41 jours hors calage × 5 h (≈ 7 175, temporel).
- Option B (non retenue) : tirage par graine parmi 25 sous-ensembles ; accepte la contiguïté 6/5 avec les entrées.
- **Option C (retenue, complément de A)** : test de transfert spatial sur le candidat 2 Concorde/Opéra (34 stations, 74 carrefours), paramètres de Magenta figés, sans recalage.
- Graine 20261127 : inutilisée (A est sans tirage).
Écrit par PM seul : `data/splits.json` (non touché).

## À contre-vérifier (validator)
Définition des arêtes de bordure ; 44 / 75 / 34 / 7 groupes rejoués ; absence de fuite (aucun identifiant tenu dans cette fiche) ; les 3 paires K3 hors fenêtre et le contrôle large de Paris ; la chaîne 200 m qui fusionne 27 stations (pool de 40 : 0 m → 28 groupes, 50 m → 22, 100 m → 9, 150 m → 8, 200 m → 7).
