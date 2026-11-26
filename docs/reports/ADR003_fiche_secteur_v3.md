# Fiche secteur ADR-003 (Magenta) — v3, 26 nov. 2026

> v3 (tâche P1-réserves, calibration-scientist) : corrige les descriptions relevées par le validator (`docs/reports/ADR008_validation_v1.md` R5-R7) et ajoute la mesure de R3/R4. v1 et v2 restent intouchées (règle 10). **Aucun chiffre de structure ne change** : 44 / 34 / 7 groupes / 530 arêtes / 38 entrées / 75 carrefours, rejoués le 26 nov. par `tools/fiche_secteur_1.py` et `_2.py` (code 0). Seul le § c dépend du fichier de splits (voir la note du § c). Détail de la tâche : `docs/reports/P1_reserves_v1.md`.

Tâche 2.5 (ADR-007 déc. 5). Lecture seule, aucun run. Fenêtre : L93 [652 500 ; 654 000[ × [6 862 750 ; 6 864 250[ ; point station = moyenne des milieux de ses arêtes (`pipeline/sectors.py`). Sources : `sensor_edges_v2`, `network_paris_v12c_v3`, `intersections(_v12c)`, `doublons_k3_paires`, `counts` (`data/processed/`). Plis lus **uniquement** via `splits_guard` ; aucun identifiant de pli ou de station tenue ici. Scripts rejouables (depuis `pipeline/` : `uv run python ../tools/<script>`) :
- `tools/fiche_secteur_1.py` : stations, K3, groupes 200 m, répartition par pli, arêtes de bordure (§ a-d) ;
- `tools/fiche_secteur_2.py` (charge `_1`) : distances des paires K3 externes, chaîne 0-200 m, **re-tirage du pool intérieur** (groupes, distance aux entrées, paires K3 entrée-pool) (§ b, f) ;
- `tools/fiche_secteur_3.py` : **carrefours à feux et nœuds par axe** (Magenta, Fbg Saint-Martin, Strasbourg ; § e). *(La v2 le décrivait à tort comme « re-tirage du pool » : R7.)*
- `tools/p1_bordure_r3r4.py` (nouveau) : effet d'un filtre `observe` sur la bordure et arêtes traversant la fenêtre (§ d).
Sauf mention, tout est « calculé ici ».

## (a) Stations usable — (b) après K3 et règle 200 m
| Étape | Effectif |
|---|---|
| usable + permanent + arête appariée, dans la fenêtre | **44** stations = 44 `iu_ac` (Paris : 650) |
| dont `observe=true` / `k3_exclu` / avec débit `usable` dans `counts` / dans la base des plis (`usable` v1) | 44 / 0 / 44 / 44 |
| paires K3 internes (séries identiques, jours de calage) | 12 paires ; groupes > 1 : 3, 3, 2 ×6 |
| **séries indépendantes après K3** | **34** |
| paires K3 entre une station de la fenêtre et une station hors fenêtre (R6) | **46** paires, 27 stations de la fenêtre concernées, 35 stations externes distinctes. **Dont 3** vers une station externe *usable, permanente, appariée* (filtre `pts` de `fiche_secteur_1.py` ; à 79, 276, 444 m) ; les **43** autres vers des stations non `usable` dans `sensor_edges_v2` (dont 10 `k3_exclu`) |
| groupes « même arête, arêtes inverses, milieux ≤ 200 m, K3 » (règle `tools/make_splits.py`, réseau v3) | **7** groupes : 27, 7, 6, 1, 1, 1, 1 |

R6 : la v2 écrivait « paires K3 vers hors fenêtre : 3 » sans préciser le filtre ; le script imprime 46 (toutes les paires) et `fiche_secteur_2.py` ne mesure la distance que des 3 dont l'autre extrémité est usable. Les 43 paires vers des stations non usable n'entrent dans aucun calage ni score (ces stations ne sont pas comparées) ; elles n'ouvrent donc pas de fuite, mais elles disent que 27 des 44 séries ont une jumelle exacte ailleurs.

## (c) Répartition par pli
**Note v3** : ce tableau a été calculé le 24 nov. avec le fichier de splits **antérieur** à ADR-008 (SHA 3d002526…af9f, consigné dans `provenance_adr008.ancien_splits_sha256`). Rejoué le 26 nov. avec le fichier signé (v3, SHA 0f93cc6a…c8b4), `fiche_secteur_1.py` imprime **43 visibles / 1 hors calage** : c'est l'effet attendu d'ADR-008 (fenêtre sortie des plis 1-10 ; dans la fenêtre : 37 calage (pli 11) + 6 bordure (4 d'entrée + 2 en chaîne K3) visibles, 1 tenue propre (pli 13) ; plis 11/12/13/14 = 37/10/1/12, `ADR008_validation_v2.md` § 3), pas une dérive des données. Les rôles ADR-008 sont dans `docs/reports/ADR008_splits_v3.md`.

Ancien fichier (historique, base de la décision) — jours : 62 de calage (`restrict_days`, O5 v2) ; 41 hors calage = 103 − 62 (103 : docstring `make_splits.py`). Heures de pointe : 5 par station-jour.
| Catégorie | Calage | Hors calage (plis tenus) |
|---|---|---|
| 44 stations | 9 | 35 |
| sur une arête d'entrée (4) | 1 | 3 |
| intérieures, sorties comprises (40) | 8 | 32 |
Les 7 groupes 200 m étaient purs (tout calage ou tout hors calage), conforme à la construction des plis.

## (d) Arêtes de bordure (extrémités de géométrie de part et d'autre du bord ; 530 arêtes intérieures, 43,7 km)
| | Arêtes | Longueur | Avec station | Sans station |
|---|---|---|---|---|
| Entrée | 38 | 4 613 m | 7 (834 m) | 31 (3 779 m) : 21 residential, 3 living_street, 3 tertiary, 3 primary, 1 secondary |
| Sortie | 41 | 5 403 m | 4 (410 m) | 37 (4 993 m) |
Entrées observées : Voltaire, Réaumur, Parmentier, Magenta, Villette, République, Oberkampf ; 8 stations usable portent une arête d'entrée (4 parmi les 44, 4 dont le point tombe hors fenêtre). **Entrées primaires/secondaires sans station : Fbg Saint-Martin, Bd de Bonne-Nouvelle, un second arc du Bd de la Villette, Bd du Temple** : leur débit viendra de l'a priori, complété par les comptages manuels du relevé (§ e).

**R3 — filtre `observe` (mesuré, `tools/p1_bordure_r3r4.py`)** : effet **nul**. Sur `sensor_edges_v2`, les 1 829 lignes station-arête *usable, permanentes, appariées* (650 stations) ont toutes `observe=true` : `usable` implique `observe` dans cette base. Arêtes d'entrée avec station : 7 sans filtre, 7 avec ; rôles de la règle A (fenêtre 44, entrées 8, pool 40, K3-bordure 2, bordure 10, tenues 3, calage 35) : 0 entrée, 0 sortie. `obs_edges` (fiche_1 l. 171) reste inutilisé ; le filtre est redondant tant que cette implication tient.

**R4 — arêtes traversantes (mesuré)** : **0** arête dont l'origine et l'extrémité sont hors fenêtre et dont la géométrie coupe le carré (shapely, longueur d'intersection > 0). Les 580 arêtes qui coupent la fenêtre ont toutes au moins une extrémité dedans. Contrôle positif du détecteur : un carré de 2 m posé sur l'arête la plus longue (1 468 m) trouve cette arête et son inverse (2). Rôles inchangés si l'on traite les traversantes comme des entrées (variantes R4 et R3 + R4 : 0 changement). La règle « origine dehors, extrémité dedans » est donc complète sur ce réseau et cette fenêtre ; à re-mesurer si le réseau ou la fenêtre changent.

Définition de la bordure : acceptée par PM le 24 nov. ; R3 et R4 mesurés ici sans changement du jeu de bordure ni des stations.

**Statut de la validation (R5)** : le mode secteur impose aux entrées de bordure les débits **observés** du jour simulé : entrées observées imposées les 21 jours de validation (les 20 jours de réserve restent intacts). La validation temporelle (37 cibles × 21 jours × 5 h = 3 885 h-capteurs, ADR-008 signé) et la validation spatiale (1 tenue propre) sont donc **des validations conditionnelles aux entrées observées** : elles mesurent la capacité du modèle à reproduire l'intérieur du secteur **sachant** les débits entrants mesurés ce jour-là, pas à prévoir ces débits. Ce n'est pas une fuite (les stations de bordure ne sont jamais cibles ni notées : `calib_report` les exclut du score depuis P1-réserves) ; c'est une limite de portée à énoncer telle quelle dans le mémoire. Une validation non conditionnelle demanderait d'imposer aux entrées l'a priori (ou le profil moyen des jours de calage) les jours tenus : non faite.

## (e) Carrefours à feux
**75 confirmés** (`intersections.parquet`, fichier de `sectors.py` ; 4 `loin`). Version v12c : 76 (1 `loin`). Axe majeur, nœuds à feux (`intersections_v12c` × arêtes nommées) : Bd de Magenta 10 dans la fenêtre (16 sur tout Paris) ; Magenta ∪ Fbg Saint-Martin ∪ Bd de Strasbourg = **16, tous dans le secteur** (`fiche_secteur_3.py`) : proposition de relevé (option B). Variante : Magenta entier (16, dont 6 hors secteur, inutiles au calage). Stations sur ces axes : Magenta 5, Fbg Saint-Martin 2, Strasbourg 2.
**Comptages manuels (PM, décision du 24 nov.)** : 15 min sur chacune des 4 entrées principales sans capteur (Fbg Saint-Martin, Bd de Bonne-Nouvelle, Bd de la Villette, Bd du Temple), le jour du relevé ; protocole du skill `field-survey`, tranche horaire de pointe notée, sens entrant seul. Ils servent à échelonner les entrées imposées (tâche 2.2), pas de cible de calage.

## (f) Proposition pour la décision 5 (retenue par PM : A + C, ADR-008)
Inchangé depuis la v2, sauf la mise à jour R-047 (une seule tenue propre, décision PM du 24 nov.).
**Avec 9 de calage (ancien fichier), la validation n'était pas tenable** : 8 cibles intérieures en 4 groupes pour 530 arêtes, et le groupe de 27 stations tenues est à 52 m d'une entrée observée.
Re-tirage dans le pool intérieur (40, `fiche_secteur_2.py`), règle 200 m : 7 groupes 25, 6, 5, 1, 1, 1, 1. Distance minimale à une arête d'entrée observée : 25 → 52 m ; 6 et 5 → 0 m (sens inverse d'une entrée) ; singletons → 55, 289, 456, 532 m. 2 paires K3 relient le pool à une station d'entrée.
- **Bordure (entrées imposées, jamais cibles ni notées)** : les 8 stations d'entrée, plus les stations du pool en paire K3 avec elles (2) = 10 (pli 12 du fichier signé).
- **Option A (retenue)** : tenues = groupes à > 200 m de toute entrée observée = 3 singletons (règle déterministe) ; après R-047, **1 tenue propre** (2 rendues au calage) ; calage du secteur = 37 stations (pli 11 ; 35 de la règle A + 2 rendues par R-047). Critère « tenus à l'écart ≥ 60 % » sur deux bases : 1 station × 41 jours × 5 h = 205 heures-capteurs (spatiale, illustrative, nominal ; chiffre d'ADR-008, V-R3) et 37 cibles × 21 jours de validation × 5 h = 3 885 (temporelle, ADR-008 signé ; les 20 jours de réserve restent intacts). Les deux sont conditionnelles aux entrées observées (R5, § d).
- Option B (non retenue) : tirage par graine parmi 25 sous-ensembles.
- **Option C (retenue, complément de A)** : test de transfert spatial sur le candidat 2 Concorde/Opéra (34 stations, 74 carrefours), paramètres de Magenta figés, sans recalage.
- Graine 20261127 : inutilisée (A est sans tirage).
Écrit par PM seul : `data/splits.json` (non touché par cette tâche).

## À contre-vérifier (validator)
R3/R4 : rejouer `tools/p1_bordure_r3r4.py` (0 changement de rôle ; 0 traversante ; 1 829/1 829 lignes `observe`) et, idéalement, recoder la détection des traversantes indépendamment. R6 : 46 / 27 / 3 / 43. R7 : rôle des trois scripts. R5 : formulation. Note du § c (43/1 avec le fichier signé).
