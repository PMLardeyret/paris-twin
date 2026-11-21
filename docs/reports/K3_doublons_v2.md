# K3 : séries de comptage dupliquées (v2, remplace v1)

Script : `pipeline/pipeline/doublons.py` (+ `matching.station_status_observe`, seul accès aux colonnes status/observe, garde-fou intact) ; tests `tests/test_doublons.py` (6 ok, couverture 80 %). Sorties : `data/processed/doublons_k3.parquet` et `doublons_k3_paires.parquet` (locaux), liste versionnée `docs/reports/K3_doublons_v2.csv`. Calage / hors calage lus uniquement via `pipeline/splits_guard.py` (`calage_scope`) ; aucun accès direct au fichier de splits, rien modifié.

## Méthode (changée par rapport à v1)
Critère du diagnostic H9 (`tools/h9_capacite.py` : q >= 50, >= 95 % d'égalité sur les heures communes, >= 500 h communes), appliqué sur les 62 jours de calage, groupes = composantes connexes des paires. v1 utilisait une empreinte exacte de toute la série, qui rate les paires identiques sur leurs heures communes dont une station a des heures manquantes (127 paires, 1 à 280 h manquantes, ex. 5822 avec 96, 181, 184, 362, 5824 : 1 240 h communes, 1 240 égales). Seuils de méthode non sourcés (hérités de H9, `[audit_h9]` de `docs/params_proposal.toml`).

## Constats (stations de calage = 701 usable observe)
- **158 groupes de calage de 2 stations ou plus, 208 stations redondantes** : retrouve exactement le diagnostic H9 (158 / 208). L'écart avec v1 (93 / 117) vient de l'empreinte exacte, trop stricte (127 paires manquées) ; ce n'est pas un écart de définition de calage. 1 837 paires satisfont le critère dont 267 entre deux stations de calage ; part d'égalité minimale des paires retenues : 100 %.
- Heures communes : minimum 609 h sur les 158 groupes, aucun groupe sous 300 h (l'ancien « 38 h » de v1 était faux : le minimum des 93 groupes v1 était 72 h ; groupes < 300 h v1 : 252, 1518, 4257).
- 312 groupes (au moins 2 membres, dont au moins un de calage) en tout ; les représentants sont tous `matched`.
- **Chevauchement calage / hors calage : OUI, 17 groupes, 18 stations** hors calage observe et usable (iu_ac : 1062, 807, 870, 894, 1323, 4990, 1332, 1333, 1395, 1358, 1359, 1916, 6013, 4818, 6425, 6529, 6626, 6633 ; colonne `candidat_ecart` du CSV) ont la même série qu'une station de calage. « Hors calage » regroupe tenues à l'écart et réserve : `splits_guard` ne les distingue pas. Au total 517 membres hors calage sont dans des groupes de calage ; les autres sont déjà `observe=false` ou inutilisables.
- La phrase de v1 « identiques aussi hors calage » est retirée : elle supposait de lire les jours hors calage (interdit ici), donc non vérifiable. L'identité est établie sur les jours de calage seulement.

## Règle (DEC-log)
1. Une seule série par groupe en calage : représentant = membre de calage au meilleur statut (matched < ambiguous < unmatched), puis plus petit iu_ac ; les autres membres de calage : `observe_calage=false`.
2. Un groupe qui contient une station de calage reste en calage ; ses copies hors calage sont `observe_ecart=false` (18 stations exclues de l'évaluation tenue à l'écart).
Effet : 701 -> 493 stations de calage, **1 945 -> 1 398 arcs observés (-547)**.

## À faire / non vérifié
- Non appliqué : `sensor_edges.parquet` inchangé ; le calage lit `doublons_k3.parquet`, ou PM décide de réécrire `observe`. « Le groupe reste en calage » : à confirmer par PM (18 stations).
- Test arc par arc (arcs consécutifs de même sens, validator R1) non refait. Les seuils 95 % / 500 h / q >= 50 ne sont pas testés en sensibilité.
