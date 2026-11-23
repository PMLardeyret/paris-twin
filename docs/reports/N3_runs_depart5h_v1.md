# N3 : runs départ 5 h, V1.7 + N1 et V1.7 + N1 + N2 v2 (v1)

sim-engineer, 2026-11-22. Décision PM O3 (`docs/decisions/DEC-log.md`, O1-O8). **Résultat : les deux runs ont été arrêtés à 2 h de mur sans finir (consigne N3). Aucune mesure de trafic n'est disponible.** Rien n'a été modifié : moteur, demandes, constantes, splits, stations et jours tenus à l'écart. Rien n'est commité hors ce rapport et `docs/INFRA.md`.

## Configuration (protocole M5 à l'identique, graine 1)

- Binaire `engine/target/release/cli.exe` reconstruit depuis `main` (`cargo build --release` : rien à recompiler), SHA-256 `5aa72341552ceddf6065ac551d83d6f61de79973340ada2a980a07feec8616a4` (= binaire N1 de `docs/PERF.md`).
- Entrées, SHA-256 vérifiés avant lancement (identiques à M5) :
  - réseau `network_paris_v12c_v3.parquet` `d09e763889e82f15e17561d7feae7508b6f0a34a4421507750a8af8c91bf1074` ;
  - `intersections_v12c.parquet` `ad1467d2c48970aa7b3bfc0b1d6a4b4f14f97fac2ec995f1bf8b282edfcb0272` ;
  - `network_nodes.parquet` `45408912c054fe7012088c3d5dac558c8c39672a48b6336e85c006b497c39ded` ;
  - `uturns_osm.parquet` `003c6d0b5020aa90b86f37922c38a2cfa22d4f6479b188aa7623c0423d248fbc` ;
  - `params.json` (lu par le moteur) `4231960df745b5c2de345db231a76fd3e3f3947ee5ce7f13cdb066bda24b937b`, `params_fixture: false` ;
  - `data/params.toml` `1961aeb8a3337edda950f2f1a3e6c890b074f38f4ba10a00d1d8a2ba16502ccb` (N6). Il ne contient pas `engine.cycle_stuck_time_s` : la recopie O6 n'est pas faite, le moteur prend le défaut de code 30 s (écrit `cycle_stuck_time_s: 30.0` dans la provenance N1) ;
  - (A) demande V1.7 `demand/provisional_v1.7_v2.parquet` `8f18e32343bc9d6ed916ee454408ed5e220f52331ee2e03cccbe333b00260c16` ;
  - (B) demande N2 v2 `demand/provisional_v1.7_n2v2.parquet` `7397d7518a539295b03275c32c86bf90e5983efe969a4ef9925098c39e564954` (artefact de diagnostic, volume d'échange non identifié, `N2v2_validation_v1.md`).
  Les deux SHA de demande sont confirmés par le moteur dans `provenance_demande.json`.
- Commande (script `results/sim/N3_depart5h/run.sh`, `cmd.txt` dans chaque dossier) :
  `RAYON_NUM_THREADS=9 engine/target/release/cli.exe --network data/processed/network_paris_v12c_v3.parquet --nodes data/processed/network_nodes.parquet --intersections data/processed/intersections_v12c.parquet --params data/processed/params.json --trips <demande> --start-h 5 --hours 14 --drain-h 1 --seeds 1 --assign --max-iterations 5 --summary <d>/summary.json --ring-log <d>/rings.csv --out <d>/edges_hourly.parquet`
  Seules différences avec M5 : `--seeds 1` (au lieu de 1,2,3) et 9 fils par run (A et B lancés en même temps sur 18 fils). Le nombre de fils ne change pas les sorties (déterminisme 1/18 fils vérifié en M5 et N1).

## Déroulement

| Run | Début | Arrêt | Mur | Code | Sorties |
|---|---|---|---|---|---|
| A (V1.7 + N1) | 13:51 | 15:52, `taskkill` à 2 h (garde-fou) | 7 298 s | 1 | `cmd.txt`, `log.txt` (en-tête seul), `provenance_demande.json` |
| B (V1.7 + N1 + N2 v2) | 13:51 | 15:52, idem | 7 297 s | 1 | idem |

Le CLI n'écrit le résumé, les anneaux, le Parquet et les lignes par itération qu'à la fin de la graine : un run interrompu ne laisse **aucune mesure partielle**. Je ne sais pas à quelle itération chaque run en était.

## Pourquoi : la limite de 2 h est sous le temps de M5 pour une graine

La simulation d'une graine est séquentielle (seuls le routage et le calcul du gap utilisent les fils : M5 `s1_5-9h`, mur de simulation 20-25 s à 1 et à 18 fils). Une graine seule ne va donc pas plus vite que dans le run M5 à trois graines. Décompte de M5 graine 1 (`results/sim/M5_depart5h/s123_t18/log.txt`, avant N1) :
- simulation : 1 059 + 999 + 1 091 + 1 095 + 1 847 + 1 011 = 7 102 s pour 6 simulations ;
- gap 1 271 s, routage 72 s ;
- mur de la graine 8 460 s (2,35 h), **déjà au-dessus de 2 h**.

Avec le surcoût N1 (+11 à 25 % sur la simulation, `PERF.md`), la projection pour A est d'environ 9 300 à 10 300 s (2,6 à 2,9 h). C'est une projection, pas une mesure : elle suppose que N1 ne change pas l'ampleur du blocage, ce qui est justement inconnu. J'aurais dû signaler ce conflit avant le lancement.

## Tableau A vs B vs M5 (demandé)

| Mesure | A (V1.7 + N1, g1) | B (N2 v2 + N1, g1) | M5 g1 (avant N1, **non comparable** pour coincés/rotations) |
|---|---|---|---|
| Anneaux : relevés / taille max / premier-dernier relevé | non mesuré | non mesuré | 758 relevés / 122 / 7:20-19:59 ; 37 des 42 arêtes du premier anneau encore en anneau au dernier relevé |
| Edie 8 h, moteur / hors périph. (km/h) | non mesuré | non mesuré | 8,50 / 8,86 |
| En route à 10 h / 20 h | non mesuré | non mesuré | 172 571 / 950 033 |
| Coincés (véhicules / occurrences) | non mesuré | non mesuré | 30 216 (2,48 %) / 66 987 |
| `rotations_cycle`, somme O1 | non mesuré | non mesuré | sans objet (pas de règle N1) |
| GEH < 5 calage, 8 h / 18 h (Σ M/Σ C) | non mesuré | non mesuré | 18,0 % (0,59) / 0,0 % (0,0017), 489-490 stations, 62 jours |
| GEH < 5, 8-9 h + 17-18 h / 5-18 h | non mesuré | non mesuré | 7,6 % / 9,5 % |
| Σ sim/Σ obs à 8 h : près des portes / dont sens entrant / milieu / loin | non mesuré | non mesuré | 0,78 / 0,93 / 0,51 / 0,43 (203 / 103 / 193 / 93 stations) |
| Entrants aux portes à 8 h : demande / débit simulé des 48 arêtes d'origine | 76 818 / non mesuré | non mesuré | 76 818 / 33 962 |

La colonne M5 g1 est recalculée par le script N3 (`metrics_M5_g1.json`) ; elle reproduit les chiffres de `M5_run_depart5h_v1.md` (GEH 8 h 18,0 %, Edie 8,50 / 8,86 km/h).

## Script d'indicateurs prêt (non exécuté sur A et B)

`results/sim/N3_depart5h/n3_metrics.py`, lancé depuis la racine :
`uv run --project pipeline python results/sim/N3_depart5h/n3_metrics.py RUN_DIR OUT_JSON [SEED]`.
Il reprend `m5_metrics.py` et ajoute :
- les anneaux depuis `rings.csv` (premier et dernier relevé, persistance des arêtes) ;
- en route à 10 h et 20 h ;
- coincés en véhicules et en occurrences, `rotations_cycle` (dont au rouge, par heure) et la somme O1 = coincés (véhicules) + `rotations_cycle`, rapportée aux injectés ;
- Σ sim/Σ obs par groupe de stations N2 v2 (près ≤ 1,5 km, dont sens entrant ou sortant d'après la porte la plus proche ; milieu ; loin ≥ 3 km) à 8 h et 18 h, stations et jours de calage via `splits_guard` ;
- les entrants de la demande à 8 h et le débit simulé sur leurs arêtes d'origine.

Point de définition pour O1 : dans le moteur, chaque véhicule déplacé par une rotation de cycle est déjà compté dans les coincés (`rotate_cycle` → `stuck_total` et `mark_stuck`, `engine/core/src/sim.rs` l. 959-961). La somme O1 compte donc deux fois ces véhicules : véhicule + rotation. C'est une borne haute. Je l'applique telle que PM l'a décidée, avec la décomposition à côté.

## Vérifications

- `cargo test --release` (engine/) : code 0, 63 tests passés, 4 ignorés comme en N1. Les 5 tests obligatoires (t1 conservation, t2 Webster, t3 diagramme fondamental, t4 déterminisme, t5 pas de blocage, avec t5b, t5c et t5d) sont verts.
- `cargo clippy --all-targets -- -D warnings` : code 0.
- Code moteur non modifié (`git status` sans changement dans `engine/`).
- Script N3 rejoué sur M5 graine 1 : chiffres conformes au rapport M5.

## Options pour PM (rien n'est lancé)

1. Relever la limite de mur à environ 3,5 h par run, avec le même protocole : A et B en parallèle, environ 3 h de mur au total.
2. Garder 2 h et réduire le protocole (moins de réaffectations, ou départs 5-12 h). Les résultats ne seraient alors plus comparables à M5.
3. Changement moteur, hors du périmètre N3 : écrire les lignes d'itération au fil de l'eau, voire un point de reprise par itération. Un run interrompu laisserait alors des mesures.

## Points pour validator

1. L'arrêt à 7 298 s et 7 297 s est fait par un garde-fou fondé sur le PID (`taskkill`, après 7 150 s de veille, lancé 2 min après les runs). Les journaux sont dans le dossier des tâches de la session, résumés ci-dessus.
2. Projection 2,6-2,9 h : extrapolation depuis M5 g1 et le surcoût N1, pas une mesure.
3. Définition de la somme O1 (double comptage, ci-dessus).
4. Définition « entrant » d'une station près de plusieurs portes : sens par rapport à la porte la plus proche.
