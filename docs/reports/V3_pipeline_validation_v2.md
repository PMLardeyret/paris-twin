# V3 pipeline : seconde relecture, fichier des voies corrigé (A0-B1) et règle de ū (validator, 2 janv. 2027)

Objet : `voies_generales_v2.parquet` (sha256 07a2ad4d0f964737d574f440c9596f8125cfabad52d9246f772176bf266f8176, recalculé ici, égal à celui du producteur), `pipeline/pipeline/voies_generales.py` et `tests/test_voies_generales.py` (ecc46c7), `P1_voies_generales_v2.md`, l'ajout daté du 2 janv. en fin de `S10_protocole_go_v3_v3.md` (pts 1 et 2), les lignes du DEC-log du 2 janv. Suite de `V3_pipeline_validation_v1.md`. Aucune estimation, aucun comptage, aucune station ni aucun jour tenus, aucun run. Seules lectures : les étiquettes OSM de l'extrait Overpass (celui que lit A0), le réseau, `sensor_edges_v4`, et la liste des stations de calage, obtenue par `feux_reference.stations_admises`. Scripts : `/tmp/claude-1000/s/207771993470/scratchpad/a0/` (`v2.py`, `ecart.py`, `v2b.py`, `v2c.py`, `v2d.py`).

```
VERDICT : SIGNÉ AVEC RÉSERVES (A0-B1 levé ; U-B2 levé)
Bloquants (à corriger avant d'aller plus loin) :
- aucun
Réserves (à documenter dans le mémoire) :
- V3P2-R1 : 4 arêtes (3 ways) corrigées sans aucun indice de contresens réservé, sur des étiquettes
  contradictoires (`oneway=yes` avec des voies `:backward` de circulation générale) ; l'une porte la
  série de calage 4842 (avenue Daumesnil), qui passe de 3 à 1 voie et devient `homogene`.
- V3P2-R2 : 22 arêtes « à part » (18 à la lettre de la règle, 4 de plus par le choix « total absent »)
  gardent leur `lanes` de réseau (BD TOPO sauf une), où la voie à contresens est probablement encore
  comptée ; séries de calage touchées : 430 et 6596 ; secteur : 0.
- V3P2-R3 : la série 427 sort de `homogene` (arête 14676 à 3 voies dans le réseau, `lanes=2` dans OSM,
  hors clause) : c'est un défaut du réseau de base, pas d'A0 v2.
- Erreur de ma v1, corrigée ici : « 107 à 109 » étaient les effectifs de deux critères partiels ;
  leur union fait 122, comme la règle écrite.
Vérifié par moi (commandes relancées, chiffres recalculés) :
- Règle de l'ajout daté réimplémentée sans le code du projet : identité complète avec le v2 sur
  22 594 arêtes (`voies_gen` et `voies_depart`, 0 écart).
- 122 arêtes changent entre v1 et v2, toutes à la baisse, 0 à double sens, 0 écart hors clause ;
  secteur : 11886 seule, 2 → 1 ; 1 284 arêtes sous `lanes`, 1 318 voies retirées ; 59 dans le secteur.
- test_voies_generales : 6 verts ; ruff propre. Règle de ū : 4 puces sur 4 identiques, au caractère
  près, dans l'ajout daté et dans le DEC-log.
Questions qu'un jury poserait sur ce résultat :
- Quand les étiquettes OSM se contredisent (sens unique et deux voies à contresens), laquelle croyez-vous ?
- Combien de voies du réseau viennent de BD TOPO, et y comptez-vous les couloirs à contresens ?
```

## 1. Identité avec le fichier v2 : CONFORME
J'ai réimplémenté la règle de l'ajout daté (pt 2) à partir du seul texte : clause lue sur les étiquettes du way, égalité avec le `lanes` du réseau, départ = `lanes:forward`, sinon `lanes` − `lanes:backward`, permutés pour `oneway=-1`, puis a_bas inchangée, jamais sous 1. Sur les 22 594 arêtes, l'écart est de 0 sur `voies_depart` et de 0 sur `voies_gen`. La clause s'applique à 122 arêtes, et sur les 122 elle réduit bien les voies (aucune clause appliquée sans effet).

