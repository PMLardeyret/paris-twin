# L4 : proposition complète des paramètres moteur (v1)

sim-engineer, 2026-11-21. Décision PM L4 (docs/decisions/DEC-log.md, « L1-L7 »).
Livrables : `docs/params_proposal_full.toml`, test `tests/test_params_proposal_full.py`. `data/params.toml` n'est PAS modifié (lu seulement).

## 1. Ce qui change par rapport à K1

- Le fichier couvre cinq sections complètes : [vehicle], [supply], [signals] (dont [signals.design_flow_ratio]), [engine], [adaptation]. Il remplace, pour la recopie, `docs/params_proposal_supply_signals.toml` (K1), laissé tel quel comme trace.
- **Temps perdu corrigé** (validator K1). La dérivation HCM s'écrit tL = l1 + l2, avec l2 = (Y + AR) − e. Avec l1 = 2 s, e = 2 s et Y + AR = 3 + 2 = 5 s, on obtient l2 = 3 s, donc **tL = 5 s**. K1 et la fixture donnaient 4 s, en prenant l2 = 2 s fixe.
  - Effet moteur (`Plan::from_greens`) : le vert effectif vaut vert affiché + Y + AR − tL, soit exactement le vert affiché (+1 s avec 4 s).
- Aucune valeur nouvelle hors tL. Les clés absentes de la fixture (`car_occupancy`, `p_guided_values`) viennent de `data/params.template.toml`.

## 2. Tableau récapitulatif (26 valeurs)

| Section | Clé | Valeur | Source / à vérifier | Écart fixture |
|---|---|---|---|---|
| vehicle | jam_spacing_m | 7.5 | À VÉRIFIER : MATSim, doi:10.5334/baw (secondaire lu seulement) ; brief 5,5 m, deux constantes par décision PM V1.5 | = |
| vehicle | occupancy_eff_length_m | 5.5 | À VÉRIFIER : Natterer et al. 2024, arXiv 2408.09836 (non relu) | = |
| vehicle | car_occupancy | 1.21 | À VÉRIFIER : PLM Paris partie 3 (URL cdn.paris.fr, non relu) ; non lu par le moteur | absente |
| supply | saturation_flow_vphgpl | 1800.0 | À VÉRIFIER : FHWA TAT III / Cerema PCITCV 2016 (non lus) ; HCM 1 900 contradictoire | = |
| supply | critical_occupancy_min | 0.12 | À VÉRIFIER : Natterer 2024 (21-26 véh/km/voie × 5,5 m) | = |
| supply | critical_occupancy_max | 0.15 | À VÉRIFIER : idem ; seuil Ville 15 % | = |
| signals | cycle_min_s | 50.0 | SOURCE : paris.fr, PC Circulation (2020) | = |
| signals | cycle_max_s | 90.0 | SOURCE : idem | = |
| signals | cycle_max_tram_s | 120.0 | SOURCE : idem | = |
| signals | yellow_s | 3.0 | À VÉRIFIER : IISR 6e partie (non relu) | = |
| signals | min_green_s | 7.0 | À VÉRIFIER : template, « valeur de travail, à confirmer DVD » | = |
| signals | all_red_s | 2.0 | À VÉRIFIER : IISR 6e partie (non relu) ; FHWA STM : méthode seulement | = |
| signals | lost_time_per_phase_s | **5.0** | À VÉRIFIER : HCM 6e éd. ch. 19 (non lu), dérivation validator K1 | **4.0** |
| signals.design_flow_ratio | motorway | 0.40 | À VÉRIFIER : choix de travail non sourcé | = |
| signals.design_flow_ratio | trunk | 0.40 | À VÉRIFIER : idem | = |
| signals.design_flow_ratio | primary | 0.35 | À VÉRIFIER : idem | = |
| signals.design_flow_ratio | secondary | 0.30 | À VÉRIFIER : idem | = |
| signals.design_flow_ratio | tertiary | 0.25 | À VÉRIFIER : idem | = |
| signals.design_flow_ratio | default | 0.15 | À VÉRIFIER : idem | = |
| engine | dt_s | 1.0 | À VÉRIFIER : choix de méthode | = |
| engine | stuck_time_s | 300.0 | SOURCE : décision PM (docs/BRIEF.md V1.5) | = |
| adaptation | reassign_frac | 0.10 | SOURCE : décision PM (template, ROADMAP 4a) | = |
| adaptation | flow_convergence | 0.02 | SOURCE : décision PM (template, ROADMAP 4a) | = |
| adaptation | max_iterations | 30 | À VÉRIFIER : choix de méthode | = |
| adaptation | tt_bin_s | 900.0 | À VÉRIFIER : choix de méthode (défaut MATSim à vérifier) | = |
| adaptation | p_guided_values | [0.3, 0.5, 0.7] | SOURCE : décision PM (template, ROADMAP 4a) ; non lu (CLI `--p-guided`, défaut 0,5) | absente |

