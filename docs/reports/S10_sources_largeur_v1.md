# S10 — Source de la définition de `largeur_de_chaussee` (BD TOPO, tronçon de route) — v1

Date : 2027-01-02. Besoin : réserve S10-V3-R4 / V3P2 B2 (protocole § 5.5).

## Édition du dépôt
`data/SOURCES.md` l. 19 : BD TOPO V3, millésime 2026-09-15 (annoncé par le WFS), téléchargé le 2026-11-21, couche `troncon_de_route`, dép. 75.

## Source consultée (documentation officielle IGN en ligne)
- Titre : « Tronçon de route - Documentation BDTopo (édition de décembre 2026) », IGN, site BDTopo explorer.
- URL : https://bdtopoexplorer.ign.fr/troncon_de_route (lue le 2027-01-02, deux lectures concordantes).
- Écart d'édition : le document est de décembre 2026, le millésime du dépôt est de septembre 2026 (environ 3 mois d'écart). Les versions du PDF « descriptif de contenu » n'ont pas pu être lues (voir plus bas). Page : aucune (page web), donc pas de n° de page ; à compléter si le PDF est ouvert.

## (1) Définition, citations exactes de la page
- « Représente la largeur de la chaussée, d'accotement à accotement. »
- « En ville, elle représente la largeur mesurée de trottoir à trottoir. »
- « Cette valeur, indicative, a été mesurée ou estimée sur le terrain ou sur orthophotos dans une partie des cas, » (suite) « et est calculée d'après le nombre de voies dans les cas restants. »

## (2) Ce que cela mesure, type, valeurs particulières
- Type : « Décimal (5,1) » ; nom PostgreSQL `largeur_de_chaussee`, Shapefile `LARGEUR`. Schéma WFS du dépôt (https://data.geopf.fr/wfs/ows, DescribeFeatureType) : `xsd:double`, optionnel, nillable, sans annotation.
- Contrainte : « Valeur non obligatoire. » Contrôles qualité : tronçon fictif = Vrai implique « 0,0 » ; nombre de voies = « 0 » implique largeur « 0 » ; nombre de voies « Sans objet » implique « sans valeur ».
- Par nature : renseignée pour bretelle, rond-point, route à 1 ou 2 chaussées (facultative pour importance 6) ; vide (sauf partenariat) pour chemin et route empierrée ; « 0,0 » pour bac ou liaison maritime ; vide pour sentier et escalier.
- En ville : de trottoir à trottoir (donc bord à bord de la chaussée dans Paris).

## (3) Obtention
Explicite : valeur « indicative », mesurée ou estimée (terrain ou orthophotos) pour une partie des tronçons, sinon calculée à partir du nombre de voies. La part de chaque cas n'est pas donnée. Conséquence : dans les « cas restants », la largeur est fonction du nombre de voies, donc le contrôle de vraisemblance largeur / voies est circulaire pour ces tronçons (à signaler au protocole).

## (4) Ce que la documentation ne dit PAS
- Unité (le mètre est implicite, non écrit) ; précision et arrondi (non indiqués sur cette page).
- Stationnement, bandes cyclables, couloirs de bus : aucune mention (lecture de la section de l'attribut ; les 34 000 derniers caractères de la page n'ont pas été lus). Rien ne dit s'ils sont dans la largeur trottoir à trottoir ; en ville, la lettre de la définition les inclut probablement, mais c'est une inférence, non sourcée.
- Le barème « nombre de voies vers largeur » du calcul par défaut.

## Non vérifié / non obtenu
- Le PDF « BD TOPO Version 3.5 Descriptif de contenu » (https://data.geopf.fr/annexes/ressources/documentation/DC_BDTOPO_3-5.pdf) et « Thème Transport » (https://data.geopf.fr/annexes/ressources/documentation/DC_BDTOPO_Transport.pdf) sont téléchargeables, mais illisibles par les outils disponibles (flux compressés, pas de pdftotext). Les URL geoservices.ign.fr (DC_BDTOPO_3-3, 3-4, Transport 2022) redirigent vers cartes.gouv.fr : non lues.
- Secondaire, NON VÉRIFIÉ (résumé de moteur de recherche sur la v3.0) : « arrondie au demi-mètre ». À ne pas citer avant lecture du PDF v3.0 ou v3.5.
