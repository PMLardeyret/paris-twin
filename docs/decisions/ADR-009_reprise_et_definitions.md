# ADR-009 — Reprise après le 22 déc. et définitions du GO / NO-GO

- **Statut : PROPOSÉ** par le project-manager le 28 déc. 2026. **Rien n'est appliqué** tant que PM n'a pas signé.
- **Pièces** : `docs/reports/AUDIT_2026-12-28_v1.md` (B1, B2, R3), `B3B4_validation_v1.md` (BB-R1, BB-R2).

## Contexte
Le GO / NO-GO du 22 déc. est passé sans décision ; la phase 2 n'a pas commencé. La règle 17 bloque les tâches 2.x sans ADR. Les définitions des critères du GO / NO-GO ne sont pas fixées et le verdict en dépend : un modèle à 80 % de la moyenne obtient 48,9 % de GEH < 5 par jour (NO-GO) et 77,1 % sur les moyennes (GO).

## Décisions proposées (PM coche ou corrige)
1. **Calendrier.** Phase 2 redatée du 29 déc. au 19 janv. 2027 ; GO / NO-GO **mar. 19 janv. 2027**. Outline (11 janv.), écrit (31 mars) et soutenance inchangés. La phase 3 du programme glisse après le GO / NO-GO ; la Porte 3 est redatée à ce moment.
   *La date est une proposition, sans estimation de charge mesurée. La tâche 2.2 est un développement, pas un réglage.*
2. **GEH** : par station, heure de pointe **et jour** (unité d'ADR-008), moyenne sur les graines avec IC 95 %. La version « sur la moyenne des jours » est publiée à côté, sans verdict.
3. **Somme horaire** : écart sur la pointe agrégée (code actuel), écarts heure par heure publiés à côté.
4. **Jours** : le GO / NO-GO s'évalue sur les **jours de calage seuls**. Les 21 jours de validation restent intacts jusqu'à l'étape 7 (amende ADR-008, § Conséquences).
5. **Stations du secteur** : règle « au moins une arête dans le secteur », soit **29 séries** (et non 37 comme l'écrit ADR-008) ; validation temporelle 29 × 21 × 5 = 3 045 heures-capteurs (amende ADR-008 décisions 1 et 3).
6. **Séries dupliquées entre stations tenues** (33 paires) : dédupliquées elles aussi avant l'évaluation finale.

## Conséquences
`PROGRAMME.md`, `CLAUDE.md` (dates butoirs : PM) et `STATUS.md` mis à jour après signature. Le point 2 demande une évolution de `calib_report`.

## Signature
Points acceptés : ____________
PM : ____________  Date : ____________
