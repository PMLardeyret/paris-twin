# PERF : temps par heure simulée

Une entrée par changement de structure du moteur. Temps mur de la simulation seule (hors lecture, feux, routage, écriture), `cargo build --release`, sans profil spécifique.

## 2026-11-18 : V1.5, première structure (sim-engineer)

Machine : Intel Core Ultra 5 125H, 31 Go, Windows 11, rustc 1.94.0, 18 fils rayon. Pas dt = 1 s. Paramètres : fixture `engine/core/tests/data/params_v1.json`.
Réseau : Paris entier V1.2 (22 594 arêtes, 12 526 nœuds, 2 116 plans `reconstructed`). **Demande synthétique** (O et D uniformes sur toutes les arêtes, départs uniformes 8 h-9 h, itinéraires à vide), pas la demande V1.6 : chiffres de performance seulement.
Fenêtre : 1 h de départs + vidange de 1 h au plus. Préparation (lecture + feux + routage) : 1,9 s pour 50 000 trajets.

| Trajets (h) | Graines | Heures simulées | Temps mur | s mur / h simulée | Arrivés / injectés | Coincés |
|---|---|---|---|---|---|---|
| 10 000 | 1 | 1,53 | 3,57 s | 2,34 | 9 510 / 9 510 | 0 |
| 20 000 | 1 | 2,00 | 5,30 s | 2,65 | 19 016 / 19 054 | 19 |
| 50 000 | 1 | 2,00 | 8,63 s | 4,32 | 34 228 / 47 627 | 5 185 |
| 50 000 | 4 (parallèle) | 8,00 | 9,43 s | 1,18 (débit agrégé) | 33 948 à 34 228 / 47 627 | 5 171 à 5 328 |

Secteur seul (mode frontière figée) : non implémenté en V1.5, pas de mesure.

## 2026-11-18 : V1.5 corrigée après refus du validator (sim-engineer)

Changements de structure : sortie par voie ; règle du coincé limitée à la tête, avec un dépassement d'au plus 1 véhicule ; rotation des interblocages circulaires ; routage = temps à vide + retard de feu r²/(2C) ; origines et destinations dans la grande composante fortement connexe (CFC) ; une réplication = demande + itinéraires + simulation.
Même machine, même fixture. Temps mur = demande + routage + simulation par réplication. Vidange de 3 h au plus.

| Trajets (h) | Graines | Heures simulées | Temps mur | s mur / h simulée | Arrivés / injectés | Coincés |
|---|---|---|---|---|---|---|
| 30 000 | 1 | 1,58 | 4,74 s | 3,00 | 30 000 / 30 000 | 0 |
| 50 000 | 1 | 2,87 | 10,15 s | 3,54 | 50 000 / 50 000 | 751 |
| 50 000 | 4 (parallèle) | 12,44 | 18,41 s | 1,48 (débit agrégé) | 50 000 / 50 000 (×4) | 751 à 1 542 |

Commande : celle de la section précédente, avec `--drain-h 3 --seeds 1,2,3,4`.

### Gridlock sur Paris : diagnostic et corrections

Le diagnostic porte sur la demande synthétique uniforme. Le graphe d'attente est calculé dans `engine/core/tests/paris.rs` (`PT_DIAG`) : une arête attend quand sa tête est prête et que son aval est plein. Avant correction, à 50 000 et 70 000 trajets, on comptait :
- 518 à 1 316 têtes bloquées par un aval plein ;
- environ 45 % de ces têtes sur des arêtes à plusieurs voies, alors que la file unique bloquait toutes les voies ;
- des cycles d'interblocage de 5 à 102 arêtes, surtout sur les classes primary et secondary.

Le routage à vide, sans hiérarchie, envoyait la demande dans les rues résidentielles à feu. Corrections et balayage (graines 1 et 2, 8-9 h, vidange de 3 h) :

