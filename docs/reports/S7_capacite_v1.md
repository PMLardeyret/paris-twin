# S7 : piste capacité, part de chaque cause dans l'écart d'états (v1)

ADR-010 p.32. HORS protocole GO v2 (gelé). Aucune métrique GO (ni somme horaire, ni GEH). `engine/`, `pipeline/pipeline/` et `data/params.toml` inchangés. Demande : `demand/provisional.parquet` (pas la v2) ; bordure `bordure_magenta_v2` (pas S6).

## Rapport (29 déc., calibration-scientist ; tout est calculé ici sauf mention)

Écart Δ en pointe, calage, 24 séries : observé 23,8 % non fluide, base simulée 4,2 % → **Δ = 19,6 pts**. Part = (NF_p − NF_base) / Δ. Entre parenthèses, la part « au bon endroit » : (rappel_p − rappel_base) / (1 − rappel_base), où le rappel est la part des heures observées non fluides qui sont aussi non fluides dans le modèle. Le rappel de la base est de 7,5 %.

| Piste | Valeur testée | Part de Δ (au bon endroit) | Source |
|---|---|---|---|
| (a) Voies réservées (OSM `psv:lanes`, `bicycle:lanes`, `busway`) | 22 à 29 arêtes notées sur 76 perdent une voie | **0 %** (0 %) | Oui, les étiquettes OSM elles-mêmes |
| (a') Retour aux voies OSM là où la BD TOPO les a augmentées | 47 arêtes | 0 % (0 %) | Non |
| (b) s effectif « très urbain, < 50 km/h » | 1 000 et 1 200 | **0 %** (0 %) | Oui : Cerema A p.4, B p.35 |
| (b) borne basse de la fourchette | 800 | 55 % (**1,8 %**) | Oui, mais au prix de fausses alarmes, de coincés et d'un débit en baisse (ligne suivante) |
| (c) Plancher piéton (plan v3) ; cycles de 90 s, tous dans [50, 90] s | v3 contre v1 | **0 %** (0 %) | Oui : IISR art. 110 C.1-C.2, dérivation S4 |
| (a)+(b)+(c) ensemble | a_haut, s = 1 000, v3 | 0 % (0 %) | Oui |
| (a)+(b)+(c) ensemble | a_haut, s = 800, v3 | 64 % (11,5 %) | Débit simulé −20,7 %, 6 198 coincés |
| (d) Boucle dans la file (plancher observé) | | **≥ 9,9 %** ; le reste n'est **pas identifiable** | Non, aucune règle chiffrée (S7_sources § 4) |
| (e) v/c calculé sur l'heure de pointe | | **0 %** par construction | Sans objet |

- **(b) à s = 800.** Le non fluide simulé apparaît aux mauvais endroits : les fausses alarmes passent de 4,1 % à 17,8 %, et il y a 888 coincés en pointe sur les arêtes notées (0 dans la base). Le débit simulé baisse de 7,6 %.
- **Pourquoi aucune capacité sourcée ne comble l'écart.** Sur les heures observées non fluides, le débit médian est de 251 véh/h par voie (audit S5). Avec la plus basse des capacités sourcées, 800 × g/C, le v/c reste compris entre 0,39 et 0,48, pour g/C entre 0,811 (médiane) et 0,649 (p10). Les états observés ont donc lieu à faible débit et forte occupation. C'est la branche congestionnée : la cause est en aval (remontée de file), dans la position de la boucle, ou dans des frictions locales, pas dans la capacité locale.
- **(d) Moteur.** Il reproduit la remontée de file à l'échelle de l'arête : stock = ⌊L × voies / 7,5⌋, aucune entrée sur une arête pleine. Mais son occupation est une moyenne sur l'arête (`output.rs` l. 32-41), pas celle d'une boucle. Dans la base, aucune arête-heure notée n'atteint un stock plein.
- **(d) Observé.** 1,9 pt de non fluide se produit aussi la nuit (1-4 h), surtout sur la série 1548 (27 %). C'est un effet de mesure, indépendant de la demande.
- **Conclusion pour le protocole v3.** Aucune correction d'offre sourcée ne réduit l'écart d'états de plus de 2 % au bon endroit. **Je ne propose aucun changement de s**, seulement une règle de voies (données OSM), sans effet sur les états. Au moins 78 % de l'écart restent sans cause chiffrable avec des boucles horaires seules.

## A. Méthode (écrite avant tout chiffre, 29 déc.)

**Périmètre.** Séries de calage du secteur (`splits_guard.calage_scope`, `score_scope`, jumelles retirées), 62 jours de calage, pointe 8, 9, 17, 18, 19 h : les 24 séries avec occupation de S5_offre_audit_v1. Non fluide = occupation ≥ 15 % (seuils CLAUDE.md, codage Ville).

**Écart de référence.** Δ = NF_obs − NF_sim,0. NF_obs = part non fluide des heures-capteurs-jours (définition de l'audit, 23,8 %). NF_sim = part non fluide des séries-heures, occupation moyenne des 10 graines (définition de l'audit). NF_sim,0 = run de base S7_base (mêmes entrées que S2_go, sauf la demande actuelle `e07fafc7…` au lieu de `c1755d40…`, absente) ; S2_go (4,0 %) est rapporté à côté.

**Part d'une piste** p = (NF_sim,p − NF_sim,0) / Δ, où NF_sim,p vient d'un run du moteur où seule l'entrée de la piste change, à sa valeur sourcée (centrale, bornes en plus). Les parts ne s'additionnent pas : un run conjoint est rapporté. Une piste sans run possible est « non identifiable » ou bornée.

- **(a) Voies.** Règle fixée avant calcul, par arête, sur les étiquettes OSM du way (`paris_highways.osm`) dans le sens de l'arête (sens unique : clé nue et `:forward` ; double sens : `:forward` pour `fwd`, `:backward` pour `bwd`) :
  - voies réservées explicites = positions `designated` de `psv:lanes`, `bus:lanes`, `bicycle:lanes` (union), ou `lanes:psv` / `lanes:bus` si plus grand ;
  - voies réservées latérales = `busway[:right|:left|:both]=lane` du côté du sens de l'arête (`opposite_lane` exclu) ;
  - variante **a_bas** : voies − explicites ; **a_haut** : voies − max(explicites, latérales) ; jamais sous 1 voie.
  - variante **a_osm** (non sourcée, diagnostic) : a_haut, puis retour à `lanes_avant_v12c` là où la BD TOPO a augmenté les voies.
  - Pistes cyclables et stationnement : OSM ne les compte pas dans `lanes` quand elles sont dans `cycleway=*` / `parking:*` ; seules les voies cyclables listées dans `bicycle:lanes` sont retirées.
- **(b) s effectif.** Toutes les arêtes notées sont à 30 km/h : classe « très urbain, approche < 50 km/h, milieu perturbé » du Cerema (S7_sources_saturation_v1, A p.4, B p.35), débit moyen observé 800-1 200 véh/h/voie. Runs s = 1 000 (centre), 800 et 1 200 (bornes). s est global dans le moteur : il s'applique à tout le secteur simulé.
- **(c) g/C et cycles.** Plan v3 (plancher piéton IISR art. 110 C.1-C.2, dérivation S4_plancher_v1) contre v1. Contrôle réglementaire : cycles dans [50, 90] s (params.toml), g/C des approches de contrôle.
- **(d) Remontées de file et définition de l'occupation.** Lecture du code (`sim.rs`, `output.rs`). Côté moteur : part des arêtes-heures notées à stock plein (`storage_fill` ≥ 0,9) et règle du coincé. Côté observé : signature « boucle dans la file » = heures non fluides la nuit (1-4 h, jours de calage), où la demande ne peut pas saturer. Part plancher de (d) = Σ_s n_s × min(NF_pointe,s, NF_nuit,s) / Σ_s n_s, en points de NF_obs, rapportée à Δ. Le reste de (d) (position de la boucle par rapport à la ligne d'arrêt) est non identifiable sans la position des boucles.
- **(e) v/c en pointe.** Lecture de code ; le v/c n'entre pas dans l'occupation simulée : part dans Δ nulle par construction, à vérifier.

