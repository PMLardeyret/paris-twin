# P1-G v2 : corrections après relecture (docs/reports/P1G_validation_v1.md)

Ce rapport complète `P1G_T2_v1.md`, qui garde ses mesures. Les corrections de rédaction demandées au point 5 y sont faites directement.

## 1. B2 : un test où T2 change vraiment le résultat

Le cas jouet `bottleneck` est dans `engine/core/tests/t2_criteria.rs` :
- deux amenées de 100 m convergent sur une arête de 11 m (stockage 2), parcourue en 550 s à vide ;
- 12 trajets.

Le test `t2_change_le_resultat_sur_un_goulot_et_le_refus_est_compte` vérifie la conservation à chaque pas et que tout le monde arrive. Sortie brute :

```
[t2 goulot] ref : coinces=11 refus=0 surnombre=1 fin=3626 ; T2 : coinces=0 refus=8261 surnombre=0 fin=6632
```

Assertions :

| | Référence | T2 |
|---|---|---|
| `t2_refus` (compteur exposé dans `SimOutput`, `SimSummary` et les critères) | 0 | > 0 |
| Passages forcés | > 0 | 0 |
| Stockage dépassé (S+1) | ≥ 1 | 0 |
| Dernière arrivée | | plus tardive qu'en référence |
| (b) | > 0 | « sans objet » |
| (b') | | 0 |

Le test `t2_goulot_deterministe_a_1_et_n_fils` porte sur 8 réplications (départs décalés par graine), passées par `par_replications` dans des pools à 1, 1 et 6 fils. Il vérifie que le Parquet, les arrivées (en bits), `t2_refus`, les coincés et le surnombre sont égaux. T2 est sollicité dans chaque réplication.

**Neutralisation.** La condition `would_force && !no_block_box` a été remplacée temporairement par `would_force && (true || …)`. Résultat : les 2 tests ÉCHOUENT (« T2 : aucun passage force ni rotation », left 11 ; puis `x.3 == 0` faux). Le source a ensuite été restauré, ce que confirme le grep.

Les tests de grille 8×8 sont renommés `grille_temoin_*` : à cette charge, T2 n'est pas sollicité, et `t2_refus == 0` y est maintenant asserté.

## 2. B1 : mode du run enregistré

Le fichier `provenance_demande.json` est écrit dans le dossier de `--out`. Il l'est toujours, y compris pour `--od` et `--synthetic-trips` :
- au lancement, avec `statut = "en_cours"` et `out_sha256 = null` ;
- puis après l'écriture du Parquet, avec `statut = "termine"` et `out_sha256`.

Le module est `twin_core::provenance` ; le test `cles_de_provenance_stables` vérifie les clés.

Clés exactes (schéma `provenance_run_v2`) :

| Clé | Contenu |
|---|---|
| `schema`, `engine_version` | |
| `statut` | `en_cours` ou `termine` |
| `out` | nom du Parquet |
| `out_sha256` | 64 hex, ou null |
| `demand_kind` | `trips`, `trips_redraw`, `od` ou `synthetic` |
| `trips`, `trips_sha256` | inchangés, null sans `--trips` |
| `od`, `zones` | `{name, sha256}` ou null |
| `synthetic_trips` | entier ou null |
| `params` | `{name, sha256}` : SHA-256 du JSON de paramètres réellement lu |
| `network`, `nodes` | `{name, sha256}` |
| `intersections`, `sector_edges` | `{name, sha256}` ou null |
| `assign` | booléen |
| `p_guided`, `max_iterations`, `reassign_frac`, `flow_convergence`, `tt_bin_s` | valeurs effectives, null sans `--assign` |
| `no_block_box`, `redraw` | booléens |
| `demand_seed` | entier ou null |
| `seeds` | liste |
| `start_h`, `hours`, `drain_h` | fenêtre |
| `rayon_threads` | information seulement |

Vérifications sur les 3 runs du § 4 :
- `sha256sum` du Parquet est égal à `out_sha256` pour les 3 runs (3a11d432…, 67cdfbfd…, 0a11a0ac…) ;
- `trips_sha256` de T1 vaut 123dc49b… ;
- `params.sha256` (params_v1.json) vaut 0e2d9d72….

## 3. Critères

Les critères sont dans `engine/core/src/criteria.rs` et sont publiés dans `summary.json` (`criteria`, `criteria_iter0`, `iterations[]`) ainsi que dans le journal du CLI, avec une ligne par heure.

- **Heures de vidange.** Chaque heure porte le champ `vidange`.
- **(c) Edie de pointe.** Elle est publiée deux fois :
  - `edie_pointe_kmh`, vidange comprise ;
  - `edie_pointe_hors_vidange_kmh`, calculée sur les heures de pointe qui commencent avant la fin de la fenêtre de départs, avec `heures_pointe_hors_vidange`. Pour une fenêtre 7-9 h, c'est l'heure 8 seule.
- **(b) sous T2.** Le critère vaut « sans objet » : `coinces_sans_objet = true` et `part_coinces_cumules = null`.
- **(b') Véhicules encore en route.** Le rapport en route ÷ injectés est donné en fin d'heure et en fin de run (`en_cours_fin`, `part_en_cours_fin`).
- **(d) Relative gap.**
  - Le gap des guidés est affiché séparément de celui de tous les trajets (« tous X / guidés Y »).
  - C'est un **rapport** sur des coûts de Little max(c0, N/X) : 14,3 = 1 430 %, pas 14,3 %.
- **Limite connue : (c) ignore les véhicules en attente aux origines.** Il compte les véhicule-heures sur les arêtes seulement, comme `calib_report`. Ce n'est pas corrigé ici.

## 4. Départ à 7 h : Réf / T1 / T1+T2, 7-9 h + 1 h de vidange

Protocole : 3 graines, 5 réaffectations, p = 0,5. Code de sortie 0 pour les 3 runs.

| Run | Demande | Commande |
|---|---|---|
| Réf | `demand/provisional.parquet` | `scratchpad/g/froid_ref/cmd.txt` |
| T1 | `demand/provisional_portes_capteurs_v1.parquet` | `scratchpad/g/froid_t1/cmd.txt` |
| T1+T2 | idem + `--no-block-box` | `scratchpad/g/froid_t1t2/cmd.txt` |

Valeurs : moyenne [min-max] sur 3 graines, sans IC. « it0 » désigne les itinéraires initiaux, « it5 » l'état après 5 réaffectations. h9 est l'heure de vidange.

| Critère | Réf | T1 | T1+T2 |
|---|---|---|---|
| it0 : anneaux h7 | 0,0 [0,0-0,0] | 0,0 [0,0-0,0] | 0,0 [0,0-0,0] |
| it0 : anneaux h8 | 35,7 [31,0-38,0] | 29,7 [28,0-33,0] | 33,0 [30,0-38,0] |
| it0 : anneaux h9 (vidange) | 53,7 [52,0-57,0] | 23,3 [20,0-25,0] | 34,0 [32,0-38,0] |
| it0 : (b) coincés / injectés (%) | 3,13 [3,00-3,25] | 3,52 [3,42-3,61] | s.o. (T2) |
| it0 : (b') en route fin / injectés (%) | 29,83 [29,71-30,00] | 26,65 [26,33-27,15] | 27,59 [27,38-27,75] |
| it0 : Edie h8 hors vidange (km/h) | 9,61 [9,53-9,66] | 10,19 [10,09-10,26] | 10,00 [9,95-10,05] |
| it5 : anneaux h7 | 1,7 [0,0-5,0] | 1,3 [0,0-4,0] | 3,3 [0,0-5,0] |
| it5 : anneaux h8 | 17,7 [13,0-26,0] | 17,3 [16,0-19,0] | 22,7 [19,0-26,0] |
| it5 : anneaux h9 (vidange) | 46,7 [45,0-49,0] | 18,0 [16,0-20,0] | 21,3 [19,0-25,0] |
| it5 : plus grand anneau (arêtes) | 68,0 [66,0-70,0] | 72,7 [68,0-82,0] | 77,7 [68,0-83,0] |
| it5 : (b) coincés / injectés (%) | 3,44 [3,35-3,53] | 3,42 [3,22-3,73] | s.o. (T2) |
| it5 : (b') en route fin / injectés (%) | 25,53 [25,37-25,76] | 22,09 [21,97-22,14] | 23,06 [22,89-23,34] |
| it5 : T2 refus (pas × têtes) | 0 | 0 | 5 303 928 [5 163 059-5 527 414] |
| it5 : Edie h7 (km/h) | 24,19 [24,09-24,30] | 25,02 [24,98-25,09] | 24,93 [24,83-25,03] |
| it5 : **Edie de pointe hors vidange = h8 (km/h)** | 12,01 [11,87-12,09] | 12,76 [12,69-12,82] | 12,48 [12,30-12,60] |
| it5 : Edie de pointe h8+h9, vidange comprise (km/h) | 6,58 [6,51-6,62] | 7,31 [7,26-7,38] | 7,03 [6,95-7,09] |
| it5 : Edie h9 (km/h) | 1,35 [1,35-1,35] | 1,94 [1,87-2,05] | 1,73 [1,72-1,74] |
| gap tous, it. 0 (rapport) | 5,088 [4,655-5,886] | 5,116 [4,634-5,627] | 4,711 [3,798-5,323] |
| gap guidés, it. 0 (rapport) | 5,095 [4,648-5,887] | 5,096 [4,616-5,563] | 4,688 [3,774-5,313] |
| gap tous, it. 5 (rapport) | 3,522 [3,232-4,023] | 4,888 [4,103-5,509] | 6,161 [3,952-7,388] |
| gap guidés, it. 5 (rapport) | 2,832 [2,603-3,285] | 3,967 [3,438-4,290] | 4,996 [3,068-6,063] |
| Variation des flux, dernière it. (%) | 3,01 [2,92-3,16] | 3,52 [3,12-3,95] | 3,45 [3,19-3,77] |
| Injectés | 142 652 | 142 697 | 142 697 |

Lecture (3 graines, aucun IC, chiffres ci-dessus seulement) :

- **Le départ à 8 h masquait la congestion de 8 h.**
  - Avec l'heure 7 en préchargement, l'heure 8 a 17 à 23 relevés avec anneau après 5 réaffectations, dans les 3 variantes. Au départ à 8 h, elle n'en avait que 0 à 3 (v1, § 4 bis).
  - L'Edie de l'heure 8 tombe à 12,0-12,8 km/h, contre 21,9-22,6 km/h au départ à 8 h.
  - 22 à 26 % des injectés sont encore en route à 10 h.
- **T1 garde un avantage, réduit.** Par rapport à la référence :
  - même nombre d'anneaux en heure 8 (17,3 contre 17,7) ;
  - moins d'anneaux en vidange (18 contre 47) ;
  - moins de véhicules en route (22,1 % contre 25,5 %) ;
  - Edie h8 plus haute de 0,75 km/h ;
  - mais un gap plus élevé (4,9 contre 3,5).
  - (b) est identique, 3,4 %, au-dessus de la cible de 1 %.
- **T1+T2, dans cette version de T2, est moins bon que T1** : plus d'anneaux en heure 8 (22,7), un gap plus élevé et plus de véhicules en route.
- **Aucune variante ne remplit G1 au départ à 7 h** : (a) n'est pas à 0 et (b) est au-dessus de 1 %. La condition G5 n'est pas remplie.
- Ces runs sont à p = 0,5 seulement : la confusion part guidée / avancement relevée par le validator n'est pas levée (pas de run à p = 1 au départ à 7 h).
- T1 reste contaminée (pondération sur toutes stations et tous jours, sans split) : c'est une indication de sensibilité, pas une validation.

## 5. Anneau précoce de T1 (point 5)

Le test ignoré `paris_premier_anneau` (`engine/core/tests/paris.rs`, variables `PT_TRIPS`, `PT_SEED`, `PT_START_H`) rejoue les itinéraires de l'itération 0 jusqu'au premier anneau. Il s'appuie sur une nouvelle méthode, `Sim::rings()`, qui donne les arêtes de chaque anneau (diagnostic en lecture seule).

- **T1, graines 1 et 2, à 30 240 s.** C'est le même anneau de **3 arêtes à la Porte Brancion** (15e) :

| `edge_id` | Way OSM | Voie | Classe | Longueur | Stockage |
|---|---|---|---|---|---|
| 16386 | 362885190 | | trunk_link | 15 m | 4 |
| 8856 | 31614833 | avenue de la Porte Brancion | secondary | 30,5 m | 4 |
| 12738 | 84796907 | avenue de la Porte Brancion | secondary | 26,2 m | 3 |

  C'est un artefact déterministe d'une petite boucle d'échangeur.
- **Référence, graine 1.** Le premier anneau apparaît à 33 360 s et compte 62 arêtes (tertiary et primary) : ce n'est pas le même phénomène.
- **Non fait.** L'anneau de 2 arêtes à 30 300 s de l'itération 5 n'est pas identifié, car il faudrait sauvegarder les itinéraires de l'itération 5.

## 6. Tests et vérifications

- `cargo fmt` est propre.
- `cargo clippy --all-targets -- -D warnings` : 0 warning.
- `cargo test --release` : 43 tests passés, 0 échec. 4 tests sont ignorés : 3 essais Paris, dont `paris_premier_anneau`, et 1 test long de `truth.rs`.
- Les 5 tests de vérité (`truth.rs` : conservation, Webster, diagramme fondamental, déterminisme, pas de blocage généralisé) sont verts. Le code moteur sur leur chemin a changé (mémo de `try_rotate`/`find_cycle`, branche T2 de `sim.rs`) ; le comportement est inchangé (tests verts, Parquet identique). Avec 3 graines et des plages qui se recouvrent, « T1+T2 plus mauvais que T1 » n'est pas établi ; T1 améliore l'Edie h8 (+0,76 km/h), les anneaux de vidange et les véhicules en route, pas les anneaux de l'heure 8. « Porte Brancion = artefact d'échangeur » : non démontré.

## 7. Points à relire par le validator

1. **Assertion temporelle du goulot.** Le test `t2_change_le_resultat…` exige une dernière arrivée plus tardive sous T2. C'est vrai ici (6 632 contre 3 626 s), mais ce n'est pas une propriété générale de T2.
2. **Sémantique de `t2_refus`.** Le compteur compte des (pas, tête de file), pas des véhicules : 5 millions sur Paris ne veut pas dire 5 millions de véhicules.
3. **Statut de la provenance.** `out_sha256` lie le fichier au Parquet. Un run interrompu laisse `statut = "en_cours"` : `calib_report` doit le refuser.
4. **Écart entre départ à 7 h et départ à 8 h.** L'heure 8 n'est fiable qu'avec un préchargement. Les critères P1 doivent-ils se juger au départ à 7 h ? C'est à décider par PM.
5. **Saturation de `en_cours_fin`.** Le calcul `departed.saturating_sub(arrived)` ne sature que dans les tests unitaires qui placent des véhicules sans les injecter. En run normal, la conservation garantit departed ≥ arrived.
