# G6 - Faisabilité d'eqasim-france (Île-de-France) pour la demande V2 - v1

Date : 2026-11-20. Étude documentaire seule : rien installé, rien téléchargé (seuls des en-têtes HTTP et la documentation/le code publics de GitHub ont été lus). « NV » = non vérifié.
Sources principales : dépôt https://github.com/eqasim-org/eqasim-france (docs/population/*, docs/simulation/*, synthesis/output.py, data/od/*, data/hts/emp/*, scripts/download.py, CHANGELOG.md, pyproject.toml, issue #374), lus via l'API GitHub le 2026-11-20.

## 0. Constats qui changent le cadrage
1. **Version** : release v1.6.0 (API GitHub : publiée 2026-10-19 ; CHANGELOG : 2026-10-14). `pyproject.toml` de la branche main affiche encore `version = "1.4.0"` : épingler le **tag v1.6.0** (idéalement son SHA de commit, à relever au moment de l'installation), pas la branche. Dépôt actif (dernier push 2026-11-12). Licence du code : **GPL-2.0**.
2. **Le pipeline IDF ne produit PAS de trafic externe.** `data/od/raw.py` ne garde que les flux MOBPRO/MOBSCO dont l'origine ET la destination sont dans les communes demandées (`COMMUNE|ARM in requested` ET `DCLT in requested`). Les navetteurs venant de ou allant hors Île-de-France sont donc absents, et le dépôt n'a pas de module « externe » (le dossier `data/external` ne contient que `education.py`). Les trajets aux portes ne couvrent que les flux intra-IDF (banlieue vers Paris et inverse) ; le trafic extra-IDF et de transit reste à prendre à l'enquête cordon DRIEAT / aux comptages (question 3).
3. **Pas de mode dans la sortie par défaut.** `trips.csv/parquet` = `person_id, trip_index, preceding/following_activity_index, departure_time, arrival_time, preceding/following_purpose, is_first, is_last` ; la colonne `mode` n'existe que si `mode_choice: true`, qui exige une simulation MATSim (Java, Maven, OSM, GTFS). Sans elle, on a toutes les chaînes d'activités (tous modes) : il faut alors une part voiture sourcée (EMP / MOBPRO).
4. **Coordonnées** : absentes de `trips.*` ; elles sont dans les activités (`activities.gpkg` / `geoparquet`, géométrie par activité) à joindre par `person_id` + indices d'activité.
5. Les versions de données de la doc et du script `scripts/download.py` divergent (BD TOPO : doc « 2024-03-15 », script « 2022-03-15 » ; OSM : doc « snapshot 2022-01-01 »). À trancher à l'installation (NV laquelle est prise en compte par le code).

## 1. Pipeline et entrées
Moteur : `synpp` (étapes en cache), lancé par `uv run -m synpp config.yml` ; options clés : `sampling_rate`, `random_seed`, `processes`, `hts` (`entd` | `emp` | `egt` | `mobisurvstd`), `output_formats` (csv, gpkg, **parquet**, geoparquet), `mode_choice`, `filter_hts`. Étapes de synthèse (doc + code) : population par IPU (RP + totaux IRIS), revenus Filosofi, localisation des domiciles (BD TOPO + BAN), flux domicile-travail/études (MOBPRO/MOBSCO) aux communes, localisation des lieux (SIRENE, BPE), appariement des chaînes d'activités avec l'enquête ménages, sortie. Nouveautés 1.6.0 utiles : filtre des chaînes par jour de semaine (#474) et jour de semaine pour l'EMP 2019 (#571), script de téléchargement automatique (#500).

| Entrée | Fichier / URL (doc eqasim) | Taille | Licence | Accès |
|---|---|---|---|---|
| RP 2022 individus | insee.fr/fr/statistiques/fichier/8647104/RP2022_indcvi.parquet | NV (pas de Content-Length) | Licence ouverte INSEE (NV page par page) | libre |
| RP 2022 totaux IRIS | .../8647014/base-ic-evol-struct-pop-2022_csv.zip | NV | idem | libre |
| MOBPRO / MOBSCO 2022 | .../8589904/RP2022_mobpro.parquet, .../8589945/RP2022_mobsco.parquet | NV | idem | libre |
| Filosofi 2021 | .../7756855/ (communes + supra, xlsx zip) | NV | idem | libre |
| BPE 2025 | .../8217525/BPE25.parquet | NV | idem | libre |
| ENTD 2008 (défaut) | statistiques.developpement-durable.gouv.fr (csv) | NV | NV | libre |
| **EMP 2019** (optionnel, `hts: emp`) | data.gouv.fr « donnees-detaillees-de-lenquete-mobilite-des-personnes-2018-2019 » : emp-2019.zip | 5 871 499 o (mesuré par HEAD, 2026-11-20) ; page ministère : version nov. 2024, 6,57 Mo | **lov2** (Licence Ouverte 2.0, API data.gouv) | libre, sans compte |
| EGT 2010 (optionnel) | non publique | - | - | **non accessible** (doc : « usually you do not have access ») |
| IRIS 2024 (IGN) | data.geopf.fr .../CONTOURS-IRIS_3-0__GPKG_LAMB93_FXX_2024-01-01.7z | 42 280 625 o (HEAD) | Licence ouverte IGN (NV) | libre |
| Codes IRIS/communes 2024 | insee.fr/.../7708995/reference_IRIS_geo2024.zip | NV | idem INSEE | libre |
| SIRENE (stock établissements, unités légales, géolocalisation) | data.gouv.fr | NV (la doc : « rather large ») ; mensuel | Licence ouverte (NV) | libre |
| BD TOPO, 8 départements (75, 77, 78, 91-95) | data.geopf.fr .../BDTOPO_3-0_TOUSTHEMES_GPKG_LAMB93_D0xx_<date>.7z | D075 118 819 787 o ; D092 137 476 331 o ; D093 151 198 717 o ; D094 146 336 687 o (HEAD, édition 2022-03-15) ; 77, 78, 91, 95 non mesurés | Licence ouverte IGN (NV) | libre |
| BAN, 8 départements | adresse.data.gouv.fr/.../adresses-xx.csv.gz | D75 : 6 359 765 o (HEAD) ; autres NV | Licence ouverte (NV) | libre |
| OSM Île-de-France (mode_choice seulement) | download.geofabrik.de ... ile-de-france-220101.osm.pbf (doc) | NV ; l'URL `-latest` a répondu 301 puis 404 à mon HEAD (à revérifier, mon test peut être en cause) | ODbL | libre |
| GTFS IDFM (mode_choice seulement) | prim.iledefrance-mobilites.fr, « Exporter la donnée » | NV | conditions d'utilisation IDFM à accepter | **compte PRIM requis** ; valide environ 3 semaines (doc) : décalage avec une année de calage 2025 |
| Optionnels : projections INSEE, parc auto (flotte), 2RM 2012, tuiles 200 m, type urbain | cf. docs | NV | NV | libres |

Aucune donnée « sur demande » dans le chemin minimal ; seule contrainte d'accès : le compte PRIM pour le GTFS (et uniquement si mode_choice). La GPL-2.0 vise le code d'eqasim ; nous ne le redistribuons pas (usage comme outil externe) : à faire confirmer par dependency-vetting.

## 2. Ressources
Machine de cette session (lecture PowerShell, 2026-11-20) : **Intel Core Ultra 5 125H, 14 coeurs / 18 fils, 31,5 Go de RAM, C: 28 Go libres sur 952 Go**. Ce n'est pas le NAS i7-14700 : sa RAM n'est pas mesurable d'ici (NV). Outils présents : uv 0.12.17, git 2.53.0, Python 3.11.9 ; **Java 1.8.0_513 seulement** (eqasim exige Java >= 17 pour MATSim, doc simulation_execution) ; **Maven absent** (exigé >= 3.8.8) ; chemins longs Windows activés (LongPathsEnabled = 1 ; `core.longpaths` de git NV).
- Python : `requires-python >= 3.13` (pyproject et `.python-version`) ; uv peut le fournir sans toucher au 3.11 du projet (téléchargement d'un interpréteur : à vetter). Environ 27 dépendances directes (bhepop2, geopandas, mobisurvstd, numba, osmium, pandas 3, polars 2, py7zr, scikit-learn, scipy, shapely, synpp, fastapi, uvicorn...).
- RAM : un utilisateur rapporte ~10 Go pour >10 M de trajets sans mode_choice (issue #374, 2025-09-19), avec pics à la sortie (copies de DataFrame) ; un mainteneur écrit « 100 % Île-de-France ... `120GB+` » **avec mode_choice** (même issue). Extrapolation à IDF 100 % sans mode_choice : NV (supposition : plusieurs dizaines de Go, au-delà des 31,5 Go d'ici). Le ratio de l'issue ne permet pas de conclure sans mesure ; ADR-005 §3 (projection RAM) reste à livrer par une mesure à 0,1 %, puis 1 %, puis 10 %.
- Disque : entrées compressées >= 1,2 Go pour BD TOPO (4 départements sur 8 mesurés : 554 Mo) + IRIS 42 Mo + EMP 6 Mo ; INSEE et SIRENE NV ; le cache `synpp` peut être très supérieur (NV). Les 28 Go libres de C: sont un risque : prévoir un autre volume (NAS ou 952 Go total, partitions NV).
- Durée : aucune durée publiée trouvée dans la doc lue (NV). La publication de référence est Hörl & Balac 2021, Transportation Research Part C 130, 103291 (non lue).
- Ce qui tourne ici : la synthèse sans mode_choice à `sampling_rate` faible (0,1 % - 10 %) est plausible sur 31 Go, à confirmer par mesure ; mode_choice et 100 % IDF : non plausibles sur cette machine (hypothèse), à tenter sur le NAS après mesure de sa RAM.

## 3. Ce qu'eqasim fournit pour notre usage
- **Profil horaire de départs voiture sur 24 h** : oui, par `departure_time` (s depuis minuit) des trajets, mais **voiture seulement si mode_choice** (MATSim) ; sans cela : profil tous modes, à pondérer par une part voiture horaire de l'EMP (`MTP`) : l'EMP 2019 donne l'heure `MORIHDEP`, le poids `pond_indC` et le jour `MDATE_jour` (variables lues dans `data/hts/emp/cleaned.py`).
- **Trajets OD aux portes** : partiel (cf. 0.2). Trajets IDF-IDF dont l'origine ou la destination est dans Paris, localisés par activité ; l'affectation du trajet à une porte du périphérique est de notre côté (routage), comme déjà pour la demande actuelle. Externe IDF-hors IDF et transit : absents ; sources de repli : enquête cordon DRIEAT et comptages des portes (liste H5).
- **Plan d'activités** : oui (`activities.*` : purpose, start_time, end_time, is_first/is_last, géométrie).
- **Conversion vers `demand/provisional_*.parquet`** (schéma lu en colonnes seulement : origin Int64, destination Int64, origin_edge Int32, destination_edge Int32, depart_s Int32, origin_zone String, dest_zone String, classe String, source String, statut String ; variante portes : 1 407 769 lignes, une seule classe `car`, source `provisoire_mobpro_gravitaire_v1_portes_capteurs`, statut `provisoire`) :
  1. lire `trips.parquet` et `activities.geoparquet` (polars) ; joindre les coordonnées de l'activité précédente et suivante (`person_id` + indice) ;
  2. garder les trajets voiture (colonne `mode` ou part voiture EMP/MOBPRO, hypothèse à étiqueter) dont l'une des extrémités est dans Paris ; projeter (EPSG:2154), apparier au noeud/arête OSM le plus proche (mêmes outils que `sensor_edges`) ; les extrémités hors Paris sont rattachées à la porte la plus plausible (plus court chemin), `origin_zone`/`dest_zone` = secteur ou porte ;
  3. `depart_s = departure_time` (jour type, secondes), `classe = car`, `source = eqasim_v1.6.0_<hts>_<graine>`, `statut = provisoire` ; facteur d'échantillonnage = 1/`sampling_rate` en poids (le schéma n'a pas de colonne poids : tirage répliqué ou sous-échantillonnage, à décider) ;
  4. script reproductible dans `pipeline/` + test sur échantillon ; `data/SOURCES.md` ; hash dans `provenance_demande.json`.
  Remarque : cette couche ne remplace la couche actuelle (MOBPRO x 2,388) que sur décision de PM ; la règle « correction bornée par les comptages (totaux et profils, jamais la structure OD) » reste applicable.

## 4. Risques, plan, dépendances
Risques : (a) version : tag à épingler, doc et script divergents sur les millésimes ; (b) pas de trafic extra-IDF, pas de mode sans MATSim ; (c) RAM/disque/durée non établis (NV) ; (d) EMP 2019 : échantillon national, faible effectif parisien (NV), poids à vérifier ; (e) GTFS IDFM sous compte et valide 3 semaines ; (f) Java 8 et Maven absents ; (g) pandas 3 / Python 3.13 : écosystème différent du projet (isoler dans un environnement uv dédié hors du dépôt, `/project/{code,data,cache,output}` hors `data/raw/`) ; (h) la sortie est une population synthétique 2022, pas un jour 2025 mardi-jeudi : le filtre jour de semaine (1.6.0) couvre ce point pour l'EMP.

Plan en étapes (h-cœur = heures de calcul x coeurs utilisés ; **toutes les estimations sont des hypothèses de l'agent, sans source**, à remplacer par la mesure, consignée dans `docs/INFRA.md` à chaque run) :
| Étape | Contenu | Estimation h-cœur (hypothèse) |
|---|---|---|
| E0 | dependency-vetting (liste ci-dessous), accord PM ; fixer volume disque | 0 |
| E1 | cloner au tag, `uv sync`, `scripts/download.py` (EMP, INSEE, IGN, BAN, SIRENE) ; SOURCES.md (URL, licence, date, SHA-256) | < 1 (réseau) |
| E2 | fumée : `sampling_rate` 0,001, hts emp, sortie parquet ; relever RAM de pointe et durée | 2-10 |
| E3 | 10 % IDF, sans mode_choice, `processes` 14, 3 graines ; filtre mardi-jeudi ; RAM de pointe mesurée -> livrer ADR-005 §3 | 50-300 |
| E4 | (optionnel, après mesure E3) mode_choice sur NAS : JDK 17 + Maven + OSM + GTFS ; sinon part voiture EMP/MOBPRO | NV (non estimable sans E3) |
| E5 | conversion en parquet moteur, tests, profil horaire vs EMP | < 5 |
Décision d'arrêt : si E2 dépasse la RAM ou 24 h réelles, repli sur la section 5.

Dépendances à faire vetter (règle 13, rien d'ajouté) : eqasim-france v1.6.0 (GPL-2.0, tag + SHA) ; Python 3.13 géré par uv ; `uv.lock` du dépôt (verrou des ~27 paquets, dont synpp >= 1.7.0, mobisurvstd >= 1.6.0, bhepop2 >= 2.0.1, py7zr, osmium, numba) ; si E4 : Temurin JDK 17, Maven >= 3.8.8, et téléchargement à l'exécution de dépôts Java (eqasim-java, pt2matsim) par le pipeline (source externe à examiner) ; compte PRIM IDFM (conditions de licence). Sources de données : INSEE, IGN, data.gouv, Geofabrik, ministère de la Transition écologique.

## 5. Alternative sans eqasim : EMP 2019 seule
- Source : emp-2019.zip, data.gouv.fr, licence lov2, 5 871 499 o (mesuré), URL directe https://static.data.gouv.fr/resources/donnees-detaillees-de-lenquete-mobilite-des-personnes-2018-2019/20220519-085615/emp-2019.zip ; version plus récente (nov. 2024, 6,57 Mo) sur le site du ministère, dont l'accès direct n'a pas été testé. Accès libre, sans compte (constaté par les liens directs ; absence d'inscription obligatoire NV page du ministère).
- Contenu utile (d'après le code eqasim) : fichiers `k_individu_public_V3.csv`, `tcm_ind_public_V3.csv`, `tcm_ind_kish_public_V3.csv` (+ ménages et déplacements, noms NV) ; heure de départ `MORIHDEP`, jour `MDATE_jour`, pondérations `pond_indC`.
- Usage : profil de départs voiture (conducteurs) en semaine, mardi-jeudi, pondéré, éventuellement résidents d'Île-de-France (`DEP_RES`). Réserves : effectif francilien/parisien non vérifié (IC à calculer), jour de semaine ouvré moyen, voiture seule (pas 2RM/VUL/PL), date 2018-2019 (pas 2025), et la mobilité enquêtée est locale (< 80 km) : pas de longue distance ni de transit.
- Apporte : le **profil horaire** corrigeant le défaut établi (21,7 % de départs entre 21 h et 6 h dans la couche actuelle). N'apporte pas : OD, trajets externes, plan d'activités localisé. Coût : quelques heures-ingénieur, < 1 h-cœur, aucune dépendance au-delà de polars (déjà présent).
- Apport attendu en GEH : NV (aucune mesure ; ne pas citer de gain avant un test sur 3 graines contre la référence).

## Reste à vérifier
Tailles INSEE/SIRENE/BD TOPO 77-78-91-95 ; licences page par page ; RAM du NAS ; URL Geofabrik ; millésimes (BD TOPO, OSM) réellement utilisés par v1.6.0 ; effectif parisien de l'EMP ; durée réelle (mesure E2/E3) ; nom des fichiers de déplacements de l'EMP.

## Errata (validator H, 2026-11-20)
- Le « ~10 Go » de l'issue #374 vaut pour les départements 38, 73 et 74, pas pour l'Île-de-France : projection IDF non établie.
- Le 21,7 % de départs 21 h-6 h vient de `docs/reports/V1.6_demande_v3` (recalculé 0,2173), pas d'une source externe.
