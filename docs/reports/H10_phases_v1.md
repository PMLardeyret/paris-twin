# K1 et H10 : paramètres [supply]/[signals] proposés, garde de fixture, audit des phases de feux (v1)

sim-engineer, 2026-11-21. Décisions PM K1 et K2 (`docs/decisions/DEC-log.md`). Rien n'est commité, aucun fichier verrouillé n'est modifié : le SHA de `data/params.toml` vaut toujours `5b3098f3…0ea0`.

## 1. K1 : paramètres, garde, étiquette

### 1.1 Proposition `docs/params_proposal_supply_signals.toml`

Le fichier a pour SHA-256 `266ee9b5d6a78e12074d…`.

Il couvre toutes les valeurs [supply] et [signals] que le moteur lit réellement. Le relevé a été fait dans `engine/core/src/params.rs`, puis aux points d'usage :
- `[supply]` :
  - `saturation_flow_vphgpl` = 1800 ;
  - `critical_occupancy_min` = 0,12 et `critical_occupancy_max` = 0,15, qui ne servent qu'au test T3 du diagramme fondamental.
- `[signals]` : `cycle_min` 50, `cycle_max` 90, `cycle_max_tram` 120, `yellow` 3, `min_green` 7, `all_red` 2, `lost_time` 4.
- `[signals.design_flow_ratio]`, par classe de voie : motorway 0,40, trunk 0,40, primary 0,35, secondary 0,30, tertiary 0,25, défaut 0,15.

Ce sont exactement les valeurs de la fixture : le test `tests/test_params_proposal_supply_signals.py` vérifie l'égalité. Aucune valeur n'est inventée. Chacun des 16 groupes de clés porte un commentaire `SOURCE` ou `SOURCE A VERIFIER`, et le test le vérifie aussi.

Une annexe, en commentaires seulement, liste les constantes codées en dur, à décider par PM :
- la formule de Webster 1,5L+5 (Webster 1958) ;
- Y ≥ 0,95, qui force cycle_max ;
- les 2 phases séparées à 45° de la branche la plus large ;
- les décalages nuls.

Attention : un run hors fixture exige aussi [vehicle], [engine] et [adaptation], absents de `data/params.toml`. Ils sont hors du périmètre K1 et sont proposés dans `docs/params_proposal.toml`. Tant que PM ne les a pas ajoutés, le moteur refusera l'export.

### 1.2 Commande PowerShell pour PM

Cette commande ajoute le bloc compris entre les marqueurs `DEBUT` et `FIN`, en CRLF et sans BOM, comme le fichier actuel.

```powershell
cd C:\Users\pierr\Documents\paris-twin
Get-FileHash data\params.toml -Algorithm SHA256   # attendu 5B3098F36E448125F76239C7D1564B7E20B2BAE6E7E030AEA2F4F433694F0EA0
Copy-Item data\params.toml data\params_avant_K1_2026-11-21.toml
$p = Get-Content docs\params_proposal_supply_signals.toml -Raw -Encoding UTF8
$i = $p.IndexOf('# ----- DEBUT'); $bloc = $p.Substring($i, $p.IndexOf('# ----- FIN') - $i) -replace '\r?\n', "`r`n"
[System.IO.File]::AppendAllText("$PWD\data\params.toml", "`r`n" + $bloc, (New-Object System.Text.UTF8Encoding $false))
Get-FileHash data\params.toml -Algorithm SHA256   # attendu 9913DE580DA377758EFBB10EDA44B6F58B0E073D420B03E33BE899B7D78988C2 (11 236 octets) si la proposition n'est pas modifiée
cd pipeline; uv run python -m pipeline.params_json
```

Ce qui a été vérifié : la procédure a été reproduite octet pour octet en Python sur une copie, dans le scratchpad. Le SHA obtenu est celui annoncé. L'export `params_json` contient alors [clean, match, signals, supply, traffic_state_thresholds], et [supply]/[signals] sont égaux à la fixture.