| Trajets (h) | Routage à vide, file unique | Routage avec retard de feu, sortie par voie, borne S+1, rotation |
|---|---|---|
| 30 000 | 488-593 coincés, dépassement 2,5× | 0-2 coincés, tout arrive, 30,2-30,5 km/h, fin 9,6-9,7 h |
| 50 000 | 8 327-8 516 coincés, dépassement 11× | 751-1 542 coincés, tout arrive, 24,4-25,2 km/h, fin 10,9-11,3 h |
| 70 000 | non mesuré | 53 586-57 496 / 70 000 arrivés, 7 981-8 567 coincés, 19,2-19,7 km/h |
| 100 000 | non mesuré | 45 742-46 896 / 100 000 arrivés, 12,9 km/h : **effondrement** |

**Ce qui reste hors V1.5, dit honnêtement.** La demande plausible ancrée sur les comptages est de l'ordre de 75 000 à 100 000 trajets/h ou plus. Le débit observé moyen à 8 h est de 445 véh/h, contre 223 simulés à 30 000 trajets. À ce niveau, le moteur à itinéraires figés (tout-ou-rien) se bloque encore.

Un essai de réaffectation (`paris_essai_reaffectation`) apporte la preuve que la cause est le routage figé, et non la capacité :
- 10 % des trajets recalculent leur itinéraire à chaque itération, sur les temps simulés de la pointe (graine 1) ;
- à 70 000 trajets/h, les arrivées passent de 54 371 à 61 511, 64 816, puis 70 000 / 70 000 dès l'itération 3 ; les coincés passent de 6 149 à 356 à l'itération 4 ;
- à 100 000 trajets/h, les arrivées passent de 44 590 à 52 998 en une itération, puis l'essai a été interrompu par la limite de temps.

Le remède est l'étape 4a de la ROADMAP (routage itératif, `reassign_frac`, arrêt à stabilité des flux). Il n'est pas implémenté en V1.5.

Conséquence : le test de non-gridlock sur Paris à demande plausible ne peut pas passer en V1.5. Il existe sous la forme d'un essai ignoré, multi-graines, et non d'un critère :

```
cargo test --release --locked -p twin-core --test paris -- --ignored --nocapture
```

Grille 8×8 (tests de vérité, 10 graines, V/C a priori défini par la demande injectée) :

| Charge | V/C a priori | Résultat |
|---|---|---|
| Nominale | 0,73-0,80 | 0 coincé, tout arrive |
| Surcharge | 1,07-1,13 | vidangée en ≤ 3 h, 0 à 90 coincés |
| Forte surcharge | 1,52 | non vidangée en 4 h : 4 954 / 18 000 arrivés, 6 442 coincés (constat) |

Sans la rotation, la surcharge ne vide pas : mutant M13, t5 échoue.

**Sortie.** L'occupation rapportée vaut (véhicule-temps − surnombre) / (stockage × secondes), dans [0, 1]. Le surnombre est dans `overflow_veh_s`. Sur Paris à 50 000 trajets et 4 graines :
- occupation maximale : 1,0 ;
- 0,46 % des lignes ont un surnombre.

Sur la grille, le dépassement maximal est de 1 véhicule (assertion de t1).

**Connexité.** Le réseau compte 659 composantes fortement connexes ; la plus grande contient 93,9 % des nœuds. 897 arêtes sont hors de la grande CFC, dont 151 motorway. Elles sont simulées mais exclues des origines et destinations synthétiques. Le CLI affiche ces comptes. La demande V1.6 devra rattacher ses zones à la grande CFC.

**Graine.** La graine de simulation ne tire que l'ordre de service des arêtes entrantes. Sur la même demande, l'écart de temps perdu total entre deux graines est d'environ 0,02 %. L'IC du mémoire doit donc faire varier la demande : c'est le comportement par défaut du CLI, et `--demand-seed` fige la demande.

### Paramètres non décidés (PM) : effet chiffré, défauts inchangés

