# ADR-009 — Reprise après le 22 déc. et définitions du GO / NO-GO

- **Statut : DÉCIDÉ ; points 1, 2, 4, 5, 6 signés par PM le 28 déc. 2026** (réponse écrite en session). Proposé le même jour par le project-manager. Point 3 **refusé**.
- **Amende** : ADR-007 décision 6 ; ADR-008 décisions 1, 3 et § Conséquences ; `PLAN_B_SUMO.md`.
- **Pièces** : `docs/reports/AUDIT_2026-12-28_v1.md` (B1, B2, R3), `B3B4_validation_v1.md` (BB-R1, BB-R2).

## Contexte
Le GO / NO-GO du 22 déc. est passé sans décision ; la phase 2 n'a pas commencé. La règle 17 bloque les tâches 2.x sans ADR. Les définitions des critères du GO / NO-GO n'étaient pas fixées et le verdict en dépend : un modèle à 80 % de la moyenne obtient 48,9 % de GEH < 5 par jour (NO-GO) et 77,1 % sur les moyennes (GO).

## Décisions
1. **Calendrier : dernière date.** Phase 2 du 29 déc. 2026 au 19 janv. 2027 ; GO / NO-GO **mar. 19 janv. 2027**. Au 19 janv., une bascule vers SUMO ne tient plus dans le calendrier : **un NO-GO ne change pas de moteur** ; il réduit le périmètre au **secteur avec flux de bordure figés**. La bascule SUMO d'ADR-007 décision 6 et de `PLAN_B_SUMO.md` est abandonnée. Outline (11 janv.), écrit (31 mars) et soutenance inchangés. La phase 3 glisse après le GO / NO-GO ; la Porte 3 est redatée à ce moment.
2. **GEH** : par station, heure de pointe **et jour**, moyenne sur les graines avec IC 95 %. Le GEH sur la moyenne des jours est rapporté à titre d'information (lecture habituelle de la norme britannique), sans verdict.
3. **Somme horaire : proposition refusée.** Juger sur la pointe agrégée laisserait les écarts d'une heure à l'autre se compenser : assouplissement après avoir vu les données. **Le critère reste l'écart heure par heure** ; la pointe agrégée est donnée en complément.
4. **Jours** : le GO / NO-GO s'évalue sur les **jours de calage seuls**. Les 21 jours de validation restent intacts jusqu'à l'évaluation finale.
5. **Secteur : 29 séries** (règle « au moins une arête dans le secteur ») au lieu de 37 stations : une série dupliquée compte pour une seule mesure (ADR-002). Validation temporelle : 29 × 21 × 5 = **3 045 heures-capteurs** (remplace les 3 885 d'ADR-008).
6. **Les 33 paires dupliquées entre stations tenues** sont dédupliquées aussi, avant l'évaluation finale.

## Conséquences
`PROGRAMME.md`, `PLAN_B_SUMO.md`, `ADR-003`, `ADR-007` et `STATUS.md` mis à jour. Les dates butoirs de `CLAUDE.md` (GO / NO-GO 22 déc., « moteur Rust vs SUMO ») restent à corriger par PM. `calib_report` évolue pour les points 2 et 3.

**À préciser par PM** (point 3) : l'écart « heure par heure » est-il exigé sur chaque heure de pointe en moyenne des jours de calage, ou sur chaque heure de chaque jour ? Aucun chiffre du GO / NO-GO n'est produit avant cette précision. **Précisé le 28 déc. : moyenne des jours de calage (ADR-010 point 14).**

## Signature
Points acceptés : 1 (avec la condition « dernière date »), 2, 4, 5, 6. Point 3 : non.
PM : réponse écrite en session. Date : 28/12/2026
