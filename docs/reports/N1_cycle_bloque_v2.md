# N1 : rotation d'un anneau plein bloqué après 30 s (v1)

> v2 (2026-11-22) : phrase de l'itération 0 corrigée après validator (`N1_validation_v1.md`) ; chiffres de temps : lire « +11 à 25 % ».

sim-engineer, 2026-11-22. Décision PM N1 (`docs/decisions/DEC-log.md`, N1-N8). Contexte : `docs/reports/M5_debug_anneau_v1.md` (anneau de 42 arêtes Bercy / Charenton, 1 véhicule / 300 s / arête). Non touchés : `data/params.toml`, splits, jours et stations retenus, secteur, demande. Aucun run de campagne : seulement les runs de référence M3 (Paris 8-9 h + 1 h, graine 1, 2 itérations).

## Règle implémentée (`engine/core/src/sim.rs`)
- Tête de l'arête `e` prête, avec crédit, bloquée par une arête suivante pleine depuis `d` secondes (`blocked_since`, inchangé).
- `d >= stuck_time_s` (300 s) : comportement d'avant, sans changement (passage forcé S+1 si l'aval est exactement plein, sinon rotation).
- `cycle_stuck_time_s <= d < stuck_time_s` (N1) : rotation seulement si les trois conditions suivantes tiennent :
  1. la chaîne des têtes revient à `e` par des arêtes pleines dont les têtes sont prêtes (`find_cycle`, inchangé) ;
  2. **toutes** les têtes du cycle sont bloquées depuis `>= cycle_stuck_time_s` ;
  3. condition nécessaire testée d'abord, sans coût : la tête de l'arête suivante est elle-même bloquée depuis ce temps.

  Sinon rien ne se passe avant 300 s. La rotation (`rotate_cycle`, inchangée) avance chaque tête d'une arête sans dépasser aucun stockage.
