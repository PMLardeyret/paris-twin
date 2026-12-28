# B4i : demande a priori sans les stations tenues à l'écart (v1)

28 déc. 2026, ADR-010 point 11, réserves V-R2 et AUD-B4i. Code de la demande inchangé (HEAD `6156adf`), graine 20261118. Aucun chiffre de GO / NO-GO produit. Rien n'est commité.

## Commandes (depuis la racine, puis `pipeline/`)

```
cp -n demand/provisional.parquet demand/provisional_v1.parquet
cp -n data/processed/demand_provisional_stats.json data/processed/demand_provisional_v1_stats.json
cd pipeline && uv run --offline --frozen python -m pipeline.demand_provisional
```

14,5 s de mur, 798 Mo de mémoire maximale.

## Empreintes SHA-256

| Fichier | SHA-256 |
|---|---|
| `demand/provisional.parquet` avant = `demand/provisional_v1.parquet` | `35c90ace4b691daee2d30a0f75635fdb9282be1603f797c667c430b40e2f68c0` |
| `demand/provisional.parquet` après | `f4981db6d9ea371c7b6d050e01ffe9756303661dd18b9c083c86a537bbf43a33` |
| stats avant = `data/processed/demand_provisional_v1_stats.json` | `5a6155c495981030945ac1509a8d05b8865c2307e58859733ac8d47914a23a22` |
| `data/processed/demand_provisional_stats.json` après | `4dc44fff603b5c43c023a47e69c417d035d923f2ae7a055c4b5ce070c1033c0c` |

Dans `demand/` et `data/processed/` (hors `interim/`), seuls `provisional.parquet` et ses stats ont changé, hors les deux copies.

## Totaux avant / après

| | Avant (V1.6) | Après |
|---|---|---|
| Trajets sur la journée | 1 407 740 | 1 437 613 |
| Trajets de 8-9 h | 80 216 | 82 471 |
| Trajets touchant une porte | 1 218 732 | 1 244 590 |
| Base avant facteur | 589 707 | 589 707 |
| Facteur d'échelle | 2,388 | 2,438 |
| Stations du facteur et du profil | 869 | 732 |
| Jours | 104 | 62 |
| Corrélation r stations | 0,18 | 0,21 |
| Médiane observé / simulé | 1,73 | 1,72 |
| `splits_sha256` | aucun | `0f93cc6a2cddf444...` |

## Preuve : stations et jours utilisés

Second calcul vers un fichier temporaire, avec espion sur `hourly_profile` (splits lus par `splits_guard` seul). Le Parquet obtenu est identique octet pour octet au fichier livré.

| | Nombre | Hors calage | Tenues ou hors score | Dont bordure (visible) |
|---|---|---|---|---|
| Stations demandées | 738 | 0 | 0 | 10 |
| Stations avec 24 h de données, utilisées | 732 | 0 | 0 | 10 |
| Jours | 62 | 0 | | |

La demande V1.6 et son facteur ne sont pas relus : le facteur est recalculé.

## Contamination et tests

- `splits_guard.check_demand_artifact()`, le contrôle qui refusait dans `calib_report`, passe. `calib_report` n'a pas été lancé en entier.
- Les runs moteur existants ont utilisé l'ancienne demande : `calib_report` les refusera (empreinte différente). Il faut un nouveau run.
- `tests/test_demand_portes.py` : `SHA_BASE` mis à jour, car il figeait l'ancienne demande.
- Pytest : 297 passés, 2 ignorés, 2 échecs sur `signals.lost_time_per_phase_s` (4 contre 5 entre proposition de paramètres et fixture), sans lien avec la demande. Ruff : vert.

## À trancher (non fait)

1. **Jumelles K3.** La demande lit `sensor_edges.parquet` (v1). 14 stations de calage utilisées forment des paires K3 avec 12 stations tenues notées (14 paires), et 8 avec 8 stations hors score (9 paires), selon `doublons_k3_paires_v3.parquet`. Aucune station tenue n'est lue, mais des séries quasi identiques à 12 des 126 tenues notées entrent dans le facteur et le profil. V-R4 dit qu'un module sur base v1 doit exclure les 12 tenues liées : c'est fait pour les stations elles-mêmes, pas pour leurs jumelles. Les retirer change l'ensemble d'entrée : décision à prendre avant de lever V-R2.
2. **Doublons dans le facteur.** La règle « une série dupliquée = une seule mesure » n'est pas appliquée par ce module (v1, pas v3).
3. `provisional_portes_capteurs_v1.parquet` et les variantes `provisional_v1.7*` dérivent d'anciennes demandes ou d'autres traitements : ne pas les utiliser comme modèle final sans contrôle.
4. La métadonnée et la docstring disent encore « V1.6 » et « × 2,388 » (code non touché).
