# S6 : protocole gelé du GO v2, fichiers et commandes (v1)

29 déc. 2026, data-engineer. ADR-010 p.24-29. **Préparation seule : ni le run GO ni `calib_report` n'ont été lancés, aucune métrique GO lue.** Rien n'est commité.

## 1. Ce qui est gelé
- Seuils de PROGRAMME l. 47 (somme horaire < 10 %, GEH < 5 ≥ 55 %), 27 séries, jours de calage, 10 graines (1 à 10), fenêtre 6 h + 14 h, vidange 1 h.
- Plans `feux_secteur_refA_v3` (plancher piéton), bordure observée figée, affectation statique à l'équilibre BPR α = 0,15, β = 4 (signés, p.25).
- Demande principale : couches en composition centrale **SANS Rivoli** (p.26). Variante AVEC Rivoli publiée, pour information.
- **Un seul test de GO** (p.27). Repli en cas de NO-GO inchangé (ADR-010 p.14 et 17).
- **Déclaré à l'avance, information sans verdict** : états du trafic observés contre simulés (section « État de trafic » de `calib_report`). Constat antérieur (S5_offre_audit_v1) : environ 24 % des heures de pointe observées non fluides, 4 % en simulation.
- **Aucune correction d'offre** (p.24) : le modèle ne peut pas reproduire la saturation observée ; le test des états est voué à l'échec pour cette raison. Le rapport v2 l'écrit.
- Population synthétique (p.29) : si les fichiers ne sont pas déposés, test sans 2.3, et le rapport le dit. S'ils le sont à temps, la demande change : nouvelle version de ce protocole avant tout run.

## 2. Fichiers (SHA-256)
| Fichier | SHA-256 |
|---|---|
| `demand/provisional_couches_v2.parquet` (**principale**, sans Rivoli) | `c52027fd7dab4ae7d79c2a8e71156e2225b395f5889cb6d02e700e484850bbec` |
| `data/processed/demand_provisional_couches_v2_stats.json` | `4eabf22b2a77f71893294017ce3854e15ace8c12608d6a16a5aff6a9bf61a58a` |
| `demand/provisional_couches_v1.parquet` (variante, avec Rivoli, inchangée) | `0d6be089299231e5c6eb279d772d694237f2e670d7f9989619c5ba18c7a0e037` |
| `data/processed/demand_provisional_couches_v1_stats.json` | `fcc7aa927172cf8fe4da2b22fe6aaf6f8e4d8820af83c15add0c7f98429f966f` |
| `data/processed/network_paris_v12c_v3.parquet` | `d09e763889e82f15e17561d7feae7508b6f0a34a4421507750a8af8c91bf1074` |
| `data/processed/network_nodes.parquet` | `45408912c054fe7012088c3d5dac558c8c39672a48b6336e85c006b497c39ded` |
| `data/processed/intersections_v12c.parquet` | `ad1467d2c48970aa7b3bfc0b1d6a4b4f14f97fac2ec995f1bf8b282edfcb0272` |
| `data/processed/params.json` | `4231960df745b5c2de345db231a76fd3e3f3947ee5ce7f13cdb066bda24b937b` |
| `data/processed/feux_secteur_refA_v3.parquet` | `8c9689845b5fbd7e7098531a0569ccc3649ebb5e65e6579ecc1a5144411efc24` |
| `data/processed/secteur_magenta_simule_v1.parquet` | `aaf8fc4fb8a842e813511e7a3b8707d7073a60952fc87372cf50a191331f004b` |
| `data/processed/secteur_magenta_score_v1.parquet` | `5114b637fc3e713a91668e57526621b9edfe70417e78565e27f9f3b82badc7ae` |
| `data/processed/bordure_magenta_v3.parquet` (flux observés, **inchangés**) | `42c163dd65eab30d76a00b79bb7be3ce957a7966dec090bbfdd6744decd547ea` |
| `data/processed/sensor_edges_v4.parquet` | `bc005847f8949920a2e7991091dd31f6aa4087be95176a81049b8642f0b534a6` |
| `data/processed/doublons_k3_paires_v4.parquet` | `617358add179d2f7aaa97a14806a29b2ee7440067368e6ee45592ad9badc9609` |
| `engine/target/release/cli` (avec `--border-only`) | `9ed25b26186050c292c23bb2081badd8c2e253aed91bba72047735c9817f38a3` |

Demande principale : 1 383 314 trajets par jour (car 739 975, motorcycle 257 167, van 219 366, taxi 88 138, hgv 39 926, bus 38 742), facteur d'échelle 1,255, graine 20261118. Source des ratios : Ville de Paris, compositions de novembre 2022 (limite : rien après). Le moteur ne lit pas `classe`.

