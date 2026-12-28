# S4 : plancher piéton réglementaire (ADR-010 p.19) v1
28 déc. 2026, sim-engineer. **Aucun chiffre de GO** : aucun run lancé, aucune métrique de calage lue. Critères et protocole inchangés. Fichier de paramètres verrouillé intouché. Rien n'est commité.

## 1. Ce que dit le texte (lu ce jour)
Source : IISR 6e partie, version consolidée VC 2025-09-04, PDF téléchargé en accès direct (HTTP 200) depuis l'URL S5. Archivé dans `data/raw/reglementation/iisr_6epartie_vc_20250904.pdf` (SHA-256 `13db57dc…4678`) et inscrit dans `data/SOURCES.md`. Texte extrait par un script de la bibliothèque standard (pas d'outil PDF installé). Art. 110 C, p. 19-20 du PDF.

| Règle | Texte | Statut |
|---|---|---|
| Vert minimal piéton (R12) | « la durée minimale de vert est de six secondes » (C.1) | réglementaire |
| Vert minimal véhicule (R11) | six secondes (C.1) ; le fichier verrouillé porte 7 s, plus strict | réglementaire, inchangé |
| Jaune | 3 s, « règle générale en agglomération » (C.1) | confirme `yellow_s` |
| Dégagement piéton | rouge de dégagement tel qu'un piéton « engagé à la dernière seconde de vert » ait « dégagé la zone des conflits » ; 1 m/s « généralement admis », valeurs inférieures possibles (C.2) | méthode réglementaire, vitesse indicative |
| Rouge intégral véhicules | méthode seule (10 m/s), aucune durée | `all_red_s` = 2 s reste A VERIFIER |
| Attente maximale | 120 s (C.3) | respectée (cycle ≤ 90 s) |

**Non écrit dans l'IISR** : la formule du plancher. Dérivation faite ici. Le piéton qui traverse la rue X marche pendant la phase k, où X est au rouge. Son vert (≥ 6 s) puis son dégagement (L/1 m/s) doivent tenir avant le vert suivant de X, donc dans vert_k + intervert_k :
**vert_k ≥ 6 + L_k / 1 − (3 + 2) = L_k + 1 s**. On retrouve le « L + 1 » du tuteur.

