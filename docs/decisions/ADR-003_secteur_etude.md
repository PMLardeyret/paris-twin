# ADR-003 — Secteur d'étude : Magenta / faubourg Saint-Martin

- **Statut** : PROPOSÉ, à signer par PM (échéance 29 nov. 2026). Choix de PM du 22 nov. 2026 (DEC-log N5) ; rédigé par le project-manager.
- **Contexte** : ADR-001 prévoit un secteur calé strictement et optimisé au niveau 1. Les candidats viennent de `docs/reports/M2_secteurs_v3_v1.md` (capteurs `sensor_edges_v2`, réseau `network_paris_v12c_v3`, voies BD TOPO plafonnées à OSM+1). Le relevé terrain est abandonné : les feux du secteur sont reconstruits (Webster, étiquetés `reconstructed`), sauf réponse de la DVD.

## Décision
Secteur d'étude = fenêtre de 1,5 km à l'origine Lambert-93 (652 500 ; 6 862 750), autour du boulevard de Magenta, de l'avenue Parmentier et de la rue du Faubourg Saint-Martin.

| Candidat v3 | Stations | Carrefours | Voies par défaut | Score |
|---|---|---|---|---|
| **1. Magenta / Faubourg Saint-Martin (retenu)** | 44 | 75 | 0,6 % | 41,42 |
| 2. Concorde / Opéra | 34 | 74 | 2,0 % | 31,53 |
| 3. fenêtre (652 750 ; 6 860 250), Rapée / Ledru-Rollin | 34 | 68 | 2,2 % | 30,33 |

- Critère de **30 stations de calage** inchangé. D'après STATUS (M2), seule Magenta le remplit ; à reconfirmer sur les stations de calage après splits avant signature.
- Ce choix **remplace la zone 1 provisoire** (Rapée / Austerlitz / Bercy) de V1.4, sortie du classement v3.
- Le score v3 ne départage presque plus que par le nombre de stations et la part de carrefours `loin` (voies par défaut quasi nulles, 0,6-2,2 %).

## Conséquences
- Le secteur de calage et d'optimisation niveau 1 se déplace vers le nord-est (10e) ; il n'inclut plus Bercy / Charenton, zone du blocage du moteur (anneau de 42 arêtes). Le test SUMO (N4) porte, lui, sur l'Est puis Paris.
- Feux du secteur : Webster reconstruit, hypothèse de travail jusqu'à réponse de la DVD ; résultat dépendant de cette hypothèse.
- Frontière figée de la recherche en secteur : à définir sur ce secteur (portes de bordure) avant l'étape d'optimisation.
- `web_export` lit encore V1.4 : à basculer vers `secteurs_candidats_v3` après signature.
- Réserve : fenêtre unique à 44 stations, marge faible au-dessus du critère de 30 si des stations sont retirées par les doublons K3 ou les plis tenus à l'écart.

## Signature
PM : ______  Date : ______
