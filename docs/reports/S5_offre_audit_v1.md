# S5 : audit de l'offre du secteur, états observés contre v/c simulé (v1)

P-sprint-GO3, point (1) ; ADR-010 p.23. **Audit seulement : aucun réglage, aucun run de simulation, aucun critère changé.** Tous les chiffres sont calculés ici, sauf mention.

## Provenance

- Script : `tools/s5_audit_offre.py` (sha256/16 `489fbf7a308ec70c`), test `tests/test_s5_audit_offre.py` (7 tests verts, ruff propre). Sortie JSON idempotente (deux exécutions, même sha256/16 `b08a5e6821034b2e`). Elle est hors du dépôt (consigne : fichiers limités), à régénérer :
  `cd pipeline && uv run python ../tools/s5_audit_offre.py --run ../results/sim/S2_go/edges_hourly.parquet --phases <audit.csv> --out <json>`.
- `<audit.csv>` : plans de feux reconstruits par le moteur, sortie statique de `engine/target/release/cli --network data/processed/network_paris_v12c_v3.parquet --nodes … --intersections data/processed/intersections_v12c.parquet --params data/processed/params.json --signals-audit <audit.csv> --out <inutilisé>`. Pas de demande, donc pas de simulation. Binaire sha256/16 `143448c093566aaa`, CSV sha256/16 `4a34469ab8ff4aee` (5 059 approches, 2 126 plans).
- Run : `results/sim/S2_go/edges_hourly.parquet` (sha256/16 `05b577f2bc1cd56d`, 10 graines). Plan du run : `feux_secteur_refA_v1.parquet` (`be83478f3d286547`, lu dans `cmd_run_go.sh`). s = 1 800 véh/h de vert par voie (`params.json`).
- Périmètre : 62 jours de calage et séries de calage du secteur (`splits_guard.calage_scope` et `score_scope`, jumelles des tenues retirées). Ce sont les mêmes séries que `calib_report --go-secteur` : 27 séries mesurées, 76 arêtes notées (`sensor_edges_v4`). Pointe : 8-9 h et 17-19 h. L'occupation observée est la colonne `k` (en %) ; 3 séries (550, 1554, 6207) n'en publient pas, il reste donc 24 séries pour les états.

## 1. Le secteur observé sature-t-il en pointe ? Oui, sur cinq séries

| Pointe, calage | n | fluide < 15 % | pré-saturé 15-30 % | saturé 30-50 % | bloqué > 50 % |
|---|---|---|---|---|---|
| Observé, heures-capteurs-jours | 6 147 | 76,2 % | 13,1 % | 6,5 % | 4,1 % |
| Observé, moyenne des jours (définition du GO v1) | 120 | 73,3 % | 19,2 % | 6,7 % | 0,8 % |
| Simulé S2_go, moyenne des graines | 125 | 96,0 % | 4,0 % | 0 % | 0 % |

- **Part non fluide par heure** (observé, jours) : 8 h 25,5 % ; 9 h 32,9 % ; 17 h 21,1 % ; 18 h 20,2 % ; 19 h 19,2 %. Au total, 10,6 % des heures sont saturées ou bloquées. La moyenne des jours écrase le bloqué : 0,8 % contre 4,1 %.
- **Occupation simulée** : 0,187 au maximum, sur les séries notées.
- **Contrôle croisé** : la colonne `etat_trafic` de la Ville (codes 1 à 4, mode horaire) donne exactement les mêmes effectifs que nos seuils : 4 686 / 807 / 399 / 255. Les seuils du CLAUDE.md sont donc ceux du codage de la Ville.
- **Séries qui saturent** (part non fluide en pointe, jours de calage) : 1548 : 99,6 % ; 1558 : 83,4 % ; 4980 : 71,9 % ; 525 : 65,7 % ; 556 : 44,4 % ; 1334 et 6208 : 36 %. Les 17 autres sont sous 25 %.

## 2. v/c : reproduction, erreurs, recalcul

- **Reproduction** de `tools/go_diagnostic.py` : médiane 0,086, max 0,572, 0 arête-heure > 0,9 (380 arêtes-heures). Le chiffre publié est 0,084 sur 390 : l'écart vient du passage de `sensor_edges` v3 à v4 (78 arêtes, puis 76).
- **Erreurs relevées** :
  1. **Le dénominateur « 174 des 530 »** (GO_provisoire_v1 l. 268, consigne « g/C = 1 sur 356/530 »). 174/530 est la couverture du plan A sur tout le secteur noté. Or le v/c porte sur les 76 arêtes des séries notées, dont **29 seulement** ont un g/C dans le plan. Le g/C = 1 a donc été appliqué à 47/76 arêtes (62 %), pas à 356/530.
  2. **Ligne d'arrêt en aval ignorée.** Sur ces 47 arêtes, 18 ont leur ligne d'arrêt à 1, 2 ou 3 arêtes en aval, sans bifurcation (13, 4 et 1 arêtes) : leur capacité est celle de cette approche, pas g/C = 1. Les 29 autres atteignent une bifurcation sans feu ; g/C = 1 y est légitime (section courante). La capacité d'un carrefour à priorité n'est pas modélisée, donc pas vérifiable ici.
  3. **Plan par défaut de `go_diagnostic.py`.** Il est passé de v1 à v3 au commit `224bcde`, après le GO v1, alors que le run S2_go a tourné sur v1. Un nouveau diagnostic de S2_go doit passer `--plans …refA_v1.parquet`. Effet sur la médiane : 0,085 (v1) contre 0,086 (v3).
  4. **Max sur les phases au lieu de la somme** : sans effet. Aucune approche n'est servie par deux phases dans A v1 ou v3.
