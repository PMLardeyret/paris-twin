# S4 demande a priori v1 : population synthétique publiée (tâche 2.3), BLOQUÉE au téléchargement
28 déc. 2026, data-engineer. `demand/a_priori_s3.parquet` n'est **pas** produit : aucune comparaison, aucun test GO, aucun recalage.

## Licence (vérifiée) : compatible
- Jeu : « Synthetic travel demand for Paris and Île-de-France », Mendeley Data, doi:10.17632/p3v8zmps2w.1 (Hörl, Balac). Champ licence : **CC BY 4.0** ; article Data in Brief 39, 107622 : CC BY.
- Usage de recherche et dépôt public permis, avec attribution, lien vers la licence et mention des modifications. Gratuit, sans inscription constatée. Texte archivé dans `data/raw/synpop_idf_horl_balac_2021/`.

## Contenu (d'après l'article et les métadonnées ; fichiers de données non ouverts)
- Échantillon de 5 % des ménages d'Île-de-France, pipeline v1.2.0, graine 1234 ; recensement 2015.
- `trips.gpkg` : un segment origine-destination par trajet (EPSG:2154, pas d'itinéraire), heures de départ et d'arrivée en secondes, motifs, mode. L'article cite conducteur et passager parmi les modes ; les codes du fichier restent à vérifier (ne garder que les conducteurs).
- Limites : ménages dont le lieu de travail ou d'études principal est hors Île-de-France écartés (1,97 %) ; résidents seuls, donc ni transit externe ni visiteurs, ni fret ni taxi (non modélisés) ; année 2015 pour un calage 2025 ; poids de 20 par trajet.

## Blocage
Les fichiers de données renvoient un contrôle anti-robot (Cloudflare) au téléchargement automatique. Non contourné ; les pages reçues à la place des fichiers ont été supprimées. Métadonnées, licence et article sont archivés et inscrits dans `data/SOURCES.md`.

## Options (PM)
1. **Recommandée** : PM télécharge au navigateur `trips.gpkg` (330 391 552 o) et `meta.json` (207 o) depuis https://doi.org/10.17632/p3v8zmps2w.1 vers `data/raw/synpop_idf_horl_balac_2021/`. SHA-256 attendus dans `data/SOURCES.md`. Aucune nouvelle dépendance prévue (lecture avec geopandas, déjà épinglé ; non testé).
2. Repli : eqasim v1.6.0 à 10 % (`G6_eqasim_faisabilite_v1.md`). Nouvelles dépendances (Python 3.13, environ 27 paquets, GPL-2.0), donc accord PM ; mode du trajet seulement avec MATSim (Java, Maven) ; durée non mesurée. L'échéance du 8 janv. serait menacée.

## Reste à faire une fois les fichiers reçus
Script `pipeline/` et test sur échantillon ; conducteurs seuls ; poids 20 (règle de tirage à écrire) ; extrémités hors Paris rattachées aux portes ; profil horaire et parts interne / échange / transit comparés à la demande actuelle et aux sources publiées (73 % d'échanges, EGT, `docs/CALAGE_RESEARCH.md`).
