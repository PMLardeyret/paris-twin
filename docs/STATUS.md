# État du projet — 2026-11-17
Jalon courant : Phase 0 — installation du dépôt v4
Prochaine échéance : 2026-11-29 — Porte 1 (secteur choisi, appli de relevé testée, V1.0-V1.5 verts)
GO / NO-GO moteur Rust vs SUMO : **2026-12-22**

## Fait depuis le dernier point
- Nouveau dépôt (ADR-000) ; données et décisions de la phase 1 reprises
- 2026-11-17 : lot de dépendances V1.0 rédigé et vérifié (registres + sources lues) ; hypothesis refusé ; limites de vérification listées en tête du fichier
- Ajouts au brief consignés (ADR-005) : ordre V1.0→V1.9 inchangé sauf V1.4b juste après V1.3 ; V1.7 mesure aussi la RAM ; V1.8 ajoute le SQV

## En cours (agent, tâche, attendu le)
- V1.0 terminé (commits b76719b, d93c6dc, d2f5434, CI verte). V1.1 en cours : data-engineer.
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
- V1.0 : crate `core` renommée `twin-core` (masquerait la std) ; `pytest` se lance depuis `pipeline/` ; `ci.yml` utilise gitleaks-action (licence possible si dépôt d'organisation).
- **Cette semaine** : secteur provisoire choisi sur la carte des candidats de la phase 1 → ADR-003 (la V1.4 confirme)
- **Valider le lot de dépendances (`docs/DEPENDENCIES.md`)** — prêt, 4 points à trancher en fin de fichier ; l'installation attend ton accord
- **ADR-004 décomposition du gain (rejeu sans adaptation, graines neuves) — proposé par le tuteur, à trancher par PM.** Rien n'est codé dessus avant l'ADR.
- ADR réservés : 003 = secteur, 004 = décomposition du gain, 006 = demande élastique et JO
- SQV (V1.8) : source primaire inaccessible (SAGE 403) ; formule, f et seuils NON vérifiés (une source secondaire donnerait une formule sans racine carrée, contradictoire avec la tienne). Sans PDF, V1.8 sort sans SQV. Rapport : `docs/reports/SQV_source_v1.md`

## Risques actifs
- Timing des feux non public : relevé terrain avant les vacances (19 déc.)
- Quota hebdomadaire : la V1 consomme beaucoup ; surveiller `/usage`

## Mise à jour 2026-11-18 (V1.3)
- V1.1 commité (ce97c17), V1.2 commité (b3c859d), non poussés. V1.3 : REFUSÉ 2× par validator (tests corrigés, mutants tués ; reste : décomposition 843→859→908→961 fausse comme contrefactuel, rejeu complet = 843→876→921→961 ; corriger V1.3_matching_v1.md l.20-23 et DEC-log ; citer 1.6_checklist pour le seuil ≥ 15 arcs ; versionner le calcul 687/961). En attente de PM avant 3e passage.
- À faire par PM : trancher la règle arête unique/marge 30 m ; remplir fiche V1.3 ; trier les 39 portes.

## Mise à jour 2026-11-18 (V1.5/V1.6)
- Faits : V1.1 à V1.4b poussés ; V1.2 v2 (ad65d6e), V1.6 (b8d60b1) et V1.5 commités en local.
- À faire par PM : secteur (ADR-003) ; fiche V1.3 (R3) ; tri des 39 portes ; 5 carrefours à feux hors composante ; sources des 4 s/phase, 7,5 m et 1 800 véh/h (docs/reports/sources_feux_v1.md) avant le fichier verrouillé des constantes ; Natterer 2024/2025 ; accord de push.
- En cours : V1.7 (performance), puis V1.8, V1.9.

## Mise à jour 2026-11-18 (fin V1)
- V1.0 à V1.9 terminées et commitées en local (V1.1-V1.4 poussées). Rapport : `docs/reports/V1_FINAL_v1.md`. Aucune cible atteinte ; blocage partiel du moteur sous la demande provisoire = prochain chantier (sim-engineer).
- À faire par PM : accord de push ; secteur (ADR-003) ; ADR-004/006 ; fiche V1.3 ; 39 portes ; 5 carrefours hors composante ; sources des constantes ; PDF SQV ; tester `web/` en navigateur ; rattrapage de consignes.
