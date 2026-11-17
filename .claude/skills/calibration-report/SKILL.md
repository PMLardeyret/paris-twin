---
name: calibration-report
description: "Génère le rapport de calage standard (results/calibration/report.md) à partir des sorties du moteur et des comptages : GEH par tranche, bandes TAG, confusion des états, enveloppes FHWA, vitesses, séparé calage / retenus. À charger pour toute tâche de calage ou de validation."
---

# Rapport de calage

Un seul format, régénéré par `uv run python -m pipeline.calib_report`, pour que PM, validator et le jury lisent toujours la même chose.

## Entrées
- `results/sim/<run_id>/edges_hourly.parquet` : (edge_id, hour, seed, flow, occupancy, speed)
- `data/processed/counts.parquet` : (iu_ac, date, hour, q, k, etat)
- `data/processed/sensor_edges.parquet` : iu_ac ↔ edge_id
- `data/splits.json` : jours et plis (jamais modifié ici)

## Calculs (pipeline/calib_report.py)
1. Agréger les graines (moyenne, IC 95 %).
2. Joindre simulé ↔ compté par (station, jour, heure). Heure-capteur = une station une heure.
3. GEH = √(2(M−C)²/(M+C)). Part d'heures-capteurs GEH < 5, par tranche : pointe matin 8-10, creux 10-16, pointe soir 17-20, nuit 20-7. **Toujours séparer stations/jours de calage et retenus.**
4. Somme horaire sur les arcs instrumentés : écart % et GEH de la somme.
5. Bandes TAG M3.1 : < 700 véh/h à ±100 ; 700-2 700 à ±15 % ; > 2 700 à ±400.
6. États de trafic (occupation) : fluide < 15 %, pré-saturé 15-30, saturé 30-50, bloqué > 50 → matrice de confusion 4 × 4, exactitude.
7. Enveloppes FHWA : σ par station et heure sur les jours de calage ; part des points retenus dans ±1 σ (cible 2/3) et ±1,96 σ (cible 95 %).
8. Vitesse moyenne 7-21 h vs 9,6 km/h ; creux du périphérique si inclus.

## Sortie `results/calibration/report.md`
- En-tête : run_id, commit, params, date, jours utilisés.
- **Tableau des critères du CLAUDE.md** avec colonne « cible / obtenu / verdict ».
- Tableaux par tranche horaire, calage vs retenus.
- 3 figures : GEH par station (carte), nuage débit-occupation simulé vs observé, profil horaire simulé vs observé.
- Section « Écarts et causes probables » (obligatoire si une cible est manquée).

## Règles
- Aucune cible n'est modifiée dans ce rapport ; une cible manquée est documentée, pas effacée.
- Le rapport est signé par `validator` avant toute utilisation dans le mémoire.
