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

## 2026-11-18 : V1.7, 1re série, INVALIDÉE (sim-engineer)

> **INVALIDÉE.** `read_trips` lisait les colonnes `origin` / `destination` du Parquet V1.6 comme des edge_id, alors qu'elles portaient des node_id. Tous les chiffres de cette série sont faux : temps, indicateurs, secteur, projection. Les « 3 087 non routables » et les « constats sur la demande » ci-dessous en sont un artefact. La série est conservée telle quelle pour trace. **Remplacée par la 2e série (section suivante).**

**Demande `demand/provisional.parquet`, STATUT « provisoire »** (MOBPRO voiture + gravitaire, facteur 2,388, non calée). Les chiffres de cette section mesurent un coût de calcul ; ils ne valident ni la demande ni le moteur.

**Machine (PC de PM).** Intel Core Ultra 5 125H : 14 cœurs physiques (hybride P/E/LP-E), 18 fils logiques, 3,6 GHz max ; 31,5 Go de RAM (33 820 106 752 o) ; Windows 11 Professionnel ; rustc 1.94.0, `cargo build --release --locked`. Machine non isolée, pas d'affinité de cœur : la dispersion des temps est réelle (voir plus bas).
**Paramètres.** Fixture `engine/core/tests/data/params_v1.json`, comme les sections V1.5. Pas dt = 1 s ; jam_spacing 7,5 m.

**Instrumentation ajoutée (CLI, sans changement de la dynamique).**
- `--trips <parquet>` : lit une liste de trajets déjà tirés (`origin`, `destination` = edge_id, `depart_s`). La demande est alors la même pour toutes les graines ; la graine ne tire que l'ordre de service aux nœuds.
- `--sector-edges <parquet>` : mode secteur seul. Le moteur n'a **pas** de mode frontière figée natif. Ce mode en est une **approximation** :
  - itinéraires calculés sur Paris entier ;
  - chaque itinéraire est découpé en tronçons dans le secteur ; l'entrée d'un tronçon a lieu à l'heure du parcours à vide (coût de routage), pas à l'heure simulée ;
  - seul le sous-réseau est simulé, avec les plans de feux de Paris conservés (cycle, verts, décalage) ;
  - la sortie du secteur se fait sans contrainte aval, et aucune remontée de file ne vient de l'extérieur.
- Temps mur par graine séparés : « demande+routage » et « simulation ».
- Tests : `engine/core/tests/sector.rs` (5 tests). Ils vérifient la découpe, les plans conservés, la conservation dans le secteur et la lecture des trajets. Avec un secteur égal au réseau, la sortie est identique bit à bit à celle de Paris.

**Secteur.** **Secteur provisoire, non choisi par PM** : zone de rang 1 de `data/processed/secteurs_candidats.parquet` (Rapée / Austerlitz / Bercy). Fenêtre de 1 500 m depuis (653 000 ; 6 860 000) en Lambert-93. Arête retenue si le milieu de `geom_xy` est dans la fenêtre, comme dans `pipeline/pipeline/sectors.py`. Résultat : 425 arêtes, 33,97 km (identique à `km_aretes`), 271 nœuds, 67 plans de feux.

**RAM.** Pic du processus = `PeakWorkingSet64` et `PeakPagedMemorySize64` (octets privés), lus par .NET `System.Diagnostics.Process` toutes les 50 ms. Le pic est tenu par Windows : la sonde ne peut manquer que les 50 dernières ms. Le pic ne change pas entre 1 et 3 graines, ni entre Paris et le secteur. Il vient donc probablement de la lecture complète des 1,41 M lignes du fichier de trajets (8 colonnes, dont 5 de texte). Non vérifié par profilage.

Fenêtre : départs 8 h-9 h, soit 80 216 trajets. 3 087 sont non routables (3,8 %), 77 129 injectés, 68 098 itinéraires distincts. Une « h simulée » compte la vidange.

### Paris entier (22 594 arêtes)

| Vidange | Fils rayon | Graines | h simulées | Mur simulation (CLI) | s mur / h simulée | Par graine : demande+routage / simulation | Mur processus | RAM pic (WS / privé) |
|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 1, 2, 3 (en série) | 3,00 | 40,45 s | 13,48 | 5,3-8,5 s / 4,4-7,7 s | 40,8 s | 268 / 313 Mo |
| 0 | 18 | 1 | 1,00 | 4,87 s | 4,87 | 0,58 s / 4,27 s | 5,2 s | 268 / 313 Mo |
| 0 | 18 | 1, 2, 3 | 3,00 | 6,90 s | 2,30 (débit agrégé) | 1,59 s / 5,1-5,3 s | 7,2 s | 268 / 313 Mo |
| 0 | 18 | 1 à 12 | 12,00 | 20,79 s | 1,73 (débit agrégé) | 4,7-6,4 s / 13,6-14,3 s (graines 1-3) | 21,1 s | 530 / 595 Mo |
| 3 h | 18 | 1 | 4,00 | 168,86 s | 42,2 | 0,65 s / 168,2 s | 169,2 s | 268 / 313 Mo |
| 3 h | 18 | 1, 2, 3 | 12,00 | 102,04 s | 8,50 (débit agrégé) | 1,64 s / 90,3-100,4 s | 102,4 s | 268 / 313 Mo |

**Indicateurs de la simulation (vidange de 3 h, graines 1-3, routage figé).**
- **Gridlock : la demande ne se vide pas.** Après 4 h, 31 656, 31 211 et 30 815 véhicules sur 77 129 sont arrivés (41 %), et 45 473 à 46 314 sont encore en cours.
- Coincés : 18 917, 18 106 et 17 350. Rotations au rouge : 83, 95 et 82.
- Heure 8 :
  - 26 610 à 26 857 arrivés ;
  - 3 054 à 3 179 coincés ; 4 à 10 rotations au rouge ;
  - vitesse d'Edie (véh-km sortis / véh-h présents) de 12,4-12,5 km/h, réseau vide à 8 h ;
  - stock à plus de 90 % sur 0,2 % des arêtes.
- Heures 9 à 11 :
  - vitesse de 0,1 à 0,9 km/h ;
  - stock à plus de 90 % sur 8,5 à 9,2 % des arêtes.
- **Le gridlock fausse le temps mur.** L'heure de pointe fluide coûte 4,3-5,3 s de simulation par graine (3 graines en parallèle). Une heure en blocage coûte environ 28-32 s, soit environ 6 fois plus. Le surcoût vient probablement de la règle du coincé et de la recherche de rotation ; non profilé.
- Le temps à demande adaptée, sans blocage, est à remesurer après l'étape 4a.
- **Dispersion.** Même configuration à 1 graine et vidange de 3 h : 168 s au 1er passage, contre 90-100 s par graine au passage à 3 graines. En série sur 1 fil : simulation de 4,4 à 7,7 s par graine. Ordre de grandeur : ±40 à 80 %, attribué au CPU hybride (cœurs P/E) et à une machine non isolée.
- Le routage profite des fils (5,3-8,5 s sur 1 fil, 0,6 s sur 18 fils). Une simulation de graine reste mono-fil. Le parallélisme utile est donc entre graines ou plans : 12 graines prennent 20,8 s, contre environ 162 s en série, soit une accélération d'environ 7,8 sur 14 cœurs.

**Constats sur la demande V1.6, à transmettre à data-engineer.**
- Les 3 087 trajets non routables viennent d'origines ou de destinations hors usage. Pour 8-9 h :
  - 1 761 origines sont sur des arêtes `exclue` et 494 sur des arêtes `acces_porte_sortant` ;
  - 623 destinations sont sur des arêtes `exclue` et 552 sur des arêtes `acces_porte_entrant` (comptes avec chevauchements).
- Ces comptes contredisent la règle du DEC-log V1.6, selon laquelle l'origine est sur une arête `scc` ou `acces_porte_entrant`, et la destination sur une arête `scc` ou `acces_porte_sortant`.
- 86,6 % des trajets de 8-9 h ont une porte en origine ou en destination : la saturation des portes est un suspect du blocage. Non diagnostiqué.

### Secteur seul (frontière figée approchée ; secteur provisoire, non choisi par PM)

Les 80 216 trajets de 8-9 h donnent 14 366 tronçons dans le secteur (997 itinéraires). La dernière entrée a lieu à 33 642 s (9 h 20) : la fenêtre de libération est prolongée jusque-là.

| Vidange | Fils | Graines | h simulées | Mur (CLI) | Par graine : routage Paris + découpe + routage secteur / simulation | Mur processus | RAM pic (WS / privé) |
|---|---|---|---|---|---|---|---|
| 0 | 1 | 1, 2, 3 (en série) | 4,04 | 16,11 s | 5,3 s / 0,05 s | 16,4 s | 267 / 313 Mo |
| 0 | 18 | 1, 2, 3 | 4,04 | 1,82 s | 1,73 s / 0,05-0,06 s | 2,1 s | 267 / 313 Mo |
| 3 h | 18 | 1, 2, 3 | 5,18 | 1,73 s | 1,64 s / 0,05 s | 2,0 s | 268 / 313 Mo |

