# V1-diag : validation adversariale, 2e relecture (v2)

Objet : `docs/reports/V1_diag_blocage_v1_v2.md`, lignes DEC-log requalifiées (sim-engineer, 2026-11-19), outil `results/diag/V1_diag_blocage/v2/` (non versionné). La v1 de cette validation reste intacte.

```
VERDICT : (a) SIGNÉ AVEC RÉSERVES · (b) SIGNÉ AVEC RÉSERVES · (c) SIGNÉ AVEC RÉSERVES · (d) REFUSÉ (deux affirmations de la conclusion, le mécanisme lui-même tient)
```

## Suivi des bloquants de la v1

- B1 (règle 300 s) : LEVÉ. P5 retirée ; la ligne DEC-log dit désormais « l'anneau existe pour 10, 60 et 300 s ». Conforme à ce que j'avais mesuré (`out10`).
- B2 (journée continue) : LEVÉ. Tableau horaire 0-9 h présent, graine 3 traitée (pas de grand anneau avant 7h14, 111 714 en route), bimodalité nommée (P8).
- B3 (volume) : LEVÉ sur le fond (« le volume compte aussi », ×0,5 sans anneau, « non par le volume » retiré du DEC-log). Mais remplacé par une nouvelle surinterprétation (bloquant D1 ci-dessous).

## Bloquants (point d)

- D1. « À volume égal, la localisation décide » (§ 3, conclusion, DEC-log) n'est pas prouvé. Le témoin n'est apparié que sur le nombre de trajets. Recalculé ici (`trips_s1.csv`, somme de `tt_cost`, graine 1) : les trajets retirés via Gravelle pèsent 3 672 véh-h de coût de référence, ceux du témoin aléatoire 2 392, soit +54 %. De plus, la sélection retire par construction la charge tout-ou-rien du goulot : le contrefactuel montre que ce goulot est saturé, pas que « la concentration domine le volume ». Le témoin repose sur un seul tirage (graine 20 261 119), et ses 3 graines divergent déjà (1 410, 524 et 0 têtes vers un anneau).
- D2. « Un seul noyau (8464) sur les 6 runs » et « les deux foyers partagent un même noyau » (§ 2, d)2) sont faux d'après les sorties mêmes de `diag2_noyau.py`, relancé ici. En fenêtre froide, 8464 n'est que dans 35 des 111 observations-minute (32 %), et dans 0 sur 31 pour la graine 1 du témoin aléatoire. En revanche, les arêtes 21249, 13600 et 21282 (ensemble Gravelle) sont dans 111 sur 111. En journée continue, à l'inverse, 8464 est dans 552 sur 566 mais l'ensemble Gravelle (60 arêtes) n'est touché que dans 49 sur 566. Il y a deux noyaux distincts, qui se rejoignent par moments.

## Réserves (à documenter)

