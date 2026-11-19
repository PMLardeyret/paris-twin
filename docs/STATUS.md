# État du projet — 2026-11-19
Jalon courant : V1 terminée (V1.0-V1.9, rapport `docs/reports/V1_FINAL_v1.md`), aucune cible atteinte. Chantier actif : diagnostic du blocage du moteur (offre avant demande), puis V1.8 en journée continue.
Prochaine échéance : 2026-11-29 — secteur définitif (ADR-003). GO / NO-GO moteur Rust vs SUMO : date à rebaser après le diagnostic (l'ancienne date du 22 déc. reposait sur le relevé terrain, abandonné).
Règle : STATUS.md est mis à jour dans le même commit que chaque jalon ; push à chaque commit de jalon (le statut validé / non relu est dans `docs/reports/V1_journal.md`, pas dans git).

## Fait depuis le dernier point
- 2026-11-19 : 7 commits locaux poussés (origin/main = af90f01) ; décisions PM D1-D13 consignées dans `docs/decisions/DEC-log.md`.
- V1.0-V1.9 commitées. Lot de dépendances V1.0 approuvé par PM (DEPENDENCIES.md).
- V1.2 : réseau issu de l'extrait Geofabrik Île-de-France `.osm.pbf` (daté 2026-11-17, `osm/ile-de-france-latest.osm.pbf`, lu avec pyosmium 4.3.2, hashé dans `data/SOURCES.md`), pas de l'ancien `paris_highways.osm` (conservé dans SOURCES.md pour mémoire).

## En cours (agent, tâche, attendu le)
- sim-engineer : diagnostic du blocage (a occupation > 1 sur 568 arêtes ; b vitesse 16,7 vs Edie 7,9 km/h ; c rotations_au_rouge en pointe Paris 8-9 h, 3 graines ; d cause, offre avant demande) → `docs/reports/V1_diag_blocage_v1.md`. Validator obligatoire ensuite.
- validator : V1.6 et V1.7 → `docs/reports/V1.6-V1.7_validation_v1.md`.

## Bloqué
- Calage : rien ne démarre avant V1.8 en journée continue, elle-même dépendante du blocage moteur.

## À faire par PM (100 % humain)
- [ ] Sauvegarder `data/raw/` hors du PC
- [ ] Créer le projet Claude et connecter le dépôt GitHub
- [ ] DVD (plans de feux) : réponse ? sinon saisine CADA si rien sous un mois après l'accusé de réception
- [ ] Remplir la fiche V1.3 (`docs/reports/V1.3_fiche_pm.md`) ; trancher la règle arête unique / marge 30 m ; trier les 39 portes
- [ ] Récupérer le PDF de Friedrich et al. (2019), TRR 2673(4), 722-732, DOI 10.1177/0361198119838849 (accès EDHEC) → `data/raw/` (sans lui, V1.8 sans SQV)
- [ ] Recopier `data/splits.json` à partir du script proposé dans `tools/` (à venir)
- [ ] Mesure NAS (i7-14700, 28 fils) : temps d'une graine Paris 8-9 h, quand tu me le diras
- [ ] Trancher les 5 carrefours à feux hors composante ; sources des 4 s/phase, 7,5 m, 1 800 véh/h avant le fichier verrouillé des constantes ; Natterer 2024/2025
- [ ] Tester `web/` en navigateur

## Décisions attendues de PM
- Secteur définitif (ADR-003) avant le 29 nov. : zone 1 (Rapée/Austerlitz/Bercy) provisoire.
- ADR-004 (décomposition du gain, rejeu sans adaptation, proposé par le tuteur) ; ADR-006 (demande élastique et JO). Rien n'est codé dessus avant l'ADR.
- V1.0 : crate `core` renommée `twin-core` ; `pytest` se lance depuis `pipeline/` ; `ci.yml` utilise gitleaks-action (licence possible si dépôt d'organisation).
- SQV : formule, f et seuils NON vérifiés (`docs/reports/SQV_source_v1.md`).

## Abandonné / en sommeil
- Relevé terrain (séjours 1-3, 8-10, 15-17 déc.) ABANDONNÉ : plans de feux demandés à la Ville (DVD). V1.4b (appli de relevé, `tools/survey/`) = plan B, en sommeil. Les feux Webster reconstruits sont l'hypothèse de travail, étiquetés `reconstructed` partout.
- Location de serveur : abandonnée ; échéance du 30 nov. retirée.

## Risques actifs
- Plans de feux non publics : résultat dépendant de l'hypothèse Webster tant que la DVD ne répond pas.
- Moteur : blocage sous demande provisoire non diagnostiqué ; une journée continue à 3 graines n'a pas terminé en plus de 2 h.
- Quota hebdomadaire : surveiller `/usage`.