- **Simulation seule : environ 0,03-0,04 s mur par heure simulée.** Paris coûte 4,3-7,7 s par heure de pointe fluide, soit environ 100 à 200 fois plus (ADR-001 supposait 5 fois).
- Le mur du CLI en mode secteur est dominé par le routage sur Paris, refait à chaque graine. Dans l'AG, il se ferait une fois par journée type.
- Indicateurs (vidange de 3 h) : tout arrive (14 366 / 14 366), fin entre 9,71 et 9,74 h, 32 à 34 coincés, 0 rotation au rouge. Vitesse d'Edie : 13,6-13,8 km/h à 8 h, 8,6-8,9 km/h à 9 h.
- **Le secteur fluide est incohérent avec un Paris bloqué.** Les flux de bordure supposent des entrées à l'heure du parcours à vide, alors que dans Paris simulé une grande part de ces véhicules n'atteint jamais le secteur. Les flux de bordure devront venir d'un Paris simulé sans blocage.

### Projection h-cœur pour l'AG (ADR-001 ; ROADMAP 9a-9d)

h-cœur = temps mur × cœurs physiques occupés (14 sur le PC de PM), contention comprise.

Coûts unitaires mesurés et marges :

| Unité | Mesure | Valeur retenue |
|---|---|---|
| u_S : évaluation secteur (1 pointe + vidange, environ 1,7 h simulée) | 0,05-0,06 s | 0,05-0,5 s-cœur (marge ×10 : demande calée plus lourde, plans terrain, calcul de la fitness) |
| u_P : heure Paris fluide | 10-16 s seul sur 1 fil (routage + simulation) ; 20,8 s × 14 / 12 = 24 s-cœur avec 12 graines concurrentes | 10-24 s-cœur |
| Itération adaptative Paris (pointe + vidange 1,5-2 h + recalcul de `reassign_frac` = 10 %) | non mesurée | 15-50 s-cœur |
| K, itérations jusqu'à des flux stables à 2 % près | hypothèse : 10-30 (l'essai V1.5 levait le blocage en 3-4 itérations) | 10-30 |
| Évaluation Paris adaptée = K × itération | — | 150-1 500 s-cœur, soit 0,04-0,42 h-cœur |

| Bloc | Hypothèse | Évaluations | h-cœur |
|---|---|---|---|
| Niveau 1 : AG secteur (9a) | population 50 × 100 générations × 3 journées × 3 réplications | 45 000 × u_S | 0,6-6 par relance |
| 10 relances (9b) | — | 450 000 × u_S | 6-63 |
| Flux de bordure | 1 Paris adapté par journée type | 3 | < 2 |
| Rejeu (ADR-001) | 50 meilleurs + référence, 3 journées, 10 graines, 1 réglage p_guided / évaporation | 1 530 | 64-640 |
| Grille 9c | 3 p_guided × évaporation oui/non, soit ×6 sur le rejeu | 9 180 | 380-3 800 |
| Robustesse (9d) | 5 plans × 6 scénarios (demande ±10/±20 %, capacité ±10 %) × 10 graines × 3 journées | 900 | 38-375 |

**Fourchette.**
- **Environ 110 à 1 080 h-cœur** avec un seul réglage d'adaptation. **Environ 430 à 4 240 h-cœur** avec la grille 9c complète. ADR-001 estimait environ 1 000.
- Paris adapté (rejeu + robustesse) pèse plus de 90 % du total ; le niveau 1 est presque négligeable.
- Sur le PC de PM (mémoire non limitante : environ 0,6 Go pour 12-14 graines), le temps mur vaut h-cœur / 14 à h-cœur / 7,8. Le premier diviseur vaut si le coût unitaire compte déjà la contention à 14 cœurs ; le second correspond à l'accélération mesurée de 7,8 par rapport à un fil seul. Cela fait :
  - 1 080 h-cœur : 77 à 140 h mur au pire avec un réglage ;
  - 4 240 h-cœur : 300 à 545 h mur avec la grille complète.

**Multiplicateurs hors fourchette.**
- Gridlock persistant sous adaptation : ×6 sur u_P. Ce serait un bug à corriger, pas un coût à budgéter.
- Évaluation sur la journée 7-21 h au lieu de la pointe : ×7 à ×14.
- Demande calée plus forte que la V1.6 : non chiffré.

**Seuil ROADMAP 1c (4 min-cœur par heure simulée).**
- Paris fluide : 0,2-0,4 min-cœur par heure simulée.
- Paris bloqué : environ 0,5-0,7 min-cœur par heure simulée (28-42 s mur par heure bloquée et par graine).
- Les deux sont sous le seuil, sur la demande provisoire. Décision à PM.

**Commandes** (depuis la racine ; `S` = répertoire de travail).
- Lancement : `RAYON_NUM_THREADS=<1|18> engine/target/release/cli.exe --network data/processed/network_paris.parquet --nodes data/processed/network_nodes.parquet --intersections data/processed/intersections.parquet --params engine/core/tests/data/params_v1.json --trips demand/provisional.parquet --start-h 8 --hours 1 --drain-h <0|3> --seeds 1,2,3 [--sector-edges $S/sector1_edges.parquet] --out $S/<x>.parquet`.
- Le pic de RAM est relevé par un script PowerShell qui lance le processus et lit `PeakWorkingSet64` et `PeakPagedMemorySize64`.
- Arêtes du secteur : script Python, même règle que `sectors.py`. Indicateurs : vitesse d'Edie depuis le Parquet de sortie (véh-temps = occupation × L × voies × 3 600 / 5,5).
- Scripts dans le scratchpad de la session, non versionnés.

## 2026-11-18 : V1.7, 2e série, demande V1.6 v2 « provisoire » (sim-engineer)

**Correction.** `read_trips` lit désormais `origin_edge` et `destination_edge` (edge_id de `network_paris.parquet`) ; `origin` / `destination` (node_id) ne sont plus lus. Colonne absente : erreur typée `EngineError::Invalid("colonne absente : origin_edge")`. Tests dédiés dans `engine/core/tests/sector.rs` : lecture avec colonnes node_id leurres (valeurs qui ne sont pas des arêtes) ; refus d'un edge_id inconnu ; refus de l'ancien format. `demand/provisional.parquet` v2 (data-engineer), mêmes totaux : 1 407 740 trajets/j, 80 216 en 8-9 h.

Machine, paramètres, secteur (425 arêtes, 271 nœuds, 67 plans ; secteur provisoire, non choisi par PM), méthode RAM et commandes : identiques à la 1re série. Chiffres de coût de calcul ; ils ne valident ni la demande ni le moteur.

Fenêtre 8 h-9 h : 80 216 trajets, **0 non routable**, 80 216 injectés, 74 183 itinéraires distincts.

### Paris entier (22 594 arêtes)

| Vidange | Fils rayon | Graines | h simulées | Mur simulation (CLI) | s mur / h simulée | Par graine : demande+routage / simulation | Mur processus | RAM pic (WS / privé) |
|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 1, 2, 3 (en série) | 3,00 | 63,06 s | 21,0 | 12,7-14,8 s / 6,9-7,3 s | 64,6 s | 281 / 326 Mo |
| 0 | 18 | 1 | 1,00 | 6,97 s | 6,97 | 0,90 s / 6,05 s | 7,3 s | 281 / 326 Mo |
| 0 | 18 | 1, 2, 3 | 3,00 | 11,89 s | 3,96 (débit agrégé) | 2,99 s / 8,75-8,86 s | 12,2 s | 281 / 326 Mo |
| 0 | 18 | 1 à 12 | 12,00 | 28,85 s | 2,40 (débit agrégé) | 12,7-12,8 s / 13,2-15,8 s (graines 1-3) | 29,4 s | 507 / 570 Mo |
| 3 h | 18 | 1 | 4,00 | 52,55 s | 13,1 | 0,95 s / 51,6 s | 53,0 s | 281 / 326 Mo |
| 3 h | 18 | 1, 2, 3 | 12,00 | 55,19 s | 4,60 (débit agrégé) | 2,59 s / 47,9-52,5 s | 55,7 s | 281 / 326 Mo |

Le routage sur 1 fil coûte plus qu'à la 1re série (12,7-14,8 s contre 5,3-8,5 s) : 74 183 itinéraires contre 68 098, et origines désormais réparties sur les bonnes arêtes. RAM : +13 Mo, deux colonnes lues en plus.

**Indicateurs (vidange de 3 h, graines 1-3, routage figé).**
- À 9 h (fin de la fenêtre) : 50 802 à 50 975 arrivés, 29 241 à 29 414 en cours, 430 à 465 coincés, 0 rotation au rouge.
- Après 4 h : **63 832 / 64 412 / 64 359 arrivés sur 80 216 (80 %)**, 15 804 à 16 384 encore en cours ; 5 127 à 5 226 coincés ; 36 à 42 rotations au rouge.
- Vitesse d'Edie (véh-km sortis / véh-h présents) :
  - heure 8 : 19,1-19,2 km/h ; 320 000 véh-km ; stock à plus de 90 % sur 0,1 % des arêtes ;
  - heure 9 : 3,1-3,6 km/h ; heures 10-11 : 0,1-0,4 km/h ; stock à plus de 90 % sur 1,9-2,3 % des arêtes (environ 430-520 arêtes).
