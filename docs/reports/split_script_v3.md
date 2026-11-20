# Script de splits v3 (2026-11-20) : décisions PM F3 (v2 intacte)

Changements dans `tools/make_splits.py` (format du JSON inchangé ; clés ajoutées : `jours_exclus`, `rayon_voisinage_m`, `notes`) :
- **Seuil de voisinage 200 m** (décision PM F3) au lieu de 100 m. Les liens deviennent `meme_arete`, `sens_opposes`, `voisines_200m`.
- **2025-05-15 retiré des jours** (aucune donnée `usable` ce jour-là, décision PM F3). L'exclusion est dans le script de splits ; la règle commune `jours_retenus` n'est pas modifiée (la demande en tient compte via le garde-fou une fois le split en place).
- **Attribution corrigée** : en v2, le seuil de 100 m était attribué au validator (l. 30 et 78). C'est faux : le validator avait relevé la fuite spatiale (B5) sans fixer de seuil ; 100 m était un choix de l'agent. v2 non réécrit, cette note la corrige.
- **Note de couverture** (dans le JSON, `notes`, et le résumé) : « aucun jour de validation en février, septembre ». Février était connu ; septembre s'y ajoute avec le nouveau tirage (0 jour de validation, 5 en réserve).

## Résultats (graine 20261120, sorties dans `results/split_proposal/`)
- SHA-256 du JSON : `61b3de5b94b409d1e503123d808b70c87cb718c5af0c98159cf7c8210f2f7b45`.
- Reproductibilité : deux exécutions, fichiers identiques octet pour octet (`cmp`).
- Jours : calage 62, validation 21, réserve 20 (103 jours) ; aucun jour retenu sans donnée.
- Stations : 10 plis de 87-88 stations ; **115 groupes** de stations liées (41 isolées), **taille maximale 60**.
- Non-fuite à 200 m : paires liées dans deux plis = 0 (meme_arete 73, sens_opposes 159, voisines_200m 1 776) ; stations ayant un voisin à 200 m ou moins dans un autre pli = 0. Test `test_aucune_fuite_sur_les_donnees_reelles` passé à 200 m.

## Limites
- Groupe de 60 stations (réseau dense) : un pli tenu à l'écart peut porter un groupe de cette taille ; l'équilibre de strates est moins fin qu'à 100 m (plis de 87-88 stations, 17-28 par strate).
- Quartiles de débit calculés sur les 103 jours (usage d'équilibrage seulement).
- Le choix du pli tenu à l'écart reste à PM.
