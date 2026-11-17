---
name: data-archive
description: "Archivage et vérification des données brutes (comptages routiers Ville de Paris, inventaire des feux, eqasim). À charger pour toute tâche de téléchargement, de mise à jour mensuelle des comptages ou de contrôle d'intégrité de data/raw/."
---

# Archivage des données brutes

## Pourquoi
Le jeu « comptages routiers – capteurs permanents » n'expose qu'une **fenêtre glissante de 13 mois** ; le reste passe dans le jeu « Historique ». Une année de calage (2025) ou de JO (2024) incomplète dans `data/raw/` ne se reconstitue plus facilement. `data/raw/` n'est pas dans git : il doit être sauvegardé ailleurs.

## Contrôle d'intégrité (à chaque reprise et chaque mois)
1. Pour 2024 et 2025 : nombre de jours présents par mois, nombre de stations par jour, comparaison au rapport 1.1. Tout mois incomplet → le retélécharger depuis le jeu Historique.
2. Hash SHA-256 de chaque fichier comparé à `data/SOURCES.md`.
3. Rapport `docs/reports/data_integrity_vN.md` (≤ 30 lignes).

## Mise à jour mensuelle
- `pipeline/archive_counts.py` : télécharge le mois écoulé, l'ajoute en Parquet partitionné par mois, met à jour `data/SOURCES.md` (URL, licence ODbL, date, hash).
- Inventaire « signalisation lumineuse tricolore » : retélécharger, comparer à la version précédente (feux ajoutés/supprimés, notamment feux éteints en zone 30), rapport des différences.
- eqasim Île-de-France : noter la version utilisée (≥ 1.6.0 conseillée : découpe de scénario, téléchargement automatique, uv).

## Sauvegarde
Rappeler à PM la copie de `data/raw/` vers son support de sauvegarde (NAS ou disque externe) après chaque mise à jour ; ne jamais la faire soi-même hors du dépôt.

## Source officielle utile
Serveur MCP officiel data.gouv.fr (lecture seule, `https://mcp.data.gouv.fr/mcp`) pour chercher et interroger les jeux ; les comptages de Paris y sont référencés. Toujours vérifier l'URL finale de téléchargement.
