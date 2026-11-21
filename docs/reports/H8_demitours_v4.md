# H8 — Règle des demi-tours dans le routage (v4) : reconnexion minimale, corrections du validator v3

sim-engineer, 2026-11-21. Répond au refus du validator sur H8 v3 (1 bloquant, réserves a à e). Les versions précédentes sont conservées : v1, v2, v3 (`H8_demitours_v3.md`, `H8_demitours_v3_exceptions.csv`). Les §1, §2 et §4 de la v3 restent valables, sauf mention contraire ici. Rien n'est commité.

## 1. Bloquant : reconnexion minimale

**Défaut v3.** La reconnexion rouvrait tous les demi-tours qui touchent une arête isolée. Pour 11 des 24 demi-tours, la justification « isole sans lui » était donc fausse : retiré seul de la table v3, aucun ne fait sortir d'arête de la composante principale (constat du validator).

**Méthode v4** (`pipeline/uturns.py::reconnect`) :
- **Cible** : les arêtes de la composante principale du graphe des enchaînements quand on rouvre tous les demi-tours qui ne sont pas sous restriction explicite.
- **Ouverture** : on ouvre tous les candidats, c'est-à-dire les demi-tours interdits sans restriction explicite (466). La cible est alors atteinte par construction.
- **Retrait** : on examine les candidats dans l'ordre (from_edge_id, to_edge_id). Un candidat est refermé si la cible reste atteinte sans lui.
- **Propriété obtenue** : l'ensemble gardé est minimal par inclusion. Retiré seul de la table finale, chaque demi-tour gardé isole au moins une arête : si un candidat était nécessaire avec plus de demi-tours ouverts, il le reste avec moins.
- **Ce qui n'est pas garanti** : un cardinal minimum. Quand plusieurs ensembles minimaux existent, l'ordre de retrait choisit.
- **Jamais rouvert** : un `no_u_turn` ou un `only_*` explicite (J1).
- **Cible non atteinte** : `ValueError`, jamais une sortie silencieuse (réserve b).
- **Justification** : `exceptions()` la recalcule ligne à ligne, par retrait du seul demi-tour de la table finale. Elle lève une erreur si un demi-tour de reconnexion n'isole rien.

**Résultat.**
- Reconnexions : 24 → **15**, toutes incluses dans les 24 de la v3.
- Refermés : 9 des 11 relevés par le validator, à savoir 7006→8650, 8973→16712, 12833→12831, 12990→20256, 13344→6997, 15560→22077, 16712→8973, 19978→8916 et 20316→21473.
- **Restent ouverts 16711→16712 et 16712→16711 (Butte Mortemart), et ils sont nécessaires dans la table v4.**
  - Dans la table v3, ils ne l'étaient pas, parce que 8973→16712 et 16712→8973 offraient une autre voie.
  - L'ordre a refermé ces deux derniers d'abord. L'ensemble {8973→16712, 16712→8973} aurait été un autre choix minimal, de même taille.

**Table v4.**
- 9 277 demi-tours, **8 715 permis** (v3 : 8 724), 562 interdits.
- SHA `003c6d0b5020aa90b86f37922c38a2cfa22d4f6479b188aa7623c0423d248fbc`.
- Copie datée de la v3, avant régénération : `data/processed/uturns_osm_v3_2026-11-21.parquet` (SHA vérifié `b6d1c312…5ae4`) et `uturns_osm_stats_v3_2026-11-21.json`.
- PBF, réseau et nœuds inchangés (`5c68edbe…`, `88080e16…`, `45408912…`).
- Comparaison ligne à ligne avec la v3 : les colonnes autres que `autorise`, `reconnexion` et `motif` sont identiques. Seuls les 9 couples ci-dessus changent (permis → interdits, motif `chaussee_separee`).
- Stats : `reconnexion_methode = minimale_par_retrait_v4`, 466 candidats examinés, 15 permis.

**Permis contre un motif OSM : 28** (v3 : 37), soit 13 « seule sortie » et 15 « reconnexion ».

