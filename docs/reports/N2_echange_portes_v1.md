# N2 : facteur d'échange par porte (demande V1.7 + N2), v1

Étiquette : **critère ± 10 % NON ATTEINT** (14 portes sur 28 en échantillon d'apprentissage, 10 portes-plis sur 48 en validation croisée) ; fichier produit à titre d'essai, **non recommandé pour N3 sans décision de PM** (il dégrade les 93 stations éloignées des portes : voir c). Données seules, aucun run moteur. V1.7 actuelle intacte (SHA `8f18e323…c16` revérifié avant et après). Jours et stations d'apprentissage seulement (`splits_guard`, SHA splits 3d002526…9af, 62 jours, 203 stations proches des portes). Hypothèses N7 inchangées (fenêtres 5-12 h / 12-24 h, 2 trajets/navetteur, rayon 3 000 m du facteur navetteur, couche interne : fichier V1.7 reproduit à l'identique, vérifié).

## a) Méthode (tools/n2_echange_portes.py ; `m4.build(k_porte=…)` ; tests/test_n2_echange_portes.py)
- Un facteur k_p par porte, appliqué à la matrice OD (entrants **et** sortants de la porte, hypothèse), puis arrondi stochastique : seuls les trajets MOBPRO changent. Couche interne = celle de V1.7 (identique).
- Mesure comparable : **charge statique tout-ou-rien à vide** de toute la demande sur les capteurs entrants `usable` à ≤ 1,5 km de chaque porte (sens = aval plus proche du centre, définition de `portes_controle`), contre le débit journalier observé (somme des 24 moyennes horaires). Une ligne par porte : Σ_q k_q·charge_q + reste = observé. Moindres carrés bornés, ridge vers un facteur global k_bar (= 0,400), λ choisi par validation croisée sur 2 plis de stations (λ = 0 retenu ; 0,1 à 1 quasi équivalents).
- **Plafond** : les trajets entrants seuls de la porte ne dépassent jamais l'observé de ses capteurs (jamais atteint). **Plancher** k_p ≥ 0,5·k_bar = 0,200 (choix de travail non sourcé, `docs/params_proposal.toml` `[n2_portes]`) pour éviter de supprimer une porte.
- **Repli** (11 portes sans capteur entrant à 1,5 km : P03 P04 P06 P14 P15 P18 P29 P32 P36 P37 P38) : k_bar = 0,400, étiqueté `repli`. Les 7 portes de l'Est restent donc non mesurées.

