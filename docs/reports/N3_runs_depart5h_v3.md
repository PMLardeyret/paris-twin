# N3 : runs départ 5 h, V1.7 + N1 (A) et V1.7 + N1 + N2 v2 (B) (v2)

sim-engineer, 2026-11-23. Décision PM O3 (`docs/decisions/DEC-log.md`, O1-O8). La v1 (`N3_runs_depart5h_v1.md`) est conservée : elle rapporte l'arrêt à 2 h, limite que le coordinateur a reconnue comme une erreur de brief. La relance s'est faite avec un plafond de 4 h par run.

**Résultat :**
- **A** est terminé en 8 019 s de mur.
- **B** n'est pas terminé en 4 h. Il a été arrêté à 64 289 s de mur, soit 17 h 51, avec 3 h 13 de CPU. Il n'a laissé aucune sortie (voir § B).
- **Aucun chiffre de trafic de B**, donc pas de comparaison A / B.
- Rien n'a été modifié : moteur, demandes, constantes, splits, stations et jours tenus à l'écart. Rien n'est commité.

> 1 graine, demande provisoire (V1.7 : volume 5-11 h = 1,205 × profil par construction ; entrants près des portes surestimés). Aucun chiffre ci-dessous n'est destiné au mémoire.

## Configuration (protocole M5 à l'identique, graine 1)

- Binaire `engine/target/release/cli.exe` reconstruit depuis `main` (rien à recompiler), SHA-256 `5aa72341552ceddf6065ac551d83d6f61de79973340ada2a980a07feec8616a4` (binaire N1).
- Entrées, SHA-256 vérifiés avant chaque lancement, identiques à M5 :
  - réseau `network_paris_v12c_v3` `d09e7638…1074` ;
  - `intersections_v12c` `ad1467d2…0272` ;
  - nœuds `45408912…9ded` ;
  - demi-tours OSM `003c6d0b…fbc` ;
  - `params.json` `4231960df745b5c2de345db231a76fd3e3f3947ee5ce7f13cdb066bda24b937b` (`params_fixture: false`).
- Fichier des constantes : `data/params.toml` `1961aeb8a3337edda950f2f1a3e6c890b074f38f4ba10a00d1d8a2ba16502ccb`. **Il ne contient pas `engine.cycle_stuck_time_s`** : la recopie O6 n'est pas faite. Le moteur prend son défaut de 30 s, inscrit dans la provenance de A (`cycle_stuck_time_s: 30.0`) et dans `summary.json`.
- Demandes :
  - (A) `demand/provisional_v1.7_v2.parquet` `8f18e32343bc9d6ed916ee454408ed5e220f52331ee2e03cccbe333b00260c16`, 1 216 880 trajets dans la fenêtre ;
  - (B) `demand/provisional_v1.7_n2v2.parquet` `7397d7518a539295b03275c32c86bf90e5983efe969a4ef9925098c39e564954`, artefact de diagnostic, volume d'échange non identifié.
  - Les deux SHA sont confirmés par le moteur dans `provenance_demande.json`.
- Commande (`results/sim/N3_depart5h/run.sh NOM DEMANDE 9`, recopiée dans `cmd.txt`) :
  `RAYON_NUM_THREADS=9 engine/target/release/cli.exe --network data/processed/network_paris_v12c_v3.parquet --nodes data/processed/network_nodes.parquet --intersections data/processed/intersections_v12c.parquet --params data/processed/params.json --trips <demande> --start-h 5 --hours 14 --drain-h 1 --seeds 1 --assign --max-iterations 5 --summary <d>/summary.json --ring-log <d>/rings.csv --out <d>/edges_hourly.parquet`
  - Différences avec M5 : 1 graine et 9 fils par run, avec A et B lancés ensemble (M5 : 3 graines, 18 fils).
  - Le nombre de fils ne change pas les sorties (déterminisme 1 / 18 fils vérifié en M5 et N1).
- Indicateurs : `uv run --project pipeline python results/sim/N3_depart5h/n3_metrics.py <run> <json> [graine]`, depuis la racine.
  - Stations et jours de calage via `splits_guard` (split `3d002526…`) : 489-490 stations, 62 jours.
  - GEH par heure, vidange (heure 19) exclue.
  - Edie moteur : toutes les arêtes. Edie hors périphérique : `calib_report.edie_speed`, longueur effective 5,5 m.
  - La colonne M5 g1 est recalculée par le même script (`metrics_M5_g1.json`) et reproduit `M5_run_depart5h_v1.md`.

## Runs

