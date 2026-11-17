# Programme v4 — 17 nov. 2026 → 30 juin 2027

**PM** = toi (100 % humain). **CC** = Claude Code (le manager délègue). Charge PM estimée, franchement : **~140 h**, dont ~55 h de terrain (trajets Lille-Paris compris) et ~52 h d'outline et de rédaction. Chaque phase a une porte signée par `validator`.

## Phase 0 · 17-22 nov. — Installation et lancement
| # | Tâche | Qui | Durée PM |
|---|---|---|---|
| 0.1 | Archiver l'ancien dépôt, créer le nouveau, recopier les données (LISEZ-MOI_v4.md) | PM | 1 h |
| 0.2 | Sauvegarder `data/raw/` hors du PC (disque externe ou NAS) | PM | 15 min |
| 0.3 | Créer le projet Claude, connecter le dépôt GitHub | PM | 15 min |
| 0.4 | `/v1` : lancement de la construction autonome | PM lance, CC exécute | 5 min |
| 0.5 | DVD : réponse reçue ? Sinon saisine de la CADA (un mois après l'accusé de réception) | PM | 30 min |
| 0.6 | Louer le serveur 16 cœurs / 32 Go (eqasim, AG), noter l'accès dans `docs/INFRA.md` | PM | 30 min |

## Phase 1 · 17-29 nov. — V1 de bout en bout (`docs/BRIEF.md`)
CC exécute V1.0 → V1.9. PM pendant ce temps :
| # | Tâche | Quand | Durée PM |
|---|---|---|---|
| 1.b | **Choisir le secteur provisoire** sur la carte des candidats de la phase 1 (`docs/reports/archive-v1/`) → ADR-003 provisoire ; V1.4 le confirme ou l'infirme | **cette semaine (avant le 22 nov.)** | 1 h |
| 1.c | Réserver les séjours terrain (trajets, logement) | dès 1.b | 1 h |
| 1.a | Vérifier la fiche d'appariement (10 tirés au hasard + ambigus) | après V1.3 | 45 min |
| 1.e | Valider le lot de dépendances V1.0 (`docs/DEPENDENCIES.md`) | après V1.0 | 20 min |
| 1.f | Tester l'appli de relevé sur ton téléphone | avant le 26 nov. | 30 min |
| 1.d | Lire le rapport final V1, répondre aux décisions | fin de phase | 1 h |

**Porte 1 (29 nov.)** : secteur choisi, appli de relevé testée, V1.0-V1.5 faits avec 5 tests de vérité verts. Estimation franche : la V1 complète (V1.6-V1.9) arrive plutôt vers le 4-6 déc., en parallèle du terrain : ce n'est pas bloquant.

## Phase 2 · 30 nov.-22 déc. — Terrain, demande, offre
| # | Tâche | Qui | Agent |
|---|---|---|---|
| 2.1 | **Relevé terrain** sur le secteur : 3 séjours mardi-jeudi (1-3, 8-10, 15-17 déc.), ~18 demi-journées, skill `field-survey` (sauter si déjà fait en oct.-nov.) | PM | — |
| 2.3 | eqasim ≥ 1.6.0 sur le serveur, découpe Paris intra-muros, trajets aux portes | CC | data-engineer |
| 2.4 | Couches de demande (2RM, utilitaires, taxis, bus GTFS, PL) | CC | data-engineer |
| 2.5 | Splits figés (calage 60 / validation 20 / réserve 20 ; 10 plis de stations) | CC → PM verrouille | calibration-scientist |
| 2.6 | Calage de l'offre avec les relevés (débit de saturation, capacités, occupation critique) → `params_proposal.toml` | CC → PM valide | calibration-scientist |
| 2.7 | Routage itératif type Waze, mode frontière figée | CC | sim-engineer |

**GO / NO-GO (mar. 22 déc., PM, 1 h)** : calage rapide du **secteur à frontière figée, flux de bordure observés** (ADR-001), avec les relevés des 1-3 et 8-10 déc. — on juge le moteur, pas la demande. GO si somme horaire < 10 % et ≥ 55 % d'heures-capteurs de pointe en GEH < 5. Sinon bascule SUMO (`docs/PLAN_B_SUMO.md`).

## Phase 3 · 23 déc.-10 janv. — Calage complet et outline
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
`/v1` puis `/next` chaque jour de travail ; lire le compte rendu ; `/clear`. Le lundi : `/status` + `/usage`. Décisions : projet Claude (Sync now) → ADR → prompt `[P-…]`.
