# E1-R1 : Webster à capacité réduite, après le correctif MOTEUR-R1 (v3)

sim-engineer, 1er janv. 2027. Ce rapport fait suite à `E1_webster_capacite_reduite_v2.md`, qui est conservé, comme la v1. Il applique `V3_moteur_validation_v2.md` § 5, points 1, 2, 4 et 5, et ADR-013 p.9. Cas étudié : le carrefour isolé de t2, 2 phases, arrivées de Poisson, 30 graines, φ appliqué aux deux approches. Aucune donnée réelle, à une exception près : le rejeu S2_go de non-régression (EXP-026).

## 1. Correctif et test de vérité (commit 8baa64e)

**Règle du pas 2**, dans `sim.rs` et dans la référence du test (b), telle que prescrite par le validator :
- un pas est vert si f > EPS ;
- sinon, `a = a.fract()`, puis `a = 0` si a ≥ 1 − EPS ;
- EPS = 1e-9.

La règle de la référence est **changée après l'échec** (53 cas sur 423), sur prescription du validator. La tolérance TOL = 1e-9 s est inchangée. Diff de la référence (`engine/core/tests/e1_overrides.rs`, fonction `reference`, pas 2) :

```diff
         let f = g.frac(t, dt);
-        if f > 0.0 {
+        if f > EPS_RULE {
             let ready = queue.front().is_some_and(|&(_, e)| e < t + dt);
             let cap = cap_step.max(1.0) + if ready { 1.0 } else { 0.0 };
             acc = (acc + cap_step * f).min(cap);
         } else {
             acc = acc.fract();
+            if acc >= 1.0 - EPS_RULE {
+                acc = 0.0;
+            }
         }
```

Résultats :
- **(b)** `e1_webster_verite_du_code_reference_independante` : **VERT**. Les 423 cas sur 423 concordent (φ ∈ {0,15 ; 0,3 ; 1}, Y ∈ {0,5 ; 0,6 ; 0,7}, 46 cycles + C0, 30 graines). Écart moteur-référence : 0,000e0 s sur la moyenne et sur chaque véhicule. Débits horaires égaux.
- **(c)** `e1_debit_sature_sur_un_nombre_entier_de_cycles` : vert, inchangé (113, 225, 750, 225, 450, 1 500 sorties sur 60 cycles).
- **Test permanent** `e1_aucun_depart_d_une_arete_a_feux_quand_f_sous_eps` : 0 départ avec f ≤ 1e-9, sur 7 758 243 départs de la grille de (b). L'ancienne règle en donnait 3 351 d'après les sondes v2 (raisonné, non relancé).
- L'ancien test `e1_webster_a_phi_0_3` est retiré.
- Suite complète verte (`cargo test --release --locked --no-fail-fast`), y compris E1, E2, E3/E3b, E6, la conservation, t2 et l'AG ; fmt et clippy `-D warnings` propres.
- Sondes de la v2 (V2-R3) : elles ne sont pas dans le dépôt et ne sont pas réemployées. Le tableau du § 3 est produit par un test sans statique global.

## 2. Non-régression S2_go (commit 8c0b252, EXP-026)

- Nouvelle empreinte : `03a75630…e499d`, la valeur attendue par le validator, à 1 et à 20 fils. L'ancienne était `05b577f2…a034`.
- Nouveau binaire : `aad6d7d8…1f32`.
- 10 bilans de bordure identiques ; 10 881 352 sorties ; 0 coincé.
- Identités E1, E2 (plafond 10⁹) et E3 : même nouvelle empreinte.
- Détail dans `docs/PERF.md`.

## 3. Limite du modèle : écart à la formule complète de Webster (1958), publié sans seuil

Moteur corrigé, dt = 1 s, 30 graines. **Une seule définition de la moyenne** (V2-R2) : moyenne pondérée par les véhicules, c'est-à-dire la somme des retards des départs ≥ 600 s divisée par leur nombre, toutes graines confondues, comme t2 et la v1. Formule complète, même plan (`webster_greens`).

Notations :
- Cf : optimum de la formule, numérique (pas de 0,1 s) et sur la grille ;
- écart C0 : moteur moins formule, à C0 ;
- écart Cf : moteur moins formule, au Cf de grille ;
- écart minima : minimum du moteur moins minimum de la formule ;
- décalage : C_min du moteur moins Cf de grille.

Reproduire : `cargo test --release -p twin-core --test e1r1_diagnostic -- --ignored --exact e1r1_tableau_limite_v3 --nocapture`.

| φ | Y | C0 (s) | Moteur (C0) | Formule (C0) | Écart C0 | Cf num. / grille (s) | Moteur (Cf) | Écart Cf | C_min moteur (s) | Écart minima | Décalage (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0,15 | 0,5 | 40,0 | 53,44 | 39,35 | +14,09 | 67,4 / 68 | 43,18 | +10,41 | 76 | +7,39 | +8 |
| 0,15 | 0,6 | 50,0 | 70,23 | 53,25 | +16,98 | 86,0 / 86 | 53,48 | +9,69 | 108 | +7,38 | +22 |
| 0,15 | 0,7 | 66,7 | 89,11 | 76,63 | +12,48 | 116,9 / 116 | 69,92 | +7,55 | 112 | +6,08 | −4 |
| 0,30 | 0,5 | 40,0 | 28,69 | 23,99 | +4,70 | 53,2 / 54 | 26,22 | +3,76 | 60 | +2,24 | +6 |
| 0,30 | 0,6 | 50,0 | 35,67 | 31,77 | +3,90 | 67,6 / 68 | 32,47 | +3,00 | 86 | +1,41 | +18 |
| 0,30 | 0,7 | 66,7 | 48,10 | 44,98 | +3,12 | 91,6 / 92 | 43,48 | +2,10 | 114 | +0,95 | +22 |
| 1 | 0,5 | 40,0 | 13,30 | 13,82 | −0,52 | 38,1 / 38 | 13,56 | −0,23 | 40 | −0,49 | +2 |
| 1 | 0,6 | 50,0 | 17,02 | 17,57 | −0,54 | 48,3 / 48 | 17,45 | −0,10 | 50 | −0,52 | +2 |
| 1 | 0,7 | 66,7 | 23,41 | 24,01 | −0,60 | 65,1 / 66 | 23,56 | −0,44 | 70 | −0,84 | +4 |

Lecture, sans seuil :
- à φ < 1, le moteur dépasse la formule de +0,95 à +17 s ;
- à φ < 1, son optimum est plus long de 6 à 22 s, sauf à φ = 0,15, Y = 0,7 (−4 s, courbe plate) ;
- à φ = 1, il reste sous la formule de moins de 0,9 s, avec un décalage de 2 à 4 s.

Les colonnes du moteur égalent la colonne « corrigée » de la v2, qui vient de la même référence à règle corrigée. La v2 donnait les C_min du moteur avant correctif : 110 s à φ = 0,15, Y = 0,5 et 102 s à φ = 0,3, Y = 0,7. Ces valeurs venaient de creux du défaut. Le mécanisme de l'excès sur la formule à faible s reste **non démontré**, comme en v1. La réserve reste bloquante pour la porte de 4.1.

Valeurs brutes : `/tmp/claude-1000/s/207771993470/scratchpad/tableau_v3.txt`.

## 4. EXP-023 (Webster de l'AG) rejoué avec le moteur corrigé

Voir le résultat daté sous EXP-023, dans `docs/EXPERIENCES.md`.