**Arêtes isolées par une restriction explicite : 6, inchangées** (9583, 9584, 10373, 10374, 21068, 21069). Elles sont visibles à trois endroits, et deux calculs indépendants donnent la même liste :
- les stats ;
- un message `ATTENTION` sur la sortie d'erreur du pipeline ;
- le moteur, qui les recompte (`Network::turn_isolated_edges`, Kosaraju sur le graphe des enchaînements, en Rust), les affiche au lancement et les écrit dans la provenance du run (`uturns_isolated_edges`). La liste du moteur est identique à celle de Python.

**Trajets non routables en mode par défaut** (table v4, demande provisoire, contaminée) : **0** sur 204 055 (Paris 5-9 h, graine 1) et **0** sur 80 216 (8-9 h). Rien n'a été rouvert de plus.

## 2. Réserves (a) à (d)

- **(a) Chemin par défaut de `--uturns`.**
  - En v3, il était relatif au dossier de lancement, contrairement à ce qu'affirmaient le rapport v3 (§1) et le DEC-log v3. Corrigé dans le DEC-log v4.
  - Il est désormais résolu depuis la racine du dépôt : `default_uturns_path()` = `CARGO_MANIFEST_DIR/../../data/processed/uturns_osm.parquet`, fixé à la compilation.
  - Test CLI : `cargo test` tourne dans `engine/cli`. Le test vérifie que le chemin est absolu, que sa racine contient `engine/cli/Cargo.toml` et `pipeline/pipeline/uturns.py`, et qu'elle diffère du dossier courant.
  - Runs du §4 lancés depuis `engine/` sans `--uturns` : la table est trouvée (journal `…\engine\cli\..\..\data\processed\uturns_osm.parquet`).
  - Limite : un binaire déplacé hors du dépôt garde le chemin de compilation. `--uturns` reste prioritaire.
- **(b) Sortie silencieuse supprimée.** Cible non atteinte : `ValueError` (Python). Arêtes isolées : comptées et visibles (voir §1).
  - Le champ de provenance `uturns_isolated_edges` est ajouté sans changer le nom de schéma `provenance_run_v2` : un lecteur existant ignore le champ.
  - Tests : `h8_uturns.rs::aretes_isolees_par_la_regle_comptees`, `test_reconnexion_jamais_explicite_et_justification_verifiee`.
- **(c) `calib_report`** affiche le SHA de la table (16 premiers caractères, champ `uturns.sha256` de la provenance) et le nombre d'arêtes isolées. Un run sans SHA est signalé « table : SHA non consigné ». Les tables v1/v2 (`07efedfe…`), v3 (`b6d1c312…`) et v4 (`003c6d0b…`) se distinguent ; le test compare deux tables.
- **(d) `truth.rs`.** Le libellé « interdits (defaut) » devient « interdits (borne) ». La doc de `Regle::Interdits` est corrigée, ainsi que celles de `Network::uturns` et de `RunProvenance::uturn_mode`, qui disaient encore « interdits par défaut ».

## 3. Les 28 demi-tours permis contre un motif OSM

Fichier versionné : `docs/reports/H8_demitours_v4_exceptions.csv`.
- Producteur : `cd pipeline && uv run python -m pipeline.uturns --exceptions ../docs/reports/H8_demitours_v4_exceptions.csv`.
- Colonnes inchangées. La justification de chaque reconnexion est recalculée par retrait du seul demi-tour de la table finale et donne les arêtes isolées.

Bilan :
- Tous les cas ont le motif `chaussee_separee`. Aucun ne contredit une restriction explicite, et aucun n'est un nœud de bordure.
- Les rues diffèrent pour 14 des 28 cas.
- La lecture « tours d'îlot ou petites boucles à sens unique » (v3 : 17 cas sur 37) est **une interprétation non vérifiée** : aucune géométrie ni imagerie n'a été consultée.

