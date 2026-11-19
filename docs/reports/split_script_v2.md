# Script de proposition des splits — v2 (2026-11-20)

Correction du refus du validator (`docs/reports/V1.6-ctrl_validation_v1.md`, point 5, bloquant B5 : fuite spatiale entre plis). Agent : calibration-scientist. La v1 (`split_script_v1.md`) reste intacte.
Statut : **proposition**. Le fichier de splits verrouillé n'a été ni lu ni écrit ; PM le recopie.

## Commande et sorties

```
cd pipeline
uv run python ../tools/make_splits.py            # --out, --seed, --proc en option
```

- `results/split_proposal/splits_proposal.json` — SHA-256 `81c98a9f0ad49a5bf4db11a19ad1d935ea1a6f10223bb6022262bf3fe4ad8c7c`
- `results/split_proposal/splits_proposal_resume.md` — SHA-256 `e2680d377bdf92998cfc2bd18f27903b222af51b34b7f9a83535d502008e9e80`
- Graine 20261120, inchangée. Deux exécutions successives : code de sortie 0, hashes identiques (calculé ici).
- Hachées dans `entrees_sha256` : `sensor_edges.parquet`, `counts.parquet` et `network_paris.parquet` (nouvelle entrée).

## Ce qui change

- **Jours** : rien. Les lots sont identiques à ceux de la v1 (comparaison des deux JSON, calculé ici), car le flux aléatoire des jours est séparé de celui des stations.
- **Stations** : les plis sont tirés par groupes, plus station par station. Deux stations `usable` sont liées si :
  - (a) elles portent une même arête du simulateur ;
  - (b) elles portent des arêtes inverses (u,v)/(v,u) ;
  - (c) deux de leurs milieux d'arête (point à mi-longueur de `geom_xy`, Lambert 93) sont à 100 m ou moins. Le seuil vient du validator (B5).

  Un groupe est une composante connexe des liens, et il entre entier dans un seul pli. Affectation gloutonne : les groupes, du plus grand au plus petit (hasard entre tailles égales), vont chacun au pli le moins rempli puis le moins chargé dans leurs strates.
- **Quartiles de débit** : ils servent seulement à équilibrer les plis, jamais de cible ni de critère. C'est déclaré dans l'en-tête du script et dans le JSON (`stations.usage_quartiles`).
- **Format** : clés lues par `pipeline/splits_guard.py` inchangées (`jours.*`, `stations.plis`, `stations.plis_tenus_a_l_ecart` = « choix PM »). Deux clés descriptives sont ajoutées : `usage_quartiles` et `regle_groupes`.
- `verifier` lève désormais une erreur si deux stations liées sont dans deux plis différents.

## Fuite avant / après (calculé ici, mêmes fonctions appliquées au JSON v1 et au JSON v2)

| Mesure | v1 | v2 |
|---|---|---|
| Paires sur une même arête : dans deux plis / total | 66 / 73 | 0 / 73 |
| Paires en sens opposé : dans deux plis / total | 140 / 159 | 0 / 159 |
| Paires à 100 m ou moins (au moins un couple de milieux d'arête) : dans deux plis / total | 876 / 981 | 0 / 981 |
| Stations ayant une voisine ≤ 100 m dans un autre pli | 711 / 876 | 0 / 876 |
| Distance minimale à une station d'un autre pli : minimum ; 10e centile ; médiane | 0 ; 0 ; 26 m | 101 ; 116 ; 206 m |

Les chiffres v1 de 66/73 et 140/159 sont ceux du validator. Pour la proximité, le validator compte 412 stations : il ne prend que la plus proche voisine, avec un milieu par station. Ma mesure (711) compte tous les milieux d'arête de chaque station : elle couvre aussi la sienne.

## Équilibre des plis v2 (calculé ici)

- 297 groupes ; 143 singletons ; plus grand groupe : 29 stations.
- Tailles de plis : 87 à 88 stations.
- Strates : 21 à 23 stations par quartile et par pli.
- Débit moyen par pli : 327,9 à 391,8 véh/h, contre 353,6 à 371,6 en v1. L'équilibre est moins fin, c'est le prix des groupes.
- Détail : `splits_proposal_resume.md`.

## Tests

- `tests/test_make_splits.py` : 13 tests verts. Nouveaux tests :
  - liens synthétiques (même arête, sens opposés, 50 m) ;
  - groupes jamais coupés ;
  - `verifier` détecte une fuite ;
  - **aucune fuite sur les données réelles** (sauté si `data/processed` est absent, comme en CI).
- `ruff check` et `ruff format --check` propres sur les deux fichiers.
- Suite complète : 125 réussis, 3 en échec, tous dans des fichiers qu'un autre agent est en train de modifier (`calib_report.py`, `splits_guard.py`, `test_demand_provisional.py::test_garde_fou_splits`). Aucun ne concerne ce script.

## Limites et points ouverts

1. Il reste de la proximité entre 100 et 200 m : 420 stations ont une station d'un autre pli à 200 m ou moins. Monter le seuil agrandirait les composantes, ce qui n'a pas été testé au-delà de 100 m. La décision revient à PM et au validator.
2. Points v1 toujours ouverts :
   - 2025-05-15 n'a aucune donnée `usable` et tombe en réserve ;
   - le choix des plis tenus à l'écart revient à PM ;
   - aucun jour de validation en février.
