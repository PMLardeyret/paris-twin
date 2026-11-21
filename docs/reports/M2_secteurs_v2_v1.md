# M2 : secteurs candidats régénérés avec sensor_edges v2 (v1)

sim-engineer, 2026-11-21. Fait suite au bloquant du validator sur M2 (`docs/reports/M2_M3_v1.md`) : `sectors.py` lisait v2, mais `secteurs_candidats.parquet` n'avait pas été régénéré. **Aucun choix de secteur n'est écrit ici** : c'est une décision PM (ADR-003, 29 nov.). Rien n'est commité.

## Ce qui a changé

- `pipeline/pipeline/sectors.py` :
  - **méthode inchangée** (fenêtres de 1 500 m au pas de 250 m, ≥ 30 stations et ≥ 20 carrefours, regroupement 750 m, séparation 2 250 m, 6 zones au plus, même score) ;
  - entrées et sorties passent en arguments (`--sensors`, `--out`, `--html`) ;
  - défauts : `sensor_edges_v2.parquet` en entrée, `secteurs_candidats_v2.parquet` et `docs/figures/secteurs_candidats_v2.html` en sortie ;
  - docstring corrigée.
- **Version V1.4 conservée, non écrasée** : `secteurs_candidats.parquet` (`b1bfd039…`) et `secteurs_candidats.html` (`bf64b4f8…`).
- **Contrôle de reproductibilité** : la méthode rejouée avec `--sensors sensor_edges.parquet` (v1) redonne exactement la table V1.4 (`DataFrame.equals` = True). L'écart ci-dessous ne vient donc que de K3.
- **Lecteurs** :
  - `web_export.py` lit toujours la version V1.4 (`secteurs_candidats.parquet`) : non modifié, à décider avec le choix du secteur ;
  - le réseau (`network_paris.parquet`) et les carrefours (`intersections.parquet`) sont ceux de V1.4.
- **Étiquette « V1.6 calée sur 869 stations non filtrées par K3 »** (869 = `scale_stations` de `demand_provisional_stats.json`), ajoutée là où une demande V1.6 est comparée aux capteurs v2 :
  - ligne « Demande » du rapport généré par `calib_report.py` ;
  - docstring et JSON de synthèse (clé `capteurs`) de `portes_controle.py`.

Commandes (depuis `pipeline/`), code 0 toutes les deux :
- `uv run python -m pipeline.sectors` : v2 ; 650 stations, 251 → **73 fenêtres valides** sur 2 415, **3 zones** ;
- `uv run python -m pipeline.sectors --sensors ../data/processed/sensor_edges.parquet --out <scratch> --html <scratch>` : contrôle v1 ; 876 stations, 251 fenêtres valides, 6 zones.

Sortie v2 : `data/processed/secteurs_candidats_v2.parquet`, SHA `78addc5229b28d61806d8f92f1673664d8f82ae244926e7619d666dd29c79cf8`. Carte : `docs/figures/secteurs_candidats_v2.html` (`c0a23afc…`).

## Avant / après par zone : les 6 fenêtres V1.4 recomptées

Même règle de comptage qu'en V1.4 : point de station = moyenne des milieux de ses arêtes, fenêtre `[x_min, x_min + 1 500[ × [y_min, y_min + 1 500[`. Les carrefours ne changent pas.

| Rang V1.4 | Voies principales | x_min / y_min (L93) | Carrefours | Stations v1 | Stations v2 | ≥ 30 en v2 |
|---|---|---|---|---|---|---|
| 1 | Quai de la Rapée ; Quai d'Austerlitz ; Rue de Bercy | 653 000 / 6 860 000 | 62 | 44 | **29** | non |
| 2 | Avenue Kléber ; Avenue d'Iéna | 647 750 / 6 862 750 | 65 | 46 | **25** | non |
| 3 | Boulevard Exelmans ; Avenue de Versailles | 645 250 / 6 859 750 | 50 | 35 | **22** | non |
| 4 | Boulevard Raspail ; Boulevard du Montparnasse | 649 500 / 6 860 250 | 63 | 39 | **23** | non |
| 5 | Boulevard de Magenta ; Rue du Faubourg Saint-Martin | 652 500 / 6 863 000 | 70 | 50 | **44** | oui |
| 6 | Boulevard Masséna ; Rue de Tolbiac ; Avenue d'Italie | 652 750 / 6 857 500 | 52 | 30 | **25** | non |

Ces chiffres sont identiques à ceux du recomptage du validator. Avec v2, 5 fenêtres V1.4 sur 6 tombent sous le critère de 30 stations, dont la zone 1 (29).

## Sortie de la méthode sur v2 (`secteurs_candidats_v2.parquet`)

Ce sont des candidats, pas un choix.

| Rang v2 | Voies principales | x_min / y_min | Stations | Carrefours | Voies par défaut | Carrefours `loin` | Score | Fenêtres valides | Bastille-Nation / Montparnasse (km) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Quai de la Rapée ; Rue de Bercy ; Quai d'Austerlitz | 653 250 / 6 859 750 | 32 | 53 | 24 % | 6 % | 23,08 | 7 | 1,13 / 3,77 |
| 2 | Boulevard de Magenta ; Rue du Faubourg Saint-Martin ; Quai de Jemmapes | 652 500 / 6 863 000 | 44 | 70 | 49 % | 6 % | 21,17 | 21 | 2,80 / 4,47 |
| 3 | Place de la Concorde ; Avenue de l'Opéra ; Rue Saint-Honoré | 649 750 / 6 862 500 | 34 | 74 | 48 % | 5 % | 16,62 | 5 | 4,62 / 2,81 |

Lecture, sans conclusion sur le choix :
- la zone 1 v2 est la zone 1 V1.4 décalée de 250 m vers l'est et vers le sud ; elle ne garde que 7 fenêtres valides sur 35 ;
- la zone 2 v2 occupe la même fenêtre que la zone 5 V1.4 ;
- la zone 3 v2 (Concorde-Opéra) n'était pas parmi les 6 de V1.4 ;
- les zones 2, 3, 4 et 6 de V1.4 n'ont plus aucune fenêtre valide retenue.

## Vérifications

- pytest (depuis `pipeline/`), sans `tests/test_m4_demande_v17.py` : code 0, 246 passés. Un test a été ajouté (`test_defauts_m2_v2_sans_ecraser_v14`).
- Suite complète : 1 à 2 échecs, tous dans `test_m4_demande_v17.py`. Ce fichier non suivi appartient au data-engineer, en cours en parallèle, et n'est pas modifié ici.
- `cargo clippy --all-targets -- -D warnings` : code 0 (moteur inchangé).
- `ruff check ..` et `ruff format --check ..` : code 0.

## Points pour validator

1. La sortie v2 n'a que 3 zones, contre 6 en V1.4, et le critère de 30 stations est fixé par le BRIEF V1.4. Que faire de ce critère est une décision PM, pas modifiée ici.
2. `web_export.py` lit toujours la table V1.4.
3. L'étiquette « 869 » est écrite en dur : elle vaut pour la demande V1.6 seulement et sera fausse pour une demande V1.7.
