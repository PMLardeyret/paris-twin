# M3 : sources des 19 valeurs « SOURCE A VERIFIER » (v1)

documentaliste, 2026-11-21. Aucun fichier params modifié. Liste issue de `docs/reports/L4_params_full_v2.md` §2 et `docs/params_proposal_full.toml`.

**Méthode et limites.** Pages ouvertes avec l'outil WebFetch, qui renvoie un extrait produit par un petit modèle : les guillemets ci-dessous sont ceux renvoyés, à re-contrôler à l'oeil avant citation dans le mémoire. Les PDF (Cerema, IISR 6e partie, PLM Paris, MATSim book, Ziemke et al.) ont été téléchargés mais leur texte est compressé et illisible dans cet environnement (pas de pdftotext) ; l'IISR du Cerema renvoie en plus HTTP 403. Ces sources sont donc « NON TROUVÉE » même si un moteur de recherche en cite une phrase (indiquée comme piste, non vérifiée). Le HCM est payant, non ouvert.

## Tableau

| # | Clé | Valeur proposée | Verdict | Source primaire lue, valeur citée |
|---|---|---|---|---|
| 1 | vehicle.jam_spacing_m | 7.5 | CONFIRMÉE (convention) | (a) Code MATSim `NetworkImpl.java` (matsim.org/doxygen, ligne 62) : « `private static final double DEFAULT_EFFECTIVE_CELL_SIZE = 7.5;` » (aucun commentaire). (b) Nagel, Stretz, Pieck, Leckey, Donnelly & Barrett, *TRANSIMS traffic flow characteristics*, 1997, arXiv:adap-org/9710003, §II.1 : « length of a box = 1/ρjam = 7.5 m (ρjam = density of vehicles in a jam) ». Page : HTML sans pagination. Le papier MATSim book (doi:10.5334/baw) n'a pas été ouvert (403). Contradiction connue : le brief dit 5,5 m (voir #2). |
| 2 | vehicle.occupancy_eff_length_m | 5.5 | CONFIRMÉE | Natterer, Loder & Bogenberger 2024, arXiv:2408.09836, §2.2 : longueur effective s = 0,0055 km (5,5 m), « the space-effective vehicle length s, which includes the detector and vehicle length » ; « no official values are available » : c'est une hypothèse des auteurs, pas une mesure. Densité k = o/s (éq. 3, §2.1). Pas de DOI sur la page (préprint soumis au TRB 2025). |
| 3 | vehicle.car_occupancy | 1.21 | NON TROUVÉE | PLM Paris partie 3 (PDF cdn.paris.fr, 2025 et version 2024) illisible ici. Piste NON VÉRIFIÉE, rapportée par une recherche web : « Actuellement le nombre de passagers par véhicule est de 1,21 pour les déplacements Paris-Paris et Paris-IDF » ; la version 2024 daterait le taux de 2020. Ne pas citer avant lecture du PDF (page). |
| 4 | supply.saturation_flow_vphgpl | 1800 | CONFIRMÉE comme approximation de planification ; contradiction | FHWA, *Traffic Signal Timing Manual* (FHWA-HOP-08-024), ch. 3 : §3.4.3 « assume a value of 1800 vehicles per hour for each lane » (approximation de planification) ; mais §3.3.2 « typically assumed to be 1,900 passenger cars per hour per lane » (débit idéal) et plage « commonly range from 1,500 to 2,000 ». Cerema/PCITCV oct. 2016 : illisible ici ; piste non vérifiée « valeur théorique usuelle 1800 véh/h ». **À signaler : 1 800 (planification) vs 1 900 (idéal HCM) ; le choix reste une décision.** Note : la source citée par la proposition (FHWA TAT Vol. III) n'a pas été ouverte ; c'est le Signal Timing Manual qui l'a été. |
| 5 | supply.critical_occupancy_min | 0.12 | DIFFÉRENTE | Natterer et al. 2024, §4, table 4 : la source donne une densité critique, pas une occupation : 21,2 et 26,1 véh/voie-km (zone 1, 2010, 2023) ; 21,7 et 20,6 véh/voie-km (zone 2). Aucune occupation critique publiée. Dérivé par l'extracteur (non publié) avec s = 5,5 m : 11,3 % à 14,4 %. 0,12 n'est donc pas une valeur de la source ; elle se situe dans la plage dérivée 11,3-14,4 %. |
| 6 | supply.critical_occupancy_max | 0.15 | DIFFÉRENTE | Idem #5 : maximum dérivé 14,4 % (zone 1, 2023), pas 15 %. 0,15 vient du seuil Ville (`traffic_state_thresholds.fluide_max`), pas de Natterer. |
| 7 | signals.yellow_s | 3 | NON TROUVÉE (IISR) | IISR 6e partie illisible (PDF, 403). Valeur voisine lue, mais autre juridiction : FHWA Signal Timing Manual §5.3.2 (MUTCD) : « recommends a minimum duration of 3 seconds for the yellow change interval » ; « approximately 3 to 6 seconds ». Ne soutient pas une citation de l'IISR. |
| 8 | signals.min_green_s | 7 | NON TROUVÉE | Aucune source ; template « à confirmer DVD ». Rien lu. |
| 9 | signals.all_red_s | 2 | NON TROUVÉE (IISR) | IISR illisible. Pratique US lue : FHWA STM §5.3.2 : « practitioners who used a standard red clearance interval used a range from 0.5 to 2.0 seconds » ; 2 s est la borne haute, pas une prescription française. |
| 10 | signals.lost_time_per_phase_s | 5 | DIFFÉRENTE | FHWA STM ch. 3 §3.3.3 : « The HCM defines a default value of 4 seconds per phase for total lost time » ; start-up « approximately 2 seconds » (§3.3.1, §3.4.3). La source donne 4 s, pas 5 s (la fixture, elle, vaut 4). La dérivation du validator K1 (tL = l1 + l2 avec l2 = Y + AR − e) n'est pas dans cette source. HCM 6e éd. non ouvert (payant) ; ne pas attribuer 5 s au HCM sans lecture. |
| 11-16 | signals.design_flow_ratio (motorway 0.40, trunk 0.40, primary 0.35, secondary 0.30, tertiary 0.25, default 0.15) | idem | NON TROUVÉE (6 valeurs) | Choix de travail déclaré non sourcé dans la proposition ; aucune source cherchée n'en donne par classe OSM. Rien à citer ; à remplacer par le calage ou la DVD. |
| 17 | engine.dt_s | 1.0 | NON TROUVÉE | Choix de méthode, aucune source. Pas de recherche concluante. |
| 18 | adaptation.max_iterations | 30 | NON TROUVÉE | Choix de méthode, aucune source lue. |
| 19 | adaptation.tt_bin_s | 900 | CONFIRMÉE (logiciel) | Code MATSim `TravelTimeCalculatorConfigGroup.java` (matsim.org/doxygen, ligne 56) : « `private double traveltimeBinSize = 15 * 60; // use a default of 15min time-bins for analyzing the travel times` » ; description (l. 74-75) : « The size of the time bin (in sec) into which the link travel times are aggregated for the router. » Source = code, pas article ; version MATSim non précisée par la page. |

