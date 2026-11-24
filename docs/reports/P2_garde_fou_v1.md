# P2 : garde-fou de progression du CLI et relance de B (v1)

sim-engineer, 2026-11-23. Décision PM P2 (`docs/decisions/DEC-log.md`, § P1-P10, point 2). Contexte : `N3_runs_depart5h_v3.md` (§ B, options 1 et 2) et `N3_validation_v1.md` R1 (veille Kernel-Power 506/507, 22/11 18:13 → 23/11 09:45). Rien n'est commité.

## 1. Garde-fou : `progress.jsonl`

**Ce qui change** (aucun changement de dynamique, de demande, de constante ni de split) :
- `engine/core/src/sim.rs` : `HourTick` (graine, heure d'horloge terminée, instant simulé, vidange, injectés, arrivés, coincés) et `Sim::run_with(on_hour)`. L'observateur est appelé entre deux pas quand l'heure d'horloge change. Il reçoit une copie de compteurs, sans tirage ni accès aux files. `run()` = `run_with(|_| {})`.
- `engine/core/src/assign.rs` : `AssignEvent` (`Hour { iteration, tick }`, `Iteration(&IterLog)`) et `adaptive_assignment_observed`. L'événement d'itération est émis juste avant chaque `log.push` (3 sites). `adaptive_assignment` délègue avec un observateur vide ; signature inchangée.
- `engine/cli/src/progress.rs` (nouveau) et `engine/cli/src/main.rs` :
  - le corps de `main` devient `run(&Args, &Progress) -> Result<Option<String>>` ; il renvoie le SHA du Parquet ;
  - `main` écrit `debut`, puis `fin` (avec `out_sha256`) si tout est écrit, ou `erreur` (message) si le run échoue ;
  - les trois chemins de simulation (réaffectation, Paris simple, secteur) passent par l'observateur.
- Fichier : `<dossier de --out>/progress.jsonl`, tronqué au lancement, une ligne JSON par événement, `write_all` puis `sync_data` à chaque ligne. Champs communs : `wall_utc` (ISO 8601 UTC, à la seconde) et `wall_s` (secondes depuis le lancement).
  - `debut` : `pid` du `cli.exe`, ligne de commande complète.
  - `heure` : `seed`, `iteration` (null sans réaffectation), `heure_simulee` (5 = 5:00-6:00 terminée), `t_s`, `vidange`, `injectes`, `arrives`, `en_cours`, `coinces` (occurrences, `stuck_total`).
  - `iteration` : `variation_flux`, `relative_gap`, `en_cours`, `coinces`, `recalcules`, `changes`, `mur_sim_s`, `mur_gap_s`, `mur_routage_s`.
  - `fin` : `out_sha256`, ou null pour l'audit des feux seul. `erreur` : `message`.
- **Lecture** :
  - pas de ligne `fin` ni `erreur` : run interrompu (arrêt forcé, coupure, veille non reprise) ;
  - un écart de `wall_utc` entre deux lignes `heure` très supérieur au rythme habituel (environ 8 à 80 s par heure simulée selon la congestion) signale une suspension ;
  - dernière ligne `heure` : itération et heure atteintes.
- Échec d'écriture du journal : signalé sur stderr, journal fermé, run poursuivi. L'absence de `fin` reste visible.
- **Reprise (checkpoint) : non faite.** Il faudrait sérialiser l'état complet de `Sim` : véhicules, files, attentes, état du RNG ChaCha8, relevés par pas, compteurs, anneaux. Ou, à la granularité de l'itération, les itinéraires, la sortie de l'itération précédente (variation des flux) et celle de l'itération 0 (`--summary`, `--out-iter0`). Le risque sur l'identité bit à bit n'est pas « sans risque » au sens de la consigne. **Progression seule.**

## 2. Vérifications

- `cargo test --release` (engine/) : code 0, **68 passés, 4 ignorés** (63 avant + 5 nouveaux).
  - Les 5 obligatoires sont verts : t1 conservation, t2 Webster, t3 diagramme fondamental, t4 déterminisme bit à bit, t5 pas de blocage (et t5b, t5c, t5d).
  - Nouveaux tests :
    - `p2_observateur_de_progression_sans_effet` (truth.rs) : Parquet de `run_with` octet pour octet égal à celui de `run_one`, et une heure par heure d'horloge, dans l'ordre ;
    - `p2_reaffectation_observee_sans_effet` (assign.rs) : itinéraires et arrivées identiques au bit, une ligne par itération ;
    - `progress::tests` (3 tests) : date UTC, échappement JSON, interruption simulée sans `fin`.
- `cargo clippy --all-targets -- -D warnings` : code 0. `cargo fmt --check` : OK. Pas d'`unwrap()` hors tests. Aucune dépendance ajoutée : JSON et date formés à la main.
- **SHA des sorties inchangés.** Ancien binaire `5aa72341…16a4` (binaire N1/N3, sauvegardé avant reconstruction), nouveau `05cd64b7c66264b43a8d6bf6a34daf226763b96912c808735a3de8987ffcc042`. Entrées de A/B, demande B, graine 1 :

| Témoin | Fenêtre | Mode | Parquet (ancien = nouveau) | rings.csv |
|---|---|---|---|---|
| a | 5-7 h + 0,25 h | `--assign --max-iterations 1` | `e2aed2e9…6dad` (aussi à 9 fils) | vide (identique) |
| p | 6-7 h + 0,1 h | graines 1 et 2, sans réaffectation | `adeefa3d…350a` | vide (identique) |
| c | 6-9 h + 0,5 h | `--assign --max-iterations 1`, anneaux présents | `235837dd…6f19` | `52e1530e…e940` |

  - Le SHA connu de A (`9a65d28b…4d45`) n'est pas rejoué : 2,2 h de calcul.
- Interruption : un run de 5-8 h lancé par `Start-Process` puis `Stop-Process -Force` à 30 s laisse `debut` et 2 lignes `heure` (5 h et 6 h), sans `fin`.
- Temps (`docs/PERF.md` § P2) : environ 4 à 4,5 s par heure simulée sur le témoin a, ancien et nouveau en alternance ; aucun surcoût mesurable.

## 3. Run B lancé (détaché)

- Binaire `engine/target/release/cli.exe` `05cd64b7…c042`. Entrées vérifiées avant lancement, identiques à N3 :
  - demande `7397d7518a539295b03275c32c86bf90e5983efe969a4ef9925098c39e564954` ;
  - `params.json` `4231960d…7b` ;
  - réseau `d09e7638…1074` ;
  - `intersections_v12c` `ad1467d2…0272` ;
  - nœuds `45408912…9ded` ;
  - demi-tours `003c6d0b…8fbc` ;
  - `params.toml` `1961aeb8…2ccb`.
- Protocole A : `--start-h 5 --hours 14 --drain-h 1 --seeds 1 --assign --max-iterations 5`, 9 fils, `--summary`, `--ring-log`, `--out` dans `results/sim/N3_depart5h/B_n2v2_s1_v3/`.
- Lancement : `powershell -NoProfile -ExecutionPolicy Bypass -File results\sim\N3_depart5h\lance_detache.ps1 -Nom B_n2v2_s1_v3 -Demande demand/provisional_v1.7_n2v2.parquet -Fils 9`.
  - Le script crée par WMI (`Win32_Process.Create`) `run_detache.ps1`, enveloppe du protocole `run.sh`.
  - L'enveloppe écrit `cmd.txt` et `wrapper.txt` (PID, début ; à la fin : `exit=… mur=…`).
  - stdout va dans `log.txt` et stderr dans `err.txt` ; `run.sh` les fusionnait.
- Démarrage 2026-11-23 10:18:41 (heure locale). **PID enveloppe 42864** (parent `WmiPrvSE.exe` 8548, donc hors de l'arbre de la session) ; **PID cli.exe 15816**.
- À 10:19:07, heure 7 de l'itération 0 atteinte (`en_cours` 17 890, coincés 820). Fin non attendue.
- Progression : `results/sim/N3_depart5h/B_n2v2_s1_v3/progress.jsonl`.
- **Veille (lecture seule, `powercfg /query`, non modifiée)** :
  - plan « Utilisation normale » ; « Veille après » secteur = 0 (jamais), batterie = 180 s ; « Veille prolongée après » secteur = 0 (jamais) ;
  - extinction de l'écran sur secteur 3 600 s ;
  - machine sur secteur au lancement (`BatteryStatus` 2, `PowerOnline` True) ;
  - veille moderne S0 (seul état disponible, avec la veille prolongée) ;
  - action du capot et du bouton d'alimentation non lisible ici (masquée), **non vérifiée**.

## Points pour validator

1. L'observateur est-il réellement sans effet ? Le relire dans `run_with` et `tick` (sim.rs), et vérifier que `tick` n'appelle ni `hour_index` ni `bin_index`, qui sont mutants.
2. L'émission de `Iteration` avant chaque `log.push` (assign.rs), aux 3 sites.
3. Le `run` du CLI renvoie le SHA. Le chemin d'audit des feux seul (`Ok(None)`) écrit `fin` avec un SHA null.
4. La preuve d'identité bit à bit repose sur 3 témoins courts et 2 tests, pas sur une journée complète. Le SHA de A n'est pas rejoué.
5. Détachement WMI : survie à la fermeture de la session non testée en pratique, seul le parent WmiPrvSE est constaté. Le code de sortie de l'enveloppe (`$p.ExitCode` après `WaitForExit`) n'est pas testé.

## Non vérifié

- Fin de B, durée, SHA de sortie de B.
- Survie de B à la fin de la session et à une veille éventuelle (capot).
- Reprise, non implémentée.
