# S3 validation v2 : déficit du secteur, réponse au refus v1

*Recopié par le project-manager depuis le compte rendu du validator.*

28 déc. 2026, validator. Objet : S3_deficit_v2.md, tools/s3_deficit_v2.py, results/calibration/S3_deficit_v2.json.

VERDICT : SIGNÉ AVEC RÉSERVES

Bloquants : aucun. B1 à B4 levés (parts additives retirées ; (a) plus bornée à 10 % ; conservation vérifiée sur 193 nœuds, médiane −0,06 %, p5-p95 −5,8 / +3,9 % ; 2.7 en mode secteur écarté).

## Réserves
- R1. La part de (a) dépend des sites : sans la rue de Rivoli (fermée aux voitures), facteur 0,90 et part 21 % au lieu de 29 % ; la borne de 88 % vient de ce seul site.
- R2. Dans la source, Boulevard Ney porte les coordonnées de la place de Clichy.
- R3. « 67 % (42-76 %) » sans deux-roues est une part de VP, pas une part du déficit.
- R4. « 90 % du déficit aux entrées » mesuré sur 6 entrées observées, extrapolé aux 32 a priori.
- R5. Le JSON contient encore un bloc « shapley ».
- R6. Appariement 1559/21615 plausible mais non prouvé ; poids environ 4 % de Σ(C−M).
- R7. (b) compare une part journalière en personnes à une part de pointe en véhicules : 34 % est une borne haute.

## Vérifié par le validator
Script relancé (valeurs identiques à 1e-9) ; 16/16 tests S3 ; ruff propre ; (a) 0,8628 (29,0 %), sans Rivoli 0,901 (20,6 %) ; (b) 34 % ; (c) 65 % ; 62 jours de calage, aucune fuite ; licence des compositions incertaine, usage recherche décidé par PM le 9 oct.

## Levier soutenu pour le 8 janv.
(b) par 2.3, puis (a). (c) n'a pas d'outil d'ici le 8 janv. Appariement 1559 en parallèle. Projection multiplicative (hypothèse d'indépendance) : (b) puis (a) portent le secteur de 0,600 à environ 0,83 (−17 %) : un NO-GO en v2 est probable.
