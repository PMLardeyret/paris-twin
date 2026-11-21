# H9 — Audit de capacité (données seulement), v1

Décision PM J5 (`docs/decisions/DEC-log.md`). Aucune simulation lancée. Tous les chiffres sont **calculés ici** par
`tools/h9_capacite.py` (sauf mention), sorties `results/audit/H9_capacite.csv` (1 ligne par arête),
`results/audit/H9_capacite.json` (agrégats, provenance), carte `docs/figures/H9_capacite_carte_v1.svg`
(copie de `results/audit/H9_capacite_carte.svg`).
Commande (racine du dépôt) : `uv run --project pipeline python tools/h9_capacite.py --check-run results/sim/H8_demitours/osm`
(code de sortie 0 ; deux exécutions → SHA identiques : CSV `f2598f78…75fd`, JSON `865e25a4…41b9`, SVG `bab90ee2…2d5c`).

## Verdict au critère de PM

**13 arêtes sur 1 934 (0,67 %) ont un débit observé P99 supérieur à la capacité du moteur.** Seuil de PM : 10 %.
Le critère « capacité suspect n° 1 » n'est **pas** déclenché. Je ne conclus pas au-delà (voir limites, § 6).

## 1. Périmètre (garde-fou du split respecté)

- Split : lu uniquement via `pipeline/splits_guard.py` (`calage_scope`, `restrict_days`) ; SHA du fichier
  `3d002526…af9f` (= J4). Script refusant de tourner sans split (testé).
- Jours : 62 jours du lot `calage` (= mardis-jeudis 2025 hors fériés et vacances zone C ∩ calage ; égalité vérifiée).
- Stations : `sensor_edges.usable` ∧ `observe` ∧ `iu_ac` non nul ∧ station de calage → 701 stations (sur 876 usable),
  698 avec au moins une heure de comptage, **1 934 arêtes**. 60 arêtes portent 2 stations : débit de l'arête = max des
  P99 de ses stations (sensibilité « min » : même résultat, 0,67 %).
- Comptages : `counts.parquet`, lignes `usable`, `q` non nul. P99 = quantile linéaire (Hyndman-Fan 7) sur toutes les
  heures-jours de calage de la station (médiane 1 384 heures ; 13 stations < 100 heures, aucune parmi les dépassements).

## 2. Capacité du moteur (constantes réellement utilisées)

`capacité = s × voies × g/C`, reproduite du code (aucun appel au moteur) :
- `cap_vps = s × voies × capacity_factor` : `engine/core/src/network.rs:107-119` ; `capacity_factor = 1` et
  `voies = max(lanes, 1)` à la lecture : `network.rs:590,593`. Crédit d'écoulement = cap × part de vert du pas :
  `engine/core/src/sim.rs:588-603`.
- **s = 1 800 véh/h de vert/voie** : `engine/core/tests/data/params_v1.json:10`, fichier passé au CLI par les runs
  (provenance H8 : `params_v1.json`, SHA `0e2d9d72…56c5`), valeur reprise de `data/params.template.toml:9`
  (FHWA Traffic Analysis Toolbox III). **Constat** : `data/params.toml` (verrouillé) ne contient pas de section
  `[supply]` ni `[signals]` ; le moteur tourne sur la fixture.
- **g/C : hypothèse Webster `reconstructed` sur 100 % des feux** (2 116 plans, aucun relevé terrain) :
  `SignalTable::reconstruct`, `engine/core/src/signals.rs:269-294` (appelé `engine/cli/src/main.rs:393`) ; deux phases
  par axe (`:174-197`), Webster (`:115-170`), vert effectif = G + jaune + rouge intégral − temps perdu (`:65-80`).
  Constantes `params_v1.json:16-29` : jaune 3 s, rouge intégral 2 s, temps perdu 4 s/phase, vert min 7 s, cycle 50-90 s,
  **y de conception par classe (0,40/0,35/0,30/0,25/0,15) = PROPOSITION non sourcée**. Sans feu : g/C = 1.
  g/C des 664 arêtes à feu : min 0,252, P10 0,42, médiane 0,588, max 0,68.
- **Contrôle contre le moteur** (run `results/sim/H8_demitours/osm`, départ 5 h, 3 graines, 5 réaffectations) :
  débit horaire simulé max / capacité recalculée, arêtes à feu : P99,9 = 0,994, max = 1,005 ; **0 arête > capacité
  + 2 %** (feu ou non) ; plusieurs arêtes plafonnent exactement à 756 = 1 800 × 0,42. La reproduction est cohérente.
- Voies : colonne `lanes` / `lanes_source` du réseau compilé (`pipeline/pipeline/network.py:435-460`). `default` =
  table par classe par sens (`network.py:67-76`, « choix de travail non sourcé », DEC-log 2026-11-18). Attention :
  `osm` à double sens avec seul `lanes` = total ÷ 2 arrondi bas (`network.py:450`), étiqueté `osm`.

## 3. Parts d'arêtes au-dessus de la capacité (P99, principal)

| Découpage | n | dépassent | part |
|---|---|---|---|
| **Toutes** | 1 934 | 13 | **0,67 %** |
| voies `osm` | 1 751 | 7 | 0,40 % |
| voies `default` | 183 | 6 | 3,3 % |
| `osm` double sens / sens unique | 980 / 771 | 4 / 3 | 0,41 % / 0,39 % |
| `default` double sens / sens unique | 58 / 125 | 1 / 5 | 1,7 % / 4,0 % |
| primary (+ _link) | 1 038 | 1 | 0,10 % |
| secondary | 712 | 9 | 1,3 % |
| tertiary | 134 | 2 | 1,5 % |
| residential | 49 | 1 | 2,0 % |
| unclassified | 1 | 0 | 0 % |
| arête portant un feu / sans feu | 664 / 1 270 | 13 / 0 | 2,0 % / 0 % |
| 1 voie / 2 voies / ≥ 3 voies | 667 / 961 / 306 | 10 / 3 / 0 | 1,5 % / 0,31 % / 0 % |

