# H8 — Règle des demi-tours dans le routage (v3) : application des décisions PM J1-J2

sim-engineer, 2026-11-21. Décisions PM J1 et J2 (`docs/decisions/DEC-log.md`, section « J1-J7 »). Les versions précédentes sont conservées : v1 (`H8_demitours_v1.md`) et v2 (`H8_demitours_v2.md`, dont les §1-§4 et §7 restent valables, sauf mention contraire ici). Rien n'est commité.

## 1. Ce qui change

| Point | Avant (v2) | Après (v3) |
|---|---|---|
| Défaut du CLI | tous les demi-tours interdits sauf impasse | **mode OSM**, table `data/processed/uturns_osm.parquet` (valeur par défaut de `--uturns`, chemin relatif à la racine du dépôt) |
| Table absente | — | **erreur explicite**, sans repli (message testé : code de sortie 1) |
| Tous interdits | défaut implicite | option explicite `--uturns-interdits` (borne) |
| Référence | `--uturns-legacy` | inchangée ; les trois modes sont exclusifs (test CLI) |
| Restriction OSM explicite (`no_u_turn`, `only_*`) | pouvait être rouverte par « seule sortie » ou « reconnexion » | **jamais rouverte** |
| Impasses en mode OSM | ajoutées par le moteur à l'exécution (degré sortant 1) | la table fait foi (elle contient déjà les impasses permises) |
| Sous-réseau (`subnetwork`) | recalculait « seule sortie » sur le sous-réseau | **hérite la liste du réseau complet**, sans recalcul |
| t5 | — | étiqueté **« test synthétique »** dans le code ; domaine 11 800 trajets inchangé (ratifié, J1) |

La règle s'applique dans le moteur par une liste matérialisée une seule fois sur le réseau complet :
- borne « tous interdits » : les demi-tours qui sont la seule sortie de leur nœud dans Paris ;
- mode OSM : la table.

`turn_allowed` ne fait plus que lire cette liste. `subnetwork` la reporte sur ses indices ; une impasse créée par la découpe reste donc interdite si elle l'est dans Paris.

## 2. Les 2 `no_u_turn` explicites (J1)

| Demi-tour | Rue | Relation OSM | Avant | Après |
|---|---|---|---|---|
| 9583 → 9584 (nœud 8439) | Rue du Maréchal Leclerc | 4223770 | permis par reconnexion | **interdit** |
| 21068 → 21069 (nœud 8703) | Boulevard Gambetta | 14463005 | permis comme seule sortie | **interdit** |

Conséquence, sans rien rouvrir : 6 arêtes restent hors de la composante principale du graphe des enchaînements, listées dans `data/processed/uturns_osm_stats.json` (`aretes_isolees_restriction_explicite`) :
- 9583 et 9584 (Leclerc, double sens de 75 m) ;
- 10373 et 10374 (Gambetta, 52 m, avec un `no_u_turn` explicite 10373 → 10374, relation 14463008) ;
- 21068 et 21069 (Gambetta, 30 m, impasse).

Trajets non routables en mode par défaut, sur la demande provisoire (contaminée) : **0** sur 204 055 (Paris 5-9 h, graine 1, sans réaffectation, journal `non_routables=0` ; la non-routabilité ne dépend que du graphe et des origines-destinations). Sur la fenêtre 8-9 h : **0** sur 80 216. Aucun trajet de cette demande ne part des 6 arêtes isolées. Avant J1 (table v2), le mode OSM en avait aussi 0. Une autre demande (H7) peut en avoir : le compteur est consigné dans la provenance (`non_routables`).

Table : 9 277 demi-tours, **8 724 permis** (8 726 avant), 553 interdits. SHA `b6d1c312571a509495bbadc2f852862d00e84ec6f81e7d56d933da2b28ec5ae4` (avant : `07efedfe…`). PBF, réseau et nœuds inchangés (`5c68edbe…`, `88080e16…`, `45408912…`). Hormis les 2 couples ci-dessus, les décisions sont identiques à la table v2 (comparaison ligne à ligne ; les 24 reconnexions restantes sont les mêmes).

