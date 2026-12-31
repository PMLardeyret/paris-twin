# P4N4 : blocage de Paris en dynamique (portes de l'est), essai contrôlé et correctif proposé (v1)

sim-engineer, 30 déc. 2026, branche `nuit-29dec` (ADR-011, étape 4). Fiche EXP-024, écrite et commitée avant le run (`6ecf144`), avenant avant les graines 2 et 3 (`7af3c2e`). **Correctif PROPOSÉ, non fusionné** (décision 5 : correction officielle après le 19 janv.). Non relu par le validator.
HORS GO v2 : aucune entrée gelée n'est ouverte. Entrées P4N2 (`docs/reports/P4N2_perf_secteur_v1.md`), demande NON gelée `demand/provisional_couches_p4n2_s20261229.parquet` (`58d30b91…1547`). **Demande provisoire : aucun chiffre n'est un résultat de trafic** ; seuls comptent les contrastes entre runs à entrées identiques.

## Ce qui a changé (code)
- `twin_core::sim::NodeRules` (champ `SimConfig::node_rules`), options CLI `--origin-yield` et `--merge-priority`, désactivées par défaut (`NodeRules::OFF`) :
  - `origin_yield` : sur une arête d'origine, une place libérée pendant le pas est d'abord réservée aux têtes amont prêtes bloquées par cette arête pendant ce pas (sortie d'un lieu non ouvert à la circulation publique : cède le passage, Code de la route art. R415-9) ;
  - `merge_priority` : arêtes entrantes servies par classe de voie décroissante (`highway`, bretelle = classe − 1), puis voies, puis indice, sans tirage aléatoire.
- Provenance : clé `node_rules` écrite seulement si une règle est active (JSON inchangé sinon).
- Tests : `sim::tests::p4n4_*` (3 tests unitaires des deux règles) et `truth::p4n4_regles_de_noeud_conservation_determinisme_t5` (tests 1, 4, 5 avec les deux règles actives).
- Outils : `tools/p4n4_blocage.sh` (lanceur), `tools/p4n4_demandes.py` (demandes de diagnostic), `tools/p4n4_table.py` (tableau, `results/p4n4/table.json`).

## Protocole
- Paris entier, routage à vide, sans `--assign`, départs 6-10 h, vidange 0,5 h, 20 fils.
- Carrefours `p4n2/intersections_v12c`, tous `reconstructed` : sans `--signal-plans`, comme S5.
- Demandes de diagnostic, écrites dans le scratchpad, jamais de calage :
  - `sans_bois` : sans les trajets dont la zone d'origine ou de destination est P03, P14, P32, P36 ou P37, soit 163 318 trajets sur 1 380 290 (11,8 % ; `f1c81212…7ff9`) ;
  - `alea_meme_n` : même nombre de trajets retirés au hasard, graine 1 (`da81b667…6d78`).
- Témoin bit à bit : binaire de `0136c2d` (`engine/target/p4n4_ref/`).

## Résultats (fin de l'heure 9, 9 h 59 ; « coincés » = véhicules distincts touchés par la règle des 300 s)
| Run | Demande | Option | Graines | Injectés | Arrivés | Coincés | Premier anneau |
|---|---|---|---|---|---|---|---|
| R0 (`0136c2d`) | base | — | 1 | 257 500 | 145 717 | 9 409 | 7:51 (64 arêtes : Daumesnil, Gravelle, Saint-Maurice) |
| R1 | base | — | 1 / 2 / 3 | 257 500 | 145 717 / 145 326 / 145 075 | 9 409 / 9 482 / 9 228 | 7:51 / 7:48 / 8:02 |
| R2 | base | yield | 1 | 257 500 | 145 773 | 10 080 | 7:50 |
| R3 | base | prio | 1 | 257 500 | 135 288 | 10 435 | 8:16 |
| R4 | base | les deux | 1 / 2 / 3 | 257 500 | 134 507 (×3) | 10 120 (×3) | 8:13 (×3) |
| R5 | sans_bois | — | 1 / 2 / 3 | 227 021 | 196 087 / 196 226 / 196 015 | 1 184 / 1 277 / 1 406 | 9:23 / 9:25 / 9:25 (Malesherbes ; porte d'Italie) |
| R6 | alea_meme_n | — | 1 / 2 / 3 | 227 159 | 141 530 / 140 885 / 141 050 | 8 049 / 7 763 / 8 296 | 8:03 / 7:49 / 7:50 (bois) |
| R7 | sans_bois | les deux | 1 / 2 / 3 | 227 021 | 175 540 (×3) | 6 215 (×3) | 8:23 (×3 ; porte de La Chapelle, bd Ney) |
| R8 | sans_bois | yield | 1 | 227 021 | 196 322 | 1 037 | 9:34 |
| R9 | sans_bois | prio | 1 | 227 021 | 175 744 | 6 338 | 8:29 |

Conservation (injectés = arrivés + en cours, à chaque heure) : tenue dans les 20 runs.

## Verdicts (règles de la fiche)
- **B, bit à bit : tenu.**
  - Paris entier : Parquet R0 = R1 = `85d068b6…0e64`, et `rings.csv` identiques.
  - Secteur à frontière figée (6-20 h + 1 h) : Parquet `335cea80…` identique entre `0136c2d` et HEAD sans option ; c'est la référence P4N2.
- **H-dem (demande des portes du bois) : NON DÉMONTRÉE au seuil écrit**, de peu.
  - Coincés(R5) / coincés(R1) = 0,126 / 0,135 / 0,152 : au-dessus du seuil de 0,10 sur les trois graines.
  - Le témoin de volume tient : R6 / R1 = 0,86 / 0,82 / 0,90, soit ≥ 0,50.
  - Le retrait ciblé retire 85 à 87 % des coincés. À volume retiré égal, il donne environ 55 000 arrivées de plus que le retrait au hasard.
  - Le blocage restant de R5 naît ailleurs, à 9 h 23-9 h 25 : boulevard Malesherbes et porte d'Italie (avenue de Fontainebleau). C'est le foyer secondaire de S5.
- **H-prio (modèle de nœud) : NON DÉMONTRÉE**, pour chacune des deux options.
  - `origin_yield` est sans effet : +7 % de coincés sur la base (graine 1), −12 % sur sans_bois (R8), premier anneau retardé de 11 min. Le mécanisme proposé par S5 (H-prio, 2e partie : les entrées d'origine prennent la place avant les têtes amont) n'entretient pas le blocage de façon mesurable.
  - `merge_priority` a l'effet contraire de celui attendu :
    - sur la base, le premier anneau est retardé de 25 min (R3) et de 11 à 25 min (R4), sous le seuil de 30 min ; les coincés augmentent de 7 à 11 % et les arrivées baissent de 7,7 % ;
    - sur sans_bois (R7, R9), les coincés sont multipliés par 4,4 à 5,4 et le premier anneau arrive environ 1 h plus tôt, porte de La Chapelle.
- **Correctif recommandable : NON.** H-prio n'est pas démontrée, et `merge_priority` fait perdre plus de 1 % des arrivées. Les deux options restent désactivées par défaut : ce sont des outils de diagnostic, pas une correction.

## Ce qui reste
- La seule cause soutenue par un essai contrôlé est la demande des portes du bois, et elle ne passe pas le seuil écrit. La correction correspondante est C1 de S5 : demande a priori, donc data-engineer et calibration-scientist, sur autorisation de PM.
- Aucun correctif du moteur testé ici ne traite le foyer secondaire (Malesherbes, porte d'Italie).
- La piste moteur suivante est C3 de S5 : Webster des plans `reconstructed` recalculé sur les flux. Elle n'est pas testée.

## Temps (20 fils, un run à la fois)
- Paris entier, 6-10 h + 0,5 h, demande de base (régime bloqué) : 7,5 s par heure simulée, sans option (R0 comme HEAD) comme avec les deux options.
- Paris entier, demande sans_bois : 2,7 s par heure simulée sans option, 3,2 s avec les deux.
- Secteur, 6-20 h + 1 h : 0,23 s par heure simulée sans option, 0,22 s avec les deux.
- Total : 23 runs, environ 10 min de mur.

## À relire (validator)
1. **Les deux options suppriment l'aléa du moteur.** Avec `merge_priority`, l'ordre de service au nœud, seul tirage aléatoire de la dynamique à demande figée (sans `--redraw`), disparaît. Les graines 1, 2 et 3 donnent alors des sorties identiques (R4, R7), et toute IC sur graines serait dégénérée. Un correctif devrait tirer au hasard entre branches de même rang.
2. **`merge_priority` contredit la règle du périphérique.** Les rangs `highway` donnent la priorité à l'anneau sur les bretelles, alors que les véhicules entrants y ont la priorité (priorité à droite). L'aggravation à la porte de La Chapelle pourrait en venir : à vérifier.
3. **H-dem manque le seuil de 0,10 de peu** (0,126 à 0,152). La lecture est « non démontrée au seuil écrit », pas « réfutée ».
4. **Construction des deux demandes de diagnostic.**
   - `sans_bois` retire les trajets dont l'origine OU la destination est dans le bois, comme S5.
   - `alea_meme_n` retire le même nombre de trajets sur la journée. Sur 6-10 h, il en reste 227 159, contre 227 021 pour `sans_bois`.
5. **Réservation d'`origin_yield`.** Elle compte une place par tête bloquée, pour un seul pas. Si la tête manque ensuite de crédit, la place est perdue pour l'origine pendant ce pas.
6. **Noms du premier anneau.** Ils viennent de la colonne `name` de `network_paris_v12c_v2`. Le zonage n'a pas été refait.
