# G5b v1 — Sources de comptage : A4 Est, périphérique, cordon de Paris

Date : 2026-11-20. Pages ouvertes via WebFetch ; aucun jeu de données téléchargé (seule une notice PDF l'a été, hors `data/raw/`). Les outils MCP datagouv n'étaient pas disponibles dans cette session. V = page ouverte ; NV = non vérifié.

## Sources retenues

| # | Producteur | URL | Couverture | Granularité | Période | Licence | Format | Accès | Statut |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Ville de Paris, DVD, PC Lutèce | https://opendata.paris.fr/explore/dataset/comptages-routiers-permanents-historique/ ; fiche data.gouv https://www.data.gouv.fr/datasets/comptage-routier-historique-donnees-trafic-issues-des-capteurs-permanents-1 | « plus de 3000 tronçons de voies » de Paris ; périphérique **non cité** sur les pages | Horaire : débit (véhicules/h) et taux d'occupation ; horodatage de fin de période | « depuis 2010 jusqu'à l'année A-1 » ; fiche mise à jour 16 fév. 2026 (2025 probable, à confirmer fichier par fichier : 21 ressources non détaillées) | ODbL (data.gouv) ; opendata.paris.fr : non précisée sur la page | zip, csv, json, pdf ; référentiel géographique EPSG:2154, jointure sur `iu_ac` | Libre | V (couverture de 2025 à confirmer) |
| 2 | Ville de Paris, idem | https://opendata.paris.fr/explore/dataset/comptages-routiers-permanents/information/ | idem, 13 mois glissants J-1 | horaire | glissant | non précisée | non précisé | Libre | V |
| 3 | Ville de Paris, DVD | https://www.data.gouv.fr/datasets/circulation-boulevard-peripherique-et-paris-intra-muros | « Paris intra-muros et boulevard périphérique », indicateurs de circulation | non précisée (jeu de 2 petits fichiers : 3,8 et 11,7 Ko, donc agrégé) | depuis 2019 ; dernière mise à jour 9 nov. 2022, fréquence non respectée | ODbL | csv, json | Libre | V ; trop agrégé pour un calage horaire |
| 4 | État, DiRIF (ministère de la Transition écologique) | https://www.data.gouv.fr/datasets/comptages-2008-2011-reseau-routier-national-dile-de-france | Réseau DiRIF (voies rapides urbaines, routes nationales à fort trafic), par station | Moyenne annuelle, mensuelles, annuelles par tranche horaire (profils, pas séries horaires) | Titre 2008-2011 ; description : 2008-2013 ; couverture « non renseignée » ; fiche mise à jour 20 août 2026 | Licence Ouverte | xls (3,8 Mo) | Libre | V ; **pas 2025**, contradiction titre 2008-2011 / description 2008-2013 / date de mise à jour 2026 |
| 5 | État, PAN transport.data.gouv.fr | https://www.data.gouv.fr/datasets/626113a9e7a3010e25422e7f | RRN non concédé ; trafic qualifié autour de 21 agglomérations dont Paris Île-de-France | Débit/h, vitesse, état, mise à jour toutes les 6 min | Temps réel ; **aucun historique annoncé** | Licence Ouverte 2.0 | DATEX II (XML), CSV référentiel des points | Libre, sans identifiant | V ; utile seulement si on archive en continu (hors périmètre 2025) |
| 6 | Cerema, plateforme AVATAR | https://www.data.gouv.fr/datasets/6756b5d8b860bca4a985e633 ; avatar.cerema.fr | Gestionnaires routiers (État, départements, métropoles, communes) ; « 11 gestionnaires » non nommés | Points de mesure, débit ; agrégation non précisée | non précisée ; fiche mise à jour 23 juil. 2025 | « License Not Specified » sur la fiche ; pied de page : Licence Ouverte 2.0 | API + téléchargement par point | Libre ; compte Orion pour l'API | V ; **DiRIF et Ville de Paris non confirmés parmi les 11 gestionnaires** |
| 7 | Bison Futé / DiRIF (Sytadin) | https://www.bison-fute.gouv.fr/donnees-sur-le-rrn.html ; https://www.dir.ile-de-france.developpement-durable.gouv.fr/sytadin-m570.html | RRN non concédé IDF | Vitesse et débit toutes les 6 min ; baromètres mensuels Sytadin | Temps réel ; baromètre fév. 2025 cité par la recherche | Licence Ouverte 2.0 (état non concédé) ; Action b/c : conditions restrictives (directive STI) | DATEX II | Libre ou restreint | V partiel ; l'accès aux séries historiques horaires SIREDO n'est pas établi |

## Points par cible
- **A4 Est (Porte de Bercy / Gravelle / Vincennes)** : station DiRIF/SIREDO probable (réseau non concédé intra-A86), mais **le statut de la section n'est pas établi par une source** (la recherche a seulement établi que Sanef est concessionnaire de l'A4 plus à l'est, Bussy-Saint-Georges, et que le Pont de Nogent/RN486 touche l'A4). Source 4 : profils anciens uniquement. Série horaire 2025 : **non trouvée en accès libre** ; à demander à la DiRIF (SIREDO). Piste secondaire : Sytadin/AVATAR (non confirmé).
- **Périphérique** : la Ville le cite dans le jeu 3 (agrégé) ; le jeu horaire 1-2 ne cite pas le périphérique : filtrer le référentiel géographique des arcs pour vérifier. Le périphérique est géré par la Ville de Paris (bilan des déplacements ; 2023 : trafic −2,1 %, vitesse moyenne 34,1 km/h, d'après la page paris.fr via recherche, non ouverte). À vérifier sur le référentiel.
- **Cordon d'entrée** : aucun jeu dédié trouvé. Reconstitution possible à partir des stations Ville (intra-muros, jeu 1), DiRIF (voies d'accès) et du périphérique ; lacune de couverture aux portes.

## Contradictions et réserves
- Fiche DiRIF : titre 2008-2011, description 2008-2013, mise à jour 2026 ; aucune donnée récente n'est annoncée.
- Fiche Ville : licence ODbL sur data.gouv, non précisée sur opendata.paris.fr.
- Fiche AVATAR : licence non spécifiée sur la fiche, Licence Ouverte 2.0 en pied de page.
- Notice du jeu Paris (PDF, 3 p., 7 juin 2019) téléchargée mais illisible par l'outil : définition des champs (`iu_ac`, `iu_nd`, qualité) non lue.
- La fiche data.gouv « Trafic moyen journalier annuel » (https://www.data.gouv.fr/datasets/trafic-moyen-journalier-annuel) est un jeu du Département de la Lozère : hors sujet, à ne pas utiliser.

## Lacunes et suites
1. Demander à la DiRIF les séries horaires SIREDO 2025 (A4, accès Paris), et confirmer le statut concédé/non concédé de l'A4 Bercy-Joinville.
2. Confirmer la présence de 2025 dans les ressources du jeu Ville de Paris, et identifier les arcs du périphérique (référentiel `iu_ac`).
3. Vérifier si AVATAR héberge la DiRIF ou la Ville.
4. Cordon : pas de source directe ; passer par le plan de contrôle large.
5. Comptage par concessionnaires (Sanef) : non cherché.
