# Appli de relevé terrain des feux

Une page hors ligne : `index.html`. Aucune dépendance, aucun réseau.

## Installation
1. Copier `index.html` sur le téléphone et l'ouvrir dans Chrome/Safari.
2. Synchroniser l'horloge du téléphone (heure automatique, NTP) avant chaque séjour.
3. Thème sombre natif ; garder l'écran allumé ; mode avion possible.

## Relevé
1. Saisir l'id du carrefour (`data/intersections.parquet`), l'approche et la période.
2. Un bloc par tête de feu (`+ tête de feu` pour en ajouter). Appuyer VERT / JAUNE / ROUGE à chaque changement de couleur, VÉH à chaque véhicule franchissant la ligne (débit de saturation).
3. Le numéro de cycle s'incrémente à chaque VERT. Le champ Note est joint au prochain événement (bus prioritaire, intervention manuelle, travaux) ; « Note seule » crée une ligne `note`.
4. `Annuler dernier` corrige une erreur de touche.
5. Protocole (≥ 5 cycles par période, 3 périodes, saturation) : skill `field-survey`.

## Données
- Sauvegarde automatique dans le navigateur (localStorage) : un rechargement ne perd rien. Ne pas vider les données du site.
- `Exporter CSV` télécharge `releve_<horodatage>.csv` ; `Copier CSV` met le texte au presse-papiers. Exporter à chaque carrefour.
- Colonnes : `intersection_id,approach,signal_head,event,timestamp_utc,period,cycle_index,note` ; `event` = green, amber, red, veh_pass (plus `note` pour une note seule) ; horodatage UTC ISO 8601 à la milliseconde.
- PM importe le CSV plus tard dans `data/field/`. Pas de vidéo de la voie publique (CNIL).