## 3. Les 37 autres demi-tours permis contre un motif OSM

Fichier versionné : `docs/reports/H8_demitours_v3_exceptions.csv`. Producteur : `cd pipeline && uv run python -m pipeline.uturns --exceptions ../docs/reports/H8_demitours_v3_exceptions.csv` (fonction `uturns.exceptions`, testée par `test_exceptions_liste_justifiee`). Le CSV contient les colonnes `from_edge_id, to_edge_id, node_id, rue_from, rue_to, motif_osm, mecanisme, justification, bordure`.

Bilan :
- **13 « seule sortie »** et **24 « reconnexion »**, tous de motif `chaussee_separee`. Aucun ne contredit une restriction OSM explicite.
- **Aucun n'est un nœud de bordure** (colonne `bordure` de `network_nodes.parquet`). Les 145 impasses de bordure relevées par le validator sont des impasses sans motif (`seule_sortie` seul).
- Justification des impasses : sans le demi-tour, l'arête d'arrivée n'a aucune issue ; les trajets qui en partent ne sont pas routables.
- Justification des reconnexions : sans elles, 21 arêtes sortent de la composante principale. Ce total inclut les 6 arêtes ci-dessus, qui restent isolées. Le CSV donne, ligne par ligne, l'arête que chaque demi-tour reconnecte.
- **Lecture du validator confirmée** : les rues diffèrent pour 17 des 37 cas (13 entre deux rues nommées, 4 avec un tronçon sans nom ; par ex. Rue du Midi ↔ Rue de Dreux, Rue Marsollier ↔ Rue Dalayrac, Faubourg Saint-Honoré ↔ Laure Diebold). Ce sont des tours d'îlot ou de petites boucles à sens unique classés « chaussée séparée », pas des terre-pleins de boulevard.