Contrôles de chaque run : véhicules coincés, débit simulé des séries notées en pointe rapporté à la base (diagnostic, pas une métrique GO), occupation maximale.

## B. Résultats détaillés (`results/sim/S7_inputs/s7_analyse.json`, sha256/16 `94f640737b6b2951`, deux exécutions identiques)

Pointe, calage, 24 séries avec occupation (sans k : 550, 1554, 6207 ; 6743 sans observation). NF_obs = 23,8 % sur 6 147 heures-capteurs-jours (moyenne des jours : 26,7 %). Simulé : 120 séries-heures, moyenne des 10 graines.

| Run | NF simulé | Part de Δ | Rappel NF | Fausse alarme | Débit des séries, rapporté à la base | Occupation max | Arêtes-heures notées à stock plein | Coincés en pointe (notées) / sur le jour |
|---|---|---|---|---|---|---|---|---|
| base (`S7_base`) | 4,2 % | — | 7,5 % | 4,1 % | 0 | 0,19 | 0 % | 0 / 0 |
| S2_go (référence, demande `c1755d40…`) | 4,2 % | 0 | 7,5 % | 4,1 % | −0,6 % | 0,19 | 0 % | 0 / 0 |
| a_bas | 4,2 % | 0 | 7,5 % | 4,1 % | 0,0 % | 0,22 | 0 % | 0 / 0 |
| a_haut | 4,2 % | 0 | 7,5 % | 4,1 % | −0,1 % | 0,22 | 0 % | 0 / 0 |
| a_osm | 4,2 % | 0 | 7,5 % | 4,1 % | −0,1 % | 0,22 | 0 % | 0 / 0 |
| b_s1200 | 4,2 % | 0 | 7,5 % | 4,1 % | 0,0 % | 0,23 | 0 % | 0 / 0 |
| S2_go_sens_s1150 (existant) | 4,2 % | 0 | 7,5 % | 4,1 % | −0,6 % | 0,24 | 0 % | 0 / 0 |
| b_s1000 | 4,2 % | 0 | 7,5 % | 4,1 % | −0,4 % | 0,30 | 0,4 % | 0 / 7 |
| b_s800 | 15,0 % | 55 % | 9,2 % | 17,8 % | −7,6 % | 0,71 | 4,3 % | 888 / 4 578 |
| c_v3 | 4,2 % | 0 | 7,5 % | 4,1 % | +3,5 % | 0,24 | 0 % | 0 / 0 |
| abc (a_haut, s = 1 000, v3) | 4,2 % | 0 | 7,5 % | 4,1 % | −7,3 % | 0,60 | 2,0 % | 0 / 806 |
| abc_s800 | 16,7 % | 64 % | 18,1 % | 17,0 % | −20,7 % | 0,70 | 6,3 % | 108 / 6 198 |

