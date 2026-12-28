# S2 : secteur Magenta à frontière figée, flux de bordure observés (v1)

28 déc. 2026, sim-engineer. Sprint GO, étape c (PROGRAMME 2.2, audit R1 ; réserves P1-N1, B4i-W5, B4i-W7). **Aucun chiffre du GO / NO-GO ici.** Rien n'est commité. Chiffres calculés ici sauf mention. Choix techniques : 8 lignes S2 du DEC-log, datées du 28 déc.

## Ce qui change
- `pipeline/pipeline/bordure.py` (nouveau) : arêtes du sous-réseau et leurs rôles, entrées observées, séries de bordure. Splits lus par `splits_guard` seul. Refus si une station de la bordure n'est pas dans le pli de bordure, ou si elle est de calage, tenue ou hors score.
- `engine/core/src/border.rs` (nouveau) : rôles topologiques, découpe des itinéraires de Paris, injection bornée, bilan par entrée et par heure.
- `Sim::with_exit_signal` : condition inactive sans masque. La non-régression est identique bit à bit (`docs/PERF.md`).
- CLI : option `--border-flows`, qui exige `--sector-edges` et `--trips` et exclut `--assign` et `--frozen-zone`. Le moteur écrit `bordure_s<graine>.csv` par graine. La provenance gagne `border_flows` et `border_rule` (schéma `provenance_run_v2` inchangé).
- `tools/verif_demande_tenues.py` : options `--bordure` et `--run-provenance`.
- Tests : `engine/core/tests/border.rs` (3), 6 tests unitaires dans `border.rs`, `tests/test_bordure.py` (5), contraintes CLI.

## Définitions retenues
| Point | Règle | Effectif |
|---|---|---|
| Sous-réseau simulé | Arêtes dont au moins une extrémité de géométrie est dans la fenêtre de la fiche v3 | 580 arêtes, 348 nœuds, 92 plans de feux |
| Secteur noté | Règle des milieux (fiche v3, ADR-009 p.5), inchangé | 530 arêtes, toutes simulées |
| Rôles (P1-N1) | Topologiques : entrée = au moins un prédécesseur hors du sous-réseau ; sortie = au moins un successeur hors. Recalculés par le moteur, qui les compare à la colonne `role` du fichier | 38 entrées (dont 1 entrée-sortie), 38 sorties. Écart avec les 38 entrées géométriques : 4 + 4 arêtes. Les 4 entrées géométriques sans prédécesseur extérieur ne reçoivent jamais de flux venu de l'extérieur |
| Entrées observées | Une par série de bordure (groupe K3) : arc du représentant s'il est une entrée, sinon arc d'un doublon ; ensuite, la branche d'où part la plus longue chaîne d'arcs | 7 : Villette 3619, Parmentier 9298, Voltaire 9337 (arc du doublon 1354, série 1344), Oberkampf 10697, Réaumur 12136, République 17257, Magenta 21615. Les mêmes 7 axes que la fiche |
| Débit observé M(e, h) | Série du représentant, moyenne par heure locale sur les 62 jours de calage, lignes `usable` | 7 stations de bordure sur les 10 du pli ; 28 à 62 jours par heure |
| Borne | Cible = clamp(M, P/k, P×k). P = a priori de l'heure (réserve + départs sur l'entrée). k = facteur global de la demande, 2,3558 | Dérivée, non sourcée, fixée avant de lire les rapports M/P : **proposée à PM** (`docs/params_proposal.toml`, `s2_bordure`) |
| Injection observée | N = arrondi(cible) − départs à l'origine. Instants uniformes dans l'heure. Itinéraires tirés dans la réserve a priori de l'heure, composition conservée. Un flux ChaCha8 par (graine, arête, heure) | — |
| Entrées sans capteur | Tronçons a priori à leur heure d'entrée à vide, trajets partis jusqu'à 1 h avant la fenêtre. Étiquette `a_priori` | 31 entrées |
| Sorties | Pas de plafond venu de l'extérieur. La sortie consomme le crédit d'écoulement de l'arête (feu du nœud aval, capacité). Les seules données de plafond seraient des cibles de calage (4980, 550), une tenue (6536) ou un run de Paris bloqué | 38 sorties. Pas de remontée de file venue de l'extérieur : limite déclarée |

