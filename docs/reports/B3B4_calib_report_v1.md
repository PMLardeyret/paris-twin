# B3 + B4 : doublons K3 datés du split, options de `calib_report` (v1)

Correctif des points B3 et B4 de `docs/reports/AUDIT_2026-12-28_v1.md`. Agent : calibration-scientist, le 28 déc. 2026. Rien n'a été commité. Les fichiers verrouillés, les jours retenus et de réserve et les stations tenues n'ont pas été touchés, et rien n'a été installé. Sauf mention contraire, tous les chiffres sont calculés ici sur le split courant (SHA-256 `0f93cc6a…c8b4`, lu par `splits_guard` seulement).

## B3 : séries dupliquées notées plusieurs fois

### Cause (confirmée)
- `doublons_k3.parquet` (v2, 312 groupes) a été construit avec le split antérieur à ADR-008. `doublons.build_table` ne garde que les groupes qui contiennent au moins une station de calage. Un groupe dont tous les membres étaient tenus à l'écart à ce moment-là est donc absent de la table.
- ADR-008 et R-047 ont ensuite rendu ces stations visibles. Comme elles n'ont pas de rôle K3, `sensor_edges_v2` les laisse en `usable = true`, et elles sont notées en double.
- Rejouée avec le split courant, la même règle donne 328 groupes et 1 089 lignes, contre 312 et 1 037. Cela fait 16 groupes et 52 lignes de plus. Aucune ligne n'a disparu, et aucun représentant ni statut `en_calage` des anciens groupes n'a changé.
- Le fichier des paires est identique au bit près à la v2 (SHA-256 `738534bf…a98d64b` pour les deux) : les 62 jours de calage n'ont pas changé. Seule la répartition des stations a changé.

