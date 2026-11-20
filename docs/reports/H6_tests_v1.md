# H6 tests v1 : 6 échecs après l'arrivée du fichier de split

## Cause (unique pour les 6)
Les tests n'étaient pas isolés : `splits_guard.SPLITS` pointait sur le vrai fichier de split de PM dès qu'il existe. Aucun bug dans `pipeline/pipeline/calib_report.py`.
- test_jointure_usable_et_moyenne_des_aretes : `station_edges` filtre sur les stations de calage du vrai split ; les stations jouet (1, 2, 3) n'y sont pas, d'où `[]`.
- test_rapport_de_bout_en_bout, test_assemblage_puis_rapport, test_figures_versionnees_par_rapport_et_jamais_ecrasees, test_export_end_to_end : le garde-fou refuse la demande jouet (hash None != hash réel). Comportement voulu.
- test_build_refuse_run_en_cours_et_autre_demande : le garde-fou refuse avant le refus attendu (« non terminé »), même cause.

## Correction
Nouveau `tests/conftest.py` (autouse) : `SPLITS` et `DEMAND_STATS` redirigés vers des chemins tmp absents. Les tests qui ont besoin d'un split le fabriquent dans tmp_path et font `monkeypatch.setattr(sg, "SPLITS", f)` (inchangé). Garde-fou non modifié, aucun test affaibli, aucun test ne lit plus le vrai split. Ni `data/splits.json` ni `data/params.toml` touchés.

## Preuve
`uv run pytest -q` : 189 passed, 0 échec. `ruff check .` : All checks passed. `ruff format --check .` : 17 files already formatted.

## Non vérifié
Couverture non mesurée dans cette tâche. Les 7 warnings (polars `is_in`, shapely `transform`) existaient déjà.
