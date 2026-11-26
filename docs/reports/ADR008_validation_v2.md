# Validation ADR-008 — splits v3 (option a + R-047), 24 nov. 2026

> Rapport du `validator`, 2e passage, **recopié par le project-manager** : l'écriture par le validator a été bloquée par `guard-bash.sh` (« recherche sur tout le disque interdite (règle 9) », probable faux positif sur le contenu du heredoc). Le validator s'est arrêté sans autre chemin. Recopie par l'outil Write, à ratifier par PM (voir DEC-log). Texte du validator, sans retouche de fond.

**VERDICT : SIGNÉ AVEC RÉSERVES.** Aucun point bloquant sur le fichier de splits v3. Rédaction de l'ADR à corriger avant signature (V-R1 ; règle 15 : pas de nouvelle relecture).

| Point | Verdict |
|---|---|
| 1. Déterminisme, SHA | VÉRIFIÉ |
| 2. Vérificateur, 2 échecs hérités | VÉRIFIÉ |
| 3. R-047, hors score, jours, tenue propre | VÉRIFIÉ AVEC RÉSERVES (V-R2, V-R3) |
| 4. B2, indépendance de la règle A | Vérificateur toujours non indépendant ; **levé par le contre-calcul du validator** |
| 5. Paire 188 / 209 m héritée | VÉRIFIÉ, réserve non bloquante (V-R4) |

## Vérifié (commandes relancées)
1. **Générateur** (`cd pipeline && uv run python ../tools/make_splits_adr008.py --out <scratchpad>/runN.json`, 2 fois) : code 0, SHA `0f93cc6a2cddf444037484b755c05cc31e393601b14d2f37ebb648625d0cc8b4`, `cmp` identique au fichier proposé. SHA de l'ancien fichier : 3d002526…af9f, inchangé.
2. **Vérificateur** (`--runs-passes`) : code 1, **2 échecs** (« base v1, moy_sommets : 2 paires », « base v2, moy_sommets : 2 paires »), 0 tenue du secteur dans chaque cas ; l'ancien fichier en a autant. Le reste est OK : jours, plis disjoints (876), plis anciens inchangés, hors score 12/12 liés, K3 `usable` 0, tenue du secteur liée 0/1, visible → tenue 0.
3. **Contre-calcul indépendant** (`indep.py`, n'importe aucun des deux scripts) : plis 11/12/13/14 = 37/10/1/12 ; pli 14 v3 = pli 14 v2 (`git show bba3282`) ; pli 13 v3 inclus dans v2 ; les 2 stations retirées passent au pli 11 et étaient **visibles** dans l'ancien fichier ; la tenue restante y était **tenue** ; transitions v→v 701, t→t 126, t→hors score 12, t→v 37, **v→t 0** ; jours 62/21/20 identiques.
4. **Règle A recalculée** (union-find maison, distances brutes) : fenêtre 44, entrées 8 (4 dans la fenêtre), pool 40, bordure 10, groupes 25/6/5/1/1/1/1 ; 3 tenues identiques avec la distance à la bordure et avec la définition de la fiche ; concordance avec les plis 11/12/13.
5. **Paire 188/209 m** : 187,9 m (moyenne des sommets), 209,4 m (mi-longueur) ; ensemble de paires identique dans l'ancien fichier et dans la v3 ; la tenue est hors secteur, son partenaire était déjà visible ; `make_splits.py` l. 181 mesurait à mi-longueur (209 m) : le fichier signé respecte sa règle des 200 m.
6. **Tenue restante** : ni dans N2 v1 (203), ni N2 v2 (296), ni parmi les 701 visibles de l'ancien fichier (base N3) ; aucun lien direct (200 m, arête, inverse, K3) avec une visible.
7. Tests : module 12 passés ; suite 280 passés ; ruff (épinglé) code 0.
8. 1 × 41 × 5 = 205 (nominal) ; 37 × 41 × 5 = 7 585.

## Point 4 (B2)
`verif_splits_adr008.py` ne recalcule toujours pas la règle A (l. 265-269, `nouveaux_plis = set(p_n) - set(p_a)`). Son contrôle 5 est **vide en v3** (aucune station nouvellement tenue) et passe par construction. Le second calcul vient du contre-calcul du validator (§ 3-4). R-046 levée par le validator, sans que le vérificateur soit devenu indépendant.

## Réserves (toutes non bloquantes)
- **V-R1 (rédaction, à corriger avant signature)** : chiffres périmés de l'ADR : « calage ≈ 35 » (37), « ≈ 7 175 » (7 585 pour 37), « 3 stations × 41 × 5 = 615 », « Seule la validation spatiale est faible (3 stations) ». Le seuil GO/NO-GO porte désormais sur 37 stations, dont 2 qui devaient être tenues.
- **V-R2** : « jamais vue » est vrai depuis le split du 21 nov. (`splits_guard`, N2 v1/v2, N3), mais la demande V1.6 (facteur 2,388, `provisional.parquet`) a utilisé les 869 stations et les 104 jours (`V1.6-V1.7_validation_v1` B2) ; étiquetée « contaminée », elle reste base par défaut de `demand_portes` / `portes_controle`. Écrire « jamais vue par un traitement postérieur au split » et prouver que le modèle final ne dérive pas de V1.6. Vaut pour toutes les tenues.
- **V-R3** : 205 h-capteurs est un maximum nominal (disponibilité non vérifiée avant l'étape 7) ; les 41 jours hors calage comprennent les 20 jours de « réserve » : la validation temporelle consomme ce lot, le mémoire doit le dire.
- **V-R4** : paire tenue/visible 188/209 m héritée à l'identique, conforme à la règle d'origine, hors secteur ; le vérificateur affichera toujours ces 2 échecs (échecs connus). 12 tenues hors secteur liées par K3 à une visible : hérité, aucune `usable` en v2 ; un module qui noterait sur la base v1 devrait les exclure.
- **V-R5** : contrôle 5 du vérificateur vide par construction en v3 ; ne pas le citer comme preuve d'indépendance vis-à-vis des runs passés (la preuve est le § 6).
- Restent ouvertes : R-048 (R3-R9 du rapport v1, dont bordure sans filtre `observe`, `plis_hors_score` non testé dans `calib_report`) et R-045.

Proposition : clore R-046 (contre-calcul) et R-047 (décision de PM appliquée et vérifiée) ; ouvrir V-R1 à V-R5.

## Questions d'un jury
- Que prouve une validation spatiale sur 1 station et au plus 205 heures-capteurs ? Pourquoi la garder ?
- Si les jours de réserve servent à la validation temporelle, que reste-t-il de réellement neuf pour l'étape 7 ?
- Les 2 stations rendues au calage devaient être tenues : la règle a-t-elle été choisie après avoir vu quelles stations étaient « propres » ?
- La demande V1.6, qui a vu toutes les stations, a-t-elle influencé un paramètre du modèle final ?
