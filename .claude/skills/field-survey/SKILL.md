---
name: field-survey
description: "Protocole de relevé terrain des feux parisiens (cycle, verts, décalages, débit de saturation) et traitement des CSV de l'appli de relevé. À charger avant de préparer un séjour de relevé ou d'importer data/field/."
---

# Relevé terrain des feux

Le timing des feux parisiens n'est pas public. PM le relève lui-même sur le quartier d'étude ; ce skill fixe le protocole et le format, pour que les données soient directement exploitables par le moteur et le calage.

## Avant le séjour (CC prépare, PM part avec)
1. Liste des carrefours du quartier (`data/intersections.parquet`) triée en **parcours à pied** de proche en proche, avec pour chacun : identifiant, nom des voies, nombre d'approches, présence tram/bus/vélo (champ `LIB_REGIME` de l'inventaire).
2. Feuille de route par demi-journée : 4 à 6 carrefours, une période (pointe matin 8-10 h, creux 11-16 h, pointe soir 17-20 h). Chaque carrefour doit être relevé **aux trois périodes** (plans différents).
3. Appli `tools/survey-app/` installée sur le téléphone, horloge synchronisée (NTP), test fait.

## Sur place (PM)
- Par carrefour et par période : noter chaque **début de vert, de jaune et de rouge** de chaque ligne de feux, sur **≥ 5 cycles** (10 si le cycle varie : micro-régulation SURF).
- **Décalages** : enchaîner les carrefours voisins sans rallumer l'appli ; l'horloge commune donne le décalage modulo le cycle.
- **Débit de saturation** (5 à 8 approches représentatives, pointe) : compter les véhicules qui franchissent la ligne pendant le vert, uniquement les cycles avec ≥ 8 véhicules en file ; noter l'instant de passage du 4e et du dernier véhicule.
- Pas de vidéo de la voie publique (CNIL). Si vidéo indispensable pour la saturation : plan large en hauteur, aucune plaque lisible, rushes supprimés après extraction, note au DPO EDHEC.
- Noter tout événement : bus prioritaire, intervention manuelle, travaux.

## Format CSV (une ligne par événement)
```
intersection_id,approach,signal_head,event,timestamp_utc,period,cycle_index,note
```
`event` ∈ {green,amber,red,veh_pass}. `timestamp_utc` ISO 8601 à la milliseconde.

## Après le séjour (CC, agent calibration-scientist)
1. `pipeline/field_import.py` : contrôle de cohérence (séquence vert→jaune→rouge, jaune = 3 s ± 0,5), calcul par carrefour × période : cycle (médiane, P10-P90), vert par approche, décalage vs carrefour voisin, débit de saturation = 3600 / headway moyen à partir du 4e véhicule.
2. Sortie `data/signals_measured.toml` + `results/field/summary.md` (nombre de cycles, dispersion, anomalies).
3. Les carrefours non relevés restent en Webster, étiquetés `reconstructed = true`.

## Effort
~20 demi-journées pour 25 carrefours × 3 périodes + saturation. Grouper en 2-3 séjours à Paris, mardi-jeudi hors vacances, aux dates fixées dans `docs/STATUS.md`.
