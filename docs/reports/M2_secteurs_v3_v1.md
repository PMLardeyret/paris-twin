# M2 : secteurs candidats v3, part de voies par défaut lue sur le réseau v3 (v1)

sim-engineer, 2026-11-21. Fait suite à la réserve du validator sur `M2_secteurs_v2_v1.md` : le score lisait `lanes_source` de `network_paris`, sans la correction BD TOPO de v3. **Aucun choix de secteur n'est écrit ici** : c'est une décision PM (ADR-003, 29 nov.). Rien n'est commité.

## Ce qui a changé

- `pipeline/pipeline/sectors.py` :
  - nouvelle option `--network`, par défaut `network_paris_v12c_v3.parquet` (réseau validé par PM, M2) ;
  - nouvelle fonction `voies_defaut(net)` : `source_voies == "defaut"` si la colonne existe (645 arêtes en v3), sinon `lanes_source == "default"` (règle V1.4, 10 786 arêtes en V1.2). Les arêtes `regle_1_voie` (8 917) ne comptent pas comme « par défaut », comme l'indiquait le validator ;
  - sorties par défaut : `secteurs_candidats_v3.parquet` et `docs/figures/secteurs_candidats_v3.html` ;
  - **les autres règles sont inchangées** : fenêtres, seuils ≥ 30 stations et ≥ 20 carrefours, regroupement, séparation, score = stations × (1 − part de voies par défaut) × (1 − part de carrefours `loin`), carrefours `intersections.parquet` ;
  - docstring à jour.
- `tests/test_sectors.py` : les défauts v3 sont testés, plus `voies_defaut` sur les deux schémas de réseau.
- **Versions conservées, non écrasées** :
  - V1.4 : `secteurs_candidats.parquet` (`b1bfd039…`) ;
  - v2 : `secteurs_candidats_v2.parquet` (`78addc52…`).
- **Contrôle** : rejouée avec `--network network_paris.parquet`, la méthode redonne exactement la v2 (`equals` = True).

Commande (depuis `pipeline/`) : `uv run python -m pipeline.sectors`, code 0. Résultat : 650 stations, 73 fenêtres valides sur 2 415, 3 zones. Sortie `data/processed/secteurs_candidats_v3.parquet`, SHA `7bdbb93fed4e87cad722dc20c7ca5f6f06bf8fcf4535337d52f0a751dbb66a39` ; carte `f04f1dc7…`.

Le nombre de fenêtres valides ne change pas entre v2 et v3 : la validité ne dépend que des stations et des carrefours. Seul le score, donc le classement et le regroupement, change.

## Tableau comparatif (candidats, pas un choix)

| Version | Capteurs / réseau du score | Rang | x_min / y_min (L93) | Voies principales | Stations | Carrefours | Voies par défaut | Score | Fenêtres valides |
|---|---|---|---|---|---|---|---|---|---|
| V1.4 | v1 / V1.2 | 1 | 653 000 / 6 860 000 | Quai de la Rapée ; Quai d'Austerlitz | 44 | 62 | - | 30,12 | 35 |
| V1.4 | | 2 | 647 750 / 6 862 750 | Avenue Kléber ; Avenue d'Iéna | 46 | 65 | - | 27,14 | 27 |
| V1.4 | | 3 | 645 250 / 6 859 750 | Boulevard Exelmans ; Avenue de Versailles | 35 | 50 | - | 25,42 | 4 |
| V1.4 | | 4 | 649 500 / 6 860 250 | Boulevard Raspail ; Boulevard du Montparnasse | 39 | 63 | - | 24,58 | 21 |
| V1.4 | | 5 | 652 500 / 6 863 000 | Boulevard de Magenta ; Rue du Faubourg Saint-Martin | 50 | 70 | - | 24,05 | 32 |
| V1.4 | | 6 | 652 750 / 6 857 500 | Boulevard Masséna ; Rue de Tolbiac | 30 | 52 | - | 16,67 | 4 |
| v2 | v2 / V1.2 | 1 | 653 250 / 6 859 750 | Quai de la Rapée ; Rue de Bercy | 32 | 53 | 24 % | 23,08 | 7 |
| v2 | | 2 | 652 500 / 6 863 000 | Boulevard de Magenta ; Rue du Faubourg Saint-Martin | 44 | 70 | 49 % | 21,17 | 21 |
| v2 | | 3 | 649 750 / 6 862 500 | Place de la Concorde ; Avenue de l'Opéra | 34 | 74 | 48 % | 16,62 | 5 |
| **v3** | v2 / v12c_v3 | 1 | 652 500 / 6 862 750 | Boulevard de Magenta ; Avenue Parmentier ; Rue du Faubourg Saint-Martin | 44 | 75 | 0,6 % | 41,42 | 28 |
| **v3** | | 2 | 649 750 / 6 862 500 | Place de la Concorde ; Avenue de l'Opéra ; Rue Saint-Honoré | 34 | 74 | 2,0 % | 31,53 | 5 |
| **v3** | | 3 | 652 750 / 6 860 250 | Quai de la Rapée ; Quai Saint-Bernard ; Avenue Ledru-Rollin | 34 | 68 | 2,2 % | 30,33 | 12 |

Les chiffres v3 sont ceux du validator. Lecture, sans conclusion sur le choix :
- la fenêtre Rapée de v2 (653 250 / 6 859 750) sort du classement ;
- la v3 n° 3 est une autre fenêtre, 500 m plus au nord et 500 m plus à l'ouest, avec 34 stations, qui contient encore le Quai de la Rapée ;
- Magenta est décalée de 250 m vers le sud ;
- avec v3, la part de voies par défaut tombe à 0,6-2,2 % : le score ne départage presque plus que par le nombre de stations et la part de carrefours `loin`.

## Étiquette « 869 » et `web_export`

- **« V1.6 calée sur 869 stations non filtrées par K3 »** est écrit en dur dans `calib_report.py` (ligne Demande) et dans `portes_controle.py` (docstring et clé JSON `capteurs`). **Il ne vaut que pour la demande V1.6** (`scale_stations` = 869 dans `demand_provisional_stats.json`). Avec une demande V1.7 ou ultérieure, cette étiquette est fausse et devra être lue depuis les statistiques de la demande utilisée.
- **`web_export.py` reste sur V1.4** pour :
  - les secteurs candidats (`secteurs_candidats.parquet`) ;
  - les carrefours (`intersections.parquet` = `intersections_avant_v12c`) ;
  - le réseau, via `cr.NETWORK` = `network_paris.parquet` (V1.2, sans les voies BD TOPO).
- Seuls les capteurs y passent en v2 (via `cr.SENSORS`). Choisir quelle table de secteurs afficher revient à PM, avec le choix du secteur.

## Vérifications

- `ruff check ..` : code 0.
- `ruff format --check ..` : code 0.
- `uv run pytest -q --ignore=../tests/test_m4_demande_v17.py` (depuis `pipeline/`) : code 0, 247 passés. `test_m4_demande_v17.py` est le travail en cours du data-engineer, en parallèle, et n'est pas touché ici.
- Le moteur n'a pas changé : le dernier `clippy -D warnings` (code 0) reste valable.

## Points pour validator

1. La part « par défaut » v3 exclut `regle_1_voie`. C'est un choix fidèle à la consigne, mais il fait presque disparaître ce terme du score.
2. Avec 3 zones seulement, le sort du critère de 30 stations est à PM.
3. L'étiquette 869 est en dur et `web_export` mélange V1.4 et capteurs v2 (voir plus haut).
