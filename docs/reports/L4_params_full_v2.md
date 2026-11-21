# L4 : proposition complète des paramètres moteur (v2)

sim-engineer, 2026-11-21. Correction après le validator (`docs/reports/L1_L4_H11_validation_v1.md`, L4 « signé avec réserves »). La v1 (`L4_params_full_v1.md`) est conservée. **N'utilisez pas sa commande PowerShell : elle ajoutait du CRLF.**
Livrables : `docs/params_proposal_full.toml` et `tests/test_params_proposal_full.py`. `data/params.toml` n'est pas modifié ; il a seulement été lu.

## 1. Corrections v1 → v2

- **Étiquette « DECISION PM »** : les 4 valeurs qui sont des décisions de PM, et non des sources publiées, ne sont plus étiquetées « SOURCE ».
  - Les 4 valeurs : `engine.stuck_time_s`, `adaptation.reassign_frac`, `adaptation.flow_convergence`, `adaptation.p_guided_values`.
  - Elles portent désormais la ligne `# DECISION PM : …`.
  - Le test accepte cette étiquette. Il vérifie aussi, dans `test_decisions_pm_etiquetees`, qu'exactement ces 4 clés la portent, que 3 portent `SOURCE` et 19 `SOURCE A VERIFIER`.
- **Fins de ligne** : la commande du §3 ajoute le bloc en LF, sans toucher aux octets existants. Le hash « après » a été recalculé.
- **Conséquence de tL = 5 s** : voir le §4.

## 2. Tableau récapitulatif (26 valeurs, inchangées depuis la v1)

| Section | Clé | Valeur | Étiquette | Écart fixture |
|---|---|---|---|---|
| vehicle | jam_spacing_m | 7.5 | À VÉRIFIER : MATSim, doi:10.5334/baw (secondaire) ; brief 5,5 m, deux constantes (décision PM V1.5) | = |
| vehicle | occupancy_eff_length_m | 5.5 | À VÉRIFIER : Natterer et al. 2024, arXiv 2408.09836 (non relu) | = |
| vehicle | car_occupancy | 1.21 | À VÉRIFIER : PLM Paris partie 3 (non relu) ; non lu par le moteur | absente |
| supply | saturation_flow_vphgpl | 1800.0 | À VÉRIFIER : FHWA TAT III / Cerema PCITCV 2016 (non lus) ; le HCM donne 1 900, en contradiction | = |
| supply | critical_occupancy_min | 0.12 | À VÉRIFIER : Natterer 2024 | = |
| supply | critical_occupancy_max | 0.15 | À VÉRIFIER : idem ; seuil Ville 15 % | = |
| signals | cycle_min_s | 50.0 | SOURCE : paris.fr, PC Circulation (2020) | = |
| signals | cycle_max_s | 90.0 | SOURCE : idem | = |
| signals | cycle_max_tram_s | 120.0 | SOURCE : idem | = |
| signals | yellow_s | 3.0 | À VÉRIFIER : IISR 6e partie (non relu) | = |
| signals | min_green_s | 7.0 | À VÉRIFIER : template, « à confirmer DVD » | = |
| signals | all_red_s | 2.0 | À VÉRIFIER : IISR 6e partie (non relu) | = |
| signals | lost_time_per_phase_s | **5.0** | À VÉRIFIER : HCM 6e éd. ch. 19 (non lu), dérivation validator K1 | **4.0** |
| signals.design_flow_ratio | motorway / trunk / primary / secondary / tertiary / default | 0.40 / 0.40 / 0.35 / 0.30 / 0.25 / 0.15 | À VÉRIFIER : choix de travail non sourcé (6 valeurs) | = |
| engine | dt_s | 1.0 | À VÉRIFIER : choix de méthode | = |
| engine | stuck_time_s | 300.0 | **DECISION PM** (docs/BRIEF.md V1.5) | = |
| adaptation | reassign_frac | 0.10 | **DECISION PM** (template, ROADMAP 4a) | = |
| adaptation | flow_convergence | 0.02 | **DECISION PM** (template, ROADMAP 4a) | = |
| adaptation | max_iterations | 30 | À VÉRIFIER : choix de méthode | = |
| adaptation | tt_bin_s | 900.0 | À VÉRIFIER : choix de méthode (défaut MATSim à vérifier) | = |
| adaptation | p_guided_values | [0.3, 0.5, 0.7] | **DECISION PM** (template, ROADMAP 4a) ; non lu par le moteur (CLI `--p-guided`) | absente |

Bilan :
- 3 SOURCE, 4 DECISION PM, 19 À VÉRIFIER ;
- 1 écart de valeur à la fixture (tL) ;
- 2 clés absentes de la fixture.

## 3. Commande PowerShell pour PM (une fois, avant la régénération du §4)

