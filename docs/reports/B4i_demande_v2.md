# B4i : demande a priori v2 (sans doublons K3 ni jumelles des tenues), et preuve V-R2 (v2)

28 déc. 2026, data-engineer. Sprint GO, étapes a et b (B4i-V1 à V3, V-R2, ADR-010 p.15). Aucun chiffre de GO / NO-GO. Rien n'est commité ; à contre-vérifier par le validator. Tous les chiffres sont calculés ici.

## Ce qui change
- La demande lit `sensor_edges_v3` : une série par groupe K3, sur les arcs du représentant. Elle refuse des rôles K3 datés d'un autre split.
- `splits_guard.jumelles_tenues` : stations de calage dans la même composante K3 qu'une tenue notée. Utilisé par `demand_provisional` et `calib_report` (`sans_jumelles`).
- `calib_report` : libellé de la demande lu dans ses stats (stations, jours), « 869 stations » supprimé ; nombre de jumelles retirées publié.
- Stats de la demande : `trips_sha256`, `capteurs`, `capteurs_sha256`, `jumelles_tenues_exclues`.

## Les 14 stations de calage jumelles des 12 tenues notées
`iu_ac` : 742, 1338, 1450, 4228, 4810, 4923, 5120, 5934, 5936, 6622, 6636, 6638, 6639, 6997.

- Liens directs et composantes K3 donnent la même liste ; aucune n'est une station de bordure.
- 12 étaient encore dans la base dédupliquée de la demande ; les 2 autres sortaient déjà comme doublons.
- **Secteur : 0 des 14 est dans la fenêtre. Il reste à 29 séries** (règle « au moins une arête » ; 2 arêtes hors secteur, inchangé).

## Avant / après

| | `provisional_v2` (B4i v1) | `provisional` (nouvelle) |
|---|---|---|
| Stations du facteur et du profil | 732 | 501 (-219 doublons, -12 jumelles) |
| Jours de calage | 62 | 62 |
| Facteur d'échelle | 2,438 | 2,356 (-3,4 %) |
| Trajets sur la journée | 1 437 613 | 1 388 980 |
| Trajets de 8-9 h | 82 471 | 79 551 |
| Trajets touchant une porte | 1 244 590 | 1 202 494 |
| Base avant facteur | 589 707 | 589 707 |
| r stations | 0,21 | 0,23 |
| Médiane observé / simulé | 1,72 | 1,70 |
| Trajets non routables | 0 | 0 |

Le validator annonçait 2,333 avec un membre par groupe, avant retrait des jumelles. L'écart avec 2,356 vient du retrait des 12 jumelles (+1,0 %), pas du choix du membre gardé (B4i_validation_v2, W1).

## Preuve V-R2 : `tools/verif_demande_tenues.py`

```
cd pipeline && uv run python ../tools/verif_demande_tenues.py --out ../data/processed/verif_demande_tenues_v1.json
```

Verdict **CONFORME** (code de sortie 0 ; 1 en cas d'échec). La sortie ne cite aucun identifiant tenu.

| Contrôle | Résultat |
|---|---|
| Paires K3 stockées = paires recalculées depuis les comptages | 1 837 = 1 837 |
| Reconstruction = Parquet livré = `trips_sha256` | identique |
| Stations transmises / jours | 507 (501 avec 24 h de données) / 62 |
| Tenues, hors score, jumelles des tenues, doublons K3, jours hors calage | 0 / 0 / 0 / 0 / 0 |
| q falsifié sur toutes les autres lignes (39 112 743) | demande identique |
| Témoin : q falsifié sur les lignes utilisées | demande différente |
| Stations de bordure dans la demande | 7 |

Portée : la sélection des représentants et des jumelles repose sur l'égalité des séries sur les jours de calage, stations tenues comprises ; cette métadonnée d'exclusion n'est pas brouillée.

## Empreintes SHA-256

| Fichier | SHA-256 |
|---|---|
| `demand/provisional_v2.parquet` (copie de l'ancien) | `f4981db6d9ea371c7b6d050e01ffe9756303661dd18b9c083c86a537bbf43a33` |
| `data/processed/demand_provisional_v2_stats.json` | `4dc44fff603b5c43c023a47e69c417d035d923f2ae7a055c4b5ce070c1033c0c` |
| `demand/provisional.parquet` | `c1755d4060e703d297b5a62d2088e01d1edb3d648f9fb713d953d3c692d5bf96` |
| `data/processed/demand_provisional_stats.json` | `9db3de0b6dcba9a48188806f0681fd3746067deb065f891fbb9d8ad2339c3548` |
| `data/processed/verif_demande_tenues_v1.json` (empreintes de toutes les entrées) | `76e34b014ac16360733a43c5b773580651534f5b8231ca8f247a42bfca5a4c57` |

## Vérifications
pytest : 307 passés, 2 ignorés. `ruff check` et `ruff format --check` verts. Aucun code Rust touché : `cargo test` non relancé. Demande : 14 s, 798 Mo ; vérification : 61 s, 9,3 Go.

## Restes
- 7 stations de la demande sont jumelles d'une station **hors score** seulement (non notée) : gardées, ADR-010 p.15 ne vise que les 12 notées.
- Demandes dérivées (`provisional_portes_capteurs_v1`, `provisional_v1.7*`) non régénérées (B4i-R5) ; `portes_controle`, `web_export` et les `tools/` restent sur d'anciennes bases.
- Les runs moteur antérieurs ont utilisé l'ancienne demande : `calib_report` les refuse.
- La métadonnée Parquet et la colonne `source` disent encore « V1.6 » (B4i-R2) ; seule l'empreinte distingue les versions.
