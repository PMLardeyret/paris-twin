# P1 voies_generales v2 (A0-B1, règle du 2 janv. 2027 ; le v1 reste)

Fichier `data/processed/voies_generales_v2.parquet` (sha256 07a2ad4d…8176, deux exécutions identiques) + `_stats.json`. Mêmes entrées que le v1 (réseau d09e7638…1074, OSM d0e78ae3…edb0). Colonnes ajoutées : `voies_depart`, `a_part`.

Règle (DEC-log, dernière ligne de la règle, texte de S10 v3 ajout du 2 janv. pt 2) : sur une arête d'un way à sens unique, si le `lanes` du réseau égale le `lanes` total du way et que le way porte `lanes:forward` < `lanes` ou `lanes:backward` ≥ 1, voies de départ = `lanes:forward` s'il est étiqueté, sinon `lanes` − `lanes:backward` (sens de circulation) ; puis a_bas inchangée ; jamais sous 1. Si le `lanes` du réseau n'égale pas le total : inchangé, compté à part. Choix littéraux (`oneway=-1` permute forward/backward, total absent) : DEC-log.

Chiffres (22 594 arêtes) :
- Clause appliquée avec voies de départ < `lanes` : 122 arêtes (attendu du validator : 107 à 109 ; écart non ajusté, voir plus bas).
- Arêtes dont `voies_gen` change entre v1 et v2 : 122 sur Paris, dont 0 à double sens. Écarts hors clause (arêtes dont voies de départ = `lanes`, y compris tout le double sens) : 0.
- Comptées à part (`lanes` du réseau ≠ total du way, clause satisfaite) : 22 arêtes.
- `voies_gen` < `lanes` : 1 284 arêtes (v1 : 1 192) ; voies retirées 1 318 (v1 : 1 194).
- Secteur : une seule arête change, 11886 (way 66929007) : 2 → 1. Étiquettes brutes : lanes=2, oneway=yes, lanes:forward=1, lanes:backward=1, psv:lanes:backward=designated, bicycle:lanes:backward=designated, busway:left=lane. Secteur : 59 arêtes < `lanes` (S7 a_bas : 58, écart +1 dû à 11886).
- Écart au 107-109 du validator : non expliqué. Les 122 arêtes sont toutes `oneway=yes` dans OSM ; 101 portent forward et backward, 15 forward seul, 6 backward seul ; aucun `oneway=-1` n'est touché. Règle non ajustée, à relire.

## 10 ways tirés (graine 20270101) parmi les ways touchés par la clause : arêtes (edge : lanes, explicites, voies_gen)
1. 2574 : lanes=2, oneway=yes, lanes:forward=1, lanes:backward=1, busway:left=track → (4, 5 : 2, 0, 1)
2. 30157758 : lanes=2, fwd 1, bwd 1, psv:lanes:backward et bicycle:lanes:backward=designated, busway:left=lane → (8470 : 2, 0, 1)
3. 330420107 : lanes=3, lanes:forward=2, lanes:psv:forward=1, psv/bus/bicycle:lanes:forward=yes|designated → (16102 : 3, 1, 1)
4. 362489571 : lanes=3, fwd 2, bwd 1, psv:lanes:forward=yes|designated → (16368 : 3, 1, 1)
5. 365059513 : lanes=3, lanes:forward=2, bus:lanes:forward=no|yes, busway:both=lane → (16483 : 3, 0, 2)
6. 682073887 : lanes=2, fwd 1, bwd 1, psv:lanes:backward=designated, busway:left=opposite_lane → (19073 à 19078 : 2, 0, 1)
7. 963932923 : lanes=2, fwd 1, bwd 1, busway:left=lane → (17201 : 2, 0, 1)
8. 1026193681 : lanes=2, fwd 1, bwd 1, busway:left=lane → (20944 : 2, 0, 1)
9. 1187810553 : lanes=3, fwd 2, bwd 1, psv:lanes:forward=yes|designated → (17569 : 3, 1, 1)
10. 1421894109 : lanes=4, fwd 3, bwd 1, psv:lanes:forward=yes|yes|designated → (22221, 22222 : 4, 1, 2)

Points à relire : 3, 4, 9, 10 cumulent les deux clauses (voies de départ réduites puis une voie réservée du sens retirée) ; 2 et 6 ont une voie réservée étiquetée `:backward` seulement, ignorée sur sens unique (déjà la règle du v1). Tests : `tests/test_voies_generales.py` (cas 11886, backward sans forward, total différent, double sens, plancher 1, way 537428565).
