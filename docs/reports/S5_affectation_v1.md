# S5 : affectation statique à l'équilibre sur Paris entier, flux d'entrée a priori du secteur (v1)

28 déc. 2026, sim-engineer. ADR-010 p.22c (levier « itinéraires » du GO v2). **Aucun chiffre du GO / NO-GO ici, aucun test GO lancé, aucun réglage sur une métrique GO.** Rien n'est commité. Choix techniques : une ligne S5 dans le DEC-log, datée du 28 déc.

## Ce qui change
- `engine/core/src/static_eq.rs` (nouveau) : Frank-Wolfe, recherche linéaire exacte (bissection sur la dérivée de l'objectif de Beckmann), flux conservés par itinéraire. Le calcul se fait heure de départ par heure de départ. Itération 0 = tout-ou-rien à vide (le routage V1). Plus courts chemins par arêtes, avec la règle des demi-tours ; arrêt dès que les destinations de l'origine sont fixées. Ensuite, tirage systématique des itinéraires de chaque trajet, qui dépend de la graine.
- Coût : `t = t0 (1 + α (x/c)^β)` (BPR, Bureau of Public Roads 1964). t0 = coût de routage V1 (temps à vide + retard de feu r²/2C). c = débit de saturation × voies × facteur (params.toml) × g/C du plan de feu de l'arête (capacité d'un groupe de voies à feu, HCM). Arête sans feu : capacité de saturation, sans réduction pour les priorités (limite). α = 0,15 et β = 4 sont **sourcés (BPR 1964) mais absents de params.toml** : ils sont proposés dans `docs/params_proposal.toml [s5_affectation]`, non signés. Le moteur les reçoit par option, sans valeur par défaut, et inscrit leur origine dans la provenance (`static_assign.bpr_source`).
- CLI : options `--static-assign --bpr-alpha --bpr-beta [--bpr-source --sa-rel-gap (1e-3) --sa-max-iter (100)]`, avec `--trips`, incompatibles avec `--assign` et `--frozen-zone`. Fichiers écrits : `affectation_statique.json` (journal par heure), `affectation_statique_flux.parquet` (arête, heure, flux, capacité, v/c, t0, t) et `affectation_statique_discret_s<graine>.json`. La provenance gagne la clé `static_assign` (schéma `provenance_run_v2` inchangé).
- Inchangés : la règle de bordure S2 (ADR-010 p.20), le fichier des flux observés `bordure_magenta_v3.parquet` (`42c163dd…`) et l'heure d'entrée en bordure, toujours estimée à vide (limite). Seuls les itinéraires de Paris passés à `border::prepare` changent. Sans `--static-assign`, le comportement est identique.
- Tests : `engine/core/tests/static_eq.rs` (6 tests).

## Résultats (fenêtre de la commande 2.8 : 6-20 h + 1 h de réserve, donc heures 5-19 ; demande `provisional.parquet` `e07fafc7…`)
- **Convergence** : 15 heures sur 15 convergent sous un écart relatif (RG) de 1e-3 ; le RG maximal est 9,7e-4. Il faut 0 à 31 pas par heure (26 à 8 h, 31 à 18 h). RG du tout-ou-rien à vide : 0,34 à 8 h et 0,35 à 18 h. Non routables : 0.
- Charge à l'équilibre (8 h) : v/c médian 0,024 sur Paris. 99 arêtes dépassent v/c = 1 (max 3,77), surtout des tertiaires et secondaires (82 sur 99). **Secteur (580 arêtes) : v/c moyen 0,062, max 0,67, aucune arête au-dessus de 0,85.** À l'équilibre, 5,3 % des véhicules-km changent d'arête par rapport au tout-ou-rien à vide. Les véhicules-heures passent de 14 134 (à vide) à 15 562 (+10 %).
- Discrétisation (une seule OD ou presque par trajet) : Σ|x_discret − x| / Σx ≤ 0,30 % par heure (graine 1).
- **Bordure produite, 10 graines, contre le même run au plus court chemin à vide** (`results/sim/S5_base`) :
  - Entrées a priori (32) : 34 617 → 34 461 injections en moyenne (−0,45 %), de 34 447 à 34 484 selon la graine. Σ|écart| par entrée = 646 (1,9 %). Le plus grand écart est sur l'entrée 9337 (−378).
  - Entrées observées (6) : P a priori 14 857 → 14 947 (+0,6 %). Les rapports M/P ne changent presque pas : Oberkampf 7,90 → 7,89, Parmentier 2,72 → 2,73, Réaumur 2,49 → 2,48, Villette 1,42 → 1,38, République 1,10 → 1,10, Magenta 0,52 → 0,52. Les injections observées sont identiques (24 323 ; 0 entrée-heure bornée, déficit 0).
  - **Diagnostic** : avec cette demande, l'affectation à l'équilibre ne déplace presque pas les flux d'entrée du secteur. Le réseau est peu chargé (v/c médian 0,02) et le secteur n'est saturé à aucune heure. L'écart M/P des axes Oberkampf, Parmentier et Réaumur ne vient donc pas du choix d'itinéraire à vide : il est dans la demande (volume ou répartition spatiale). C'est un constat, pas un réglage.