- V1. « Hystérésis : une fois fermé, il persiste quand la demande baisse » est surdit. Recalculé ici (`c09_none/cycles.csv`, cycles ≥ 10 arêtes) : l'anneau est présent dans 205 des 318 minutes suivant sa formation (graine 1) et dans 269 des 323 (graine 2). Par heure, la graine 1 donne 16, 30, 35, 44, 37 et 42 minutes sur 60 de h3 à h8. Le journal à 300 s affiche `n_cycles=0` à t = 18 000 (graine 1). L'anneau est donc intermittent : il s'ouvre et se referme. En revanche, le stock monte : `on_edges` passe de 11 340 (3h40) à 19 623 (6h). Il faut dire « intermittent, stock croissant », ou montrer que l'intermittence est un artefact du seuil `queue >= storage` du détecteur.
- V2. P7 : « 40 116 départs de h0 = cause directe du blocage nocturne ». Ce n'est ni nécessaire démontré ni suffisant. Le v/c de 8464 vaut 2,51, 1,72 et 1,18 de h0 à h2 (recalculé ici) : h1 et h2 surchargent aussi le couloir. La graine 3, à demande identique, ne ferme pas d'anneau avant 7h14. Enfin, aucun contrefactuel ne modifie h0 seul (×0,8 réduit toutes les heures). À écrire « condition favorable », en attendant P7.
- V3. Le détecteur v2 range dans un cycle des arêtes pleines dont la tête n'est pas prête (au rouge, ou en cours de traversée). C'est voulu (« structurel ») et cohérent avec `try_rotate`. Mais il ne se compare pas au détecteur v1 (fondé sur `blocked_since`), et il est sensible au basculement S-1 ↔ S (voir V1).
- V4. Trois indicateurs du même phénomène divergent. Le témoin, graine 3 : 14 rotations mais 0 tête vers un anneau à la fin. Fenêtre ×0,8 : 13, 13 et 13 rotations pour 0, 1 124 et 0 têtes. « Têtes menant à un anneau » est un instantané de fin de fenêtre et ne doit pas servir de critère d'absence d'anneau.
- V5. Réserves v1 maintenues : R1 (demande identique pour les 3 graines, donc aucune incertitude de demande), R7 (Edie valide pour h8 et la graine 1 seulement), R8 (S+1 dans `occupancy`, à trancher avant le critère « état de trafic »), et R9 (référence fluide optimiste, si bien que les rapports 2,4 et 1,9 ne mesurent pas une « saturation diffuse » à eux seuls).
- V6. Les preuves (`results/`) ne sont toujours pas versionnées. Un jury ne pourra rien régénérer sans elles (décision PM, R6).

## Vérifié par moi (relancé, recalculé)

- J'ai recompilé `diag2` (`CARGO_TARGET_DIR` dans le scratchpad, build release en 2,8 s), puis relancé `dropedges:gravelle_ids.txt` et `droprandom:13786` sur la fenêtre [7 ; 9) (exit 0 pour les deux). Résultats : 0/1/0 et 10/15/14 rotations, 28 394/28 429/28 782 et 42 701/43 252/43 014 en route. `cycles.csv`, `edge_hour.csv` et `trips_s1.csv` sont identiques octet par octet à l'archive. `log.txt` ne diffère qu'en ligne 1, celle du chemin de `gravelle_ids.txt`.
- `diag2_noyau.py` et `diag2_little.py` sont relancés (exit 0) ; 552 sur 566, rapports 3,73, 2,42 et 3,45, têtes 1 410/524/0 reproduits.
- Calculés ici : les véh-h retirés (3 672 contre 2 392), la répartition de 8464 par graine (fenêtre froide : 10/14/11 ; témoin : 0/32/19 ; continu : 201/259/92), la présence horaire de l'anneau (V1), et le v/c de 8464 et 22487 à h0-h3 (2,51/1,72/1,18/0,82 et 2,40/1,62/1,14/0,78), ce qui confirme les 2,51, 2,40 et 0,82 du rapport.
- Premières fermetures en continu : 3h42 et 3h37 (graines 1 et 2), 7h14 (graine 3). À ×0,8 : 7h43, 7h55 et 7h47, avec `on_edges` décroissant de 6 874 à 3 559 entre 1 h et 4 h (graine 1). Le seuil se situe donc entre 0,8 et 1,0 de la demande.
- `c09_scale_0_8` et `c09_scale_0_5` (stdout) concordent avec le tableau du § 3. STATUS (1 ligne) et DEC-log sont cohérents avec la v2, sauf la formule « à volume égal » (D1).

## Questions qu'un jury poserait

1. Votre témoin retire 54 % de véh-h en moins que le retrait Gravelle : qu'est-ce qui prouve que c'est la localisation, et pas la charge, qui supprime les anneaux ?
2. Retirer les trajets qui passent par le goulot, n'est-ce pas une tautologie ? Où est l'expérience qui les réaffecte au lieu de les supprimer ?
3. Deux noyaux, 8464 la nuit et l'ensemble Gravelle le matin : votre diagnostic d'un « couloir unique » survit-il ?
4. Un anneau présent 64 % des minutes est-il « absorbant », ou le seuil de votre détecteur clignote-t-il ?
5. Si l'issue est bimodale selon l'ordre de service (−17 %), combien de graines faut-il pour comparer deux plans de feux dont l'écart attendu est de quelques pour cent ?