## Bilan

- CONFIRMÉES : 5 (#1, #2, #4 avec réserve de contradiction 1 800/1 900, #19 ; soit 4 valeurs franches + #4 sous réserve). Décompte : #1, #2, #4, #19 = 4.
- DIFFÉRENTES : 3 (#5, #6, #10).
- NON TROUVÉES : 12 (#3, #7, #8, #9, #11-16 soit 6, #17, #18) = 12.
- Total : 4 + 3 + 12 = 19.

## Contradictions et points d'attention

1. 7,5 m (MATSim, TRANSIMS : espace par véhicule en embouteillage) contre 5,5 m (Natterer : longueur effective incluant le détecteur) : deux grandeurs distinctes, conforme à la décision PM V1.5 ; ne pas les confondre.
2. Débit de saturation : 1 800 (approximation de planification FHWA §3.4.3) contre 1 900 (idéal FHWA §3.3.2 / HCM).
3. Temps perdu : la source lue donne 4 s par phase (défaut HCM cité par FHWA), la proposition 5 s.
4. Natterer ne publie pas d'occupation critique : 0,12 et 0,15 ne sont pas des valeurs de la source.
5. Natterer 2024 est un préprint arXiv (pas encore revue à comité de lecture) ; à ré-vérifier avant l'outline (11 janv. 2027).

## À ouvrir pour finir (PDF illisibles ici, une lecture manuelle ou un outil pdftotext suffit)

IISR 6e partie (jaune, rouge de dégagement) ; Cerema PCITCV oct. 2016 (note débit de saturation) ; PLM Paris partie 3 (1,21) ; Horni, Nagel & Axhausen (eds.) 2016, *The Multi-Agent Transport Simulation MATSim*, doi:10.5334/baw ; HCM 6e éd. ch. 19.