- Le seul non fluide simulé de la base est la série 1334 (5 heures sur 5). Elle est observée non fluide 36 % des heures. À s = 800, le non fluide simulé apparaît sur 1306, 1309, 1322, 1324, 1345 et 4947, toutes observées sous 10 %. Les séries observées les plus saturées (1548 : 99,6 % ; 1558 : 83,4 % ; 4980 : 71,9 % ; 525 : 65,7 % ; 556 : 44,4 %) restent fluides dans tous les runs, abc_s800 compris, sauf 556 (0,8).
- (a) Voies : 58 arêtes du secteur simulé corrigées (a_bas) et 92 (a_haut) sur 580 ; parmi les 76 notées, 22 et 29. Elles concernent les séries saturées 525, 556, 1548, 1558 et 4980. L'occupation médiane simulée passe de 0,027 à 0,037. Cela ne suffit pas, car le débit reste loin de la capacité.
- (a) Constat sur les sources : là où la voie réservée est explicite, `lanes` la compte. Exemple : boulevard de Sébastopol, `lanes=3`, `psv:lanes=yes|yes|designated`. Sur 1558, 556 et 4980, la BD TOPO donne exactement le nombre de voies générales (2, 2 et 1).
- (c) Les 92 plans ont un cycle de 90 s, égal à `signals.cycle_max_s` (params.toml, paris.fr). v3 ne modifie que les verts au plancher piéton : 43 phases étaient sous ce plancher (S2_feux_v1).
- (d) Signature nocturne par série (part non fluide 1-4 h, débit médian nocturne) : 1548 : 27 % (478 véh/h) ; 1547 : 11 % ; 4947 : 4 % ; 556 : 3 % ; 1558 : 2 %. Toutes les autres sont à 0 %.
- (e) Le v/c de l'audit et de `go_diagnostic.py` est calculé sur les heures 8, 9, 17, 18, 19 (`s5_audit_offre.py` l. 217, `go_diagnostic.py` l. 69 et 105) : c'est bien l'heure de pointe. Les comptages sont horaires, donc un pic au quart d'heure (FHWA) n'est pas identifiable.

