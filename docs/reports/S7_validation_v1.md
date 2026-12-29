# S7 : validation du chiffrage de la piste capacité (v1)

*Recopié (condensé, chiffres inchangés) par le project-manager depuis le compte rendu du validator.*

29 déc. 2026, validator. Commit 2daa859.

VERDICT : **SIGNÉ AVEC RÉSERVES** (chiffres reproduits ; la conclusion étroite tient). B1 et B2 traités par retrait de phrases et correction d'étiquette (règle 15).

- B1. a_haut est une supposition : « au plus 2 % au bon endroit » n'est vrai que pour les corrections sourcées (abc_s800 : 11,5 %).
- B2. Retirées : « la cause n'est pas dans la capacité locale » (non prouvé : un g/C réel de 0,21 à 0,31 suffirait) et « au moins 78 % sans cause chiffrable » (la demande ne charge pas les arcs saturés).
- Débit simulé / observé en pointe sur les séries saturantes (S7_base) : 1548 358/684, 525 355/932, 1558 494/718, 1547 276/577, 4980 146/216, 556 340/427. Les parts (a) à (c) sont des bornes conditionnelles, pas des parts de cause.

## Réserves
R1 configuration non v2 (remesurer avant tout v3) ; R2 dénominateur selon l'agrégation (23,8 % ou 26,7 % observé) ; R3 « au bon endroit » n'est pas une part de Δ ; R4 s appliqué à tout le secteur ; R5 plancher (d) = hypothèse ; R6 pas d'IC entre graines ; R7 règle des voies (sources mélangées, double sens) ; R8 sources (copie tierce, débit moyen ≠ débit de saturation par voie de vert) ; R9 citation de ligne imprécise ; R10 binaire non reconstruit.

## Vérifié
Analyse et run s = 800 reproduits au bit près ; pytest 436 passés, 2 ignorés ; ruff propre ; aucune entrée du GO v2 touchée ; aucun jour ni station tenus lus.
