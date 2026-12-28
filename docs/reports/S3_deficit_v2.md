# S3 déficit v2 : déficit M/C du secteur, ce qui est sourcé, ce qui est sensibilité, ce qui n'est pas identifiable (remplace la répartition en parts de v1, refusée)
28 déc. 2026, calibration-scientist. Sans verdict, rien de réglé. Scripts : `tools/s3_deficit.py` (v1) et `tools/s3_deficit_v2.py`, testés. Sortie : `results/calibration/S3_deficit_v2.json` (sha256/16 `552c30366cd2c948`). Périmètre : jours et stations de calage seuls ; 27 séries ; pointe 8, 9, 17, 18, 19 h ; Σ M / Σ C du moteur secteur = 0,600 ; AON = affectation tout-ou-rien à vide. Chiffres calculés ici, sauf mention.

**B3 : les 7 séries proches des entrées observées (run S2_go).**
- **Conservation** : pas de défaut. Sur 193 nœuds intérieurs, l'écart sortant/entrant a une médiane de −0,06 % (p5-p95 : −5,8 / +3,9 %, origines et destinations comprises).
- **Les véhicules restent sur l'axe** : 86 à 98 % continuent tout droit (Réaumur, Sébastopol). Les rues parallèles reçoivent ≤ 78 véh/h simulés et ≤ 96 a priori : aucune fuite.
- **Le résultat de v1 (GEH 17,7 % près des entrées) vient du choix des séries, pas d'un bug.** Pour 5 des 7 séries, le C de l'entrée observée ne représente que 0,28 à 0,53 du C de la série : ces séries sont alimentées surtout par des entrées a priori.
  - 524 (Sébastopol) est elle-même sur une arête d'entrée a priori (19475 : 290 véh/h injectés, contre C = 1 016).
  - Seules 556 (0,80) et 1341 (1,95) dépendent surtout de leur entrée.
- **Appariement suspect, non prouvé, non corrigé** : entrée 21615 (station 1559, boulevard de Magenta).
  - L'observé (C = 199) est inférieur à la moitié de l'a priori (487 en AON ; 435 véh/h en réserve).
  - Environ 240 véh/h a priori restent donc hors du secteur (« réserve non injectée », `frozen.rs`).
  - Juste en aval, la série 1558, sur le même boulevard, mesure C = 718 avec un Hausdorff de 17,6 m.
  - Hypothèse : 1559 ne voit qu'une partie de la chaussée.

**B1/B2 : chaque cause, sans part additive.**

| Cause | Sourcé (borne) | Sensibilité | Non identifiable |
|---|---|---|---|
| (a) couches manquantes (la demande est 100 % `car`, une seule source, 0 trajet porte-porte : aucun transit) | Compositions 2022, pointe, 14 sites hors périphérique (`data/raw/compositions`, licence INCERTAINE) : voitures particulières = 54 % des motorisés, de 34 à 63 % selon le site. Les 4 sites les plus proches, à 1,0-3,0 km, en font 47 %. Le facteur secteur/Paris vaut donc 0,86 (0,64-0,94 selon le site), soit **12 à 88 % du log du déficit** (estimation centrale 29 %). Il n'est ni borné à 10 %, ni exclu. | Sans les deux-roues motorisés, si les boucles ne les voient pas (inconnu, CALAGE_RESEARCH) : 67 % (42-76 %). | Aucun site dans le 10e. Transit : rien de sourcé pour ce secteur (MRAe : Paris Centre seulement). |
| (b) répartition : 86,6 % d'échanges avec une porte, sur la journée comme en pointe, contre 73 % publiés (EGT 2018-2020, journée, transit exclu des deux côtés) | Ramener la demande à 73 % porte le rapport secteur/Paris de 0,601 à 0,715, soit **34 %** du log. | La part EGT est journalière et en personnes, appliquée ici à la pointe et en véhicules. | La répartition à l'intérieur d'un arrondissement (tirage des nœuds). |
| (c) itinéraires | aucune source | Au plus court en longueur : 0,836, soit **65 %** du log. | Le vrai coût de chemin : ni le coût à vide ni la longueur ne sont validés. |

Avec (b) et (c) ensemble, le rapport vaut 0,949. Les causes se recouvrent : 34 + 65 + (a) dépasse 100 %. Le Shapley de v1 (29 / 60 / ≤ 10) est retiré.

**R3.** La somme pour Paris, à 1,007, est portée par les stations extérieures (quartiles 1,18 et 1,69). En médiane M/C, Paris est à 0,588 en AON et le secteur à 0,627 : le secteur n'est pas en dessous de la station parisienne typique. Le déficit relève du centre et de la dispersion, il n'est pas propre au secteur.

**B4 : quel outil agit sur quoi.**
- **2.7 dans le secteur** (bordure figée) ne peut pas corriger le déficit. Il ne touche que le facteur intérieur/frontière (0,95), soit moins de 10 % du log. 90 % du déficit est déjà présent aux entrées (a priori/observé = 0,64), et les 32 entrées a priori portent 60 % des entrées.
- **Leviers possibles** :
  - (c) : le routage à l'échelle de Paris qui produit la découpe (CLI, sim-engineer). Le run Paris dynamique se bloque ; seul un routage statique est utilisable aujourd'hui.
  - (b) : 2.3.
  - (a) : 2.4, avec une composition centrale.
  - L'appariement de l'entrée 1559 relève du data-engineer ; la règle de bordure (ADR-010 p.20) relève de PM.
