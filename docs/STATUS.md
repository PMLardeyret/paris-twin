# État du projet — 2026-12-28
Jalon courant : phase 2 ouverte par ADR-009 (29 déc. 2026-19 janv. 2027) ; Porte 1 ouverte (9 déc.).
Prochaine échéance : 11 janv. 2027 — outline ; 19 janv. 2027 — GO / NO-GO (dernière date).

## Fait depuis le dernier point
- ADR-009 (calendrier, définitions) et ADR-010 (suites de l'audit) consignés ; programme redaté, plan SUMO abandonné.
- 77e7361 poussé, CI verte.
- serde_json 1.0.157, filelock 4.3.0 (`cargo audit` sans avis serde_json, `pip-audit` propre) ; hook pre-commit actif.
- Tests de vérité à 5 s de temps perdu : validator SIGNÉ AVEC RÉSERVES, PORTE1-R1 levée.
- Demande régénérée sans stations tenues (ancienne : `demand/provisional_v1.parquet`) : validator SIGNÉ AVEC RÉSERVES ; V-R2 non levée.

## En cours (agent, tâche, attendu le)
- Rien ne tourne.

## Bloqué
- Tâche 2.8 : B4i-V1 (doublons dans la demande), B4i-V2 (jumelles K3, ADR de PM), B4i-V3 (libellé).
- Chiffres du GO / NO-GO : agrégation « heure par heure » à préciser (ADR-009 point 3).
- Run B / N2 v2 (R-001, gelée) et P3 (R-003) : en pause (ADR-007).

## À faire par PM (100 % humain)
- [ ] Relance DVD du 22 déc. : envoyée ? réponse ? sinon CADA
- [ ] `sudo apt install unzip`
- [ ] `CLAUDE.md`, dates butoirs : GO / NO-GO au 19 janv. 2027, sans « vs SUMO »
- [ ] Paramètres : commentaire « FIXTURE : 4.0 » périmé (R1-V6)
- [ ] Fiche V1.3 : 10 appariements (1.a)
- [ ] AI_LOG : colonne PM ; rapports du tuteur du 18 nov.
- [ ] Page pour le directeur ; outline (11 janv.)
- [ ] Sauvegarde de `data/` hors du NAS

## Décisions attendues de PM
- Somme horaire : chaque heure de pointe en moyenne des jours, ou chaque heure de chaque jour ?
- Jumelles K3 : retirer du calage les 14 stations identiques à des tenues notées ?

## Risques actifs
- Le GO / NO-GO dépend surtout de la tâche 2.2 (bordure observée, non développée) : sans elle, à 8 h Σ M / Σ C = 0,60 et GEH < 5 = 17,6 % (diagnostic, pas un critère).
- Secteur à 30 km/h : occupation critique du modèle 0,33 (AUD-R4).
- Validation spatiale illustrative ; bordure 38 / 40 entrées (P1-N1).
- Plans de feux : référence synthétique tant que la Ville ne répond pas.
