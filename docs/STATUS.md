# État du projet — 2026-12-09
Jalon courant : phase 1, vers la Porte 1 (dim. 29 nov.) — ADR-008 signé, splits v3 en place ; aucune réserve bloquante pour la Porte 1.
Prochaine échéance : Porte 1 (`/gate`, sans appli testée : option A) puis tâche 2.1 ; GO / NO-GO mar. 22 déc. 2026.

## Fait depuis le dernier point
- Option A d'ADR-007 (PM, 26 nov.) : amendements rédigés (ADR-007 décision 4 ; ADR-008 décision 5 retirée), PROGRAMME mis à jour (1.c, 1.f retirées, 2.1 sans relevé). **Signature de PM en attente** sur l'amendement d'ADR-007.
- `docs/reports/FEUX_reference_tuteur_v1.md` déposé par PM : entrée de la tâche 2.1, à lancer après la Porte 1.
- PR n° 1 fusionnée par PM (README, NOTICE, TIMING_RESEARCH) : hors programme, à sa demande ; consignée dans AI_LOG.
- ADR-008 signé par PM, `data/splits.json` = splits v3 (SHA 0f93cc6a…c8b4), commit 432b0e1.
- Réserves de la Porte 1 traitées (calibration-scientist, validator SIGNÉ AVEC RÉSERVES, `P1_reserves_validation_v1.md`) : R-002, R-044, R-048 levées ; R-045 réduite à l'extension de `verif_fuite_split.py` (étape 7). Fiche secteur v3 ; R3/R4 sans effet (bordure 10, tenues 3, calage 35 inchangés) ; `calib_report` exclut bordure et `plis_hors_score` (pytest 292 verts, ruff propre).
- Tests moteur : cargo test 72 verts (4 ignorés), clippy sans alerte.
- Nouvelles réserves non bloquantes P1-N0 à P1-N7 (`RESERVES.md`).

## En cours (agent, tâche, attendu le)
- Rien ne tourne. Prochaine tâche CC : `/gate` Porte 1 (plus d'appli à tester), puis 2.1.

## Bloqué
- Run B / N2 v2 (R-001, gelée) et P3 (R-003) : en pause (ADR-007).

## À faire par PM (100 % humain)
- [ ] Signer l'amendement d'ADR-007 (option A) — bloc de signature en fin de fichier
- [ ] Fiche V1.3 : 10 appariements tirés au hasard (1.a) — en retard (jeu. 26)
- [ ] AI_LOG : colonne PM ; déposer les trois rapports du tuteur du 18 nov. — ven. 27
- [ ] Courriers à la Ville : date d'envoi à me donner pour `CONTACTS.md` (non renseignée, `[DATE]` dans la consigne) ; DVD : réponse ? sinon CADA
- [ ] Page pour le directeur — lun. 30
- [ ] Sauvegarde de `data/raw/` hors du PC ; veille désactivée sur secteur

## Décisions attendues de PM
- Tranché le 26 nov. : ADR-008 corrigé (21 jours, base spatiale 105) ; P1-N6 ratifiée une fois ; règle des faux positifs de `guard-bash` (DEC-log).
- Tranché le 26 nov. : recopies des rapports du validator du 24 nov. ratifiées (procédure normale depuis le 26 nov.).
- Aucune décision en suspens. Différé, sans urgence : clé explicite `stations.plis_bordure` dans le prochain fichier de splits (P1-N2) — peut attendre.

## Risques actifs
- Validation spatiale du secteur illustrative (1 station) ; preuves = validation temporelle (21 jours, 3 885 h-capteurs) + transfert C.
- Bordure dépendante de la source des coordonnées (38 / 40 entrées, P1-N1) : à figer pour la tâche 2.2.
- V-R2 bloquante avant la tâche 2.8 (demande V1.6).
- Plans de feux : référence synthétique (option A, sans relevé) tant que la Ville ne répond pas ; résultats en gains relatifs sur ≥ 3 plans de référence (ADR-007 décision 4).
