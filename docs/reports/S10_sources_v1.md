# S10 : vérification des sources du protocole GO v3 (v1, 31 déc. 2026)

Portée : § 12.2 (8 points), § 12.1 (garde-fous), § 6 (uvp) de `S10_protocole_go_v3_v1.md`. Aucun autre fichier modifié.
Limite d'outil : les PDF (TAG, notice de la Ville, Cerema, Certu) sont en flux compressés ; ni l'extracteur de pages ni un rendu PDF n'étaient disponibles ici. **Aucune citation exacte n'a pu être relevée dans ces PDF.** Pour eux, « lu (S7) » veut dire : lu par la tâche S7 (`S7_sources_saturation_v1.md`, pages données), non rouvert ici, citation exacte non reproduite. Statuts : CONFIRMÉ / DIFFÉRENT / NON TROUVÉ / FERMÉ.

## A. Les 8 points du § 12.2

| # | Valeur du protocole | Référence, lieu | Citation exacte (langue d'origine) | Statut |
|---|---|---|---|---|
| 1a | Longueur effective 5,5 m | Natterer, Loder, Bogenberger, *Effects of the Plan Vélo I and II on vehicular flow in Paris: An Empirical Analysis*, arXiv:2408.09836 (19 août 2024, preprint, pas de revue), doi:10.48550/arXiv.2408.09836 ; https://arxiv.org/html/2408.09836v1 § 2.2 (HTML, sans pagination) | « For both, no official values are available and hence we make the assumption that s=0.0055 km. » ; « Hence, s=0.0055 km is appropriate for estimating the density in the Paris region. » (la longueur s « includes the detector and vehicle length ») | CONFIRMÉ comme valeur, mais c'est une **hypothèse des auteurs, pas une mesure** ; « 5,5 m » n'est pas écrit, c'est 0,0055 km. Le titre réel diffère de « capacité Paris » du corpus. Preprint : ne compte pas comme revue à comité de lecture |
| 1b | Densité critique 21 à 26 véh/km/voie, soit 12 à 14 % | même source, § 4 et tableau 4 | « The critical density increased from 21 veh/lane-km to 26 veh/lane-km, representing a 22.12% increase. » ; zone 2 : « The critical density decreased only slightly, from 21.65 veh/lane-km in 2010 to 20.57 veh/lane-km in 2023. » | DIFFÉRENT en précision : 21 (2010) et 26 (2023) ne valent que pour la zone 1 (cœur urbain) ; zone 2 : 21,7 puis 20,6. Convertie par 5,5 m : 11,6 à 14,3 %, donc « 12 à 14 % » est un calcul du protocole, pas un chiffre de la source |
| 1c | (non demandé, utile) capacité par voie à Paris | même source, § 4, tableau 4 | « the capacity dropped in the considered time frame from 854 veh/lane-km/h to 395 veh/lane-km/h » (zone 1) ; zone 2 : 545 à 357 | À NOTER : ordre de grandeur de 400 à 850 par voie, unité écrite « veh/lane-km/h » (sic, probablement véh/h/voie du diagramme de réseau). Cohérent avec les 200-620 observés cités par le tuteur, très inférieur à 1 800. Jamais cité dans le protocole |
| 2 | TAG M3.1 : contrôle des changements de l'estimation de matrice (pente, R², totaux) | DfT, *TAG unit M3.1 Highway assignment modelling*, mise à jour 28 mai 2026, 119 p. ; https://assets.publishing.service.gov.uk/media/6a033d074fb0713aa63ea802/tag-m3-1-highway-assignment-modelling.pdf. Table des matières (via recherche) : § 8.3 « Refinement of Prior Trip Matrices By Matrix Estimation », § 9.3 « Assignment Validation » | aucune | FERMÉ (PDF non extractible ici). Seule la structure de sections est établie. Aucune page ni table pour pente / R² / totaux. Le protocole § 5.4 ne doit pas citer de seuil TAG. À lire à la main (§ 8.3). Note : la version de mai 2026 remplace celle de mai 2024 ; préciser laquelle sert |
| 3a | Kaplan-Meier | Kaplan & Meier, « Nonparametric estimation from incomplete observations », *J. Am. Stat. Assoc.* 53(282), 457-481, juin 1958 ; doi:10.1080/01621459.1958.10501452 | aucune | Références bibliographiques CONFIRMÉES (plusieurs index) ; le DOI redirige vers tandfonline.com (ouverture non poursuivie, texte non lu). Pas de citation de page |
| 3b | Produit-limite appliqué à la capacité | Brilon, Geistefeldt, Regler, « Reliability of freeway traffic flow: a stochastic concept of capacity », *Proc. 16th Int. Symp. on Transportation and Traffic Theory*, College Park, 2005, p. 125-144 | aucune | Références CONFIRMÉES par une liste de références (SAGE, via recherche). Texte NON LU (non trouvé en accès libre) ; usage de la méthode du produit-limite décrit par des articles tiers seulement. **Contradiction à signaler** : Mikolasek (arXiv:2003.05355, 2020, preprint) et un preprint de 2026 (arXiv:2602.19370) jugent Kaplan-Meier **inadapté** à la capacité (âge/durée de vie ≠ intensité/capacité). Non lus en détail ; à ouvrir avant d'écrire que la méthode est « celle du produit-limite » sans réserve. Notre usage est différent (entre séries, pas entre intervalles), ce qui est déjà dit § 3.3 |
| 4 | Biais d'agrégation temporelle, facteur de pointe | Cassidy, « Bivariate relations in nearly stationary highway traffic », *Transp. Res. B* 32(1), 49-59, 1998, doi:10.1016/S0191-2615(97)00012-X | aucune (résumé seul vu : l'agrégation en intervalles de durée fixe fait sortir des points de la courbe de quasi-stationnarité) | Références CONFIRMÉES ; texte NON LU. HCM (PHF = V/(4·V15)) : seulement des supports de cours et un manuel TxDOT vus ; HCM non ouvert (payant) : NON VÉRIFIÉ pour toute page |
| 5 | uvp de l'utilitaire léger | recherche web (PCE van / LCV, signalisé) | aucune | NON TROUVÉ. Seul un article de 2024 (Springer, *Int. J. ITS Research*, doi 10.1007/s13177-024-00394-4, UPC estimés sur files d'attente, LCV inclus) est signalé ; page redirigée vers une identification, valeurs non lues. Les autres résultats portent sur camions. Conservation de « van = 1,0 : à sourcer » |
| 6 | Borne ±30 % sur la correction de demande | recherche (Cascetta, Nguyen, Spiess, TAG) | aucune | NON TROUVÉ comme règle publiée. Rien dans les résultats ne donne une borne de 30 %. Doit s'écrire « hyperparamètre choisi par le projet », pas « doctrine sourcée ». Piste à ouvrir : TAG M3.1 § 8.3 (fermé ici) |
| 7 | Seuils de la Ville : 15 / 30 / 50 % | Ville de Paris, notice « Données de trafic issues des capteurs permanents », 7 juin 2019 ; https://opendata.paris.fr/api/datasets/1.0/comptages-routiers-permanents/attachments/notice_donnes_trafic_capteurs_permanents_version_20190607_pdf (3 p.) | Citation du dépôt (`S6_protocole_go_v2_v2.md` l. 141, p. 1, § 1.2) : « Les stations de débit sont moins nombreuses, et généralement implantées entre les principales intersections. En effet, le débit se conserve généralement sur une section entre deux grands carrefours. » (reprise, non rouverte ici) | Seuils : un résumé de moteur de recherche donne 0 ≤ K < 15 fluide, 15-30 pré-saturé, 30-50 saturé, ≥ 50 bloqué, codes 1 à 4 (concorde avec CLAUDE.md). Page et phrase exacte des seuils : NON RELEVÉES ici (PDF non extractible). Statut : concordance par recoupement seulement ; ne pas citer de page. Version 2019 : rien ne prouve qu'elle soit toujours en vigueur |
| 8 | `jam_spacing_m` = 7,5 m | `params.toml` l. 187-192 : « SOURCE A VERIFIER : convention MATSim, 7,5 m d'espace par UVP en file », secondaire (working paper TU Berlin 2015) ; primaire cité : Horni, Nagel, Axhausen (eds.), *The Multi-Agent Transport Simulation MATSim*, 2016, doi:10.5334/baw | aucune | NON VÉRIFIÉ (primaire non ouvert ici). Écart interne déjà connu : 7,5 m (stockage) contre 5,5 m (occupation) ; conséquence : occupation de file plafonnée à 5,5/7,5 = 0,73, par construction |

