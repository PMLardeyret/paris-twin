# S8 — Déclaration des deux mesures d'information (ADR-010 p.34, p.36-38), v2
29 déc. 2026, calibration-scientist ; v2 du même jour par le project-manager (décisions PM : hypothèse principale de position, abandon de la mesure (2)). La v1 est conservée. Écrite **avant** le run GO v2 (gelé au commit e2c44c7). Aucun run lu, aucune métrique calculée, `engine/` et `pipeline/` intacts. Les deux mesures n'ont **aucun effet sur le verdict** et sont calculées après lui. Jours : **calage seulement** (`splits_guard`) ; aucun jour ni station retenus. Heures : pointe 8, 9, 17, 18, 19 h, chacune à part.

## (1) Occupation simulée à la position du capteur
**Position des boucles : non publiée.** Vérifié dans `data/SOURCES.md` (l. 8, 12), dans le référentiel (`iu_ac`, nœuds amont/aval, `geo_point_2d`, `geo_shape` : géométrie de l'arc entre deux nœuds, pas de point de boucle) et dans les colonnes horaires (`q`, `k`, `etat_trafic`, sans position). Le code d'appariement (`matching.py`) ne travaille que sur la géométrie de l'arc. Conclusion déjà notée dans S7_capacite_v1 l. 44. `geo_point_2d` est un point de l'arc, pas la boucle (hypothèse non vérifiée) : il n'est pas utilisé.
**Règle (hypothèse étiquetée `position_boucle_hypothese`, sans source) :** d = distance en amont de la ligne d'arrêt du nœud aval de l'arc Ville, le long de la chaîne des arêtes notées de la série (de l'aval vers l'amont).
- **Principale (PM, avant le run) : d = 40 m.** Elle seule porte la lecture de la mesure.
- **Sensibilités, sans verdict : d = 20 m, 80 m et L/2** (milieu de l'arc Ville).
- **Chaîne plus courte que d :** d est ramené à la longueur de la chaîne ; les séries concernées sont comptées et listées (choix technique).
- **Source contraire cherchée :** la notice des capteurs de la Ville (7 juin 2019, lue en entier) ne donne aucune distance. Elle dit (p. 1) que les stations de débit sont « généralement implantées entre les principales intersections » : cela ne fixe pas d et ne départage pas 40 m de L/2.
- Aucun d n'est choisi ou changé après lecture d'un résultat.
**« La file atteint la boucle » :**
- L'arrière de la file à l'arrêt, par voie, vaut n_arrêt × 7,5 m / voies (stockage à 7,5 m, PERF.md l. 148). Il est prolongé sur l'arête amont quand l'arête aval est pleine.
- Il dépasse d pendant une part Q(d) de l'heure. La file atteint la boucle dans l'heure si Q(d) ≥ 5 %, soit 180 s (seuil déclaré ici, non sourcé). Q(d) est publié en distribution.
- Un véhicule est à l'arrêt s'il est dans la file de l'arête avec `earliest_exit_s` ≤ t (ordre FIFO de `sim.rs`).
**Occupation de boucle virtuelle :** k_b(d) = Q(d) × 5,5/7,5 + q_voie × 5,5 / v_mouvement × (1 − Q(d)). Longueur effective 5,5 m (Natterer et al. 2024). Le plafond 0,73 est le même que pour l'arête (PERF.md l. 166).
**Séries :** les 27 séries du GO réduites à celles qui ont `k` > 0, avec la même liste et les mêmes exclusions que S6_protocole_go_v2_v2 § 1bis (l. 22).
**Comparaison** (pour chaque d, avec la même mécanique que § 1bis) :
- états à 4 classes via `calib_report.etat` sur (a) les heures-capteurs-jours et (b) la moyenne des jours par (série, heure) ;
- matrice de confusion, part bien classée, rappel des non fluides, fausses alarmes, kappa, référence « toujours fluide » ;
- en plus, l'accord entre « file atteint la boucle » et « observé non fluide », en rappel et en précision ;
- la ligne « occupation moyenne d'arête » de § 1bis reste à côté, comme témoin.
**À produire par le moteur** (demande à `sim-engineer`, plus tard, hors run gelé) : une option `--virtual-loops` (fichier : série, chaîne d'arêtes de l'aval vers l'amont, voies, liste de d). Sortie par (série, d, heure, graine) :
Q(d), k_b(d), débit et vitesse au passage de d ; par arête notée, moyenne temporelle et maximum de n_arrêt par voie. Déterministe et testé (file imposée → Q connu).
**Sur le run GO v2 lui-même** (sans changer le moteur) : on publie une **borne haute** étiquetée `proxy_stock`. Elle tient pour atteinte la boucle à d quand `storage_fill` × L ≥ d. Ce proxy compte aussi les véhicules en mouvement et la moyenne horaire masque les cycles.

## (2) Partage du vert contre Webster : abandonnée (PM, 29 déc.)
Comparaison circulaire (les plans de référence sont déjà du Webster sur les débits de calage) : non calculée. Le détail reste en v1.
