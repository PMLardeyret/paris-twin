# Validation des chiffres, lot P et run B v4 (v1)

validator, 2026-11-24. Mandat : chiffres seulement (règle 15), lecture seule, aucun run de simulation. Appartenance aux plis testée uniquement par `pipeline.splits_guard`, sans lister d'identifiant de pli tenu. Rapport recopié par le project-manager (le hook guard-bash a bloqué l'écriture par le validator).

| Livrable | Verdict |
|---|---|
| Run B v4 (et v3) | REFUSÉ comme run B : morts sans `fin` ni `erreur` |
| N3_runs_depart5h_v2.md (modification) | AVEC RÉSERVES, bloquant de commit (règle 10) |
| INFRA.md (modification) | AVEC RÉSERVES (h-cœur P4 faux) |
| PERF.md (modification) | AVEC RÉSERVES |
| P2_garde_fou_v1 | AVEC RÉSERVES |
| P3_echanges_div10_v1 | REFUSÉ |
| P4_sous_reseau_est_v1 | AVEC RÉSERVES |
| O5 v1 / v2 | VALIDÉ / AVEC RÉSERVES |
| Code engine (tests, clippy) | VALIDÉ (conception non relue, hors mandat) |

## 1. Run B v4 et v3
- **v4.** Lancé le 23/11 à 11:09:21. Dernière ligne de `progress.jsonl` : heure 8, itération 0, 11:10:29 local, `wall_s` 66,8. Ni `fin` ni `erreur`, `wrapper.txt` sans ligne `exit=`. Le 24/11 à 10:25, aucun processus `cli`.
- **v3.** Même signature : dernière ligne à l'heure 10, 10:22:20 local (`wall_s` 218,5).
- **Journal Windows** (Kernel-Power 506/507, heures locales) : veilles 10:51:28-11:05:35, puis 11:24:05-12:20:18. v4 a cessé d'écrire 14 min avant la veille, v3 29 min avant : **morts machine éveillée, cause inconnue**. Le détachement par WMI n'a pas assuré leur survie.
- `.usine/resume.md` (« B v4 en cours ») est faux.
- **Déterminisme** : compteurs v3 = v4 aux heures 5 à 8. Injectés 21 783 / 62 188 / 125 537 / 206 952 ; coincés 0 / 7 / 820 / 6 893.
- **Bloquant** : décision P1-P10 point 2 non remplie. Porte : avant toute conclusion sur N2 v2 dans le moteur et avant la note Porte 1.

## 2. N3 v2, INFRA, PERF
- **N3 v2 : bloquant de commit.** v3 est commité (`64e04f1`) : modifier v2 viole la règle 10. Le texte dit la veille « non vérifiée dans les journaux », alors que `N3_validation_v1` R1 l'établit (22/11 18:13:03 → 23/11 09:45:27). Correction : revenir sur v2, reporter le texte dans un v4 (rédaction seulement).
- **INFRA, ligne N3** : 64 289 s = 17 h 51 min 29 s, conforme.
- **INFRA, ligne P4** : « < 0,05 h-cœur » faux ; (16 + 32 + 37) s × 4 fils = 0,094 h-cœur, 0,13 à 0,16 avec les témoins. Non bloquant, à corriger avant commit.
- **PERF, P4 run 2** : 0,64 / 3,23 / 6,09 / 7,79 s pour les heures 6 à 9 ; 18,31 s de simulation, 31,8 s au total. Conforme.
- **PERF, témoin secteur** : « 6,2 s par heure simulée » = 14,28 s de moteur dont 13,81 s de demande et routage, pour 2,29 h ; simulation seule 0,43 s. Vrai mais non comparable aux chiffres voisins. À préciser.
- **PERF, P4 run 1** : sorties écrasées par le run 3, non reproductible. **PERF, P2** : non revérifié.