Chaque ligne fait varier un seul paramètre de la fixture. Copies JSON : `<scratchpad>/var/v_*.json`.
- Grille : 10 graines, vidange de 3 h.
- Paris : graine 1, vidange de 3 h.
- « Grille 13 k » = V/C a priori d'environ 1,1.

| Variante | Grille 9 k (nominale) | Grille 13 k | Paris 50 k | Paris 70 k |
|---|---|---|---|---|
| Défaut (5,5 m ; 300 s ; rouge intégral 2 s ; temps perdu 4 s) | 0 coincé, 68 s/véh | 10/10 vidangées, 91 coincés, 110 s/véh | tout arrive, 751 coincés, 25,2 km/h | 54 371-57 496 arrivés, 19,7 km/h |
| Stockage 7,5 m | 0 coincé, 68 s/véh | 6/10 vidangées, 19 690 non arrivés, 1 439 s/véh | tout arrive, 2 784 coincés, 23,6 km/h, fin 11,4 h | 42 459 arrivés, 17,2 km/h |
| stuck_time 150 s | identique | 10/10, 105 coincés, 103 s/véh | 1 555 coincés, 25,3 km/h | 65 091 arrivés |
| stuck_time 600 s | identique | 10/10, 163 coincés, fin max 9,9 h, 141 s/véh | 490 coincés, 24,9 km/h | 54 446 arrivés |
| Rouge intégral 1 s | identique au défaut | identique au défaut | non lancé | non lancé |
| Temps perdu 3 s/phase | 0 coincé, 60 s/véh | 10/10, 0 coincé, 77 s/véh | 633 coincés, 25,5 km/h | 54 739 arrivés |
| Temps perdu 5 s/phase | 0 coincé, 71 s/véh | 9/10, 3 223 non arrivés, 784 s/véh | 870 coincés, 25,2 km/h | 58 064 arrivés |

- **Rouge intégral.** Sans effet sur la simulation : pour un cycle donné, le vert effectif vaut C − n × temps perdu. Le rouge intégral ne change que le vert affiché. Seul `lost_time_per_phase_s` agit sur la capacité.
- **Bande d'occupation critique.** Dans le modèle, l'occupation critique vaut s × l_eff / v :
  - avec 5,5 m : 0,141 à 70 km/h, 0,198 à 50 km/h, 0,33 à 30 km/h ;
  - avec 7,5 m : 0,193, 0,27 et 0,45.

  La bande 12-15 % n'est tenue qu'à 70 km/h avec 5,5 m (t3 l'asserte seulement là).

Décision à PM :
- soit la bande se rapporte à une occupation de boucle (longueur de détection), non au stockage ;
- soit l_eff et s se calent par classe de voie.
Commande : `engine/target/release/cli.exe --network data/processed/network_paris.parquet --nodes data/processed/network_nodes.parquet --intersections data/processed/intersections.parquet --params engine/core/tests/data/params_v1.json --synthetic-trips 50000 --start-h 8 --hours 1 --drain-h 1 --seeds 1 --out <scratch>/p.parquet`.

## 2026-11-18 : V1.5, 3e passage (décisions PM, sim-engineer)

Changements de structure :
- stockage = max(1, floor(L × voies / `jam_spacing_m`)), 7,5 m (au lieu de 5,5 m) ;
- colonne `occupancy` = occupation de boucle virtuelle = `occupancy_eff_length_m` (5,5 m) × véhicule-temps / (L × voies × T), soit débit par voie × 5,5 m / vitesse d'espace (définitions d'Edie) ; l'ancien remplissage du stock passe dans `storage_fill` ;
- rotation d'interblocage : contrôle du feu et du crédit des têtes intermédiaires ; rotation sans crédit comptée dans `rotations_au_rouge` (Parquet, `SimOutput`, CLI) ;
- invariants vérifiés à chaque pas dans t1 (`Sim::check_invariants` : arête = itinéraire[pos], unicité, dépassement ≤ 1).