État actuel de `data/params.toml`, mesuré en octets (lecture seule) :
- 7 458 octets, SHA-256 `5B3098F3…0EA0` ;
- **fins de ligne mixtes** : lignes 1-176 en CRLF, lignes 177-184 en LF (section `[traffic_state_thresholds]`) ; le fichier finit par `\n\n`.

Le validator le décrit comme LF ; c'est vrai pour la fin du fichier seulement. La commande ne réécrit pas les octets existants et n'ajoute aucun CR. Le bloc est ajouté en LF, sans préfixe : le fichier finit déjà par une ligne vide. Encodage : UTF-8 sans BOM.

```powershell
cd C:\Users\pierr\Documents\paris-twin
(Get-FileHash data\params.toml -Algorithm SHA256).Hash   # attendu avant : 5B3098F36E448125F76239C7D1564B7E20B2BAE6E7E030AEA2F4F433694F0EA0
$ts = Get-Date -Format yyyyMMdd_HHmmss
Copy-Item data\params.toml "data\params_avant_L4_$ts.toml"
$p = Get-Content docs\params_proposal_full.toml -Raw -Encoding UTF8
$i = $p.IndexOf('# ----- DEBUT'); $bloc = $p.Substring($i, $p.IndexOf('# ----- FIN') - $i) -replace "`r`n", "`n"
[System.IO.File]::AppendAllText("$PWD\data\params.toml", $bloc, (New-Object System.Text.UTF8Encoding $false))
(Get-FileHash data\params.toml -Algorithm SHA256).Hash   # attendu après : 1961AEB8A3337EDDA950F2F1A3E6C890B074F38F4BA10A00D1D8A2BA16502CCB
cd pipeline; uv run python -m pipeline.params_json
```

Le hash « après » vient d'une simulation Python de la même opération sur une copie, dans le scratchpad (`simule_v2.py`) :
- taille : 7 458 → 14 632 octets ;
- CRLF : toujours 176, aucun CR ajouté ;
- la copie se parse (tomllib) et contient les sections adaptation, clean, engine, match, signals, supply, traffic_state_thresholds et vehicle.

Ce hash suppose que `docs/params_proposal_full.toml` vaut SHA-256 `CAE1B73BF05A8AB81C74E6383743705D4544EE214EA9EB330B5C410602B72291` (LF). Si git l'a extrait en CRLF, `-replace` normalise le bloc en LF et le hash « après » reste le même.

**Non vérifié** : la commande n'a pas été exécutée sous PowerShell. Deux points en particulier :
- le comportement de `Get-Content -Raw -Encoding UTF8` sous Windows PowerShell 5.1 contre PowerShell 7 ;
- l'absence de BOM, que `UTF8Encoding $false` devrait garantir.

Si le hash « après » diffère, ne pas continuer : restaurer la copie `params_avant_L4_*`.

## 4. Conséquence de tL = 5 s (à faire APRÈS la recopie par PM)

- **Webster** : C₀ = (1,5 L + 5)/(1 − Y), avec L = phases × tL.
  - À 2 phases, L passe de 8 à 10 s et C₀ augmente de 3/(1 − Y) s avant le bornage [50, 90] s (+6 à +10 s pour Y entre 0,5 et 0,7).
  - Le vert effectif `Plan::from_greens` vaut vert + Y + AR − tL : il perd 1 s par phase.
  - Tous les plans `reconstructed` changent donc.
- **SHA de référence** :
  - Avec `params.toml` complété, aucun run ne reproduira les références actuelles. Elles sont toutes produites avec la fixture (`--params-fixture-test`, tL = 4) : `1cbbe7ae…e86c` (H8 v4 / L3), les SHA K/H, et le run v12c de L3 v2.
  - Ces références restent reproductibles avec la fixture, mais elles ne représentent plus la proposition.
  - **Bases à régénérer après la recopie** : non-régression, audit de capacité H9, audit de feux H10, L3.
  - La fixture `engine/core/tests/data/params_v1.json` n'est pas modifiée. Les tests `cargo test` restent donc inchangés.
- Effet sur les résultats : non mesuré, aucun run avec tL = 5.

## 5. Vérifications

- `uv run pytest -q` (depuis pipeline/) : **245 passed**, dont `test_params_proposal_full.py` avec le nouveau test `test_decisions_pm_etiquetees`.
- `uv run ruff check ..` : propre. `uv run ruff format --check ..` : 176 fichiers déjà formatés.
- Non vérifié :
  - les sources primaires (HCM, IISR, MATSim, Natterer, PLM) n'ont pas été relues ;
  - la commande n'a pas été exécutée sous PowerShell ;
  - l'export JSON `pipeline.params_json` n'a pas été rejoué sur la copie LF (il l'avait été en v1 sur la copie CRLF, avec un contenu TOML identique).
