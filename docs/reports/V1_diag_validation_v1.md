# Validation adversariale de V1_diag_blocage_v1 (v1)

Validator, 2026-11-19 (décision PM 2026-11-19). Cible : `docs/reports/V1_diag_blocage_v1.md`, 4 dernières lignes de `docs/decisions/DEC-log.md`, archive hors dépôt `results/diag/V1_diag_blocage/`. Scripts du validator : scratchpad de session (non versionnés). Aucun fichier du dépôt modifié hors ce rapport. Ne répète pas `V1.6-V1.7_validation_v1.md` ; s'y appuie (B3 : `--trips` = demande identique pour toutes les graines).

```
VERDICT : REFUSÉ (partiel) : a), b), c) SIGNÉS AVEC RÉSERVES (chiffres reproduits bit à bit) ; d) REFUSÉ (mécanisme contredit par l'archive, configuration D7 non diagnostiquée, attribution causale sans contrefactuel)
```

## Bloquants (à corriger avant toute décision P1/P4)

- **B1. d)4 est contredit par les journaux de l'archive.** Le rapport écrit : « Avec stuck_time 10 s, aucun cycle n'existe à 9 h » et en déduit que la règle à 300 s « referme l'anneau ». Or :
  - `out10/log.txt`, graine 1 : `t=32100 plus_grand_cycle=42 tetes_menant_a_un_cycle=779` (8 h 55), puis 0 à 32 400. Le même anneau de 42 arêtes existe donc sous stuck 10 s ; 3 instantanés sur 72 le voient.
  - Le même run compte 71/90/93 `rotations_au_rouge`. Or `try_rotate` (`sim.rs` l. 495-558) ne réussit que sur un cycle fermé d'arêtes pleines : des rotations prouvent des cycles.
  - Le détecteur est aveugle juste après une rotation : `blocked_since` est remis à `None` sur toutes les arêtes du cycle (l. 545), et une chaîne n'est suivie que si chaque tête a `blocked_since` défini. Avec stuck 10 s, le cycle tourne toutes les ~10 s, donc il est presque toujours invisible à l'instantané. Autres faux négatifs : `out60` graine 2 à 9 h (0 cycle alors que les graines 1 et 3 voient le 42) ; `out300` graine 2 à t = 30 000 (0 entre deux instantanés à 62-64).
  - Conclusion : l'anneau se forme quel que soit stuck_time ; stuck_time ne règle que sa vitesse de rotation. La phrase « elle referme l'anneau » et l'argument de P5 (« 10 s supprime l'anneau ici ») sont faux en l'état.
- **B2. La configuration retenue (journée continue, D7) n'est pas diagnostiquée, et elle montre un autre foyer, sous faible demande.** Le diagnostic d) porte uniquement sur la fenêtre [7 ; 9) partie d'un réseau vide. Dans `cli_s0_h9.parquet` (relancé, identique) :
  - les rotations au rouge commencent à **3 h** (graines 1/2 : 4/6), puis 12/12 à 4 h, 12/12 à 5 h. À 4 h, les coincés sont 2 243/2 092/224 ;
  - à ces heures, la demande est de 13 175 (3 h) et 13 348 (4 h) trajets/h, soit **16-17 % de l'heure 8** (80 216) ;
  - le foyer est **bd Soult, av. de Paris, cours de Vincennes, av. des Minimes (porte de Vincennes)**, pas l'anneau Gravelle-Bercy ;
  - la graine 3 n'en a pas avant 5 h, et les véhicules en route à 9 h valent 134 475/136 465/**111 714** à demande identique. Le seul ordre de service fait varier l'issue de ±10 %, ce qui signale un régime métastable d'interblocages absorbants.

  « Un seul foyer », « ailleurs proche du fluide » et « surcharge de pointe » ne valent donc que pour la fenêtre froide [7 ; 9).
- **B3. « Pas un problème de volume de demande » (d)6 et DEC-log) : attribution causale sans intervention.** Aucun run ne fait varier la demande (×0,5, ×0,8) ni ne retire le flux Gravelle. Les v/c > 1 de l'affectation tout-ou-rien sont proportionnels au volume. Volume et affectation ne sont pas séparables avec ces preuves, et B2 (blocage à 16 % de la demande de pointe) va même contre « la surcharge de l'affectation » comme cause unique. La ligne DEC-log « Blocage causé par l'affectation tout-ou-rien … et non par le volume de demande » doit être retirée ou requalifiée en hypothèse.

## Réserves (à documenter)

