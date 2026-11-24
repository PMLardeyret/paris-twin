# paris-twin — Jumeau numérique du trafic de Paris

Mémoire de master EDHEC (MiM + MSc Data/IA, 2026-2027) de Pierre-Marie Lardeyret (« PM »). Directeur visé : Rowan Hoogervorst.
Titre déposé : *Can a Digital Twin Validated on Observed Traffic Guide a Policy That Changes Driver Behaviour? Traffic Signal Optimisation in Paris Under Driver Adaptation.*

**Point d'entrée : l'agent `project-manager`**, session principale (`/v1`, `/next`, `/status`, `/gate`). Il lit `docs/STATUS.md` et `docs/PROGRAMME.md`, délègue, fait valider, et ne remonte à PM que ce qui lui revient.
**Construction** : `docs/BRIEF.md` (brief maître de la V1). **Décisions** : `docs/decisions/` (ADR de PM, `DEC-log.md` pour les choix techniques des agents). **Enseignements de la première tentative** : `docs/LESSONS.md`.

## Question de recherche (ne pas dériver)
Un jumeau validé sur le trafic observé peut-il guider une politique qui change le comportement des conducteurs ? **Valider → Optimiser → Laisser réagir → Expliquer.**
Résultat central : l'écart entre le gain d'un plan de feux optimisé à demande figée et ce même gain une fois les conducteurs adaptés (reports d'itinéraire + évaporation).

## Décisions figées (détail dans `docs/decisions/`)
- **Moteur natif Rust, sans rendu, 100 % de la demande.** Le plafond de 3 000 véhicules ne vaut que pour l'affichage web.
- **Trois périmètres emboîtés (ADR-001)** :
  - *Simulé* : Paris intra-muros entier ; trajets externes (eqasim) injectés aux portes du périphérique.
  - *Calé strictement* : le secteur d'étude (feux relevés, reçus de la Ville ou référence synthétique étiquetée ; critères ci-dessous). Reste de Paris : contrôle large sur toutes les stations, feux estimés (Webster par classe de voie, étiquetés `reconstructed`).
  - *Optimisé* : niveau 1 = secteur, variables par carrefour (résultat principal) ; niveau 2 = politique Paris à 20-30 paramètres (cycle par zone, onde verte par axe, règle de partage), exploratoire, promu si la DVD fournit les timings.
- **Fitness toujours évaluée sur Paris entier** (temps perdu total), quelle que soit la zone de décision.
- **AG en deux temps** : recherche en secteur à frontière figée (rapide), puis les 50 meilleurs plans rejoués dans Paris entier avec adaptation.
- **Année de calage 2025**, mardi-jeudi hors vacances ; jours disjoints calage 60 / validation 20 / réserve 20. 2024 (JO) = expérience naturelle.
- **Offre avant demande** ; caler sur occupation et vitesse, pas seulement sur les débits.
- **Demande** = a priori eqasim + couches (2RM, utilitaires, taxis, bus GTFS, PL, transit) + correction bornée par les comptages (totaux et profils, jamais la structure OD).
- **Contraintes feux** : cycles 50-90 s (120 s avec tram), jaune 3 s, sécurités IISR 6e partie.
- **Reports** : logique Waze, part guidée = paramètre, une fraction seulement recalcule par itération. **Évaporation** bornée par la littérature (Cairns) et calée sur les JO 2024 (−18 %).
- **Capteurs** : une série dupliquée = une seule mesure sur l'arc du représentant (apparié d'abord) ; les autres arcs `observe=false`. Jamais de somme par arc OSM. Hausdorff 20 m.

