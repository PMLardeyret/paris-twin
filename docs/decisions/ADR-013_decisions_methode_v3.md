# ADR-013 : décisions de méthode du protocole v3 et correctif du moteur (PM, 1er janv. 2027)

## Contexte
La méthode du protocole v3 (S10_protocole_go_v3_v2) a été refusée deux fois par le validator ; le second refus (S10_validation_v2, N1) exige que chaque décision de PM soit datée avant les chiffres qu'elle touche. Ces décisions sont prises le **1er janv. 2027, avant tout calcul du protocole v3 sur données** (aucun estimateur, aucun run v3 n'existe à cette date). Un défaut d'arrondi du moteur a été trouvé le même jour (réserve MOTEUR-R1).

## Décisions
1. **D3 : oui.** Capacité calée « bornée » : jamais au-dessus de la capacité théorique ; pas de plancher (sous 0,44, la valeur estimée est gardée, avec alerte et variante à 0,44 publiée).
2. **D4a : oui.** Les voies réservées (bus, vélo) sont retirées du nombre de voies, d'après OSM, avant le calage.
3. **D6 : oui.** Si le moteur est en retard au 10 janv., la lecture de la classe des véhicules (point D) est abandonnée pour le GO v3.
4. **D7 : oui.** Deux-roues motorisés à 0,5 voiture (Cerema 2016), 0,3 en variante (Certu 2010).
5. **D4b : oui.** Au plus 2 passes correctives, seulement si le moteur se bloque ou perd des véhicules, sans choix sur le résultat.
6. **D1 : oui, avec un garde-fou.** Entrées sans capteur : niveau global libre, au-delà de ±30 % autour de l'a priori. Pour chaque entrée, le rapport entre le flux estimé et l'a priori est publié ; tout rapport > 2 ou < 0,5 est signalé, avec une vérification de vraisemblance (largeur de la rue, classe de voie).
7. **D2 : oui, à une condition écrite avant la lecture.** Lecture unique, en moyennes par groupe, des stations tenues hors secteur (stations liées exclues), jours de calage. **Aucune constante ni méthode ne change après cette lecture ; le résultat n'est que rapporté (succès ou réserve).**
8. **D5 : plus tard**, avant l'étape 7.
9. **MOTEUR-R1 : correctif oui, sous la forme choisie par le validator.** Le changement de l'empreinte de S2_go est accepté : l'ancienne et la nouvelle sont consignées, et l'effet sur les chiffres du GO v1 est mesuré. Le test de vérité contre la référence indépendante doit être **vert et commité avant tout run v3 et avant toute optimisation**. Le test de Webster de l'AG du 29 déc. (EXP-023) est refait avec le moteur corrigé.

## Conséquences
- La v3 de la méthode intègre ces réponses, les points N1 à N4 du validator, la nouvelle cible du test d'E1 et la tolérance d'E2 ; elle repasse par le validator sur ces seuls points.
- Amende la règle « ±30 % autour de l'a priori » (ROADMAP l. 101) pour les entrées sans capteur du secteur, sous le garde-fou du point 6.
- Amende ADR-010 p.41 (empreinte de S2_go identique) : l'empreinte de référence change avec le correctif, les deux sont consignées.
- Après leur échéance (S10_validation_v2, N1), un ADR ne peut plus changer le calcul principal du GO v3 ; il ne peut ouvrir qu'une sensibilité.
