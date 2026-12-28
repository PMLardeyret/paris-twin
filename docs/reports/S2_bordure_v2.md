# S2 : secteur Magenta à frontière figée, flux de bordure observés (v2)

28 déc. 2026, sim-engineer. Cette version répond au refus du validator (`docs/reports/S2_validation_v1.md`, bloquants B1 et B2, réserve R12). Elle applique la règle de PM consignée au DEC-log (dernière ligne, commitée en 4cf6cc3). Les seules modifications par rapport à la v1 sont listées ci-dessous ; la v1 reste intouchée (`S2_bordure_v1.md`). **Aucun chiffre du GO / NO-GO ici.** Rien n'est commité.

## Corrections
- **B1, règle principale.**
  - Une entrée observée prend le flux observé M, borné par la seule capacité physique de l'arête : cible = min(M, Q).
  - Q = `EdgeConsts::cap_vps` × 3 600, c'est-à-dire débit de saturation × voies × facteur de capacité, constantes de `data/params.toml`. Le feu aval agit ensuite dans la simulation.
  - La borne k n'est plus qu'une sensibilité. Elle passe par l'option `--border-k <k>`, absente par défaut. Le run est alors étiqueté dans la provenance (`border_k`, et `border_rule` « SENSIBILITE »).
  - Valeur de sensibilité documentée : `borne_k_sensibilite` = 2,3558, `scale_factor` de la demande (stats de bordure et `docs/params_proposal.toml`).
  - Le Parquet de bordure n'a plus de colonne `borne_k`.
  - Codes de la colonne `borne` du bilan : 0 = non bornée, 1 = capacité atteinte, 2 / −2 = bornes haute / basse de la sensibilité.
- **B2, ADR-002.** Une série n'est posée que sur les arcs de son représentant. Si aucun de ces arcs n'est une entrée, l'entrée reste a priori. C'est le cas de **Voltaire 9337** (série 1344, représentant sur 22325 / 20403) : elle devient a priori. On passe à 6 entrées observées et 32 a priori.
- **R12.** Commentaire de `stream_seed` corrigé : le mélange n'est pas injectif. Le code est inchangé.
- Le reste est inchangé : rôles topologiques (38 / 38), règle de sortie, `LOOKBACK_S`, tirages, `Sim::with_exit_signal` (logique identique à la v1).

## Fichiers et empreintes (SHA-256)
| Fichier | SHA-256 |
|---|---|
| `docs/reports/S2_secteur_aretes_v2.csv` (versionné ; v1 conservé) | `35952c340d48cce9cc92b08686d6db0f432b970a367792a9e36bd68483657840` |
| `data/processed/secteur_magenta_simule_v1.parquet` (inchangé, 580) | `aaf8fc4fb8a842e813511e7a3b8707d7073a60952fc87372cf50a191331f004b` |
| `data/processed/secteur_magenta_score_v1.parquet` (inchangé, 530) | `5114b637fc3e713a91668e57526621b9edfe70417e78565e27f9f3b82badc7ae` |
| `data/processed/bordure_magenta_v2.parquet` (`--border-flows`) | `42c163dd65eab30d76a00b79bb7be3ce957a7966dec090bbfdd6744decd547ea` |
| `data/processed/bordure_magenta_v2_stats.json` | `4e52ff2d76c4f1aff38dd5a05c752169e44cf28dea4d02ec62007af0e969a4a6` |
| `data/processed/verif_demande_tenues_s2_v2.json` | `4ea18717b3e65a9430c3eb839cd884afa2e5128fc1a7ef295343528eaa05f0ab` |
| `demand/provisional.parquet` (inchangé) | `c1755d4060e703d297b5a62d2088e01d1edb3d648f9fb713d953d3c692d5bf96` |

Les fichiers v1 (`bordure_magenta_v1*`, `S2_secteur_aretes_v1.csv`) sont conservés et ne servent plus. Reconstruction : `cd pipeline && uv run python -m pipeline.bordure --force`. Les deux Parquet du secteur, inchangés, sont réécrits à l'identique.