- **Recalcul.** Le g/C est celui de l'approche qui contrôle l'arête : plan du run sur ses 92 nœuds, plan reconstruit ailleurs. Le débit est celui de cette approche ; capacité = s × voies × g/C.
  - v/c simulé : **médiane 0,094**, p90 0,228, max 0,565, 0 arête-heure > 0,9.
  - g/C de contrôle : médiane 0,811, p10 0,649.
  - Conclusion : **l'arithmétique du 0,08 était juste à 0,01 près**.
- **Ce qui est faux, c'est la lecture.** GO v1 § 1 dit : « l'offre ne limite pas le débit… ce GO juge la demande, pas le moteur ». Rapportée à la même capacité, la demande OBSERVÉE donne :
  - un v/c médian de **0,17** (moyenne des jours), p90 0,38 par jour, et 4 heures-jours sur 6 762 au-dessus de 0,9 (max 1,01) ;
  - pourtant, 23,8 % des heures observées ne sont pas fluides.
  - Les heures observées saturées ont un v/c médian de 0,21 et les heures bloquées de 0,13 : c'est la branche congestionnée du diagramme fondamental, à faible débit.
  - **Même avec une demande exacte, le modèle resterait fluide** : le v/c simulé passerait d'environ 0,09 à environ 0,17. L'offre n'est pas validée, et le test des états échouerait à demande juste.

## 3. Débit de saturation et voies

- **Capacité apparente observée.** Débit horaire par voie pendant les heures non fluides (1 455 heures-jours) : médiane 251 véh/h, p90 403, max 669. Sur l'ensemble des séries, le P95 horaire par voie a une médiane de 271 véh/h, contre s × g/C = 1 460 dans le modèle au g/C médian.
- **s apparent sur les séries saturées** (P95 par voie / g/C de contrôle, borne basse si la série est limitée par la demande ou par une remontée de file) :

| Série | s apparent (véh/h de vert/voie) | s du modèle / s apparent |
|---|---|---|
| 1548 | 621 | 2,9 |
| 1558 | 606 | 3,0 |
| 525 | 458 | 3,9 |
| 556 | 319 | 5,6 |
| 4980 | 200 | 9,0 |

  Cela concorde avec S2_offre_v1 : médiane observée de 362 véh/h/voie, occupation critique du modèle de 26,8 % contre 12-15 % attendus (Natterer et al. 2024, `docs/CALAGE_RESEARCH.md` l. 143).
- **Voies** (76 arêtes notées) :
  - Source des voies : OSM 52, OSM et BD TOPO 16, BD TOPO 3, règle « 1 voie » 5.
  - `lanes` est supérieur à l'OSM d'avant V1.2c sur **19 arêtes** (25 %), et jamais inférieur.
  - Sur les 75 arêtes appariées, la BD TOPO diffère de l'OSM sur 31 (41 %).
  - Séries concernées : 1558 (2 voies contre 1 dans OSM), 1547, 5024, 1324, 1325 (2 contre 1), 529 et 1248 (3 contre 2).
  - Sur les 33 approches de contrôle : 7 ont plus de voies que dans OSM.
  - `lanes` ne distingue ni les voies réservées ni le stationnement. V1_2c_v2 l. 31 note que la BD TOPO compte peut-être les voies de stationnement ou de bus.
- **Causes probables**, non séparables avec des boucles seules :
  - a) voies réservées ou de stationnement comptées ;
  - b) frictions absentes du moteur (livraisons, bus, piétons aux tourne-à-gauche) ;
  - c) remontées de file depuis l'aval ;
  - d) définition de l'occupation : moyenne uniforme sur l'arête dans le moteur, alors qu'une boucle placée dans la zone de file la voit (GO v1 l. 212, à confirmer par sim-engineer).

## Conséquences (sans réglage)

1. **Les leviers du GO v2 sont trop étroits.** Corriger la demande (2.3, 2.4, 2.7) ne suffira pas pour les états et l'occupation : sans correction de l'offre, le simulé restera fluide.
2. **La condition d'ADR-010 p.17 n'est pas remplie.** Elle demande que des carrefours saturent en pointe. C'est vrai à l'observé (cinq séries) mais faux au simulé (0 % saturé) : en l'état, le repli ne peut pas annoncer de gains.
3. **Corriger l'offre est une décision de PM.** Il faudrait toucher à s, `params.toml` (fichier verrouillé), ou appliquer des multiplicateurs de voies ou de capacité par classe (`CALAGE_RESEARCH` l. 131). Rien n'est appliqué ici.
