# S8 — Déclaration des deux mesures d'information (ADR-010 p.34), v1
29 déc. 2026, calibration-scientist. Écrite **avant** le run GO v2 (gelé au commit e2c44c7). Aucun run lu, aucune métrique calculée, `engine/` et `pipeline/` intacts. Les deux mesures n'ont **aucun effet sur le verdict** et sont calculées après lui. Jours : **calage seulement** (`splits_guard`) ; aucun jour ni station retenus. Heures : pointe 8, 9, 17, 18, 19 h, chacune à part.

## (1) Occupation simulée à la position du capteur
**Position des boucles : non publiée.** Vérifié dans `data/SOURCES.md` (l. 8, 12), dans le référentiel (`iu_ac`, nœuds amont/aval, `geo_point_2d`, `geo_shape` : géométrie de l'arc entre deux nœuds, pas de point de boucle) et dans les colonnes horaires (`q`, `k`, `etat_trafic`, sans position). Le code d'appariement (`matching.py`) ne travaille que sur la géométrie de l'arc. Conclusion déjà notée dans S7_capacite_v1 l. 44. `geo_point_2d` est un point de l'arc, pas la boucle (hypothèse non vérifiée) : il n'est pas utilisé.
**Règle (hypothèse étiquetée `position_boucle_hypothese`, sans source) :** d = distance en amont de la ligne d'arrêt du nœud aval de l'arc Ville, le long de la chaîne des arêtes notées de la série (de l'aval vers l'amont). **Quatre positions déclarées, rapportées côte à côte : d = 20, 40 et 80 m, et d = L/2 (milieu de l'arc Ville).** Aucune n'est désignée comme principale. Choisir après coup un d par série serait un ajustement sur l'observé : c'est interdit.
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

## (2) Partage du vert des plans de référence contre Webster sur les débits observés
**Plans :** `feux_secteur_refA_v3` (plancher piéton), gelés pour le GO v2. **Axes observés :** les phases dont une arête entrante porte une série du GO notée en calage.
**Formule (Webster à cycle imposé) :**
- y_i = q_i / (voies_i × s), avec s = `saturation_flow_vphgpl` = 1 800 véh/h/voie (params.toml l. 211) ;
- q_i = moyenne horaire sur les jours de calage, **pour chaque heure de pointe** ;
- g_i^W = (C − L) × y_i / Σ_j y_j, avec C = 90 s et L = les interverts du plan.
**Branches conflictuelles non observées :**
- **Principal** : seuls les carrefours dont toutes les phases critiques sont observées.
- **Secondaire** : carrefours à au moins deux phases observées, en rapport g_i/g_j du plan contre y_i/y_j.
- Les carrefours à une seule phase observée sont exclus (aucun y conflictuel indépendant). Les y simulés ou de classe ne sont pas utilisés.
**Métriques, par heure :**
- Δ = g_i^plan/C − g_i^W/C, en points de g/C : moyenne signée, médiane, |Δ| moyen et maximum ;
- degré de saturation x_i = y_i × C / g_i^plan, et part des phases à x > 0,9 ;
- effectifs de carrefours et de phases dans chaque sous-ensemble.
**Circularité, dite honnêtement :**
- Les verts de A sont déjà Webster à C = 90 s, avec y tirés des débits de calage (max des moyennes de pointe, même s, mêmes voies ; S2_feux_v1 l. 10 et 94). Δ mesure donc surtout l'écart du plan à **sa propre recette** : passage du maximum de pointe à chaque heure, plancher piéton et vert minimal, et dénominateur Σy gonflé par les y simulés ou de classe des branches non observées (133 phases sur 184).
- La mesure ne dit **rien** de la ressemblance aux plans réels de la Ville, ni de s. Elle ne peut pas servir de cause indépendante à l'écart d'états (24 % contre 4 %).
- Un test non circulaire exigerait les timings de la DVD. Les jours retenus restent interdits avant l'étape 7 : ils ne sont pas utilisés.