### Correctif (à la source, nouveaux fichiers, rien d'écrasé)
| Fichier (`data/processed/`) | SHA-256 | Contenu |
|---|---|---|
| `doublons_k3_v3.parquet` | `915780b4…f01ded` | même règle K3 (q ≥ 50, ≥ 95 % d'égalité, ≥ 500 h), split courant |
| `doublons_k3_paires_v3.parquet` | `738534bf…a98d64b` | = v2 |
| `doublons_k3_v3_stats.json` | — | `splits_sha256` = split courant, seuils, effectifs |
| `sensor_edges_v3.parquet` | `5414cfbe…df25a11b` | v1 + K3 v3 dans `usable` (règle de `sensor_edges_v2` inchangée) |
| `sensor_edges_v3_stats.json` | — | recopie la provenance de split des stats K3, hashes des entrées |
| `docs/reports/K3_doublons_v3.csv` | — | membres de CALAGE seulement (aucun identifiant hors calage publié) |

Les fichiers v1 et v2 sont intacts (`sensor_edges_v2` `fa88fcec…8f95`, `doublons_k3` `758e601e…620df`).

Code :
- `pipeline/pipeline/doublons.py` : `run()` écrit table, paires et stats. Il refuse d'écraser un fichier existant sans `--force` et refuse toujours les noms v2. Il a maintenant un CLI `--out/--paires/--stats/--csv`.
- `pipeline/pipeline/sensor_edges_v2.py` : sortie par défaut `sensor_edges_v3.parquet` plus ses stats. Il refuse d'écrire sur v1 ou v2 et sur une sortie existante sans `--force`.
- `pipeline/pipeline/calib_report.py` : la constante `SENSORS` vaut maintenant `sensor_edges_v3.parquet`. Une nouvelle garde `check_k3` refuse un rapport (avec split) dans trois cas : (1) `<capteurs>_stats.json` est absent ; (2) ses stats portent un autre SHA de split (rôles K3 périmés, ce qui empêche B3 de revenir après un nouveau split) ; (3) deux stations notées forment une paire K3 (`--k3-paires`). Sur les données réelles, v3 passe (0 paire notée deux fois) et v2 est refusée (stats absentes ; contrôle de données : 9 paires).

### Effectifs avant / après (calculés ici)
| Périmètre | v2 | v3 |
|---|---|---|
| Stations permanentes `usable` (tout Paris) | 650 | 637 (−13 : 8 calage notées, 3 bordure, 2 hors score, **0 tenue**) |
| Stations de calage notées (Paris) | 520 | 512 |
| Paires K3 entre deux stations de calage notées | 9 | 0 |
| Secteur, règle « toutes les arêtes dans le secteur » : stations notées | 35 | 27 |
| Secteur, même règle : séries indépendantes | **27** | **27** |
| Secteur, règle « au moins une arête » : stations notées | 37 | 29 |
| Secteur, même règle : séries indépendantes | **29** | **29** |

Les 9 paires en double sont toutes dans le secteur. Exemples : 524/1218, 1345/1347, 559/1247, 1334/1336, 529/6543, 1322/5897, 1322/4988 (1 400 h égales sur 1 428, retenue par le critère ≥ 95 %). Les paires de l'audit sont toutes retrouvées. Le secteur est la fenêtre ADR-003 L93 [652 500 ; 654 000[ × [6 862 750 ; 6 864 250[, prise par milieu d'arête (`sectors.edge_midpoints`) sur `network_paris_v12c_v3` : 530 arêtes, comme dans l'audit. Le fichier des arêtes a été écrit en zone temporaire (`/tmp/claude-1000/s/207771993470/scratchpad/secteur_magenta_edges.parquet`), pas dans `data/`.

### Points ouverts (non traités, hors consigne)
- **33 paires K3 entre deux stations TENUES notées** (groupes entièrement tenus à l'écart), identiques en v2 et en v3. La règle K3 ne déduplique que les groupes qui contiennent une station de calage. Ces doublons compteront double dans le critère « tenus à l'écart ≥ 60 % ». Je n'y ai pas touché (stations tenues interdites) : c'est une décision de PM à prendre avant l'étape 7.
- Station 6420 (calage, hors secteur) : elle est exclue parce que le représentant de son groupe est une station de bordure. C'est déjà le cas en v2. Le comportement est voulu (on ne note pas la copie d'une entrée imposée), mais il n'est écrit nulle part.
- Les autres consommateurs restent sur `sensor_edges_v2` (fichier conservé, non modifié) : `sectors.py`, `portes_controle.py`, `web_export.py` (via `calib_report.SENSORS`, qui lit désormais v3), `tools/m4_demande_v17.py` l. 570, `tools/fiche_secteur_1.py`, `tools/n2_echange_portes*.py`, `tools/p1_bordure_r3r4.py`, `tools/h9_capacite.py`, `tools/make_splits_adr008.py` et `tools/verif_splits_adr008.py`. Ces deux derniers ont produit le split figé et ne doivent pas être rejoués sur v3.
- La méthode K3 lit les séries de toutes les stations sur les jours de CALAGE seulement, comme en v2 (inchangé). Elle ne lit aucun jour de validation ou de réserve.

## B4 : options de `calib_report`

(ii) **Filtre secteur** : `--secteur-aretes <parquet edge_id>` (même format que `--sector-edges` du moteur), à donner avec `--secteur-stations {toutes,au_moins_une}`.
- La règle n'a **pas de défaut** : son absence est une erreur. La réserve R3 n'est pas tranchée (ADR-008 parle de 37 stations ; en v3, 29 avec « au moins une » et 27 avec « toutes »).
- Le rapport publie le fichier, son hash, les deux effectifs et le nombre d'arêtes des stations retenues qui sont hors du secteur (2 avec « au moins une »).
- La valeur simulée d'une station reste la moyenne de ses arêtes `usable` présentes dans le run (règle V1.6 inchangée).
- Avec un secteur, la ligne « Somme horaire, arcs instrumentés du secteur » reçoit un verdict selon l'agrégation ACTUELLE (pointe agrégée), avec le libellé « agrégation à arrêter par ADR (audit B2b) ». Sans secteur, le texte reste « non évaluable (secteur) ».

(iii) **Seuils** : la dataclass `Seuils` et les options `--seuil-geh-calage`, `--seuil-geh-tenues`, `--seuil-somme-pct`, `--seuil-etat` et `--vitesse-tol`.
- Les défauts sont ceux de CLAUDE.md : 0,70, 0,60, 5 %, 2/3 et 15 % (`SEUILS_CLAUDE`, testé).
- Un seuil différent s'affiche sous la forme « ≥ 55 % (seuil passé en option ; CLAUDE.md : ≥ 70 %) », avec une ligne d'en-tête dédiée. Les métriques JSON contiennent `seuils` et `seuils_claude_md`.
- Aucun seuil du GO / NO-GO n'est codé en dur : les valeurs 55 % et 10 % d'ADR-007 se passent en option.

(iv) **Réseau** : `--network`. Le défaut est inchangé (`network_paris.parquet`, Σ voies 31 671 selon l'audit). Le chemin, le SHA-256/16 et la Σ voies sont publiés dans l'en-tête et dans les métriques (`reseau`). Le run du GO / NO-GO doit passer `--network ../data/processed/network_paris_v12c_v3.parquet` explicitement : je n'ai pas changé le défaut.

Il y a aussi `--sensors` et `--k3-paires`, dont les défauts sont v3.

**Non modifié (B2, à arrêter par ADR)** : unité du GEH (moyenne des jours par station-heure), agrégation de la somme horaire, jours évalués, agrégation des graines (`p_geh5_moy_graines`).

(i) **Garde « contaminé »** : inchangée et non contournée. `check_demand_artifact` lit `demand_provisional_stats.json` (demande V1.6), dont `splits_sha256` vaut null. Deux façons d'obtenir des stats propres :
1. Rejouer `uv run python -m pipeline.demand_provisional` avec le split présent. Les stats recevront `splits_sha256 = 0f93…` via `provenance()`. Mais les stats ne sont écrites que si `--out` est le chemin par défaut (garde B1), ce qui **réécrit `demand/provisional.parquet`** : il faut l'accord de PM (règle 12).
2. Voie cohérente avec le GO / NO-GO, qui tourne sur la demande V1.7 : reconstruire V1.7 avec le split courant (`tools/m4_demande_v17.py`). D'après `M4_demande_v1.7_v3.md` l. 5, V1.7 v2 a été construite avec le split `3d002526…`, et elle lit `sensor_edges_v2` (l. 570) : il faut passer à v3. Ensuite, la garde devrait vérifier la provenance de la demande effectivement utilisée par le run (hash des trajets, déjà lu par `run_demand_provenance`), et non les stats de V1.6. Ce serait une modification de la garde : je la propose, je ne l'ai pas faite.

## Vérifications
- `uv run pytest` (depuis `pipeline/`) : **299 passés, 2 ignorés** (290 avant). Nouveaux tests dans `tests/test_b3b4_calib.py` (9) : scénario B3 de bout en bout (ancien split → paire absente → refus ; split courant → un seul représentant, stats datées, garde verte), non-écrasement, garde K3, filtre secteur, seuils, réseau, rapport avec secteur. Fixtures de `tests/test_calib_report.py` adaptées : paires K3 jouet, stats des capteurs dans le cas avec split, garde K3 neutralisée dans `_garde_env` qui vise les gardes du split.
- `ruff check` et `ruff format --check` : verts (251 fichiers).
- Couverture : `calib_report` 98 %, `doublons` 87 %, `sensor_edges_v2` 98 %.
- Commandes lancées sur les données réelles : `uv run python -m pipeline.doublons` puis `uv run python -m pipeline.sensor_edges_v2` (environ 5 s en tout).

## À contre-vérifier par validator
1. Recalculer les 9 paires calage-calage de v2 et vérifier qu'il n'en reste aucune en v3 (stations notées via `splits_guard.score_stations`).
2. Vérifier que l'effectif des tenues notées est inchangé (114 en v2 comme en v3) et que les 13 retraits se répartissent bien en 8 calage, 3 bordure et 2 hors score.
3. Vérifier que les paires v3 sont identiques à celles de v2 (même SHA) et donc que les jours de calage n'ont pas bougé.
4. Vérifier que les défauts de `Seuils` sont ceux de CLAUDE.md et qu'un seuil passé en option est toujours affiché à côté de la cible d'origine.
5. Vérifier que le comportement B2 (GEH sur la moyenne des jours, pointe agrégée) n'a pas changé : les tests existants de `test_calib_report.py` passent sans modification d'assertion.
6. Décisions PM à soumettre : (a) les 33 paires tenues-tenues ; (b) la règle de stations du secteur (R3) ; (c) la voie pour lever la garde « contaminé » (réécriture de V1.6 ou garde sur la demande du run) ; (d) le passage des autres consommateurs à v3.

*Note du project-manager (28 déc.) : SHA de `sensor_edges_v3` corrigé (BB-R5). BB-R4 : `doublons.run` lit les séries de toutes les stations, tenues comprises, sur les jours de calage (comme en v2) ; « tenues non touchées » s’entend de leur statut, pas de la lecture. Voir `B3B4_validation_v1.md`.*