## 3. Preuves
- Demande v2 : 4 constructions identiques (livrée, deux relances dont une à `POLARS_MAX_THREADS=1`, reconstruction du vérificateur).
- V-R2 demande (`data/processed/verif_demande_tenues_s6_couches_v2.json`) : CONFORME ; 496 stations, 62 jours, 39 118 871 lignes brouillées sans effet, témoin sensible.
- Bordure a priori : produite avec `--border-only` (aucune simulation) dans `results/sim/S6_bordure_v2/`. Témoin de l'option : sur `provisional.parquet`, les 10 `bordure_s*.csv` (`results/sim/S6_bordure_temoin/`) sont identiques octet pour octet à ceux du run complet `results/sim/S5_eq`.
- V-R2 bordure : voir section 6.

## 4. Commandes du GO v2 (NON LANCÉES)
Run (depuis la racine, environ 6 min, 4,6 Go d'après S5_affectation_v1) :
```bash
mkdir results/sim/GO_v2
/usr/bin/time -v engine/target/release/cli --network data/processed/network_paris_v12c_v3.parquet \
  --nodes data/processed/network_nodes.parquet --intersections data/processed/intersections_v12c.parquet \
  --params data/processed/params.json --trips demand/provisional_couches_v2.parquet \
  --signal-plans data/processed/feux_secteur_refA_v3.parquet \
  --sector-edges data/processed/secteur_magenta_simule_v1.parquet \
  --border-flows data/processed/bordure_magenta_v3.parquet \
  --static-assign --bpr-alpha 0.15 --bpr-beta 4 --bpr-source "BPR 1964, signes PM : ADR-010 p.25" \
  --start-h 6 --hours 14 --drain-h 1 --seeds 1,2,3,4,5,6,7,8,9,10 \
  --summary results/sim/GO_v2/summary.json --out results/sim/GO_v2/edges_hourly.parquet \
  > results/sim/GO_v2/run.log 2>&1
```
Contrôle V-R2 sur ce run (depuis `pipeline/`), avant lecture du rapport :
```bash
uv run python ../tools/verif_demande_tenues.py --couches --bordure \
  --demande ../demand/provisional_couches_v2.parquet \
  --stats ../data/processed/demand_provisional_couches_v2_stats.json \
  --run-provenance ../results/sim/GO_v2/provenance_demande.json \
  --out ../results/sim/GO_v2/verif_demande_tenues.json
```
`calib_report` (depuis `pipeline/`) :
```bash
uv run python -m pipeline.calib_report --run ../results/sim/GO_v2/edges_hourly.parquet \
  --report ../docs/reports/GO_provisoire_v2.md \
  --network ../data/processed/network_paris_v12c_v3.parquet \
  --demande ../demand/provisional_couches_v2.parquet \
  --demande-stats ../data/processed/demand_provisional_couches_v2_stats.json \
  --secteur-aretes ../data/processed/secteur_magenta_score_v1.parquet \
  --secteur-stations au_moins_une --go-secteur
```

## 5. Variante AVEC Rivoli (information, sans verdict)
Mêmes trois commandes, en remplaçant : `GO_v2` par `GO_v2_avec_rivoli`, `provisional_couches_v2` par `provisional_couches_v1` (Parquet et stats), et `--report` par `../docs/reports/GO_provisoire_v2_variante_rivoli.md`. `calib_report --go-secteur` imprimera un « verdict » sur la variante : **il ne compte pas** (p.27), seul celui de la demande principale vaut.

La variante `2rm_hors` (S5_couches_v1) n'est pas dans le protocole.

## 6. V-R2 sur la bordure
`results/sim/S6_bordure_v2/verif_demande_tenues.json` (sha256 `153599fb…`) : **CONFORME**, code 0. Demande v2 (496 stations, 62 jours) et bordure (6 stations transmises, 62 jours, 39 722 692 lignes brouillées sans effet, témoin sensible). La provenance du run de bordure cite la demande, les flux observés et le secteur vérifiés. Flux observés reconstruits identiques (`42c163dd…`). Affectation : 15 heures sur 15 convergées (écart relatif max 9,75e-4). 5 min 48 s, 1,9 Go, 20 fils. `bordure_s1.csv` `debc33b9…`, flux d'équilibre `80d6328f…` : le run GO v2 doit les reproduire à l'identique.

## 7. Changements de code (plomberie seulement, aucune définition de critère touchée ; à relire par le validator)
- `engine/cli/src/main.rs` : option `--border-only` (écrit les flux de bordure, provenance `statut = bordure_seule`, aucune simulation). `calib_report` refuse ce statut (il exige `termine`).
- `pipeline/pipeline/calib_report.py` : options `--demande` et `--demande-stats` (ensemble). Sans elles, `calib_report` aurait refusé le run (demande différente de `provisional.parquet`).
- `tools/verif_demande_tenues.py` : reconstruit la variante inscrite dans les stats ; accepte `bordure_seule`.
- `docs/params_proposal.toml` : statut de `[s5_affectation]` (signé, p.25). Les lignes « NON signées » restent dans le texte par défaut de `--bpr-source` du moteur : les commandes passent donc `--bpr-source` explicitement.
