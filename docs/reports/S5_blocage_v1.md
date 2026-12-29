# S5 : diagnostic du blocage de la simulation dynamique Paris entier (v1)

sim-engineer, 2026-12-28. Réserves S3-4 (bloquante, avant 4.2), R-013, R-025, PORTE1-R6.
Ce travail est un **diagnostic seulement**. Aucun code du moteur, aucun paramètre, aucune donnée et aucune demande du dépôt n'a été modifié. Le binaire `engine/target/release/cli` a été recompilé depuis HEAD `1f8e67a` sans changement de source (sha256 `be1be12a…`).
Les demandes filtrées sont des **diagnostics hors dépôt** : sous-ensembles de `demand/provisional.parquet` (sha256 `e07fafc7…`, la demande S4-2 actuelle et non plus `c1755d40…` du run S3), écrits dans le scratchpad. Ce ne sont jamais des demandes de calage.
Lanceur : `results/sim/run_s5_blocage.sh`. Sorties : `results/sim/S5_blocage_*/` (`cmd.txt`, `run.log`, `progress.jsonl`, `rings.csv`, `summary.json`, `edges_hourly.parquet`). Tous les runs font moins de 15 min (plafond `timeout 900`).

## Protocole
- Réseau v12c_v3, feux `intersections_v12c` (2 126 plans `reconstructed`), `params.json` sha `4231960d…`.
- Départs de 6 h à 10 h, puis 0,5 h de vidange. Graine 1, sauf indication contraire.
- Les 10 premiers runs ont tourné en même temps sur 20 fils : leurs temps de mur sont contaminés par la contention.

## Résultats (fin de l'heure 9, soit 9 h 59)

| Run | Demande | Injectés | Arrivés | En cours | Coincés cumulés | Lignes de `rings.csv` (arête × relevé) |
|---|---|---|---|---|---|---|
| base | complète | 257 390 | 148 803 | 108 587 | 14 326 | 5 358 |
| nobb (`--no-block-box`) | complète | 257 390 | 149 034 | 108 356 | 7 895 | 5 199 |
| minst3 (`--min-storage 3`) | complète | 257 390 | 149 085 | 108 305 | 13 955 | 5 602 |
| static (Frank-Wolfe, BPR 0,15 / 4) | complète | 257 390 | 153 751 | 103 639 | 12 763 | 4 490 |
| scale075 | 75 % tirés au hasard | 193 428 | 134 796 | 58 632 | 9 020 | 4 273 |
| scale050 | 50 % | 128 883 | 109 945 | 18 938 | 584 | 0 |
| interne | trajets A→A seuls (13 %) | 34 564 | 33 104 | 1 460 | 0 | 0 |
| sans_P04 | sans la porte A4 / Joinville (−2,7 %) | 250 423 | 151 332 | 99 091 | 13 854 | 5 528 |
| sans_bois | sans P37, P14, P36, P03, P32 (−12,0 %) | 226 465 | 201 259 | 25 206 | 470 | 572 |
| sans_est | sans_bois et sans P04 (−14,7 %) | 219 498 | 201 395 | 18 103 | 176 | 120 |

La conservation tient dans toutes les lignes : injectés = arrivés + en cours.
Journée complète sans_bois (`S5_blocage_sans_bois_jour`, 3 graines, départs de 6 h à 20 h) : 0 coincé à 7 h, 5 à 8 h, 470 à 9 h, 4 175 à 10 h, 18 017 à 12 h. Les arrivées plafonnent vers 320 000 à partir de 13 h (324 270 à 16 h, pour 687 456 injectés). Le run a été lancé avec `timeout 900` ; seul `progress.jsonl` est exploité.

## Où et quand le blocage naît
1. **Foyer primaire : le bois de Vincennes, puis Bercy et la porte de Charenton, dès 7 h.**
   - À 7 h, 797 coincés dans l'Est contre 249 ailleurs, et 125 arêtes pleines (remplissage ≥ 0,9) contre 0 ailleurs. Il n'y a qu'un seul coincé à 6 h (Daumesnil, arête 316).
   - Le premier anneau se ferme à **7 h 52** (t = 28 320 s). C'est l'anneau de 42 arêtes déjà décrit dans M5 (périphérique extérieur → avenue de Gravelle → porte de Charenton → boulevard Poniatowski → rue Robert-Etlin → quai de Bercy).
2. **Propagation de 8 h à 10 h par le périphérique et les accès de porte** : parts d'arêtes pleines, de 7 h à 10 h.
   - Périphérique : 3,3 % → 29 %.
   - Accès de porte : 4,7 % → 24 %.
   - Voirie urbaine : 0,4 % → 13 %.
   - À 9 h, le réseau porte en moyenne environ 57 000 véhicules, alors que 108 587 sont en cours en fin d'heure. Environ la moitié des « en cours » attendent donc dans les files d'origine, aux portes surtout. C'est un ordre de grandeur, qui compare une moyenne horaire à un stock de fin d'heure.
3. **Foyer secondaire**, visible sans les portes du bois :
   - un anneau de 4 arêtes courtes de 15 à 32 m à la porte d'Italie (11621, 11622, 12871, 19654), à 9 h 19 ;
   - puis le même anneau de Bercy à partir de 10 h, avec 59 arêtes au plus ;
   - ensuite le blocage gagne tout Paris : périphérique plein à 24 % à 12 h.