## C. Provenance et reproduction

- Binaire `engine/target/release/cli` sha256/16 `9ed25b26186050c2` (reconstruit le 29 déc. à 08:01, différent de celui de S2_go). Réseau `network_paris_v12c_v3` `d09e7638…`, `params.json` `4231960d…`, plans v1 `be83478f…`, v3 `8c968984…`, bordure v2 `42c163dd…`, demande `e07fafc7…`, OSM `paris_highways.osm` `d0e78ae3…`.
- Entrées : `results/sim/S7_inputs/` (`network_a_{bas,haut,osm}.parquet` : `06563dec…`, `2dc06cd6…`, `c3ca033d…` ; `params_b_s{1000,800,1200}.json` : `ee3937df…`, `89211e61…`, `0e29355b…`, avec un champ `etiquette_sensibilite`, ignoré par le moteur ; `voies_s7.parquet` `7017ae59…`).
- Commandes (depuis `pipeline/`) :
  - `uv run python ../tools/s7_capacite.py prepare --out-dir ../results/sim/S7_inputs`
  - `bash ../tools/s7_run.sh` : 10 runs de 23 s de mur chacun, environ 3,9 Go de mémoire
  - `uv run python ../tools/s7_capacite.py analyse --base S7_base --run a_bas=S7_a_bas … --run sens_s1150_S2=S2_go_sens_s1150 --s2-go --out …`
- Code : `tools/s7_capacite.py` (`fc78c6b4…`), `tools/s7_run.sh` (`c1bc0b57…`), `tests/test_s7_capacite.py` (8 tests). Pytest et ruff : voir le compte rendu.
- Périmètre : `splits_guard` (assertions sur les jours et les séries de calage). Aucun jour ni aucune station retenus ne sont lus.

## D. À contre-vérifier (validator)

1. **Écart de périmètre avec l'audit.** S5 donne 4,0 % simulé sur 125 séries-heures, soit 25 séries, dont 6743 qui n'a aucune observation. Ici, 4,2 % sur 120 (24 séries), le même ensemble que pour l'observé.
2. **Règle des voies réservées** (`voies_reservees`, sens `fwd`/`bwd`) : à relire sur 10 ways tirés au hasard, en particulier `busway:left=lane` sur un sens unique.
3. **La part « au bon endroit »** (rappel apparié jour par jour) n'est pas une métrique du GO. Elle n'est pas déclarée d'avance comme critère.
4. **L'argument du v/c entre 0,39 et 0,48.** Il combine le débit de l'audit (251 véh/h par voie, heures non fluides) et le g/C de contrôle de l'audit, avec s = 800. Il n'est pas recalculé série par série.
5. **Le plancher (d)** suppose que l'effet de position de la boucle est au moins aussi fort en pointe que la nuit.
6. **Les runs à s = 800** présentent des coincés (règle du véhicule coincé). Ce sont des symptômes, pas des résultats exploitables.
