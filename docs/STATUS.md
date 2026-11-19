# État du projet — 2026-11-19
Jalon courant : V1 terminée (V1.0-V1.9, rapport `docs/reports/V1_FINAL_v1.md`), aucune cible atteinte. Chantier actif : diagnostic du blocage du moteur (offre avant demande), puis V1.8 en journée continue.
Prochaine échéance : 2026-11-29 — secteur définitif (ADR-003). GO / NO-GO moteur Rust vs SUMO : date à rebaser après le diagnostic (l'ancienne date du 22 déc. reposait sur le relevé terrain, abandonné).
Règle : STATUS.md est mis à jour dans le même commit que chaque jalon ; push à chaque commit de jalon (le statut validé / non relu est dans `docs/reports/V1_journal.md`, pas dans git).

## Fait depuis le dernier point
- 2026-11-19 · CI : python rouge (ruff format + test_demand_provisional sans data/processed) corrigé, CI verte au push 1b77a4f. Règle 16 complétée (vérifier la CI après chaque push).
- 2026-11-19 · Diagnostic du blocage (sim-engineer, `docs/reports/V1_diag_blocage_v1.md`, non encore validé) : (a) occupation > 1 = définition (9 arêtes > 1, max 1,096), pas un bug ; (b) 16,7 km/h = biais du survivant, Edie 7,9 est la bonne mesure (optimiste) ; (c) rotations_au_rouge 8-9 h, 3 graines : 13/15/13 (fenêtre 7-9 h), 27/24/17 (continu 0-9 h) ; (d) cause = routage figé sans terme de capacité, anneau de 42 arêtes SE fermé vers 8 h 16-8 h 21 selon la graine (fenêtre 7-9 h) ; en journée continue le blocage commence dès 3 h 40 côté porte de Vincennes (diagnostic v2, relecture en cours).
- 2026-11-19 · validator V1.6 et V1.7 : VALIDÉ AVEC RÉSERVES, 3 bloquants avant la phase 2 (`docs/reports/V1.6-V1.7_validation_v1.md`) : B1 les tests écrasent le fichier de stats source des chiffres V1.6 ; B2 aucun garde-fou contre la fuite des splits ; B3 `--trips` = même demande pour toutes les graines, l'IC V1.8 ne mesure pas la variabilité de la demande.
- 2026-11-19 : 7 commits locaux poussés (origin/main = af90f01) ; décisions PM D1-D13 consignées dans `docs/decisions/DEC-log.md`.
- V1.0-V1.9 commitées. Lot de dépendances V1.0 approuvé par PM (DEPENDENCIES.md).
- V1.2 : réseau issu de l'extrait Geofabrik Île-de-France `.osm.pbf` (daté 2026-11-17, `osm/ile-de-france-latest.osm.pbf`, lu avec pyosmium 4.3.2, hashé dans `data/SOURCES.md`), pas de l'ancien `paris_highways.osm` (conservé dans SOURCES.md pour mémoire).

## En cours (agent, tâche, attendu le)
- (rien) : en attente de ta décision sur le diagnostic (voir « Décisions attendues »).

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
- **Diagnostic : 2e REFUSÉ du validator sur (d), remonté à toi (règle : au second refus).** a), b), c) signés avec réserves (chiffres reproduits). d) refusé deux fois : v1 (argument des 300 s faux, journée continue non diagnostiquée, volume non testé) ; v2 (D1 « à volume égal la concentration décide » non prouvé : le témoin aléatoire pèse 2 392 véh-h contre 3 672 pour les trajets Gravelle, un seul tirage ; D2 « un seul noyau 8464 » faux : deux noyaux distincts, Daumesnil 8464 et ensemble Gravelle). Rapports : `V1_diag_blocage_v1.md`, `_v1_v2.md`, `V1_diag_validation_v1.md`, `_v2.md`. Options : (1) je fais requalifier d) en hypothèse (mécanisme observé : deux couloirs saturés sous routage figé ; part concentration/volume non établie) et on passe à P1, qui est le vrai test ; (2) 3e passage avec un témoin apparié en véh-h et ≥ 3 tirages. Ma reco : option 1.
- Diagnostic : propositions P1-P7 (réaffectation sensible à la capacité avant calage ; export veh_time_s ; règle de non-blocage de carrefour ; stuck_time et plafond 0,733 à revoir par PM ; nombre de voies de l'avenue de Gravelle à vérifier). Rien n'est codé sans ton accord. Ma recommandation : P1 en premier, c'est la cause.
- Bloquants B1-B3 : je propose de les faire corriger (data-engineer B1/B2, sim-engineer B3) après validation du diagnostic ; B2 suppose que tu crées le fichier de splits (script à venir). ADR-005 §3 (projection RAM eqasim) non livré : amender l'ADR ou le faire livrer.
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
