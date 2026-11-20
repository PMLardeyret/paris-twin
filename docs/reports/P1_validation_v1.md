# Validation B3 + P1 (v1) — relecture adversariale du code moteur non commité

validator, 2026-11-20. Objet : `engine/core/src/{assign,routing,sim,demand}.rs`, `engine/cli/src/main.rs`, `engine/core/tests/assign.rs`, fixture `params_v1.json` [adaptation], `docs/reports/P1_routage_capacite_v1.md`, `docs/PERF.md`, `docs/INFRA.md`, `docs/params_proposal.toml` (blocs P1). Aucune campagne longue lancée.

VERDICT : SIGNÉ AVEC RÉSERVES (code B3/P1 et constat d’échec P1) — 1 bloquant avant toute campagne 10 graines.

## Verdict par point

| # | Point | Verdict | Motif chiffré |
|---|---|---|---|
| 1 | Dynamique inchangée | SIGNÉ | Rejoué 8-9 h, graines 1-3, liste figée : Parquet identique octet à octet (cmp) à `results/diag/V1_diag_blocage/cli_s8_h1.parquet`. En plus : `--assign` avec `max_iterations = 0` (relevé `collect_bins` actif) donne un Parquet identique octet à octet au run sans `--assign`. Diagnostics sans RNG ni écriture d’état (lecture du code). Limite : la fenêtre 8-9 h ne contient aucun anneau ; la neutralité de `ring_sizes` sous blocage repose sur la lecture du code. |
| 2 | Déterminisme 1 vs N fils | SIGNÉ, non tautologique | Le test exécute deux ThreadPool (1 et 6 fils) et exige qu’au moins une réaffectation change un itinéraire. Rejoué sur Paris réel (8-9 h + 1 h, graine 1, 3 réaffectations) avec RAYON_NUM_THREADS=1 puis 18 : Parquet final et iter0 identiques octet à octet, résumé JSON identique hors temps mur. |
| 3 | Méthode (Little, Dijkstra TD, 2 %, 10 %) | SIGNÉ AVEC RÉSERVES | Little N/X correct en régime stationnaire ; rotation = vraie sortie (vérifié dans `try_rotate`). Dijkstra TD non FIFO, déclaré. Pas de 900 s respecté (`TdCosts::at`, bornage au dernier pas). Voir R1-R3. |
| 4 | Définition des coincés | BLOQUANT pour la suite | Dénominateur = en cours au début de l’heure + départs, gonflé par les véhicules bloqués. Recalculé depuis `p1_it2.json` : 17 h 3 706 / 762 757 = 0,49 % ; 18 h 0,53 % ; 19 h 0,58 %. La pointe du soir passe « < 1 % » en plein blocage (Edie 0,24 km/h). L’heure « la pire » (8 h, 2,36 %) l’est parce que son dénominateur est le plus petit (135 297). Numérateur = véhicules passés par la règle du coincé (tête de file), pas les véhicules immobilisés derrière. Métrique non monotone avec la gravité du blocage. |
| 5 | B3 Poisson | SIGNÉ AVEC RÉSERVES | Rejoué `--redraw`, 3-4 h, 10 graines : moyenne 13 199,2 vs n = 13 175 (écart 24, ET de la moyenne 36) ; écart-type inter-graines 139 vs racine(n) = 115 : cohérent. Total conservé en espérance seulement (voulu). Classe unique (car) dans la liste. Voir R4-R5. |
| 6 | Chiffres du rapport | SIGNÉ AVEC RÉSERVES | Tous reproduits depuis les sorties (pas de re-simulation de 6,7 h). Voir R6. |
| 7 | Constantes sans source | SIGNÉ AVEC RÉSERVES | Aucune constante physique nouvelle. Méthode : RING_SAMPLE_S = 60, RING_LARGE = 10 (diag v2), 32 retirages si O = D, `--p-guided` défaut 1.0 codé dans le CLI (hors plage du template 0,3/0,5/0,7). Déclarées non sourcées dans `params_proposal.toml`, sauf le défaut CLI. |
| 8 | « Blocage = demande de nuit » | REFUSÉ (rédaction, règle 15) | « C’est un défaut de demande que le routage ne peut pas corriger. Hypothèse non démontrée. » : affirmation puis étiquette, contradictoires. Contre-indices non cités : 8-9 h + 1 h à froid, 3 réaffectations font passer les relevés avec anneau de 43 à 19 et les arrivées de 62 737 à 68 226 (rejoué ici) ; règle de non-blocage de carrefour (P4) non évoquée comme cause concurrente. « La tendance ne laisse pas attendre un succès » repose sur 1 graine et 2 itérations. |

