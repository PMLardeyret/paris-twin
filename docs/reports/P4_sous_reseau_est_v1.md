# P4 : sous-réseau Est à frontière figée (v1)

sim-engineer, 2026-11-23. Décision PM P1-P10, point 4 (`docs/decisions/DEC-log.md`).

## Tolérances annoncées avant le run (écrites le 2026-11-23 à 09:45 UTC, avant tout run du sous-réseau)

Référence : run A (`results/sim/N3_depart5h/A_v17_s1_v2`, V1.7 + N1, graine 1, itération finale). Fenêtre 5-10 h, sans vidange.
- **T1 anneau** : premier relevé (pas de 60 s) où un anneau contient au moins 34 des 42 arêtes de l'anneau de Bercy de A (80 %), à 7:23 ± 15 min (26 580 ± 900 s).
- **T2 vitesse** : vitesse d'Edie sur les arêtes intérieures du disque, chaque heure de 5 h à 9 h : |sous-réseau / A − 1| ≤ 15 %.
- **T3 volume** : véhicules-km sur les mêmes arêtes et heures : |sous-réseau / A − 1| ≤ 15 %.
- Sous-réseau **fidèle** si T1, T2 et T3 tiennent. Sinon : arrêt, aucune conclusion tirée du sous-réseau.
- Script : `results/sim/P4_sous_reseau_est/p4_compare.py` (définitions en tête du fichier).

## Verdict

**Sous-réseau infidèle : T1, T2 et T3 échouent toutes les trois.** Conformément au brief, je m'arrête là. Aucune conclusion sur Bercy ne doit être tirée de ce sous-réseau. Aucun réglage n'a été tenté après coup : une seule configuration a été lancée, celle annoncée ci-dessus.

## Ce qui a été construit

- **Zone** : disque Lambert-93, centre (655 487,68 ; 6 858 980,22), rayon 2 735 m.
  - Le centre est le centroïde des nœuds des 42 arêtes de l'anneau de Bercy de A (t = 26 580 s, itération finale). Le rayon vaut celui de l'anneau (735 m) plus 2 km. Le disque couvre Bercy, Charenton, Gravelle et le périphérique extérieur Est.
  - Une arête est **intérieure** si ses deux nœuds sont dans le disque (2 892), **d'entrée** si seul son nœud aval y est (54), **de sortie** si seul son nœud amont y est (59). Le sous-réseau compte 3 005 arêtes, 1 726 nœuds et 284 plans de feux.
  - Les plans de feux et leurs temps sont ceux de Paris (`SignalTable::restrict`).
  - Liste des arêtes : `results/sim/P4_sous_reseau_est/est_r2735_s1/zone_edges.csv` (sha256 `fe6c2bc1…0ba4`).
- **Demande** : V1.7 (`demand/provisional_v1.7_v2.parquet`, sha256 `8f18e323…0c16`), restreinte aux trajets dont l'itinéraire traverse la zone.
  - Chaque itinéraire est découpé en tronçons maximaux d'arêtes gardées, en gardant le chemin exact.
  - Un tronçon qui part de l'origine du trajet garde son heure de départ.
  - Un tronçon qui vient de l'extérieur entre forcément par une arête d'entrée ; sinon, erreur.
- **Frontière figée : injection déterminée depuis `edges_hourly.parquet` de A**, et non flux véhicule par véhicule. Raison : A n'écrit que des agrégats horaires par arête ; ses itinéraires finaux réaffectés ne sont sauvegardés nulle part, et rejouer A est interdit.
  - **Entrées** : pour chaque arête d'entrée e et chaque heure h, quota = max(0, débit_A(e, h) − départs de la demande ayant e pour origine dans h).
    - Les injections sont régulières dans l'heure, décalées de longueur / vitesse_A(e, h) pour que le passage sur e tombe dans h.
    - Elles puisent d'abord dans les tronçons venant de l'extérieur par e, dans l'ordre (heure d'entrée à vide, indice). Si cette réserve est épuisée, elles puisent dans un complément cyclique de la même réserve. À défaut, le déficit est compté.
  - **Sorties** : sur chaque arête de sortie, plafond horaire = débit_A(x, h). Une sortie en fin d'itinéraire y exige deux crédits : le crédit d'écoulement de l'arête (feu, capacité) et un crédit de frontière.
  - Code :
    - moteur : `Sim::with_exit_caps`, inactif par défaut ;
    - CLI : `engine/cli/src/frozen.rs` ;
    - options : `--frozen-zone CX,CY,R --frozen-from PARQUET [--frozen-seed N]`.
- **Itinéraires** : plus courts chemins de l'itération 0 de Paris (temps à vide + retard de feu), sans réaffectation : `--assign` est exclu en mode figé.

