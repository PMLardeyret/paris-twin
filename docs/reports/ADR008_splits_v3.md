# ADR-008 : proposition de splits, option a + R-047 — v3, 24 nov. 2026

calibration-scientist. Ce rapport remplace la proposition v2 (`ADR008_splits_v2.md`) ; la v1 et la v2 restent dans le dépôt. Aucun run de simulation. `data/splits.json` et `data/params.toml` n'ont pas été touchés : l'ancien SHA est inchangé. Aucun identifiant de station ni de pli tenu n'apparaît dans ce rapport. Sauf mention contraire, tout chiffre est « calculé ici ».

**Verdict : il ne reste que les 2 échecs attendus du vérificateur.** Ils viennent tous deux du fichier signé le 21 nov. : la même tenue hors secteur est à 188 m d'une station visible quand le milieu d'arête est la moyenne des sommets, et à 209 m quand c'est le point à mi-longueur. Cette proposition ne crée aucune fuite.

## 1. Fichier et commandes
| Objet | Valeur |
|---|---|
| Décisions | PM : ADR-008 option a ; R-047 (24 nov. 2026, transmises par le coordinateur) |
| Générateur | `uv run python ../tools/make_splits_adr008.py`, lancé depuis `pipeline/`. Deux exécutions donnent le même SHA. |
| Vérificateur indépendant | `uv run python ../tools/verif_splits_adr008.py --runs-passes`. Code de sortie 1, 2 échecs (§ 3). |
| Tests | `tests/test_make_splits_adr008.py` : 12 verts. Suite complète : 280 verts (`uv run pytest -c pyproject.toml ../tests`). |
| Ruff 0.17.3 (épinglé) | `uv run ruff check .. && uv run ruff format --check ..` : code de sortie 0 |
| SHA-256 de l'ancien fichier (`data/splits.json`, signé le 21 nov.) | `3d002526617ee3ad89352a0ddb734346bf0c98053866c80cdf39139c1a84af9f` |
| SHA-256 des propositions remplacées | v1 `23c37f92…`, v2 `c8530350…` |
| **SHA-256 de la proposition v3** (`data/splits_proposal_adr008.json`) | **`0f93cc6a2cddf444037484b755c05cc31e393601b14d2f37ebb648625d0cc8b4`** |

Changements par rapport à la v2 :
- **R-047 appliquée** (`appliquer_r047`). Parmi les 3 tenues de la règle A, les 2 qui étaient visibles dans le fichier signé reviennent au pli de calage du secteur. Elles ont été vues par N2 v2 : l'une a une jumelle K3 visible, l'autre est à 49 m d'une station visible. Comme elles sont dans la fenêtre, elles restent hors du contrôle large. Ce choix est consigné dans `DEC-log`.
- **Provenance mise à jour** :
  - nouveau bloc `r047` : 3 tenues selon la règle A, 2 rendues au calage, 1 tenue restante ;
  - étiquette `tenues_secteur` : « 1 tenue propre ; validation spatiale illustrative (205 heures-capteurs) ». Le chiffre de 205 heures-capteurs vient de PM ; il n'est pas recalculé ici.
- **Contrôle interne comparé à l'ancien fichier.** Il compte maintenant les paires de fuite absentes de l'ancien fichier : 0 paire à 200 m, 0 paire K3 `usable`. Le statut indique « seules restent les fuites héritées du fichier signé du 21 nov. ».
- **Vérificateur durci.** Une tenue du secteur liée à une station visible est désormais un échec, et non plus une simple information. Résultat : 0 tenue liée sur 1.

## 2. Comptes
| Effectif | v2 | **v3** |
|---|---|---|
| Secteur : fenêtre / bordure | 44 / 10 | 44 / 10 |
| Calage du secteur / tenues du secteur | 35 / 3 | **37 / 1** |
| Stations visibles (périmètre de calage de `splits_guard`) | 736 | **738** (701 avant) |
| Tenues notées | 128 | **126** (175 avant) |
| Hors score | 12 | 12 |
| Jours calage / validation / réserve | 62 / 21 / 20 | inchangés |