Ce qui n'a pas été vérifié : la commande elle-même n'a pas été lancée dans PowerShell.

### 1.3 Garde et étiquette

- CLI :
  - la fixture est refusée avec le code 1 et un message explicite, qui renvoie à l'export `params_json` et à `--params-fixture-test` ;
  - elle est reconnue par son contenu (fins de ligne normalisées), par son nom, ou par son marqueur `_avertissement` (copie dérivée) ;
  - avec `--params-fixture-test`, le run donne le code 0, affiche une ligne `ATTENTION` et écrit `params_fixture: true` et `params_etiquette: "parametres de fixture"` dans la provenance ;
  - test : `fixture_de_parametres_refusee_hors_option_de_test`, dans `engine/cli/src/main.rs`.
- `calib_report` :
  - nouvelle ligne d'en-tête « Paramètres du moteur : … » et nouvelle métrique `engine_params_etiquette` ;
  - pour les runs antérieurs à K1, l'étiquette est déduite du nom ou du SHA des paramètres. Vérifié sur `results/sim/H8_demitours/osm` : « paramètres de fixture (run antérieur à K1, d'après le nom ou le SHA) ». Le run H10 donne « paramètres de fixture ».
- `tools/h8_run.sh` passe désormais `--params-fixture-test`.
- `results/sim/run_window.sh` n'a pas été modifié et échouera maintenant, comme voulu.
- `docs/reports/H9_capacite_provenance_v1.json` n'est pas réécrit.

## 2. H10 : audit des phases

### 2.1 Méthode

- `--signals-audit <csv>` écrit une ligne par branche entrante de chaque nœud à feux. La fonction source est `twin_core::signals::SignalTable::audit`, c'est-à-dire les plans réellement simulés.
- Colonnes : nombre de branches, phases, phases servies, cycle, phase de la branche, vert, vert effectif, part de vert = vert effectif / cycle.
- `tools/h10_phases.py` croise ce CSV avec les anneaux (`rings.csv`, itération finale) :
  - branche mal servie = sans phase, ou part de vert < 10 % ;
  - arête d'anneau « en aval » = son nœud amont est le nœud d'une branche mal servie.
- Run de référence `results/sim/H10_phases/reference` (`cmd.txt`) :
  - Paris 5-9 h + 1 h de vidange, graines 1, 2 et 3, `--assign --max-iterations 5` ;
  - table de demi-tours OSM par défaut (v4 `003c6d0b…`) ;
  - demande `35c90ace…`, fixture étiquetée, intersections `4a5aec8c…` ;
  - code 0, 482 s de mur.
- Contrôles indépendants :
  - comparaison avec la reproduction Python de H9 sur 664 arêtes communes : écart maximal 3,5e-5 sur g/C, 3e-7 sur le cycle ; aucune arête à feux de H9 ne manque ;
  - tests `engine/core/tests/h10_phases.rs` (2) et `tests/test_h10_phases.py` (3), dont un sabotage qui retire une arête de sa phase et doit la faire ressortir.

### 2.2 Résultats

Le détail par branche est dans `docs/reports/H10_phases_v1.csv` (5 058 lignes, SHA `700bf49d…`).

| Mesure | Valeur |
|---|---|
| Nœuds à feux, nombre de plans | 2 116 |
| Branches entrantes | 5 058 |
| Branches sans phase | **0** |
| Branches avec part de vert < 10 % | **0** |
| Part de vert : min / p01 / médiane / max | 0,229 / 0,252 / 0,458 / 0,680 |
| Branches par carrefour (1/2/3/4/5/6) | 346 / 864 / 666 / 218 / 18 / 4 |
| Carrefours à ≥ 5 branches | **22** (114 branches), tous à 2 phases servies, part de vert de 0,252 à 0,588 |
| Phases servies (1/2) | 712 / 1 404 ; un plan à 1 phase servie a une seconde phase piétonne de 7 s |
| Cycles (50 / 56,7 / 68 s) | 1 994 / 111 / 11 |
| Arêtes d'anneau distinctes en pointe 7-10 h, 3 graines | 128 (graines 1/2/3 : 99 / 117 / 128) |
| En aval d'une branche mal servie | **0 / 128 = 0 %** (0 % pour chaque graine ; 0 % aussi sur 5-10 h) |
| En aval d'un carrefour à ≥ 5 branches | 0 / 128 |
| En aval d'un nœud à feux quelconque (contexte) | 23 / 128 = 18,0 % |
| Arêtes d'anneau qui sont elles-mêmes des branches de feux | 22 ; part de vert de 0,315 à 0,68 (médiane 0,56) |

