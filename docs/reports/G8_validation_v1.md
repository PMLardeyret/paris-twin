# G8 — validation v1 (validator, recopié par le PM-agent car le validator est en lecture seule)

VERDICT : point 1 (`docs/params_proposal.toml`) SIGNÉ AVEC RÉSERVES ; point 2 (libellés `calib_report.py`) REFUSÉ.
Tests : `uv run pytest -c pyproject.toml ../tests/test_calib_report.py` (depuis pipeline/) = 25 verts ; ruff propre. Sans `-c`, la collecte échoue.

## Bloquants (point 2)
- B1 Facteur 2,388, r = 0,18 et « ~2 % des arêtes » écrits en dur (LABEL l. 73, sous-titre figure profil l. ~460, causes 1 et 5 l. 1181 et 1206) : faux dès qu'un split existe (facteur recalculé sur jours/stations de calage). Le test « avec split » ne cherche pas ces chaînes.
- B2 Provenance du run non vérifiée : `cmd.txt` sans hash de la demande ; `trips_sha256_16` = hash de la demande actuelle, pas celle du run. Un ancien run avec une demande reconstruite passe le garde-fou.
- B3 En-tête faux avec split : « {n} jours de référence = mardis-jeudis 2025 … » (l. ~938) ; avec split c'est le sous-ensemble de calage.

## Réserves point 2
- Figures SVG sans état du split (sans split : pas « contaminé » ; avec split : « stations usable »).
- Test avec split sur une seule station : NaN dans la carte (RuntimeWarning l. 521), SVG invalide non vérifié.
- « Avec split » ≠ « non contaminé » (le split sera postérieur à V1.8/P1, qui ont vu tous les jours) : l'en-tête doit le dire (décision PM).
- `provenance()` relit le fichier de splits trois fois ; « 19 stations multimodales » en dur.

## Réserves point 1
- SOURCE circulaire : reassign_frac 0,10 et flow_convergence 0,02 citent le template, qui n'a pas de source.
- Changement de sens : le template dit « fraction de conducteurs », le code applique 0,10 aux seuls guidés (taux effectif p_guided × 0,10).
- p_guided_baseline = 1,0 (défaut CLI implicite) : hypothèse d'équilibre complet qui conditionne le résultat central → ADR de PM (couvert par G2).
- max_iterations = 30 : ≈ 8 040 s par itération de 25 h, ≈ 69 h par graine ; 10 graines inatteignable ; non rapproché de PERF.md/INFRA.md.
- Constantes cachées absentes : 32 retirages si destination = origine (demand.rs) ; plancher max(X, 1) (assign.rs l. 106).
- « Sous-estime la surdispersion » sans source ni calcul ; 900 s MATSim de mémoire ; Vardi 1996 = précédent d'estimation, pas justification de la variabilité inter-jours.
- Bloc B3/P1 commité en 46718fe alors que assign.rs et le retirage n'arrivent qu'avec 854116d ; en-tête daté 2026-10-12, accents absents.
- Hors périmètre : `demand_provisional_stats.json` sans clé `scale_factor_calcule` (artefact antérieur au code).

## Vérifié par le validator
Valeurs de la proposition = code et `params_v1.json` ({0,1 ; 0,02 ; 30 ; 900}) ; 2,388 = 2,38765 ; r = 0,17972 (869 stations) ; plafond 0,733 ; formules de coût identiques à assign.rs/routing.rs. Aucun fichier de split n'existe : état « contaminé (pas de split) » correct.

## Questions de jury
Un résultat « avec split » est-il propre si facteur et routage ont été choisis sur tous les jours ? Pourquoi équilibre de base à 100 % de guidés et réaction à 30-70 % ? Comment prouver que le run a utilisé la demande citée ? 30 itérations × 2,2 h × 10 graines : calcul fait ? IC sur runs non convergés ?