## Preuve V-R2 (run v2, 2 graines)
Commande : `verif_demande_tenues.py --bordure --run-provenance <run>/provenance_demande.json`. Résultat : **CONFORME**, code 0.
- Demande : contrôles inchangés.
- Bordure :
  - les 4 fichiers reconstruits sont identiques aux fichiers livrés ;
  - 6 stations transmises, toutes de bordure : 0 de calage, 0 tenue, 0 hors score ; 62 jours de calage ;
  - le brouillage de 39 722 692 lignes laisse les fichiers identiques ;
  - le témoin est sensible : falsifier les lignes utilisées change le Parquet de bordure.
- Run : statut `termine`. La provenance cite bien la demande `c1755d40`, la bordure `42c163dd` et les arêtes `aaf8fc4f`, avec `border_k` = null et la règle « S2 v2 ».

## Essai (6-20 h, vidange 1 h, graines 1-2, 20 fils)
- 75 397 trajets par graine, tous arrivés. 0 coincé, 0 anneau. Edie aux heures de pointe : 23,5 km/h.
- 5,3 s de mur, **0,19 s par heure simulée**. Parquet `ebf6a1e4…31d8` identique à 1 fil et à 20 fils ; bilans identiques.
- Bordure (graine 1) :
  - observé : Σ M = 24 526 sur 84 entrée-heures, cible = M partout, **0 entrée-heure bornée par la capacité** ;
  - 24 302 injectés, dont 12 073 réutilisations de tronçons a priori ; déficit 0 ;
  - a priori : 35 126 ; Σ P des entrées observées : 14 926.
- Sensibilité `--border-k 2.3558` (graine 1) : 31 entrée-heures bornées (30 en haut, 1 en bas), dont 10 aux heures de pointe. Cible 18 270, soit −25,5 % de M. 69 141 trajets, tous arrivés. Parquet `1048da9b…f70f`.

## Tests
- `cargo test --locked` : 85 passés, 0 échec ; clippy `-D warnings` et `cargo fmt --check` verts.
- Les 5 tests de vérité (`truth.rs`) restent verts : conservation, Webster, diagramme fondamental, déterminisme, pas de blocage.
- Tests S2 mis à jour pour la v2 :
  - conservation à chaque pas, sous la règle principale et sous la sensibilité k = 2 ;
  - borne de capacité sollicitée ;
  - déterminisme bit à bit, y compris à 1 fil ;
  - débit de sortie ≤ capacité ;
  - contraintes CLI de `--border-k` ;
  - B2 : une série portée par l'arc d'un doublon reste a priori.
- `pytest` : 312 passés, 2 ignorés ; `ruff check` et `ruff format --check` verts.

## Commande pour 2.8 (depuis la racine du dépôt)
```
mkdir -p results/sim/S2_go
engine/target/release/cli --network data/processed/network_paris_v12c_v3.parquet \
  --nodes data/processed/network_nodes.parquet --intersections data/processed/intersections_v12c.parquet \
  --params data/processed/params.json --trips demand/provisional.parquet \
  --sector-edges data/processed/secteur_magenta_simule_v1.parquet \
  --border-flows data/processed/bordure_magenta_v2.parquet \
  --start-h 6 --hours 14 --drain-h 1 --seeds 1,2,3,4,5,6,7,8,9,10 \
  --summary results/sim/S2_go/summary.json --out results/sim/S2_go/edges_hourly.parquet
cd pipeline && uv run python ../tools/verif_demande_tenues.py --bordure \
  --run-provenance ../results/sim/S2_go/provenance_demande.json --out ../data/processed/verif_demande_tenues_s2_go.json
```
- Sensibilité publiée à côté : même commande avec `--border-k 2.355788228732416` et un autre dossier de sortie.
- Score : `calib_report --secteur-aretes ../data/processed/secteur_magenta_score_v1.parquet --secteur-stations au_moins_une --network ../data/processed/network_paris_v12c_v3.parquet`.

## Reste à faire (hors de cette étape)
- Réserves R1 à R11, R13 et R14 du validator : inchangées. Elles ne relèvent pas de cette correction.
- Avec la v2, R1 (prédécesseur intérieur des entrées observées) porte sur 6 entrées et non plus 7.
- R5 (fourche de Magenta) reste ouverte.
- Pas de remontée de file venue de l'extérieur, pas de `--assign` en S2, feux reconstruits (2.1), entrées sans capteur a priori (2.3).
