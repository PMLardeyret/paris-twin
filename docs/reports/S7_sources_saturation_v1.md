# S7 — Débit de saturation effectif des carrefours à feux : sources (v1, 29/12/2026)

Tâche ADR-010 p.32b. Complète `docs/reports/sources_feux_v1.md` §d. Aucun paramètre modifié.

Niveau de lecture : **LUE** = page affichée et lue ; **SEC** = valeur rapportée par la source lue mais tirée d'un autre document non ouvert ; **NON VÉRIFIÉ** = source non ouverte. Aucun « résumé » seul n'est retenu. Ce sont des guides et rapports techniques, sans revue à comité de lecture : aucun ne compte dans les références académiques de l'outline.

## Sources

| Clé | Document, éditeur, année | URL | Pages citées |
|---|---|---|---|
| A | Cerema (DTer Méditerranée), *Durée des cycles et capacité des carrefours à feux : la phase de conception et l'épreuve du terrain*, fiche n° 02. En-tête « avril 2015 », pied de page « octobre 2016 » | https://www.cerema.fr/fr/system/files?file=documents%2F2020%2F08%2Fnote_synthese_debit_saturation_2016_cle0fdb2b.pdf | pages du PDF (1-4) |
| B | Cerema (DTer Méditerranée), *Évaluation de la capacité aux feux. Retour d'observations en France*, octobre 2016 | https://www.cerema.fr/fr/system/files/documents/2017/10/cerema_pcitcv_oct2016_evaluation_capacite_feux_en_France_cle168c91.pdf | pagination n/40 |
| C | Cerema (DTer Méditerranée), *Impact du cycle de feux sur la capacité, l'acceptabilité de l'attente aux feux et la sécurité*, rapport d'étape phase 1, décembre 2014 | https://www.cerema.fr/system/files/documents/2020/08/impact_cycle_sur_capacite_acceptabilite_securite_cle86bbc4.pdf | pagination n/77 |
| D | Certu, *Carrefours urbains. Guide*, mise à jour 2010 (juin 2010), ISBN 978-2-11-098922-2. Lu sur une **copie hébergée par un tiers** | https://www.mayotte-bum.fr/app/uploads/2023/06/Guide-des-carrefours-urbains.pdf | pages imprimées (annexe : pages du PDF, décalage d'environ 1) |
| E | Métropole de Lyon, *Guide de conception des carrefours à feux*, v1, juillet 2023 | https://labdesespacespublics.grandlyon.com/app/uploads/2024/01/Guide-de-conception-des-carrefours-a-feux_v1b_compressed-1.pdf | aucune valeur de saturation |
| F | FHWA, manuel HPMS, page « appn5 » (simplification du HCM 2000) | https://www.fhwa.dot.gov/ohim/hpmsmanl/appn5.cfm | page web, sans pagination ; lue via un extracteur automatique |

## 1. Valeur de base

| Valeur | Unité | Source, page | Lecture |
|---|---|---|---|
| 1 800 (« dans de bonnes conditions de fonctionnement »), voie de référence de 3 m | uvpd/h de vert/voie | D p.158 ; D p.159, p.164 | LUE |
| 1 800, « valeur théorique usuelle », soit 1 véhicule toutes les 2 s | véh/h | A p.1 ; B p.5 | LUE |
| Île-de-France et Paris : 1 800 d'usage, parfois jusqu'à 2 000 (« à vérifier sur données terrain ») ; 2 200 sur voies rapides parisiennes | véh/h | C p.31, p.57 | LUE (enquête auprès des gestionnaires) |
| 1 900 (base HCM 2000) | uvp/h/voie | F | SEC (HCM non ouvert) |

## 2. Valeurs observées (effectives)

**Par environnement** (A p.4 tableau 2 ; B p.35 tableau 28 ; LUE), en véh/h par voie :

| Environnement | Débit moyen | Débit maximal atteignable | Valeur utilisée par les gestionnaires |
|---|---|---|---|
| Peu urbain, voies larges, 50 km/h et plus | 1 800-1 600 | 2 000-1 800 | 1 800-2 200 (voies rapides urbaines) |
| Urbain, voie large, bonne visibilité, 50 km/h | 1 400-1 200 | 1 600-1 400 | 1 600-1 500 |
| Très urbain, approche < 50 km/h, milieu perturbé | 1 200-800 | 1 600-1 200 | 1 200-900 |

C p.50 : le milieu urbain peut abaisser la valeur à 1 300 ou 1 200 véh/h (LUE).

**Île-de-France, carrefours étudiés** (B p.18 ; LUE), uvpd/h, maximum / moyenne hors perturbation : tourne-à-gauche 1 700-1 600 / 1 100-900 ; tout droit 1 600-1 400 / 1 200-900 ; tout droit et tourne-à-droite 1 200-1 100 / 900-800.

**Paris, Grands Boulevards** (C p.34-35, p.59-61 ; boucles à 80 m en amont, juin 2013 ; LUE), véh/h de vert par voie, maximum observé : 1 427 (1 voie) ; 1 383, 1 683, 1 835, 1 906 (2 voies, quatre plages à vert 23/26/32/37 s). Moyenne des 10 plus fortes heures (2 voies) : 1 288 à 1 827. Conclusion du rapport (p.35) : 1 800 « est atteinte », et reste « à priori une valeur haute » sur une voie à 50 km/h à feux. Limites : un seul site, débit horaire ramené au vert par le rapport C/vert, pas de mesure des intervalles au démarrage.

