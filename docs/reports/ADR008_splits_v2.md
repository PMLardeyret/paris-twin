# ADR-008 : proposition de splits, option a — v2, 24 nov. 2026

calibration-scientist. Remplace la proposition v1 (`ADR008_splits_v1.md`, conservé). Aucun run de simulation. `data/splits.json` et `data/params.toml` non touchés : l'ancien SHA est inchangé. Ce rapport ne donne aucun identifiant de station ni de pli tenu. Tout chiffre est « calculé ici », sauf mention contraire.

**Verdict : proposition prête pour la signature de PM, avec deux réserves annoncées (§ 4).**
- Les 12 fuites créées hors secteur par ADR-008 sont retirées du score : il reste 0 tenue notée hors secteur liée au visible du secteur.
- Les fuites restantes ont deux origines :
  - les 2 tenues du secteur déjà vues, gardées par décision de PM ;
  - 1 voisinage préexistant de l'ancien fichier.
- Le vérificateur sort donc toujours en code 1, avec 6 échecs, tous attribués au § 3.

## 1. Fichier et commandes
| Objet | Valeur |
|---|---|
| Décision | PM, ADR-008 option a (24 nov. 2026), transmise par le coordinateur |
| Générateur | `uv run python ../tools/make_splits_adr008.py`, depuis `pipeline/`. Déterministe : deux exécutions donnent le même SHA. |
| Vérificateur indépendant | `uv run python ../tools/verif_splits_adr008.py --runs-passes`. Il n'importe rien du générateur. Code de sortie 1 : 6 échecs (§ 3). |
| Tests | `tests/test_make_splits_adr008.py` : 10 verts. Suite complète : 278 verts (`uv run pytest -c pyproject.toml ../tests`). |
| Ruff 0.17.3 épinglé | `uv run ruff check .. && uv run ruff format --check ..` : code de sortie 0 |
| Ancien SHA-256 (`data/splits.json`) | `3d002526617ee3ad89352a0ddb734346bf0c98053866c80cdf39139c1a84af9f` |
| SHA-256 de la proposition v1 (remplacée) | `23c37f9296c218bc7370549496da3aa967cf82197cc159bfcc735c9497a1c99f` |
| **SHA-256 de la proposition v2** (`data/splits_proposal_adr008.json`) | **`c8530350ed4481a059ac6d71e0d51e4352d26c4418265a4a478639057fbe1231`** |
| Entrées | Base v2 : `sensor_edges_v2`, `network_paris_v12c_v3`. Base v1 (nouvelle pour l'option a) : `sensor_edges`, `network_paris`. Paires K3 : `doublons_k3_paires`. Les SHA sont dans `provenance_adr008.entrees_sha256`. |

**Schéma** : celui de la v1, avec en plus :
- **un pli « hors score »**. Il est inscrit dans `plis_tenus_a_l_ecart`, donc `splits_guard` le garde invisible au calage. Il est aussi inscrit dans un champ nouveau, `stations.plis_hors_score`, qui signifie : jamais noté ;
- **les compteurs** `n_stations_hors_score` (12) et `n_stations_tenues_a_l_ecart` (140, pli hors score compris : 128 tenues notées) ;
- **dans `provenance_adr008`** :
  - `option_a` : règle et effectifs ;
  - `tenues_secteur` : l'étiquette demandée par PM, « 2 vues par un diagnostic abandonné (N2 v2), aucune par le calage final ». La même étiquette figure dans la description du pli tenu du secteur (`plis_secteur`).

Les jours sont recopiés tels quels. `splits_guard.calage_scope` lit le fichier sans erreur ; `splits_guard` n'est pas modifié.

**Conséquence pour le code à venir** : tout module qui notera les stations tenues (validation spatiale, étape 7) doit exclure les plis listés dans `stations.plis_hors_score`. Aucun module de score des tenues n'existe aujourd'hui dans `pipeline/` : la recherche de `plis_tenus_a_l_ecart` ne renvoie que `splits_guard`, qui ne fait que restreindre le calage.

## 2. Règle de l'option a et comptes
Sont retirées du score les **anciennes tenues hors secteur** liées **directement** à une station du secteur **devenue visible**, c'est-à-dire une station de calage ou de bordure qui était tenue dans l'ancien fichier. Les chaînes ne sont pas suivies.

Un lien est l'un des cas suivants :
- milieux d'arête à 200 m au plus, sur les bases v1 et v2, le milieu étant pris à mi-longueur ou à la moyenne des sommets ;
- même arête ;
- arête inverse ;
- paire K3, toutes paires comprises.

| Effectif | Valeur |
|---|---|
| Secteur (règle A, identique à la v1) : fenêtre / bordure / calage / tenues | 44 / 10 / 35 / 3 (48 hors contrôle large) |
| Stations du secteur devenues visibles (cibles du lien) | 37 |
| **Anciennes tenues hors secteur retirées du score** (premier anneau) | **12** (vérifiées 12/12 par le vérificateur) |
| Même calcul avec pour cibles tout le visible du secteur (45) | 12, le même ensemble |
| Par fermeture (chaînes), non appliquée | 32 (v1, § 3) |
| Stations visibles (calage, `splits_guard`) | 701 → 736 |
| Tenues notées | 175 → **128** (125 hors secteur + 3 du secteur) |
| Hors score | 0 → 12 |
| Jours calage / validation / réserve | 62 / 21 / 20 (inchangés) |

Passages entre états (876 stations) :
- tenue → tenue : 126 ;
- tenue → **hors score** : 12 ;
- tenue → visible : 37, toutes dans le secteur ;
- visible → visible : 699 ;
- visible → tenue : 2, toutes dans le secteur.

Aucun changement entre tenu et visible hors secteur (vérifié). Les plis anciens gardent leur contenu, moins les 48 stations du secteur et les 12 stations hors score (vérifié).

**Erratum v1, § 2.** La ligne « Distance des groupes aux arêtes de bordure (m) : 0, 0, 52, 55, 289, 456, 532 » donnait en fait les distances aux arêtes des seules **stations d'entrée** (définition de la fiche). Le code mesure aux arêtes de toute la bordure : 0, 0, 0, 55, 271, 289, 528. Les deux définitions classent les mêmes 3 groupes à plus de 200 m (JSON identique, constat v1 inchangé). Les rôles ne changent pas.

## 3. Fuites tenue notée / visible (vérificateur indépendant, rayon 200 m, stations hors score exclues des deux côtés)
| Contrôle | Ancien | v1 | **v2** | Origine des paires v2 |
|---|---|---|---|---|
| Base v1, paires à 200 m au plus, mi-longueur | 0 | 27 | **1** | 1 : tenue du secteur, 49 m |
| Base v1, paires à 200 m au plus, moyenne des sommets | 2 | 29 | **3** | 1 : tenue du secteur ; 2 : préexistantes (1 tenue hors secteur, 188 m) |
| Base v1, arêtes inverses / partagées | 0 / 0 | 4 / 0 | **0 / 0** | — |
| Base v2, paires à 200 m au plus, mi-longueur / moyenne des sommets | 0 / 2 | 11 / 13 | **0 / 2** | 2 : les mêmes paires préexistantes |
| Base v2, arêtes inverses / partagées | 0 / 0 | — | **0 / 0** | — |
| Paires K3, toutes | 21 | 24 | 15 | les 14 hors secteur portent sur des tenues non `usable` en v2 (`k3_exclu`), donc non notées |
| Paires K3 dont la tenue est `usable` v2 (donc notée) | 0 | 3 | **1** | 1 : tenue du secteur |
| Tenues notées hors secteur liées au visible **du secteur** (toutes règles, deux bases) | — | 12 | **0** | objectif de l'option a atteint |
| Tenues notées hors secteur liées à une visible (toutes règles) | 13 | — | 13 | les 13 étaient déjà liées dans l'ancien fichier ; aucune n'est nouvelle |
| Tenues du secteur liées à une visible | — | 2/3 | 2/3 | liées à des visibles **hors** secteur, aucune au visible du secteur ; ce sont les 2 anciennes visibles |

Les 12 stations hors score restent liées au secteur visible, ce qui est sans effet : elles ne sont ni visibles ni notées.

Les 6 échecs du vérificateur se répartissent ainsi :

| Échec | Nature |
|---|---|
| Base v1, mi-longueur : 1 paire | Attendu : décision de PM de garder les 3 tenues du secteur |
| Base v1, moyenne des sommets : 3 paires | 1 attendue (même décision), 2 préexistantes dans l'ancien fichier |
| Base v2, moyenne des sommets : 2 paires | Préexistantes dans l'ancien fichier |
| K3 `usable` v2 : 1 paire | Attendu (même décision) |
| Contrôle 4 : « tenues après, visibles avant » = 2 | Attendu : ce sont les 2 tenues du secteur déjà vues |
| N2 v2 : 2 des 296 stations ajustées sont nouvellement tenues | Attendu : mêmes 2 stations |

Le vérificateur ne passe pas « attendu » en « OK » : un tel classement relève d'une décision, pas d'un contrôle. Le code de sortie reste donc 1.

## 4. Réserves annoncées pour la signature
1. **Test spatial du secteur.**
   - 1 tenue du secteur sur 3 n'a jamais été vue et n'a aucun lien avec une station visible.
   - Les 2 autres :
     - ont été vues par N2 v2, diagnostic abandonné, et n'ont servi à aucun calage final (N2 v1 : 0 ; runs B : aucun résultat, v1 § 4) ;
     - ont chacune un lien avec une station visible **hors** secteur : 1 paire à 49 m en base v1, 1 paire K3.
   - ADR-008, décision 4 : à annoncer dans le mémoire comme test spatial **non indépendant** pour ces 2 stations, sauf autre décision de PM.
2. **Voisinage préexistant.** 1 tenue hors secteur est à 188 m d'une visible (moyenne des sommets, sur les deux bases ; 209 m à mi-longueur). Ce voisinage existe déjà dans le fichier signé et n'est pas créé par ADR-008. Il est hors du périmètre de cette tâche et signalé pour décision.

## 5. À contre-vérifier par `validator`
- Rejouer le générateur et vérifier le SHA `c8530350…`. Rejouer le vérificateur et vérifier les 6 échecs, avec l'attribution du § 3.
- Vérifier que les stations hors score sont toutes d'anciennes tenues hors secteur, invisibles au calage (`splits_guard.calage_scope`) et liées 12/12 à une devenue visible.
- Confirmer qu'aucun module de score n'ignore `plis_hors_score`. Aujourd'hui, aucun ne lit les tenues.
- Vérifier que le générateur et le vérificateur calculent le lien chacun par leur propre code. Seule la définition est commune : 200 m, 2 bases, 2 milieux, arête, inverse, K3.
