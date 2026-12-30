# P4N3 — Squelette de l'AG niveau 1, test de vérité de Webster, fumée du secteur (v1)
30 déc. 2026, optimizer. Branche `nuit-29dec` (ADR-011, étape 3), fiche EXP-023. Tolérances écrites et commitées AVANT le run (commit `636b845`), inchangées.

## Construit (aucune dépendance nouvelle, Cargo.toml et Cargo.lock inchangés)
- `engine/core/src/ga.rs` : codage par carrefour (cycle, un poids par phase, décalage en fraction du cycle), contraintes DURES par décodage (cycle [max(50, minima + interverts), 90] s, jaune 3 s et rouge intégral des paramètres jamais variables, vert ≥ max(vert minimal 7 s, plancher piéton)), contrôle `Problem::check` sur chaque individu évalué ; tournoi, croisement uniforme par carrefour, mutation gaussienne bornée (réflexion, décalage circulaire), élitisme ; journal par génération (`run_<graine>.parquet` : generation, best, median, worst, mean, diversity, evaluations, ga_seed) ; distance L2 normalisée ; `lost_time` (temps perdu par trajet + arêtes-heures d'occupation > 50 %).
- `ga_truth.rs` (test de vérité), `ga_sector.rs` (secteur à frontière figée, itinéraires et bordure figés : DEC-log), pilote `engine/cli/src/bin/ga.rs` (`webster`, `webster-hors-echantillon`, `secteur`). Moteur de simulation inchangé ; seule l'étiquette `PlanSource::GaCandidate` est ajoutée.
- `tools/p4n3_planchers.py` (planchers piétons des plans de référence, refuse les entrées gelées), `tools/p4n3_figures.py` (SVG sans dépendance). Réglages hors brief : `docs/params_proposal.toml` [ga_niveau1], choix de travail.
- Tests : 8 unitaires (`ga`), 3 rapides + 1 complet `#[ignore]` (`tests/ga_webster.rs`), 4 pytest. cargo fmt, clippy `-D warnings`, cargo test, ruff, pytest (429 passés) verts.

## Test de vérité (partie A) : TENU
Deux carrefours isolés, 30 graines communes, AG 50 × 100 (4 550 évaluations), population initiale aléatoire. Balayage 41 cycles × 51 parts. Sorties `results/ga/p4n3_webster/`.

| Carrefour | C0 Webster | C AG | part AG (cible 0,55) | retard AG / min. balayage (W1 ≤ 1,01) | écart C (W2 ≤ 0,10) | écart part (W3 ≤ 0,05) | min. balayage à |
|---|---|---|---|---|---|---|---|
| Y = 0,65 | 57,14 s | 55,55 s | 0,546 | 0,9944 | 0,028 | 0,004 | C = 60 s, part 0,56 |
| Y = 0,75 | 80,00 s | 78,01 s | 0,551 | 0,9948 | 0,025 | 0,001 | C = 85 s, part 0,56 |

D (déterminisme) : journal `33833125…a5d6`, plan, balayage et verdict identiques octet pour octet à 1 et 20 fils. Le test `#[ignore]` en `--release` passe aussi.

Diagnostics, sans verdict :
- retard(C0, verts de Webster) / min. du balayage : 1,014 et 1,011.
- Courbe plate : bande à 2 % du minimum étendue sur 50-65 s (Y = 0,65) et 76-90 s (Y = 0,75), non continue (P4N3_validation_v1, R4). W2 est donc une preuve faible ; la tolérance de ± 10 % a à peu près la largeur du plateau.
- W1 < 1 : sur les graines du run, l'AG bat la grille (cycle continu, décalage). Sur 30 autres graines (31-60, `hors_echantillon.json`), écart apparié AG − Webster de +0,13 s [−0,24 ; +0,51] et +0,09 s [−0,51 ; +0,70] : indiscernables. AG − minimum du balayage : +0,58 s [+0,20 ; +0,96] (Y = 0,65, AG moins bon) et +0,07 s [−0,54 ; +0,68]. Une partie de l'avantage de l'AG vient d'un sur-ajustement aux nombres aléatoires communs.

## Fumée du secteur (partie B) : NON INTERPRÉTABLE (demande provisoire)
Entrées P4N2 (aucune entrée gelée), plans `feux_secteur_refA_v2`, planchers `data/processed/p4n3/planchers_refA_v2.parquet` (`10a4bd78…f3fc`). Réglages : 7-10 h + 1 h, graines 1-3, population 20, 5 générations, pénalité 3 600 véh.s. Résultat : `rc=0`, 6,6 s de mur, dont 2,4 s de préparation et 3,8 s d'AG. 92 carrefours, 368 gènes, 139 phases avec plancher, 0 carrefour exclu, 110 évaluations, toutes contrôlées conformes. 58 plans de référence projetés : 43 sont sous le plancher piéton ; 15 ont une phase à 7 s, déplacée de ≤ 0,07 s par la borne `W_MIN` = 1e-3 des poids (limite connue). La diversité tombe de 0,44 à 0,04 en 5 générations. Les scores sont dans `results/ga/p4n3_fumee/resume_1.json` et ne sont pas interprétés. Coût mesuré d'environ 0,06 cœur.s par heure simulée, cohérent avec la variante B d'EXP-022 (0,38-0,68 h de mur pour 45 000 évaluations).

## Gain brut / après adaptation / robuste
Sans objet : aucun run interprétable, pas de rejeu dans Paris entier (Paris bloque en dynamique), pas de robustesse.

## Reste à faire / à contre-vérifier par validator
1. Tolérances de `ga_truth.rs` = fiche EXP-023 (`636b845`) ; verdict et égalité des SHA à 1 et 20 fils.
2. Lecture de W2 face au plateau ; sur-ajustement hors échantillon (IC ci-dessus, quantile de Student 2,045 à 29 ddl).
3. Choix déclarés (DEC-log) : itinéraires figés, fitness sur le secteur seul (pas Paris entier), pénalité non sourcée, borne `W_MIN`, population initiale aléatoire uniforme (effondrement de la diversité au secteur), 120 s du tramway non gérés, « journées types » absentes (une seule demande provisoire).
4. Figures : `results/ga/*.svg`, copiées dans `docs/figures/P4N3_*.svg`.