| Demi-tour | Rues | Motif OSM | Mécanisme | Justification | Bordure |
|---|---|---|---|---|---|
| 1641 → 20084 | Avenue Charles de Gaulle → Avenue Charles de Gaulle | chaussee_separee | reconnexion | isole sans lui : 20084 | non |
| 3101 → 11877 | Rue de l'Atlas → Passage de l'Atlas | chaussee_separee | reconnexion | isole sans lui : 11877 | non |
| 6997 → 13344 | Avenue de Bretteville → Avenue de Bretteville | chaussee_separee | reconnexion | isole sans lui : 6997, 13344 | non |
| 7006 → 8650 | Avenue de la Voie Lactée → Avenue de la Voie Lactée | chaussee_separee | reconnexion | isole sans lui : 8650 | non |
| 7113 → 15547 | Rue du Faubourg Saint-Honoré → Rue Laure Diebold | chaussee_separee | reconnexion | isole sans lui : 15547 | non |
| 8650 → 7006 | Avenue de la Voie Lactée → Avenue de la Voie Lactée | chaussee_separee | reconnexion | isole sans lui : 8650 | non |
| 8802 → 14330 | Rue Marsollier → Rue Dalayrac | chaussee_separee | reconnexion | isole sans lui : 14330 | non |
| 8916 → 19978 | (sans nom) → Pont de Puteaux | chaussee_separee | reconnexion | isole sans lui : 19978 | non |
| 8973 → 16712 | Butte Mortemart → Butte Mortemart | chaussee_separee | reconnexion | isole sans lui : 16712 | non |
| 12482 → 2902 | Rue Émile Deutsch de la Meurthe → Rue du Parc de Montsouris | chaussee_separee | reconnexion | isole sans lui : 2902 | non |
| 12831 → 12833 | Avenue Mathurin Moreau → Avenue Mathurin Moreau | chaussee_separee | reconnexion | isole sans lui : 12833 | non |
| 12833 → 12831 | Avenue Mathurin Moreau → Avenue Mathurin Moreau | chaussee_separee | reconnexion | isole sans lui : 12833 | non |
| 12990 → 20256 | Avenue de Clichy → Avenue de Clichy | chaussee_separee | reconnexion | isole sans lui : 12990 | non |
| 13344 → 6997 | Avenue de Bretteville → Avenue de Bretteville | chaussee_separee | reconnexion | isole sans lui : 13344, 6997 | non |
| 15560 → 22077 | (sans nom) → Avenue Corentin Cariou | chaussee_separee | reconnexion | isole sans lui : 15560 | non |
| 15906 → 15907 | Rue Pierre Bonnard → Rue Pierre Bonnard | chaussee_separee | reconnexion | isole sans lui : 15907 | non |
| 16711 → 16712 | Butte Mortemart → Butte Mortemart | chaussee_separee | reconnexion | isole sans lui : 16712 | non |
| 16712 → 8973 | Butte Mortemart → Butte Mortemart | chaussee_separee | reconnexion | isole sans lui : 16712 | non |
| 16712 → 16711 | Butte Mortemart → Butte Mortemart | chaussee_separee | reconnexion | isole sans lui : 16712 | non |
| 19978 → 8916 | Pont de Puteaux → (sans nom) | chaussee_separee | reconnexion | isole sans lui : 19978 | non |
| 20256 → 12990 | Avenue de Clichy → Avenue de Clichy | chaussee_separee | reconnexion | isole sans lui : 12990 | non |
| 20316 → 21473 | Rue du Midi → Rue de Dreux | chaussee_separee | reconnexion | isole sans lui : 21473 | non |
| 21473 → 20316 | Rue de Dreux → Rue du Midi | chaussee_separee | reconnexion | isole sans lui : 21473 | non |
| 22077 → 15560 | Avenue Corentin Cariou → (sans nom) | chaussee_separee | reconnexion | isole sans lui : 15560 | non |
| 3 → 2 | Place des Alpes → Place des Alpes | chaussee_separee | seule_sortie | impasse (seule sortie) | non |
| 178 → 177 | Avenue Joseph Bédier → Avenue Joseph Bédier | chaussee_separee | seule_sortie | impasse (seule sortie) | non |
| 2902 → 12482 | Rue du Parc de Montsouris → Rue Émile Deutsch de la Meurthe | chaussee_separee | seule_sortie | impasse (seule sortie) | non |
| 3183 → 3184 | Rue Muller → Rue Feutrier | chaussee_separee | seule_sortie | impasse (seule sortie) | non |
| 6033 → 14882 | Place de Rhin et Danube → Place de Rhin et Danube | chaussee_separee | seule_sortie | impasse (seule sortie) | non |
| 6102 → 6101 | Rue Jules Siegfried → Rue Irénée Blanc | chaussee_separee | seule_sortie | impasse (seule sortie) | non |
| 11877 → 3101 | Passage de l'Atlas → Rue de l'Atlas | chaussee_separee | seule_sortie | impasse (seule sortie) | non |
| 14330 → 8802 | Rue Dalayrac → Rue Marsollier | chaussee_separee | seule_sortie | impasse (seule sortie) | non |
| 15547 → 7113 | Rue Laure Diebold → Rue du Faubourg Saint-Honoré | chaussee_separee | seule_sortie | impasse (seule sortie) | non |
| 15907 → 15906 | Rue Pierre Bonnard → Rue Pierre Bonnard | chaussee_separee | seule_sortie | impasse (seule sortie) | non |
| 20084 → 1641 | Avenue Charles de Gaulle → Avenue Charles de Gaulle | chaussee_separee | seule_sortie | impasse (seule sortie) | non |
| 20691 → 10063 | Rue Pablo Neruda → Rue Pablo Neruda | chaussee_separee | seule_sortie | impasse (seule sortie) | non |
| 20821 → 7530 | Rue des Tourelles → Passage des Tourelles | chaussee_separee | seule_sortie | impasse (seule sortie) | non |

## 4. Tests ajoutés ou modifiés

