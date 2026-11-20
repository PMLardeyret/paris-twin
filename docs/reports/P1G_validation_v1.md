# P1-G — validation v1 (validator, recopié par le PM-agent : validator en lecture seule)

VERDICT : moteur SIGNÉ AVEC RÉSERVES, sous-point « tests T2 » REFUSÉ ; calib_report REFUSÉ.
Par sous-point : mémo de rotation VALIDÉ · SHA-256 VALIDÉ · criteria.rs AVEC RÉSERVES · tests T2 REFUSÉ · interprétation T2 AVEC RÉSERVES · tableau Réf/T2/T1/T1+T2 AVEC RÉSERVES · calib_report REFUSÉ.

## Bloquants
- B1 calib_report : le run n'enregistre pas le mode du moteur (provenance_demande.json = trips + trips_sha256 ; summary.json sans p_guided). Libellés en dur faux : « moteur V1 (routage figé) » (l. 107, 1319-1320) pour tout run --assign/--no-block-box ; « même liste de trajets pour toutes les graines » (l. 1054) pour tout run --redraw.
- B2 tests T2 : `t2_conservation_et_pas_de_blocage_generalise_sur_grille` ne teste rien (coincés = anneaux = surnombre = 0, Edie identique 29,56 dans les deux modes : branche T2 jamais atteinte). « 0 dépassement avec T2 » n'est pas une preuve ; le test de déterminisme T2 (même cas) à vérifier. Seule la chaîne exerce T2.

## Réserves
- Départ à froid : 8-9 h + 1 h part d'un réseau vide ; sur 7-9 h + 1 h (graine 2, statique, base) 30 % des véhicules en route. « 0 anneau en heure 8 » ne permet pas de juger G5. Le départ à froid sous-estime le blocage.
- (c) : la « pointe » mélange h8 (22-24 km/h) et h9 (vidange, 8,2 km/h) ; publier l'heure 8 seule. Edie ignore les véhicules en attente aux origines (biais haussier sous blocage, non mesuré).
- (b) : non comparable entre modes (sous T2 ne compte que les rotations → « sans objet ») ; aveugle aux véhicules non arrivés (T1 p = 1 : 0,75 % mais 9,1 % encore en route 1 h après la fin des départs).
- (d) : le gap est un rapport (14,3 = 1 430 %), calculé sur coûts de Little, pas les temps vécus de Chiu 2011 ; à p = 0,5 lire le gap « guidés ».
- p = 0,5 vs 1 à 5 itérations : 4 100 vs 8 200 réaffectations/itération ; « +1,7 km/h » confond part guidée et avancement.
- Rédaction (sans relecture) : §4 bis l. 132 « itinéraires initiaux identiques » faux (T1 change la demande) ; dflux réf. p = 1 : 5,4 (§4) vs 5,3 (§4 bis), recalculé 5,345 ; tableau des portes cassé par des lignes vides.
- Fuite : T1 pondère avec toutes stations/jours (contaminé) ; docstring demand_portes.py « jours de calage » faux ; P1G_T2 ne dit pas T1 contaminée ; à reconstruire sur stations de calage avant adoption.
- T2 : interprétation littérale défendable ; « n'apporte rien » ne vaut que pour cette version (le vrai don't-block-the-box n'existe pas en nœud ponctuel).
- Anneau de 2 arêtes à 30 300 s exactement dans 4 runs : artefact déterministe probable (paire d'arêtes face à face), non élucidé.
- calib_report secondaires : facteur/r sans hash de demande ; « 86,6 % des trajets touchent une porte » et « 5,5/7,5 = 0,73 » en dur ; engine_params_sha256_16 = fichier actuel, pas celui du run ; provenance_demande.json non lié au Parquet (run plus récent dans le même dossier, ou --od/--synthetic-trips).

## Vérifié
fmt, clippy -D warnings, cargo test --release : exit 0 (40 passés, 3 ignorés). Mémo exact sur fenêtre nouvelle (Parquet c8641183…a055 identique, 44,0 s → 16,4 s) ; SHA-256 vecteurs FIPS ; chiffres du tableau recalculés conformes ; conservation à chaque itération ; pytest calib_report 36 verts, ruff propre ; data/splits.json absent.

## Jury
Pourquoi juger la disparition des anneaux depuis un réseau vide ? Coincés < 1 % avec 9 % bloqués 1 h après la fin des départs ? Gap de 14 : sur quels coûts, comparable à quoi ? T1 cale la demande sur des capteurs servant aussi à la validation : où est la séparation ?