## B. Garde-fous du § 12.1

| Garde-fou | Source citée | Statut |
|---|---|---|
| φ_g ≥ 0,44 (800/1 800) | Cerema A p.4 tableau 2, B p.35 tableau 28 : « Très urbain, approche < 50 km/h » débit moyen 1 200-800, utilisé 1 200-900 | lu (S7), valeurs reprises dans S7 § 2 ; non rouvert ici, citation exacte non relevée |
| φ_e ≤ 1/γ_e | 1 800 uvpd/h, Certu D p.158 | lu (S7). **Différent selon la source** : Cerema C p.31, 57 : Paris 1 800 d'usage, « parfois jusqu'à 2 000 » ; Grands Boulevards, maxima 1 835 et 1 906 (C p.34-35). La borne « vert continu à 1 800 » est donc violée par des mesures parisiennes ; borne protocolaire, pas physique |
| k_crit 10-25 % | « 12 à 15 % : à sourcer ; 15 à 21 % : S2 » | 12-14 % rattaché à Natterer (1b, calcul du protocole). Bas non sourcé en soi |
| réduction de B ≤ 10 % | Cerema A p.2, B p.32 tableau 26 : stationnement + blocage aval + arrêt de bus cumulés 20 % des cycles, perte 10 % ; blocage aval seul 4 % | lu (S7) ; S7 § 3 : non transférable |
| v_b 5-30 km/h | limite réglementaire ; bas « non sourcé » | NON SOURCÉ, déjà dit |
| μ̂ 0,5-2,5 ; δ 0,70-1,30 | fixé par le projet | pas de source (voir point 6) |

