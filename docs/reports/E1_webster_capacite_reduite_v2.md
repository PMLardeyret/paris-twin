# E1-R1 : Webster à capacité réduite, vérité du code et limite du modèle (v2)

sim-engineer, 2027-01-01. Fait suite à `E1_webster_capacite_reduite_v1.md` (conservé) et applique la cible prescrite par le validator (`V3_moteur_validation_v1.md` § 3, points (a) à (c)). Carrefour isolé de t2, 2 phases, arrivées de Poisson, 30 graines, φ appliqué aux deux approches. Aucune donnée réelle. Moteur (`sim.rs`) non modifié.

## 0. En tête : le test (b) est ROUGE. Diagnostic de l'écart

**Verdict.** Le moteur et la référence indépendante ne concordent pas partout à 1e-9 s. Il y a désaccord dans 53 cas (φ, Y, C) sur 423, soit 9 combinaisons (φ, Y) × (46 cycles de la grille + C0). Les écarts du retard moyen d'une graine vont de 6e-3 à 11 s. L'accord n'a pas été forcé : la tolérance et la référence n'ont pas changé depuis le premier passage. Le test n'est pas commité et ne porte pas `#[ignore]`.

**Cause prouvée : une discontinuité de la règle de crédit à l'échelle de l'ulp.** La règle d'écoulement elle-même n'est pas en cause. Avec la même part de vert par pas que le moteur en entrée (`Plan::green_fraction`, code des feux et non code d'écoulement), la référence reproduit le moteur à **0,0 s près** dans les 423 cas × 30 graines, sur les retards et sur les débits horaires. Tout l'écart vient donc de différences de l'ordre de l'ulp (relevées jusqu'à 5e-13) entre deux calculs flottants de la part de vert. Le moteur travaille en temps de cycle, avec `rem_euclid`. La référence travaille en temps absolu, avec les fenêtres [a + mC, b + mC). Deux règles du pas 2 de `sim.rs` amplifient ces différences en un véhicule entier :

- **(A) vert epsilon** (pas 2, test `f > 0.0`). Les fins de vert effectif sont construites en flottant (`webster_greens`) : par exemple 27,000000000000004 s pour C = 50, Y = 0,7 (vert théorique 22 s). Le moteur voit alors au pas [177, 178) une part de vert f = 3,6e-15 > 0. Ce pas compte comme vert : le crédit mis en réserve à 1,0 pendant le vert n'est pas ramené à sa partie fractionnaire, et un véhicule part. La référence voit f = 0 et le fait attendre le vert suivant (+28 s). Cas type : φ = 1, Y = 0,7, C = 50 s, graine 1, approche 0, véhicule 18 (départ 105,813 s). Moteur : passage libre à 177,81 s. Référence : sortie au pas 206. Cycles touchés (fins de vert entières arrondies vers le haut) : C = 50, 70, 90, 110 selon Y, avec un désaccord sur 29 ou 30 graines sur 30.
- **(B) reliquat 1 − δ au rouge** (pas 2, `*a = a.fract()`, puis la sortie exige `acc ≥ 1 − EPS`, EPS = 1e-9). Quand le crédit vaut 1,9999999999999998 au lieu de 2, `fract()` garde 0,9999999999999998. La sortie l'accepte comme un crédit entier, et un véhicule part **au rouge**. Cas type : φ = 1, Y = 0,5, C = 34 s, graine 4, approche 1, véhicule 314. Moteur : passage libre au pas 2 768, où la part de vert vaut 0 (τ = 14 s, phase 1 verte sur [23,2 ; 34)). Référence : sortie au pas 2 779. La référence porte la même règle, donc le même défaut avec son propre bruit : dans les cas où le moteur retarde plus que la référence, c'est la référence qui a fait partir un véhicule au rouge.

**Fréquence mesurée** (référence alimentée par la part de vert du moteur, identique au moteur au bit près, grille entière, 30 graines) : 1 690 départs au rouge (B) et 1 661 départs sur un vert epsilon (0 < f ≤ 1e-9, A), sur 7 758 243 départs, soit 0,043 %. Ce sont des départs que s·g n'autorise pas.

**Correctif candidat, non appliqué.** Pas 2 : f ≤ EPS est traité comme rouge, et au rouge un reliquat ≥ 1 − EPS est ramené à 0. Sondé sur les deux références seulement (part de vert indépendante contre part de vert du moteur, même règle corrigée) : **accord à 0,0 s** sur les 423 cas × 30 graines et débits égaux. Il ne reste aucun départ au rouge ni sur vert epsilon. Je ne l'ai pas appliqué au moteur, pour trois raisons :
- (i) il change la règle écrite, et la référence du test devrait changer avec elle : c'est au validator de décider ;
- (ii) son effet sur S2_go (`05b577f2…`) n'est pas mesuré, et ce calcul porte sur des données réelles ;
- (iii) la consigne est de ne pas forcer l'accord.

**Portée.** Le défaut (B) est un défaut du moteur : des véhicules partent au rouge. Le défaut (A) est un artefact de construction des plans. Tous deux ajoutent de la capacité, et seulement à certains cycles. Les courbes retard(C) présentent donc des creux locaux qui ne relèvent pas de la physique : C = 70 s à φ = 1, Y = 0,7 donne 22,72 s contre 23,15 s avec la règle corrigée. Les minima se déplacent aussi, par exemple 110 s contre 76 s à φ = 0,15, Y = 0,5 (§ 2). **Une recherche sur les cycles (AG) peut exploiter ces creux.**

Reproduire : `cargo test --release -p twin-core --test e1_overrides -- --nocapture e1_webster_verite` (rouge). Sondes du diagnostic : `/tmp/claude-1000/s/207771993470/scratchpad/e1r1_v2_sondes.rs`, à copier dans `engine/core/tests/` puis `cargo test --release -p twin-core --test e1r1_v2_sondes -- --nocapture zz_`. Ce sont `zz_variante_part_de_vert_du_moteur`, `zz_comptes_variante_moteur`, `zz_regle_robuste_independante_vs_part_moteur`, `zz_slivers` et `zz_tableau_v2`. Elles ne sont pas commitées, et le scratchpad peut être effacé.

## 1. Ce qui est livré (arbre de travail, `engine/core/tests/e1_overrides.rs`, non commité)

- **(a)** t2 (`truth.rs`, `t2_webster_c0_proche_du_minimum_simule`) est inchangé et vert à φ = 1.
- **(b)** `e1_webster_verite_du_code_reference_independante` (ROUGE, § 0). La référence discrète est écrite dans le test. Elle n'appelle ni `Sim`, ni `EdgeConsts`, ni `green_fraction` : elle lit le plan (cycle, décalage, fenêtres de vert effectif) et les paramètres (s0, espacement 7,5 m, pas). Elle applique la règle de l'en-tête de `sim.rs` : départs, crédit (plafond max(s·dt, 1) + 1 si la tête est prête, reliquat fractionnaire au rouge), sorties FIFO, aval, entrées sous stockage. Elle vérifie que l'offre de crédit conserve s·g sur un nombre entier de cycles (à 1e-9 véhicule). Elle tourne sur les mêmes listes d'arrivées que le moteur, pour chaque cycle de la grille (30 à 120 s au pas de 2 s) et pour C0, avec Y ∈ {0,5 ; 0,6 ; 0,7}, φ ∈ {0,15 ; 0,3 ; 1} et 30 graines. Tolérance `TOL = 1e-9`, écrite avant le premier passage : elle porte sur le retard moyen, sur chaque instant d'arrivée et sur les débits horaires (égalité).
- **(c)** `e1_debit_sature_sur_un_nombre_entier_de_cycles` (VERT). 60 cycles de 60 s, sur [3 600 ; 7 200) s, fenêtre bornée au rouge. Critère écrit avant le passage : égalité avec la référence et |sorties − N s g| < 1 véhicule. Résultats :

| Voies | φ | Sorties moteur = référence | N s g | Écart |
|---|---|---|---|---|
| 1 | 0,15 | 113 | 112,5 | +0,5 |
| 1 | 0,30 | 225 | 225 | 0 |
| 1 | 1 | 750 | 750 | 0 |
| 2 | 0,15 | 225 | 225 | 0 |
| 2 | 0,30 | 450 | 450 | 0 |
| 2 | 1 | 1 500 | 1 500 | 0 |

  Ce test lève R-E1-2 pour le comptage. Le cycle est entier et les fenêtres aussi, donc il ne contient aucun vert epsilon : il ne voit pas le défaut du § 0.
- **(d)** L'ancien test `e1_webster_a_phi_0_3` (`#[ignore]`) est retiré du fichier. Une ligne est ajoutée au DEC-log. Le retrait n'est effectif qu'au commit du fichier, qui attend que (b) soit vert.

## 2. Limite du modèle : écart à la formule complète de Webster (1958), publié sans seuil

Moteur actuel (`sim.rs` inchangé, dt = 1 s), 30 graines, moyenne pondérée par les véhicules (même définition que t2 et la v1 ; les chiffres de la v1 sont retrouvés). Formule complète, même plan (`webster_greens`). Notations :
- Cf : optimum de la formule, numérique (pas de 0,1 s) et sur la grille ;
- Écart C0 : retard du moteur moins celui de la formule, à C0 ;
- Écart Cf : écart au même cycle, à l'optimum de grille de la formule ;
- Écart minima : minimum du moteur moins minimum de la formule ;
- Décalage : C_min du moteur moins Cf sur la grille ;
- « Corrigée » : référence avec le correctif candidat du § 0 (indicatif, règle non adoptée).

| φ | Y | C0 (s) | Moteur (C0) | Formule (C0) | Écart C0 | Cf num. / grille (s) | Moteur (Cf) | Écart Cf | C_min moteur (s) | Écart minima | Décalage (s) | C_min corrigée (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0,15 | 0,5 | 40,0 | 53,44 | 39,35 | +14,09 | 67,4 / 68 | 43,18 | +10,41 | 110 | +7,08 | +42 | 76 |
| 0,15 | 0,6 | 50,0 | 70,21 | 53,25 | +16,95 | 86,0 / 86 | 53,48 | +9,69 | 108 | +7,38 | +22 | 108 |
| 0,15 | 0,7 | 66,7 | 89,08 | 76,63 | +12,45 | 116,9 / 116 | 69,92 | +7,55 | 112 | +5,94 | −4 | 112 |
| 0,30 | 0,5 | 40,0 | 28,69 | 23,99 | +4,70 | 53,2 / 54 | 26,22 | +3,76 | 60 | +2,24 | +6 | 60 |
| 0,30 | 0,6 | 50,0 | 35,67 | 31,77 | +3,90 | 67,6 / 68 | 32,47 | +3,00 | 86 | +1,41 | +18 | 86 |
| 0,30 | 0,7 | 66,7 | 48,09 | 44,98 | +3,11 | 91,6 / 92 | 43,48 | +2,10 | 102 | +0,85 | +10 | 114 |
| 1 | 0,5 | 40,0 | 13,30 | 13,82 | −0,52 | 38,1 / 38 | 13,56 | −0,23 | 40 | −0,49 | +2 | 40 |
| 1 | 0,6 | 50,0 | 17,02 | 17,57 | −0,54 | 48,3 / 48 | 17,45 | −0,10 | 50 | −0,52 | +2 | 50 |
| 1 | 0,7 | 66,7 | 23,33 | 24,01 | −0,67 | 65,1 / 66 | 23,55 | −0,44 | 70 | −1,28 | +4 | 70 |

Lecture, sans seuil :
- à φ < 1, le moteur dépasse la formule de +0,9 à +17 s ;
- son optimum est plus long de 6 à 42 s, sauf à φ = 0,15, Y = 0,7 (−4 s, courbe plate) ;
- à φ = 1, il reste sous la formule de moins de 1,3 s, avec un décalage de 2 à 4 s.

Les C_min dépendent aussi des creux du § 0 : 2 cas sur 9 changent avec la règle corrigée. Le mécanisme de l'excès sur la formule à faible s reste non démontré, comme en v1. Ce n'est pas le défaut du § 0 : avec la règle corrigée, le retard à C0 change de 0,08 s au plus (φ = 1, Y = 0,7 ; ≤ 0,03 s ailleurs).

Valeurs brutes : `/tmp/claude-1000/s/207771993470/scratchpad/tableau_v2.txt`. Sortie du test rouge : `/tmp/claude-1000/s/207771993470/scratchpad/verite_rouge.txt`.

## 3. À trancher (validator, puis PM si la règle change)

1. Faut-il corriger le défaut (B), départ au rouge, et l'artefact (A), vert epsilon, dans `sim.rs` ? Si oui, avec quelle tolérance ? Le correctif candidat du § 0 est une proposition. Son effet sur l'empreinte S2_go n'est pas mesuré, et la correction changera vraisemblablement les sorties de tout run à plans non entiers.
2. La référence (b) doit-elle ensuite porter la règle corrigée ? C'est ce qui rend le test vert dans la sonde. Ce changement ne serait pas un assouplissement de tolérance, mais il serait décidé après l'échec : à déclarer comme tel.
3. EXP-023 (AG, test de vérité de Webster) et toute recherche sur les cycles : les creux du § 0 peuvent attirer l'optimiseur vers les cycles touchés.
