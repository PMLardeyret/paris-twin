# T1 : poids des portes proportionnels aux capteurs d'accès (v1)

Décision PM G3 (2026-11-20). Auteur : data-engineer. Code : `pipeline/pipeline/demand_portes.py`,
option `poids_portes` / `scale_fixe` de `demand_provisional.build`. Tests : `tests/test_demand_portes.py`.

## Livrable
- `demand/provisional_portes_capteurs_v1.parquet` : SHA-256 `123dc49ba0bf04d3a09ce1e3baeaaa6dd59d11aa7420602c0fd6a7e98fac7887`, 12,2 Mo, 1 407 769 trajets (base : 1 407 740, écart +29 = arrondi stochastique), dont 1 218 766 avec une porte, 0 non routable. Source `provisoire_mobpro_gravitaire_v1_portes_capteurs`. Métadonnée `avertissement` corrigée (trafic total, plus « domicile-travail »).
- Base INCHANGÉE : `demand/provisional.parquet` SHA-256 `35c90ace4b691daee2d30a0f75635fdb9282be1603f797c667c430b40e2f68c0` (test `test_base_intacte`).
- Stats : `data/processed/demand_provisional_portes_capteurs_v1_stats.json` ; tableau : `results/portes_controle/T1_portes_avant_apres.{md,parquet}`.
- Mêmes graines (20261118), mêmes marges totales de trajets externes, facteur d'échelle de la base imposé (2,38765 ; le recalcul donnerait 2,39096). Le profil horaire est inchangé.

## Méthode
Poids d'une porte, par sens : débit journalier moyen des capteurs `usable` à <= 1,5 km de sens correspondant (somme, tous jours et toutes stations (splits_sha256 = None, contaminé), même définition que `portes_controle`), à la place du nombre de voies.
Repli pour les 9 portes sans capteur du sens à 1,5 km en entrée (idem en sortie ; 11 portes sans aucun capteur) : poids = voies x (somme des débits capteurs / somme des voies des portes avec capteurs). Ce n'est PAS une mesure : c'est le poids « voies » remis à l'échelle ; ces portes sont étiquetées `repli_voies`. Choix de l'agent : ce ratio de sommes laisse la part de l'ensemble des portes sans capteur (dont l'Est) inchangée par rapport à avant (Est : 19,6 % des entrées, 18,7 % des sorties, avant et après). Avec la médiane des ratios (plus haute), l'Est monterait à 23,3 % / 22,0 % : sensibilité calculée sur les poids, pas rejouée en demande.

