# S6 : protocole gelé du GO v2, fichiers et commandes (v2)

29 déc. 2026, calibration-scientist, sur refus S6_validation_v1 (V6-B1 à B3, R1, R5, R6, R8). ADR-010 p.24-29. **Préparation seule : ni le run GO ni `calib_report` sur un run réel n'ont été lancés, aucune métrique GO lue. Critères inchangés.** Remplace la v1 (`S6_protocole_go_v2_v1.md`, conservée).

Version : la v1 et les fichiers de données sont au commit `57bcfdf6297794a48c51fcc77e034e00e0e59fce` (29 déc.). Cette v2 et les corrections de `calib_report` (V6-B1, V6-B2) ne sont **pas commitées** à la rédaction ; le commit qui les porte est à inscrire ici après validation, avant le run. Le run GO se fait avec `calib_report` de ce commit-là, pas de 57bcfdf.

## 1. Ce qui est gelé
- Seuils de PROGRAMME l. 47 (somme horaire < 10 %, GEH < 5 ≥ 55 %), 27 séries, jours de calage, 10 graines (1 à 10), fenêtre 6 h + 14 h, vidange 1 h.
- Plans `feux_secteur_refA_v3` (plancher piéton), bordure observée figée, affectation statique à l'équilibre BPR α = 0,15, β = 4 (signés, p.25).
- Demande principale : couches en composition centrale **SANS Rivoli** (p.26). Variante AVEC Rivoli publiée, pour information.
- **Un seul test de GO** (p.27). Repli en cas de NO-GO inchangé (ADR-010 p.14 et 17).
- **Contrôle par le code (V6-B1).** `calib_report --go-secteur` classe SENSIBILITÉ, sans verdict, tout run dont la provenance n'a pas : `trips_sha256` = `c52027fd7dab4ae7d79c2a8e71156e2225b395f5889cb6d02e700e484850bbec` (épingle en dur `GO_DEMANDE_SHA256`, comme `FEUX_GO_SHA256` ; `--demande` ne la lève pas) ; `static_assign.cfg` à α = 0,15 et β = 4 ; au moins 10 graines distinctes ; `drain_h` = 1. Ces contrôles s'ajoutent à ceux de S2E-B1 (paramètres, feux A, fenêtre, seuils, `--border-k`).
- **Aucune correction d'offre** (p.24). Le modèle ne peut pas reproduire la saturation observée. Formulation corrigée (V6-R1) : la comparaison des états échouera **sur les heures non fluides**. Sur l'exactitude seule, elle peut atteindre 2/3, car la référence « toujours fluide » fait 76,2 % (S5_offre_audit_v1 § 1).
- Réponse à la condition p.24 (V6-R2, à ratifier par PM). Citation précise, S5_offre_audit_v1 § 3 :
  - `lanes` dépasse l'OSM d'avant V1.2c sur 19 des 76 arêtes notées ;
  - la BD TOPO diffère d'OSM sur 31 des 75 arêtes appariées ;
  - voies de bus ou de stationnement : cause candidate, non prouvée.
- Population synthétique (p.29) : si les fichiers ne sont pas déposés, le test se fait sans 2.3, et le rapport le dit. S'ils le sont à temps, la demande change : nouvelle version de ce protocole et nouvelle épingle avant tout run.

## 1bis. Comparaison des états, à titre d'information (V6-B2, ADR-010 p.27)
Elle est déclarée à l'avance et **n'a aucun effet sur le verdict**. Elle est calculée après lui (`calib_report.etats_information`), sans rien lui transmettre. Elle sort dans la section « États du trafic, observé contre simulé : INFORMATION » du rapport et dans `metrics_*.json` (clé `go_etats_information`). Définition reprise de S5_offre_audit_v1 § 1 :
- **Séries** : les 27 séries mesurées du GO, réduites à celles qui publient une occupation, c'est-à-dire `k > 0` sur au moins une heure de pointe d'un jour de calage. Les heures-jours à `k` nul sont exclues. D'après S5, 3 séries n'ont pas d'occupation (550, 1554, 6207) ; la liste est recalculée et publiée.
- **Jours** : jours de calage seulement (ceux du GO, `splits_guard`). **Heures** : pointe 8, 9, 17, 18, 19 h.
- **Observé** : colonne `k` de `counts.parquet` (%, divisée par 100), lignes `usable`, moyenne par (série, heure, jour). Deux bases :
  - (a) heures-capteurs-jours ;
  - (b) moyenne des jours par (série, heure).