## Commande

Depuis la racine du dépôt. Le binaire est construit dans un `CARGO_TARGET_DIR` hors dépôt (sha256 `3f1e1abf…2c5e`). Texte exact : `results/sim/P4_sous_reseau_est/est_r2735_s1/cmd.txt`.

```
RAYON_NUM_THREADS=4 cli.exe --network data/processed/network_paris_v12c_v3.parquet --nodes data/processed/network_nodes.parquet --intersections data/processed/intersections_v12c.parquet --params data/processed/params.json --trips demand/provisional_v1.7_v2.parquet --start-h 5 --hours 5 --drain-h 0 --seeds 1 --frozen-zone 655487.68,6858980.22,2735 --frozen-from results/sim/N3_depart5h/A_v17_s1_v2/edges_hourly.parquet --summary ... --ring-log ... --out ...
uv run --project pipeline python results/sim/P4_sous_reseau_est/p4_compare.py results/sim/P4_sous_reseau_est/est_r2735_s1
```

- Référence A : `edges_hourly.parquet`, sha256 `9a65d28b…4d45`.
- Contrôle de la formule : le script recalcule l'Edie Paris entier de A à 8 h à 8,4958 km/h, pour 8,50 dans le journal de A.

## Résultats (arêtes intérieures, graine 1)

| Heure | Edie A (km/h) | Edie sous-réseau | Écart | véh-km A | véh-km sous-réseau | Écart | véh-h A | véh-h sous-réseau |
|---|---|---|---|---|---|---|---|---|
| 5 | 32,44 | 24,11 | −25,7 % | 28 733 | 28 282 | −1,6 % | 886 | 1 173 |
| 6 | 19,05 | 9,51 | −50,1 % | 41 764 | 36 076 | −13,6 % | 2 192 | 3 794 |
| 7 | 6,88 | 2,31 | −66,5 % | 35 717 | 18 337 | −48,7 % | 5 188 | 7 954 |
| 8 | 1,25 | 0,41 | −67,0 % | 12 801 | 4 839 | −62,2 % | 10 253 | 11 729 |
| 9 | 0,45 | 0,11 | −75,4 % | 6 309 | 1 662 | −73,7 % | 14 069 | 15 050 |

Anneaux, relevés à 60 s :

| | Premier anneau | Premier anneau ≥ 34/42 de Bercy | Relevés avec anneau 7 h / 8 h / 9 h |
|---|---|---|---|
| A, anneaux contenus dans la zone | 26 580 s (7:23) | 26 580 s | 33 / 44 / 30 |
| Sous-réseau | 28 800 s (8:00) | 28 800 s | 0 / 19 / 2 |

- **T1** : échec, l'anneau arrive 37 min plus tard (tolérance : 15 min).
- **T2** : échec, l'écart d'Edie dépasse −26 % dès 5 h, puis va de −50 à −75 %.
- **T3** : échec à partir de 7 h (écart de −49 % et au-delà) ; à 5 h et 6 h, l'écart reste dans la tolérance.

Bilan d'injection (`injection_s1.csv`) :
- quotas extérieurs : 5 434 / 7 537 / 9 355 / 3 545 / 1 730 de 5 h à 9 h ;
- tronçons tirés de la réserve : 25 886 ; complément cyclique : 1 607, dont 1 589 à 8-9 h ; déficit : 108 ;
- départs propres à la zone : 48 072 ;
- réserve de tronçons extérieurs : 88 343, dont 62 457 non injectés ;
- attentes au plafond de frontière : 450 408 (pas × tête prête) ;
- véhicules coincés libérés : 3 918, soit 5,2 % des injectés (corrigé après validator : 3 918 / 75 565).

## Constats (lus dans les sorties ; aucun run supplémentaire)

1. **Le sous-réseau est plus lent que A dès 5 h, à volume égal.** Les véhicules-km baissent de 1,6 %, les véhicules-heures montent de 32 %, et il n'y a d'anneau nulle part. La lenteur précède donc le blocage. Deux causes possibles, que ce run ne permet pas de séparer :
   - les itinéraires de l'itération 0, qui concentrent la charge, au lieu des itinéraires réaffectés de A ;
   - les plafonds de sortie, déjà actifs.
2. **Le premier anneau apparaît exactement à 28 800 s**, l'instant où le plafond horaire de sortie passe de 7 893 à 2 888 véh/h.
   - Ce plafond est le débit sortant de A à 8 h, alors que A est déjà bloqué.
   - Le moment où l'anneau se forme dépend donc du pas horaire de la frontière, non de la dynamique interne. Même tombé à 7:23, il n'aurait rien prouvé.