Soit 7 SOURCE, 19 À VÉRIFIER, 1 écart de valeur à la fixture (tL) et 2 clés absentes de la fixture. `min_storage_veh` n'est pas proposé : la clé absente vaut 1, comportement de référence.
Annexe du TOML (commentaires seulement) : constantes Webster codées en dur dans signals.rs et section [evaporation], hors périmètre.

## 3. Commande PowerShell pour PM (une fois)

Elle ajoute le bloc DEBUT..FIN à la fin de `data/params.toml`, en CRLF, UTF-8 sans BOM. Les sections proposées ne sont pas encore dans `data/params.toml` : pas de table en double, ce que vérifie le test.

```powershell
cd C:\Users\pierr\Documents\paris-twin
Get-FileHash data\params.toml -Algorithm SHA256   # attendu avant : 5B3098F36E448125F76239C7D1564B7E20B2BAE6E7E030AEA2F4F433694F0EA0
$ts = Get-Date -Format yyyyMMdd_HHmmss
Copy-Item data\params.toml "data\params_avant_L4_$ts.toml"
$p = Get-Content docs\params_proposal_full.toml -Raw -Encoding UTF8
$i = $p.IndexOf('# ----- DEBUT'); $bloc = $p.Substring($i, $p.IndexOf('# ----- FIN') - $i) -replace '\r?\n', "`r`n"
[System.IO.File]::AppendAllText("$PWD\data\params.toml", "`r`n" + $bloc, (New-Object System.Text.UTF8Encoding $false))
Get-FileHash data\params.toml -Algorithm SHA256   # attendu après : EB5D305B3E6538D294A92AF72368730BDD07F285C767296E7C6704ECEBF272AF
cd pipeline; uv run python -m pipeline.params_json
```

Le hash « après » est calculé par une simulation Python de la même opération sur une copie : 7 458 → 14 781 octets. Il suppose que `docs/params_proposal_full.toml` a pour SHA-256 (LF) 719A153133D80B66E3DE9BFC2076C327CBD612B6324CB5C7AC915317FC56145F ; si git l'a converti en CRLF, le bloc est normalisé de la même façon et le hash reste valable.

## 4. Vérifications

- `uv run pytest -q -k "params_proposal"` (depuis pipeline/) : 7 passed. Ces tests vérifient :
  - le parse du fichier et du bloc ;
  - une ligne SOURCE par clé ;
  - les écarts à la fixture déclarés ;
  - la présence de toutes les clés de la fixture ;
  - tL = l1 + Y + AR − e = 5 ;
  - l'absence de table en double.
- Export JSON (`pipeline.params_json`) d'une copie complétée, dans le scratchpad : sections attendues, tL = 5.0. Un audit CLI (`--signals-audit`, Paris) a été lancé avec ce JSON : code 0, 2 116 plans, non refusé comme fixture.
- Non vérifié :
  - les sources primaires (HCM, IISR, MATSim, Natterer, PLM) n'ont pas été relues ;
  - la commande PowerShell n'a pas été exécutée sous PowerShell (simulée en Python) ;
  - l'effet de tL = 5 s sur les résultats n'a pas été mesuré (aucun run de calage).