Par heure de pointe (8, 9, 17, 18, 19 h ; P99 de l'heure) : 0,57 / 0,78 / 0,57 / 0,67 / 0,88 % ; moyenne de l'heure :
0,10 / 0,05 / 0,10 / 0,21 / 0,26 %.
Ratio observé/capacité : médiane 0,237, P90 0,494, P99 0,920 (arêtes à feu : P90 0,651). Chez les 13 dépassements,
ratio médian 1,13, P90 1,27.

## 4. Sensibilité (définition de capacité, voies, débit de saturation)

| Variante | part au-dessus |
|---|---|
| P95 au lieu de P99 / maximum observé | 0,41 % / 4,96 % |
| P99 des heures de pointe / moyenne de pointe | 0,78 % / 0,10 % |
| g/C = 1 (capacité sans feu) | 0 % |
| s = 2 000 (défaut idéal FHWA, `params.template.toml:9`) | 0,36 % |
| voies `default` + 1 (test, pas une valeur) | 0,36 % |
| **Couloir** : capacité du 1er feu aval même nom ≤ 500 m (choix de travail, `docs/params_proposal.toml [audit_h9]`) | **1,65 %** (`default` 7,1 %, `osm` 1,1 % ; secondary 3,5 %) |
| Station : goulot de sa chaîne d'arêtes | 1,86 % des stations |
| Séries dédoublonnées (§ 5) | 0,65 % (9/1 387) ; couloir 1,73 % |

Seuil inverse : il faudrait **s ≤ 889 véh/h/voie** (couloir : 1 126) pour que 10 % des arêtes dépassent.
Couloir : 1 623 arêtes atteignent un feu (dont 664 sur l'arête même), distance médiane 34 m.

## 5. Les 10 pires arêtes (P99 / capacité)

| edge | rue | station | classe | voies (source) | sens | g/C | cycle s | cap véh/h | P99 obs | moy. pointe | ratio | heures |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2363 | Rue Vercingétorix | 5736 | secondary | 1 (osm) | 1 | 0,420 | 50 | 756 | 1 109 | 817 | 1,47 | 798 |
| 18701 | Rue de la Convention | 5674 | secondary | 1 (osm) | 2 | 0,420 | 50 | 756 | 956 | 697 | 1,27 | 830 |
| 17491 | Avenue de Villiers | 4257 | secondary | 1 (default) | 1 | 0,420 | 50 | 756 | 932 | 812 | 1,23 | 257 |
| 11531 | Rue de la Convention | 5662 | secondary | 1 (default) | 2 | 0,458 | 50 | 825 | 956 | 697 | 1,16 | 830 |
| 12844 | Boulevard Saint-Germain | 327 | primary | 2 (default) | 1 | 0,429 | 56,7 | 1 546 | 1 772 | 1 530 | 1,15 | 1 471 |
| 3682 | Rue de Sèvres | 5593 | secondary | 1 (osm) | 2 | 0,560 | 50 | 1 008 | 1 134 | 847 | 1,13 | 1 475 |
| 11904 | Rue de Sèvres | 5589 | secondary | 1 (osm) | 2 | 0,560 | 50 | 1 008 | 1 134 | 847 | 1,13 | 1 475 |
| 10218 | Rue Vercingétorix | 1160 | secondary | 1 (default) | 1 | 0,560 | 50 | 1 008 | 1 110 | 814 | 1,10 | 785 |
| 9760 | Rue d'Amsterdam | 6055 | residential | 2 (osm) | 1 | 0,280 | 50 | 1 008 | 1 091 | 805 | 1,08 | 1 406 |
| 13393 | Avenue Ledru-Rollin | 5072 | secondary | 1 (osm) | 2 | 0,420 | 50 | 756 | 806 | 632 | 1,07 | 1 306 |

Toutes portent un feu ; 1 voie sauf St-Germain et Amsterdam ; cycle à la borne basse de 50 s sauf St-Germain. **Constat données** : les paires
Sèvres 5593/5589, Convention 5674/5662, Vercingétorix 5736/1160 ont des séries 2025 **identiques à 100 %** sur leurs
heures communes, chacune étant son propre `q_group` et `usable`. Diagnostic étendu (stations de calage, jours de
calage, heures q ≥ 50, ≥ 95 % d'heures identiques, ≥ 500 heures ; seuils non sourcés, `params_proposal.toml`) :
**366 stations de calage en 158 groupes de séries identiques, 208 stations redondantes**. Cela contredit la règle
« une série dupliquée = une seule mesure » (CLAUDE.md) et pèse sur tout GEH par station ; à instruire par le
data-engineer (pas corrigé ici).

## 6. Limites (ne pas conclure au-delà)

- Test **unilatéral** : il détecte une capacité trop basse aux capteurs, pas une capacité trop haute (l'observé est
  borné par la capacité réelle). Un ratio médian de 0,24 n'informe pas sur l'excès de capacité.
- Capacité **statique** d'écoulement seulement : remontées de file (stockage aval), conflits de mouvements et
  véhicules en fin de trajet (sortent sans crédit, `sim.rs:726-729`) hors formule.
- Comptages en véhicules (tous types vus par la boucle), capacité en véhicules sans équivalence UVP.
- g/C dépend entièrement d'y de conception non sourcés (Webster `reconstructed`) ; le chiffre principal changera
  avec les feux EVESA (J6).
- Arêtes du secteur non distinguées : la colonne `secteur` est vide sur tout le réseau compilé.
