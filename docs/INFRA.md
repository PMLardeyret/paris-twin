# Infrastructure (à remplir par PM)

Jamais de mot de passe ni de clé privée dans ce fichier (versionné).

| Champ | Valeur |
|---|---|
| Hôte (fournisseur, IP / nom) | |
| Cœurs | |
| RAM | |
| Disque | |
| Accès SSH (utilisateur, port, chemin de la clé publique) | |
| Date de location / coût mensuel | |

## h-cœur par expérience (sim-engineer)

| Date | Expérience | h-cœur | Note |
|---|---|---|---|
| 2026-11-20 | B3 : retirage de la demande par graine | < 0,001 par graine | 0,1 s par graine + 0,7 s de lecture une fois |
| 2026-11-20 | P1 mesure : journée 0-24 h + 1 h, 1 graine, 3 simulations + 2 réaffectations | 6,7 | 24 132 s mur, environ 1 cœur (constat PM : 4 090 s CPU en 68 min au début du run) |
| 2026-11-22 | N3 : runs A (V1.7 + N1) et B (N2 v2 + N1), départs 5-19 h + 1 h, 1 graine, 5 réaffectations, 9 fils chacun, en parallèle ; arrêtés à 2 h sans finir | environ 4 (borne basse, 1 cœur par run) à 36 (borne haute, 9 fils par run) | 7 298 s et 7 297 s de mur ; CPU non mesuré (processus tués) ; simulation séquentielle par graine, seuls le gap et le routage utilisent les fils ; aucune sortie (`docs/reports/N3_runs_depart5h_v1.md`) |
| 2026-11-22/23 | N3 v2 : relance A et B, plafond 4 h | A : environ 2,2-2,5 (CPU non mesuré) ; B : 3,2 mesurées (`TotalProcessorTime` 3 h 13 min) | A : 8 019 s de mur, code 0. B : 64 289 s de mur, arrêté à la main (garde-fou `sleep` figé, mise en veille de la machine probable) ; aucune sortie (`docs/reports/N3_runs_depart5h_v2.md`) |
| 2026-11-23 | P4 : sous-réseau Est à frontière figée, 5-10 h, 1 graine, 4 fils ; 3 runs identiques et 2 témoins de non-régression en mode secteur (5-7 h) | environ 0,09 (16 + 32 + 37 s × 4 fils) ; 0,13 à 0,16 avec les témoins (corrigé après validator, `P_chiffres_validation_v1.md`) | Runs : 16 s, 32 s et 870 s de mur, dont une pause machine de 833 s sans calcul ; témoins : environ 30 s chacun (`docs/reports/P4_sous_reseau_est_v1.md`) |
| 2026-12-28 | B4i : demande a priori régénérée sans les stations tenues à l'écart (`pipeline.demand_provisional`) | environ 0,008 (25,3 s CPU + 3,8 s système) | 14,5 s de mur, 798 Mo de RSS max (`docs/reports/B4i_demande_v1.md`) |
| 2026-12-28 | Sprint GO a+b : demande v2 sans doublons ni jumelles, puis `tools/verif_demande_tenues.py` (3 reconstructions) | environ 0,05 (25 + 141 s CPU) | 14 s et 798 Mo ; vérification 61 s, 9,3 Go de RSS max (`docs/reports/B4i_demande_v2.md`) |
| (non lancé) | P1 critère de sortie : 10 graines × jusqu'à 31 simulations | environ 680 (projection) | environ 68 h mur, 10 graines en parallèle ; accord PM requis |
- Sprint GO, étape f : 5 runs du secteur d environ 23 s chacun (28 déc.), négligeable en heures-cœur.