| Run | Début | Fin | Mur | Code | Parquet SHA-256 |
|---|---|---|---|---|---|
| A (`A_v17_s1_v2`) | 22/11 15:55 | 22/11 18:09 | 8 019 s (2,23 h) | 0 | `9a65d28b5e7c5c60a77eb542b8240a8ec991f72f07f7b922b9c67c5dfa554d45` |
| B (`B_n2v2_s1_v2`) | 22/11 15:55 | 23/11 09:46, `taskkill` | 64 289 s ; CPU 3 h 13 min 26 s (`Get-Process`, juste avant l'arrêt) | 1 | aucune sortie |

### B : non terminé en 4 h, et arrêté bien après 4 h (faute de ma part)

Le garde-fou d'arrêt à 4 h (une veille de 14 390 s en arrière-plan, puis `taskkill` sur le PID) n'a rien écrit et n'a rien tué. La veille de contrôle lancée à 17:56 n'a rien écrit non plus. Les processus d'arrière-plan de la session ont donc été interrompus, sans que je l'aie vu. B a tourné jusqu'au contrôle du coordinateur, le 23/11 à 09:46, et je l'ai arrêté à ce moment.
- Mur 17,9 h pour 3,2 h de CPU. Le processus n'a donc pas calculé en continu, peut-être à cause d'une mise en veille de la machine (non vérifié).
- Le CLI n'écrit les lignes par itération, le résumé et le Parquet qu'à la fin de la graine. **L'itération atteinte est inconnue** : le journal ne contient que l'en-tête.
- Repère, non concluant : A a utilisé environ 7 255 s de simulation séquentielle, plus environ 725 s de gap et 30 s de routage sur 9 fils. Les 11 606 s de CPU de B dépassent la seule simulation de A, sans qu'on puisse en déduire l'avancement de B.

## A vs M5 graine 1 (B non mesuré)

« Heure h » = h:00-(h+1):00 ; un relevé par minute. **Les coincés et les rotations ne sont pas comparables avec M5** (avant N1, décision O1).

| Mesure | A : V1.7 + N1, g1 | B | M5 g1 : avant N1 |
|---|---|---|---|
| Anneaux, relevés totaux (vidange comprise) | 671 | non mesuré | 758 |
| Anneaux, heure 8 : relevés / taille max | 46/60 / 87 | non mesuré | 60/60 / 42 |
| Anneaux, taille max du run (heure) | 191 (19, vidange) | non mesuré | 122 (19) |
| Premier relevé / dernier | 7:23 / 19:59 | non mesuré | 7:20 / 19:59 |
| Arêtes du premier anneau (42) encore en anneau au dernier relevé | 16 | non mesuré | 37 |
| Edie 8 h, moteur / hors périph. (km/h) | 8,50 / 8,78 | non mesuré | 8,50 / 8,86 |
| En route à 10 h (fin de l'heure 9) | 171 624 | non mesuré | 172 571 |
| En route à 20 h (fin du run) | 936 822 (77,0 %) | non mesuré | 950 033 (78,1 %) |
| Arrivés | 280 058 | non mesuré | 266 847 |
| GEH < 5, heure 8 (Σ M/Σ C) | 17,6 % (0,591) | non mesuré | 18,0 % (0,591) |
| GEH < 5, heure 18 (Σ M/Σ C) | 0,0 % (0,0023) | non mesuré | 0,0 % (0,0017) |
| GEH < 5, heures 8, 9, 17, 18 / heures 5-18 | 7,5 % / 9,5 % | non mesuré | 7,6 % / 9,5 % |
| Σ sim/Σ obs, 8 h : près (203) / dont entrant (103) / dont sortant (100) | 0,778 / 0,923 / 0,607 | non mesuré | 0,779 / 0,930 / 0,599 |
| Σ sim/Σ obs, 8 h : milieu (193) / loin (93) | 0,507 / 0,431 | non mesuré | 0,507 / 0,429 |
| Σ sim/Σ obs, 18 h : tous groupes | 0,002-0,003 | non mesuré | 0,000-0,006 |
| Entrants aux portes, 8 h : trajets de la demande / débit simulé des 48 arêtes d'origine | 76 818 / 33 882 | non mesuré | 76 818 / 33 962 |
| Réaffectation : variation finale des flux | 6,6 %, non convergée | non mesuré | 8,5 %, non convergée |

### Coincés et rotations (décision O1) et décomposition

| | A | M5 g1 (non comparable) |
|---|---|---|
| Coincés, véhicules distincts (`coinces_cumules`) | 54 699 (4,50 % des injectés) | 30 216 (2,48 %) |
| Coincés, occurrences (`stuck_total`) | 212 571 | 66 987 |
| `rotations_cycle` (événements), dont au rouge | 1 336, dont 1 231 au rouge | sans objet |
| `rotations_au_rouge` (toutes règles) | 2 606 | 834 |
| **Somme O1 = coincés (véhicules) + `rotations_cycle`** | **56 035 (4,60 %)**, critère < 1 % non tenu | sans objet |
| Somme sur occurrences + `rotations_cycle` | 213 907 (17,6 %) | sans objet |

`rotations_cycle` par heure, de 5 h à 19 h : 0, 0, 36, 53, 55, 61, 108, 150, 144, 141, 147, 163, 116, 86, 76.

**Décomposition et double comptage.** Chaque véhicule déplacé par une rotation de cycle est déjà compté dans les coincés (`engine/core/src/sim.rs` l. 959-961, `rotate_cycle` : `stuck_total += 1` et `mark_stuck`). La somme O1 compte donc ces véhicules une fois comme coincés et une fois comme rotation.
- Le moteur n'expose pas séparément le nombre de déplacements dus aux rotations de cycle.
- Un cycle a au moins 2 arêtes, donc ces déplacements sont au moins 2 672 (2 × 1 336) parmi les 212 571 occurrences.
- Combien de véhicules distincts n'ont été coincés que par une rotation de cycle : inconnu sans nouveau compteur, donc sans changement moteur (hors N3).

## Constats (diagnostic, rien n'est corrigé)

1. **N1 ne lève pas le blocage généralisé de l'après-midi.** En route à 20 h : 936 822 contre 950 033. L'Edie est sous 0,15 km/h dès 13 h. GEH de 13 h à 18 h : 0 à 0,4 %. Les indicateurs de 5 h à 8 h sont presque identiques à M5 g1.
2. **L'anneau de Bercy / Charenton se forme encore à 7 h 23** avec les mêmes 42 arêtes. Il ne reste en place que sur 16 de ces arêtes au dernier relevé, contre 37 en M5. Mais les anneaux deviennent plus grands : jusqu'à 191 arêtes, contre 122. La part de relevés avec anneau baisse peu : 671 contre 758. La rotation déplace l'anneau plus qu'elle ne le dissout (réserve R6 de N1).
3. Les coincés en véhicules passent de 2,48 % à 4,50 %. Les occurrences sont multipliées par 3,2. Cela vient de la règle N1, qui fait tourner des anneaux de 40 à 190 arêtes (1 336 rotations, 92 % au rouge, réserves R1 et R3).

## Temps

- Sans changement de structure depuis N1. Mesure du coût de N1 sur un run long :
  - simulation seule de A : 1 090 à 1 324 s par itération pour 15 h, soit 73 à 88 s par heure simulée, avec 2 runs simultanés ;
  - M5 g1, sans N1 et avec 3 graines simultanées : 999 à 1 095 s, sauf une itération perturbée à 1 847 s ;
  - total de simulation 7 255 s contre 7 102 s.
- Gap 725 s et routage 30 s (9 fils), contre 1 271 s et 72 s pour M5 g1 (18 fils partagés entre 3 graines).
- h-cœur : `docs/INFRA.md`. A : CPU non mesuré, environ 2,2 h (simulation séquentielle) à 2,5 h. B : 3,2 h mesurées.

## Vérifications

- `cargo test --release` (engine/), lancé le 22/11 : code 0, 63 passés, 4 ignorés. Les 5 tests obligatoires sont verts : t1 conservation, t2 Webster, t3 diagramme fondamental, t4 déterminisme, t5 pas de blocage (avec t5b, t5c et t5d).
- `cargo clippy --all-targets -- -D warnings` : code 0. Moteur non modifié.
- Indicateurs de A recalculables depuis `results/sim/N3_depart5h/A_v17_s1_v2/` (`log.txt`, `summary.json`, `rings.csv`, `edges_hourly.parquet`) et `metrics_A.json`.
- Non vérifié :
  - déterminisme de A, faute de second run ;
  - SHA de A à 18 fils ;
  - cause de la lenteur de B (mise en veille ou blocage plus lourd) ;
  - itération atteinte par B.

## Options pour B (PM)

1. Relancer B seul, avec un garde-fou indépendant de la session (par exemple une tâche planifiée Windows, ou PM présent) et la machine empêchée de se mettre en veille.
2. Ajouter au CLI l'écriture des lignes d'itération au fil du run (changement moteur, hors N3).

## Points pour validator

1. Le dépassement du plafond de 4 h pour B (17,9 h de mur, 3,2 h de CPU) et la défaillance du garde-fou.
2. La définition de la somme O1 et son double comptage ; la borne basse de 2 672 déplacements.
3. « Entrant » pour une station proche de plusieurs portes : sens par rapport à la porte la plus proche.
4. La lecture du constat 2 (anneau déplacé, non dissous) à partir de `rings.csv`, dernier relevé contre premier relevé.
5. La comparaison avec M5 g1 : 2 runs simultanés contre 3 graines simultanées, ce qui affecte les temps mais pas les sorties.

## Corrections après validation (v3 = v2 + ce paragraphe ; cf. N3_validation_v1.md)
- B : non terminé à cause (au moins en partie) d'une veille machine (Kernel-Power 18:13 → 09:45) ; ~2,3 h éveillé seulement. Ne pas lire « B dépasse 4 h » comme un échec du modèle.
- « Entrant » : sens par l'aval de l'arête la plus proche de Notre-Dame (centre approché) ; ~8 % de stations ambiguës.
- Anneau : lire « propagé, non dissous » (1 207 arêtes distinctes contre 502 en M5 g1), pas « déplacé ».
- Tailles d'anneaux : relevés, pas cycles tournés. Aucune attribution causale à N1 sur 1 graine ; A est hors plage M5 (3 graines) sur coincés, relevés, en route à 20 h : « presque identique » à bannir.
- « Entrants 8 h » : grandeurs non homogènes. « Coût de N1 » non mesuré. Constante 30 s = défaut codé. Déterminisme de A non vérifié.
- O1 : coincés 4,50 % contiennent déjà les rotations ; PM doit redéfinir.
