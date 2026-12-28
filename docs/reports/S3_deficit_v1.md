# S3 déficit v1 : décomposition du M/C du secteur (sprint GO2, étape 1, sans verdict, rien réglé)
28 déc. 2026, calibration-scientist. Script : `tools/s3_deficit.py` (testé : `tests/test_s3_deficit.py`). Sortie : `results/calibration/S3_deficit_v1.json` (sha256/16 `e3303f8d640fd220`). Données : stations et 62 jours de calage seuls (`splits_guard`), 27 séries (ADR-010 p.16), heures 8, 9, 17, 18, 19. Ratio = Σ M / Σ C ; sur 28 séries, il vaut 0,582 (soit −41,8 %, comme dans le GO v1) et la médiane M/C vaut 0,54. Sur 27 séries, il vaut **0,600**. Chiffres calculés ici, sauf mention.

1. **Paris entier contre secteur.** Les deux sont mesurés par affectation tout-ou-rien à vide (AON) des trajets de pointe, comme le facteur 2,356. Paris : 1,007 (hors secteur : 1,028). Secteur : 0,606. Le moteur secteur donne 0,600 : le moteur et la bordure ne pèsent que 2 % du déficit. Le run moteur Paris (`results/sim/S3_paris_diag`) s'est bloqué (8 h : 120 892 arrivés pour 181 304 injectés). Il a été arrêté et n'est pas exploitable (DEC-log).
2. **Gradient radial (AON) par quartile de distance au centre**, de 124 à 127 stations chacun : 0,61 (< 2,4 km), 0,63, 1,18, 1,69 (> 4,5 km). Le secteur est à 2,2 km du centre. Son déficit est donc celui de tout le centre de Paris : il ne lui est pas propre.
3. **Entrées contre internes.** Aux 6 entrées observées, l'a priori livre 0,64 de l'observé (AON ; 0,65 selon les bilans de bordure du moteur). De l'entrée aux séries internes, il ne perd plus qu'un facteur 0,95. Ainsi, 90 % du déficit (en log) est déjà là à la frontière du secteur, et 10 % se forme à l'intérieur.
4. **Catégories dans la demande** : 100 % `car`, une seule source (`provisoire_mobpro_gravitaire_v1`). Il n'y a ni deux-roues motorisés, ni utilitaires, ni taxis, ni bus, ni poids lourds. Dans Paris, ces catégories font 42 % des véhicules (Bilan 2019, `docs/CALAGE_RESEARCH.md`). Le facteur unique les absorbe au niveau de Paris (ratio 1,007). Elles ne peuvent donc jouer que par un écart de composition entre le secteur et Paris, et aucune composition du secteur n'est disponible.
5. **Trajets traversants.** En AON, 64 % du M des séries vient de trajets dont l'origine et la destination sont hors du secteur ; 35 % sont des échanges et 0,9 % des trajets internes. Comme part « attendue », je n'ai trouvé que Paris Centre : environ 50 % de transit, 35 à 65 % selon l'axe (MRAe, avis ZTL). La zone est plus grande et ce n'est pas le même secteur : ce point n'est pas identifiable pour Magenta.
6. **Trajets touchant une porte** : 86,6 % dans la demande (86,6 % en pointe), contre 73 % d'échanges avec la banlieue parmi les trajets en voiture touchant Paris (EGT/Omnil, `docs/CALAGE_RESEARCH.md`, calcul de ce document).

**Décomposition du déficit, en log.** Le rapport secteur/Paris vaut 0,601, soit 99 % du log du déficit. Deux contrefactuels AON :
- (b) ramener la part des trajets touchant une porte de 86,6 % à 73 % (source citée), à total constant : le rapport passe à 0,715 ;
- (c) prendre le chemin le plus court en longueur au lieu du temps à vide (borne de sensibilité, ce n'est pas un modèle validé) : 0,836 ;
- (b) et (c) ensemble : 0,949.

| Cause | Part du log du déficit (Shapley sur b et c) | Statut |
|---|---|---|
| (c) itinéraires : le routage à vide charge les axes rapides extérieurs (quartiles 1,18-1,69) et vide le centre | **≈ 60 %** (seule : 65 % ; +2 % moteur et bordure) | sensibilité, borne haute non identifiée |
| (b) répartition spatiale : demande à 87 % de portes, contre 73 % publiés | **≈ 29 %** (seule : 34 %) | sourcée |
| (a) couches manquantes, plus le reste non expliqué | **≤ 10 %** (résidu de b + c ; −1 % au niveau de Paris) | non identifiable : pas de composition du secteur ; ≤ 10 % pour ces deux modèles seulement |

**Lecture.** (c) domine, puis (b) ; (a) est au plus secondaire. L'ordre de l'étape 2 en découle : 2.7 (itinéraires sous congestion), puis 2.3, puis 2.4. La part de (c) dépend d'un coût de chemin non validé. Si 2.7 ne reproduit pas le gradient radial, c'est (b) qu'il faudra relire.