Passages entre l'ancien fichier et la v3 (876 stations) :
- tenue → tenue : 126 ;
- tenue → hors score : 12 ;
- tenue → visible : 37, toutes dans le secteur ;
- visible → visible : 701 ;
- **visible → tenue : 0.**

**Les 12 hors score n'ont pas changé.** Elles sont recalculées après R-047, et l'ensemble est identique à celui de la v2 (`option_a.identique_a_la_proposition_v2 = true`). Avec pour cibles les 47 stations visibles du secteur au lieu des 37 qui le sont devenues, on retrouve aussi 12. La raison : les 2 stations rendues au calage étaient déjà visibles dans le fichier signé. Leurs liens éventuels avec des tenues existaient donc déjà et ne sont pas créés par ADR-008.

## 3. Fuites entre tenues notées et stations visibles (vérificateur indépendant, rayon 200 m, hors score exclues)
| Contrôle | Ancien | v2 | **v3** |
|---|---|---|---|
| Base v1, paires à 200 m ou moins, mi-longueur / moyenne des sommets | 0 / 2 | 1 / 3 | **0 / 2** |
| Base v2, mêmes contrôles | 0 / 2 | 0 / 2 | **0 / 2** |
| Arêtes inverses ou partagées (deux bases) | 0 | 0 | 0 |
| Paires K3 dont la tenue est `usable` v2 | 0 | 1 | **0** |
| Paires K3, toutes (les tenues ne sont pas `usable` v2, donc non notées) | 21 | 15 | 14 |
| Tenues du secteur liées à une station visible | — | 2/3 | **0/1** |
| Tenues notées hors secteur liées à une station visible du secteur | — | 0 | **0** |
| Tenues notées hors secteur liées à une station visible, toutes règles | 13 | 13 | 13, déjà toutes liées dans l'ancien fichier |
| Contrôle 4 : stations tenues après, visibles avant | — | 2 | **0** |
| Runs passés : stations nouvellement tenues parmi celles ajustées par N2 v1 / N2 v2 | — | 0 / 2 | **0 / 0** |

Les 2 échecs restants sont « base v1, moyenne des sommets : 2 paires » et « base v2, moyenne des sommets : 2 paires ». Dans les deux bases, il s'agit de la même tenue hors secteur, à 188 m de stations visibles ; mesurée au point à mi-longueur, elle en est à 209 m. Ces paires figurent déjà dans le fichier signé du 21 nov., et aucune ne concerne le secteur. Le vérificateur ne les reclasse pas en « attendues » : ce reclassement relève d'une décision.

Les 13 tenues hors secteur liées à une station visible sont toutes héritées de l'ancien fichier. Le décompte suivant est calculé ici avec `verif_splits_adr008.liees`, un lien à la fois :
- 12 sont liées par K3 seulement, et aucune n'est `usable` en v2 ; leur série dupliquée n'entre donc dans aucune métrique ;
- 1 est liée par la géométrie seulement : c'est la station à 188 m ;
- aucune n'est liée des deux façons.

## 4. Portée
- **Validation spatiale du secteur.** Elle repose sur 1 tenue propre, jamais vue et sans lien direct avec une station visible ; elle est illustrative (étiquette de PM).
- **Stations hors score.** Les 12 hors score restent invisibles au calage. Tout futur module qui note les tenues doit exclure `stations.plis_hors_score`.

## 5. À contre-vérifier par `validator`
- Rejouer le générateur : le SHA `0f93cc6a…` doit sortir à l'identique, deux fois. Rejouer le vérificateur : il doit donner 2 échecs, tous deux hérités.
- Contrôler que les 2 stations rendues au calage par R-047 étaient visibles dans le fichier signé, et que la tenue restante n'y était pas visible. Cela correspond aux contrôles 4 et 5 à 0.
- Vérifier que l'ensemble des 12 hors score est identique à celui de la v2.