- `h8_uturns.rs::sous_reseau_herite_la_regle_sans_recalcul` (remplace `sous_reseau_conserve_la_regle`, qui affirmait l'ancienne règle) : pour la borne et pour le mode OSM, toute décision du sous-réseau égale celle de Paris ; au moins une impasse créée par la découpe reste interdite. **Sabotage vérifié** : si `subnetwork` rouvre ses impasses, le test échoue (h8_uturns.rs:271) ; code restauré à l'identique (`cmp`).
- `h8_uturns.rs::impasse_permise_en_borne_la_table_osm_fait_foi` (remplace `impasse_demi_tour_toujours_permis`, dont l'énoncé contredit J1) : la borne permet l'impasse ; en mode OSM, une liste qui l'interdit la rend non routable.
- CLI : défaut OSM et chemin par défaut, `--uturns-interdits`, exclusivité des trois modes.
- `test_uturns.py` : impasse avec `no_u_turn` explicite interdite ; reconnexion qui ne rouvre jamais une restriction explicite et compte l'arête isolée, sans erreur ; liste des exceptions.
- `truth.rs` : t5 étiqueté « test synthétique » (doc du test et commentaire du domaine) ; assertions inchangées.

## 5. Déterminisme et temps, mode par défaut (OSM, table v3)

Paris 8-9 h + 1 h, graine 1, `--assign --max-iterations 2`, demande provisoire, sans `--uturns` (défaut) :

| Fils rayon | Code de sortie | Mur total | Par itération : simulation / gap / routage | Parquet SHA-256 |
|---|---|---|---|---|
| 1 | 0 | 199,9 s | 5,4 / 51,3 / 2,6 s | `6e6552431955c6dc5dc67adb890434578ae4d35102ec0b69317d226f168a9602` |
| 18 | 0 | 34,6 s | 5,2 / 5,2 / 0,3 s | `6e6552431955c6dc5dc67adb890434578ae4d35102ec0b69317d226f168a9602` |

- SHA identique à 1 et 18 fils.
- Il est aussi identique au SHA du mode OSM avec la table v2 (PERF.md, H8) : sur cette fenêtre et cette demande, aucun itinéraire n'empruntait les 2 demi-tours désormais interdits. Ce n'est pas une preuve d'absence d'effet sur 5-9 h.
- Simulation ≈ 2,6 s par heure simulée (Paris entier, 80 216 trajets), inchangée ; consigné dans `docs/PERF.md`.

## 6. Vérifications (2026-11-21)

Toutes les commandes ci-dessous ont un code de sortie 0.
- `cargo fmt --check` : OK. `cargo clippy --all-targets -- -D warnings` : OK.
- `cargo test --release` : 53 passés, 0 échec, 4 ignorés (cli 4 ; lib 6 ; assign 9 ; h1 3 ; h8_uturns 7 ; sector 6 ; t2 7 ; truth 11 + 1 ignoré ; paris 3 ignorés). Les 5 tests de vérité passent, dont t5 (test synthétique).
- Python (depuis `pipeline/`) : `pytest -q` 201 passés ; `ruff check` et `ruff format --check` propres (36 fichiers) ; couverture de `pipeline/uturns.py` 98 %.
- CLI avec une table absente : message « table des demi-tours OSM absente … », code de sortie 1.

## 7. Points ouverts

- La borne `--uturns-interdits` ne lit pas la table : elle permet l'impasse Gambetta 21068 → 21069 malgré son `no_u_turn` (elle ignore toute donnée OSM, par construction).
- Les runs H8 v1/v2 (`results/sim/H8_demitours/osm`) ont été faits avec la table v2 : ils incluent les 2 demi-tours désormais interdits. Ils ne sont pas rejoués ici.
- Les réserves v2 §7 points 2, 3, 6 et 7 restent ouvertes (« permis » = « non interdit », tours d'îlot, 3 graines, explication non testée). Les points 1 et 4 sont réglés par J1 et J2 ; le point 5 était un libellé.
