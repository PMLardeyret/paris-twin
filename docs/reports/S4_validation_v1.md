# S4 : validation des 27 séries (c64e1c0) et du plancher piéton (70ffb62), v1

*Recopié par le project-manager depuis le compte rendu du validator (écriture bloquée par guard-bash, faux positif).*

28 déc. 2026, validator. Aucun chiffre de GO lu ou produit ; `calib_report` non lancé.

VERDICT : SIGNÉ AVEC RÉSERVES (règle K3_court, 27 séries, plancher, plans v3, épingle 8c968984) + 1 BLOQUANT pour GO_provisoire_v2 (S4-2)

## Bloquant
- **S4-2** : le générateur de demande n'est pas déterministe (graine 7 : 1 387 198 contre 1 387 197 trajets ; échec 2 fois sur 7). La demande épinglée `e07fafc7` se reconstruit 6 fois sur 6 à la graine de production. À corriger avant toute régénération.

## Réserves
- S4-1 confirmée : 376 (1 018 h) sort au profit de 375 (16 h) ; hors secteur.
- K3_court : modèle binomial indépendant alors que les égalités sont autocorrélées ; sans effet aujourd'hui ; ALPHA_COURT et QUANTILE_NULL non sourcés.
- S4P-1 incomplète : 4 phases ont un plancher calculé avec une arête traversée sans largeur (nœuds 44/1, 3437/0, 4307/0, 7992/0).
- Le plancher dépend de `all_red_s` = 2 s, non sourcé (avec 1 s : L + 2).
- IISR art. 110-2 §3 (refuge) non cité.
- Aucun fichier ne porte les planchers pour l'optimiseur ; 4.1 ne les appelle pas encore.
- S4P-2 : `tools/go_diagnostic.py` vise encore les plans v1.
- S4-3 caduque (épingle v3).

## Vérifié par le validator
- cargo test 93 passés ; clippy vert ; pytest 403 passés, 2 ignorés (2 passes sur 3) ; ruff vert.
- Seuils du GO inchangés (10 % / 0,55) ; seul le nombre de séries passe de 29 à 27.
- h_court = 5 recalculé ; 255 paires, part 1,0, minimum 16 h ; paires K3 v4 = v3 ; splits inchangés ; 14 jumelles de tenues en v3 et v4.
- IISR (PDF 13db57dc) : 6 s, 1 m/s, 3 s confirmés ; L + 1 correct sous ses hypothèses.
- Plans v3 reconstruits octet pour octet ; 92 plans chargés par le moteur, 0 coincé ; demande `e07fafc7` reconstruite 6 fois sur 6.

## Questions d'un jury
- Pourquoi la paire la plus longue perd-elle sa série au profit d'une série de 16 h ?
- La largeur BD TOPO est-elle une largeur de traversée ?
- Le plancher dépend d'un rouge intégral non sourcé : que vaut le GO avec 1 s ?
- Comment un générateur non déterministe peut-il porter une preuve d'absence de fuite « octet pour octet » ?
