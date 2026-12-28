# Validation B3 + B4 (correctif non commité, `B3B4_calib_report_v1.md`) — v1

Validator, 28 déc. 2026. Objet : diff non commité de `pipeline/pipeline/{calib_report,doublons,sensor_edges_v2}.py`, `tests/test_calib_report.py`, nouveau `tests/test_b3b4_calib.py`, artefacts `data/processed/*_v3*`. Aucun fichier modifié par moi hormis ce rapport ; calculs dans le scratchpad de session.

```
VERDICT : SIGNÉ AVEC RÉSERVES
Bloquants (à corriger avant d'aller plus loin) :
- aucun pour le code et les artefacts v3.

Réserves (à documenter dans le mémoire / docs/RESERVES.md) :
- BB-R1 (porte GO/NO-GO, décision PM) : ADR-008 annonce 37 stations de calage dans le secteur et
  « ≤ 34 séries après K3 ». Après K3 v3 : 29 stations notées (règle « au moins une arête »),
  27 (« toutes les arêtes »), soit 29 et 27 séries indépendantes. « ≤ 34 » est faux ; le
  maximum nominal de la validation temporelle passe de 3 885 à 3 045 (29 × 21 × 5) ou 2 835
  (27 × 21 × 5) heures-capteurs (calculé ici). La base du seuil GO/NO-GO est à réécrire par ADR,
  et la règle du secteur (R3 de l'audit) doit être tranchée avant le run.
- BB-R2 (étape 7, décision PM) : 33 paires K3 entre deux stations tenues notées (recalculé : 33 en
  v2 et en v3 ; 0 paire calage-tenue). Le critère « tenus ≥ 60 % » compterait ces séries en double.
- BB-R3 : avec `--secteur-aretes`, la ligne « Somme horaire, arcs du secteur » reçoit un verdict
  atteint/manqué alors que l'agrégation (B2b) n'est pas arrêtée ; avec « au moins une », 2 arêtes
  hors secteur entrent dans la somme. Libellé présent, mais un verdict sur un critère non défini
  ne doit pas être cité comme résultat avant l'ADR.
- BB-R4 : `doublons.run` lit les séries de TOUTES les stations, tenues comprises, sur les 62 jours
  de calage (comme en v2 ; fichier des paires identique au bit près). Aucun jour de validation ou de
  réserve n'est lu (filtre `calage_scope` vérifié). L'en-tête du rapport B3B4 (« les stations tenues
  n'ont pas été touchées ») est donc inexact ; le corps le dit correctement.
- BB-R5 (rédaction du rapport B3B4, à corriger en v2) : (a) SHA de `sensor_edges_v3.parquet` donné
  `5414cfbe…a620df`, réel `5414cfbe…df25a11b` (le suffixe a620df est celui de
  `doublons_k3.parquet`) ; (b) « 1322/4988 : 1 400 h égales sur 1 428, retenue par ≥ 95 % »
  recopie l'audit : sous la règle K3 (q ≥ 50) la paire fait 1 265/1 265 = 100 %, et 1 400/1 400
  toutes heures communes (recalculé ici) ; (c) ruff annonce 251 fichiers, j'en compte 252.
- BB-R6 : `check_k3` vérifie la date de split des stats des capteurs mais pas celle du fichier des
  paires (`doublons_k3_v3_stats.json` non lu). `web_export` passe silencieusement à v3 via
  `calib_report.SENSORS` (docstring encore « v2 ») ; `sectors`, `portes_controle` et les `tools/`
  restent sur v2. Défaut `--network` = `network_paris.parquet` : le run GO/NO-GO doit passer
  v12c_v3 explicitement, sans garde.
- BB-R7 : `docs/AI_LOG.md` n'a qu'une ligne de session générique, pas d'entrée B3/B4.

Vérifié par moi (commandes relancées, chiffres recalculés) :
- `uv run pytest` (pipeline/) : 299 passés, 2 ignorés. `ruff check` vert ; `ruff format --check` :
  252 fichiers formatés.
- SHA-256 : paires v2 = paires v3 = 738534bf…a98d64b ; doublons_k3 v2 758e601e…620df intact ;
  doublons_k3_v3 915780b4…f01ded ; sensor_edges_v2 fa88fcec…8f95 intact. Stats v3 :
  splits_sha256 = 0f93cc6a…c8b4 (courant), 62 jours, 328 groupes, 1 089 lignes, 1 837 paires.
- Table v3 vs v2 : 0 ligne disparue ; 0 changement de groupe, représentant, en_calage,
  observe_calage, observe_ecart, candidat_ecart ; +16 groupes, +52 lignes.
- Stations calage notées (`station_edges` → `score_stations`) : 520 (v2) → 512 (v3). Stations
  permanentes usable 650 → 637 ; 13 retraits = 8 calage + 3 bordure + 2 hors score + 0 tenue ;
  0 ajout. Tenues notées 114 = 114.
- Paires K3 entre deux stations de calage notées : 9 en v2 (524/1218, 529/6543, 559/1247,
  1322/4988, 1322/5897, 1324/1326, 1334/1336, 1345/1347, 4988/5897), 0 en v3.
- Secteur (fenêtre ADR-003, milieux `sectors.edge_midpoints`, network_paris_v12c_v3) : 530 arêtes ;
  « toutes » 35 → 27 stations (27 séries indépendantes dans les deux cas) ; « au moins une »
  37 → 29 (29 séries) ; 2 arêtes hors secteur. Retirées : 1218, 1247, 1326, 1336, 1347, 4988,
  5897, 6543 (chacune doublon d'un représentant conservé).
- Paire 1322/4988 : TRAITÉE. Groupe K3 {1322, 4979, 4981, 4988, 5897} ; 1322 représentant
  conservé, 4988 et 5897 sortis de `usable`.
- `check_k3` sur données réelles : v3 acceptée (0 paire notée deux fois) ; v2 refusée (stats absentes).
- Seuils : `Seuils()` = (0,70 ; 0,60 ; 5 % ; 2/3 ; 15 %) = CLAUDE.md ; seuil en option affiché
  « ≥ 55 % (seuil passé en option ; CLAUDE.md : ≥ 70 %) » + ligne d'en-tête (tests). Plus aucun
  seuil de verdict en dur (grep).
- B2 inchangé : GEH, agrégation de la somme, jours, graines non touchés dans le diff ; le diff de
  `test_calib_report.py` n'ajoute que des fixtures et neutralise `check_k3` dans `_garde_env`,
  aucune assertion modifiée. Garde « contaminé » : `splits_guard.py` non modifié,
  `check_demand_artifact()` toujours appelée avant les capteurs.
- Fichiers verrouillés non modifiés (`git status` : rien sous data/ suivi, .claude/ hors
  agent-memory intact).

Questions qu'un jury poserait sur ce résultat :
- Le secteur annoncé à 37 stations n'en note que 29 séries indépendantes : le critère GEH ≥ 70 %
  a-t-il été fixé avant de savoir cela, et sa puissance reste-t-elle suffisante ?
- Pourquoi une station « au moins une arête dans le secteur » est-elle notée sur des arêtes hors
  secteur ?
- Comment savez-vous que deux séries identiques sont un doublon de capteur et non deux flux égaux ?
  (seuils q ≥ 50, 95 %, 500 h : d'où viennent-ils ?)
- Les stations tenues ont été lues sur les jours de calage pour la règle K3 : en quoi restent-elles
  « tenues à l'écart » ?
```
