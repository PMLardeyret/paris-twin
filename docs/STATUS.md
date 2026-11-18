# État du projet — 2026-11-17
Jalon courant : Phase 0 — installation du dépôt v4
Prochaine échéance : 2026-11-29 — Porte 1 (secteur choisi, appli de relevé testée, V1.0-V1.5 verts)
GO / NO-GO moteur Rust vs SUMO : **2026-12-22**

## Fait depuis le dernier point
- Nouveau dépôt (ADR-000) ; données et décisions de la phase 1 reprises
- 2026-11-17 : lot de dépendances V1.0 rédigé et vérifié (registres + sources lues) ; hypothesis refusé ; limites de vérification listées en tête du fichier
- Ajouts au brief consignés (ADR-005) : ordre V1.0→V1.9 inchangé sauf V1.4b juste après V1.3 ; V1.7 mesure aussi la RAM ; V1.8 ajoute le SQV

## En cours (agent, tâche, attendu le)
- V1.0 : squelette + lot installé par test-engineer (2026-11-18), tout vert en local ; **en pause** : audit à montrer à PM avant de commiter les verrous. Reste : relecture `validator` de l'installation, commits (verrous / CI+pre-commit séparés), CI à exécuter (nécessite un push, accord PM).
- `/v1` : NE PAS lancer, PM installe d'abord un mod de visualisation et préviendra

## Bloqué
- (rien)

## À faire par PM (100 % humain)
- [ ] Sauvegarder `data/raw/` hors du PC
- [ ] Créer le projet Claude et connecter le dépôt GitHub
- [ ] DVD : réponse ? sinon saisine CADA
- [ ] Louer le serveur 16 cœurs / 32 Go avant le 30 nov.
- [ ] Réserver les séjours terrain : 1-3, 8-10, 15-17 déc. (si relevé pas encore fait)
- [ ] Tester l'appli de relevé sur ton téléphone avant le 26 nov.
- [ ] Si tu as l'arrêté listant les axes préfectoraux : le déposer dans `data/raw/axes_prefectoraux/`

- [ ] Récupérer le PDF de Friedrich et al. (2019), TRR 2673(4), 722-732, DOI 10.1177/0361198119838849 (accès EDHEC) et le déposer dans `data/raw/` (ou relever formule, f, seuils, page)

## Décisions attendues de PM
- **V1.0 : 3e REFUSÉ du validator (arrêt demandé par PM)** : deux contradictions résiduelles dans `docs/DEPENDENCIES.md` (lignes 9 et 61 : état de Python 3.12/uv), plus réserve deck.gl non installé. Tout le reste vérifié conforme (verrous, audits, fraîcheur). Rien commité ni poussé ; en attente de PM.
- **V1.0 : 2e REFUSÉ du validator (documentaire seulement)** : `docs/DEPENDENCIES.md` mal encodé (cp1252 dans une section) → `ruff format --check` sort en code 2, la CI échouerait ; mentions contradictoires restantes (« rien n'est installé », « SHA à relever », pip-audit non consigné) ; libellé « avant le 11-03 » vs `exclude-newer` 11-04. Code, verrous, audits : conformes. Proposition : correction par test-engineer (un tour) + relecture ciblée du validator, puis commits/push/CI/V1.1. Attente de ton feu vert (règle : 2e refus = remontée).
- **V1.0 audit** (`docs/reports/V1.0_audit_v1.md`) : `pip-audit` 0 vulnérabilité ; `cargo audit` 0 vulnérabilité, **1 avertissement** RUSTSEC-2026-0543 (`chrono 0.4.45` « unmaintained », transitive d'arrow 60.1.0, confirmé par `cargo tree`). Pas une vulnérabilité mais ta règle dit « à montrer avant commit des verrous » : accepter l'avertissement (je le consigne en réserve) ou changer ? Commit des verrous en attente.
- V1.0 : crate `core` renommée `twin-core` (masquerait la std) ; `pytest` se lance depuis `pipeline/` ; `ci.yml` utilise gitleaks-action (licence possible si dépôt d'organisation).
- **Cette semaine** : secteur provisoire choisi sur la carte des candidats de la phase 1 → ADR-003 (la V1.4 confirme)
- **Valider le lot de dépendances (`docs/DEPENDENCIES.md`)** — prêt, 4 points à trancher en fin de fichier ; l'installation attend ton accord
- **ADR-004 décomposition du gain (rejeu sans adaptation, graines neuves) — proposé par le tuteur, à trancher par PM.** Rien n'est codé dessus avant l'ADR.
- ADR réservés : 003 = secteur, 004 = décomposition du gain, 006 = demande élastique et JO
- SQV (V1.8) : source primaire inaccessible (SAGE 403) ; formule, f et seuils NON vérifiés (une source secondaire donnerait une formule sans racine carrée, contradictoire avec la tienne). Sans PDF, V1.8 sort sans SQV. Rapport : `docs/reports/SQV_source_v1.md`

## Risques actifs
- Timing des feux non public : relevé terrain avant les vacances (19 déc.)
- Quota hebdomadaire : la V1 consomme beaucoup ; surveiller `/usage`