- Sensibilité α = 1,0 (NON SOURCÉE) : **non faite**. Je l'ai arrêtée après 15 min de mur, puisqu'au-delà de 15 min la règle 18 impose une fiche et l'accord de PM. Le dossier interrompu `results/sim/S5_eq_a1` reste en place : la suppression est bloquée par un hook. Il faudrait une fiche EXPERIENCES, avec une durée estimée de 20 à 40 min.
- **Déterminisme** : fenêtre 8 h (heures 7-8, graines 1-2) à 20 fils et à 5 fils : le Parquet des flux d'équilibre, la sortie du simulateur, `bordure_s1.csv`, `bordure_s2.csv` et les écarts de discrétisation sont identiques octet pour octet, et les journaux le sont aussi hors temps de mur. Test : bit à bit identique à 1 fil et à 8 fils (flux, RG, pas, itinéraires) ; même graine ⇒ mêmes itinéraires, autre graine ⇒ tirage différent.
- **Conservation** : la somme des flux par itinéraire d'une OD vaut sa demande (1e-9). Le flux par arête est la somme des flux par itinéraire. Chaque itinéraire est continu et respecte les demi-tours, de l'origine à la destination. Il y a un itinéraire par trajet. En simulation (graine 1) : 74 769 injectés = 74 769 arrivés + 0 en cours, 0 coincé.
- **Temps** (i7-14700, 20 fils) : affectation 352 s de mur pour 15 heures, soit environ 23 s par heure de départ. Run complet 5 min 56 s, contre 23 s au plus court chemin à vide. RAM max 4,6 Go (3,9 Go sans affectation). La simulation du secteur reste à 0,02 s de mur par heure simulée. Sous 15 min : pas de fiche EXPERIENCES. `docs/PERF.md` n'est pas mis à jour (hors du périmètre de cette tâche) : la simulation est inchangée, seul le prétraitement s'ajoute.

## Preuve V-R2 sur la bordure produite
`cd pipeline && uv run python ../tools/verif_demande_tenues.py --bordure --run-provenance ../results/sim/S5_eq/provenance_demande.json --out ../results/sim/S5_eq/verif_demande_tenues_s5_eq.json` donne **CONFORME**, code 0, en 81 s, avec 11,2 Go de mémoire au maximum. Demande : 496 stations sur 62 jours de calage, 39 118 871 lignes brouillées sans effet, témoin sensible. Bordure : 6 stations transmises, toutes de bordure, sur 62 jours ; les 4 fichiers reconstruits sont identiques, 39 722 692 lignes brouillées sans effet, témoin sensible. Run : statut `termine`, avec les empreintes vérifiées (demande `e07fafc7…`, bordure `42c163dd…`, arêtes `aaf8fc4f…`). L'affectation n'ajoute aucun fichier d'entrée : réseau, feux, paramètres et demande sont déjà cités par la provenance. Elle ne lit aucun comptage. Portée : la vérification ne contrôle pas le contenu de la clé `static_assign`, ce qui est sans objet pour V-R2.

## Commande pour régénérer la bordure (depuis la racine ; un `bordure_s<graine>.csv` par graine)
```
mkdir -p results/sim/S5_eq
engine/target/release/cli --network data/processed/network_paris_v12c_v3.parquet \
  --nodes data/processed/network_nodes.parquet --intersections data/processed/intersections_v12c.parquet \
  --params data/processed/params.json --trips demand/provisional.parquet \
  --signal-plans data/processed/feux_secteur_refA_v3.parquet \
  --sector-edges data/processed/secteur_magenta_simule_v1.parquet \
  --border-flows data/processed/bordure_magenta_v3.parquet \
  --static-assign --bpr-alpha 0.15 --bpr-beta 4 \
  --start-h 6 --hours 14 --drain-h 1 --seeds 1,2,3,4,5,6,7,8,9,10 \
  --summary results/sim/S5_eq/summary.json --out results/sim/S5_eq/edges_hourly.parquet
```
Empreintes (graine 1) : `bordure_s1.csv` `7a2477c7…`, `affectation_statique_flux.parquet` `ca63da18…`, `edges_hourly.parquet` `0d8b8b2b…`. Si la demande change (2.3, 2.4), il suffit de relancer la même commande.

## Tests
`cargo test --release --locked` : 99 passés, 0 échec, dont les 5 tests de vérité (t1 conservation, t2 Webster, t3 diagramme fondamental, t4 déterminisme, t5 pas de blocage) et les 6 tests S5. `cargo clippy --all-targets -D warnings` et `cargo fmt --check` passent. `pytest` : 412 passés, 2 ignorés ; `ruff check` et `ruff format --check` passent.

## À relire par le validator
1. La capacité BPR = s × voies × g/C, et t0 qui contient déjà le retard de feu uniforme : la congestion du feu est-elle comptée deux fois ?
2. α, β BPR (routes américaines de 1964) appliqués à une voirie urbaine à feux. Ils ne sont pas signés.
3. Le statique heure par heure : tout le trajet charge l'heure de son départ, et l'heure d'entrée en bordure reste estimée à vide.
4. Le seuil d'arrêt RG < 1e-3 (pas 1e-4) et son effet sur les flux de bordure (la discrétisation à 0,3 % domine).
5. La conclusion « le levier itinéraires est presque nul avec la demande provisoire », qui ne vaut que pour cette demande.