- **Simulé** : occupation d'arête du moteur (colonne `occupancy`, moyenne uniforme sur l'arête, pas une boucle virtuelle). Moyenne des graines, puis moyenne des arêtes notées de la série, par (série, heure).
- **Seuils** : CLAUDE.md (fluide < 15 %, pré-saturé 15-30 %, saturé 30-50 %, bloqué > 50 %), via `calib_report.etat`.
- **Publié**, pour l'observé (a), l'observé (b) et le simulé :
  - parts des 4 états et part non fluide ;
  - part non fluide par heure de pointe ;
  - occupation simulée maximale.
- **Publié** pour chacune des bases (a) et (b) contre le simulé :
  - matrice 4 × 4 ;
  - part bien classée, non fluides bien classés (effectif et part), kappa ;
  - **référence « toujours fluide »**, c'est-à-dire la part observée fluide.
- La cible de CLAUDE.md (≥ 2/3) est rappelée pour information : ce n'est pas un critère du GO (règle 19).

## 2. Fichiers (SHA-256 complets)
| Fichier | SHA-256 |
|---|---|
| `demand/provisional_couches_v2.parquet` (**principale**, sans Rivoli ; = `GO_DEMANDE_SHA256`) | `c52027fd7dab4ae7d79c2a8e71156e2225b395f5889cb6d02e700e484850bbec` |
| `data/processed/demand_provisional_couches_v2_stats.json` | `4eabf22b2a77f71893294017ce3854e15ace8c12608d6a16a5aff6a9bf61a58a` |
| `demand/provisional_couches_v1.parquet` (variante, avec Rivoli, inchangée) | `0d6be089299231e5c6eb279d772d694237f2e670d7f9989619c5ba18c7a0e037` |
| `data/processed/demand_provisional_couches_v1_stats.json` | `fcc7aa927172cf8fe4da2b22fe6aaf6f8e4d8820af83c15add0c7f98429f966f` |
| `data/processed/network_paris_v12c_v3.parquet` | `d09e763889e82f15e17561d7feae7508b6f0a34a4421507750a8af8c91bf1074` |
| `data/processed/network_nodes.parquet` | `45408912c054fe7012088c3d5dac558c8c39672a48b6336e85c006b497c39ded` |
| `data/processed/intersections_v12c.parquet` | `ad1467d2c48970aa7b3bfc0b1d6a4b4f14f97fac2ec995f1bf8b282edfcb0272` |
| `data/processed/params.json` | `4231960df745b5c2de345db231a76fd3e3f3947ee5ce7f13cdb066bda24b937b` |
| `data/processed/feux_secteur_refA_v3.parquet` (= `FEUX_GO_SHA256`) | `8c9689845b5fbd7e7098531a0569ccc3649ebb5e65e6579ecc1a5144411efc24` |
| `data/processed/secteur_magenta_simule_v1.parquet` | `aaf8fc4fb8a842e813511e7a3b8707d7073a60952fc87372cf50a191331f004b` |
| `data/processed/secteur_magenta_score_v1.parquet` | `5114b637fc3e713a91668e57526621b9edfe70417e78565e27f9f3b82badc7ae` |
| `data/processed/bordure_magenta_v3.parquet` (flux observés, **inchangés**) | `42c163dd65eab30d76a00b79bb7be3ce957a7966dec090bbfdd6744decd547ea` |
| `data/processed/sensor_edges_v4.parquet` | `bc005847f8949920a2e7991091dd31f6aa4087be95176a81049b8642f0b534a6` |
| `data/processed/doublons_k3_paires_v4.parquet` | `617358add179d2f7aaa97a14806a29b2ee7440067368e6ee45592ad9badc9609` |
| `engine/target/release/cli` (avec `--border-only`, source au commit 57bcfdf) | `9ed25b26186050c292c23bb2081badd8c2e253aed91bba72047735c9817f38a3` |

