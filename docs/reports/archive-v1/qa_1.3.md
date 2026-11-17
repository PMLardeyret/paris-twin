# QA 1.3 : appariement capteurs <-> OSM et sorties de nettoyage (2026-10-12)

Périmètre : tests nouveaux `pipeline/tests/test_qa_*.py` (4 fichiers, 62 tests). `clean.py`, `match_sensors.py` et les tests existants ne sont pas modifiés. Vérifications faites sur `data/processed/` par des calculs polars indépendants (aucun import des fonctions de production pour les tests de données).

## Commandes et résultats (dernier passage)

```
$ cd C:/Users/pierr/Documents/paris-twin
$ python -m pytest pipeline/tests -q        -> 131 passed in 5.03s   (code de sortie 0)
   (test_clean 43, test_match_sensors 26, test_qa_counts 19, test_qa_matching 17,
    test_qa_multimodal 12, test_qa_props 14)
$ python -m ruff check pipeline/tests/test_qa_*.py        All checks passed!  (code 0)
$ python -m ruff format --check pipeline/tests/test_qa_*.py  4 files already formatted  (code 0)
```

Aucun test sauté, aucun test relancé pour passer. Les 131 tests passent sur les données actuelles.

## Contrat 1.3 appliqué

- `sensor_edges` : colonne `status` (matched / ambiguous), aucune ligne pour `unmatched`.
- Partage : `test_shared_arcs_of_distinct_measurements_are_declared` exige `shared_edge_group` non nul sur toutes les lignes matched d'un arc partagé par au moins deux mesures distinctes ; `test_every_shared_arc_is_declared_exactly` exige `shared_with` exact et un groupe par arc, sans groupe sans partage réel. Attendu : 350 arcs, 620 capteurs. La détection n'est pas retirée.
- Compte permanent : 1855 matched, 1220 ambiguous, 273 unmatched (recalculé, 3348 au total). Vérifié.
- `chaine_trop_longue` : 154 arcs ambiguous portent la raison, avec des nombres cohérents avec les colonnes (arrondi 1 m). Aucun arc matched au-delà de 1,5 x la longueur de l'arc.

## Correction de test pendant ce passage

`test_chaine_trop_longue_matches_length_rule` échouait (2 arcs sur-longs sans la raison). Ce n'est pas un bug : `match_arc` retourne `unmatched` avant le contrôle de longueur quand la couverture est inférieure à 0,5 (`pipeline/match_sensors.py:731-733`). Les 2 arcs sont `unmatched` avec `couverture_0.42_sous_0.5` (capteurs 435 et 1808). Le test exclut désormais ces lignes du contrôle de longueur, mais exige qu'elles portent la raison de couverture. Le seuil et le test de déclaration n'ont pas été touchés.

## Point non vérifié : les 110 arcs passés de matched à ambiguous

Le chiffre 110 (1965 - 1855) n'est pas attribuable arc par arc : l'ancien `sensor_match_summary` a été écrasé. Ce que les sorties actuelles permettent : 154 arcs ambiguous portent `chaine_trop_longue`, et 1220 sont ambiguous au total, donc certains des 154 étaient déjà ambiguous avant. Le lien « 110 arcs ont reçu `chaine_trop_longue` » n'est pas démontré. Pour le prouver, il faut une sortie de l'ancienne version (ou un recalcul du matching sur l'ancien code, décision PM).

## Couverture (approximation, pas de pytest-cov)

`pytest-cov` et `hypothesis` ne sont pas installés : `--cov --cov-branch` n'a pas pu être lancé. Couverture de lignes approchée via le module `trace` (suite complète, avant la dernière correction de test) :

| fichier | lignes exécutées | non exécutées | zones non couvertes par les tests unitaires |
|---|---|---|---|
| `clean.py` | 465 (58 %) | 338 | `run_counts`, `run_conservation`, `run_multimodal`, `run_referentiel`, `dst_profile_check`, `network_days`, `barre_summary`, `main` |
| `match_sensors.py` | 610 (78 %) | 174 | `run_permanents`, `run_multimodal_sites`, `main`, `node_name_score`, `edge_rows`, `pair_relation`, branche « aucun segment dans le tampon » de `match_point`, `load_graph` |

Les orchestrateurs `run_*` ne sont couverts que par les tests de données (qui lisent leurs sorties), pas par un test de leur code. Mesure à refaire avec `pytest --cov --cov-branch` après ajout de `pytest-cov` en dépendance de développement (décision devops).

## Ce que je n'ai pas pu tester

- Couverture de branches (outil absent) et Hypothesis (absent) : voir ci-dessus.
- Exactitude géométrique réelle des appariements : pas de confrontation à une carte. Le contrôle de 10 arcs du rapport est une vérification de nom, pas de géométrie.
- Le lien entre les 110 arcs et `chaine_trop_longue` : voir ci-dessus.
- Sémantique de `etat_barre` (codes 2 et 3) : non vérifiable depuis les données.
- Chemin d'exécution complet `clean.py` / `match_sensors.py` (3 min 30 s, non relancé) : seules les sorties ont été contrôlées.
- Stabilité : une seule exécution complète sur les données. Les tests de propriétés sont déterministes (graine fixe 20261012).

## Corrections de ma part pendant la QA

- `n_q_hours` : mon premier test (« lignes à q non nul ») échouait sur 1 984 arcs. `n_q_hours` compte en réalité les heures `usable` à q non nul (2001/2001). Le test a été corrigé ; l'hypothèse initiale était fausse. Le sens de `n_q_hours` n'est pas écrit dans `1.2_clean.md` : à documenter.
- `test_chaine_trop_longue_matches_length_rule` : exclusion des `unmatched` (voir ci-dessus), correction de mon test et non du code.