| Demi-tour | Rues | Motif OSM | Mécanisme | Justification (recalculée) | Bordure |
|---|---|---|---|---|---|
| 1641 → 20084 | Avenue Charles de Gaulle → Avenue Charles de Gaulle | chaussee_separee | reconnexion | retiré seul : 20084 isolée | non |
| 3101 → 11877 | Rue de l'Atlas → Passage de l'Atlas | chaussee_separee | reconnexion | retiré seul : 11877 isolée | non |
| 6997 → 13344 | Avenue de Bretteville → Avenue de Bretteville | chaussee_separee | reconnexion | retiré seul : 6997, 13344 isolées | non |
| 7113 → 15547 | Rue du Faubourg Saint-Honoré → Rue Laure Diebold | chaussee_separee | reconnexion | retiré seul : 15547 isolée | non |
| 8650 → 7006 | Avenue de la Voie Lactée → Avenue de la Voie Lactée | chaussee_separee | reconnexion | retiré seul : 8650 isolée | non |
| 8802 → 14330 | Rue Marsollier → Rue Dalayrac | chaussee_separee | reconnexion | retiré seul : 14330 isolée | non |
| 8916 → 19978 | (sans nom) → Pont de Puteaux | chaussee_separee | reconnexion | retiré seul : 19978 isolée | non |
| 12482 → 2902 | Rue Émile Deutsch de la Meurthe → Rue du Parc de Montsouris | chaussee_separee | reconnexion | retiré seul : 2902 isolée | non |
| 12831 → 12833 | Avenue Mathurin Moreau → Avenue Mathurin Moreau | chaussee_separee | reconnexion | retiré seul : 12833 isolée | non |
| 15906 → 15907 | Rue Pierre Bonnard → Rue Pierre Bonnard | chaussee_separee | reconnexion | retiré seul : 15907 isolée | non |
| 16711 → 16712 | Butte Mortemart → Butte Mortemart | chaussee_separee | reconnexion | retiré seul : 16712 isolée | non |
| 16712 → 16711 | Butte Mortemart → Butte Mortemart | chaussee_separee | reconnexion | retiré seul : 16712 isolée | non |
| 20256 → 12990 | Avenue de Clichy → Avenue de Clichy | chaussee_separee | reconnexion | retiré seul : 12990 isolée | non |
| 21473 → 20316 | Rue de Dreux → Rue du Midi | chaussee_separee | reconnexion | retiré seul : 21473 isolée | non |
| 22077 → 15560 | Avenue Corentin Cariou → (sans nom) | chaussee_separee | reconnexion | retiré seul : 15560 isolée | non |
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

## 4. Déterminisme et temps, mode par défaut (table v4)

Paris 8-9 h + 1 h, graine 1, `--assign --max-iterations 2`, demande provisoire, sans `--uturns`, lancé depuis `engine/` :

| Fils rayon | Code de sortie | Mur total | Par itération : simulation / gap / routage | Parquet SHA-256 |
|---|---|---|---|---|
| 1 | 0 | 200,0 s | 5,6 / 51,3 / 2,6 s (itération 0) | `1cbbe7ae946a8384be3cbad306c224185323ba253daefcc77ae5a1a31821e86c` |
| 18 | 0 | 35,2 s | 5,4 / 5,3 / 0,3 s (itération 0) | `1cbbe7ae946a8384be3cbad306c224185323ba253daefcc77ae5a1a31821e86c` |

- **SHA identique à 1 et à 18 fils.**
- Il diffère du SHA v3 (`6e655243…`), ce qui est attendu : 9 demi-tours sont refermés. On compte 74 845 itinéraires distincts (v3 : 74 855) et 64 471 arrivés (v3 : 64 742), avec 0 non routable.
- Provenance : `uturns.sha256 = 003c6d0b…` et `uturns_isolated_edges = [9583, 9584, 10373, 10374, 21068, 21069]`.
- Temps inchangés par rapport à la v3 (199,9 s et 34,6 s). Le comptage des arêtes isolées, fait au lancement, coûte moins de 0,1 s : la préparation reste à 0,3 s.

## 5. Précisions demandées (réserve e)