## Fichiers et empreintes (SHA-256)
| Fichier | SHA-256 |
|---|---|
| `docs/reports/S2_secteur_aretes_v1.csv` (versionné : edge_id, role, milieu_dans_fenetre, observee, iu_ac_serie) | `638993de5ce08b3ca05c27232ea97f2548536543b7c4305e63671894aec7fd8d` |
| `data/processed/secteur_magenta_simule_v1.parquet` (`--sector-edges`, 580) | `aaf8fc4fb8a842e813511e7a3b8707d7073a60952fc87372cf50a191331f004b` |
| `data/processed/secteur_magenta_score_v1.parquet` (`--secteur-aretes` de `calib_report`, 530) | `5114b637fc3e713a91668e57526621b9edfe70417e78565e27f9f3b82badc7ae` |
| `data/processed/bordure_magenta_v1.parquet` (`--border-flows`) | `6371f13b30b2dcac52d2737b8707bc154910d7e0349fc36e0706a852d0911fe6` |
| `data/processed/bordure_magenta_v1_stats.json` | `40545a2b0f0db57dbb283329bf041af985df301714bfa961ad3aa378568b0f29` |
| `data/processed/verif_demande_tenues_s2_v1.json` | `c0306dfe74e453c7394988571c24c2c06f7c7bc62a9da5974fb3d2576f91b0ae` |
| Demande passée au moteur, `demand/provisional.parquet` | `c1755d4060e703d297b5a62d2088e01d1edb3d648f9fb713d953d3c692d5bf96` |