## Réponse à l'hypothèse « A4 / Bercy / Gravelle surpondérée par les voies »
- **Bercy (P05, quai Marcel Boyer)** : oui. 7 voies d'accès donnaient 7,2 % des entrées et 6,6 % des sorties ; les capteurs en justifient 1,8 % et 2,7 % (entrées simulées 43 966 -> 10 710). Idem P02 (Wilson, 7 voies : 44 k -> 6,4 k), P00 (Ambroise Paré), P10 (5 voies : 31 k -> 6,9 k).
- **A4 / Gravelle / Vincennes (P03, P04, P14, P32, P36, P37, P38)** : INDÉCIDABLE avec les données. Ces 7 portes n'ont aucun capteur à 1,5 km (43 stations à 3 km, V1.6_demande_v3) ; leur poids reste donc celui des voies (repli), à la même échelle que le reste. T1 ne les décharge pas. Pour tester l'hypothèse à l'Est il faut une source de débit d'accès (comptage DIRIF/A4, enquête cordon DRIEAT) : non ajoutée.
- Portes sous-pondérées par les voies : P11 Bineau (2 voies, 12,6 k -> 30,6 k entrées), P20, P27, P25, P23, P24 (x2 à x3,4).
- Réserves de lecture : le poids « capteurs » corrèle à 0,93 (Spearman) avec le nombre de capteurs par porte ; « Bercy surpondérée » est donc la réponse d'un indicateur indirect, pas une mesure du flux. Le débit par voie varie d'un facteur 34 selon les portes (4 365 à 146 768 véh/j) : l'hypothèse sur l'Est reste une hypothèse.
- Réserve de provenance : `provisional_portes_capteurs_v1.parquet` échappe à `check_demand_artifact` (qui ne compare que les stats de la base) ; à traiter à la reconstruction obligatoire de la demande.
- Contrôle : sur les 27 portes avec capteurs la corrélation de rang demande/capteurs passe de 0,09 à 1,0 par construction (circulaire, ce n'est pas une validation).

## Limites
- Un capteur à 1,5 km mesure le trafic local, pas le flux de la porte ; la somme favorise les portes entourées de nombreux capteurs (P07 21-23 capteurs, P11 19) et un capteur proche de deux portes compte deux fois.
- Les portes pèsent 87 % des trajets de la journée (1,22 M sur 1,41 M) : la répartition entre portes pèse plus que la matrice interne.
- Le débit des capteurs est un débit local sur le réseau intérieur, pas l'entrée du périphérique.

## Tableau par porte (entrées / sorties simulées sur la journée, avant = base, après = T1)

| Porte | Voie | voies E/S | capteurs E/S | débit capteur E (veh/j) | entrées avant | entrées après | étiquette E | débit capteur S (veh/j) | sorties avant | sorties après | étiquette S |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P00 | Tunnel Ambroise Paré | 3/0 | 1/0 | 13094 | 18866 | 2091 | capteurs | 0 | 0 | 0 | inutilisable |
| P01 | - | 3/4 | 13/10 | 96776 | 18843 | 15305 | capteurs | 55089 | 26786 | 9400 | capteurs |
| P02 | Avenue du Président Wilson | 7/6 | 6/6 | 40441 | 43996 | 6409 | capteurs | 36755 | 40177 | 6263 | capteurs |
| P03 | Autoroute de l’Est | 3/0 | 0/0 | 0 | 18846 | 18844 | repli_voies | 0 | 0 | 0 | inutilisable |
| P04 | Avenue de Joinville | 5/1 | 0/0 | 0 | 31409 | 31407 | repli_voies | 0 | 6707 | 6702 | repli_voies |
| P05 | Quai Marcel Boyer | 7/6 | 12/12 | 67729 | 43966 | 10710 | capteurs | 95878 | 40171 | 16352 | capteurs |
| P06 | Boulevard Henri Sellier | 3/3 | 0/0 | 0 | 18849 | 18846 | repli_voies | 0 | 20092 | 20087 | repli_voies |
| P07 | Avenue Charles de Gaulle | 4/4 | 21/23 | 223839 | 25139 | 35441 | capteurs | 197525 | 26787 | 33678 | capteurs |
| P08 | - | 4/3 | 14/21 | 102222 | 25127 | 16186 | capteurs | 152495 | 20077 | 26008 | capteurs |
| P09 | Rue de Paris | 1/1 | 13/15 | 105346 | 6292 | 16681 | capteurs | 97853 | 6702 | 16678 | capteurs |
| P10 | - | 5/4 | 10/14 | 47328 | 31420 | 7504 | capteurs | 78937 | 26787 | 13455 | capteurs |
| P11 | Boulevard Bineau | 2/2 | 19/18 | 208801 | 12561 | 33038 | capteurs | 115827 | 13391 | 19749 | capteurs |
| P12 | Avenue Jean Lolive | 2/2 | 13/11 | 75035 | 12555 | 11862 | capteurs | 103444 | 13400 | 17640 | capteurs |
| P13 | Avenue du Général Leclerc | 1/1 | 11/11 | 65299 | 6280 | 10341 | capteurs | 97678 | 6716 | 16655 | capteurs |
| P14 | Avenue des Canadiens | 5/5 | 0/0 | 0 | 31404 | 31409 | repli_voies | 0 | 33468 | 33504 | repli_voies |
| P15 | Quai du Quatre Septembre | 2/2 | 0/0 | 0 | 12558 | 12564 | repli_voies | 0 | 13397 | 13384 | repli_voies |
| P16 | Avenue de Fontainebleau | 2/2 | 14/20 | 101851 | 12572 | 16127 | capteurs | 145432 | 13391 | 24806 | capteurs |
| P17 | Quai du Point du Jour | 4/4 | 19/15 | 161117 | 25131 | 25498 | capteurs | 142896 | 26794 | 24379 | capteurs |
| P18 | Boulevard du Général Kœnig | 3/2 | 0/0 | 0 | 18852 | 18861 | repli_voies | 0 | 13396 | 13393 | repli_voies |
| P19 | Avenue Aristide Briand | 3/4 | 20/14 | 164052 | 18827 | 25955 | capteurs | 88028 | 26770 | 14989 | capteurs |
| P20 | Route de la Reine | 2/2 | 20/10 | 169681 | 12562 | 26858 | capteurs | 86662 | 13370 | 14754 | capteurs |
| P21 | Avenue Gabriel Péri | 1/1 | 5/5 | 41356 | 6270 | 6544 | capteurs | 37223 | 6686 | 6337 | capteurs |
| P22 | Avenue Jean Jaurès | 2/2 | 6/6 | 45829 | 12568 | 7259 | capteurs | 55874 | 13389 | 9525 | capteurs |
| P23 | Avenue Pierre Brossolette | 1/2 | 17/17 | 146768 | 6293 | 23231 | capteurs | 131485 | 13385 | 22410 | capteurs |
| P24 | Avenue de Paris | 2/2 | 15/12 | 129716 | 12565 | 20540 | capteurs | 71924 | 13380 | 12273 | capteurs |
| P25 | Boulevard Gambetta | 1/1 | 12/8 | 121311 | 6292 | 19211 | capteurs | 71675 | 6700 | 12231 | capteurs |
| P26 | Avenue Victor Hugo | 1/1 | 10/6 | 75417 | 6284 | 11943 | capteurs | 59967 | 6693 | 10214 | capteurs |
| P27 | Avenue Édouard Vaillant | 2/2 | 20/12 | 174434 | 12560 | 27612 | capteurs | 112162 | 13396 | 19127 | capteurs |
| P28 | Avenue Michelet | 1/1 | 7/9 | 55667 | 6279 | 8833 | capteurs | 76604 | 6695 | 13068 | capteurs |
| P29 | Quai Gallieni | 0/0 | 0/0 | 0 | 0 | 0 | inutilisable | 0 | 0 | 0 | inutilisable |
| P30 | Boulevard Jean Jaurès | 3/3 | 10/9 | 88284 | 18819 | 13971 | capteurs | 78185 | 20098 | 13339 | capteurs |
| P31 | Avenue de Verdun | 2/1 | 15/20 | 105605 | 12560 | 16708 | capteurs | 155641 | 6712 | 26539 | capteurs |
| P32 | Autoroute de l’Est | 0/5 | 0/0 | 0 | 0 | 0 | inutilisable | 0 | 33495 | 33488 | repli_voies |
| P33 | Rue de Paris | 1/1 | 5/5 | 34552 | 6278 | 5458 | capteurs | 37248 | 6708 | 6343 | capteurs |
| P34 | Rue Ernest Renan | 0/2 | 13/14 | 112879 | 0 | 0 | inutilisable | 107348 | 13394 | 18307 | capteurs |
| P35 | Rue Rouget de Lisle | 3/3 | 11/14 | 116316 | 18841 | 18404 | capteurs | 141764 | 20101 | 24175 | capteurs |
| P36 | Avenue Saint-Maurice du Valais | 1/2 | 0/0 | 0 | 6277 | 6287 | repli_voies | 0 | 13378 | 13373 | repli_voies |
| P37 | Avenue Georges Clemenceau | 3/2 | 0/0 | 0 | 18852 | 18857 | repli_voies | 0 | 13379 | 13388 | repli_voies |
| P38 | Avenue de Paris | 2/2 | 0/0 | 0 | 12579 | 12576 | repli_voies | 0 | 13392 | 13382 | repli_voies |