- **t5 et J2 ne sont testés que sur grille.** t5 (pas de blocage) est un test synthétique (J1). L'héritage par le sous-réseau (J2) est testé sur une grille 5 × 5 découpée, pas sur un vrai secteur de Paris.
- **« Tours d'îlot » est une interprétation non vérifiée.** Cela vaut pour les 17 cas de la v3 comme pour les 14 de la v4 : on a seulement constaté que les noms de rue diffèrent.
- **« Identique à v2 ».** La table v2 a été écrasée dans `data/processed/` par la v3 ; la remarque du validator était donc fondée.
  - Une copie de travail a été retrouvée dans le dossier temporaire de session. Son SHA est vérifié : `07efedfed728425a…` = `sortie_sha256` de ses stats.
  - Elle est désormais gardée sous `data/processed/uturns_osm_v2_07efedfe.parquet` (et `uturns_osm_stats_v2_07efedfe.json`).
  - Comparaison ligne à ligne v2 → v3 refaite : 9 277 couples dans les deux tables. Seuls 9583→9584 (`reconnexion;no_u_turn` → `no_u_turn`) et 21068→21069 (`seule_sortie;no_u_turn`) passent de permis à interdit. Les 24 reconnexions v3 sont les 25 de la v2, moins 9583→9584.
  - L'affirmation de la v3 est donc vérifiée. Reste une limite : la provenance de cette copie ne repose que sur son SHA. `data/processed/` n'est pas versionné.
- **Le temps « 28,7 s contre 15,7 s » n'est pas reproduit à l'identique.** Explication probable, mesurée ici : la vidange. Paris 5-9 h, graine 1, sans réaffectation, 18 fils, table v4 :

| Vidange | Heures simulées | Simulation | Mur total | Non routables |
|---|---|---|---|---|
| `--drain-h 0` | 4 | 15,69 s | 19,4 s | 0 / 204 055 |
| `--drain-h 1` | 5 | 28,27 s | 33,3 s | 0 / 204 055 |

Le 15,7 s de la v3 correspond à `--drain-h 0`. La cinquième heure, celle de la vidange, coûte environ 12,6 s : le réseau est alors chargé (63 266 véhicules en cours à la fin, 8 517 coincés, contre 5 494 sans vidange). Le chiffre de 28,7 s lui-même n'est pas rejoué : sa commande exacte n'est pas consignée.

## 6. Vérifications (2026-11-21)

Commandes lancées depuis `engine/` puis `pipeline/`, toutes avec un code de sortie 0 :
- `cargo fmt --check` : OK.
- `cargo clippy --all-targets -- -D warnings` : OK.
- `cargo test --release` : **54 passés**, 0 échec, 4 ignorés. Détail : cli 4, lib 6, assign 9, h1 3, h8_uturns 8 (+1 : `aretes_isolees_par_la_regle_comptees`), sector 6, t2 7, truth 11 + 1 ignoré, paris 3 ignorés.
  - Les 5 tests de vérité passent : conservation, Webster, diagramme fondamental, déterminisme, et t5 (pas de blocage), qui reste synthétique.
- `uv run pytest -q` : **203 passés**, dont 2 nouveaux : `test_reconnexion_minimale_par_retrait` et `test_reconnexion_jamais_explicite_et_justification_verifiee`.
- `ruff check` et `ruff format --check` : propres (36 fichiers). Couverture de `pipeline/uturns.py` : 97 %. Les lignes non couvertes sont les deux `ValueError` de garde et le message `ATTENTION`.
- Sabotage vérifié pour le test de minimalité. La règle v3, réimplémentée dans un script hors dépôt, rouvre les deux demi-tours parallèles vers e0 (`[False, False, True, True]`). Le test exige un seul : (2, 0), soit `[False, False, False, True]`, ce que donne la v4.

## 7. Points ouverts

- Ensemble minimal choisi par l'ordre de retrait (Butte Mortemart, §1). On peut viser un cardinal minimum, mais c'est un autre problème : ensemble couvrant, NP-difficile en général. Non fait.
- Runs H8 v1/v2/v3 faits avec les tables `07efedfe…` et `b6d1c312…` : non rejoués avec la v4.
- Réserves v2 §7 points 2, 3, 6 et 7 toujours ouvertes (« permis » = « non interdit », tours d'îlot, 3 graines, explication non testée).
