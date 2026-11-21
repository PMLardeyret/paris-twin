# H11 — Structure de la demande V1.6 à 8 h (données seules), v1

Décision PM L5. **Demande CONTAMINÉE** : `demand/provisional.parquet` (SHA 35c90ace…f68c0, 1 407 740 trajets/jour, graine 20261118) est construite sans fichier de splits (tous les jours et stations vus ; `splits_sha256 = null`). Variante T1 (`provisional_portes_capteurs_v1.parquet`, SHA 123dc49b…7887) calculée aussi, même étiquette. Aucun run moteur, rien appliqué.
Script : `tools/h11_demande.py` ; test `tests/test_h11_demande.py` (5 ok, couverture du script 99 %). Commande (racine) : `uv run --project pipeline python tools/h11_demande.py` (code 0) ; sortie `results/H11/H11_demande.json` (SHA 23b920f8…ab7e, local, non versionné) ; T1 : `--demand demand/provisional_portes_capteurs_v1.parquet --out results/H11_T1`.

## Définitions (choix de travail, non sourcés)
Zone `Axx` = arrondissement, `Pxx` = porte. Interne = 2 arrondissements ; **échange = une porte** ; **transit = deux portes**. Heure 8 = départs entre 8 h 00 et 8 h 59 (`depart_s // 3600`). Véhicules-km = plus courte distance (longueur des arêtes, graphe routable `scc` + accès portes) entre nœud d'origine et nœud de destination : ce n'est pas l'itinéraire affecté par le moteur. 0 trajet sans chemin.

## 1. Structure à 8 h (80 216 trajets)
| type | trajets | part | véhicules-km | part | km moyen |
|---|---|---|---|---|---|
| interne | 10 780 | **13,4 %** | 37 362 | **8,6 %** | 3,47 |
| échange (une porte) | 69 436 | **86,6 %** | 395 064 | **91,4 %** | 5,69 |
| transit (deux portes) | **0** | 0 % | 0 | 0 % | — |
Journée entière : identique à 0,1 point près (interne 189 008 = 13,4 % ; échange 1 218 732 = 86,6 % ; véh-km 0,66 M / 6,93 M). T1 à 8 h : 13,4 / 86,6 % des trajets, 8,8 / 91,2 % des véh-km, transit 0.
Causes dans le code (pas des mesures) : la structure vient de MOBPRO RP2023, **domicile-travail seulement** (voiture, Paris : 39 620 internes, 204 130 résidents hors Paris entrants, 51 103 sortants ; `demand_provisional_stats.json`), puis un facteur d'échelle unique 2,388 calé sur les boucles. Les portes ne reçoivent que les marges entrantes/sortantes vers des arrondissements : **le transit est nul par construction**, et tous les déplacements non professionnels internes à Paris (courses, services, loisirs, livraisons) sont absents de la structure.

## 2. Comparaison EGT 2018 et cordon DRIEAT : NON TROUVÉ
- **EGT 2018 (voitures, Paris)** : non trouvé. Omnil (omnil.fr) répond HTTP 403 aux requêtes automatiques (2026-11-21) ; la recherche data.gouv (API, « enquête globale transport ») renvoie 0 jeu ; aucun chiffre repris de mémoire.
- **Cordon DRIEAT 2013-2016** : le PDF cité dans `docs/CALAGE_RESEARCH.md` (https://www.drieat.ile-de-france.developpement-durable.gouv.fr/IMG/pdf/enquete_cordon_idf_2013_-_2016_-_methodologie_et_principaux_enseignements.pdf) répond 403 (2026-11-21), non lu. D'après la fiche de la recherche il porte sur les **limites régionales** (échange et transit Île-de-France), pas sur un cordon de Paris : il ne donnerait pas directement « voitures à Paris ». Non trouvé comme source de comparaison.
- Donc **aucune comparaison sourcée possible** ; je ne dis pas que l'échange et le transit sont surreprésentés, je dis que 86,6 % / 0 % sont des artefacts de la méthode (§1), à confronter à une source.

## 3. Portes de l'Est (P03, P04, P14, P32, P36, P37, P38 : A4, Gravelle, Charenton, Vincennes, Bercy, liste V1.6 v4)
Demande à 8 h : **6 805 entrées (19,6 % des entrées de portes), 6 480 sorties (18,7 %)** ; T1 : 6 801 / 6 488 (19,6 / 18,7 %). Par porte (entrées/sorties) : P03 1 075/0 ; P04 1 788/381 ; P14 1 791/1 907 ; P32 0/1 906 ; P36 360/760 ; P37 1 074/761 ; P38 717/765 (tableau complet des 38 portes actives dans le JSON, `par_porte_heure`).
Comparaison à des comptages : **non trouvé / impossible**.
- Comptages DIRIF : fiche data.gouv « comptages 2008-2011 » (profils, pas de série horaire 2025), DATEX II temps réel sans historique, SIREDO 2025 à demander à la DiRIF (`docs/reports/G5b_sources_comptage_v1.md`).
- Périphérique : 334 arêtes du périphérique dans le réseau, 290 stations les touchent mais **toutes `ambiguous`, aucune `usable`** ; script : 0 station de calage `usable` à ≤ 3 km d'une porte de l'Est. Un capteur du périphérique mesurerait d'ailleurs le flux qui passe, pas celui qui entre par la porte.

## 4. Correction proposée (NON appliquée, non chiffrable faute de source)
Constat : sans cible sourcée de la part interne/échange/transit, aucune valeur de correction n'est justifiable. Pistes, par ordre de solidité :
1. **Cible EGT 2018** : PM télécharge à la main (Omnil bloque l'accès automatisé) le tableau voiture par type (Paris-Paris / Paris-banlieue / banlieue-banlieue traversant) ; correction = rééquilibrer les blocs interne / échange / transit de la matrice OD **à total horaire inchangé** (le total reste fixé par les comptages, règle « correction bornée par les comptages, jamais la structure OD ») ; la cible numérique manque.
2. **Remplacer le bloc interne MOBPRO (domicile-travail) par les trajets tous motifs d'eqasim** (EGT/ENTD, faisabilité G6) : ajoute les déplacements internes non professionnels que MOBPRO ne contient pas.
3. **Transit** : zéro par construction ; source possible = synthèse cordon DRIEAT (limites régionales, partie transit) ou trajets eqasim banlieue-banlieue dont l'itinéraire traverse Paris (ROADMAP étape 3b). Non appliqué.

## À vérifier à la main par PM
Obtenir EGT 2018 (Omnil, 403) et la synthèse DRIEAT (403) ; confirmer que la liste des 7 portes correspond bien à A4/Gravelle/Charenton/Vincennes/Bercy (P05 « Quai Marcel Boyer » exclue de la liste V1.6 v4) ; la demande reste contaminée tant qu'elle n'est pas reconstruite avec le split (`check_demand_artifact` la refuserait dans `calib_report` / `web_export`).
