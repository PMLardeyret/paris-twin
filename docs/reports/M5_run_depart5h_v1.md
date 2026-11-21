# M5 : run de diagnostic, départ 5 h, 3 graines, réseau v3, demande V1.7 (v1)

sim-engineer, 2026-11-21. Décision PM M5 (`docs/decisions/DEC-log.md`, « M1-M6 »). **Diagnostic du moteur, pas un calage.** Rien n'est commité. Ni `data/params.toml`, ni les splits, ni `data/field/`, ni le code moteur n'ont été modifiés.

> **V1.7 provisoire ; volume 5-11 h = 1,205 × profil par construction ; entrants près des portes surestimés (entrants seuls +29 % du total observé à 8 h).**
> Trois graines seulement : aucun chiffre ci-dessous n'est destiné au mémoire. Les GEH et les vitesses d'Edie ne se lisent pas comme un calage.

## Configuration

- **Binaire** : `engine/target/release/cli.exe`, reconstruit depuis `main` sans code L3. `cargo build --release` ne recompile rien (déjà à jour depuis M3). Aucune option `--cut-internal-signals` dans le code. SHA `8969fb55…7309`.
- **Entrées et SHA-256** :
  - demande `demand/provisional_v1.7_v2.parquet` = `8f18e32343bc9d6ed916ee454408ed5e220f52331ee2e03cccbe333b00260c16`, conforme à `8f18e323…c16` et inscrit par le moteur dans chaque `provenance_demande.json` ;
  - `params.json` `4231960d…`, avec `params_fixture: false` ;
  - réseau `network_paris_v12c_v3` `d09e7638…` ;
  - `intersections_v12c` `ad1467d2…` ;
  - demi-tours OSM `003c6d0b…` ;
  - nœuds `45408912…`.
- **Run principal** (`results/sim/M5_depart5h/s123_t18/`) :
  - départs de 5 h à 19 h (`--start-h 5 --hours 14`), 1 h de vidange, fin à 20 h ;
  - `--assign --max-iterations 5` (standard I2/I3), p_guided 0,5 ;
  - graines 1, 2 et 3 ; 18 fils ; 1 216 880 trajets ; 0 non routable ;
  - code 0, Parquet `5309186a…bf07`.
- **Fenêtre** : le run va jusqu'à 19 h pour que l'heure 18 soit une heure de départ pleine (GEH à 18 h). L'heure 19 est la vidange, exclue du GEH.

## Déterminisme entre nombres de fils

Configuration : graine 1, départs 5-9 h + 1 h, `--max-iterations 2`, mêmes entrées (`s1_5-9h_t1`, `s1_5-9h_t18`).

| Fils | Code | Mur | Parquet SHA-256 |
|---|---|---|---|
| 1 | 0 | 662 s | `217a2392dd617a78c872334bf614c014171607fdf037686b25291dbd94f0505c` |
| 18 | 0 | 125 s | identique |

Les deux runs ont tourné en même temps : les temps de mur sont perturbés. La fenêtre et le nombre d'itérations sont réduits par rapport au run principal, pour le coût.

## Résultats par graine (run principal)

« Heure 8 » = 8:00-9:00. Les anneaux sont comptés en relevés avec anneau sur 60 (un relevé par minute), avec la taille maximale en arêtes. L'Edie « moteur » porte sur toutes les arêtes du graphe intra-muros, périphérique compris. L'Edie « hors périph. » est la méthode `calib_report.edie_speed` avec longueur effective 5,5 m.

