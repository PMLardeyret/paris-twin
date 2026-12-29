# Programme v4 — 17 nov. 2026 → 30 juin 2027
> Phases 1-2 révisées le 24 nov. 2026 par ADR-007 (secteur d'abord, feux option B, GO / NO-GO mar. 22 déc.).

**PM** = toi (100 % humain). **CC** = Claude Code (le manager délègue). Charge PM estimée, franchement : **~140 h**, dont ~55 h de terrain (trajets Lille-Paris compris) et ~52 h d'outline et de rédaction. Chaque phase a une porte signée par `validator`.

## Phase 0 · 17-22 nov. — Installation et lancement
| # | Tâche | Qui | Durée PM |
|---|---|---|---|
| 0.1 | Archiver l'ancien dépôt, créer le nouveau, recopier les données (LISEZ-MOI_v4.md) | PM | 1 h |
| 0.2 | Sauvegarder `data/raw/` hors du PC (disque externe ou NAS) | PM | 15 min |
| 0.3 | Créer le projet Claude, connecter le dépôt GitHub | PM | 15 min |
| 0.4 | `/v1` : lancement de la construction autonome | PM lance, CC exécute | 5 min |
| 0.5 | DVD : réponse reçue ? Sinon saisine de la CADA (un mois après l'accusé de réception) | PM | 30 min |
| 0.6 | ~~Louer le serveur~~ : décision reportée au GO / NO-GO (ADR-007 décision 9) | PM | — |

## Phase 1 · 17-29 nov. — V1 de bout en bout (`docs/BRIEF.md`)
CC exécute V1.0 → V1.9. PM pendant ce temps :
| # | Tâche | Quand | Durée PM |
|---|---|---|---|
| 1.b | **Choisir le secteur provisoire** sur la carte des candidats de la phase 1 (`docs/reports/archive-v1/`) → ADR-003 provisoire ; V1.4 le confirme ou l'infirme | **cette semaine (avant le 22 nov.)** | 1 h |
| 1.c | ~~Séjours terrain~~ retiré (ADR-007) ; ~~journée de relevé~~ retirée (option A, 26 nov.) | — | — |
| 1.a | Vérifier la fiche d'appariement (10 tirés au hasard + ambigus) | après V1.3 | 45 min |
| 1.e | Valider le lot de dépendances V1.0 (`docs/DEPENDENCIES.md`) | après V1.0 | 20 min |
| 1.f | ~~Tester l'appli de relevé V1.4b~~ retirée (option A, 26 nov.) | — | — |
| 1.d | Lire le rapport final V1, répondre aux décisions | fin de phase | 1 h |

**Porte 1 (dim. 29 nov.)** : secteur signé (ADR-003), tests de vérité verts, `/gate` (sans appli testée, option A). V1.0-V1.9 sont faites (18 nov.).

## Phase 2 · 30 nov. 2026-19 janv. 2027 — Secteur : feux, bordure, offre (réécrite par ADR-007, redatée par ADR-009 le 28 déc.)
| # | Tâche | Qui | Agent | Fini quand |
|---|---|---|---|---|
| 2.1 | Feux du secteur : référence synthétique (ROADMAP 1f), méthode testée sur les Grands Boulevards (Cerema 2014, annexe 3). **Option A retenue (26 nov., amendement ADR-007), sans relevé terrain** : entrée = `docs/reports/FEUX_reference_tuteur_v1.md` (sources et recette), à lancer après la Porte 1 ; constantes proposées dans `docs/params_proposal.toml` ; les 4 entrées principales sans capteur viennent de l'a priori (tâche 2.3), étiquetées (ADR-008 décision 5 retirée) | CC | sim-engineer | plans chargés et étiquetés « référence synthétique », écart mesuré sur l'axe publié |
| 2.2 | Mode secteur à flux de bordure observés (part de `--sector-edges`, V1.7) ; entrées mises à l'échelle par arête de bordure et par heure sur les comptages, correction bornée | CC | sim-engineer | conservation et déterminisme verts sur le secteur |
| 2.3 | Demande a priori : population synthétique publiée (Hörl et Balac, 2021), licence et contenu vérifiés d'abord (skill `data-archive`) ; sinon eqasim à 10 % (G6, étapes E0 à E3) | CC | data-engineer | profil horaire et parts interne / échange / transit comparés à V1.7 |
| 2.5 | Validation du secteur (ADR-007 décision 5) | CC, PM verrouille | calibration-scientist | fiche signée |
| 2.6 | Calage de l'offre : débit de saturation réglé sur les maxima des nuages débit-occupation (ROADMAP 1d) → `params_proposal.toml` | CC, PM valide | calibration-scientist | proposition sourcée |
| 2.7 | Routage itératif en mode secteur (`--assign` refuse aujourd'hui `--sector-edges`) | CC | sim-engineer | convergence mesurée |
| 2.8 | Calage rapide du secteur et rapport (skill `calibration-report`) | CC | calibration-scientist, puis validator | chiffres du GO / NO-GO |
| 2.9 | ~~Plan B prêt : étapes 1 et 2 de `PLAN_B_SUMO.md`~~ retirée (ADR-009, 28 déc.) | — | — | — |

Reportée après le GO / NO-GO : 2.4 (couches 2RM, utilitaires, taxis, bus, PL) — sauf si la décomposition du déficit la désigne comme cause dominante (ADR-010, 28 déc.). Dans tous les cas : demande à la Ville envoyée et datée dans `CONTACTS.md` ; des plans reçus remplacent la référence ; résultats en gains relatifs, pour trois plans de référence plausibles au moins.

**Paris entier : tâche de fond** (ADR-007 décision 8), une expérience à la fois, fiche d'abord (`docs/EXPERIENCES.md`) : EXP-1 pré-équilibre statique des itinéraires ; EXP-2 demande a priori (2.3) comparée à V1.7 ; EXP-3 sensibilité à la règle du véhicule coincé (ADR de PM requis). Exigé seulement pour 4.2.

**En pause jusqu'au GO / NO-GO** : sous-réseau Est, SUMO sur Paris (N4b), suites de N2 et N3, campagne P1. Calcul sur le portable : veille désactivée sur secteur, un run lourd à la fois, 2 h de mur au plus (règle 18).

**GO / NO-GO (mar. 19 janv. 2027, dernière date, ADR-009 ; PM, 1 h)** : calage rapide du **secteur à frontière figée, flux de bordure observés** (ADR-001), avec les feux de la tâche 2.1 — on juge le moteur, pas la demande. GO si écart de somme horaire < 10 % (heure par heure) et ≥ 55 % d'heures-capteurs de pointe en GEH < 5 (station, heure, jour), sur les jours de calage seuls, 27 séries (ADR-010 p.16). NO-GO : pas de changement de moteur ; périmètre réduit au secteur à flux de bordure figés. Location d'un serveur décidée à ce moment, sur le coût mesuré dans `INFRA.md`.

## Phase 3 · ~~23 déc.-10 janv.~~ — Calage complet et outline
> ADR-009 (28 déc.) : le calage (3.1 à 3.3) passe après le GO / NO-GO du 19 janv. ; l'outline reste dû le 11 janv. La Porte 3 sera redatée.
| # | Tâche | Qui | Agent |
|---|---|---|---|
| 3.1 | Correction OD bornée + SPSA (≤ 12 paramètres) ; contrôle large hors secteur | CC | calibration-scientist |
| 3.2 | Rapport de calage + validation hors échantillon (skill `calibration-report`) | CC | validator |
| 3.3 | JO 2024 : évaporation calée (−18 % ± 5 pts) | CC | calibration-scientist |
| 3.4 | Bibliographie ≥ 25 références vérifiées (dont arXiv 2611.12379, EvolveSignal, Laudan et al.) | CC | literature-researcher |
| 3.5 | **Écrire l'outline** (5-10 p.) | PM | 12 h |
| 3.6 | Relecture outline (structure, anglais) | CC | thesis-editor |
| 3.7 | Rendre l'outline au directeur (**11 janv.**) | PM | — |

**Porte 3** : critères de `CLAUDE.md` atteints ou écarts expliqués, signés par validator.

## Phase 4 · 11 janv.-28 févr. — Optimiser, laisser réagir, robustesse
| # | Tâche | Qui | Agent |
|---|---|---|---|
| 4.1 | AG niveau 1 (secteur, frontière figée), multi-optima, références Webster / recuit / aléatoire | CC | optimizer |
| 4.2 | Top 50 rejoués en Paris entier avec reports + évaporation → **écart gain figé / gain adapté** | CC | optimizer + calibration-scientist |
| 4.3 | Robustesse (demande ±10/20 %, capacité ±10 %, ≥ 10 graines, jours retenus) | CC | validator |
| 4.4 | Niveau 2 Paris (20-30 paramètres) — exploratoire, si le temps le permet | CC | optimizer |
| 4.5 | Valorisation (temps, CO₂) | CC | calibration-scientist |
| 4.6 | 3-5 entretiens (PC Lutèce, Cerema, JUNN, bureau d'études) | PM (CC prépare les guides) | thesis-editor |
| 4.7 | Démo web : comparaison avant / après sur le secteur | CC | sim-engineer |

**Porte 4** : réponse chiffrée à la question de recherche, signée validator.

## Phase 5 · mars — Rédaction (PM ~40 h) ; figures reproductibles, vérification des citations, relecture, relecture adversariale (CC)
## Phase 6 · avril-juin — Oral : 30 questions de jury (validator), slides (thesis-editor), répétitions (PM)

## Ordre de coupe si retard > 2 semaines
Niveau 2 Paris → Hambourg → ZTL → entretiens au-delà de 3. Jamais : tests de vérité, validation hors échantillon, rejeu avec adaptation.

## Rituel
`/v1` puis `/next` chaque jour de travail ; lire le compte rendu ; `/clear`. Le lundi : `/status` + `/usage`. Décisions : projet Claude (Sync now) → ADR → prompt `[P-…]` (sert seulement à appliquer un ADR). Trois décisions au plus par compte rendu.
