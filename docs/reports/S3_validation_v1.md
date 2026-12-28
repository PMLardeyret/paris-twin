# S3 validation v1 : décomposition du déficit (sprint GO2, étape 1)

*Recopié par le project-manager depuis le compte rendu du validator (écriture bloquée par guard-bash, faux positif).*

28 déc. 2026, validator. Objet : `docs/reports/S3_deficit_v1.md`, `tools/s3_deficit.py`, `results/calibration/S3_deficit_v1.json`, DEC-log.

VERDICT : REFUSÉ (le tableau d'attribution et l'ordre recommandé ; les mesures 1 à 6 sont reproduites et exactes)

## Bloquants
- **B1. Parts non identifiables.** Le Shapley est juste (29,5 / 60,2 / 10,3 %) mais partage le déficit entre un contrefactuel sourcé (b) et une borne arbitraire (c) : le plus court chemin en longueur n'est pas un modèle d'itinéraire. Une sensibilité ne se décompose pas en part d'une cause.
- **B2. « (a) ≤ 10 % » n'est pas une borne** : résidu conditionnel et raisonnement circulaire (le facteur 2,356 est calé sur la somme Paris). PROGRAMME l. 41 déclenche 2.4 si (a) domine : la porte est refermée sans preuve.
- **B3. « 90 % à la frontière » contredit par le moteur** : les 6 entrées observées reçoivent déjà le débit observé (9 136 véhicules contre 9 228) ; les 7 séries à 3 arêtes au plus d'une entrée ont un M/C de 0,536, contre 0,628 pour les 20 autres. Vérifier la conservation entre ces entrées et ces séries avant toute attribution.
- **B4. « 2.7 d'abord » contredit le rapport** : l'effet (c) est un ré-routage de tout Paris, alors que 2.7 tourne en mode secteur ; Paris entier est en blocage.

## Réserves
- R1. Run Paris en blocage complet (arrivées plafonnées à environ 160 000 dès 10 h) : bloquante avant 4.2.
- R2. 73 % est une part journalière appliquée à une part de pointe : (b) surestimé ; commentaire du transit faux ; constante codée dans tools/.
- R3. Médiane M/C AON de Paris 0,588, sous celle du secteur (0,627) : le « Paris ≈ 1 » ne tient qu'en somme.
- R4. Données ouvertes de composition non cherchées (CALAGE_RESEARCH l. 75).
- R5. Transit comparé entre zones de tailles différentes.
- R6. Parts de Shapley non écrites par le script.

## Ce que les preuves soutiennent
Répartition radiale dans tout Paris (centre sous-chargé, couronne surchargée). (b) est la seule cause ancrée sur une source externe (≤ 34 % seule, borne haute). (c) est plausible sans amplitude. (a) ni bornée ni exclue.

## Vérifié par le validator
pytest 384 passés, 2 ignorés ; ruff propre ; script relancé (mêmes valeurs à 1e-16). Aucune fuite (62 jours, 27 séries, 6 entrées dans le périmètre de calage).

## Questions du jury
- Pourquoi attribuer 60 % à une affectation que personne ne défend comme modèle ?
- Si les entrées observées sont justes et les séries voisines à 0,54, où sont passés les véhicules ?
- Pourquoi le jumeau de Paris entier est-il bloqué à 10 h ?
