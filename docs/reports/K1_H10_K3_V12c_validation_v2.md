# Validation K1 / H10 / K3 v2 / V1.2c v2 — validator, 2026-11-21 (consigné par project-manager)

**Verdict : SIGNÉ AVEC RÉSERVES, 0 bloquant, sur les 4 blocs.** (1re passe K3/V1.2c : REFUSÉ, 3 bloquants corrigés : méthode K3, test rouge, `intersections.parquet` écrasé.)

## Vérifié
- pytest 228 ; cargo clippy `-D warnings` et cargo test verts ; ruff propre ; couvertures 80 % / 98 % / 81 % (doublons / intersections / voies_bdtopo). Test garde-fou `test_matching` non modifié.
- K3 : recalcul indépendant : 1 837 paires, 158 groupes / 208 stations, 701→493 stations, 1 945→1 398 arcs, 17 groupes / 18 stations chevauchants.
- V1.2c : SHA intersections 4a5aec8c, network 88080e16, BD TOPO 5e4e24bc, EVESA 76fa2f17 ; H9 rejoué aux chemins par défaut = CSV f2598f78 ; 109→78 `loin` à définition constante ; 1 745 voies par défaut, 4 514 modifiées.
- K1 : 16 clés = fixture ; garde CLI code 1 sans l'option, 0 avec `--params-fixture-test` ; non-régression SHA 1cbbe7ae…e86c.
- H10 : g/C recalculé sur 5 058 branches (écart 3e-7) ; 2 116 nœuds, 0 sans phase, 0 < 10 % ; 22 carrefours ≥ 5 branches ; 128 arêtes d'anneau, 23 en aval d'un feu ; minimum 0,229 démontré (y = 0,15 / 0,40, cycle 50 s).

## Réserves
- K3 : « minimum 609 h » = heures où les deux stations sont présentes (528 h avec la définition du critère) ; détection lit des stations hors calage sur jours de calage ; 1 945 / 1 398 arcs (K3) vs 1 934 / 1 387 (H9) non réconciliés.
- V1.2c : `intersections.py` n'écrit plus que le v12c ; `intersections.parquet` ne se régénère plus depuis l'arbre (dépend de HEAD) ; 31 `noeud_interne` (2 116→2 128 carrefours) non branchés ; voies BD TOPO possiblement surestimées (accord OSM 67 %).
- K1 : sources toutes « à vérifier » sauf les cycles ; lost time 4 s : dérivation HCM douteuse (5 s avec l1 = 2, e = 2, Y+AR = 5) ; garde = heuristique (copie renommée sans marqueur passe). Commande PowerShell §1.2 non exécutée (hook).
- H10 : **audit sans puissance** (seuil inatteignable par construction) ; « en aval » ≠ sens de la remontée de file ; formulation corrigée (règle 15, sans nouvelle relecture).

## Questions de jury
Un audit qui ne peut pas échouer prouve-t-il quelque chose ? Pourquoi 2 phases pour un carrefour à 6 branches ? Exclure 18 stations tenues à l'écart à cause des données de calage biaise-t-il le contrôle à 60 % ?