3. **La frontière figée au pas horaire transmet le blocage de A sans en reproduire la cause.**
   - En 7-9 h, les débits de A aux frontières sont ceux d'un réseau déjà bloqué.
   - Imposés comme plafonds, ils font déborder les files sur les arêtes intérieures, alors que dans A ces véhicules ont pu s'écouler par des chemins réaffectés.

## Pistes (non faites, à décider par PM)

- Lors du prochain run Paris entier autorisé, faire écrire par le moteur les itinéraires finaux par trajet et les instants de passage aux arêtes de frontière. On aurait alors une frontière réelle, véhicule par véhicule. Cela demande un run Paris entier, interdit ici.
- Une autre forme de frontière changerait peut-être le verdict : plafonds à un pas plus fin que l'heure, ou sorties libres avec le seul crédit d'écoulement. Ce serait toutefois du réglage après coup, à annoncer comme une nouvelle expérience avec ses propres tolérances.

## Contrôles

- **Déterminisme** : deux runs identiques (`est_r2735_s1`, `est_r2735_s1_bis`) donnent les mêmes sha256 :
  - Parquet `9abc080a…03e6` ;
  - `rings.csv` `d29f966e…07a6` ;
  - `injection_s1.csv` `db8303cc…199e`.
  
  Un troisième run, avec le binaire final (correction d'un message seulement), redonne le même Parquet.
- **Non-régression hors mode figé (SHA)** : comparaison du binaire du dépôt `engine/target/release/cli.exe` et du nouveau binaire.
  - Le binaire du dépôt (sha256 `05cd64b7…c042`, binaire P2) a seulement été exécuté, pas reconstruit.
  - Configuration : mode `--sector-edges`, disque de 1 000 m (525 arêtes, `results/sim/P4_sous_reseau_est/nonreg/secteur_r1000.parquet`), 5-7 h, graine 1.
  - Résultat : Parquet `761fec35…0fb0` et `rings.csv` `8b032f66…3453` identiques.
  - **Non démontré sur Paris entier**, faute de run Paris entier permis. Le cas sans plafond est couvert par le test moteur `p4_plafonds_absents_ou_vides_dynamique_inchangee`.
- **Tests** : `cargo test --release` (4 fils, target séparé) passe avec 0 échec.
  - Les tests ignorés sont les mêmes qu'avant : 3 dans `paris.rs`, 1 dans `truth.rs`.
  - Tests de vérité verts : `t1_conservation_a_chaque_pas`, `t2_webster_c0_proche_du_minimum_simule`, `t3_diagramme_fondamental`, `t4_determinisme_bit_a_bit`, `t5_pas_de_blocage_a_demande_nominale`, et t5b, t5c, t5d.
  - Nouveaux tests : 2 dans le moteur, 2 dans `frozen.rs`, et les conflits d'options du mode figé dans `options_b3_p1`.
- `cargo clippy --all-targets -- -D warnings` : sans warning.

## Temps

- **Run de 5 h simulées, 4 fils :**
  - premier run : 16 s de mur, dont 6,0 s de simulation et 8,1 s de demande + routage ;
  - second run : 32 s, dont 18,3 s de simulation, machine chargée ;
  - soit 1,2 à 3,7 s par heure simulée pour la simulation seule.
- Les heures congestionnées coûtent le plus. D'après le journal de progression du second run, les heures 6 à 9 ont pris 0,6 / 3,2 / 6,1 / 7,8 s.
- **Troisième run : 870 s.** L'heure 9 seule y a pris 833 s (09:51:44 → 10:05:37 UTC), contre 7,8 s au run précédent, pour une sortie identique. C'est une pause de la machine, non du calcul ; la cause n'est pas établie (veille probable, comme pour N3 B).

## Erratum du 1er janv. 2027 (V3_moteur_validation_v1, point 5)
Le plafond de sortie du mode sous-réseau (`ExitCaps`, règle de crédit de P4) perdait le reliquat de crédit quand le taux ne divise pas le pas. Sur ce run, la règle retirait 0,4 à 7,4 % de capacité de sortie selon l'heure (5 h : −4,0 % ; 6 h : −7,4 % ; 7 h : −3,4 % ; 8 h : −1,4 % ; 9 h : −0,4 %), pour un déficit réalisé de 20 à 44 %. Le verdict « infidèle, aucune conclusion » tient. Le constat 2 et l'interprétation « plafonds de A » sont confondus avec ce défaut : **ce run ne peut pas être cité comme preuve contre une frontière à plafonds horaires.** La règle n'est pas corrigée (réserve P4-R-exitcaps, bloquante avant tout usage de `--frozen-zone`).