- **Blocage partiel persistant sous routage figé.** Sans nouvelle demande après 9 h, 16 000 véhicules restent pris dans des files localisées (environ 2 % des arêtes saturées) qui ne se vident pas en 3 h, malgré la règle du coincé et la rotation. Le test 5 (pas de blocage généralisé) porte sur la demande nominale, que cette demande provisoire non calée n'est pas ; le blocage reste à diagnostiquer avant tout résultat. 86,6 % des trajets de 8-9 h ont toujours une porte en origine ou en destination : les portes restent le premier suspect. Non diagnostiqué.
- La vitesse de l'heure 8 (19 km/h) dépasse la cible de 9,6 km/h ± 15 % (moyenne 7-21 h) ; demande non calée, simple signal pour le calage, pas un verdict.
- **Coût du blocage.** L'heure fluide coûte 6-9 s de simulation par graine ; une heure de vidange bloquée environ 13-15 s, soit environ 2 fois plus (6 fois à la 1re série).
- **Dispersion.** Simulation de l'heure fluide : 6,05 s seule, 8,8 s à 3 graines, 13-16 s à 12 graines concurrentes (contention mémoire et cœurs E). Accélération mesurée à 12 graines : environ 252 s en série (12 × 21 s) contre 28,85 s, soit environ 8,7 sur 14 cœurs.

### Secteur seul (frontière figée approchée ; secteur provisoire, non choisi par PM)

Les 80 216 trajets donnent 8 538 tronçons dans le secteur (1 058 itinéraires). Dernière entrée à 33 473 s (9 h 18) : fenêtre de libération prolongée jusque-là.

| Vidange | Fils | Graines | h simulées | Mur (CLI) | Par graine : routage Paris + découpe + routage secteur / simulation | Mur processus | RAM pic (WS / privé) |
|---|---|---|---|---|---|---|---|
| 0 | 1 | 1, 2, 3 (en série) | 3,90 | 45,26 s | 13,8-15,7 s / 0,06-0,07 s | 45,6 s | 281 / 327 Mo |
| 0 | 18 | 1, 2, 3 | 3,90 | 2,74 s | 2,65 s / 0,04 s | 3,1 s | 281 / 326 Mo |
| 3 h | 18 | 1, 2, 3 | 3,96 | 3,08 s | 2,86-2,97 s / 0,07-0,08 s | 3,5 s | 281 / 326 Mo |

- **Simulation seule : environ 0,03-0,06 s mur par heure simulée.** Paris coûte 6-9 s par heure de pointe fluide, soit environ 100 à 200 fois plus (ADR-001 supposait 5 fois). Le mur du CLI reste dominé par le routage sur Paris, refait à chaque graine ; dans l'AG il se ferait une fois par journée type.
- Indicateurs (vidange de 3 h) : tout arrive (8 538 / 8 538), fin à 33 550 s (9,32 h), 0 coincé, 0 rotation. Sans vidange : 3 en cours à la fin. Vitesse d'Edie : 30,3 km/h à 8 h (10 216 véh-km), 10,1-10,2 km/h à 9 h (1 596 véh-km).
- Les 3 graines donnent les mêmes indicateurs au dixième près : sans conflit aux nœuds, l'ordre de service tiré par la graine ne change presque rien.
- **Le secteur fluide reste incohérent avec un Paris partiellement bloqué.** Les entrées sont à l'heure du parcours à vide ; les flux de bordure devront venir d'un Paris simulé sans blocage.

### Projection h-cœur pour l'AG (ADR-001 ; ROADMAP 9a-9d), recalculée

Mêmes définitions et mêmes blocs que la 1re série ; seuls les coûts unitaires changent.

| Unité | Mesure | Valeur retenue |
|---|---|---|
| u_S : évaluation secteur (environ 1,3 h simulée) | 0,04-0,08 s | 0,05-0,5 s-cœur (marge ×10 inchangée) |
| u_P : heure Paris fluide | 6-7 s de simulation seule ; 21 s avec routage sur 1 fil ; 28,85 s × 14 / 12 = 34 s-cœur à 12 graines concurrentes | 7-34 s-cœur |
| Itération adaptative Paris (pointe + vidange 1,5-2 h + recalcul de 10 %) | non mesurée | 20-60 s-cœur |
| K, itérations jusqu'à des flux stables à 2 % près | hypothèse inchangée | 10-30 |
| Évaluation Paris adaptée = K × itération | — | 200-1 800 s-cœur, soit 0,056-0,5 h-cœur |

| Bloc | Évaluations | h-cœur (2e série) | h-cœur (1re série, invalidée) |
|---|---|---|---|
| Niveau 1 : AG secteur, 1 relance (9a) | 45 000 × u_S | 0,6-6 | 0,6-6 |
| 10 relances (9b) | 450 000 × u_S | 6-63 | 6-63 |
| Flux de bordure | 3 | < 2 | < 2 |
| Rejeu (50 meilleurs + référence, 3 journées, 10 graines, 1 réglage) | 1 530 | 85-765 | 64-640 |
| Grille 9c (×6 sur le rejeu) | 9 180 | 510-4 590 | 380-3 800 |
| Robustesse (9d) | 900 | 50-450 | 38-375 |