Reconstruction : `cd pipeline && uv run python -m pipeline.bordure` (refus d'écraser ; `--force` pour reconstruire). Avec le code final, la reconstruction redonne les 4 mêmes empreintes de sortie.

## Preuve V-R2 sur les fichiers passés au moteur (B4i-W5)
`cd pipeline && uv run python ../tools/verif_demande_tenues.py --bordure --run-provenance <run>/provenance_demande.json --out <json>`. Résultat : **CONFORME**, code 0, 65 s, 9,3 Go. Le contrôle a porté sur la provenance de l'essai à 2 graines ci-dessous.
- Demande : contrôles inchangés (507 stations / 62 jours, 39 112 743 lignes brouillées, témoin sensible).
- Bordure : les 4 fichiers reconstruits sont identiques aux fichiers livrés. 7 stations transmises, toutes de bordure : 0 de calage, 0 tenue, 0 hors score, 0 jumelle de tenue. 62 jours, tous de calage. Le brouillage de 39 721 246 lignes (tout sauf ces 7 stations × jours de calage) laisse les 4 fichiers identiques. Témoin : falsifier les lignes utilisées change le Parquet de bordure.
- Run : statut `termine`. Les empreintes de la demande, de la bordure et des arêtes du secteur sont celles qui ont été vérifiées.
- Portée : k est lu dans les stats de la demande, une demande déjà prouvée par V-R2. Ce facteur est calculé sur 501 stations visibles, dont des stations de calage du secteur. **Point à relire.**

## Essais (2 graines, 20 fils, aucun run > 15 min)
- 6-20 h, vidange 1 h, graines 1-2 : 70 020 trajets par graine, tous arrivés. 0 véhicule coincé, 0 anneau, 0 rotation. Edie de 23,0 à 23,5 km/h par heure.
- Bordure 6-20 h (graine 1) : 19 545 injections observées (6 691 réutilisations de tronçons, déficit 0), 34 506 a priori, 15 969 départs dans le secteur.
- **La borne est atteinte sur 45 des 98 entrée-heures observées**. Oberkampf, Voltaire et Parmentier sont presque toujours au-dessus de P×k, avec des rapports M/P de 3 à 10. Magenta atteint la borne basse 1 fois. Au total, Σ M = 27 870, Σ cibles = 19 796 (−29 %), Σ P = 15 574.
- Diagnostic : l'a priori, routé à vide, n'emprunte presque pas ces trois axes. Le secteur est fluide parce que le débit imposé reste sous l'observé et que les feux sont reconstruits (2.1 non faite). Ce ne sont pas des chiffres du GO.
- Déterminisme : Parquet identique à 1 fil et à 20 fils. Conservation : injectés = arrivés + en cours, vérifié à chaque pas (test S2).
- Variante `--redraw` testée : 70 003 et 70 153 trajets, tous arrivés.

## Tests
- `cargo test --locked` : 85 passés, 0 échec ; `cargo clippy --all-targets -D warnings` et `cargo fmt --check` verts.
- Tests de vérité (`truth.rs`) verts : t1 conservation, t2 Webster (rapports 1,000 / 1,000 / 1,027), t3 diagramme fondamental (occupation critique 0,1375 à 70 km/h), t4 déterminisme, t5 pas de blocage (0 coincé à demande nominale, 10 graines).
- S2 : conservation à chaque pas (deux sources et deux bornes sollicitées), déterminisme bit à bit (y compris pool rayon à 1 fil), débit de sortie ≤ capacité.
- `pytest` : 312 passés, 2 ignorés ; `ruff check` et `ruff format --check` verts.

## Commande pour 2.8 (depuis la racine du dépôt)
```
mkdir -p results/sim/S2_go
engine/target/release/cli --network data/processed/network_paris_v12c_v3.parquet \
  --nodes data/processed/network_nodes.parquet --intersections data/processed/intersections_v12c.parquet \
  --params data/processed/params.json --trips demand/provisional.parquet \
  --sector-edges data/processed/secteur_magenta_simule_v1.parquet \
  --border-flows data/processed/bordure_magenta_v1.parquet \
  --start-h 6 --hours 14 --drain-h 1 --seeds 1,2,3,4,5,6,7,8,9,10 \
  --summary results/sim/S2_go/summary.json --out results/sim/S2_go/edges_hourly.parquet
cd pipeline && uv run python ../tools/verif_demande_tenues.py --bordure \
  --run-provenance ../results/sim/S2_go/provenance_demande.json --out ../data/processed/verif_demande_tenues_s2_go.json
```
- Durée estimée : 10 graines en parallèle, environ 6 s de mur.
- Score : `calib_report --secteur-aretes ../data/processed/secteur_magenta_score_v1.parquet --secteur-stations au_moins_une --network ../data/processed/network_paris_v12c_v3.parquet` (530 arêtes, règle d'ADR-009 p.5 ; choix de calibration-scientist).
- `params.json` est l'export de `data/params.toml` (`4231960d…`, revérifié aujourd'hui).
- Si 2.1 change les feux, il faut remplacer `--intersections` ou le chargeur de plans ; la bordure ne change pas.

## Reste à faire (hors de cette étape)
- **PM** : valider ou remplacer la borne k. Elle est atteinte sur 45 des 98 entrée-heures et c'est elle qui décide de −29 % du flux observé imposé. L'audit (table 2.2) jugeait qu'un ADR était nécessaire, parce que la borne touche la demande.
- Pas de remontée de file venue de l'extérieur : si une sortie sature en réalité, le modèle l'ignore.
- Pas de `--assign` en mode S2 (2.7 hors chemin).
- Les 31 entrées sans capteur restent a priori (2.3 hors chemin).
- Validation conditionnelle aux entrées : la fiche v3 R5 tient toujours. Aux jours de validation, la bordure sera la moyenne des jours de calage, pas le jour simulé.

## À relire par le validator
1. Les rôles topologiques à la place de la fiche (38 / 38) et les 4 + 4 arêtes qui diffèrent.
2. Le choix de l'entrée par série (Voltaire par un doublon, Magenta 21615 plutôt que 21614).
3. La dérivation de k et son poids sur le résultat. Sa dépendance aux stations de calage, à travers le facteur de la demande.
4. La règle de sortie au crédit d'écoulement.
5. Les 2 h de chauffe (6-8 h) avant la première heure de pointe.
6. La non-régression bit à bit et le déterminisme entre nombres de fils.
