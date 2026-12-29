# S9 — Validation de l'outil d'incertitude sur la demande (P4-nuit-1), v1
29 déc. 2026, validator. Objet : commit `c838782` (branche `nuit-29dec`) : `pipeline/pipeline/incertitude_demande.py`, `tests/test_incertitude_demande.py`, `docs/reports/S9_incertitude_demande_v1.md`. Périmètre : outil et tests sur cas synthétique. Rien n'a été lancé sur le secteur, rien n'a été lu du GO v2.

```
VERDICT : SIGNÉ AVEC RÉSERVES (outil et tests sur cas de test seulement ; pas d'usage en frontière figée tant que R1 est ouverte)

Bloquants (à corriger avant d'aller plus loin) :
- Aucun pour le périmètre demandé (outil + tests synthétiques).

Réserves (à documenter dans le mémoire ; à reporter dans docs/RESERVES.md) :
- R1 (BLOQUANTE pour toute utilisation avec --frozen-zone, donc pour la phase 4 en secteur à frontière figée) :
  le rapport affirme « l'outil reste utilisable avec --frozen-zone ». Ce n'est ni testé ni vrai en l'état.
  En frontière figée, les entrées venant de l'extérieur suivent des quotas tirés du run de référence A
  (engine/cli/src/frozen.rs, l. 13-20 : q = sorties de e dans A - départs de la demande ayant e pour
  origine), et rien ne vérifie que les trajets passés à --trips sont ceux de A. Un tirage n'agit donc
  que sur les tronçons qui naissent dans la zone. Le trafic de transit reste figé à A, voire est
  compensé à l'envers par la formule du quota. L'IC sous-estimerait alors l'aléa de la demande, et
  c'est justement le mode prévu pour l'algorithme génétique. Il faut retirer l'affirmation ou la démontrer.
- R2 (non bloquante) : l'IC porte sur l'espérance sous la loi des tirages (bootstrap), pas sur la
  métrique à la demande de base. Le temps perdu est convexe en la demande, donc la moyenne des
  tirages est biaisée vers le haut. Sur le cas de test : base 3,699 h (10 graines), moyenne des
  tirages 3,776 h (+2,1 %), dans l'IC mais non nul. Ce biais n'est ni testé ni signalé dans le rapport.
- R3 (non bloquante) : ce que l'IC ne couvre pas. Le rapport le dit en partie (erreur de modèle
  MOBPRO/gravitaire, facteur d'échelle, variabilité d'un jour à l'autre). À ajouter : (a) le total
  ne varie que de ±1/√N, soit ±0,1 % pour 10^6 trajets, bien moins que la variabilité observée des
  comptages ; (b) départ retiré uniforme dans l'heure. C'est cohérent avec la base provisoire
  actuelle (demand_provisional.py l. 594, déjà uniforme par heure), mais ce retirage effacera tout
  profil infra-horaire d'eqasim (et les horaires de bus GTFS s'ils entrent dans la liste) ;
  (c) frontière figée : voir R1.
- R4 (non bloquante) : avec D = 5 et t(0,975 ; 4) = 2,776, l'écart-type des moyennes n'a que 4 ddl.
  La largeur de l'IC est elle-même très incertaine. Sur le cas de test, part de la demande = 99,9 %
  et var moteur ≈ 1e-5 h² : les 10 graines moteur n'apportent presque rien sans --assign, et
  l'effectif utile est D = 5. Pour un résultat du mémoire, D = 5 est un plancher, pas une cible.
- R5 (non bloquante) : l'outil donne l'IC d'un niveau, pas d'une différence entre deux plans.
  Le gain d'un plan exigera des tirages et des graines appariés entre plans, avec un IC sur la
  différence. Ce n'est ni fourni ni testé.
- R6 (non bloquante) : en CI, le job Python ne construit pas le moteur. Le seul test de bout en bout
  (déterminisme réel) y est donc sauté, ce qui est signalé. main() n'est pas couvert (84 % du module).
  Le test « moyenne dans l'IC » est tautologique.

Vérifié par moi (commandes relancées, chiffres recalculés) :
- pytest tests/test_incertitude_demande.py : 8 passed (3,6 s), bout en bout compris (moteur release
  présent). Suite complète : 425 passed, 21 skipped. ruff check et format : propres. Couverture du module : 84 %.
- Chiffres du rapport régénérés (script hors dépôt, mêmes fonctions et mêmes graines) : temps perdu
  3,7759 h ± 0,16077 (rapport 3,776 ± 0,161) ; var demande 0,016763 h² (0,0168) ; var moteur
  1,0898e-5 h² (0,000011) ; t = 2,77645 (2,776). Demi-largeur et var demande recalculées
  indépendamment (scipy, ANOVA à la main) : identiques.
- Tirages : 1483 / 1505 / 1453 / 1540 / 1482 trajets pour 1500 en base (Poisson(1500) plausible) ;
  en route à la fin = 0 sur les 50 runs. Run de base sans tirage : 3,6985 h, écart-type entre
  graines 0,0007 h.
- Méthode : Poisson(1) par trajet, donc effectif Poisson(n) par cellule OD × heure. Aucune paire OD
  nouvelle. Tirage indépendant de l'ordre des lignes (tri total avant tirage, testé). Graines moteur
  disjointes entre tirages. Options réservées refusées (--redraw, --od, --seeds…).
- IC : Student à D-1 ddl sur les moyennes par tirage. C'est l'estimateur correct du plan emboîté
  équilibré (couverture 93,5-96,5 % sur 3 000 répétitions gaussiennes, l'IC naïf < 80 %).
  Composantes de l'ANOVA sans biais, troncature à 0 avec valeur brute conservée.
- Fuites : ni le module ni le test ne lisent le fichier de split ; conftest neutralise le
  garde-fou ; aucune donnée réelle utilisée. AI_LOG renseigné.

Questions qu'un jury poserait sur ce résultat :
- Le bootstrap de Poisson d'une liste générée par votre propre modèle mesure-t-il une incertitude
  sur la demande réelle, ou seulement le bruit Monte Carlo de votre générateur ?
- Pourquoi la variance du total (±1/√N) serait-elle la bonne, alors que les comptages varient de
  plusieurs pour cent d'un mardi à l'autre ?
- Votre IC est centré sur la moyenne des tirages : de combien diffère-t-il du résultat à la demande
  de base, et dans quel sens ?
- En frontière figée, quelle part de l'aléa de la demande atteint réellement le secteur ?
- Avec 5 tirages, quelle confiance accordez-vous à la largeur de l'intervalle elle-même ?
- Si les graines moteur n'expliquent que 0,1 % de la variance, pourquoi en exiger 10 ?
```
