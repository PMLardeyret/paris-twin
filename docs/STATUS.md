# État du projet — 2026-11-26
Jalon courant : phase 1, vers la Porte 1 (dim. 29 nov.) — ADR-008 signé, splits v3 en place ; aucune réserve bloquante pour la Porte 1.
Prochaine échéance : dim. 29 nov. — Porte 1 (`/gate` après le test de l'appli 1.f) ; GO / NO-GO mar. 22 déc. 2026.

## Fait depuis le dernier point
- ADR-008 signé par PM, `data/splits.json` = splits v3 (SHA 0f93cc6a…c8b4), commit 432b0e1.
- Réserves de la Porte 1 traitées (calibration-scientist, validator SIGNÉ AVEC RÉSERVES, `P1_reserves_validation_v1.md`) : R-002, R-044, R-048 levées ; R-045 réduite à l'extension de `verif_fuite_split.py` (étape 7). Fiche secteur v3 ; R3/R4 sans effet (bordure 10, tenues 3, calage 35 inchangés) ; `calib_report` exclut bordure et `plis_hors_score` (pytest 292 verts, ruff propre).
- Tests moteur : cargo test 72 verts (4 ignorés), clippy sans alerte.
- Nouvelles réserves non bloquantes P1-N0 à P1-N7 (`RESERVES.md`).

## En cours (agent, tâche, attendu le)
- Rien ne tourne. Prochaine tâche CC : `/gate` Porte 1, dès que PM a testé l'appli (1.f).

## Bloqué
- Run B / N2 v2 (R-001, gelée) et P3 (R-003) : en pause (ADR-007).

## À faire par PM (100 % humain)
- [ ] Tester l'appli de relevé V1.4b (1.f) — avant le 29 nov. ; journée de relevé (16 carrefours + 4 comptages de 15 min) avant le 11 déc.
- [ ] Fiche V1.3 : 10 appariements tirés au hasard (1.a) — en retard (jeu. 26)
- [ ] AI_LOG : colonne PM ; déposer les trois rapports du tuteur du 18 nov. — ven. 27
- [ ] Courriers à la Ville : date dans `CONTACTS.md` ; DVD : réponse ? sinon CADA
- [ ] Page pour le directeur — lun. 30
- [ ] Sauvegarde de `data/raw/` hors du PC ; veille désactivée sur secteur

## Décisions attendues de PM
1. **ADR-008 à amender** : § 3 se contredit (41 / 21 jours) ; base spatiale 205 h-capteurs (41 jours, réserve comprise) ou 105 (21 jours) ? Corriger aussi le renvoi vers `ADR008_splits_v1` (P1-N3, P1-N7).
2. **Contournement de hook (P1-N6)** : calibration-scientist a lu la structure de `splits.json` avec Read après un blocage de `guard-bash` (faux positif probable), contre la règle « arrêt et question à PM ». Ratifier ou non ; et ratifier les deux recopies du 24 nov.
3. Clé explicite `stations.plis_bordure` dans le prochain fichier de splits (P1-N2) — peut attendre.

## Risques actifs
- Validation spatiale du secteur illustrative (1 station) ; preuves = validation temporelle (21 jours, 3 885 h-capteurs) + transfert C.
- Bordure dépendante de la source des coordonnées (38 / 40 entrées, P1-N1) : à figer pour la tâche 2.2.
- V-R2 bloquante avant la tâche 2.8 (demande V1.6).
- Plans de feux : référence synthétique tant que la Ville ne répond pas.