## b) Résultat (critère)
Écart = charge modélisée / observé − 1 sur les capteurs de la porte (28 portes calées ; k = 1 : V1.7).
| | k = 1 (V1.7) | N2 |
|---|---|---|
| Entrants, médiane des \|écart\| (échantillon d'apprentissage) | 85 % | 11 % |
| Entrants, portes à ± 10 % | 0 / 28 | **14 / 28** |
| Entrants, validation croisée 2 plis (k ajusté sur un pli, mesuré sur l'autre) : médiane des \|écart\| ; portes-plis à ± 10 % | 88 % ; 0 | 18,5 % ; **10 / 48** |
| Sortants (capteurs sortants, **non ajustés**), médiane ; portes à ± 10 % | 165 % ; 2 / 27 | 31 % ; 3 / 27 |
20 portes sur 28 sont **au plancher** (0,200) : l'observé en voudrait moins. Facteurs hors plancher : P07 3,07 ; P21 2,25 ; P00 1,03 ; P17 0,84 ; P11 0,68 ; P27 0,49 ; P16 0,22. Le calage libre (sans plancher ni λ) donne des facteurs nuls ou de 1 800 : mal posé, non retenu.

## c) Effets de bord (demande, 489 stations de calage ; V1.7 entre parenthèses)
Trajets 1 139 730 (1 702 541) ; entrants/jour 239 342 (516 551), sortants 230 941 (516 559) ; 8 h : 35 610 entrants / 8 591 sortants (76 818 / 19 228).
Écart demande − observé, affectation statique : 489 stations : 8 h −22 % (+52 %), 18 h −22 % (+12 %), jour −20 % (+24 %). **93 stations d'ajustement : 8 h −46 % (−8 %), 18 h −32 % (−10 %), jour −36 % (−12 %).** Les trajets de porte traversent tout Paris : les réduire ramène les stations lointaines très en dessous de l'observé, alors qu'elles étaient justes. Les deux jeux de capteurs demandent des échelles incompatibles pour les mêmes trajets (près des portes ≈ ×0,4, au loin ≈ ×1) : le facteur d'échange seul ne réconcilie pas la structure OD ; f_nav et la couche interne ne sont pas recalés (hors périmètre).

## d) Lecture trajets (information, non retenue)
Pour les 28 portes calées : entrants N2 181 829 contre 372 767 (V1.7) ; observé du capteur entrant le plus chargé de chaque porte (borne basse, ne compte qu'une route) Σ = 467 542 ; somme des capteurs à 1,5 km (borne haute, capteurs en série comptés plusieurs fois) Σ = 2,03 M. Le débit réel d'une porte n'est **pas identifiable** avec ces capteurs ; la vue « trajets » suggère ×1,25, la vue « charge » ×0,4. Une enquête cordon (DRIEAT) ou des comptages par sens aux portes trancheraient.

## e) Tableau par porte
`results/N2/N2_portes_avant_apres.parquet` (avant/après : entrants, sortants, facteur, source `capteur`/`repli`, borne, écarts entrants et sortants) ; résumé JSON `results/N2/N2_echange_portes.json`. Extrait (entrants avant → après ; sortants avant → après ; k ; source) :
| Porte | Entrants | Sortants | k | Source | écart ent. avant → après |
|---|---|---|---|---|---|
| P00 | 15 975 → 16 427 | 0 → 0 | 1,03 | capteur | +30 % → −5 % |
| P01 | 15 973 → 3 188 | 22 711 → 4 536 | 0,20 plancher | capteur | +156 % → +4 % |
| P02 | 37 279 → 7 442 | 34 053 → 6 813 | 0,20 plancher | capteur | +70 % → +1 % |
| P05 | 37 282 → 7 456 | 34 067 → 6 821 | 0,20 plancher | capteur | +63 % → −35 % |
| P07 | 21 308 → 65 334 | 22 702 → 69 625 | 3,07 | capteur | −26 % → +2 % |
| P08 | 21 295 → 4 255 | 17 027 → 3 398 | 0,20 plancher | capteur | +123 % → −12 % |
| P09 | 5 325 → 1 051 | 5 669 → 1 131 | 0,20 plancher | capteur | +269 % → +72 % |
| P10 | 26 634 → 5 322 | 22 703 → 4 537 | 0,20 plancher | capteur | +299 % → +86 % |
| P11 | 10 641 → 7 270 | 11 350 → 7 749 | 0,68 | capteur | −26 % → −2 % |
| P17 | 21 299 → 17 897 | 22 724 → 19 078 | 0,84 | capteur | +40 % → −4 % |
| P21 | 5 328 → 11 984 | 5 686 → 12 784 | 2,25 | capteur | +33 % → +4 % |
| P27 | 10 649 → 5 245 | 11 353 → 5 611 | 0,49 | capteur | +44 % → +1 % |
| P03, P04, P06, P14, P15, P18, P36, P37, P38 | ×0,40 | ×0,40 | 0,40 | repli | non mesurable |
| P29 (aucun trajet), P32 (sortants seuls) | 0 ; P32 28 372 → 11 355 | | 0,40 | repli | |
Les 16 autres portes calées (P12 P13 P16 P19 P20 P22-P26 P28 P30 P31 P33-P35) : tableau complet dans le parquet. Rappel : calage et mesure portent sur les mêmes capteurs (circulaire) ; la validation croisée et les capteurs sortants sont les seuls contrôles indépendants.

## Fichiers
`demand/provisional_v1.7_n2.parquet` SHA-256 `f275b2d9…8f78` (1 139 730 trajets), `…_n2_mobpro.parquet` `d9f21f4b…9ac7`, `…_n2_interne.parquet` `3647ae16…1d0` (identique à V1.7). Source des trajets MOBPRO : suffixe `+n2_porte`. Durée du script : ≈ 1 min 30 (CPU, ≈ 0,025 h-cœur).

## À vérifier à la main par PM
Décider : (1) garder le plancher 0,5·k_bar ou abandonner l'idée d'un facteur par porte seul ; (2) recaler f_nav et la couche interne avec les facteurs de porte (le désaccord près/loin des portes vient de là) ; (3) sens de la vérité terrain aux portes (cordon DRIEAT) ; (4) hypothèse « même k pour entrants et sortants » (les sortants restent à +31 % médian) ; (5) périphérique et 290 stations ambiguës non touchés.