## 2. Source de L (largeur de traversée par phase)
- **Donnée du dépôt** : BD TOPO V3, `largeur_de_chaussee` (`data/raw/bdtopo/troncon_de_route_75_2026-11-21.geojson`, SHA-256 `5e4e24bc…`). Elle est appariée aux arêtes par `bdtopo_cleabs` du réseau `network_paris_v12c_v3`.
- **Règle** : L_k = la plus grande largeur parmi les arêtes entrantes servies par les autres phases du nœud.
- **Non sourçable ici** :
  - la définition exacte de `largeur_de_chaussee` (stationnement, couloir bus), faute de documentation IGN dans le dépôt ;
  - les refuges ;
  - les traversées des branches de sortie ;
  - la zone de conflit réelle (distance d'engagement).
- Ce L est donc la largeur d'une seule chaussée, une hypothèse et non une mesure.
- Effectifs :
  - 139 phases ont un L (3 à 22 m, médiane 7 m) ;
  - 42 phases ne traversent rien : la seule autre phase du nœud ne sert aucune arête ;
  - **3 phases ont une largeur absente** (nœuds 3574, 5103, 11329). Elles n'ont pas de plancher : ce n'est pas inventé, c'est compté (S4P-1).

## 3. Application
- **Contrainte réutilisable** :
  - `pipeline/pipeline/plancher_pieton.py` : `charger_regle`, `plancher_vert_s`, `planchers_phases`, `largeurs_aretes`, `violations` ;
  - moteur : `twin_core::signals::{PedestrianRule, pedestrian_floor_s, pedestrian_violations}`, des fonctions pures, sans effet sur `sim.rs` ;
  - mêmes cas partagés (`engine/core/tests/data/plancher_pieton_cas.json`), testés par cargo et par pytest ;
  - l'optimiseur (4.1) appelle `violations` / `pedestrian_violations` sur chaque candidat : contrainte dure, pas de pénalité.
- **Constantes** : `[signals_reference.pieton_vert_s]` = 6,0 et `[signals_reference.pieton_degagement_mps]` = 1,0 dans `docs/params_proposal.toml`, désormais sourcées. Exception notée en tête du fichier : elles y sont lues, avec l'empreinte en provenance.
- **Plans** (`feux_reference`) : `verts_avec_pieton` applique dans l'ordre vert minimal, piéton et capacité.
  - Si les trois planchers sont incompatibles, la capacité est relâchée (`capacite_relachee`).
  - Si le plancher piéton seul ne tient pas, le nœud passe en `pieton_infaisable` et reste au vert minimal, signalé.
  - Une violation non signalée fait échouer la construction.

## 4. Plans v3 (référence C a priori v2, demande `e07fafc7`, capteurs v4)
- **92 nœuds conformes**. Aucun `pieton_infaisable`, aucun `capacite_relachee`. 0 phase sous plancher.
- Par rapport à v2 :
  - 43 nœuds et 86 phases changent (37 nœuds dans la fenêtre), de ±16 s au plus ;
  - le plancher est actif sur 43 phases ; ce sont les 43 phases du diagnostic de S2_feux_v1 ;
  - axe de l'onde : 5 phases sur 10 baissent, et le vert maximal passe de 73 s à 67 s ;
  - les décalages, la structure (nœud, phase, arête) et le cycle de 90 s sont identiques.
- Invariants du chargeur du moteur vérifiés sur le fichier (vert ≥ 7 s, cycle exact, décalage dans [0, C)). **Chargement par le moteur non exercé** : la CLI s'arrête après l'audit, avant de lire `--signal-plans`.
- **V-R2** (`--verif`) : **CONFORME**. Les lignes admises seules donnent les mêmes plans ; le brouillage hors admis ne change rien ; le témoin est sensible.

| Fichier | SHA-256 |
|---|---|
| `data/processed/feux_secteur_refA_v3.parquet` | `8c9689845b5fbd7e7098531a0569ccc3649ebb5e65e6579ecc1a5144411efc24` |
| `data/processed/feux_secteur_refA_v3_stats.json` | `4e024d36d7963219a4998f1c9fe64e7c723586101d812e6f161ee2aa77fde3c0` |
| `docs/reports/S2_feux_plans_v3.csv` | `b1b8fd94c5e8097605b197f9819d941d999204dd86ce1ec19acfb9ee1bd77868` |

- Reconstruction : `cd pipeline && uv run python -m pipeline.feux_reference --audit ../data/processed/signals_audit_v12c_refC_v1.csv --apriori ../results/sim/S2_feux_apriori_refC_v2/edges_hourly.parquet --verif`. Le Parquet est identique sur deux constructions.
- **`FEUX_GO_SHA256`** (`calib_report`) = `8c968984…`, avec l'historique en commentaire. La commande 2.8 prend `--signal-plans data/processed/feux_secteur_refA_v3.parquet`.

## 5. Tests
- `cargo test --locked --release` : 93 passés, 0 échec, 4 ignorés. Les tests t1 à t5 de `truth.rs` sont verts. Nouveau : `plancher_pieton_cas_partages`.
- `clippy -D warnings` et `fmt --check` : verts.
- Aucun changement de structure du moteur : pas de nouvelle mesure dans PERF.md.
- `pytest` : 403 passés, 2 ignorés. Nouveau : `tests/test_plancher_pieton.py`. Couverture : `plancher_pieton` 100 %, `feux_reference` 93 %.
- `ruff check` et `ruff format --check` : verts.

## 6. À relire (validator)
1. La dérivation (§ 1) et l'hypothèse « vert piéton concomitant, dégagement dans l'intervert ».
2. Le choix de L (une chaussée, branches d'entrée seules) : c'est une borne basse probable.
3. L'ordre de priorité règlement > capacité, et la lecture des constantes dans `params_proposal.toml`.
4. L'épingle changée avant signature (S4P-2).
