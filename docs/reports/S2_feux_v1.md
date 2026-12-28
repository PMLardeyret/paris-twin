# 2.1 : feux du secteur Magenta, référence synthétique A (v1)

28 déc. 2026, sim-engineer. Étape d1 du sprint GO (PROGRAMME 2.1, ADR-007 d.4 option A ; recette `FEUX_reference_tuteur_v1.md` § 3, réduite au minimum du GO provisoire). **Aucun chiffre du GO / NO-GO ici, aucune métrique de calage lue.** Rien n'est commité.

## Ce qui change
- **Moteur** : chargeur de plans externes étiquetés `--signal-plans` (`twin_core::signals::read_plans`, `SignalTable::with_external_plans`). Les plans du fichier remplacent les plans reconstruits de leurs nœuds. Refus explicite si : cycle ≠ somme des verts et des interverts, cycle hors [50 ; 90] s, vert < `min_green_s`, décalage hors [0 ; cycle), arête non entrante ou non servie, nœud sans feu, étiquette inconnue. Étiquettes `reference_synthetique_A` / `_B` (`PlanSource`). `wave_offset` fixe la convention des décalages. La provenance du run reçoit `signal_plans` (empreinte), `signal_plans_label` et `signal_plan_labels` (plans par étiquette sur le réseau simulé). La logique de `sim.rs` est inchangée.
- **Pipeline** : `pipeline/pipeline/feux_reference.py` (choix au DEC-log, 5 lignes du 28 déc.).
  - Plans = 92 nœuds à feux du sous-réseau simulé.
  - Cycle commun = `signals.cycle_max_s` = 90 s (params.toml). Un seul plan de jour.
  - Verts : Webster à cycle imposé, y = q / (voies × 1 800), q = maximum sur les heures de pointe (8, 9, 17, 18, 19) de la moyenne horaire des 62 jours de calage. Planchers : vert minimal 7 s et g/C ≥ y observé.
  - Onde verte sur le Bd de Magenta, dans un sens (SE → NO, celui dont les stations ont le plus fort débit de conception moyen : 579 contre 424 véh/h), à la vitesse limite de 30 km/h. 10 feux. Décalage nul ailleurs.