Les 22 carrefours à ≥ 5 branches, donnés par node_id avec leurs voies principales :
- 4394 (Cours de Vincennes / Trône / Picpus), 8760 et 6771 (Victor Hugo), 12333 (Place Charles Michels), 10398 (Courcelles) ;
- 12308 (Charonne / Ledru-Rollin), 11571 (Pont Mirabeau), 161 (Kléber / Boissière), 12304 (Chapelle), 7822 (Clichy / Caulaincourt) ;
- 8127 (Porte de Bagnolet), 5417 (Pelleport), 7564 (Tolbiac), 10778 (Martial Valin), 9484 (Nogent) ;
- 8151 (Iéna / Nations-Unies), 10056 (Prony), 7679 (Kellermann), 10128 (Villiers), 11848 (Havre / Haussmann / Tronchet) ;
- 7016 (Pierre Curie), 8229 (Secrétan).

**Décision selon le brief : 0 % ≤ 30 %. Aucune correction testée ; j'arrête ici.**

### 2.3 Limites à relire

- Avec le plan reconstruit actuel, le critère « < 10 % de vert » ne peut pas être atteint, par construction :
  - il y a 2 phases Webster, avec y entre 0,15 et 0,40 par classe ;
  - le vert minimal est de 7 s et le cycle va de 50 à 90 s ;
  - la plus petite part possible est donc d'environ 0,23.

  Le 0 % mesure donc la cohérence du plan simulé (chaque branche a une phase), pas la qualité des feux réels. Les branches d'un carrefour à 5-6 branches réparties sur 2 phases restent une simplification : leur part de vert n'est pas mauvaise, mais leurs mouvements sont regroupés.
- Cet audit n'a pas de puissance : avec le plan Webster actuel, une part de vert < 10 % est impossible (minimum 0,229), donc l'ensemble des branches mal servies est vide par construction et le 0 % ne dépend pas de la définition d'« en aval ». Il montre que chaque branche a une phase, rien de plus. « En aval » (u = nœud à feux) n'est pas le sens de la remontée de file (v = nœud à feux : 22 arêtes sur 128) ; les 18 % n'excluent pas les feux comme cause. Run fait avec la fixture, la demande contaminée et les intersections d'avant V1.2c (étiquetés).
- Concurrence de données : `data/processed/intersections.parquet` a été remplacé à 02:07 par V1.2c (data-engineer), après le lancement du run H10 (02:04), qui a lu `4a5aec8c…`, aujourd'hui `intersections_avant_v12c.parquet`. J'ai refait l'audit seul sur le nouveau fichier (`ad1467d2…`), à titre indicatif et non versionné :
  - 2 126 plans, 5 059 branches ;
  - 0 branche sans phase, 0 branche sous 10 % ;
  - 22 carrefours à ≥ 5 branches ;
  - 0 % en aval, et 19,5 % en aval d'un feu quelconque.

  La conclusion est inchangée. Il faudra refaire le run si V1.2c est branché.
- Non-régression : 8-9 h + 1 h, graine 1, 2 itérations, intersections `4a5aec8c…`. Le Parquet `1cbbe7ae…e86c` est identique à H8 v4 : K1 et H10 ne changent pas la simulation.
