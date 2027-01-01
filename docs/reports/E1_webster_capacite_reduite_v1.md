# E1-R1 : Webster à capacité réduite, diagnostic (v1)

sim-engineer, 2027-01-01. Réserve E1-R1 (test `e1_webster_a_phi_0_3`, `engine/core/tests/e1_overrides.rs`). Le test et sa tolérance sont inchangés, le moteur aussi. Diagnostic reproductible : `cargo test --release -p twin-core --test e1r1_diagnostic -- --ignored --nocapture` (`engine/core/tests/e1r1_diagnostic.rs`). Cas étudié : carrefour isolé de t2, 2 phases, arrivées de Poisson, 30 graines, cycles de 30 à 120 s au pas de 2 s, φ appliqué aux deux approches. Aucune donnée réelle.

## Verdict : cause non démontrée

L'excès du moteur sur la formule complète de Webster (1958) croît à peu près comme 1/s. Aucun défaut n'est prouvé, donc aucune correction.

## Mesures

Rapport = retard(C₀) / minimum sur la grille. Écart = retard du moteur à C₀ moins la formule complète à C₀. Moteur à dt = 1 s, et entre parenthèses à dt = 0,2 s.

| φ | Y | C₀ (s) | Rapport, formule | Rapport, moteur | C_min, formule / moteur (s) | Écart à C₀ (s) |
|---|---|---|---|---|---|---|
| 0,15 | 0,5 | 40,0 | 1,201 | 1,341 (1,330) | 68 / 110 | +14,1 (+14,7) |
| 0,15 | 0,6 | 50,0 | 1,216 | 1,372 (1,370) | 86 / 108 | +17,0 (+17,5) |
| 0,15 | 0,7 | 66,7 | 1,229 | 1,304 (1,295) | 116 / 112 | +12,5 (+13,3) |
| 0,30 | 0,5 | 40,0 | 1,068 | 1,161 (1,159) | 54 / 60 | +4,7 (+5,4) |
| 0,30 | 0,6 | 50,0 | 1,078 | 1,155 (1,159) | 68 / 86 | +3,9 (+4,5) |
| 0,30 | 0,7 | 66,7 | 1,087 | 1,139 (1,148) | 92 / 102 | +3,1 (+4,2) |
| 1 | 0,5 | 40,0 | 1,002 | 1,000 (1,000) | 38 / 40 | −0,5 (+0,2) |
| 1 | 0,6 | 50,0 | 1,001 | 1,000 (1,000) | 48 / 50 | −0,5 (−0,1) |
| 1 | 0,7 | 66,7 | 1,000 | 1,027 (1,016) | 66 / 70 | −0,7 (+0,1) |

- Le critère « ≤ 1,05 » échoue déjà dans la formule complète à φ = 0,3 (1,07 à 1,09) et à φ = 0,15 (1,20 à 1,23). Le test ne peut pas passer par construction à capacité réduite.
- Le moteur ajoute environ 7 points à φ = 0,3, et 8 à 15 points à φ = 0,15. À φ = 1, il colle à la formule (écart inférieur à 1 s).
- À C₀, l'écart en secondes vaut environ 0,5 à 0,8 × 1/s à φ = 0,3 (1/s = 6,7 s) et environ 1 × 1/s à φ = 0,15 (1/s = 13,3 s).

## Causes exclues

- **Pas de temps, quantification des verts à 1 s et arrondi du débit par pas** : dt = 0,2 s donne les mêmes rapports (écarts ≤ 0,01) et les mêmes C_min.
- **Vert perdu** : le débit au feu saturé vaut s₀ × voies × φ × γ, à +0,28 à +0,50 % près (test `e1_sorties_de_l_heure_au_feu_sature`). Le moteur ne perd pas de capacité en moyenne : l'excès porte sur le moment des départs, pas sur leur nombre.
- **Arrivées** : mêmes tirages de Poisson que t2, demande rapportée à φ·s.

## Causes non exclues

- **Stockage** : l'approche fait 1 000 m, soit 133 véhicules. Je n'ai pas vérifié qu'il ne lie jamais aux longs cycles à φ = 0,15.
- **Convention de départ (hypothèse principale, non démontrée)** : quand la file est vide, le crédit d'écoulement est plafonné à 1. Au rouge, seul le reliquat fractionnaire est gardé. Un véhicule en file au début du vert attend donc (1 − reliquat)/s, et chaque départ suit le précédent de 1/s. Si le modèle de Webster fait partir le premier véhicule au début du vert effectif, ce décalage ajoute de l'ordre de 1/s par véhicule en file et par cycle, et pénalise les cycles courts, ce qui déplace l'optimum vers la droite. C'est cohérent avec l'échelle en 1/s observée.
- **Référence indépendante à tester** : le fichier contient une file à événements « H0 » (départ à max(arrivée, départ précédent + 1/s), dans le vert effectif seulement), indépendante du moteur. Sur cet essai, elle donne un minimum à 40 s dans 6 cas sur 9 (3 cas sur 3 à φ = 0,3) et des retards inférieurs de 10 à 30 s à la formule à faible φ. C'est invraisemblable, donc probablement un défaut de la référence elle-même. Je ne l'ai pas corrigée dans le temps imparti et elle ne prouve rien.

## Pour démontrer (suite proposée, non faite)

1. Corriger et valider la référence H0 à φ = 1 contre la formule.
2. Comparer H0 au moteur à φ ∈ {0,15 ; 0,3}.
3. Tester une variante H1 (premier départ à 1/s après le début du vert effectif, reliquat reporté).

Si le moteur suit H1 et que la formule suit H0, la cause est une convention de modèle et non un défaut : le moteur resterait inchangé. Une décision de méthode serait alors nécessaire sur la cible du test à capacité réduite, par exemple mesurer l'écart à la formule complète plutôt que le rapport à C₀.