**Fourchette.**
- **Environ 140 à 1 280 h-cœur** avec un seul réglage d'adaptation (1re série : 110-1 080). **Environ 570 à 5 100 h-cœur** avec la grille 9c complète (1re série : 430-4 240). ADR-001 estimait environ 1 000.
- Paris adapté pèse toujours plus de 90 % du total.
- Temps mur sur le PC de PM = h-cœur / 14 à h-cœur / 8,7 : 1 280 h-cœur donnent 91 à 147 h mur ; 5 100 h-cœur donnent 365 à 585 h mur. Mémoire non limitante (0,57 Go pour 12 graines).
- Multiplicateurs hors fourchette inchangés : blocage persistant sous adaptation (×2 sur u_P désormais, et c'est un bug à corriger), journée 7-21 h au lieu de la pointe (×7 à ×14), demande calée plus forte (non chiffré).

**Seuil ROADMAP 1c (4 min-cœur par heure simulée).** Paris fluide : 0,1-0,6 min-cœur par heure simulée (simulation seule jusqu'à 12 graines concurrentes avec routage). Paris bloqué : environ 0,25-0,3 min-cœur. Sous le seuil, sur la demande provisoire. Décision à PM.

**Codes de sortie.** Les 10 lancements de cette série : exit 0. `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test --release --locked` : exit 0 ; 23 tests passés, 3 ignorés (inchangés, échelle Paris), dont 6 dans `sector.rs`.

## B3 / P1 : retirage par graine, diagnostics, réaffectation adaptative (sim-engineer, 2026-11-20)

PC de PM, 18 fils rayon. Détail : `docs/reports/P1_routage_capacite_v1.md`.

| Cas | Mesure |
|---|---|
| 8-9 h, graines 1-3, liste figée, avant/après les diagnostics (anneaux 60 s, coincés distincts) | simulation 3,79-3,94 s par graine (avant : 3,73-3,79 s) ; Parquet identique |
| 8-9 h, graines 1-3, `--redraw` (B3) | demande + routage 2,37 s par graine (liste figée : 2,22-2,35 s) ; lecture de la table 0,7 s une fois |
| Journée 0-24 h + 1 h de vidange, graine 1, `--assign`, 2 réaffectations | simulations 9 032 / 7 701 / 7 387 s mur (295-361 s par heure simulée, 1 cœur) ; réaffectation de 141 000 trajets : 4,6 s (18 fils) ; total 24 132 s |

- Le routage (statique et dépendant du temps) est déjà parallèle (rayon) et pèse 0,05 % du temps mur de P1. Le temps est dans la simulation d'une graine, séquentielle par construction. Aucun changement de parallélisme ; test `p1_reaffectation_identique_a_1_et_n_fils` (Parquet octet à octet à 1 et 6 fils).
- Simulation sous blocage : 75 à 90 fois plus lente qu'en fluide (3,9 s par heure). Hypothèse (non profilée) : rotations retentées à chaque pas sur les arêtes bloquées.

## P1-G : profil du pas sous blocage, mémo de la rotation, critères G1, coût du relative gap (sim-engineer, 2026-11-20)

PC de PM, 18 fils rayon, binaire release. Détail : `docs/reports/P1G_T2_v1.md`.

**Profil du pas (Paris 0-9 h, graine 1, liste figée, déjà bloqué ; chronométrage par phase intégré à `SimOutput.profile`).**

| Phase | Avant | Après (mémo exact + raccourci « arête non pleine ») |
|---|---|---|
| Simulation totale | 184,6-186,4 s (20,6-20,8 s par heure simulée) | 55,9 s (6,2 s par heure simulée), ×3,3 |
| Nœuds (sorties de file) | 171,1 s | 44,8 s |
| dont recherche de rotation (`try_rotate`) | 147,4 s (80 %) ; 21,7 M appels, 91 réussites, 2,34 G arêtes parcourues | 27,3 s (49 %) ; mêmes appels et réussites, 0,68 G arêtes |
| Crédits de sortie (feux) | 11,3 s | 9,2 s |
| Occupation, anneaux, départs, origines | 2,2 s | 1,9 s |
| Parquet | SHA `fec522b2…5718` | identique |

- 8-9 h + 1 h de vidange, graine 1 : Parquet identique avant/après (SHA `5a265361…a233`).
- Où va le temps : dans la recherche, à chaque pas et pour chaque tête de file coincée, d'un cycle de files pleines ; 99,9996 % des recherches échouent. Le mémo marque les arêtes d'une chaîne qui a échoué et l'oublie dès qu'une file bouge (époque) : il est exact, d'où le SHA inchangé.
- Le reste du temps de rotation (27 s) vient des chaînes rejouées après chaque mouvement de file. Aller plus loin demanderait une invalidation locale (non faite).
- Blocage plus profond (0-14 h, graine 1, après le mémo, sans mesure « avant » à cette profondeur) : 671,9 s de simulation (48 s par heure simulée ; environ 123 s par heure pour 9-14 h) ; 507 765 véhicules encore en route ; la rotation pèse encore 467 s (70 %) pour 202 M recherches et 277 réussites. Le coût croît avec la taille du blocage : c'est un symptôme à supprimer (anneaux), pas un régime à optimiser.

**Plus courts chemins et déterminisme 1/N fils (G4).** Le routage statique, le routage dépendant du temps et le relative gap sont parallèles (rayon, sommes séquentielles). Paris 8-9 h + 1 h, graine 1, `--assign --max-iterations 2` : Parquet identique à 1 et 18 fils (SHA `e1f8bb9a…bdb7`) ; 100,7 s mur à 1 fil, 26,8 s à 18 fils. Test `t2_deterministe_et_identique_a_1_et_n_fils` (réseau jouet, T2 actif, 1 et 6 fils).

**Coût d'une itération de réaffectation, Paris 8-9 h + 1 h, par graine (s-cœur).**

| Poste | 1 fil | Commentaire |
|---|---|---|
| Simulation 2 h | 5,5-5,7 s (7-11 s à 3 graines concurrentes) | séquentielle par graine |
| Relative gap (80 216 Dijkstra dépendants du temps) | 24,2-24,9 s | le poste le plus lourd ; 2,5 s mur à 18 fils |
| Réaffectation de 10 % des guidés | 1,2-1,3 s | |

Test G3 (3 graines, 5 réaffectations, 6 simulations) : 95-104 s mur par variante.

**Projection NAS (i7-14700, 28 fils : 8 cœurs P + 12 cœurs E). Hypothèse non mesurée** : un fil du NAS vaut un fil du PC sur les cœurs P, 0,6 sur les cœurs E. Capacité effective : 8 + 12 × 0,6 ≈ 15 cœurs PC, au mieux 28 fils (fourchette 15-28).

| Campagne | s-cœur | Mur NAS |
|---|---|---|
| G3 : 10 graines, 8-9 h + 1 h, 5 réaffectations, gap à chaque itération | 10 × 6 × 32 ≈ 1 900 | 1,2-2,2 min, plancher 6 × 6 s de simulation séquentielle = 36 s |
| Même chose sans gap aux itérations intermédiaires (gap à la dernière) | 10 × (6 × 7 + 25) ≈ 670 | ≈ 1 min (plancher séquentiel) |
| G5 : journée 0-24 h + 1 h, 1 graine, 20 réaffectations | 21 simulations × 2 200-2 800 s (295-361 s par heure simulée avant le mémo, ÷3,3, extrapolé) + 21 gaps × ≈ 100 s | 13-17 h mur : simulation séquentielle d'une graine, le NAS n'accélère que le gap |
| Rejeu AG (1 530 évaluations Paris adaptées, K = 10-30 itérations de 2 h, sans gap intermédiaire) | 1 530 × K × 7 ≈ 107 000-321 000 (30-90 h-cœur) | 1-6 h mur |

- Le gap à chaque itération coûte 4 à 5 fois la simulation. En campagne, le calculer seulement à la dernière itération (ou sur un échantillon de trajets) diviserait le coût par 3 à 4 : décision à PM.
- Le temps mur d'une graine reste borné par sa simulation séquentielle : le NAS gagne sur le nombre de graines en parallèle, pas sur une journée seule.

### P1-G v2 (2026-11-20) : provenance, critères, départ à 7 h

- Changements de structure légers :
  - `rings()` remplace le cœur de `ring_sizes()` et renvoie les arêtes de chaque anneau au lieu de leur seule taille ;
  - deux compteurs ajoutés au pas : `t2_refus` et `en_cours_fin`.
- Sorties identiques sur les tests (déterminisme 1/N fils vert).
- Le coût du hachage SHA-256 des entrées et de la sortie n'est pas mesuré à part.
- Runs 7-9 h + 1 h de vidange, 3 graines, 5 réaffectations, p = 0,5 :
  - trois runs lancés en même temps sur le PC, soit 9 simulations concurrentes sur 18 fils ;
  - 35-61 s de simulation par itération, pour 3 h simulées, soit **12-20 s par heure simulée** sous cette contention ;
  - gap de 7-40 s par itération ;
  - 7-8 min mur par run.

## P1-H : stockage minimal (option), journal des anneaux, parallélisme des itinéraires (sim-engineer, 2026-11-20)

- Changements de structure :
  - `EdgeConsts::new` applique un plancher de stockage optionnel (`engine.min_storage_veh`, `--min-storage`, désactivé par défaut) ;
  - `Sim` garde un journal des anneaux (`ring_log`), alimenté par le relevé existant toutes les 60 s ;
  - export CSV optionnel (`--ring-log`).
- Mesure H4 : Paris 8-9 h + 1 h, graine 1, `--assign --max-iterations 2`, demande de base, PC sans autre charge, binaire release du 2026-11-20.

| Variante | Fils rayon | Mur total | Par itération : simulation / gap / routage | Par heure simulée (simulation seule) | Parquet SHA-256 |
|---|---|---|---|---|---|
| défaut (avant : P1-G) | 1 / 18 | 100,7 s / 26,8 s | non relevé | non relevé | `e1f8bb9a…bdb7` |
| défaut (après) | 1 | 96,96 s | 5,9 / 24,1 / 1,3 s | ≈ 2,6 s | `e1f8bb9a…bdb7` |
| défaut (après) | 18 | 23,36 s | 5,6 / 2,2 / 0,1 s | ≈ 2,6 s | `e1f8bb9a…bdb7` |
| `--min-storage 3` | 1 | 93,97 s | 5,3 / 23,0 / 1,2 s | ≈ 2,6 s | `eeaac6de…7bf5` |
| `--min-storage 3` | 18 | 23,28 s | 5,2 / 2,3 / 0,1 s | ≈ 2,6 s | `eeaac6de…7bf5` |

- Lecture :
  - Le Parquet est identique à 1 et 18 fils, et identique à P1-G par défaut. Le journal des anneaux ne coûte rien de mesurable.
  - Tous les plus courts chemins sont déjà parallèles : routage initial, réaffectation et gap. Le gap gagne un facteur 11.
  - La simulation, séquentielle, domine désormais le temps mur d'une graine (environ 5 s par itération de 2 h simulées).
- Runs P1-H de pointe (7-9 h + 1 h, 3 graines, 5 réaffectations), lancés à 6 ou 7 en même temps sur 18 fils : 1 870 à 2 230 s mur par run sous cette contention. Ce temps n'est pas comparable à la mesure ci-dessus.

## H8 : règle des demi-tours, routage par arêtes (sim-engineer, 2026-11-20)

- Changement de structure : hors référence, les plus courts chemins (statiques et dépendants du temps : routage initial, réaffectation, gap) passent d'un Dijkstra par nœuds (12 526) à un Dijkstra par arêtes (22 594), pour pouvoir interdire l'enchaînement e → f. La référence `--uturns-legacy` garde l'ancien code. La simulation n'est pas modifiée.
- Mesure H4 (Paris 8-9 h + 1 h, graine 1, `--assign --max-iterations 2`, demande provisoire, PC sans autre charge, binaire release du 2026-11-20). Ligne « strict » mesurée avec la première table OSM ; le mode strict ne lit pas la table, ses chiffres restent valables.

| Variante | Fils rayon | Mur total | Par itération : simulation / gap / routage | Par heure simulée (simulation seule) | Parquet SHA-256 |
|---|---|---|---|---|---|
| `--uturns-legacy` (référence) | 1 | 98,1 s | 5,4 / 24,4 / 1,3 s | ≈ 2,6 s | `e1f8bb9a…bdb7` |
| `--uturns-legacy` (référence) | 18 | 26,2 s | 5,7 / 2,3 / 0,1 s | ≈ 2,7 s | `e1f8bb9a…bdb7` |
| `--uturns uturns_osm.parquet` | 1 | 201,9 s | 5,4 / 52,0 / 2,7 s | ≈ 2,6 s | `6e655243…9602` |
| `--uturns uturns_osm.parquet` | 18 | 35,6 s | 5,4 / 5,4 / 0,3 s | ≈ 2,6 s | `6e655243…9602` |
| sans option (tous interdits sauf impasse) | 1 | 172,6 s | 5,5 / 47,6 / 2,2 s | ≈ 2,6 s | `3796bbca…362f` |
| sans option (tous interdits sauf impasse) | 18 | 31,4 s | 5,4 / 4,1 / 0,2 s | ≈ 2,6 s | `3796bbca…362f` |

- Lecture :
  - La référence reproduit le SHA de P1-G/H4 : l'ancien comportement est intact.
  - Les SHA sont identiques à 1 et 18 fils dans chaque mode.
  - Le routage par arêtes double le coût des plus courts chemins (gap ×2,1 ; routage ×2-3). À 18 fils, le mur total passe de 26 à 36 s.
  - Le temps de simulation par heure simulée ne change pas (≈ 2,6 s, Paris entier, 80 000 trajets).
- Contrôle après la table finale (seule sortie + reconnexion, `uturns_osm.parquet` SHA `07efedfe…`) : ligne OSM rejouée le 2026-11-20, 199,8 s à 1 fil, 35,6 s à 18 fils, Parquet `6e655243…9602` aux deux, identique à la ligne du tableau.
- Expérience H8 (`tools/h8_run.sh`, Paris 5-9 h + 1 h, graines 1-3 en parallèle, `--assign --max-iterations 5`, 204 055 trajets, 18 fils, les trois variantes lancées en même temps sur la machine, donc en concurrence) : mur 784 s (référence), 1 068 s (OSM), 1 010 s (tous interdits), soit 52,3 / 71,2 / 67,3 s mur par heure simulée de la simulation finale (6 simulations par graine : itérations 0 à 5, la dernière étant la finale). Ces trois mesures sont en charge partagée : comparer les ordres de grandeur, pas les écarts fins.

## H8 v3 : défaut OSM, liste de demi-tours matérialisée (sim-engineer, 2026-11-21)

- Changement de structure : `turn_allowed` ne calcule plus l'impasse à l'exécution ; il lit une liste matérialisée sur le réseau complet (borne ou table OSM), héritée par `subnetwork`. Défaut du CLI = mode OSM (table v3, SHA `b6d1c312…`).
- Mesure H4 (Paris 8-9 h + 1 h, graine 1, `--assign --max-iterations 2`, demande provisoire, sans option de demi-tour) : 199,9 s à 1 fil, 34,6 s à 18 fils ; par itération simulation 5,4 / gap 51,3 / routage 2,6 s (1 fil), 5,2 / 5,2 / 0,3 s (18 fils) ; ≈ 2,6 s par heure simulée pour la simulation seule. Parquet `6e655243…9602` aux deux, identique au mode OSM de la table v2.
- Paris 5-9 h, graine 1, sans réaffectation, 18 fils : 19,1 s mur (demande + routage 3,3 s, simulation 15,7 s, soit 3,9 s par heure simulée de simulation), 204 055 trajets, 0 non routable.

## H8 v4 : reconnexion minimale, arêtes isolées recomptées au lancement (sim-engineer, 2026-11-21)

- Changement de structure : `Network::turn_isolated_edges`, deux Kosaraju sur le graphe des enchaînements (22 594 arêtes), appelé une fois au lancement. Coût inférieur à 0,1 s : la préparation reste à 0,3 s. Table v4 `003c6d0b…`, 8 715 permis.
- Paris 8-9 h + 1 h, graine 1, `--assign --max-iterations 2`, demande provisoire, défaut OSM, lancé depuis `engine/` :
  - 1 fil : 200,0 s ;
  - 18 fils : 35,2 s ;
  - par itération (itération 0), simulation / gap / routage : 5,6 / 51,3 / 2,6 s à 1 fil, 5,4 / 5,3 / 0,3 s à 18 fils ;
  - Parquet `1cbbe7ae…e86c` (fixture tL = 4) aux deux nombres de fils.
- Paris 5-9 h, graine 1, sans réaffectation, 18 fils :
  - `--drain-h 0` : simulation 15,69 s pour 4 h, soit 3,9 s par heure simulée ; mur total 19,4 s ;
  - `--drain-h 1` : simulation 28,27 s pour 5 h ; mur total 33,3 s. L'heure de vidange, réseau chargé, coûte environ 12,6 s.
  - 0 non routable sur 204 055.
- Pipeline : `python -m pipeline.uturns` 83 s de mur, dont la passe de retrait (466 composantes fortement connexes scipy).

## K1 / H10 : garde de fixture, audit des phases (sim-engineer, 2026-11-21)

- Changement de structure, sans effet sur la simulation :
  - lecture de `--params` par texte, avec détection de la fixture ;
  - `SignalTable::audit` et `--signals-audit`, appelés une fois au lancement, moins de 0,1 s.
- Non-régression (Paris 8-9 h + 1 h, graine 1, `--assign --max-iterations 2`, 18 fils, lancé depuis `engine/`, intersections `4a5aec8c…`, soit `intersections_avant_v12c.parquet`) : code 0, 37 s de mur. Parquet `1cbbe7ae…e86c` (fixture tL = 4), identique à H8 v4.
- Run H10 (`results/sim/H10_phases/reference`, Paris 5-9 h + 1 h, graines 1-3 en parallèle, `--assign --max-iterations 5`, 204 055 trajets, 18 fils, machine seule) :
  - code 0, 482 s de mur ;
  - 32,05 s de mur par heure simulée, en comptant les 6 simulations par graine ;
  - simulation seule : 27,6 à 39,5 s par itération pour 5 h, soit environ 6-8 s par heure simulée, 3 graines simultanées.
- Audit seul (sans demande, `--signals-audit`) : code 0, environ 0,08 s de mur (`time` de Git Bash). CSV identique octet à octet à celui du run.

## M3 : SHA de référence avec les vrais paramètres, tL = 5 s (sim-engineer, 2026-11-21)

Tous les SHA de Parquet ci-dessus sont produits avec la fixture `params_v1.json` (tL = 4) : ils sont étiquetés « fixture tL = 4 » et ne sont plus des références.

- Pas de changement de structure du moteur. Le binaire release a été reconstruit depuis `main` (l'ancien contenait le code L3).
- Configuration : Paris 8-9 h + 1 h, graine 1, `--assign --max-iterations 2`, `--params data/processed/params.json` (`4231960d…`, sans fixture), demande provisoire `35c90ace…`, demi-tours OSM `003c6d0b…`, lancé depuis la racine. Sorties dans `results/sim/M3_reference/`.
- **Référence principale** (réseau `network_paris_v12c_v3`, `intersections_v12c`) :
  - 1 fil : 196,5 s ; 18 fils : 33,6 s ;
  - par itération, simulation / gap / routage : 4,7-5,3 / 49-52 / 2,7 s à 1 fil, 4,8 / 5,1 / 0,3 s à 18 fils ;
  - environ 2,4 s par heure simulée pour la simulation seule ;
  - Parquet `56f04cd1ae973ab09d3c2c2e81c738b558575facd765e7fbabb0881ce9f9368d` aux deux nombres de fils.
- **Ancienne configuration** (`network_paris`, `intersections.parquet` = `intersections_avant_v12c`), qui remplace `1cbbe7ae` :
  - 18 fils : 37,7 s ; 1 fil : 217,3 s, mur perturbé par un pytest lancé en parallèle ;
  - Parquet `f0965c88382e7333d6aa738f155095c974369fadb9efb70dc8876e8634348a73` aux deux nombres de fils.

## M5 : run de diagnostic, départ 5 h, demande V1.7 (sim-engineer, 2026-11-21)

- Pas de changement de structure du moteur. Binaire `main` `8969fb55…7309`.
- Configuration : Paris, départs 5-19 h + 1 h de vidange, graines 1-3 en parallèle, `--assign --max-iterations 5`, 18 fils, machine seule.
  - Entrées : réseau v3, `intersections_v12c`, `params.json` `4231960d…`, demande V1.7 `8f18e323…0c16` (1 216 880 trajets).
  - Sorties : `results/sim/M5_depart5h/s123_t18/`.
- Mesures :
  - code 0, **8 469 s de mur, soit 42,3 h-cœur** ;
  - 188 s de mur par heure simulée selon le moteur (45 h simulées, graines en parallèle), soit 94 s en comptant les 6 simulations par graine ;
  - simulation seule : 907 à 1 847 s par itération pour 15 h, soit 60 à 123 s par heure simulée, 3 graines simultanées ;
  - pour comparaison, H10 donnait 6-8 s par heure simulée (204 055 trajets). Le coût est porté par le blocage généralisé (environ 950 000 véhicules en route à 20 h) et par 6 fois plus de trajets.
- Contrôle du nombre de fils : graine 1, départs 5-9 h + 1 h, 2 itérations.
  - 1 fil : 662 s ; 18 fils : 125 s. Les deux runs tournaient en même temps, les murs sont perturbés.
  - Parquet `217a2392…505c` identique aux deux.

## N1 : rotation d'un anneau plein après 30 s (sim-engineer, 2026-11-22)

- Changement de structure : nouvelle règle N1 dans `move_edge` / `try_rotate` (voir `docs/reports/N1_cycle_bloque_v1.md`). Toute tête bloquée depuis 30 s, et non plus 300 s, tente une recherche de cycle. Un préfiltre exact rejette d'abord le cas où la tête suivante n'est pas bloquée depuis 30 s.
- Configuration M3 inchangée (Paris 8-9 h + 1 h, graine 1, `--assign --max-iterations 2`, `params.json` `4231960d…`, demande `35c90ace…`). Script : `results/sim/N1_reference/run.sh`. Binaire `5aa72341…16a4`.
- Référence principale (v3 + v12c) :
  - mur 1 fil : 202,1 s (M3 : 196,5 s) ; 18 fils : 40,5 s (M3 : 33,6 s) ;
  - simulation seule par itération (2 h simulées), 1 fil : 5,6 / 5,9 / 6,4 s, soit **environ 2,8-3,2 s par heure simulée** (M3 : environ 2,4 s), donc +15 à 25 % ;
  - murs perturbés : un pytest tournait en parallèle pendant le run à 1 fil ;
  - profil de la simulation finale (summary.json), 1 fil : `rotate_calls` 262 k → 1 336 k ; arêtes de chaîne parcourues 6,5 M → 20,4 M ; `rotation_s` 0,27 → 0,81 s ; `noeuds_s` 2,9 → 3,9 s. Le préfiltre réduit peu le coût (20,9 M → 20,4 M), car les têtes d'un bouchon ont souvent un aval lui-même bloqué ;
  - Parquet `d05d82ad…380a`, identique à 1 et 18 fils, avec et sans préfiltre.
- Ancienne configuration (base), 18 fils : 43,1 s (M3 : 37,7 s). Parquet `13822da4…7ed6`.
- Secteur seul : non mesuré (pas de mode frontière figée natif, cf. H10).

## P2 : garde-fou de progression `progress.jsonl` (sim-engineer, 2026-11-23)

- Changement de structure : `Sim::run_with` (observateur appelé à chaque heure d'horloge simulée terminée, lecture seule de compteurs), `adaptive_assignment_observed` (heures et itérations), CLI : `progress.jsonl` dans le dossier de sortie, une ligne par événement, `sync_data` après chaque ligne. `run` et `adaptive_assignment` délèguent avec un observateur vide.
- Témoins bit à bit, ancien binaire `5aa72341…16a4` contre nouveau `05cd64b7…c042`, réseau v3 + v12c, `params.json` `4231960d…`, demande B `7397d751…4954`, graine 1 :
  - (a) 5-7 h + 0,25 h, `--assign --max-iterations 1` : Parquet `e2aed2e9…6dad` identique (8 et 9 fils) ;
  - (p) 6-7 h + 0,1 h, graines 1 et 2, sans réaffectation : Parquet `adeefa3d…350a` identique ;
  - (c) 6-9 h + 0,5 h, `--assign --max-iterations 1`, anneaux présents : Parquet `235837dd…6f19` et `rings.csv` `52e1530e…e940` identiques.
- Temps, témoin (a), 9 fils, machine sans autre calcul, ancien / nouveau en alternance :
  - simulation seule par itération (2,25 h simulées) : ancien 10,2 / 10,0 et 10,1 / 10,7 s ; nouveau 9,1 / 9,8 et 9,5 / 8,1 s, soit **environ 4 à 4,5 s par heure simulée dans les deux cas** ;
  - total moteur : ancien 35,9 et 36,3 s ; nouveau 34,6 et 33,1 s. Coût du journal (au plus une ligne et une synchronisation par heure simulée) non mesurable à ce grain.
  - Les premiers runs témoins (4,5 s par itération pour l'ancien, 9,5 s pour le nouveau) tournaient en concurrence avec `cargo test` et d'autres témoins : non comparables.
- Secteur seul : non mesuré (aucun changement propre au mode secteur ; l'observateur y est le même).

## P4 : mode sous-réseau à frontière figée, `ExitCaps` (sim-engineer, 2026-11-23)

- Changement de structure : plafonds de sortie optionnels dans `Sim` (`with_exit_caps`), une branche de plus dans `move_edge`, inactive sans plafond ; module CLI `frozen.rs`.
- Sous-réseau Est (3 005 arêtes, 284 plans de feux), 5-10 h, V1.7, 75 565 trajets, 4 fils :
  - run 1 : simulation 6,0 s (**1,2 s par heure simulée**), demande + routage 8,1 s, 16 s de mur au total ;
  - run 2 (machine chargée) : simulation 18,3 s (3,7 s par heure simulée), 32 s au total ;
  - le coût par heure croît avec la congestion : 0,6 / 3,2 / 6,1 / 7,8 s pour les heures 6 à 9 au run 2 ;
  - run 3 : 870 s au total, dont une pause machine de 833 s pendant l'heure 9 (sortie identique bit à bit) : non représentatif.
- Témoins hors mode figé, mode `--sector-edges` (525 arêtes, 5-7 h, graine 1) : ancien binaire `05cd64b7…c042` contre le nouveau construit avant la correction d'un message CLI (SHA non relevé ; binaire final `3f1e1abf…2c5e`, même code moteur), Parquet `761fec35…0fb0` et `rings.csv` identiques ; 6,2 s par heure simulée (14,3 s de mur, demande comprise).
- Paris entier : non mesuré (run Paris entier interdit dans P4). Sans plafond, la branche ajoutée se réduit à un test `last && exit_caps.is_some()`.

## PORTE1-R1 : tests de vérité à tL = 5 s (sim-engineer, 2026-12-28)

- Aucun changement de structure du moteur (tests et fixture seulement). Les runs de production lisent déjà `data/processed/params.json` (5 s) : temps par heure simulée inchangés, dernière mesure P2 / P4 ci-dessus.
- Le domaine de surcharge de la grille (sections précédentes, 12 500 trajets) a été déclaré avec tL = 4 s. À tL = 5 s, charges converties à V/C constant (× 20/21) : 11 905 (référence) et 11 238 (avec interdictions). Détail : `docs/reports/PORTE1R1_calcul_t5_v1.md`.
- Temps : `cargo test --locked` complet 17,2 s de mur (debug, 20 cœurs) ; t5 seul en release 4,0 s de mur.

## S2 : frontière figée à flux de bordure observés (sim-engineer, 2026-12-28)

- Changement de structure : module `twin_core::border` (rôles topologiques, découpe, injection bornée), `Sim::with_exit_signal` (une condition de plus dans `move_edge`, inactive sans masque), option CLI `--border-flows`.
- Non-régression (binaire de HEAD 4210b05 `35a5d477…08d2` contre le nouveau `58344c1f…8988`, réseau v12c_v3, intersections_v12c, `params.json` `4231960d…`, demande `c1755d40…`) : mode `--sector-edges` (530 arêtes, 8 h + 1 h, graines 1-2) Parquet `51d68cbb…10ec` identique ; Paris entier (6 h + 0,1 h, graine 1) Parquet `7fb182e1…8eca` identique.
- Secteur S2, 580 arêtes, 92 plans, 6-20 h + 1 h de vidange, graines 1-2, 20 fils : 5,3 s de mur pour 28,2 h simulées, **0,19 s par heure simulée** ; par graine, demande + routage de Paris 4,7 s, simulation du secteur 0,49 s (0,035 s par heure). 1 fil : 53,8 s (1,91 s par heure simulée), routage 26,3 s par graine. Pic mémoire 0,96 Go.
- Déterminisme : Parquet `10535bbd…9550` identique à 1 fil et à 20 fils (deux fois), bilans de bordure identiques.
- Paris entier : 2,64 s par heure simulée sur le témoin ci-dessus (6-7 h, 20 fils), chemin non modifié.
- S2 v2 (refus S2_validation_v1, B1-B2 : borne de capacité, série sur l'arc du représentant) : logique de `sim.rs` inchangée (commentaire seul) ; même essai 6-20 h, graines 1-2, 20 fils : 5,3 s de mur, **0,19 s par heure simulée** ; Parquet `ebf6a1e4…31d8` identique à 1 fil et à 20 fils.
- 2.1 (plans externes `--signal-plans`, référence synthétique A, 92 plans du secteur) : `sim.rs` inchangé ; même essai 6-20 h, graines 1-2, 20 fils : 5,5 s de mur, **0,20 s par heure simulée** ; Parquet `9bd8ecc3…13cd` identique à 1 fil et à 20 fils. Paris entier : non remesuré (chemin de simulation inchangé, seule la table des plans change).

## P4-nuit-2 : secteur à frontière figée, demande avec couches, 1 à 20 cœurs (sim-engineer, 2026-12-30)

- Aucun changement de structure du moteur. C'est une mesure (EXP-022, `docs/reports/P4N2_perf_secteur_v1.md`) faite avec le binaire du worktree `e63a1e01…2e3c` et les entrées reconstruites hors GO (`tools/p4n2_entrees.py`). Demande `58d30b91…1547` : 1 380 290 trajets par jour, 77 435 dans le secteur.
- Secteur S2, 580 arêtes, 92 plans, 6-20 h + 1 h de vidange (14,09 h simulées), 1 graine :
  - simulation 0,60 s, soit **0,043 s par heure simulée**, à tous les nombres de fils (séquentielle) ;
  - préparation (demande + routage de Paris) 26,4 s à 1 fil et 2,5 s à 20 fils ;
  - run complet 27,3 s à 1 fil et 3,4 s à 20 fils, soit **0,24 s par heure simulée** (S2 sans couches : 0,19-0,20 s).
- Débit à 20 cœurs : 0,431 évaluation/s avec 20 graines dans un processus, 0,316 avec 20 processus à 1 fil. Simulation par graine 1,08 s et 0,83 s sous cette charge.
- Déterminisme : Parquet `335cea80…6a69` identique de 1 à 20 fils (15 runs).
- Paris entier : non mesuré (chemin inchangé).


## P4-nuit-4 : règles de nœud proposées, désactivées par défaut (sim-engineer, 2026-12-30)

- Changement de structure : `SimConfig::node_rules` (`NodeRules` : `origin_yield`, `merge_priority`), deux tests de plus dans la boucle du pas (inactifs par défaut). Binaire HEAD `6748e6a1…` contre `0136c2d` (`engine/target/p4n4_ref/`). Entrées P4N2 hors GO ; détail : `docs/reports/P4N4_blocage_v1.md` (EXP-024).
- Non-régression sans option : Paris entier (6-10 h + 0,5 h, graine 1), Parquet `85d068b6…0e64` identique ; secteur (6-20 h + 1 h, graine 1), Parquet `335cea80…` identique.
- Paris entier, 6-10 h + 0,5 h, 20 fils, régime bloqué (demande P4N2) : **7,5 s par heure simulée**, avec ou sans les options (référence `0136c2d` : 7,5 s) ; demande `sans_bois` : 2,7 s, ou 3,2 s avec les deux options.
- Secteur, 580 arêtes, 6-20 h + 1 h, 1 graine, 20 fils : **0,23 s par heure simulée** sans option, 0,22 s avec les deux (référence 0,23 s).

## P2-v3 E6 : `--border-only` écrit `incidence.parquet` (sim-engineer, 2027-01-01)

- Changement de structure : `border::incidence` (même découpe que l'étape 1 de `border::prepare`, sans tirage ni simulation), `border::incidence_batch`, `demand::read_trip_classes` (classe lue pour ce seul comptage, jamais dans la dynamique) ; provenance `incidence` (nom, SHA-256, classes, lignes), absente du JSON sans `--border-only`. Binaire `0ad525a6…`.
- Non-régression `--border-only` (commande de S6_bordure_v2, demande `c52027fd…`, 10 graines, 20 fils) : les 10 `bordure_s*.csv`, les 10 `affectation_statique_discret_s*.json` et `affectation_statique_flux.parquet` identiques octet à octet à `results/sim/S6_bordure_v2/` ; `affectation_statique.json` identique hors temps de mur. Sorties en scratchpad ; l'incidence réelle a été effacée sans lecture (méthode non signée).
- Temps : 6 min 18 s de mur (S6 : 5 min 48 s), dont affectation statique 364,5 s (S6 : 340,9 s) ; l'écart est dans l'affectation, qui n'a pas changé (machine partagée avec des compilations pendant le run). Le comptage d'incidence n'a pas été chronométré à part. Pic mémoire 2,0 Go (S6 : 1,9 Go).
- Sans option, S2_go rejoué (`--trips demand/provisional_v3.parquet`, `--uturns data/processed/uturns_osm.parquet`) : Parquet `05b577f2…` et 10 `bordure_s*.csv` identiques ; 24,7 s de mur pour 141,1 h simulées, **0,18 s par heure simulée** (10 graines en parallèle, 20 fils).
- Invariance au nombre de fils, option active : test `e6_invariance_au_nombre_de_fils` (grille 7 × 7, affectation statique, 2 graines, incidence en Parquet), octets identiques à 1 et à 20 fils.

## P2-v3 E1 : `--sim-overrides` (edge_id, lanes, capacity_factor) (sim-engineer, 2027-01-01)

- Changement de structure : `network::read_overrides`, `Network::apply_overrides` (sur le sous-réseau simulé, après `subnetwork`), `border::override_capacity` (borne Q des entrées observées) ; l'affectation statique et le routage de Paris gardent les capacités d'origine. Provenance `sim_overrides` (nom, SHA-256, arêtes, portée), absente du JSON sans l'option. `sim.rs` inchangé. Binaire `ba448540…`.
- Non-régression sans option, S2_go rejoué (`provisional_v3`, `uturns_osm`) : Parquet `05b577f2…` et 10 `bordure_s*.csv` identiques à 20 fils (26,5 s de mur, **0,19 s par heure simulée**) et à 1 fil (269 s, 1,91 s par heure simulée). Avec l'option à l'identité (580 arêtes du secteur, voies du réseau, facteur 1) : même empreinte `05b577f2…`, mêmes bilans (27,1 s de mur, 0,19 s par heure simulée).
- `--border-only` sans option : fichiers de S6_bordure_v2 identiques (5 min 34 s de mur) ; incidence `04de9815…` identique au run E6, effacée sans lecture.
- Invariance au nombre de fils, option active (non triviale : entrées à φ 0,3 et 2 voies, intérieures à φ 0,15) : test `e1_invariance_au_nombre_de_fils_option_active` (grille, bordure, 4 graines), octets identiques à 1 et à 20 fils. Pas de run sur données réelles avec une surcharge non triviale (méthode non signée).

## P2-v3 E3 et E3b : `--virtual-loops` (boucle virtuelle, modèle de file de S8) (sim-engineer, 2027-01-01)

- Changement de structure : module `loops` (lecture du fichier, résolution des chaînes sur le réseau simulé, `LoopProbe`, `queue_tail_m`, `loop_occupancy_kb`, tables de sortie) ; `Sim::with_virtual_loops` ; un relevé par pas dans l'étape 5 (lecture seule des files des arêtes sondées, aucun tirage) ; `SimOutput::loops` ; sorties `virtual_loops.parquet` (série, d, heure, graine) et `virtual_loops_edges.parquet` (série, arête, heure, graine) ; provenance `virtual_loops` (fichier, séries, modèle, sorties avec SHA-256), absente du JSON sans l'option. Binaire `1a9b0861…`.
- Non-régression sans option, S2_go rejoué (`provisional_v3`, `uturns_osm`, 20 fils) : Parquet `05b577f2…` et 10 `bordure_s*.csv` identiques ; 22,96 s et 23,25 s de mur (deux runs), **0,16 s par heure simulée**.
- Avec l'option (fichier SYNTHÉTIQUE de 58 chaînes structurelles de 1 à 3 arêtes, une arête du secteur sur 10, d = 20, 40, 80 m et L/2 ; aucune série réelle) : même empreinte `05b577f2…` et mêmes 10 bilans de bordure à 20 fils et à 1 fil ; 27,26 s puis 23,07 s de mur à 20 fils (**0,16 à 0,19 s par heure simulée** ; le premier run a subi la charge de la machine, le second égale le run sans option) ; 277,8 s à 1 fil (**1,97 s par heure simulée** ; E1 sans option à 1 fil : 1,91 s). Pic mémoire 3,8-3,9 Go à 20 fils, 0,57 Go à 1 fil.
- Sorties des boucles identiques à 1 et à 20 fils (`virtual_loops` `812c519f…`, `virtual_loops_edges` `042e492a…`), puis effacées sans lecture (méthode non signée).
- Paris entier : non mesuré (chemin sans option inchangé ; option non exercée sur Paris).

## P2-v3 E2 : `--exit-caps` (plafond des sorties × λ_e, mode `--border-flows`) (sim-engineer, 2027-01-01)

- Changement de structure : module `exit_caps` (lecture du fichier, `passages` : λ_e = fins sur passages des tronçons injectés, `build` : `ExitCaps` du sous-réseau, bilan `plafonds_sortie_s<graine>.csv`) ; champ `ExitCaps::carry` (reliquat du crédit de frontière conservé quand la tête est prête, E2 seulement ; `false` pour P4, chemin P4 inchangé) ; un test de plus par arête plafonnée dans l'étape 2 du pas, seulement avec l'option. Provenance `exit_caps` (fichier et SHA-256, arêtes, lignes, règle, bilans), absente du JSON sans l'option. Binaire `ae5ff9b3…`.
- Non-régression sans option, S2_go rejoué (`provisional_v3`, `uturns_osm`, 20 fils) : Parquet `05b577f2…` et 10 `bordure_s*.csv` identiques ; 23,3 s de mur pour 141,1 h simulées, **0,16 s par heure simulée**, pic 3,9 Go.
- Avec l'option, fichier SYNTHÉTIQUE (38 sorties topologiques du secteur, 24 h ; aucune valeur observée) : plafond 10⁹ uvp/h (identité) → même empreinte `05b577f2…` et mêmes bilans (23,2 s de mur, 0,16 s par heure simulée) ; plafond 400 uvp/h → Parquet `a6e09e59…`, bilans de bordure identiques, 150,0 h simulées (vidange plus longue), 23,9 s de mur, **0,16 s par heure simulée** à 20 fils ; à 1 fil : même Parquet `a6e09e59…` et mêmes 10 bilans, 274,2 s de simulation (4 min 34 s de mur), **1,83 s par heure simulée**, pic 0,57 Go.
- Invariance au nombre de fils, option active : test `e2_conservation_et_invariance_au_nombre_de_fils_option_active` (grille 7 × 7, plafonds à 0,2 × capacité, 4 graines), octets identiques à 1 et à 20 fils. Sorties des rejeux en scratchpad, empreintes seules relevées.
- Paris entier : non mesuré (option propre au mode `--border-flows`).

## P2-v3 MOTEUR-R1 : correctif du crédit au rouge, par défaut (sim-engineer, 2027-01-01)

- Changement de structure : pas 2 de `Sim::step`. Un pas est vert si f > EPS (au lieu de f > 0). Au rouge, le reliquat `fract()` est ramené à 0 s'il vaut ≥ 1 − EPS (EPS = 1e-9). Règle prescrite par V3_moteur_validation_v2 § 1 ; ADR-013 p.9 (commit 8baa64e).
- **Empreinte de référence de S2_go changée**, même commande (`cmd_run_go.sh`, `--trips demand/provisional_v3.parquet`, `--uturns data/processed/uturns_osm.parquet`, sortie en scratchpad) :
  - ancienne : `05b577f2bc1cd56dabcc1e5442b9d3609c643c8805c5dcb03d5e0c6edcd2a034` (binaire d'avant, `ae5ff9b3d71713bc…`) ;
  - nouvelle : `03a7563003275bbf314da3379588616f15fa45fae32dacbc8291a0bb295e499d` (binaire `aad6d7d8da606c460a1025448a13049a457a300e31a1306976c204493fc21f32`), à 20 fils et à 1 fil.
- Autres contrôles : les 10 `bordure_s*.csv` sont identiques à `results/sim/S2_go/`. Sorties totales 10 881 352, 0 coincé, 141,1 h simulées.
- Temps :
  - 20 fils : 23,5 s de mur, **0,17 s par heure simulée**, pic 3,9 Go ;
  - 1 fil : 4 min 30,9 s, **1,92 s par heure simulée**, pic 0,57 Go.
  - Aucun coût mesurable du correctif : E1 sans option donnait 0,19 s à 20 fils et 1,91 s à 1 fil.
- Identités des options, vérifiées sur la NOUVELLE empreinte (fichiers SYNTHÉTIQUES, aucune valeur observée) : chacune redonne `03a75630…` et les mêmes 10 bilans, en 23,4 à 23,5 s de mur à 20 fils :
  - E1 `--sim-overrides` : 580 arêtes du secteur, voies du réseau, facteur 1 ;
  - E2 `--exit-caps` : 38 sorties topologiques, 24 h, plafond 10⁹ uvp/h ;
  - E3 `--virtual-loops` : 58 chaînes d'une arête (une arête du secteur sur 10), d = 20, 40, 80 m.
- Paris entier : non mesuré.

## P2-v3 E5 : `--origin-scale` (hour, facteur ; tronçons nés dans le secteur, mode `--border-flows`) (sim-engineer, 2027-01-01)

- Changement de structure : module `origin_scale` (lecture du fichier, `scale` : arrondi(f × n) par heure de départ, strates (arête d'origine, classe) aux plus forts restes, tirage par (graine, heure)) ; `border::prepare_scaled` (`prepare` l'appelle sans option) : les tronçons nés dans le secteur sont collectés pendant la découpe puis poussés dans le même ordre, une fois chacun sans l'option ; départs à l'origine des entrées = départs mis à l'échelle. Bilan `origines_s<graine>.csv`, provenance `origin_scale`, absents sans l'option. `sim.rs` inchangé. Binaire `0cc86bdcddd864cf2f84691f963ca62ebdbce91f14174b36ca21a9c7b16b8d86`.
- Non-régression sans option, S2_go rejoué (`cmd_run_go.sh`, `--trips demand/provisional_v3.parquet`, `--uturns data/processed/uturns_osm.parquet`, sortie en scratchpad, 20 fils) : Parquet `03a7563003275bbf314da3379588616f15fa45fae32dacbc8291a0bb295e499d` (référence de MOTEUR-R1) et 10 `bordure_s*.csv` identiques à `results/sim/S2_go/` ; 23,4 s de mur, 141,11 h simulées, **0,16 s par heure simulée**, pic 3,9 Go.
- Option active : aucun run sur données réelles (hors mandat). Identité à facteur 1, exactitude de arrondi(f × n), conservation, graine et invariance 1 / 20 fils vérifiées sur la grille 7 × 7 des tests (`engine/core/tests/e5_origin_scale.rs`, 7 tests). Coût de l'option : une passe de tri des tronçons nés dans le secteur par graine, hors simulation.
- Paris entier : non mesuré (option propre au mode `--border-flows`).

## P2-v3 moteur-audit : `--signals-audit` écrit les plans du run (sim-engineer, 2027-01-02)

- Changement (CLI seul, `engine/cli/src/main.rs`) : les plans du run (reconstruits, puis `--signal-plans` sur leurs nœuds via `with_external_plans`) sont construits AVANT l'audit, qui les écrit (y compris en audit seul, sans demande) ; la simulation lit la même table. Format du CSV inchangé (pas de colonne de source : elle changerait l'octet sans `--signal-plans`). Cœur inchangé. Binaire `d9aafad7c05ca0860d20a497efcb8f8d4925a2506a54437b4e15aaa05b37cd39` (ancien `552f263090ce6bb31f61b5e6a62429e0346a5d50d480d02f8bc46b34f203a22b`).
- Test de vérité `tests::audit_des_feux_avec_les_plans_du_run` (grille 3 × 2, deux carrefours, plan externe sur l'un) vert ; suite complète 152 tests verts, clippy `-D warnings` et fmt propres.
- Données (réseau et paramètres de S6_bordure_v2, audit seul) : sans `--signal-plans`, audit `4a34469a…` identique octet à octet entre ancien et nouveau binaire ; avec `feux_secteur_refA_v3` : 214 lignes sur 5 059 diffèrent, sur 92 nœuds = exactement les 92 nœuds du plan (toutes leurs lignes), cycle et verts = ceux du fichier à l'arrondi du CSV près. L'ancien binaire, avec cette option, écrivait l'audit reconstruit (`4a34469a…`).
- Non-régression, S2_go rejoué (`cmd_run_go.sh`, `--trips demand/provisional_v3.parquet`, `--uturns data/processed/uturns_osm.parquet`, sortie en scratchpad, 20 fils) : Parquet `03a7563003275bbf314da3379588616f15fa45fae32dacbc8291a0bb295e499d` et 10 `bordure_s*.csv` identiques à `results/sim/S2_go/` ; 23,4 s de mur, 141,11 h simulées, **0,166 s par heure simulée** (23,39 ÷ 141,11), pic 3,9 Go. Paris entier : non mesuré (aucun changement de la simulation).

## P2-v3 § 10.1 pt 3 : a priori v3 (calibration-scientist, 2027-01-02)
- S11 a priori v3 : `--border-only`, commande de S6_bordure_v2, binaire `d9aafad7…cd39`, 10 graines, 20 fils : 5 min 31,97 s de mur, 1,79 h-cœur (6 441,7 s user), dont affectation statique 322,7 s (S6 : 340,9 s), pic 2,0 Go ; audit des feux seul (refA) < 1 s. Détail et SHA-256 complets : `docs/reports/S11_apriori_v3_v1.md`.

## P2-v3 § 10.1 pts 4 et 5 : offre et sorties v3 (calibration-scientist, 2027-01-02)
- S11 offre v3 : A `offre_v3` 56,7 s de mur, 60,4 s CPU, pic 0,54 Go (deux exécutions, la première interrompue à l'écriture des empreintes, même durée) ; B `sorties_v3` 0,57 s de mur, 4,2 s CPU, pic 0,74 Go ; total 0,035 h-cœur. Détail : `docs/reports/S11_offre_v3_v1.md`.
