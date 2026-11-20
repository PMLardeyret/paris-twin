# P1 : routage sensible à la capacité, et B3 : retirage de la demande par graine (v1)

sim-engineer, 2026-11-20. Décision PM F1 (DEC-log). Non commité, non relu.

**Étiquette obligatoire : trafic total (MOBPRO × 2,388), portes non calées, demande provisoire non corrigée.**
Feux Webster `reconstructed`. GEH étiqueté **contaminé (pas de split)** : `data/splits.json` est absent, donc `splits_guard` classe toutes les stations en calage provisoire. On ne peut donc pas isoler formellement « les stations de calage seulement ».

## Verdict

- **Critère de sortie P1 : NON ÉVALUÉ sur 10 graines. ÉCHEC constaté sur 1 graine après 2 réaffectations.**
  - Anneaux de nuit : 338 relevés avec anneau, dont 278 avec anneau ≥ 10 arêtes, contre 0 exigé.
  - Coincés en pointe : 2,36 % à l'heure la pire, contre < 1 % exigé.
  - Non convergé : variation des flux de 15,9 % (cible < 2 %).
- La campagne complète, 10 graines × 30 itérations, coûte environ 680 h-cœur, soit environ 68 h de temps réel ; chiffrage ci-dessous. Elle n'a **pas** été lancée : la règle impose d'annoncer ce coût et d'obtenir un accord, et la tendance mesurée ne laisse pas attendre un succès (voir « Lecture »).
- B3 est livré. Coût du retirage : environ 0,1 s par graine, plus 0,7 s de lecture une seule fois, soit un coût négligeable.

## Ce qui a changé (moteur)