## 2. 122 contre 107-109 : l'écart vient de ma v1, et les 122 arêtes sont légitimes
- Ma v1 comptait deux critères partiels : A, `lanes:backward` >= 1 (107 arêtes) ; B, contresens étiqueté et `lanes:forward` < `lanes` (109 arêtes). La règle écrite prend l'union des deux. Recalcul : A est inclus dans les 122, B aussi, et les 122 ne contiennent rien d'autre que A ∪ B (|A ∩ B| = 94, |A ∪ B| = 122). Les 15 arêtes hors de A n'ont pas de `lanes:backward` mais ont `lanes:forward` < `lanes` et un contresens étiqueté (rue de Lyon, rue Saint-Lazare, rue de Châteaudun, rue de la Chapelle, rue Marx Dormoy…).
- Indice de contresens sur les 122 : `oneway:bus|psv|bicycle=no` pour 111, `busway` ou `cycleway` `opposite*` pour 5, `*:oneway=-1` pour 2, **aucun indice pour 4** (V3P2-R1). Ces 4 arêtes sont 18372 et 18373 (way 624127175, avenue Daumesnil : `lanes=3`, `lanes:forward=1`, `lanes:backward=2`, `turn:lanes:backward`, `oneway=yes`) et 21220 et 21221 (ways 1227455302 et 1126371393, rue de Bagnolet, deux sens uniques opposés à `lanes:forward=2`, `lanes:backward=1`). Les étiquettes sont les mêmes dans le PBF du 17 nov. Au sens de la règle écrite (« les voies du sens opposé d'un sens unique ne sont pas des voies de l'arête »), le retrait est légitime, et `lanes:forward` est explicite. La règle ne prend donc pas trop large. C'est l'étiquette `oneway` de ces ways qui est douteuse, et ce défaut est dans le réseau de base.
- Aucun `oneway=-1` n'est touché. Aucune des 122 arêtes ne porte de liste de voies réservées sans suffixe : il n'y a pas de double retrait. Répartition (lanes, départ, voies_gen) : (2, 1, 1) 47 ; (3, 2, 2) 31 ; (4, 3, 2) 17 ; (3, 2, 1) 13 ; (4, 3, 3) 12 ; (3, 1, 1) 2.

## 3. Hors clause et secteur : CONFORME
Hors clause, il n'y a aucun écart entre v1 et v2 ; les arêtes à double sens ne changent pas. Dans le secteur, seule 11886 (sortie, way 66929007) change, de 2 à 1 voies générales. Le secteur compte 59 arêtes sous `lanes`, soit les 58 de S7 plus 11886.

## 4. Séries de calage : les 14 de la v1 sont toutes corrigées, et 2 autres le sont
- Les 14 séries (417, 427, 713, 714, 1586, 1906, 1972, 4348, 4369, 4490, 4877, 6026, 6285, 6479) perdent toutes une voie. Aucune n'est dans le secteur.
- Deux autres séries sont corrigées : 4842 et 5579. Ma v1 ne les comptait pas, à cause du critère B.
  - 5579 (rue de Sèvres, contresens bus étiqueté) passe de 2 à 1 voie et reste non homogène.
  - 4842 (avenue Daumesnil) passe de 3 à 1 voie et devient `homogene` (1, 1, 1). Elle peut donc entrer dans la population de A3 (G2, 30 km/h) sur la foi d'étiquettes contradictoires : c'est V3P2-R1. Son effet sur ĉ_g est d'au plus un rang dans un groupe de 92 séries estimables. À signaler dans S11 avec la série.
- 427 devient non homogène (2, 2, 3) : l'arête 14676 a 3 voies dans le réseau mais `lanes=2` dans OSM, et elle est hors clause (V3P2-R3). Elle sort de la population de A3.

## 5. Les 22 arêtes « comptées à part » : CONFORME, avec réserve
- 18 satisfont la clause, mais le `lanes` du réseau vaut le total OSM plus 1 (source `osm_bdtopo` pour toutes sauf une). C'est le cas exact que la règle écrite laisse inchangé et compte à part.
- 4 arêtes (13276, 13277, 13400, 13401) n'ont pas de `lanes` total mais ont `lanes:backward=1`. Le producteur les compte à part. C'est une lecture défendable de « n'égale pas le total du way », sans effet sur les voies.
- Aucune n'est dans le secteur ; deux séries de calage en touchent une (430, 6596). Sur ces arêtes, la voie à contresens reste probablement comptée (V3P2-R2) : à publier avec leur liste.

## 6. Choix littéraux du producteur : CONFORMES
- Permuter forward et backward pour `oneway=-1` applique « sens lus dans le sens de circulation de l'arête ». 8 arêtes sont concernées ; aucune n'entre dans la clause, donc aucun effet.
- Avec un total du way absent, l'arête reste inchangée : la condition d'égalité n'est pas évaluable, et ne rien changer est la lecture prudente. Seul l'effectif « à part » en dépend (4 arêtes).
- Une étiquette de sens non numérique est ignorée : rien à redire.
- « Sens unique » est pris comme le `oneway` du réseau (13 992 arêtes) : c'est cohérent avec la règle a_bas.

## 7. U-B2 : levé
Les 4 puces de la règle de ū écrite au § 3 de `V3_pipeline_validation_v1.md` se retrouvent à l'identique, au caractère près, au pt 1 de l'ajout daté du 2 janv. et dans la ligne du DEC-log du 2 janv. (project-manager). L'ajout est daté avant tout calcul de ū. Je n'ai trouvé dans `data/processed` aucun fichier `incidence*`, `offre_v3_*`, `sorties_v3*`, `surcharges_v3*` ni `boucles_v3*`. La réserve S10v3-U est fermée par cette inscription.

## L'estimation A peut-elle démarrer ?
**Oui, de mon côté, une fois le § 10.1 pt 3 fait** : `--border-only` a priori, incidence, ū calculé par la règle inscrite, `--signals-audit` pour les γ_e. Aucun bloquant ne reste, ni de la v1 ni de cette relecture. A lit `voies_generales_v2.parquet` (sha ci-dessus) ; le v1 ne sert plus au principal (la sensibilité « sans A0 » reste `voies_gen` = `lanes`). Les réserves V3P2-R1 à R9 ne bloquent pas A ; elles sont à inscrire dans `docs/RESERVES.md` et à rappeler dans S11.
