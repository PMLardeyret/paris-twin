# S4 : 27 séries notées (ADR-010 p.16 ; GO_validation_v1, V-B1 et V-B2) v1
28 déc. 2026, calibration-scientist. **Aucun chiffre de GO** : `calib_report` n'a été lancé sur aucun run. Critères, seuils et définitions du verdict inchangés. Tous les chiffres sont calculés ici sauf mention contraire.

## Règles (dérivées et testées, pas de liste)
- **V-B1, règle K3_court** (`pipeline/doublons.py`). Seuils de K3 inchangés : q ≥ 50 véh/h, part d'heures égales ≥ 0,95. Elle s'applique quand les heures communes sont entre `h_court` et 500.
  - `h_court` est dérivé : c'est le plus petit n tel que (nombre de paires testées) × P(Bin(n, p_null) ≥ ⌈0,95 n⌉) < 0,01.
  - p_null = quantile 99,9 % de la part d'égalité des paires non doublons K3 (≥ 500 h communes), soit 0,0141. Paires testées : 789 911. On obtient `h_court` = 5.
  - Les paires K3 (1 837) sont identiques à v3.
- **V-B2, séries mesurées** (`go_secteur.series_mesurees`, `calib_report.go_series`). Une série appariée sans aucune ligne `usable` aux heures de pointe des jours de calage sort du score. Le garde-fou compte les séries mesurées, `SERIES_ATTENDUES` = 27.

## Séries identiques sous le seuil K3 (demandé : les rapporter)
- 255 paires K3_court en tout. **Toutes ont une part égale à 1,0**. La plus courte a 16 h communes. Aucune paire courte n'a une part entre 0,2 et 0,95. Le résultat est donc le même pour tout `h_court` de 1 à 16.
- 93 de ces paires touchent une station de calage. **11 stations de calage** perdent leur série. Pour chacune : partenaire, heures communes, et heures de calage de la station puis du partenaire.

  | Station | Partenaire | Heures communes | Heures de calage |
  |---|---|---|---|
  | 1308 | 1306 | 141 | 144 / 144 (secteur) |
  | 255 | 253 | 285 | 285 / 285 |
  | 295 | 286 | 35 | 40 / 35 |
  | 376 | 375 | 16 | 1 018 / 16 |
  | 403 | 401 | 36 | 1 458 / 1 443 |
  | 1699 | 979 | 488 | 596 / 596 |
  | 4402 | 4401 | 450 | 478 / 461 |
  | 5036 | 812 | 202 | 246 / 210 |
  | 5211 | 4257 | 246 | 257 / 257 |
  | 5567 | 5565 | 465 | 485 / 1 189 |
  | 6523 | 1518 | 70 | 72 / 72 |

- Sur toutes les heures où les deux stations mesurent, les valeurs sont égales.
- 1378 (hors score) perd aussi sa série : c'est une copie de 401. Aucune nouvelle jumelle de tenue : on reste à 12 exclues. Aucune station de bordure n'est touchée.
- Stations permanentes `usable` : 637 → 625.

## Effets (avant → après)
- **Secteur (garde-fou relancé sur les capteurs, sans run)** :
  - v3 : 29 séries appariées, 28 mesurées ;
  - v4 : 28 séries appariées, **27 mesurées** ; 1308 sort, 1306 reste, 6743 est sans donnée.
  - Le garde-fou refuse 28 et 29.
- **Demande** (`demand/provisional.parquet`) :
  - empreinte : `c1755d40…` → `e07fafc7…` ; l'ancienne est copiée en `demand/provisional_v3.parquet`, même empreinte, et ses stats en `demand_provisional_v3_stats.json` ;
  - stations du profil et du facteur : 501 → 490 ;
  - facteur d'échelle : 2,3558 → 2,3428 ;
  - trajets par jour : 1 388 980 → 1 381 340 ;
  - corrélation par station : 0,233 → 0,230.
- **Bordure** : `bordure_magenta_v3.parquet` est identique octet pour octet à v2 (`42c163dd…`). Seules ses stats changent (capteurs v4, demande). La géométrie (`secteur_magenta_*_v1`) est inchangée et vérifiée.
- **Plans** (`feux_secteur_refA_v2.parquet`, `03cf5a6a…`). 1308 portait le débit observé du nœud 619, phase 0, arête 104.
  - Effet propre, calculé avec l'ancien run a priori : seul le nœud 619 change. Sur l'arête 104, y passe de 0,129 (observé) à 0,004 (a priori). Le vert passe de 45 s à 7 s, et celui de l'autre phase de 35 s à 73 s.
  - Le run a priori de référence C a été rejoué avec la nouvelle demande (`results/sim/S2_feux_apriori_refC_v2`, graines 101-102, 5,7 s). Il déplace en plus 62 phases d'autres nœuds : médiane 1,5 s, maximum 15,9 s, décalages ≤ 1,2 s.
  - Sources de y : observé 33 → 32. La preuve `--verif` est conforme.
  - Le plancher piéton (ADR-010 p.19) n'est pas appliqué : c'est une autre tâche.

## Preuves V-R2 (`data/processed/verif_demande_tenues_s4_v1.json`) : CONFORME
- Contrôles 1 à 5 : paires K3 + K3_court recalculées égales aux paires stockées (2 092) ; reconstruction octet pour octet ; 496 stations et 62 jours transmis, ni tenue, ni hors score, ni jumelle ; brouillage sans effet ; témoin sensible.
- Mêmes contrôles sur la bordure, 7 stations.
- La provenance du run a priori v2 cite la demande, la bordure et le secteur vérifiés.

## Tests et qualité
- `pytest` : 396 passés, 2 ignorés, 1 échec intermittent (S4-2). Le même test passe à chaque exécution isolée.
- Nouveau `tests/test_k3_court.py`. `test_go_secteur.py` couvre les séries sans donnée.
- Couverture : `go_secteur` 98 % ; `doublons` 63 % (son `main`, inchangé, n'est pas testé).
- `ruff check` et `ruff format --check` : verts.

## Réserves (une ligne chacune dans RESERVES.md)
- **S4-1** : 376 (1 018 h) sort au profit de 375 (16 h), car le représentant est inchangé (DEC-log).
- **S4-2** : test de déterminisme de la demande intermittent.
- **S4-3** : l'épingle `FEUX_GO_SHA256` pointe encore sur les plans v1. Un run avec les plans v2 serait étiqueté SENSIBILITÉ tant qu'elle n'est pas changée.

## Commande 2.8 mise à jour (non lancée)
C'est celle de `S2_feux_v1.md`, avec `--signal-plans data/processed/feux_secteur_refA_v2.parquet` et `--border-flows data/processed/bordure_magenta_v3.parquet`. Elle suppose S4-3 levée.