| | g1 | g2 | g3 | moyenne |
|---|---|---|---|---|
| Anneaux, heure 8 : relevés / max | 60/60 / 42 | 60/60 / 42 | 60/60 / 42 | 60/60 |
| Anneaux distincts par relevé, heure 8 | 1,08 | 1,05 | 1,00 | 1,04 |
| Anneaux, heure 19 (vidange) : relevés / max | 60/60 / 122 | 60/60 / 119 | 60/60 / 98 | 60/60 |
| Edie moteur, heure 8 (km/h) | 8,50 | 8,48 | 8,35 | 8,44 |
| Edie hors périph., heure 8 (km/h) | 8,86 | 8,86 | 8,70 | 8,81 |
| En route à 8:00 (fin de l'heure 7) | 44 956 | 45 891 | 45 327 | 45 391 |
| En route à 9:00 (fin de l'heure 8) | 102 961 | 104 041 | 104 096 | 103 699 (36,8 %) |
| En route en fin de run (20:00) | 950 033 | 962 473 | 946 111 | 952 872 (78,3 % des injectés) |
| Coincés cumulés / injectés | 2,48 % | 2,79 % | 2,71 % | 2,66 % |
| GEH < 5, heure 8 (calage) | 18,0 % | 18,0 % | 17,2 % | 17,7 % (Σ M/Σ C 0,59) |
| GEH < 5, heure 18 (calage) | 0,0 % | 0,0 % | 0,0 % | 0,0 % (Σ M/Σ C 0,002) |
| GEH < 5, heures 8, 9, 17 et 18 | 7,6 % | 7,5 % | 7,1 % | 7,4 % |
| GEH < 5, heures 5 à 18 | 9,5 % | 9,1 % | 9,5 % | 9,3 % |
| Réaffectation : variation finale des flux | 8,5 % | 8,7 % | 7,7 % | non convergée |

Le GEH est calculé sur les stations de calage seulement (490 stations jointes sur 493) et les jours d'apprentissage (62 jours), via `splits_guard` (split `3d002526…af9f`). L'artefact de demande M4 est contrôlé par `check_artifact`, avec le même split. Il est calculé par tranche horaire.

Profil horaire, moyenne des 3 graines :

| Heure | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14-18 |
|---|---|---|---|---|---|---|---|---|---|---|
| GEH < 5 | 38,9 % | 27,7 % | 18,1 % | 17,7 % | 11,9 % | 8,6 % | 4,3 % | 3,8 % | 0,1 % | 0,0 % |
| Edie moteur (km/h) | 30,5 | 23 | 16 | 8,4 | 4,4 | 2,4 | 1,2 | 0,5 | 0,07 | ≤ 0,02 |

## Comparaison au run M3

M3 = V1.6, réseau v3, `results/sim/M3_reference/v3_v12c_t18`. **V1.6 est calée sur 869 stations non filtrées par K3.**

Les deux runs ne sont pas comparables terme à terme. M3 utilise 1 graine, des départs de 8 à 9 h sans préchauffe, 2 réaffectations et la demande `35c90ace…` (1 407 740 trajets/jour). Les écarts mêlent donc la demande, la préchauffe et le nombre d'itérations.

| | M3 (V1.6, 8-9 h + 1 h, g1) | M5 (V1.7, 5-19 h + 1 h, moyenne de 3 graines) |
|---|---|---|
| Anneaux, heure 8 | 0/60 | 60/60 (environ 1 anneau de 42 arêtes) |
| Anneaux, vidange | 33/60, max 42 (heure 9) | 60/60, max 98-122 (heure 19) |
| Edie moteur / hors périph., heure 8 | 21,08 / 19,47 km/h | 8,44 / 8,81 km/h |
| En route à 9:00 | 26 647 | 103 699 |
| En route en fin de run | 13 504 (16,8 %, à 10:00) | 952 872 (78,3 %, à 20:00) |
| GEH < 5, heure 8, calage (Σ M/Σ C) | 16,8 % (0,61) sur 489 stations | 17,7 % (0,59) sur 489 stations |
| GEH < 5, heure 18 | non simulé | 0,0 % |

## Constats de diagnostic, à signaler (rien n'a été corrigé)

1. **Blocage généralisé du réseau à partir de midi, dans les 3 graines.** Le compteur « en route » croît de 86 000 à 93 000 par heure de 13 h à 18 h, soit à peu près le débit injecté. Arrivés : 254 000 à 271 000 sur 1 216 880. L'Edie descend sous 0,1 km/h dès 13 h. Le GEH de l'après-midi (0 %) mesure ce blocage, pas la demande.
   - Le test obligatoire 5 (pas de gridlock à demande nominale, synthétique) reste vert. Mais la règle du coincé à 300 s n'empêche pas ce blocage sur le réseau réel.
   - Je ne peux pas trancher entre deux causes : une surcharge de demande (V1.7 à +51 % de 5 à 11 h sur les stations de calage, d'après M4 v2) ou un défaut de capacité ou de priorité du moteur. **Je recommande que le debugger le traite avant tout run V1.7 de la journée entière.**
2. **Un anneau de 42 arêtes se forme entre 7 h 16 et 7 h 20 dans les 3 graines.** Ce sont les mêmes arêtes à chaque fois : quai de Bercy, boulevard Poniatowski, avenue de la Porte de Charenton, rue Robert-Etlin, avenue de Gravelle, périphérique extérieur et bretelles `trunk_link`. 37 des 42 arêtes sont encore en anneau à 20 h. Cette zone est celle de la porte de l'Est (A4 / Charenton / Gravelle), où H11 et M4 situent la surestimation des entrants. Le run M3 vidange avec un anneau de même taille maximale (42), sans que je puisse vérifier qu'il s'agit des mêmes arêtes : M3 n'a pas de `--ring-log`.
3. **Le Σ M/Σ C à 8 h vaut 0,59**, alors que la demande est en excès. Une partie des véhicules n'atteint pas les capteurs : files aux portes et anneau. Ce n'est pas un déficit de demande.

## Fichiers

Dossier `results/sim/M5_depart5h/` :
- `s123_t18/`, `s1_5-9h_t1/` et `s1_5-9h_t18/` : `cmd.txt`, `log.txt`, `summary.json`, `rings.csv`, `edges_hourly.parquet`, `provenance_demande.json` ;
- `m5_metrics.py`, le script d'indicateurs (lancé depuis `pipeline/` avec `PYTHONPATH=.`) ;
- `metrics_m5.json` et `metrics_m3_v3_v12c_t18.json`.

## Vérifications

- `cargo test --release` (engine/) : code 0, tous verts, 4 ignorés comme en M3. Les 5 tests obligatoires sont inclus.
- Code moteur non modifié depuis M3 (`git status engine/` vide).

## Points pour validator

1. Le choix de la fenêtre (départs jusqu'à 19 h pour obtenir le GEH à 18 h) et celui de l'Edie « moteur » (périphérique compris) à côté de l'Edie hors périphérique.
2. Le contrôle de déterminisme entre nombres de fils est fait sur une configuration réduite (5-9 h, 2 itérations), pas sur le run principal.
3. La lecture des constats 1 et 2 : surcharge de demande ou défaut moteur.
4. La comparaison à M3 est biaisée par la préchauffe (0 h contre 3 h) et le nombre de réaffectations (2 contre 5).