## Bloquant (avant toute campagne de 680 h-cœur)
- B1. L’indicateur « coincés » doit être redéfini de sorte qu’un réseau bloqué ne puisse pas satisfaire « < 1 % » (point 4), et la définition validée par PM avant les 10 graines. Le constat d’échec actuel n’en dépend pas (338 relevés d’anneau de nuit suffisent).

## Réserves
- R1. Convergence à 2 % peut-être inatteignable avec 10 % de recalcul sans amortissement : sur 8-9 h + 1 h, variation 8,5 / 7,1 / 6,25 % et 65 / 59 / 54 % des recalculants changent d’itinéraire. La projection de 680 h-cœur suppose le plafond de 30 ; à tester sur fenêtre courte avant la campagne.
- R2. « Logique Waze » implémentée en jour-à-jour (choix pré-trajet sur les temps de l’itération précédente, anticipation parfaite), pas en route sur l’état courant. Cohérent avec ROADMAP 4a ; à écrire tel quel.
- R3. p_guided = 1 pour l’équilibre de base, hors plage ROADMAP 4a / template (0,3 ; 0,5 ; 0,7) : décision PM ; conséquence directe sur 9c.
- R4. B3 : le flux ChaCha8 de la demande (seed_from_u64(ds)) et celui de la simulation (seed_from_u64(seed)) sont le même flux quand `--demand-seed` est absent (ds = seed) : tirages corrélés. `derive_seed` existe dans `assign.rs` mais n’est pas utilisé ici.
- R5. B3 : arêtes tirées par zone indépendamment de l’heure et de la zone partenaire (fidèle au générateur V1.6, pas à une future demande eqasim) ; surdispersion ignorée (déclaré).
- R6. Chiffres « nuit » (366 / 338 ; 357 / 278 ; 114 / 139) excluent l’heure de vidange 24 h sans le dire (avec : 425 / 395). « Premier anneau plus tôt » (3 h 42 puis 3 h 08) masque l’itération 1 (4 h 20) : indicateur bruité. Sorties dans le scratchpad, non versionnées ; Parquet iter0 non écrit, donc la comparaison V1 / +P1 exigée par F1 (GEH, Edie) est incomplète.
- R7. GEH sur tous les mar-jeu 2025 et toutes les stations (split absent) : étiqueté « contaminé », aucun paramètre ajusté dessus ; à ne pas réutiliser une fois le split écrit.
- R8. En mode `--assign`, le CLI affiche « demande+routage 0,00 s » : le routage initial est compté dans « simulation ». « Routage 0,05 % » = réaffectation seule (9,2 s / 24 132 s = 0,04 %).
- R9. Le test du goulot n’assure que t1 < 0,8 t0 ; « ÷ 12, 11 réaffectations » sont des sorties eprintln, pas des assertions.

## Vérifié par moi
- `cargo test --release` : 33 passés, 3 ignorés, exit 0. `cargo clippy --all-targets --release -- -D warnings` : 0 warning. `cargo fmt --check` : aucune sortie.
- Rejeu 8-9 h graines 1-3 (cmp identique) ; `--assign` itération 0 seule (cmp identique) ; 1 vs 18 fils avec 3 réaffectations (cmp identiques, JSON identique hors temps mur).
- Rejeu de `p1_analyse.py` sur une copie de `p1m/` (identique à `p1_it2.*` par cmp) : GEH pointe 3,0 % (n = 4 359), matin 7,5 / creux 0,2 / soir 0,0 / nuit 22,5 / 24 h 11,6 %, Σsim/Σobs 0,103, 343 079 véh-km, Edie 0,241 / 0,209 km/h, 872 stations : conformes.
- Recalculé : conservation 190 208 + 1 217 532 = 243 432 + 1 164 308 = 1 407 740 ; arrivées +28,0 % ; 82,7 % en route ; coincés 8 h 2,70 % et 2,36 % ; 22 645 et 20 033 distincts ; 141 248 recalculants = 10,03 % ; 295-361 s par heure simulée ; 680 h-cœur = 31 × 2,23 h × 10 ; 21,73 % des départs entre 21 h et 6 h.

## Questions de jury
- Pourquoi un équilibre de base avec 100 % de conducteurs guidés, alors que la thèse fait varier p_guided entre 0,3 et 0,7 ?
- Votre indicateur de véhicules coincés baisse quand le blocage s’aggrave : comment un critère de sortie peut-il reposer dessus ?
- La loi de Little suppose un régime stationnaire sur 15 min : que vaut N/X quand une file se forme ou se résorbe ?
- Le critère de 2 % est-il atteignable avec 10 % de recalcul sans pas décroissant (MSA) ? Quel relative gap à la convergence ?