| Fichier | Changement |
|---|---|
| `engine/core/src/demand.rs` | `TripTable`, `read_trip_table` (zones O/D), `poisson_redraw` (B3) |
| `engine/core/src/sim.rs` | diagnostics en lecture seule : `HourDiag` par heure (véhicules coincés distincts, en cours, départs, relevés d'anneaux toutes les 60 s, taille maximale), `first_ring_s`, `ring_sizes()` ; relevé facultatif des temps de parcours par pas (`collect_bins`). Dynamique inchangée : le Parquet 8-9 h, graines 1-3, est identique (`polars.equals`) à `results/diag/V1_diag_blocage/cli_s8_h1.parquet` |
| `engine/core/src/routing.rs` | `TdCosts`, `td_route` (Dijkstra dépendant du temps, arrêt anticipé), `Routes::compact` |
| `engine/core/src/assign.rs` (nouveau) | boucle de réaffectation, journal d'itérations, résumés JSON |
| `engine/core/src/params.rs` + fixture `params_v1.json` | section `adaptation` facultative (reassign_frac 0,10, flow_convergence 0,02 issus du template ; max_iterations 30, tt_bin_s 900 proposés) |
| `engine/cli/src/main.rs` | `--redraw`, `--assign`, `--p-guided`, `--out-iter0`, `--summary` ; libellé de demande corrigé (« liste figée » vs « retirage ») |
| `engine/core/tests/assign.rs` (nouveau) | 9 tests B3/P1, dont le test de déterminisme à 1 fil et à 6 fils |

**Méthode P1** (`assign.rs`, en tête de module) :
- coût de l'arête e au pas b de 900 s : `max(c0, N/max(X,1))`, avec c0 = coût V1 (temps à vide + r²/2C), N = véhicules-secondes présents et X = sorties ; c'est la loi de Little, qui intègre la capacité et la remontée de file ;
- à chaque itération, 10 % des conducteurs guidés recalculent leur itinéraire depuis leur instant de départ ;
- arrêt si Σ|Δflux(arête, heure)| / Σflux < 2 %, ou après 30 itérations ;
- même graine de simulation à chaque itération.

**Méthode B3** : N ~ Poisson(n) par cellule (zone O, zone D, heure) ; arêtes tirées dans la distribution empirique de la zone ; départ uniforme dans l'heure.

## Tests de vérité (`cargo test --release`, exit 0 ; `cargo fmt --check` et `cargo clippy --all-targets -- -D warnings` : exit 0)

- 33 tests passés, 3 ignorés (échelle Paris, inchangés).
- t1 conservation : OK.
- t2 Webster : rapports 1,015 (Y = 0,5) et 1,020 (Y = 0,6), ≤ 1,05.
- t3 diagramme fondamental : occupation critique 0,1375 à 70 km/h.
- t4 déterminisme : 17 081 octets identiques.
- t5 nominale : 0 coincé sur 10 graines.
- B3 :
  - même graine ⇒ même demande, autre graine ⇒ autre demande ;
  - moyenne et variance de Poisson vérifiées sur 200 graines.
- P1 :
  - anneau de 4 arêtes détecté puis vidé par la règle du coincé ;
  - Dijkstra dépendant du temps ;
  - goulot à deux itinéraires : temps total ÷ 12, convergence en 11 réaffectations ;
  - sans congestion, aucun itinéraire ne change ;
  - déterminisme entre deux exécutions ;
  - **déterminisme à 1 fil et à 6 fils : Parquet identique octet à octet (iter0 + final), mêmes itinéraires, même journal.**

## Mesure : journée continue 0-24 h + 1 h de vidange, graine 1, liste figée, 2 réaffectations

Commande : `cli --trips demand/provisional.parquet --assign --start-h 0 --hours 24 --drain-h 1 --seeds 1` avec `max_iterations = 2` (copie de la fixture dans le scratchpad), 18 fils rayon.

| | V1 (itération 0) | +P1 (2 réaffectations) |
|---|---|---|
| GEH < 5, pointe (8-10 h + 17-20 h), 872 stations contaminées | non mesuré (Parquet iter0 non écrit dans ce lancement) | 3,0 % |
| GEH < 5 : matin / creux / soir / nuit / 24 h | non mesuré | 7,5 / 0,2 / 0,0 / 22,5 / 11,6 % |
| Volume de pointe : Σ sim / Σ obs, stations, heures de pointe | non mesuré | 0,103 |
| Volume de pointe en véh-km sortis | non mesuré | 343 079 |
| Vitesse d'Edie 7-21 h (Paris / hors périphérique) | non mesuré | 0,24 / 0,21 km/h |
| Arrivés / en cours en fin de run (1 407 740 injectés) | 190 208 / 1 217 532 | 243 432 / 1 164 308 |
| Premier anneau | 3 h 42 (13 320 s) | 3 h 08 (11 280 s) |
| Relevés avec anneau, nuit (20-7 h) ; dont ≥ 10 arêtes ; taille maximale | 366 ; 357 ; 114 | 338 ; 278 ; 139 |
| Coincés en pointe, heure la pire (distincts / actifs) | 2,70 % | 2,36 % |
| Véhicules coincés distincts en pointe | 22 645 | 20 033 |
| `stuck_total` (passages forcés) | 120 129 | 101 100 |
| rotations_au_rouge, journée (pointe) | 1 168 (305) | 991 (288) |
| Variation des flux | — | 19,8 % puis 15,9 % |

- Une seule graine : pas d'IC.
- Le Parquet de l'itération 0 n'a pas été écrit (`--out-iter0` absent de ce lancement de mesure), d'où les métriques GEH/Edie de V1 non mesurées. Les diagnostics de V1 viennent du résumé JSON.
- Fichiers : `scratchpad/p1_it2.{json,parquet,log}` et `scratchpad/p1m/analyse.json` (scratchpad de session, non versionné).

**Lecture.**
- La journée continue s'effondre dès la nuit sous cette demande : 83 % des véhicules sont encore en route à 25 h, et l'Edie est < 1 km/h.
- Deux réaffectations de 10 % améliorent les arrivées de 28 %, mais la part de la demande en jeu reste marginale. Le premier anneau apparaît même plus tôt.
- Pour atteindre 0 anneau de nuit, il faudrait que la réaffectation écoule la demande de nuit (21,7 % des départs entre 21 h et 6 h, profil de flux appliqué au trafic total ; E2 a)). C'est un défaut de demande que le routage ne peut pas corriger. Hypothèse non démontrée.