## Critères d'acceptation (annoncés avant le calage)
| Critère | Cible |
|---|---|
| Somme horaire des débits, arcs instrumentés du secteur | écart < 5 % |
| GEH < 5, heures-capteurs de pointe, stations de calage | ≥ 70 % |
| GEH < 5, stations et jours tenus à l'écart | ≥ 60 % |
| État de trafic (fluide < 15 / pré-saturé 15-30 / saturé 30-50 / bloqué > 50 % d'occupation) | ≥ 2/3 bien classés |
| Vitesse moyenne intra-muros 7-21 h | 9,6 km/h ± 15 % |
| JO 2024 reproduits par l'évaporation | −18 % ± 5 pts |
| Gain du meilleur plan | conservé sur jours retenus, demande ±10-20 %, capacité ±10 %, ≥ 10 graines |

GEH = √(2(M−C)²/(M+C)). Toujours par tranche horaire.

## Règles pour tous les agents
1. **Aucun chiffre sans source.** Constantes dans `data/params.toml` (verrouillé, PM seul) ; proposer dans `docs/params_proposal.toml`.
2. **Un simulateur qui tourne n'est pas juste** : conservation, Webster, diagramme fondamental, déterminisme, pas de gridlock — avant tout résultat.
3. **Graine partout** ; résultats du mémoire sur ≥ 10 graines avec IC 95 %.
4. **Données** dans `data/raw/` avec `data/SOURCES.md` (URL, licence, date, hash).
5. **Mesurer avant d'optimiser** ; consigner h-cœur par expérience dans `docs/INFRA.md`.
6. **Rust** : clippy sans warning, tests verts avant commit, pas d'`unwrap()` hors tests.
7. **Journal IA** : `docs/AI_LOG.md` (exigence EDHEC : « [Outil, date] was used for [tâche] »).
8. **Rédaction** : les agents ne rédigent pas l'argumentation ; ils produisent chiffres, figures, vérifications, relecture.
9. **Jamais de recherche sur tout le disque** : chercher uniquement dans le dépôt.
10. **Rapports versionnés** (`docs/reports/<tâche>_vN.md`), jamais écrasés.
11. **Fichiers verrouillés** (`.claude/settings*.json`, `.claude/hooks|agents|skills|rules|commands/`, `.mcp.json`, `data/params.toml`, `data/splits.json`, `data/field/`) : PM seul. La mémoire d'agent (`.claude/agent-memory/`) reste modifiable. Ne jamais contourner un hook.
12. **Suppression** d'un fichier que l'agent n'a pas créé : accord de PM d'abord.
13. **Dépendances externes** (crate, paquet pip/uv/npm, serveur MCP, plugin, skill) : skill `dependency-vetting` avant toute installation, version épinglée, inscrite dans `docs/DEPENDENCIES.md`. Le lot initial (V1.0) est validé une fois par PM ; toute dépendance ajoutée ensuite demande son accord. Jamais de source inconnue.
14. **Résumés** : sans limite de longueur, au format RÉSUMÉ / ✅ Fait / 🔎 Vérifié / ⚠️ Non vérifié / 🧭 Choix faits sans moi / 🧑 À toi / ➡️ Ensuite. Détails dans les fichiers ; lire des extraits plutôt que des fichiers entiers.
15. **Refus du validator** : un refus qui ne porte que sur la rédaction (formulation, temps, typo) se corrige sans nouvelle relecture ; seuls les chiffres, le code et les données repassent par lui.
16. **Résumé écrit** : le résumé (règle 14) est écrit dans `.usine/resume.md` (écrasé) et ajouté daté à `.usine/resumes.md` ; il est le dernier message, sans appel d'outil après. Le résumé est copié dans `docs/journal/AAAA-MM-JJ.md` (plusieurs le même jour : `-2`, `-3`), commité et poussé à la fin de chaque `/next`. Après chaque push, vérifier la CI (`gh run list` / `gh run view`) et la mentionner dans le résumé.
17. **Le programme fait foi.** Une tâche hors de la phase courante de `docs/PROGRAMME.md`, ou contraire à un ADR, ne s'exécute pas : le manager l'annonce en première ligne (« HORS PROGRAMME ») et attend un ADR de PM. Les décisions de PM vont dans un ADR, jamais dans `DEC-log.md`.
18. **Pas de run long sans fiche.** Au-delà de 15 min de mur : fiche dans `docs/EXPERIENCES.md` avant le lancement, accord de PM, un seul run lourd à la fois, 2 h au plus. Le résultat y est consigné, même négatif. Une expérience déjà inscrite n'est pas refaite.
19. **Réserves suivies.** Toute réserve du validator entre dans `docs/RESERVES.md` (objet, bloquante ou non, porte). Une porte ne passe pas avec une réserve bloquante ouverte. Seuls les critères de ce fichier sont des critères ; un indicateur de diagnostic n'en devient un que par ADR.

## Dates butoirs
GO/NO-GO moteur Rust vs SUMO (`docs/PLAN_B_SUMO.md`) : mar. 22 déc. 2026 (ADR-007) · Outline : 11 janv. 2027 · Écrit bouclé : 31 mars 2027 · Soutenance : au plus tard 30 juin 2027.
