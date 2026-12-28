# État du projet — 2026-12-28
Jalon courant : Porte 1 ouverte (9 déc.) ; phase 2 non commencée, **bloquée faute d'ADR** (GO / NO-GO du 22 déc. passé).
Prochaine échéance : 11 janv. 2027 — outline ; GO / NO-GO à redater (ADR-009 proposé).

## Fait depuis le dernier point
- Migration vers le NAS Linux vérifiée : cargo test 72, pytest, ruff ; SHA de `data/raw` et des splits conformes ; index git Windows réparé. Installés : uv 0.12.17, environnement du verrou, cargo-audit 0.22.2.
- Audit du validator : REFUSÉ pour lancer la phase 2 en l'état (`AUDIT_2026-12-28_v1.md`).
- Doublons et `calib_report` corrigés (B3, B4 ii-iv), validator SIGNÉ AVEC RÉSERVES : secteur 29 séries (au moins une arête) et non 37. pytest 299 verts, 2 sautés (`unzip` absent).
- ADR-009 rédigé, PROPOSÉ (calendrier, définitions des critères).

## En cours (agent, tâche, attendu le)
- Rien ne tourne.

## Bloqué
- Tâches 2.x : règle 17, ADR-009 à signer (AUD-B1).
- PORTE1-R1 : à 5 s de temps perdu, 2 tests de vérité échouent (`webster_formule_et_plan` : L = 8 s codé en dur ; `t5` : surcharge à V/C 1,107 hors [1,0 ; 1,09]). Proposition non appliquée : `PORTE1R1_fixture_5s_v1.patch`.
- Vulnérabilités : serde_json 1.0.154 (3 avis, corrigé en ≥ 1.0.157), filelock 4.2.7 (outil de dev, corrigé en 4.3.0). Règle DEPENDENCIES : arrêt, pas de mise à jour sans PM. Non lancées à la Porte 1.
- Run B / N2 v2 (R-001, gelée) et P3 (R-003) : en pause (ADR-007).

## À faire par PM (100 % humain)
- [ ] Signer ou corriger ADR-009
- [ ] Relance DVD (prévue le 22 déc., avec la question `etat_barre`) : envoyée ? réponse ? sinon CADA
- [ ] Fiche V1.3 : 10 appariements (1.a)
- [ ] AI_LOG : colonne PM ; rapports du tuteur du 18 nov.
- [ ] Page pour le directeur
- [ ] Sauvegarde de `data/` hors du NAS

## Décisions attendues de PM
- Liste du 28 déc. (résumé `.usine/resume.md`) : ADR-009, patch PORTE1-R1, mises à jour de dépendances, unzip et pre-commit, push, demande propre pour `calib_report`, corrections de rédaction (PORTE1-R3).

## Risques actifs
- Le GO / NO-GO dépend surtout de la tâche 2.2 (bordure observée, non développée) : sans elle, à 8 h Σ M / Σ C = 0,60 et GEH < 5 = 17,6 % (diagnostic, pas un critère).
- Secteur à 30 km/h : occupation critique du modèle 0,33 (AUD-R4).
- Validation spatiale illustrative ; bordure 38 / 40 entrées (P1-N1).
- V-R2 / AUD-B4i : `calib_report` refuse la demande actuelle.
- Plans de feux : référence synthétique tant que la Ville ne répond pas.