## 3. P2
- Conformes : 10:19:07 en cours 17 890 coincés 820 ; binaire `05cd64b7…` (même SHA dans `engine/target/release` et `bin/`) ; 68 tests (72 aujourd'hui).
- Réserve non bloquante : « 8 à 80 s par heure simulée » ; v3 a mis 121 s pour l'heure 10 dès l'itération 0. Seuil de détection d'une suspension à rendre relatif. Porte : avant de dater une veille avec `progress.jsonl`.
- Réserve non bloquante : le § 3 doit noter la mort de v3 et v4 (P2 v2).

## 4. P3 : REFUSÉ
Recomptage à 8 h (`depart_s // 3600 == 8`, zones `P*`) :

| Fichier | SHA | Entrants 8 h | Sortants 8 h | Internes 8 h | Entrants jour | Hors portes jour |
|---|---|---|---|---|---|---|
| provisional_v1.7 | 39de0b82 | 58 617 | 14 685 | 37 052 | 492 084 | 599 846 |
| provisional_v1.7_v2 | 8f18e323 | 76 818 | 19 228 | 14 887 | 516 551 | 669 431 |
| provisional_v1.7_n2v2 | 7397d751 | 7 701 | 1 906 | 71 808 | 51 757 | 1 312 648 |

- **Bloquant** : deux bases mélangées. La vraie base (`N2v2.json base_sha256` = 8f18e323) est `v1.7_v2`, la demande du run A. P3 compte ses entrants sur `v1.7`, mais ses ratios 2,41 / 0,92 / 1,01 et ×1,96 viennent de `v1.7_v2`.
- **Corrigé sur la bonne base** : entrants à 8 h ÷9,98 (pas ÷7,6) ; sur la journée ÷9,98 (pas ÷9,5) ; internes à 8 h ×4,8 (pas ×1,94).
- Conformes : 2,409 ; 0,917 / 1,014 ; 0,973 ; 1,031 / 0,859 ; LODO 0,7418 (λ = 10), 0,7728 (λ = 1e5) ; k_p 0,070-0,122 ; k_aa 4,03. Non recalculés : 20/28 portes à la borne ; 0,778 / 0,507 / 0,431.
- Réserve non bloquante : `p3.py` est dans un scratchpad temporaire ; le versionner dans `tools/` avant commit.
- Porte du refus : avant toute citation de P3 ; chiffres corrigés à repasser par le validator.

## 5. P4
- **Conformes** (table Edie, véh-km, véh-h, relevés avec anneau 33/44/30 pour A et 0/19/2 pour le sous-réseau, plafond de sortie 7 893 → 2 888 véh/h, injections, structure, Edie de A 8,4958) ; SHA entre `est_r2735_s1` et `_bis` : Parquet 9abc080a, `rings.csv` d29f966e, injections db8303cc.
- **Erreur non bloquante** : « 3 918, soit 4,2 % » ; en réalité 3 918 / 75 565 = 5,2 % ; 4,17 % = 3 151 / 75 565.
- Pause de 833 s : coïncide avec Kernel-Power 506/507 ; veille établie.
- Réserve non bloquante : le binaire P4 n'existe que dans un scratchpad. Porte : au commit du moteur, rejouer `_bis` (32 s) avec le binaire du dépôt et retrouver le Parquet `9abc080a`.
- Le verdict « infidèle, aucune conclusion » tient.

## 6. O5 : 9 stations confirmées
- Méthode : `sensor_edges_v2`, filtre `usable`, permanent, arête appariée, position moyenne des milieux d'arêtes de `v12c_v3`, fenêtre ADR-003.
- Paris : 650 stations ; 493 passent le filtre. Fenêtre : 44 stations, **9 de calage, 35 écartées**. 62 jours de calage ; 43/44 stations y ont des données (≥ 162 lignes).
- Réserves v2 (non bloquantes) : « 1 arête chacune » faux (1 arête : 7 stations ; 2 : 19 ; 3 : 9 ; 4 : 6 ; 5 : 2 ; 9 : 1). La concentration spatiale s'explique par la construction des plis (groupes de 200 m dans un seul pli, docstring de `make_splits.py`).
- Lecture PM : 9 < 30 n'invalide pas le secteur depuis l'ADR-007 (critère = 44 stations avec débit, 75 carrefours) ; 9 règle le plan de validation.

## 7. Code `engine/`
- `cargo test --release` : code 0, 72 passés, 0 échec, 4 ignorés. `cargo clippy --all-targets --locked -- -D warnings` et `cargo fmt --check` : code 0. `unwrap()` seulement sous `cfg(test)`.
- `frozen.rs` et `progress.rs` non suivis : à ajouter au commit.
- Aucune fuite : pas de lecture directe des splits ; `data/` intact.

## Questions de jury
- Deux runs Paris entier morts sans trace, machine éveillée : comment garantir ≥ 10 graines ?
- N2 v2 divise les entrants par 10 : quelle mesure indépendante aux portes l'autorise ?
- Pourquoi juger la fidélité du sous-réseau face à un run A bloqué à 8 h (Edie 1,25 km/h) ?
- Les plis spatiaux ne laissent que 9 stations de calage dans le secteur : choisi avant ou après le split ?
