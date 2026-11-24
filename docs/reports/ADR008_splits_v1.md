# ADR-008 : proposition de splits (règle A) — v1, 24 nov. 2026

calibration-scientist. Aucun run de simulation. `data/splits.json` et `data/params.toml` non touchés (SHA de l'ancien fichier inchangé). Aucun identifiant de station ni de pli tenu dans ce rapport. Tout est « calculé ici » sauf mention.

**Verdict : la proposition suit la règle A à la lettre, mais elle n'est PAS signable en l'état.** Elle crée des fuites entre stations tenues et visibles (§ 3), et 2 des 3 stations tenues du secteur ont déjà servi (N2 v2, N3 ; § 4). Le champ `statut` du JSON le dit. Décision de PM requise (§ 5).

## 1. Fichiers et commandes (depuis `pipeline/`)
| Objet | Valeur |
|---|---|
| Générateur | `uv run python ../tools/make_splits_adr008.py` (déterministe : deux exécutions, même SHA) |
| Vérificateur indépendant | `uv run python ../tools/verif_splits_adr008.py --runs-passes` (n'importe rien du générateur ; code de sortie 1 : 8 échecs) |
| Tests | `tests/test_make_splits_adr008.py` : 8 verts ; suite complète : 276 verts (`uv run pytest -c pyproject.toml ../tests`) |
| Ancien SHA-256 (`data/splits.json`) | `3d002526617ee3ad89352a0ddb734346bf0c98053866c80cdf39139c1a84af9f` |
| Nouveau SHA-256 (`data/splits_proposal_adr008.json`) | `23c37f9296c218bc7370549496da3aa967cf82197cc159bfcc735c9497a1c99f` |
| Entrées | `sensor_edges_v2`, `network_paris_v12c_v3`, `doublons_k3_paires` (SHA dans `provenance_adr008.entrees_sha256`) |

Schéma : celui de l'ancien fichier, avec trois plis ajoutés (secteur : calage, bordure, tenue) et le champ `provenance_adr008` (décision, règle, fenêtre, rayon, graine 20261127 consignée comme inutilisée, rôle des plis, SHA, contrôle interne). Les jours sont recopiés tels quels. Les plis 1 à 10 gardent leur contenu, moins les stations du secteur. Le pli de bordure n'est **pas** tenu : ses débits sont des entrées du mode secteur, donc lus. `splits_guard` le classe donc en « calage » : un module qui choisit des cibles doit l'exclure par `provenance_adr008.plis_secteur`. Le fichier est lu sans erreur par `splits_guard.calage_scope`.

## 2. Comptes (règle A rejouée, identique à la fiche secteur v2)
| Étape | Effectif |
|---|---|
| Stations de la fenêtre (`usable` v2) | 44 |
| Stations sur une arête d'entrée (tout Paris) / dont dans la fenêtre | 8 / 4 |
| Pool (fenêtre moins entrées) | 40 |
| Stations du pool en chaîne K3 avec une entrée | 2 |
| **Bordure** (8 + 2) | **10** |
| Groupes du pool (K3, même arête, arêtes inverses, ≤ 200 m) | 7 : 25, 6, 5, 1, 1, 1, 1 |
| Distance des groupes aux arêtes de bordure (m) | 0, 0, 52, 55, 289, 456, 532 |
| **Tenues du secteur** (groupes à > 200 m) | **3** singletons |
| **Calage du secteur** | **35** |
| Hors contrôle large (44 de la fenêtre + 4 entrées hors fenêtre) | 48 |

Le critère de distance porte sur les arêtes de toutes les stations de bordure, et non des seules stations d'entrée comme dans la fiche. Le résultat est identique ici : JSON identique octet pour octet entre les deux définitions.

| Base | Avant | Après |
|---|---|---|
| Stations visibles (non tenues, `splits_guard`) | 701 | 736 (dont 691 hors secteur) |
| Stations tenues | 175 | 140 (dont 137 hors secteur) |
| Jours de calage / hors calage | 62 / 41 | 62 / 41 (inchangés) |

**Passages, secteur seulement (48 stations ; aucun changement hors secteur, vérifié)** :
| Avant → après | Calage | Bordure | Tenue | Total |
|---|---|---|---|---|
| tenue | 29 | 8 | 1 | 38 |
| visible | 6 | 2 | **2** | 10 |

## 3. Fuites tenue / visible (vérificateur indépendant, rayon 200 m)
| Contrôle | Ancien | Nouveau |
|---|---|---|
| Base v1 (`sensor_edges` + `network_paris`, base des plis), paires ≤ 200 m, milieu à mi-longueur | 0 | **27** (13 tenues) |
| Base v1, paires ≤ 200 m, milieu = moyenne des sommets | 2 (188 m) | **29** |
| Base v1, arêtes inverses / partagées | 0 / 0 | **4** / 0 |
| Base v2 (base de la fiche), paires ≤ 200 m, mi-longueur / moyenne des sommets | 0 / 2 | **11 / 13** (6-7 tenues, min. 53 m) |
| Paires K3 tenue / visible, toutes | 21 | 24 |
| Paires K3 dont la tenue est `usable` v2 (donc notée) | 0 | **3** |

Décomposition (base v1, mi-longueur) :
- tenues du secteur contre calage ou bordure du secteur : 0 paire (distance minimale 217 m). La règle A tient **à l'intérieur** de la fenêtre ;
- 2 tenues du secteur sont liées à au moins une station visible hors secteur (toutes règles, deux bases). Ce sont les 2 anciennes visibles (§ 4). On compte 1 paire à 49 m (base v1 ; aucune en base v2, minimum 395 m) et 1 paire K3 ;
- anciennes tenues hors secteur contre calage du secteur : 15 paires (5 tenues, minimum 0 m) ; contre bordure : 11 paires (9 tenues, 53 m) ; K3 contre calage du secteur : 4 paires ;
- tenues hors secteur liées directement au secteur visible (toutes règles, deux bases) : 12. Par fermeture (chaînes de 200 m) : 32.

`tools/verif_fuite_split.py` (contrôle d'origine) donne 5 échecs. Deux viennent de sa construction : il attend 2 plis tenus, et son contrôle 3 compte aussi les voisinages entre plis visibles, qui ne sont pas des fuites. Les fuites réelles sont celles du tableau ci-dessus.

## 4. Runs passés (ADR-007 déc. 5 : « aucun calage n'a encore utilisé les stations tenues »)
- Les 37 stations qui passent de tenue à visible n'avaient jamais été vues (elles étaient tenues). Condition remplie.
- Les **2 stations qui passent de visible à tenue** faisaient partie des 701 stations visibles de l'ancien fichier :
  - **N2 v2** : stations ajustées recalculées avec l'ancien fichier (`contexte()["fit"]`, 296 stations) ; 2 des nouvelles tenues y figurent ;
  - **N2 v1** (`stations_portes`, 203 stations) : 0 ;
  - **N3** : diagnostic GEH sur les 701 stations du garde-fou (`N3_validation_v1.md` : « 701 stations »). Les 2 en font partie. Non recalculé run par run.
- Condition **non remplie** pour 2 des 3 tenues du secteur. La seule tenue jamais vue n'a aucun lien avec une station visible. En l'état, ADR-008 décision 4 impose donc d'annoncer le test spatial comme **non indépendant**. Runs B : aucun résultat (`P_chiffres_validation_v1.md`), rien à vérifier.

## 5. Causes et options (décision de PM ; rien n'est appliqué)
Causes :
1. Les groupes de 200 m de l'ancien split débordent de la fenêtre. Rendre visibles 37 stations tenues de la fenêtre expose leurs voisines tenues hors fenêtre, dont la règle « plis inchangés hors fenêtre » interdit de changer le statut.
2. La règle A ne regarde ni l'ancien statut ni les voisins hors fenêtre. Ses singletons éloignés des entrées sont, pour 2 d'entre eux, d'anciennes stations visibles, dont les voisines hors fenêtre sont visibles.

Options possibles, effectifs seulement :
- (a) retirer des stations tenues notées les 12 tenues hors secteur liées au secteur (32 par fermeture), dans un pli « écartées », ni cible ni score ; tenues hors secteur : 137 → 125 (ou 105) ;
- (b) ne tenir dans le secteur que la station jamais vue (1 × 41 jours × 5 h = 205 heures-capteurs). Les 2 autres passent en calage (37 cibles). La validation du secteur devient temporelle pour l'essentiel ;
- (c) modifier la règle A : une station de la fenêtre liée à une tenue hors fenêtre reste tenue. Cela change les effectifs de la fiche ; ADR à amender.

Seuil de 200 m et cible de 20 % : inchangés.
