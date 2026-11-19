# V1-diag : blocage persistant du moteur sous demande V1.6 (v1)

Agent : sim-engineer, 2026-11-19. Décision PM 2026-11-19 (diagnostic seul, offre avant demande).
Périmètre : aucune modification de `engine/`, de la demande, de `data/params.toml`, des jours ou stations. Les sensibilités au temps de coincement utilisent des copies de la fixture `engine/core/tests/data/params_v1.json` hors dépôt ; aucune n'est une proposition de valeur.

## Méthode et reproductibilité

- Moteur : `engine/` inchangé depuis le commit `7404aa7` (HEAD `1b77a4f`), binaire `engine/target/release/cli.exe` (V1.8). Paramètres : `engine/core/tests/data/params_v1.json` (jam_spacing 7,5 m, longueur effective de boucle 5,5 m, stuck_time 300 s, dt 1 s). Demande : `demand/provisional.parquet` (V1.6). Graines 1, 2, 3 explicites.
- Sortie V1.8 réanalysée : `results/sim/V1.8_fenetres/edges_hourly.parquet` (fenêtres [h−1 ; h+1), heure h retenue).
- Outil de diagnostic hors dépôt (crate qui dépend de `twin-core` par chemin et n'utilise que son API publique : `Sim::step`, `edge_states`, `finish`) : même fenêtre [7 h ; 9 h), mêmes itinéraires et mêmes graines que la CLI, instantanés par arête à 8 h et 9 h, chronologie toutes les 300 s, temps de référence par trajet. Il reproduit la CLI au véhicule près (arrivés 91 422 / 91 093 / 91 383 ; coincés 3 053 / 3 306 / 2 956 ; rotations 13 / 15 / 13 ; cf. `results/sim/V1.8_fenetres/h08/cli.log`).
- Archive locale (non versionnée, `results/` est ignoré par git) : `results/diag/V1_diag_blocage/` : `diag_crate/` (source), `diag_*.py` (analyses polars, lancées avec `pipeline/.venv/Scripts/python.exe -I <script> results/diag/V1_diag_blocage`), `out300/`, `out60/`, `out10/` (instantanés, journaux), `cli_*.log|parquet`.

| Commande | Code de sortie | Mur |
|---|---|---|
| `cargo build --release --offline` (crate de diagnostic) | 0 | 2 min 00 s |
| `diag.exe out300` (stuck 300 s), `out60`, `out10` | 0 / 0 / 0 | ≈ 21 s chacun |
| `cli.exe … --start-h 8 --hours 1 --drain-h 0 --seeds 1,2,3` (8-9 h à froid) | 0 | 6,1 s |
| `cli.exe … --start-h 0 --hours 9 --drain-h 0 --seeds 1,2,3` (journée continue 0-9 h, D7) | 0 | 176,8 s, soit 6,55 s par heure simulée |
| `python -I diag_a.py`, `diag_bc.py`, `diag_d.py`, `diag_cyc.py`, `diag_little.py`, `diag_portes.py`, `diag_tree.py` | 0 (après correction d'encodage et de noms de fichiers) | < 30 s |
| `cargo clippy --all-targets --offline -- -D warnings` (engine/, inchangé) | 0 | |
| `cargo test --release --offline` (engine/, inchangé) | 0 (23 réussis, 3 ignorés) | 13,9 s |

## a) Occupation au-delà du plafond 0,733 : définition, pas un défaut d'accumulateur

Source : `diag_a.py` sur `V1.8_fenetres/edges_hourly.parquet` (1 626 768 lignes).
- Rectification du chiffre : **568 arêtes (13 118 lignes) dépassent 0,733**, et **9 arêtes seulement (208 lignes) dépassent 1** (max 1,0957).
- Les 13 118 lignes ont toutes `overflow_veh_s` > 0. `occupancy` est recalculée exactement par 5,5 × (storage_fill × S × 3600 + overflow_veh_s) / (L × voies × 3600) (écart max 2,2e-16). Sans le surnombre, le maximum est 0,73327 ≤ 5,5/7,5. `storage_fill` vaut au plus 1,0000 exactement. Le surnombre est au plus 1 véhicule (max overflow_veh_s/3600 = 1,0).
- Cause : `loop_occupancy` (`engine/core/src/output.rs` l. 30-39) compte tous les véhicule-secondes, y compris le véhicule admis en surnombre par la règle du véhicule coincé (S+1, `sim.rs` l. 445-448). `storage_fill` (l. 42-44) l'exclut. Le dépassement relatif vaut 5,5/(L × voies) : +0,002 sur une arête de 2 813 m-voie, +0,37 sur une arête de 15 m à 1 voie (S = 2).
- Arêtes types : 19836 (tertiary, 15,06 m, 1 voie, S = 2, h10, graine 3 : occ 1,096, surnombre 3 598 s, 14 sorties) ; 194 (secondary, 15,16 m, h9, g3 : 1,089, surnombre 3 600 s, 1 sortie) ; 8621 (tertiary, 15,25 m, h9, g1 : 1,082, surnombre 3 600 s, **0 sortie**). Une occupation > 1 signale une arête courte restée à S+1 toute l'heure, donc bloquée : c'est un symptôme du blocage (d), pas sa cause.
- Constat lié : 41 arêtes sur 22 594 ont S = 1 et une seule a S < voies. Le stockage minimal n'explique pas le blocage.

## b) Vitesse moteur 16,7 km/h contre Edie 7,9 km/h : l'agrégat de `speed_kmh` est biaisé, Edie est la bonne définition

Source : `diag_bc.py` et `diag_little.py`. Réseau entier, 7-21 h, `V1.8_fenetres`.
- Définitions : `speed_kmh` (output.rs l. 74-78) = L × sorties / Σ temps passé **des véhicules sortis** de l'arête dans l'heure. Agrégée en moyenne harmonique pondérée par les véh-km, elle vaut Σ véh-km sortis / Σ temps des traversées achevées. Edie vaut Σ véh-km sortis / Σ véh-h **présents** (`veh_time_s`). Même numérateur, même périmètre : seul le dénominateur diffère.
- Reproduction : moteur 16,76 / 16,61 / 16,74 ; Edie 7,89 / 7,94 / 7,92 (graines 1/2/3). Σ véh-h présents / Σ temps des sorties = 2,12 / 2,09 / 2,11, ce qui explique le facteur 2,1.
- Pourquoi : la moitié du temps-véhicule est passée par des véhicules qui ne sortent pas de l'arête dans l'heure. 56,7 % des véh-h 7-21 h sont sur des arêtes-heures en surnombre (`overflow_veh_s` > 0), 2,7 % sur des arêtes-heures sans aucune sortie. En heure 8 (graine 1) : 28 678 véh-h présents contre 14 278 h de traversées achevées. `speed_kmh` souffre donc d'un biais du survivant : il ignore les véhicules bloqués.
- Robustesse d'Edie au numérateur (distances partielles des véhicules en cours, h8, graine 1) : véh-km présents (L × n) 3 882 à 8 h et 7 330 à 9 h, d'où un encadrement [9,53 ; 9,92] km/h autour de 9,66. L'effet est ≤ 3 %, alors que l'écart de facteur 2 vient du dénominateur.
- Limite commune aux deux mesures : le temps passé en file d'origine (13 209 véhicules en attente à 9 h, graine 1) n'est compté ni par l'une ni par l'autre, si bien qu'Edie reste optimiste.
- Verdict : retenir Edie (V1.8 l'a fait). `speed_kmh` par arête reste juste comme vitesse des traversées achevées, mais ne doit pas être agrégé en vitesse de réseau.

## c) `rotations_au_rouge` en heure de pointe, Paris entier, 8-9 h, graines 1/2/3, demande V1.6

Sources : Parquet et `cli.log` cités, `diag_bc.py`.

| Run | Graine 1 | Graine 2 | Graine 3 | Coincés (h8) |
|---|---|---|---|---|
| Fenêtre [7 ; 9) (méthode V1.8), heure 8 | **13** | **15** | **13** | 2 855 / 3 119 / 2 777 |
| Même fenêtre, heure 7 (chauffe) | 0 | 0 | 0 | 198 / 187 / 179 |
| 8-9 h à froid (réseau vide à 8 h) | 0 | 0 | 0 | 465 / 430 / 459 |
| Journée continue 0-9 h (D7), heure 8 | **27** | **24** | **17** | 5 192 / 5 129 / 4 549 |
| Sensibilité stuck_time 60 s, fenêtre [7 ; 9), h8 | 53 | 45 | 49 | 9 760 / 8 735 / 9 152 |
| Sensibilité stuck_time 10 s, fenêtre [7 ; 9), h8 | 71 | 90 | 93 | 53 068 / 53 971 / 55 046 |

- Le test 5 exige 0 à demande nominale. Il n'est pas tenu sous la demande V1.6 dès qu'il y a une chauffe.
- Les 22 arêtes déclenchantes en h8 (fenêtre [7 ; 9)) sont toutes dans le sud-est : avenue de Gravelle, boulevard Poniatowski, quai de Bercy, rue Robert-Etlin, avenue de Saint-Maurice, place Édouard-Renard.

## d) Cause du blocage : surcharge locale (routage figé sans capacité) au sud-est, refermée en anneau d'interblocage par la règle à 300 s ; ni le stockage, ni les feux, ni les portes

Sources : `diag_d.py`, `diag_cyc.py`, `diag_little.py`, `diag_portes.py`, `diag_tree.py`. Fenêtre [7 ; 9), instantanés à 8 h et 9 h.

1. **Accumulation.** Les véhicules en route à 9 h sont 51 230 (38 021 sur les arêtes et 13 209 en file d'origine), contre 13 735 attendus en écoulement fluide (temps de référence = temps à vide + retard de feu moyen, celui du routage). En h8 : 28 678 véh-h contre 13 617 en fluide. Pour les trajets arrivés, le rapport temps réel / temps de référence a une médiane de 1,04 : la perte est concentrée, pas diffuse.
2. **Un seul foyer.** À 9 h, 1 962 têtes de file sont bloquées par un aval plein, dont 1 786 par une chaîne qui aboutit à **un unique anneau de 42 arêtes**, identique pour les 3 graines (3,4 km, 1 037 véhicules pour un stockage de 1 010, toutes les arêtes pleines). Il passe par l'avenue de Gravelle, l'avenue de la Porte de Charenton, la rue de Charenton, le boulevard Poniatowski, la rue Robert-Etlin, le quai de Bercy, le périphérique extérieur et la bretelle trunk_link vers Gravelle. Aucun cycle jusqu'à 8 h 20 (t = 30 000 s, graine 1, pas de 300 s). Le premier apparaît à 8 h 25 (66 arêtes, 756 têtes en amont), puis 62 arêtes à 8 h 30, et l'anneau de 42 arêtes est stable dès 8 h 35 (`out300/log.txt`). L'arbre de refoulement des trois principales racines couvre 1 825 arêtes (moitié est de Paris), 29 156 des 38 021 véhicules présents et **13 156 des 13 209 véhicules en file d'origine** : l'attente aux portes est un effet de ce refoulement.
3. **Moteur de la surcharge : l'affectation tout-ou-rien sur coûts à vide.** Les coûts sont le temps à vide plus le retard de feu (`routing.rs` l. 46-50), sans terme de capacité ni réaffectation (routage figé V1). 150 arêtes reçoivent une charge 8-9 h supérieure à leur capacité effective (débit de saturation × voies × part de vert), dont 23 plus de 2 fois. L'avenue de Gravelle (tertiary, 1 voie, voies d'origine OSM) reçoit 4 465 à 4 502 véh/h pour 1 800 de capacité (945 sur l'arête 22487 à feu), soit v/c 2,5 à 4,7. Sur l'anneau : rue Robert-Etlin 3 023 (1 voie), avenue de la Porte de Charenton 2 525 (1 voie, v/c 1,4 à 2,1), boulevard Poniatowski 3 624 (2 voies, v/c ≈ 1,0).
4. **Rôle de la règle à 300 s : elle referme l'anneau, elle ne crée pas l'accumulation.** Avec stuck_time 10 s, aucun cycle n'existe à 9 h et 1 785 têtes restent bloquées. Le refoulement garde le même foyer : rue de Charenton (v/c 1,53) avec 828 têtes en amont, place Édouard-Renard 463, quai de Bercy 290. On compte alors 48 666 véhicules en route contre 51 230, et 93 986 arrivés contre 91 422 (+2,8 %). Avec 300 s, l'anneau tourne d'un véhicule par arête environ toutes les 300 s, ce qui donne les rotations de c). Il est figé en pratique.
5. **Écartés, chiffres à l'appui.**
   - Stockage : S = 1 sur 41 arêtes ; surnombre ≤ 1 véhicule.
   - Capacité des portes : départs 8-9 h ≤ 0,21 × capacité de l'arête d'origine sur toutes les arêtes d'origine (0 sur 80 216 départs au-delà), donc l'attente aux portes vient de l'aval.
   - Feux pris isolément : 5 058 arêtes à feu, cycles de 50 s à 93 %, part de vert médiane 0,46 (q10 0,28). Sur les 53 racines hors anneau à 9 h, 43 sont au rouge à l'instant de l'instantané : c'est le fonctionnement normal d'un feu, et ces racines ne portent que 176 têtes. Les feux réduisent toutefois la capacité de 7 des 42 arêtes de l'anneau (part de vert de 0,35 à 0,68).
   - Demi-tours et giratoires : aucun 2-cycle de demi-tour, aucun anneau giratoire.
6. **Conclusion.** Le blocage persistant est d'abord un problème d'offre et de modèle, pas de volume de demande. L'affectation figée sans capacité concentre des flux de 2 à 5 fois la capacité sur quelques axes d'une voie au sud-est (Gravelle, Charenton, Robert-Etlin). Le modèle de files n'a aucune règle de non-blocage de carrefour. Les files refoulent alors jusqu'à fermer un anneau d'interblocage, que la règle à 300 s ne libère qu'à raison d'environ 12 rotations par heure. Ailleurs dans Paris, l'accumulation reste proche du fluide. La demande V1.6 ne peut être jugée trop forte qu'une fois l'affectation sensible à la capacité en place (réaffectation `reassign_frac` du brief, non implémentée en V1).

## Corrections proposées (non faites ; accord PM requis)

| # | Proposition | Domaine | Effet attendu |
|---|---|---|---|
| P1 | Réaffectation itérative du brief (temps de parcours courants, `p_guided`, `reassign_frac` = 0,10, arrêt à < 2 % de variation des flux), avant tout calage | moteur | supprime l'essentiel des 150 arêtes à v/c > 1 de l'affectation tout-ou-rien |
| P2 | Exporter `veh_time_s` (ou la vitesse d'Edie par arête) dans le Parquet ; documenter `speed_kmh` comme « vitesse des traversées achevées » ; ne plus l'agréger | moteur, sortie | supprime l'ambiguïté de b) |
| P3 | `occupancy` : documenter qu'elle inclut le surnombre (≤ 1 véhicule) ou la plafonner au stock ; ajouter une colonne « arête à S+1 toute l'heure » comme indicateur de blocage | moteur, sortie | a) sans ambiguïté |
| P4 | Règle de non-blocage de carrefour (un véhicule n'entre dans le carrefour que si l'aval a de la place après le pas, ou priorité à l'anneau ou à l'axe) : à décider par ADR, car la file actuelle n'a pas de priorité aux nœuds sans feu | moteur | empêche la fermeture d'anneaux |
| P5 | stuck_time = 300 s : consigne du brief, à confirmer par PM. MATSim utilise 10 s par défaut (source à vérifier par PM) ; 10 s supprime l'anneau ici mais multiplie les coincés par environ 19 | paramètre (PM) | |
| P6 | Plafond 0,733 (5,5 / 7,5) : la paire jam_spacing / longueur effective rend la classe « bloqué » quasi inatteignable ; à revoir par PM avec sources | paramètre (PM) | |
| P7 | Vérifier avec data-engineer le nombre de voies et la classe de l'avenue de Gravelle et de la rue Robert-Etlin, ainsi que l'origine des 4 500 véh/h (flux A4) | données | |

## Points à relire par le validator
- La détection de cycle suit `head_next` parmi les têtes dont `blocked_since` est défini. Une chaîne qui passe par une arête non bloquée s'arrête là (racine).
- Le temps de référence fluide inclut le retard de feu moyen r²/2C : 13 735 véhicules en route à 9 h est une valeur indicative, pas une borne.
- La fenêtre [7 ; 9) part d'un réseau vide. La journée continue (D7) double les rotations en h8 (17-27), avec 111 714 à 136 465 véhicules en cours à 9 h selon la graine.