## Coût et parallélisme (constat PM : « réaffectation mono-thread »)

- Par itération, simulation de 25 h : 9 032 s, 7 701 s, 7 387 s de temps réel, soit **295-361 s par heure simulée sur 1 cœur**. En 8-9 h fluide, c'est 3,9 s.
- Réaffectation de 141 000 trajets : **4,6 s** sur 18 fils (`par_iter` + `map_init`).
- Routage initial (`shortest_routes`) : déjà `par_iter` par nœud source.
- **Le routage pèse 0,05 % du temps réel. Le cœur unique observé par PM vient de la simulation d'une graine, séquentielle par construction.** Paralléliser les plus courts chemins ne ferait rien gagner : rien n'a été changé, faute de gain. Le test de déterminisme 1/N fils demandé a été ajouté.
- Les gains réels possibles :
  - (a) simuler les graines en parallèle (`par_replications`, déjà en place : 10 graines en parallèle tiennent sur 18 fils, environ 0,45 Go par graine) ;
  - (b) profiler le pas de simulation sous blocage, qui est 75 à 90 fois plus lent qu'en fluide. Hypothèse : `try_rotate` retenté à chaque pas sur chaque arête bloquée depuis plus de 300 s, chaînes longues. Non vérifié, à profiler, changement de structure.

**Projection pour le critère de sortie (10 graines, jusqu'à 30 réaffectations).**
- Par graine : 31 simulations × environ 2,2 h ≈ 68 h-cœur.
- 10 graines : environ 680 h-cœur, environ 68 h de temps réel avec 10 graines en parallèle sur 18 fils.
- Ce coût baisse si le blocage disparaît : une simulation fluide de 25 h coûterait environ 2 min.

## Lignes DEC-log proposées (à écrire par data-engineer)

- 2026-11-20 · P1 : coût de réaffectation = max(c0, loi de Little N/X) par pas de 900 s ; 10 % des guidés par itération ; p_guided = 1 pour l'équilibre de base ; arrêt à 2 % ou 30 itérations ; même graine de simulation à chaque itération. Raison : terme de capacité sans constante nouvelle ; template [adaptation].
- 2026-11-20 · B3 : `--redraw` = Poisson par cellule (zone O, zone D, heure), arêtes empiriques par zone. Raison : variabilité jour à jour de la demande dans l'IC ; sous-estime la surdispersion.
- 2026-11-20 · Diagnostics : anneau = cycle de files pleines (≥ 2 arêtes), relevé toutes les 60 s ; coincés = véhicules distincts par heure / (en cours au début de l'heure + départs) ; nuit = 20-7 h, pointe = 8, 9, 17, 18, 19 h (calib_report).
- 2026-11-20 · Parallélisme : routage déjà parallèle (0,05 % du temps réel) ; aucune modification ; test de déterminisme 1/N fils ajouté.

## Choix faits sans PM

- p_guided = 1 pour l'équilibre de base.
- Coût de Little, pas de 900 s, max_iterations 30.
- Modèle de Poisson de B3 (précédent à vérifier : Vardi 1996).
- Définitions anneau, coincé, nuit, pointe.
- Vidange de 1 h.
- GEH sur toutes les stations, étiqueté contaminé.
- Campagne de 10 graines non lancée (coût).

## À décider par PM

1. Lancer ou non la campagne de 680 h-cœur (environ 68 h de temps réel) sur la demande actuelle.
2. Plutôt : corriger d'abord le profil de départs (E2 (a), eqasim), puis P1.
3. Profiler le pas de simulation sous blocage (changement de structure, gain potentiel ×10 à ×90 sur le coût de P1).