- Un véhicule bloqué hors anneau attend toujours 300 s.
- Exactitude de la mémoire des chaînes en échec (`rot_mark`) : la condition de durée est appliquée après la recherche structurelle complète du cycle. Un cycle refusé pour la durée est marqué. Depuis une arête hors de ce cycle, la chaîne qui l'atteint en fait le tour sans revenir à son origine, donc elle échoue aussi. Le préfiltre (3) ne pose aucune marque.
- Rotation au rouge : admise comme pour la règle des 300 s (DEC-log V1.5). Elle est comptée dans `rotations_au_rouge` (sens inchangé : toute rotation où une tête intermédiaire n'a pas de crédit) et dans `rotations_cycle_au_rouge`.

## Paramètre
`engine.cycle_stuck_time_s` est optionnel dans `twin_core::params::EngineParams`. S'il est absent (cas actuel de `data/params.toml`), le moteur prend `CYCLE_STUCK_TIME_S_DEFAUT` = 30 s (DECISION PM N1), plafonné à `stuck_time_s`. Une valeur explicite doit être dans ]0, stuck_time_s]. La proposition est dans `docs/params_proposal.toml` `[engine.cycle_stuck_time_s]`. La valeur effective est écrite dans la provenance (`cycle_stuck_time_s`).

## Compteur `rotations_cycle` (distinct de `rotations_au_rouge`)
- Par arête et par heure : `EdgeHour::rotations_cycle` (`SimOutput::stats`).
- Par run : `SimOutput::rotations_cycle` et `rotations_cycle_au_rouge`.
- Résumé JSON (`--summary`) : `rotations_cycle`, `rotations_cycle_par_heure`, `rotations_cycle_au_rouge`, `cycle_stuck_time_s`.
- Itérations : `IterLog::rotations_cycle`.
- Console du CLI : ligne de graine et ligne d'itération.
- Choix fait sans PM : **pas de nouvelle colonne Parquet**. Le schéma reste inchangé, donc un SHA ne change que si la dynamique change.

## Tests (`cargo test --release`, code 0 ; tous verts, 4 ignorés comme avant)
Nouveaux tests (`sim.rs`) :
- `n1_anneau_plein_de_trois_aretes_tourne_a_cycle_stuck_time` : anneau exactement plein. Une rotation 30 s après le début du blocage (fenêtre [30 ; 32] s), jamais de dépassement de stockage, `rotations_cycle` = 1 (par arête-heure = run), 3 arrivés.
- `n1_vehicule_isole_attend_stuck_time` : arête aval pleine, tête non prête, pas d'anneau. Passage forcé à 300 s (fenêtre [300 ; 302] s), `rotations_cycle` = 0.
- `n1_rotation_refusee_si_une_tete_bloquee_depuis_moins_de_cycle_stuck_time` : refus à t = 35 s (une tête bloquée depuis 20 s), acceptation à t = 45 s. La règle des 300 s, elle, tourne sans condition de durée.
- `interblocage_a_deux_aretes_resolu_par_rotation_a_cycle_stuck_time` : première rotation à ~31 s, 2 rotations de cycle.
- `interblocage_a_deux_aretes_sans_regle_n1_attend_stuck_time` : `cycle_stuck_time_s` = 300 donne l'ancien comportement.

Tests de vérité (`truth.rs`) :
- **t5b et t5c réécrits** (changement voulu par N1, pas un affaiblissement) : l'anneau de 4 arêtes, qui attendait 300 s, tourne maintenant à 31 s. Trois rotations de cycle ; fin à 92 s contre 903 s.
- **t5d ajouté** : véhicule isolé dans une chaîne sans anneau, premier déclenchement à 300 s après le blocage, `rotations_cycle` = 0.
- **t5** : critère ajouté `rotations_cycle == 0` à demande nominale (10 graines × 4 règles). Les sorties nominales sont identiques ligne à ligne à celles d'avant N1.
- `assert_compteurs` vérifie aussi la somme par arête-heure de `rotations_cycle`.

Les 5 tests obligatoires passent :

| Test | Résultat |
|---|---|
| t1 conservation à chaque pas | ok |
| t2 Webster | ok |
| t3 diagramme fondamental | ok |
| t4 déterminisme | ok, 17 264 octets identiques |
| t5 pas de blocage | ok : nominale, 0 coincé, 0 rotation, 0 rotation de cycle |

Constats de surcharge de t5 (imprimés, non critères), avant N1 → après N1 :

| Cas | Avant N1 | Après N1 |
|---|---|---|
| Interdits, 12 500 trajets | 5/10 vidangées | 7/10 |
| OSM boulevards, 12 500 trajets | 8/10 | 10/10 |
| Rupture à 12 900 trajets | 8/10 | 10/10 |
| Rupture à 14 000 trajets | 0/10 | 1/10 |
| Forte surcharge | 3 692 arrivés | 4 719 arrivés |

La grille t1 (conservation, demande chargée) passe de 333 à 637 rotations au rouge.

Autres vérifications :
- `cargo clippy --all-targets -- -D warnings` : code 0.
- `cargo fmt --check` : code 0.
- pytest (`uv run pytest -q`, depuis `pipeline/`) : 258 passés, code 0.

## SHA de référence (configuration M3 : Paris 8-9 h + 1 h, graine 1, `--assign --max-iterations 2`, `params.json` `4231960d…`, demande `35c90ace…`, demi-tours `003c6d0b…`)
Script : `results/sim/N1_reference/run.sh`. Sorties dans `results/sim/N1_reference/`.

| Configuration | Avant N1 (M3) | Après N1 | Identique 1 / 18 fils |
|---|---|---|---|
| v3 + v12c (référence principale) | `56f04cd1…368d` | `d05d82ad376772759f9efe6ddd911cad56c89bf05fc0079e9c9986d2e6d2380a` | oui, avec et sans préfiltre (3) : 4 runs, même SHA |
| base (`network_paris`, `intersections_avant_v12c`) | `f0965c88…8a73` | `13822da45d9d8c101916642f756ec53ef9aad95d6b6479977bbb56c0a9f67ed6` (18 fils) | 18 fils seulement, même SHA avec et sans préfiltre |

**Pourquoi ils changent** : des anneaux pleins existent dans ces runs (M3 : 33 et 25 relevés d'anneau en vidange). La règle N1 les fait tourner à 30 s au lieu de 300 s, donc la dynamique change. Le schéma Parquet ne change pas. L'itération 0 est identique à M3 pour v3+v12c seulement ; en base elle diffère (rotations_cycle 38, relative gap 7,0195 → 3,7889, coincés 3,031 → 3,594 %, Edie pointe 10,85 → 10,92 km/h), cf. N1_validation_v1.md.

**Inchangés** : tout run sans anneau plein bloqué 30 s. Exemple : les 40 runs nominaux de t5, identiques ligne à ligne. Les SHA « fixture tL = 4 » étaient déjà périmés.

Effet sur les runs de référence (simulation finale, vidange comprise ; demande provisoire contaminée, aucune conclusion de trafic) :

| | v3 avant | v3 après | base avant | base après |
|---|---|---|---|---|
| Relevés d'anneau, heure 9 (max) | 33 (42) | 1 (42) | 25 (64) | 24 (66) |
| `rotations_cycle` (dont au rouge) | – | 3 (3) | – | 32 (32) |
| `rotations_au_rouge` | 8 | 3 | 11 | 37 |
| Coincés (occurrences / véhicules) | 1 997 / 1 812 | 1 492 / 1 398 | 2 473 / 2 130 | 3 519 / 2 544 |
| Arrivés / en route en fin | 66 712 / 13 504 | 68 385 / 11 831 | 64 664 / 15 552 | 64 894 / 15 322 |
| Relative gap, itération 2 | 8,50 | 1,64 | 9,10 | 6,88 |

## Temps (voir `docs/PERF.md`, section N1)
- Simulation seule, 1 fil : environ 2,8-3,2 s par heure simulée (M3 : environ 2,4 s), soit +15 à 25 %.
- Mur de la configuration M3 : 202 s à 1 fil (M3 : 196,5 s), 40,5 s à 18 fils (M3 : 33,6 s).
- Origine : les appels de rotation passent de 262 k à 1 336 k, car toute tête bloquée depuis 30 s, et non plus 300 s, tente la règle. Le préfiltre réduit peu le coût.
- Les murs à 1 fil sont perturbés par un pytest lancé en parallèle.

## Non vérifié
- Run long : 5 h et plus, M5 (anneau Bercy) ; c'est l'objet de N3.
- Anneau alimenté en continu par des fusions dans un test synthétique.
- SHA de la configuration de base à 1 fil.
- Mode secteur.

## Points pour le validator
1. **Toutes les rotations de cycle observées sur Paris sont « au rouge »** (3/3, 32/32). Sur un anneau de 40 à 60 arêtes à feux, une tête au moins est presque toujours sans crédit. La règle des 30 s fait donc franchir des rouges 10 fois plus tôt qu'avant. C'est cohérent avec DEC-log V1.5, mais c'est à juger.
2. **Le correctif ne dissout pas forcément l'anneau.** Sur la configuration de base, l'anneau persiste (24 relevés sur 60, 32 rotations en 1 h), parce que les fusions le remplissent plus vite. Une rotation ne libère aucune place : chaque arête perd et gagne un véhicule. L'effet sur l'anneau Bercy de M5 reste à mesurer en N3.
3. Réécriture de t5b et t5c : l'ancien critère (« seule la règle des 300 s résout l'anneau ») contredit N1 par construction. Le déclenchement à 300 s est désormais tenu par t5d (véhicule isolé) et par le test unitaire `n1_vehicule_isole_attend_stuck_time`.
4. Exactitude de la mémoire `rot_mark` avec la condition de durée (argument ci-dessus). Le préfiltre (3) est une condition nécessaire : les SHA avec et sans préfiltre doivent être identiques (vérifié : `d05d82ad…` et `13822da4…` inchangés ; premiers runs archivés dans `results/sim/N1_reference/premier_binaire/`).
5. Défaut 30 s codé en constante (`CYCLE_STUCK_TIME_S_DEFAUT`), faute d'entrée dans `data/params.toml` (verrouillé). À recopier par PM si la valeur doit y figurer.
6. Le comptage « coincés » inclut chaque véhicule déplacé par une rotation de cycle, comme pour la règle des 300 s. Il peut donc augmenter : base 2 473 → 3 519.
