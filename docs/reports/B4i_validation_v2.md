# B4i : validation de la demande v2 et de la preuve V-R2 (v2)

*Recopié par le project-manager depuis le compte rendu du validator (écriture bloquée par guard-bash, faux positif).*

28 déc. 2026, validator. Sprint GO, étapes a et b. Pièces : `docs/reports/B4i_demande_v2.md`, `tools/verif_demande_tenues.py`, diff non commité, ADR-010 p.15, `B4i_validation_v1.md`. Splits lus par `splits_guard` seulement.

VERDICT : SIGNÉ AVEC RÉSERVES
V-R2 : levée pour la demande a priori `demand/provisional.parquet` (c1755d40…), pas au-delà.
B4i-V1, B4i-V2, B4i-V3 : levées.

## Bloquants
- Aucun qui fausse les chiffres du GO / NO-GO. Aucune des 14 jumelles n'a d'arête dans la fenêtre du secteur.

## Réserves
- B4i-W1. L'explication de l'écart 2,356 / 2,333 est fausse (`B4i_demande_v2.md` l. 33) : il vient du retrait des 12 jumelles (+1,0 %), pas du choix du membre gardé (sans effet : 2,3328 dans les deux cas sans retrait ; Parquet identique avec retrait). Correction de rédaction.
- B4i-W2. Les 12 tenues jumelles étaient déjà des copies non notables (`copie_hors_calage`). Le point 15 retire leurs 12 représentants du calage sans changer l'ensemble noté à l'étape 7 : ces 12 séries sortent des deux côtés. Le nombre de tenues notées est inférieur aux 126 du split.
- B4i-W3. Les paires K3, les rôles v3 et la liste des jumelles comparent les séries des tenues sur les 62 jours de calage (jamais validation), uniquement pour exclure. Pas une fuite qui biaise un score ; à écrire dans le mémoire. Le brouillage ne couvre pas ces entrées.
- B4i-W4. 8 stations de calage sont jumelles de hors score ; 7 dans la demande, dont 3 dans la fenêtre du secteur. Les hors score ne sont jamais notés. Conforme à ADR-010 p.15, à documenter.
- B4i-W5. V-R2 ne couvre que la base. Demandes dérivées et flux de bordure (2.2) doivent passer le même test de brouillage avant 2.8.
- B4i-W6. « `calib_report` les refuse » est faux : sur le run V1.8 il tourne et étiquette « non liées au run ». Le rapport du GO devra montrer `lie_au_run = true`.
- B4i-W7. Aucun fichier d'arêtes du secteur ADR-008 n'est versionné ; le rapport du GO doit le citer avec son empreinte.
- B4i-W8 (mineur). `calib_report --report <ailleurs>` écrit quand même dans `results/calibration/` et `docs/figures/`.

## Vérifié par le validator
- pytest 307 passés, 2 ignorés ; ruff vert.
- Reconstruction : `c1755d40…` = demande livrée = `trips_sha256` ; l'ancienne base 732 stations redonne `f4981db6…`.
- `verif_demande_tenues.py` relancé : CONFORME (507 / 62, bordure 7, 39 112 743 lignes brouillées, 7 jumelles de hors score, témoin différent).
- 14 jumelles recalculées par un code indépendant : même liste, issue de 12 tenues ; aucune quasi-jumelle oubliée.
- Facteur 2,3558 sur 501 stations, r = 0,233, médiane 1,701 ; 1 388 980 trajets, dont 79 551 de 8-9 h.

## Questions qu'un jury poserait
- Vous retirez 12 séries dont la copie tenue n'était jamais notée : qu'a gagné la validation, que coûte ce +1 % ?
- Vos exclusions sont calculées en regardant les séries tenues : en quoi est-ce différent d'une fuite ?
- Trois séries du secteur sont identiques à des stations hors score : votre secteur est-il évalué sur des mesures indépendantes ?
- Avec r = 0,23, un facteur d'échelle unique a-t-il un sens structurel, ou seulement de volume ?
