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
| 2026-11-22/23 | N3 v2 : relance A et B, plafond 4 h | A : environ 2,2-2,5 (CPU non mesuré) ; B : 3,2 mesurées (`TotalProcessorTime` 3 h 13 min) | A : 8 019 s de mur, code 0. B : 64 289 s de mur, arrêté à la main (garde-fou de session tombé) ; aucune sortie (`docs/reports/N3_runs_depart5h_v2.md`) |
| (non lancé) | P1 critère de sortie : 10 graines × jusqu'à 31 simulations | environ 680 (projection) | environ 68 h mur, 10 graines en parallèle ; accord PM requis |
