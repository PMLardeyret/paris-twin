# ADR-011 : run de nuit du 29 déc. (décision PM, [P-nuit-29dec])

## Contexte
GO v2 gelé, run le 4 janv. PM demande d'avancer pendant la nuit sur des travaux des phases suivantes (règle 17 : hors phase courante).

## Décision
Branche `nuit-29dec`, **sans fusion dans `main` sans PM**. Dans l'ordre : (1) incertitude sur la demande (≥ 5 graines de demande × 10 graines moteur), outil et tests sur cas de test ; (2) performance secteur à frontière figée, 1 à 20 cœurs, projection h-cœur de l'AG niveau 1 ; (3) squelette AG niveau 1, test de vérité Webster sur carrefour isolé, fumée secteur « non interprétable » ; (4) s'il reste du temps, diagnostic et correctif du blocage de Paris, sans fusion.
Interdits : rien qui calcule, lise ou modifie le GO v2 gelé (protocole, entrées, sorties) ; aucune nouvelle dépendance ; aucun fichier verrouillé. `validator` sur (1) et sur le test de Webster seulement.

## Conséquences
- Copie de travail `.usine/nuit` : les données gitignorées, dont les entrées gelées, n'y sont pas ; `engine/target` propre (le binaire gelé n'est pas recompilé).
- Les fichiers listés au § 2 du protocole GO v2 et `results/sim/S6_bordure_v2/` ne sont ni ouverts ni copiés. La performance utilise des versions antérieures ou reconstruites depuis `data/raw/`.