## Cause principale : la demande des portes du bois est infaisable pour l'offre en aval
- **Chaque arête d'origine de porte reçoit environ 353 véh/h par voie à 8 h** (48 arêtes ; min 338, médiane 353, max 387). La charge est la même quelle que soit l'offre en aval : l'autoroute du Nord (5 voies) reçoit 1 734 véh/h, la route d'une voie du bois 353.
- Les 5 portes situées de l'autre côté du bois de Vincennes pèsent 12 % des trajets. Elles déversent leur flux sur des routes d'une voie : Gravelle, Pyramide, Tourelle, esplanade Saint-Louis, Daumesnil. Ce nombre de voies est confirmé par OSM et par BD TOPO.
- **À l'équilibre statique** (Frank-Wolfe, `S5_eq`, heure 8) :
  - 90 des 99 arêtes à v/c > 1 sont dans l'Est ;
  - elles portent 98,5 % de l'excès (63 294 sur 64 259 véh/h·arête) ;
  - le v/c monte jusqu'à 3,8 sur Daumesnil 8464 : 1 voie, 18 m, vert de 40 % (Webster sur `design_flow_ratio`), soit 720 véh/h de capacité pour 2 714 véh/h de demande.
  - Aucun itinéraire ne contourne ce goulot. Le run « static » le confirme : il bloque comme la base.
- **Ce n'est pas un effet de volume.** Retirer 12 % de la demande de façon ciblée (sans_bois : 470 coincés) fait mieux que retirer 25 % au hasard (scale075 : 9 020 coincés).

## Hypothèses écartées (aucun effet mesurable)
- Le passage forcé de la règle du coincé (nobb).
- Les arêtes courtes (minst3, cohérent avec H1).
- Le routage à vide (static).
- La porte A4 seule (sans_P04).
- La durée de la règle des 300 s ne règle que la vitesse de rotation d'un anneau déjà formé (V1-diag v2, M5). Ce point n'a pas été retesté.

## Hypothèses testables restantes (rang 2, mécanisme de l'anneau de Bercy)
- **H-prio.** Le modèle de nœud n'a pas de priorité : ordre de départ aléatoire entre les arêtes entrantes (`sim.rs` l. 726-747), et l'espace libéré est repris aussitôt. De plus, les entrées d'origine (l. 751-773) prennent l'espace libre avant les têtes amont du pas suivant. Dans une boucle physique, les apports extérieurs remplissent chaque trou plus vite que la rotation de 1 véh / 300 s / arête (M5).
  - Test proposé : priorité à la branche principale (classe de voie) aux fusions, et entrées d'origine cédant le passage.
  - Demande sans_bois, 6-12 h, 3 graines ; critères : heure du premier anneau de Bercy, arrivés à 12 h, puis les 5 tests.
- **H-feux.** Les plans `reconstructed` partagent le vert selon des ratios par classe, non selon la demande : 40 % de vert sur 8464.
  - Test proposé : Webster recalculé sur les flux de l'affectation statique pour les seuls nœuds `reconstructed` ; mêmes critères.

## Corrections proposées et ce qu'elles changent à la physique
| # | Correction | Qui | Physique du moteur | Autorisation |
|---|---|---|---|---|
| C1 | Pondérer la demande des portes par les comptages d'accès, à défaut la borner par la capacité de la coupe minimale en aval (portes du bois de Vincennes en premier) | data-engineer / calibration-scientist | aucune | PM : touche à la demande a priori et au protocole gelé du GO v2 |
| C2 | Priorité de la branche principale aux fusions ; entrées d'origine qui cèdent le passage | sim-engineer | oui : modèle de nœud, report de départs vers la file d'origine, temps perdu aux origines | ADR de PM, puis les 5 tests et la mesure dans PERF.md |
| C3 | Webster des plans `reconstructed` recalculé sur la demande (flux statiques) | sim-engineer | oui : capacité des arêtes à feux hors secteur, donc fitness Paris entier | ADR de PM |
| — | Abaisser `stuck_time_s`, `--no-block-box`, stockage minimal | — | — | déconseillé : sans effet ou sans fondement |

Ordre conseillé : C1 d'abord. Elle ne change pas la physique et elle traite le foyer qui fait naître le blocage à 7 h. Puis C2 ou C3 contre l'anneau de Bercy et la porte d'Italie, qui réapparaissent vers 9-10 h sans les portes du bois. Le test 5 (pas de blocage à demande nominale) ne peut pas passer sur Paris entier avant C1 et une correction de rang 2.

## Temps de mur (1 graine, 20 fils, runs concurrents)
| Régime | Mur par heure simulée |
|---|---|
| Fluide | 3,0 à 4,2 s (interne, sans_bois, sans_est, scale050) |
| Bloqué | 16 à 18 s (base, nobb, minst3) |
| Static | 9,3 s pour la simulation seule, sans compter Frank-Wolfe |

`sans_bois_6_12` a tourné seul : 3,98 s par heure simulée. PERF.md n'est pas mis à jour, puisque la structure du moteur n'a pas changé.

## À relire (validator)
- Le zonage « Est » de la répartition par zone : x > 654 500 et y < 6 861 500 en Lambert-93, sur le nœud amont.
- La part « environ la moitié en attente d'origine », qui compare une moyenne horaire à un stock de fin d'heure.
- La reproduction des runs : `cmd.txt` et `results/sim/run_s5_blocage.sh` ; scripts d'analyse dans le scratchpad, non versionnés.