**Aix-en-Provence** (C p.42-44 ; LUE) : 1 720 (périurbain), 1 190 (urbain, rampe), 1 300 véh/h (dense).

## 3. Abattements

| Facteur | Valeur sourcée | Source, page | Lecture |
|---|---|---|---|
| Tourne-à-gauche / à-droite, 90° | coefficient 1,1 (débit divisé par 1,1) | D p.156 | LUE |
| Giration difficile (angle aigu) | 1,2 | D p.156 | LUE |
| Tournant non prioritaire, piétons nombreux (plus d'environ 250 piétons/h) | « 1,3 ou plus » | D p.156 | LUE |
| Tournant non prioritaire contre un flux véhicules, stockage insuffisant | 1,1 à 1,7 ; seulement si la gêne est réelle | D p.156-157 | LUE |
| Tourne-à-droite dédié mesuré, peu urbain | environ 1,3 | C p.49 | LUE |
| Tourne-à-gauche protégé / tourne-à-droite (HCM simplifié) | facteurs 0,95 / 0,85 | F | SEC |
| Poids lourds, bus | 1 PL ou bus = 2 uvp ; articulé 3 (D). Mesures PL : 1,7 à 2,5 (C) | D p.156 ; C p.47-48 | LUE |
| Deux-roues | 0,3 uvp (D) ou 0,5 uvp (A, B) | D p.156 ; A p.1 ; B p.5 | LUE |
| Arrêt de bus, stationnement, livraisons | **aucun coefficient générique français trouvé** | | |
| Largeur de voie (2,50 à 3,50 m) | **aucun abattement chiffré** ; D p.77 donne les largeurs seulement | D p.77 | LUE |
| Type de zone (HCM simplifié) | facteur 0,991 en urbain (pondération HPMS des valeurs centre-ville et hors centre), 1,0 en rural | F | SEC |

**Pertes de capacité observées, propres à un site** (A p.2 ; B p.32 tableau 26 ; LUE) : part des cycles perturbés / perte de capacité.

| Perturbation | Cycles | Perte |
|---|---|---|
| Piétons, site très urbain | 23 % | 1 % |
| Véhicules d'urgence | 4 % | négligeable |
| Blocage par l'aval | 7 % | 4 % (23 véh/h) |
| Stationnement, blocage aval et arrêt de bus, cumulés | 20 % | 10 % (50 véh/h) |
| Évacuation des tourne-à-gauche | 35 % | 6 % (43 véh/h) |
| Carrefour aval saturé | 7 % | 1 % |

Ces cas ne sont pas des facteurs transférables. B p.18 rapporte par ailleurs des écarts entre capacité théorique et maximum observé de 5 à 40 % selon le mouvement et le site.

## 4. Stockage entre carrefours

- 1 uvp = 5 m de stockage ; longueur de voie L = 5 × d × r (d : demande en uvp/s ; r : durée du rouge) (D p.110, p.158 ; LUE).
- Stocker 2 à 3 véhicules tournant à gauche « ne présente en général pas trop de difficulté » ; moins de 150 uvp/h compatible, plus de 250 critique (D p.106 ; LUE).
- **Aucune règle chiffrée d'interdistance ni de blocage entre carrefours rapprochés** dans A à E. C signale seulement, pour Nîmes, qu'une faible interdistance abaisse le débit, sans valeur.

## 5. Contradictions

1. Deux-roues : 0,3 uvp (Certu 2010) contre 0,5 (Cerema 2014-2016).
2. Coefficient tournant maximal : 1,2 cité par B p.10 d'après le Certu, « 1,3 ou plus » (A p.1, D p.156), jusqu'à 1,7 en cas de stockage insuffisant (D).
3. Valeur unique de 1 800 (Certu, pratique parisienne) contre 800 à 1 400 en moyenne observée en urbain (Cerema). Les deux ne mesurent pas la même chose : conditions favorables d'un côté, débit moyen perturbations comprises de l'autre.
4. Paris : les maxima à 2 voies dépassent 1 800 (1 906), la voie unique plafonne à 1 427.
5. Fiche A : « avril 2015 » en en-tête, « octobre 2016 » en pied de page.

## 6. Pour la piste (b) : portée et lacunes

- Sourcé pour une valeur effective urbaine sous 1 800 : A p.4 et C p.50. Le choix d'une valeur dépend de la classe attribuée à chaque approche, qu'aucune source lue ne définit par un critère mesurable dans OSM.
- Un abattement par fourchette ne doit pas se cumuler avec des coefficients de tournant ou de perturbation : les débits moyens observés les contiennent déjà (lecture du documentaliste, pas une phrase des sources).
- Les valeurs de A-C sont en véh/h d'un trafic mélangé, celles de D en uvpd/h : à ne pas mélanger.
- Non ouverts (**NON VÉRIFIÉ**) : Certu, *Guide de conception des carrefours à feux* ; HCM (les valeurs de F viennent du HCM 2000 simplifié pour HPMS, équations non lues).
- F fixe les facteurs bus et piétons à 1,0 : elle ne source aucun abattement pour eux.