Même machine, même méthode que la section précédente (CLI, demande + routage + simulation, vidange ≤ 3 h, fixture avec 7,5 m).

| Trajets (h) | Graines | Heures simulées | Temps mur | s mur / h simulée | Arrivés / injectés | Coincés | Rotations au rouge |
|---|---|---|---|---|---|---|---|
| 30 000 | 1 | 1,58 | 3,74 s | 2,37 | 30 000 / 30 000 | 0 | 0 |
| 50 000 | 1 | 3,40 | 10,05 s | 2,96 | 50 000 / 50 000 | 2 784 | 4 |
| 50 000 | 4 (parallèle) | 15,40 | 34,89 s | 2,27 (débit agrégé) | 49 064 à 50 000 / 50 000 | 2 784 à 4 213 | 4 à 25 |

**Étiquette (finale, validator).** Pas de blocage à demande nominale (grille, V/C 0,73-0,80, 10 graines ; Paris ≤ 30 000 trajets/h synthétiques) ; rupture dès V/C ≈ 1,07 selon la graine ; à 50 000, blocage persistant sous routage figé (1 graine sur 2 non vidée en 3 h) ; 9,6 km/h non atteint.

Précision à 7,5 m : à 30 000 trajets/h (graines 1-3), tout arrive, 0 rotation au rouge, mais la règle du coincé sert 0, 53 et 7 fois (0 à 2 avec 5,5 m) ; 29,7-30,4 km/h. À 50 000, 2 graines sur 3 ne vident pas en 3 h (49 064 et 49 257 arrivés), 22,7-23,6 km/h.

**Grille, domaine de surcharge (balayage `balayage_surcharge_grille`, 10 graines, vidange 3 h).**

| Trajets | V/C a priori | 5,5 m, rotation étiquetée | 5,5 m, rotation stricte | 7,5 m, rotation étiquetée | 7,5 m, rotation stricte |
|---|---|---|---|---|---|
| 9 000 | 0,73-0,80 | 10/10, 0 coincé | 10/10 | 10/10, 0 coincé | 10/10 |
| 12 000 | 0,99-1,04 | 10/10, 0 coincé | 10/10 | 10/10, 0 coincé | 10/10 |
| 12 500 | 1,03-1,09 | 10/10 | non lancé | 10/10, ≤ 1 042 coincés, ≤ 31 rotations au rouge | non lancé |
| 12 900 | 1,06-1,13 | 10/10 | non lancé | **8/10** (graines 7 et 8) | non lancé |
| 13 000 | 1,07-1,14 | 10/10, ≤ 90 coincés, ≤ 3 rotations au rouge | 9/10 | 6/10 | 4/10 |
| 14 000 | 1,15-1,21 | 4/10 | 0/10 | 0/10 | 0/10 |

- Domaine d'abord déclaré par PM : V/C ≤ 1,13 (t5 à 12 900 trajets). Tenu avec 5,5 m, pas avec 7,5 m (graine 7, V/C 1,13 : 9 614 / 12 900 arrivés ; graine 8, V/C 1,08). **Aucun domaine en V/C n'est garanti** : le V/C a priori de l'arête critique ne sépare pas les graines tenues des graines bloquées. Mesures du validator, graine 8 : non vidée à 12 700 (V/C 1,067), 12 900 (1,079) et 13 000 (1,086). La rupture commence dès V/C ≈ 1,07 selon la graine.
- Rotation stricte = refusée si une tête intermédiaire n'a pas de crédit : elle ramène des blocages, d'où la rotation étiquetée gardée (consigne PM).
- Correction de la section précédente : à 12 900 trajets, la grille vide aussi sans rotation (mutant M13) ; M13 est tué par le test unitaire `interblocage_a_deux_aretes_resolu_par_rotation_apres_stuck_time` ; à 7,5 m et 12 500 trajets, il est aussi tué par t5 (validator).

