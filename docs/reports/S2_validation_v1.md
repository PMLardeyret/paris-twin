# S2 (tâche 2.2) : validation de la bordure observée, v1

*Recopié par le project-manager depuis le compte rendu du validator (écriture bloquée par guard-bash, faux positif).*

28 déc. 2026, validator. Objet : `docs/reports/S2_bordure_v1.md`, diff non commité (`border.rs`, `bordure.py`, `sim.rs`, CLI, `verif_demande_tenues.py`, tests). Aucun chiffre du GO / NO-GO n'est calculé ici. Essai à 2 graines relancé dans le scratchpad (5,6 s de mur, 0,96 Go).

VERDICT : REFUSÉ pour alimenter 2.8, en l'état. La mécanique du moteur, la conservation, le déterminisme et la preuve V-R2 sont conformes et reproduits.

## Bloquants
- **B1. La borne k décide du flux, pas les comptages.** k = 2,3558 est le `scale_factor` global de la demande : dérivé, non sourcé, non validé par PM. 45 des 98 entrée-heures bornées (44 par le haut, 1 par le bas), dont 15 des 35 aux heures de pointe [8, 9, 17, 18, 19]. Oberkampf −71 % (7 604 → 2 170), Voltaire −54 %, Parmentier −25 %. On ne peut pas prouver que k a été fixé avant le résultat (rien de commité ; `params_proposal.toml` écrit après le Parquet de bordure). Tant que ce n'est pas tranché, le GO mesure k.
- **B2. Voltaire injecté sur l'arc d'un doublon, contrairement à ADR-002 R2.** La série 1344 (représentant sur 22325 / 20403) est posée sur 9337 (doublon 1354), en amont du nœud 11220 où arrive Oberkampf (10698), aussi injectée par l'observé : double compte probable. La station de calage 1309 est à 3 arêtes au plus en aval. Choix consigné au seul DEC-log (règle 17).

## Réserves
- R1. 4 des 7 entrées observées ont un prédécesseur intérieur ; ce flux est ignoré : +136 véh sur 19 796 (0,7 %), +85 sur Villette (2,6 %), graine 1.
- R2. 8 des 29 stations de calage du secteur sont à 3 arêtes au plus en aval d'une entrée observée (1324, 1325, 1309, 524, 525, 556, 1341, 1558) : à rapporter séparément.
- R3. k calculé sur 501 stations, dont celles de calage du secteur : pas une fuite ; à écrire dans le mémoire.
- R4. Villette 4954 (bordure) a pour jumelle K3 la 6420 (pli de calage, non notée) ; le vérificateur ne contrôle pas toute la composante K3.
- R5. Magenta 1559 appariée aux deux branches de la fourche 11645 : double compte possible.
- R6. Grands axes sans capteur restés a priori (19475, 4608, 10467, 3655, 21288) : le GO est conditionnel à 2.3, hors chemin.
- R7. 6 691 des 19 545 injections réutilisent un tronçon.
- R8. Aucune remontée de file depuis l'extérieur.
- R9. Chauffe 6-8 h suffisante.
- R10. Validation conditionnelle aux entrées.
- R11. Nombre de jours variable selon l'heure (28 à 62) : `calib_report` doit moyenner M sur le même ensemble.
- R12. Commentaire de `stream_seed` faux (« injective »).
- R13. 38 entrées, 38 sorties, Python identique à Rust : P1-N1 peut être levée.
- R14. 29 stations de calage ont un arc `usable` dans les 530 arêtes ; à rapprocher des 37 d'ADR-008 / ADR-010 p.15.

## Vérifié par le validator
- cargo test 85 passés ; clippy et fmt verts ; pytest 312 passés, 2 ignorés ; ruff vert.
- 6 SHA-256 identiques ; essai identique (70 020 arrivés, 0 coincé ; ΣM 27 870, Σcible 19 796, ΣP 15 574).
- Identique au bit près à 1 fil et au défaut. M recalculé sur 3 station-heures : identique.
- `verif_demande_tenues.py --bordure --run-provenance` : CONFORME. B4i-W5 peut être levée.
- Aucune station tenue, hors score ou de calage dans la bordure.

## Questions du jury
- Que devient le GO sans borne, ou avec les bornes p10-p90 (0,30-7,50) ?
- Où se trouve physiquement le capteur de Voltaire ?
- Quelle part du GEH vient de stations situées juste après une entrée imposée ?
