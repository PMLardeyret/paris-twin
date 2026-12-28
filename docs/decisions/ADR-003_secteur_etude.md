# ADR-003 — Secteur d'étude : Magenta / faubourg Saint-Martin

- **Statut** : SIGNÉ par PM le 24 nov. 2026 (signature de PM au bas du fichier ; version corrigée selon ADR-007). Choix de PM du 22 nov. 2026 (DEC-log N5) ; rédigé par le project-manager.
- **Contexte** : ADR-001 prévoit un secteur calé strictement et optimisé au niveau 1. Les candidats viennent de `docs/reports/M2_secteurs_v3_v1.md` (capteurs `sensor_edges_v2`, réseau `network_paris_v12c_v3`, voies BD TOPO plafonnées à OSM+1). Fiche secteur : `docs/reports/ADR003_fiche_secteur_v1.md`.

## Décision
Secteur d'étude = fenêtre de 1,5 km à l'origine Lambert-93 (652 500 ; 6 862 750), autour du boulevard de Magenta, de l'avenue Parmentier et de la rue du Faubourg Saint-Martin.

| Candidat v3 | Stations avec débit | Carrefours à feux | Voies par défaut | Score |
|---|---|---|---|---|
| **1. Magenta / Faubourg Saint-Martin (retenu)** | 44 | 75 | 0,6 % | 41,42 |
| 2. Concorde / Opéra | 34 | 74 | 2,0 % | 31,53 |
| 3. fenêtre (652 750 ; 6 860 250), Rapée / Ledru-Rollin | 34 | 68 | 2,2 % | 30,33 |

- **Critère de choix** : celui du BRIEF (V1.4) et de la ROADMAP (0e) : au moins **30 stations avec débit et 20 carrefours à feux**. Magenta : 44 et 75. Les trois candidats le remplissent. *(Correction : la version précédente parlait de « 30 stations de calage » ; ce n'est pas un critère de choix — ADR-007 décision 3.)*
- Le **nombre de stations de calage** ne sert pas à choisir le secteur : il règle le plan de validation (ADR-007 décision 5, fiche secteur).
- Ce choix **remplace la zone 1 provisoire** (Rapée / Austerlitz / Bercy) de V1.4, sortie du classement v3.
- Le score v3 ne départage presque plus que par le nombre de stations et la part de carrefours `loin`.

## Conséquences
- Le secteur de calage et d'optimisation niveau 1 se déplace vers le nord-est (10e) ; il n'inclut plus Bercy / Charenton, zone du blocage du moteur (anneau de 42 arêtes).
- **Feux du secteur (ADR-007 décision 4, ~~option B~~ option A depuis l'amendement signé le 9 déc. 2026)** : référence synthétique étiquetée (cycles publiés, verts de Webster bornés par les débits observés, onde verte sur l'axe majeur) ~~**plus un relevé d'une journée** sur l'axe majeur (15 à 20 carrefours)~~ *(barré le 28 déc. 2026)*. Demande à la Ville datée dans `CONTACTS.md` ; des plans reçus remplacent la référence. Résultats en gains relatifs, pour trois plans de référence plausibles au moins.
- **Plan B (ADR-007 décision 6)** : si NO-GO le 22 déc. 2026, SUMO sur ce secteur et sa couronne de 1 km (`PLAN_B_SUMO.md`) ; pas SUMO sur Paris entier (N4b en pause). *(Remplacé le 28 déc. 2026 par ADR-009 point 1 : GO / NO-GO le 19 janv. 2027, sans bascule SUMO.)*
- Frontière figée de la recherche en secteur : flux de bordure observés (tâche 2.2) ; arêtes de bordure détaillées dans la fiche secteur.
- `web_export` lit encore V1.4 : à basculer vers `secteurs_candidats_v3` après signature.
- Réserve : fenêtre unique ; marge au-dessus du critère de 30 stations à lire dans la fiche secteur après doublons K3 et plis tenus à l'écart.

## Signature
PM : PM Date : 24/11/2026