**Diagramme fondamental (t3, occupation de boucle virtuelle).** Bande 12-15 % tenue à 70 km/h : occupation critique 0,1375 (analytique s × 5,5 / v = 0,141) ; 0,198 à 50 km/h, 0,33 à 30 km/h ; plafond 1 800 véh/h. Branche descendante assertée comme avant. Le stockage à 7,5 m borne l'occupation de boucle à 5,5 / 7,5 = 0,73 sur une arête pleine de plus de 7,5 m. Sur Paris (50 000, 4 graines), occupation maximale 1,079. Les 10 lignes au-dessus de 1 (graines 1-2, relevé du validator) sont sur des arêtes d'une voie de 15-16 m : stockage 2 plus un véhicule en dépassement qui reste toute l'heure (`overflow_veh_s` 3 400-3 600 s ; l'arête 4684 reste à S+1 pendant deux heures). En blocage, le dépassement d'un véhicule n'est donc pas transitoire. Les arêtes de moins de 5,5 m ont une occupation nulle. Part des lignes 8 h au-dessus de 15 % : 3,4 % (0,7 % à 30 000).

**Sensibilité stuck_time (Paris, graine 1, 7,5 m).**

| stuck_time | 30 000 : arrivés, coincés | 50 000 : arrivés, coincés, rotations au rouge, vitesse 8 h |
|---|---|---|
| 150 s | 30 000, 2 | 50 000, 4 842, 24, 23,7 km/h |
| 300 s (défaut) | 30 000, 0 | 50 000, 2 784, 4, 23,6 km/h |
| 600 s | 30 000, 0 | 49 408, 2 391, 11, 23,2 km/h |

Temps perdu 4 s/phase et rouge intégral 2 s : inchangés (source en cours de recherche).
Commandes : `PT_N=30000,50000 PT_SEEDS=1,2,3 cargo test --release --locked -p twin-core --test paris paris_balayage_de_demande -- --ignored --nocapture` (ajouter `PT_PARAMS=<json>` pour les variantes) ; `PT_N=12500,12900 PT_JAM=5.5 cargo test --release --locked -p twin-core --test truth balayage_surcharge_grille -- --ignored --nocapture`.

**Décision PM (après le 3e passage) : `jam_spacing_m` = 7,5 m maintenu.** L'assertion de surcharge de t5 tient à 12 500 trajets (V/C 1,03-1,09) : 10/10 graines vidangées en ≤ 3 h. **Ce n'est pas un domaine garanti** : à ce point, la graine 7 (V/C 1,07) compte 1 042 coincés et 31 rotations au rouge, et finit à 38 449 s, contre environ 32 700 s pour les autres. La rupture commence dès V/C ≈ 1,07 selon la graine. Constat imprimé par t5 sans assertion : 12 900 trajets (V/C 1,06-1,13), 8/10 vidangées ; 14 000 trajets (V/C 1,15-1,21), 0/10. Assertion inchangée (vidange complète pour chaque graine) ; seuls le point d'essai et le domaine déclaré changent. Nominal inchangé : 9 000 trajets, 0 coincé, 0 rotation au rouge. `cargo test --release --locked` : vert.

**Réserves (validator, 3e passage).**
- M19 survit : la garde de rotation sur une tête intermédiaire qui n'a pas fini son parcours (pas d'arête suivante) n'est pas testée.
- Le « 0 rotation au rouge » exigé à demande nominale est vide : toute rotation incrémente aussi `stuck`, déjà asserté à 0.
- L'occupation de boucle virtuelle est uniforme sur l'arête. Elle plafonne à 5,5 / 7,5 = 0,73 sur une arête pleine : la classe « bloqué > 50 % » est à qualifier.
- `jam_spacing_m` = 7,5 m reste une proposition, source à vérifier.