- **R1.** « Anneau identique pour les 3 graines » : vérifié (même ensemble de 42 arêtes), mais la demande est identique (`--trips`, B3 de la validation V1.6-V1.7). Cela prouve la robustesse à l'ordre de service, pas à la demande.
- **R2.** « Fermé dès 8 h 25 » (rapport et `docs/STATUS.md` l. 8) ne vaut que pour la graine 1. Le premier cycle détecté apparaît à 8 h 15 (graine 2, t = 29 700) et à 8 h 20 (graine 3, t = 30 000). La résolution est de 300 s et le détecteur a des faux négatifs (B1).
- **R3.** c) attribue les rotations « à l'anneau, ~12 par heure ». En h8, 6/13, 8/15 et 6/13 rotations sont déclenchées sur des arêtes **hors** de l'anneau final, par exemple 8611, 19850, 20621 (Gravelle) et 19328 (Poniatowski) : des cycles successifs de 66, 62, 64 puis 42 arêtes. Une seule boucle ne peut pas dépasser environ 7-9 rotations entre 8 h 20 et 9 h.
- **R4.** « Médiane 1,04 des arrivés, donc perte concentrée » : ce chiffre a le même biais du survivant que celui reproché à `speed_kmh` en b). 3 016 des 31 204 trajets partis entre 7 h et 7 h 30 ne sont pas arrivés à 9 h, dont 3 005 avec un temps de référence < 30 min.
- **R5.** Détection (`head_next`) : la logique de suivi est correcte (itinéraire[pos+1] de la tête). En revanche, « bloquée par un aval plein » signifie seulement `blocked_since` défini, sans contrôle du remplissage aval. Résultat : 25/26/23 têtes sur environ 1 970 ont un aval non plein, parce que `blocked_since` survit au rouge (`move_edge` sort à l. 436-437 avant toute remise à zéro). L'effet est faible (1,3 %), mais le seuil « 300 s » mesure le temps depuis le premier blocage sans sortie, pas un blocage continu. À documenter (sémantique proche du stuck de MATSim).
- **R6.** Tableau de reproductibilité : `diag_tree.py` sort avec le **code 1** (`DuplicateError`, l. 28), après ses lignes utiles, et non 0. L'archive (`results/`) n'est pas versionnée : les preuves de d) ne sont pas dans le dépôt (règle 10). Le choix de les versionner revient à PM.
- **R7.** L'encadrement d'Edie [9,53 ; 9,92] porte sur h8 et la graine 1 seulement. « ≤ 3 % » n'est pas montré pour 7-21 h.
- **R8.** a) est juste comme définition. Mais l'artefact S+1 entre dans `occupancy`, que le critère « état de trafic » (classe « bloqué » > 50 %) compare aux boucles. P3/P6 sont à trancher avant tout usage de ce critère.
- **R9.** La référence de Little (13 735) est acceptable comme indication : le temps de référence = temps à vide + r²/2C, sans retard de file à v/c < 1. Elle est optimiste, ce qui est conforme au caveat du rapport.

## Vérifié par moi (commandes relancées, chiffres recalculés)

- **CLI [7 ; 9), graines 1-3** (exit 0, 18 s) : arrivés 91 422/91 093/91 383, coincés 3 053/3 306/2 956, rotations 13/15/13. Identique au rapport et à `V1.8_fenetres/h08/cli.log`.
- **CLI 8-9 h à froid** (exit 0, 6,1 s) : rotations 0/0/0, coincés 465/430/459.
- **CLI continu 0-9 h** (exit 0, 175,7 s) : en route 134 475/136 465/111 714, rotations du run 90/86/32. Par heure (calculé ici) : h8 = 27/24/17 (conforme), h3 = 4/6/0, h4 = 12/12/0.
- **Crate de diagnostic** recompilé hors dépôt (`CARGO_TARGET_DIR` en scratchpad, 1 min 33 s, exit 0). `log.txt`, `state_s1_t9.csv`, `state_s2_t9.csv`, `static.csv` et `trips_s1.csv` sont **identiques octet par octet** à `out300/`.
- **`diag_a`** : 13 118 lignes/568 arêtes > 0,733 ; 208 lignes/9 arêtes > 1 ; max 1,09574 ; max sans surnombre 0,733272 ; écart de recalcul 2,2e-16.
- **`diag_bc`** : Edie 7,891/7,941/7,918 ; moteur 16,758/16,608/16,740 ; rapport 2,124/2,091/2,114 ; Edie h8 9,662.
- **Recalculs (calculé ici)** :
  - (277 083,1 − 3 882,0)/28 677,6 = 9,527 et (277 083,1 + 7 330,2)/28 677,6 = 9,918 ;
  - 5,5/15,06 = 0,365 ;
  - 53 068/2 855 = 18,6 ;
  - 93 986/91 422 = +2,8 %.

  Tous conformes.
- **`diag_cyc` et `diag_d`** : anneau de 42 arêtes, 3 412 m, 1 037 véhicules pour 1 010 places (graine 1 ; 1 029 et 1 032 pour les graines 2 et 3), même ensemble d'arêtes pour les 3 graines. 150/23 arêtes à v/c > 1/> 2. Gravelle 22487 : v/c 4,75. Départs > capacité d'origine : 0/80 216.
- **`cargo test --release --offline`** (engine/) : 23 réussis, 3 ignorés, exit 0. Clippy non relancé.
- **Fuites** : le diagnostic ne lit ni jours ni stations (demande seule) ; rien à signaler au-delà de B2 de la validation V1.6-V1.7.

## Questions qu'un jury poserait

1. Si l'interblocage apparaît à 4 h avec 13 000 trajets/h, en quoi la demande de pointe ou l'affectation en est-elle la cause ?
2. Votre moteur fait franchir des feux rouges à des véhicules (rotations au rouge) : combien de véhicule-passages, et quel effet sur le temps perdu total qui sert de fitness ?
3. L'issue varie de ±10 % selon le seul ordre de traitement des nœuds : comment un gain de plan de feux de quelques pourcents serait-il distinguable de ce bruit ?
4. Pourquoi diagnostiquer une fenêtre partant d'un réseau vide, alors que la configuration retenue (D7) est la journée continue ?
5. Une réaffectation (P1) supprime-t-elle les anneaux, ou ne fait-elle que déplacer le premier interblocage absorbant ? Quelle expérience le montrerait ?
