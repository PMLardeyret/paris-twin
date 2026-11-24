# ADR-001 — Périmètres simulé, calé et optimisé

- **Statut** : accepté par PM (12 oct. 2026)
- **Contexte** : un secteur simulé seul a des entrées figées ; si l'optimisation le rend plus fluide, le trafic extérieur ne peut pas y affluer et l'adaptation des conducteurs, objet du mémoire, disparaît. Caler finement tout Paris est impossible : timings des feux inconnus hors des carrefours relevés (60-80 au maximum).

## Décision
| Périmètre | Étendue | Feux | Calage | Rôle |
|---|---|---|---|---|
| Simulé | Paris intra-muros + périphérique ; trajets externes injectés aux ~35 portes | Webster par classe de voie hors secteur | Contrôle large, ~1 400 stations | Décor dynamique, reports d'itinéraire |
| Calé strictement | Secteur d'étude (fenêtre ~1,5 km) | Relevés sur le terrain | Critères du CLAUDE.md | Validation |
| Optimisé, niveau 1 | Secteur, variables par carrefour (~150) | — | — | Résultat principal |
| Optimisé, niveau 2 | Paris, politique à 20-30 paramètres | — | — | Exploratoire ; promu si timings DVD reçus |

- Fitness toujours évaluée sur Paris entier (temps perdu total).
- AG niveau 1 à frontière figée, puis top 50 rejoué en Paris entier avec adaptation : **l'écart est le résultat central**.

## Conséquences
- Moteur conçu pour le graphe complet dès le départ (structures, performance).
- Porte de calage du secteur avec flux de bordure observés d'abord ; Paris entier comme décor dynamique ensuite.
- Coût estimé : simulation Paris ≈ 5 × secteur (~5 min-cœur par pointe). Niveau 1 + rejeu ≈ 1 000 h-cœur ; niveau 2 ≈ 400 h-cœur. Serveur 16 cœurs mensuel + location cloud à l'heure pour les pics.
- Optimisation carrefour par carrefour sur tout Paris (~6 000 variables) écartée : ~10⁶ h-cœur et référence inconnue hors secteur.

- **Amendé par ADR-007 (24 nov. 2026)** : feux du secteur = relevés, reçus de la Ville ou référence synthétique étiquetée (option B : référence synthétique + relevé d'une journée sur l'axe majeur) ; secteur d'abord, Paris entier en tâche de fond.
