# M5 : diagnostic de l'anneau de 42 arêtes (Bercy / Poniatowski / Charenton), v1

debugger, 2026-11-21. Lecture seule : aucun fichier de `engine/`, `data/params.toml`, splits, `data/field/` modifié. Expériences dans le scratchpad (hors dépôt), binaire `engine/target/release/cli.exe` inchangé.
**Statut : cause partielle (voir « Prouvé » / « Non prouvé »). Rapport mis à jour en fin de run des expériences (section Expériences).**

## Les 42 arêtes et leur cycle (prouvé, `rings.csv` graine 1, t = 26 400 s, identique aux graines 2 et 3)
Ordre du cycle (chaînage `v` → `u` vérifié 42/42), boucle physique d'environ 3,5 km :
périphérique extérieur (5622 trunk_link, 18628, 4342, 8875, 8873 : 4 voies, trunk) → 4904 trunk_link → avenue de Gravelle (8697 [1 voie, stockage 3], 13600, 21249) → avenue de la Porte de Charenton (21282, 1786, 1788, 14049, 20579) → 5994 rue de Charenton → boulevard Poniatowski (9027, 10317, 10289, 14205, 14202, 12125, 17810) → rue Robert-Etlin (1099, 16287, 8702, 15760) → quai de Bercy (12122, 14178, 18602, 6911, 20956, 12124, 22274, 4340, 14179, 14181, 18604, 15759, 14176) → trunk_link (4341, 19261, 19953) → retour 5622.
Classes : 5 trunk, 8 trunk/primary_link, 22 primary, 2 secondary, 3 tertiary, 1 unclassified ; voies 1 à 4, toutes `lanes_source = osm`, `bdtopo_voies` cohérent (2-4) ou absent ; stockage de 3,4 à 199 véhicules ; capacité = 0,5 véh/s par voie (1 800 véh/h/voie).

## Ce qui n'empêche PAS la règle du coincé (prouvé, `edges_hourly.parquet`)
- La règle agit : de 8 h à 12 h, chacune des 42 arêtes a exactement 12 passages « coincé » par heure, soit 1 véhicule toutes les 300 s (`stuck_time_s` = 300). Le débit par arête tombe à 12-70 véh/h, vitesse 0,03-0,3 km/h.
- Ce n'est donc pas une règle qui « ne débloque pas » : c'est un débit de déblocage de 1 véh / 300 s / arête, voulu par le code (`sim.rs` l. 739-747 : passage forcé ou rotation seulement si la tête est bloquée depuis ≥ 300 s, `blocked_since` remis à zéro à chaque sortie). Les entrées (fusions, origines, `waiting`) refont le plein plus vite (ordre de 100 à 1 000 véh/h) : l'anneau se reforme à chaque trou. Une seule arête (4904) passe par la rotation (12 rotations au rouge/h) ; les 41 autres par passage forcé S+1.
- Le blocage n'est pas limité à l'anneau : sur toute la ville, 3,55 M sorties d'arête à 7 h, 0,13 M à 13 h, 13-15 k à 14-19 h ; coincés 8 000-12 000 par heure en fin de journée.

## Expériences minimales (graine 1, départs 5-8 h + 15 min, `--assign --max-iterations 1`, mêmes entrées que M5)
| Run | Demande | Anneau (relevés/60, max) h 7 / h 8 | En route fin h 7 |
|---|---|---|---|
| A | V1.7 v2 | 55 / 42 ; 15 / 42 | 54 035 |
| D | V1.6 (`provisional.parquet`) | 12 / 42 ; 12 / 42 | 27 103 |

Résultat D : **l'anneau de 42 arêtes se forme aussi avec la demande V1.6** dès qu'on part de 5 h (même taille, 42). L'hypothèse (a) « demande seule » est donc infirmée comme cause d'amorçage : la demande V1.7 le fait apparaître plus tôt et plus longtemps (55 relevés contre 12), elle ne le crée pas. Le « 0/60 » de M3 vient du départ à 8 h sans préchauffe (pas de remplissage préalable).
Suite du tableau des runs :

| Run | Demande | Anneau h 7 / h 8 | En route fin h 7 |
|---|---|---|---|
| B | V1.7, entrants des 8 portes les plus proches de Charenton (P05, P33, P24, P32, P31, P09, P38, P16) × 0,7 avant 11 h | 4 / 42 ; 15 / 42 | 44 846 |
| C | V1.7, tous les entrants (origine P*) × 0,7 avant 11 h | 11 / 42 ; 15 / 42 | 27 828 |

Résultat B/C : la demande module l'anneau (B : 55 -> 4 relevés à 7 h) mais ne le supprime pas, même à un volume comparable à V1.6. Même anneau de 42 arêtes dans les 4 variantes. Runs E (tout × 0,7) et B2 (× 0,5) : non exploités, inutiles à la conclusion.

## Conclusion
- Prouvé : (a) la demande n'est pas la cause de la formation (V1.6 la reproduit ; entrants × 0,7 ne la supprime pas), seulement un amplificateur. (c) La règle 300 s agit, mais à 1 véh / 300 s / arête, très en dessous des fusions qui refont le plein : l'interblocage circulaire n'est pas résorbé, il dure jusqu'à la fin du run.
- Non prouvé : pourquoi ce cycle précis (boucle physique avec liens 1 voie, stockage 3 à 8, fusions) s'amorce ; le lien avec le blocage généralisé de l'après-midi (probablement le même mécanisme ailleurs, 12 000 coincés/h) ; l'effet des arêtes (b), non testé (exigerait un autre réseau, hors lecture seule).
- Biais M3 vs M5 : M3 part à 8 h sans préchauffe, ce qui masquait l'anneau.

## Correctifs proposés (non appliqués ; moteur et paramètres verrouillés pour ce diagnostic)
1. Moteur : dès que `find_cycle` trouve un cycle de files pleines dont toutes les têtes sont bloquées depuis une durée courte (ex. 30 s), faire tourner le cycle entier sans attendre 300 s (la rotation est déjà codée). Test de non-régression : anneau synthétique de 3 arêtes avec fusions entrantes continues, il doit se vider.
2. À défaut, paramètre `engine.stuck_time_s` de 300 à 60 s (décision PM), à mesurer en 5-8 h sur A et D avant tout run de journée.
3. Garde-fou : avant un run de journée, refuser si un anneau d'au moins 10 arêtes dure plus de 15 min.
4. Piste réseau à confirmer : stockage et capacité des liens 1 voie 8697 (3 véh.), 19953, 18602, 12124 de la boucle.
