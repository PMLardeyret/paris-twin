# MOTEUR-R1 : effet du correctif sur les chiffres du GO v1 (v1)
1er janv. 2027, project-manager (mesure demandée par PM, ADR-013 p.9 ; étape 3 de V3_moteur_validation_v2). Correctif : commit 8baa64e (vert seulement si f > EPS ; au rouge, reliquat de crédit ≥ 1 − EPS ramené à 0).

## Méthode
Même commande `calib_report --go-secteur` (code du commit edfb162), mêmes entrées, lancée deux fois : sur le run d'origine `results/sim/S2_go/` (empreinte `05b577f2…a034`) et sur son rejeu avec le moteur corrigé (empreinte `03a75630…e499d`, EXP-026). Seul le moteur diffère. Jours et séries de calage seulement (`splits_guard`), 27 séries, 10 graines. Le code classe ces deux runs SENSIBILITÉ (demande et feux du GO v1, pas ceux du GO v2) : aucun verdict n'est imprimé, seuls les chiffres sont comparés. Métriques : `results/calibration/metrics_MOTEURR1_gov1_avant.json` et `…_apres.json`.

Ces chiffres diffèrent de ceux imprimés dans `GO_provisoire_v1.md` (pire heure −42,4 %) parce que ce rapport comptait encore la série 1308 ; la variante à 27 séries y figurait déjà (−39,4 à −40,7 %, GEH 19,5 %).

## Résultat
| Heure de pointe | Écart de somme horaire, avant | après | IC 95 % des graines |
|---|---|---|---|
| 8 h | −39,989 % | −39,995 % | ± 0,09 |
| 9 h | −40,550 % | −40,553 % | ± 0,14 |
| 17 h | −39,398 % | −39,390 % | ± 0,05 |
| 18 h | −39,363 % | −39,374 % | ± 0,14 |
| 19 h | −40,747 % | −40,741 % | ± 0,09 |

- Part de GEH < 5 (série, heure de pointe, jour de calage ; 6 762 unités) : 19,521 % avant, 19,508 % après (IC ± 0,14 point).
- Occupation simulée maximale : 18,657 % avant, 18,656 % après.
- Tous les écarts sont dans l'intervalle des graines (au plus 0,011 point sur la somme, 0,013 point sur le GEH). **Le NO-GO v1 ne change pas** (seuils : 10 % et 55 %).

## Non fait
- GO v2 non rejoué avec le moteur corrigé (le validator l'a jugé sans rejeu : écart de 36 %, effet du correctif de l'ordre de 0,01 point).
- Mesure non relue par le validator ; il la relit avec le gel candidat.