## AUD-R2 réconcilié (83 / 75)
| Ensemble | Plans |
|---|---|
| Sous-réseau simulé (580 arêtes), nœuds à feux avec arête entrante | **92**, tous `reference_synthetique_A` |
| dont nœuds touchés par les 530 arêtes notées (le chiffre de l'audit) | 83 |
| dont centroïde du carrefour dans la fenêtre (le chiffre de la fiche ADR-003) | 75 |
| Plans qui ne servent aucune arête simulée | 3 |
| Feu sans arête entrante (nœud 5102) | aucun plan, dans le moteur comme dans le fichier |

## Sources de y (184 phases)
- **Observé** : 33 phases, à partir de 28 séries (stations de calage hors jumelles, ou de bordure).
- **Débit simulé a priori** : 113 phases. Run en référence C, graines 101-102, demande `c1755d40`, bordure `42c163dd`.
- **Classe** : 20 phases (arêtes hors du sous-réseau ; `design_flow_ratio`, non sourcé).

Aucun carrefour n'a de planchers infaisables. Y maximal par nœud : 0,70. 28 stations ont moins de 10 jours à au moins une heure de pointe ; une station en a 1.

## Preuve qu'aucune série tenue n'entre
`--verif` : **CONFORME**.
- Les plans reconstruits sur les seules lignes admises (stations de calage hors jumelles, de bordure ; jours de calage) sont identiques.
- Toutes les autres lignes ×3 (tenues, hors score, jumelles, jours de validation et de réserve) : plans identiques.
- Témoin (lignes admises ×1,5) : les plans changent.
- `verif_demande_tenues.py --bordure --run-provenance` sur le run A : **CONFORME**.
- Split `0f93cc6a…c8b4`.

## Fichiers (SHA-256)
| Fichier | SHA-256 |
|---|---|
| `data/processed/feux_secteur_refA_v1.parquet` (`--signal-plans`) | `be83478f3d2865472476034f3c8907234a3736c8bb5a31eec243a2662bc86aa3` |
| `data/processed/feux_secteur_refA_v1_stats.json` | `4f2a3939790804c36e05bb761c3a4bead15b740475985ea34de8f28d452850bd` |
| `docs/reports/S2_feux_plans_v1.csv` (versionné, une ligne par nœud-phase) | `c2ab9173e9569baa50263c59fe0a1ca3b2d85f71a1029cad5d61703a1e28267f` |
| `data/processed/signals_audit_v12c_refC_v1.csv` (phases du moteur) | `4a34469ab8ff4aee17fc08873863f812965093d5aa35ab165a8b8297e6cef409` |
| `results/sim/S2_feux_apriori_refC/edges_hourly.parquet` (run a priori, référence C) | `056f65d3f6d03eb5ca3294fd5032ab05778b4130ed05e4ff1b38d14b7e20c7f1` |

Reconstruction, depuis la racine :
1. `engine/target/release/cli --network data/processed/network_paris_v12c_v3.parquet --nodes data/processed/network_nodes.parquet --intersections data/processed/intersections_v12c.parquet --params data/processed/params.json --signals-audit data/processed/signals_audit_v12c_refC_v1.csv --out /tmp/x/o.parquet`
2. La commande 2.8 ci-dessous, sans `--signal-plans`, avec `--seeds 101,102` et la sortie dans `results/sim/S2_feux_apriori_refC/`.
3. `cd pipeline && uv run python -m pipeline.feux_reference --audit ../data/processed/signals_audit_v12c_refC_v1.csv --apriori ../results/sim/S2_feux_apriori_refC/edges_hourly.parquet --verif`

Les trois étapes sont déterministes.

## Tests
- `cargo test --locked --release` : **92 passés**, 0 échec, 4 ignorés. `cargo clippy --all-targets -D warnings` et `cargo fmt --check` : verts.
  - Les 5 tests de vérité de `truth.rs` restent verts.
  - Nouveaux tests (`core/tests/signal_plans.rs`) :
    - **onde verte** (T1 de la recette) : 6 feux espacés de 125 m, 30 km/h, cycle 90 s. Retard moyen aux feux 2 à 6 : 0,00 s avec les décalages de la recette ; 7 à 25 s avec des décalages nuls ; 13 à 19 s avec le signe inversé ;
    - **conservation** à chaque pas, avec plans externes ;
    - **déterminisme** bit à bit (parallèle = séquentiel ; les décalages changent les sorties) ;
    - **pas de blocage** à demande nominale : 10 graines, V/C 0,77-0,83, 0 coincé, 0 rotation ;
    - chargeur : aller-retour Parquet et 8 refus.
- `pytest` : **326 passés**, 2 ignorés. `feux_reference.py` couvert à 94 %. `ruff check` et `ruff format --check` : verts.
- Run réel A, 6-20 h, graines 1-2 :
  - 75 261 trajets par graine, tous arrivés ; 0 coincé, 0 anneau, 0 non routable ;
  - Parquet `9bd8ecc3…13cd` identique à 1 fil et à 20 fils ;
  - **0,20 s de mur par heure simulée** (`docs/PERF.md`).

## Commande pour 2.8 (mise à jour ; depuis la racine)
```
mkdir -p results/sim/S2_go
engine/target/release/cli --network data/processed/network_paris_v12c_v3.parquet \
  --nodes data/processed/network_nodes.parquet --intersections data/processed/intersections_v12c.parquet \
  --signal-plans data/processed/feux_secteur_refA_v1.parquet \
  --params data/processed/params.json --trips demand/provisional.parquet \
  --sector-edges data/processed/secteur_magenta_simule_v1.parquet \
  --border-flows data/processed/bordure_magenta_v2.parquet \
  --start-h 6 --hours 14 --drain-h 1 --seeds 1,2,3,4,5,6,7,8,9,10 \
  --summary results/sim/S2_go/summary.json --out results/sim/S2_go/edges_hourly.parquet
cd pipeline && uv run python ../tools/verif_demande_tenues.py --bordure \
  --run-provenance ../results/sim/S2_go/provenance_demande.json --out ../data/processed/verif_demande_tenues_s2_go.json
```
- Contrôle : la provenance doit porter `signal_plans_label` = `reference_synthetique_A` et `signal_plan_labels` = [[`reference_synthetique_A`, 92]].
- Référence C (T3, borne basse) : même commande sans `--signal-plans`, autre dossier de sortie.
- Sensibilité `--border-k` : inchangée (S2_bordure_v2).

## Reste à faire (hors du minimum du GO)
- **Plancher piéton** (vert ≥ L + 1 s ; dérivation du tuteur, non validée) : non appliqué. En diagnostic, 43 phases sur 92 nœuds sont sous ce plancher, dont 6 sur l'axe de l'onde ; écart maximal 16 s. Le vert de l'axe est donc probablement surestimé (jusqu'à 73 s sur 90). Décision de PM.
- Vert minimal : 7 s (params.toml) contre 6 s (IISR) ; inchangé.
- Plages horaires 12-14 h et nuit ; ondes sur les autres axes ; variante B (80 s, 20 km/h) ; carrefours à plus de 2 phases ; T2 Grands Boulevards 2013 (**reporté**, données à archiver).
- 2.3 : 20 phases à y de classe, non sourcé, et 113 à débit simulé a priori.
- Sur le Bd de Magenta, l'onde suit la boucle à sens unique 7636-3528-6190-5103-7638 (même nom OSM, R5 « fourche ») ; l'ancre est le nœud 5103.

## Points à relire par le validator
1. Circularité assumée : les débits des stations de calage fixent les verts (recette, ADR-007 d.4). Le GO note ensuite les mêmes stations.
2. Le débit simulé a priori vient d'un run en référence C, lui-même borné par ses feux.
3. Le choix du sens de l'onde se fait sur la moyenne de 3 et 4 stations.
4. `verts()` repartage sous le vert minimal ; le `webster_greens` du moteur peut, lui, dépasser le cycle.
5. Pour plusieurs séries sur un même arc (15 arcs), on prend le maximum.