Bordure a priori de référence (`results/sim/S6_bordure_v2/`, hors dépôt), recalculées ici le 29 déc. :
| Fichier | SHA-256 |
|---|---|
| `bordure_s1.csv` | `debc33b9539fa7ae86219726dba3768478eb3a7deca04068d499e77dfe2f72e0` |
| `bordure_s2.csv` | `4071c4f517758e2744c4e7e70575bfb18a4749a7732dbc3b9ca776d35792417f` |
| `bordure_s3.csv` | `acb61c7d6dde9a11a0159ce40fbc1c3146ca6ba77d1ee314ea4136ccc35d3086` |
| `bordure_s4.csv` | `86131cd71ca66cbeff501ed30a8b15035d61db03003404d0ee3e31bca490c9b3` |
| `bordure_s5.csv` | `2abb2a5f7084c0e68b7ac6f632e1b382a7755fba138eb49ef80b97fdc37bbe02` |
| `bordure_s6.csv` | `c9514dde4f07a1e84d758484b338a534e4ab1cc4a971e617c2d6948623336db6` |
| `bordure_s7.csv` | `53de53c8de5dd6ee56ad12116a77825043720ce5432f559415e7db7e35cb1339` |
| `bordure_s8.csv` | `3a2d56f79e0c06822e693efacdafa9dca1dfe42fe66737f664407dd101b8581a` |
| `bordure_s9.csv` | `458652682221c7b3d1f0065390aa4acf36a7dbbbaad63f0701cf8e96597dcc7a` |
| `bordure_s10.csv` | `1e39549ec22569792daa282ad4155515d4d627996cd9557ef02c270fee018200` |
| `affectation_statique_flux.parquet` (flux d'équilibre) | `80d6328f89c08001490be72c28bef2c2da5cc70dbf9e05b08eb6beeb3ec28fe5` |
| `verif_demande_tenues.json` (V-R2 bordure) | `153599fb12b29a8759051b01f692a4d4794f08b8a87a4f434b0d617773ee3476` |

Demande principale : 1 383 314 trajets par jour (car 739 975, motorcycle 257 167, van 219 366, taxi 88 138, hgv 39 926, bus 38 742), facteur d'échelle 1,255, graine 20261118 (S6_protocole_go_v2_v1). Source des ratios : Ville de Paris, compositions de novembre 2022 (limite : rien après). Le moteur ne lit pas `classe`.

## 3. Preuves
Inchangées depuis la v1 (§ 3). Le validator a vérifié les 15 SHA, V-R2 et le témoin `--border-only` (S6_validation_v1).

## 4. Commandes du GO v2 (NON LANCÉES)
Run : commande identique à la v1 § 4 (`--trips demand/provisional_couches_v2.parquet`, `--static-assign --bpr-alpha 0.15 --bpr-beta 4 --bpr-source "BPR 1964, signes PM : ADR-010 p.25"`, `--start-h 6 --hours 14 --drain-h 1 --seeds 1,2,3,4,5,6,7,8,9,10`, sortie `results/sim/GO_v2/`). `--bpr-source` reste passé explicitement : le texte par défaut du moteur dit encore « NON signees » (V6-R3, à corriger par sim-engineer, sans effet sur le verdict).

## 4bis. Contrôle de reproduction de la bordure (V6-R5), AVANT V-R2 et `calib_report`
Depuis la racine, juste après le run :
```bash
cd results/sim/GO_v2 && sha256sum -c --strict <<'EOF'
debc33b9539fa7ae86219726dba3768478eb3a7deca04068d499e77dfe2f72e0  bordure_s1.csv
4071c4f517758e2744c4e7e70575bfb18a4749a7732dbc3b9ca776d35792417f  bordure_s2.csv
acb61c7d6dde9a11a0159ce40fbc1c3146ca6ba77d1ee314ea4136ccc35d3086  bordure_s3.csv
86131cd71ca66cbeff501ed30a8b15035d61db03003404d0ee3e31bca490c9b3  bordure_s4.csv
2abb2a5f7084c0e68b7ac6f632e1b382a7755fba138eb49ef80b97fdc37bbe02  bordure_s5.csv
c9514dde4f07a1e84d758484b338a534e4ab1cc4a971e617c2d6948623336db6  bordure_s6.csv
53de53c8de5dd6ee56ad12116a77825043720ce5432f559415e7db7e35cb1339  bordure_s7.csv
3a2d56f79e0c06822e693efacdafa9dca1dfe42fe66737f664407dd101b8581a  bordure_s8.csv
458652682221c7b3d1f0065390aa4acf36a7dbbbaad63f0701cf8e96597dcc7a  bordure_s9.csv
1e39549ec22569792daa282ad4155515d4d627996cd9557ef02c270fee018200  bordure_s10.csv
80d6328f89c08001490be72c28bef2c2da5cc70dbf9e05b08eb6beeb3ec28fe5  affectation_statique_flux.parquet
EOF
```
Le run écrit `bordure_s<graine>.csv` (`engine/cli/src/main.rs` l. 1015) et `affectation_statique_flux.parquet` (l. 811), avec les mêmes noms que `--border-only`.

**En cas d'écart (code ≠ 0, ou fichier absent) : ARRÊT.**
- Ni V-R2 ni `calib_report` ne sont lancés, et aucune métrique n'est lue.
- Le run est conservé et étiqueté non conforme dans `docs/EXPERIENCES.md`.
- L'écart est remonté au validator et à PM. Il est diagnostiqué par sim-engineer : déterminisme, binaire, entrées.
- Pas de relance avant ce diagnostic.

Le contrôle porte sur les flux a priori seulement. Les flux observés (`bordure_magenta_v3.parquet`) sont vérifiés par empreinte dans `calib_report` (`_cite_run`).

V-R2 et `calib_report` : commandes identiques à la v1 § 4, dans cet ordre, seulement si le contrôle ci-dessus passe.

## 5. Variante AVEC Rivoli (information, sans verdict)
Mêmes commandes qu'en v1 § 5, avec les mêmes substitutions. Le contrôle de bordure § 4bis ne s'applique pas à la variante : sa demande est différente, donc ses flux a priori le sont aussi. `calib_report --go-secteur` la classe désormais **SENSIBILITÉ** par le code (motif « demande autre que la v2 gelée »), et n'imprime plus de verdict GO / NO-GO. Seul le verdict de la demande principale vaut (p.27).

## 6. V-R2 sur la bordure, et 7 contre 6 stations (V6-R6)
`results/sim/S6_bordure_v2/verif_demande_tenues.json` : **CONFORME** (S6_protocole_go_v2_v1 § 6, SHA complet ci-dessus). Les deux nombres ne comptent pas la même chose (`tools/verif_demande_tenues.py`) :
- **7** (`stations_bordure`, l. 318) : stations de **bordure du split** parmi les 496 stations dont se sert la **construction de la demande**. C'est le volet demande de V-R2.
- **6** (`bordure.stations_bordure_transmises`, l. 202) : stations dont les comptages passent dans le **fichier de bordure**, une par entrée observée. `bordure_magenta_v3_stats.json` le confirme : `stations_bordure_utilisees` = 6 sur `stations_bordure_du_split` = 10, et 6 entrées observées.

Il n'y a donc pas de station perdue. Le split marque 10 stations de bordure : 7 servent à la demande, 6 aux entrées observées. **Non fait ici** : quelle station est dans le premier ensemble et pas dans le second. Le validator peut la lister à partir des deux ensembles.

## 7. Changements de code de cette version (à relire par le validator)
- `pipeline/pipeline/calib_report.py` :
  - `go_motifs_sensibilite` : motifs demande, affectation, graines, vidange (V6-B1), avec les épingles `GO_DEMANDE_SHA256`, `GO_BPR_ALPHA`, `GO_BPR_BETA`, `GO_GRAINES_MIN`, `GO_DRAIN_H` ;
  - `trips` et `static_assign` ajoutés à la provenance publiée, et protocole rappelé dans la ligne « Run » du verdict ;
  - `obs_occ_jours`, `etats_information`, `etats_information_md` (V6-B2), appelées dans `build` après `go_bloc`.
- `tests/test_go_secteur.py` :
  - fixture de provenance complétée (demande v2, BPR, 10 graines, vidange 1 h) ;
  - 9 cas ajoutés à `test_b1_hors_entrees_figees_sensibilite_sans_verdict`, un par motif et par variante ;
  - `test_v6b1_*` (épingles, variante Rivoli) et `test_v6b2_*` (définition des états sur fixture, indépendance du verdict, lecture de `k`).
- Aucune définition de critère touchée. Le moteur n'est pas touché.

**Ajout du 29 déc. (condition C1, S6_validation_v2) :** le code du § 0 est commité en `e2c44c7` ; le run et `calib_report` se font depuis ce commit. La mention « pas commitées » est caduque.

**Ajout du 29 déc. (PM, ADR-010 p.36-38), avant tout run. Information seulement : aucun critère, entrée ni commande du protocole ne change.**
- Occupation simulée à la position du capteur (`S8_declaration_v2.md`) : **hypothèse principale d = 40 m** de la ligne d'arrêt (sans source) ; 20 m, 80 m et milieu de l'arc Ville = sensibilités, sans verdict. Mesure calculée après le run, avec une option moteur hors du commit gelé.
- Partage du vert contre Webster : abandonné (circulaire).
- Si les fichiers de la population synthétique ne sont pas là au 1er janv., le run du 4 se fait **sans 2.3** et le rapport le dit.

**Second ajout du 29 déc. (PM, ADR-010 p.39), avant tout run. Il remplace la position principale de l'ajout précédent et de `S8_declaration_v2.md` ; rien d'autre ne change.**
- **Hypothèse principale : milieu de la rue** (L/2 de l'arc Ville). Sensibilités, sans verdict : 20, 40 et 80 m de la ligne d'arrêt.
- Source, notice « Données de trafic issues des capteurs permanents », Ville de Paris, 7 juin 2019, § 1.2, p. 1, citation exacte : « Les stations de débit sont moins nombreuses, et généralement implantées entre les principales intersections. En effet, le débit se conserve généralement sur une section entre deux grands carrefours. »