## C. uvp du § 6

| Classe | Valeur | Source | Citation exacte | Statut |
|---|---|---|---|---|
| hgv | 2,0 | Certu, *Carrefours urbains. Guide*, juin 2010, ISBN 978-2-11-098922-2, p.156 ; copie tierce https://www.mayotte-bum.fr/app/uploads/2023/06/Guide-des-carrefours-urbains.pdf | non relevée (PDF non extractible ici) | lu (S7) : « 1 PL ou bus = 2 uvp ; articulé 3 ». Copie hébergée par un tiers, pas l'éditeur |
| hgv (mesures) | 1,7 à 2,5 | Cerema C (rapport d'étape, déc. 2014) p.47-48 ; https://www.cerema.fr/system/files/documents/2020/08/impact_cycle_sur_capacite_acceptabilite_securite_cle86bbc4.pdf | non relevée | lu (S7) ; le protocole retient 2,0 |
| bus | 2,0 ; articulé 3 | Certu p.156 | non relevée | lu (S7) |
| motorcycle | 0,5 | Cerema A (fiche n° 02, https://www.cerema.fr/fr/system/files?file=documents%2F2020%2F08%2Fnote_synthese_debit_saturation_2016_cle0fdb2b.pdf) p.1 ; B (oct. 2016) p.5 | non relevée | lu (S7) |
| motorcycle (sensibilité) | 0,3 | Certu p.156 | non relevée | lu (S7). **Contradiction confirmée** (S7 § 5.1) : 0,3 (Certu 2010) contre 0,5 (Cerema 2014-2016) ; les deux sont des guides techniques, pas des revues |
| taxi | 1,0 | définition de l'uvp | | Pas de source séparée ; convention |
| van | 1,0 | aucune | | NON TROUVÉ (point 5) |
| HCM | cité au titre « HCM » | | | NON VÉRIFIÉ : F (FHWA, appn5) est une page web du HCM 2000 simplifié ; HCM non ouvert. Aucune uvp du HCM n'est confirmée ici |

## D. Synthèse

- **Confirmé** : références bibliographiques de Natterer et al. (valeurs 5,5 m, 21 à 26, relues dans le texte HTML), Kaplan-Meier, Cassidy ; Brilon et al. (existence, pas le texte).
- **Nuancé** : 5,5 m est une hypothèse d'auteurs ; 21-26 ne vaut que pour la zone 1 ; 12-14 % est un calcul du protocole ; source = preprint.
- **Contredit ou à signaler** : 1 800 comme maximum (Paris mesure jusqu'à 1 906) ; Kaplan-Meier jugé inadapté à la capacité par deux preprints ; 2RM 0,3 contre 0,5.
- **Non trouvé** : uvp de l'utilitaire léger ; source de la borne ±30 %.
- **Fermé / non extrait** : TAG M3.1 § 8.3, notice de la Ville (pages et seuils), Cerema et Certu (citations), HCM, MATSim.

## Ajout du project-manager (31 déc.) : notice de la Ville, lue en entier dans cette session (PDF de 3 pages, le 29 déc.)
- Point 7, **lu, confirmé**, p. 3, définition de `k` : « Selon la valeur de K, on peut qualifier l'état de trafic au point de mesure : 0 % ≤ K < 15 % Fluide ; 15 % ≤ K < 30 % Pré-saturé ; 30 % ≤ K < 50 % Saturé ; 50 % ≤ K Bloqué ».
- Position des stations, **lu, confirmé**, p. 1, § 1.2 : « Les stations de débit sont moins nombreuses, et généralement implantées entre les principales intersections. » Aucune distance n'est donnée.
- Taux d'occupation, p. 1, § 1.1 : « temps de présence de véhicules sur la boucle en pourcentage d'un intervalle de temps fixe (une heure pour les données fournies) ».
