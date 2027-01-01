# V3 moteur : relecture adversariale des options E6, E1, E3/E3b, E2 et du défaut P4 (v1)

1er janv. 2027, validator. Objet : protocole v3 (`S10_protocole_go_v3_v2.md` § 3.4, § 4, § 9), exigences B8 de `S10_validation_v1.md`, commits 1be6b2a (E6), 614dbd3 (E1), 8a425bf et 9399296 (E3, E3b), choix des ingénieurs du 1er janv. (`docs/decisions/DEC-log.md`), diagnostic `E1_webster_capacite_reduite_v1.md`, et le travail E2 NON commité de l'arbre (main 634127d). Aucune donnée observée lue, aucune station ni aucun jour tenus, aucun fichier du dépôt modifié hors ce rapport. Sondes et répliques écrites en scratchpad uniquement.

## Verdicts par option

| Option | Verdict | Correction exacte attendue |
|---|---|---|
| E6 `--border-only` → incidence | **SIGNÉ AVEC RÉSERVES** | Aucune sur le code. Le rejeu des fichiers a priori de S6 (pas rejoué ici, interdit : flux observés) est refait au point 3 du § 10.1, empreintes citées. |
| E1 `--sim-overrides` | **SIGNÉ AVEC RÉSERVES** | Débits, stockage, borne Q, identité, fils : conformes. Critère Webster à φ = 0,3 retiré comme mal posé et remplacé (§ 3 ci-dessous) par un ajout daté au protocole, signé AVANT tout run à φ < 1 ; le test `#[ignore]` qui affirme un seuil impossible est remplacé, pas gardé. |
| E3 / E3b `--virtual-loops` | **SIGNÉ AVEC RÉSERVES** | Conforme à S8_declaration_v2 et au § 3.4. Réserves R-E3-1 à R-E3-4 (§ 6). |
| E2 `--exit-caps` | **REFUSÉ en l'état** (pas de commit avec un test rouge, règle 6) | Aucun défaut du moteur trouvé. Le critère de remplissage « ±1 pas » est mal posé en véhicules entiers. Condition de commit : critère réécrit en véhicules, tel que dérivé au § 4 (pas plus large), changement déclaré dans DEC-log comme correction APRÈS échec, échec d'origine conservé ; je relance le test (pas de nouvelle relecture complète si la correction est exactement celle-ci). |
| Défaut `ExitCaps` de P4 | **CONFIRMÉ** | Erratum dans `P4_sous_reseau_est_v1.md` et EXP-021 ; correction de la règle P4 avant tout usage de `--frozen-zone` (réserve P4-R-exitcaps maintenue). |

## (1) Les tests testent-ils le § 9 ?

- **E6** (`e6_incidence.rs`, 4 tests verts) : incidence = réserve sur chaque arête du parcours, somme par entrée = réserve, somme par classe = effectifs, invariance 1/20 fils. Conforme. La classe n'est lue que dans le chemin `--border-only` (`main.rs` l. 972-1051).
- **E1** (`e1_overrides.rs`, 6 verts, 1 ignoré) :
  - sorties au feu saturé : écarts 0,57 / 1,15 / 2,16 véh/h (1 voie, φ = 0,15 / 0,3 / 1) et 1,15 / 1,30 / 4,32 (2 voies), soit 0,28 à 0,50 % (relancé ici). Tolérance conforme au § 9 (« ≤ 1 véh/h/voie, ou ≤ 1 % »), non assouplie ;
  - stockage ⌊L × voies / 7,5⌋ vérifié par une file pleine (13, 40, 26) ; identité au bit près ; borne Q ; invariance 1/20 fils option active : conformes ;
  - **faiblesse** : une seule heure, non alignée sur les cycles (47,9 s ; 75,16 cycles par heure). L'écart systématique de +0,50 % est un effet d'alignement. Un cycle vaut 1,5 véhicule à φ = 0,15 (calculé ici) : au-delà de 1 %, un écart d'alignement pourrait faire échouer le test sans défaut, et un défaut plus petit qu'un cycle passe. À corriger : compter sur un nombre entier de cycles (réserve R-E1-2, non bloquante).
- **Webster à φ = 0,3** : le test reprend la tolérance de t2 (retard(C0) / minimum ≤ 1,05), non élargie, conforme à la lettre. Il échoue, mais **la cible est mal posée** (point 3).
- **E3** (7 verts) : file imposée (Q exact à 1 et 2 voies), écoulement libre (Q = 0), aval plein (prolongation en amont, avec et sans T2), piège B1 (aval non plein : file amont non comptée), empreinte de `edges_hourly` identique. Discriminant et conforme.
- **E3b** (2 verts) : tolérances fixées avant passage (DEC-log). Résultats : Q = 0 sous la capacité (arrière max 52,5 à 75 m pour un milieu à 300 m), Q = 1,00000 et k_b = 0,73333 au-dessus. Seuls les deux extrêmes sont testés. Le contrôle « k_b = terme fluide » est tautologique (même formule).
- **E2** (5 verts, 1 rouge) : min(capacité, λ × P) à ≤ 1 véhicule, y compris 1 000 et 1 234,5 uvp/h ; cas λ_e < 1 explicite (λ = 0,49995, fins 600 pour 599,94 attendus, débit total 1 200 = P) ; identité ; fils. Conformes. Non testé : plafond en aval d'un feu (capacité × γ). Le test de remplissage est discuté au point 4.

## (2) Non-régression (relancé ici)

Binaire de l'arbre actuel, E2 non commité compris : `ae5ff9b3d71713bc…` (= binaire E2 de PERF.md). Commande de `cmd_run_go.sh` pour S2_go, avec `--trips demand/provisional_v3.parquet` (`c1755d40…`, même empreinte que la demande d'origine) et `--uturns data/processed/uturns_osm.parquet`. Sortie dans le scratchpad (`valid_moteur/t20`, `valid_moteur/t1`).
- 20 fils : `edges_hourly.parquet` = `05b577f2bc1cd56dabcc1e5442b9d3609c643c8805c5dcb03d5e0c6edcd2a034` ; 10 `bordure_s*.csv` identiques octet à octet à `results/sim/S2_go/` ; 23,3 s de mur, pic 3,9 Go.
- 1 fil (`RAYON_NUM_THREADS=1`, provenance `rayon_threads: 1`) : même empreinte, mêmes 10 fichiers ; 4 min 55,6 s de mur, pic 0,57 Go.
- `cargo test --release --no-fail-fast` : tout vert sauf `e2_remplissage_a_stock_sur_arrivee_moins_plafond`. `cargo clippy --all-targets -- -D warnings` et `cargo fmt --check` : propres.

## (3) E1-R1 : défaut, convention ou cible mal posée ?

**Cible de test mal posée** (démontré). **Pas de défaut de code trouvé** (réplique indépendante). **Mécanisme de l'écart au niveau de la formule : non démontré.** L'hypothèse principale du diagnostic (convention de départ) est peu probable.

Vérifié par moi :
1. **Formule complète de Webster (1958), recalculée ici** (Python, même plan que `webster_greens` : L = 10 s, partage 0,55/0,45, verts effectifs proportionnels à y). Rapport retard(C0)/minimum sur la grille de 30 à 120 s :
   - φ = 0,3 : 1,068 ; 1,078 ; 1,087 (Y = 0,5 ; 0,6 ; 0,7), optimum numérique à 53,2 ; 67,6 ; 91,6 s ;
   - φ = 0,15 : 1,201 ; 1,216 ; 1,229 ;
   - φ = 1 : 1,002 ; 1,001 ; 1,000.
   Le tableau du diagnostic est exact. À φ < 1, la formule elle-même échoue au critère « ≤ 1,05 » : aucun moteur fidèle à Webster ne peut le passer. C0 = (1,5L + 5)/(1 − Y) n'est pas l'optimum de la formule à faible débit de saturation.
2. **Tableau du moteur reproduit** (`e1r1_diagnostic`, 13,8 s) : à φ = 0,3, retard(C0) = 28,69 ; 35,67 ; 48,09 s, minimum à 60 ; 86 ; 102 s, écart à la formule +4,70 ; +3,90 ; +3,11 s. Le test ignoré redonne les rapports 1,1613 ; 1,1554 ; 1,1389.
3. **Réplique indépendante de la règle d'écoulement** (Python, scratchpad `replica2.py`, `rep_c0.py`) : crédit s·φ·f par pas, plafond 1 (+1 si tête prête), reliquat gardé au rouge, départ à max(arrivée, début du pas). À C0, 200 graines, IC 95 % :
   - φ = 0,3 : 29,35 ± 0,80 ; 37,41 ± 1,16 ; 48,35 ± 1,71 s, contre 28,69 ; 35,67 ; 48,09 pour le moteur à 30 graines : compatibles ;
   - φ = 1 : 13,59 ± 0,14 ; 16,84 ± 0,20 ; 21,76 ± 0,28, contre 13,30 ; 17,02 ; 23,33 ;
   - φ = 0,15 : 55,17 ± 2,52 ; 63,57 ± 1,83 ; 85,97 ± 4,53, contre 53,44 ; 70,21 ; 89,08.
   L'excès sur la formule vient donc de la règle écrite, pas d'une erreur ailleurs dans le code. **Deux points sur neuf ne concordent pas** (φ = 1, Y = 0,7 : +1,6 s ; φ = 0,15, Y = 0,6 : +6,6 s). Écart inexpliqué, non tranchable sans nombres aléatoires communs.
4. **Hypothèse « convention de départ »** : dans le modèle fluide, le n-ième véhicule en file part à n/s après le début du vert. Dans le moteur, il part à (n − r)/s, r étant le reliquat gardé, r ≥ 0 : pas plus tard que le fluide. Avancer le premier départ au début du vert (variante H1b, scratchpad) ajoute environ un véhicule par cycle : c'est un changement de capacité, pas de convention.
   La référence « H0 » du diagnostic a le même défaut : ⌈s·g⌉ départs par vert au lieu de s·g, soit environ +0,5 véhicule par cycle. D'où son minimum au bas de la grille, comme dans ma réplique (14,1 à 14,3 s à C = 40 s, φ = 0,3 et 0,15). Elle ne peut servir de référence.
   Hypothèse restante, non vérifiée (textes non lus ici) : le terme aléatoire de Webster et sa correction empirique de −0,65 sont pris hors de leur domaine quand la capacité par cycle ne vaut que 2 à 5 véhicules.

**Cible à écrire dans la méthode** (ajout daté, signé avant tout run à φ < 1) :
- (a) φ = 1 : t2 inchangé (vérité du modèle face à Webster dans son domaine) ;
- (b) φ ∈ {0,15 ; 0,3 ; 1} : vérité du code. Retard moyen du moteur = retard d'une référence discrète indépendante qui applique la règle écrite et conserve s·g par cycle, sur les MÊMES listes d'arrivées, par cycle de la grille, à 1e-9 s près (calcul déterministe) ; plus le débit au feu saturé compté sur un nombre entier de cycles ;
- (c) φ < 1 : écart moteur − formule complète, à C0 et à l'optimum numérique de la formule, et décalage de l'optimum (moteur 60 ; 86 ; 102 s contre formule 54 ; 68 ; 92 s à φ = 0,3), publiés comme **limite, sans seuil**. Le critère « retard(C0) ≤ 1,05 × minimum » est abandonné à φ < 1.

Aveu du validator : c'est mon exigence B8 (« Webster : test du retard à φ = 0,3 ») qui a fixé cette cible, sans vérifier que la formule la tient à faible s.

**Portée pour le GO** :
- débits : aucun effet (débit saturé juste à 0,3-0,5 %) ;
- états : effet faible hors saturation (calculé ici : Δd = 4,7 s × q = 0,041 véh/s par voie ≈ 0,19 véhicule à l'arrêt en plus, soit environ 1,4 m de file, contre un milieu de rue à plusieurs dizaines de mètres). Il croît près de x = 1, où les deux modèles divergent ;
- optimisation : **effet direct**. La fitness est un temps perdu, et l'optimum du moteur est 6 à 18 s plus long que celui de la formule à φ = 0,3 : l'AG poussera les cycles vers le haut.
- Donc E1-R1 est **requalifiée** : non bloquante pour le gel candidat du GO v3 dès que l'ajout (a) à (c) est commité et que (b) est vert ; **bloquante pour la porte de 4.1** (interprétation des gains), avec S10-R1. Le test de vérité de l'AG (EXP-023) ne vaut qu'à φ = 1. À φ < 1, l'AG retrouve l'optimum du moteur, pas Webster.

## (4) E2 : défaut ou tolérance ?

**Pas de défaut d'E2.** Les débits de sortie sont justes en véhicules entiers, mesuré contre fluide : 15 et 15,0 ; 56 et 56,1 ; 38 et 37,8 ; 25 et 25,3 ; 166 et 166,67 sur 600 s (relancé ici). Sonde pas à pas (scratchpad `e2probe/`, copie du test, aucun fichier du dépôt touché), cas a = 7 200, P = 1 000 :
- jusqu'à t = 28 949, e3 reçoit 2 véhicules par pas et atteint 199 sur 200 ;
- pas 28 950 : une seule place libre, 1 entrée ; la sortie du même pas libère une place après le passage du nœud amont (les nœuds sont traités dans l'ordre des indices), e3 reste à 199 ;
- pas 28 951 : 1 entrée, e3 pleine.

Les « 198 reçus sur 200 » sont ces deux pas de transition. La fenêtre de 100 s « avant » les contient, parce qu'elle se termine à l'instant du remplissage. Le retard de +1,2 s a la même cause. Le cas a = 3 600, P = 1 000 (−1,1 s) vient du comptage net en véhicules entiers : 1 véhicule vaut 1/(a − P) = 1,38 s à ces taux.

**Tolérance exacte attendue**, en véhicules :
- instant de remplissage : |t − t_prédit| ≤ dt + 1/(a − P) (un véhicule de comptage net, plus l'échantillonnage) ;
- fenêtre « avant » arrêtée au dernier pas où la file ≤ stockage − ⌈a·dt⌉ ; débits à ±1 véhicule.

Les trois cas passent alors, avec 1,08 ≤ 2,38 s et 1,2 ≤ 1,58 s. Ce critère est dérivé ici APRÈS l'échec : il doit être écrit comme tel, avec ce mécanisme, et l'échec d'origine reste dans DEC-log.

**Pouvoir discriminant vérifié** : avec la règle P4 (`carry = false`, forcée dans la sonde), le test min(capacité, P) échoue (900 sorties pour P = 1 000) et le cas λ < 1 aussi (515 fins pour 599,94, débit total 1 030 pour 1 200). La suite d'E2 attrape le défaut P4.

## (5) Défaut P4 : confirmé ; résultats touchés

Règle P4 (`sim.rs`, étape 2, `carry = false`) : `*x = (*x + step).min(step.max(1.0))`. Le reliquat est écrêté à chaque fois qu'il dépasse 1. Débit maximal quand la tête attend : 3 600/⌈3 600/r⌉ pour r < 3 600 véh/h, 3 600·⌊r/3 600⌋ au-delà. Exemples : 599,94 → 514,3 (515 mesurés), 1 000 → 900 (mesuré ici), 1 801 à 3 599 → 1 800.

Usages, vérifiés en lisant le code : `ExitCaps` n'est construit que par `frozen.rs` (P4, `--frozen-zone`) et par `exit_caps::build` (E2, `carry = true`). Les runs S2_go et GO v2 (EXP-025), l'AG (EXP-023, `border::prepare`), EXP-022 et EXP-024 n'utilisent pas `ExitCaps` : non touchés.

**EXP-021 touché**, calculé ici sur les sorties de simulation seulement (`N3_depart5h/A_v17_s1_v2` et `P4_sous_reseau_est/est_r2735_s1`, 59 sorties ; script scratchpad `p4loss.py`) :

| Heure | Plafonds (débits de A) | Maximum de la règle P4 | Sorties P4 réalisées |
|---|---|---|---|
| 5 h | 5 357 | 5 141 (−4,0 %) | 4 197 |
| 6 h | 8 344 | 7 725 (−7,4 %) | 6 528 |
| 7 h | 7 893 | 7 627 (−3,4 %) | 5 391 |
| 8 h | 2 888 | 2 847 (−1,4 %) | 1 925 |
| 9 h | 1 180 | 1 175 (−0,4 %) | 666 |

Les plafonds retrouvent `injection_s1.csv` et EXP-021 (7 893 → 2 888). Le défaut retire 0,4 à 7,4 % de capacité de sortie, alors que le déficit réalisé est de 20 à 44 %. Le premier anneau apparaît plus tard dans P4 que dans A, à l'inverse de l'effet du défaut. Le verdict « infidèle, aucune conclusion » tient donc. En revanche, le constat 2 du rapport et l'interprétation « plafonds de A » sont confondus avec le défaut : erratum obligatoire. EXP-021 ne peut pas être cité comme preuve contre une frontière à plafonds horaires.

## (6) « File pleine » et choix d'E3 face à S8_declaration_v2

Conformes, avec des lectures déclarées et acceptées :
- « à l'arrêt » = `earliest_exit_s` ≤ t, lettre de S8 ;
- arrière de file = n_arrêt × 7,5/voies, plafonné à L_j ;
- prolongation seulement si l'aval est plein, avec la définition de « pleine » du moteur (même critère que `move_edge`) ;
- voies du réseau simulé, cohérentes avec le stockage et A0 ;
- Q(d) avec « ≥ » ; d ramené à la chaîne ; refus des chaînes non contiguës.

La position principale est le milieu (§ 3.4, ADR-010 p.39). Elle remplace les 40 m de S8 v2, ce qui est conforme à la correction de PM.

Réserves :
- **R-E3-1** : une arête pleine au sens du compte (véhicules en mouvement et surnombre du coincé compris) compte pour toute sa longueur. Q(d) est surestimé en amont juste après un vert. Publier `part_pleine` à côté de Q.
- **R-E3-2** : E3b ne teste que les deux extrêmes ; aucun cas intermédiaire (file oscillant autour de d).
- **R-E3-3** : V3d « toutes options actives ensemble » n'est pas testé (chaque option l'est seule ; E4 et E5 n'existent pas). À faire au gel candidat.
- **R-E3-4** : la dynamique dépend de l'ordre des nœuds (place libérée dans le pas non réutilisable en amont, vu en E2). Propriété déjà présente, à déclarer dans le rapport GO.

## Synthèse

```
VERDICT : E6 SIGNÉ AVEC RÉSERVES ; E1 SIGNÉ AVEC RÉSERVES (Webster à φ < 1 : cible remplacée) ;
          E3/E3b SIGNÉ AVEC RÉSERVES ; E2 REFUSÉ en l'état ; défaut P4 CONFIRMÉ
Bloquants (à corriger avant d'aller plus loin) :
- E2 : test rouge ; critère de remplissage à réécrire en véhicules (§ 4), déclaré comme correction après
  échec ; pas de commit avant.
- E1-R1 : ajout daté au protocole remplaçant le critère Webster à φ < 1 par (a)-(c) du § 3, signé avant tout
  run à φ < 1 ; test (b) vert avant le gel candidat.
- P4 : erratum EXP-021 et P4_sous_reseau_est_v1 ; règle corrigée avant tout usage de --frozen-zone.
Réserves (à documenter dans le mémoire) :
- E1-R1 bloquante pour la porte de 4.1 : optimum du moteur plus long de 6 à 18 s que celui de Webster à
  φ = 0,3 ; mécanisme non démontré ; 2 points sur 9 de la réplique non concordants.
- R-E1-2 : débit saturé compté sur une heure non alignée sur les cycles.
- E2 : plafond en aval d'un feu non testé.
- R-E3-1 à R-E3-4 (§ 6).
- E6 : reproduction des fichiers a priori de S6 non rejouée par moi.
Vérifié par moi (commandes relancées, chiffres recalculés) :
- S2_go rejoué à 20 et à 1 fil : 05b577f2…a034 et 10 bilans identiques ; cargo test, clippy, fmt.
- Formule de Webster recalculée (9 rapports et optimums du diagnostic exacts) ; tableau du moteur
  reproduit ; réplique indépendante de la règle (200 graines).
- E2 : sonde pas à pas expliquant 198 sur 200 et +1,2 s ; discrimination du défaut P4 (900 pour 1 000 ;
  515 pour 599,94).
- P4 : pertes de 0,4 à 7,4 % recalculées sur A et est_r2735_s1 ; plafonds 7 893 et 2 888 retrouvés.
Questions qu'un jury poserait sur ce résultat :
- Votre moteur optimise des retards que la formule de référence ne reproduit pas à faible capacité : lequel
  croire, et comment le savez-vous ?
- Pourquoi un test de vérité a-t-il été livré en échec puis ignoré, et qui a décidé qu'il était mal posé ?
- La correction de la tolérance d'E2 après échec n'est-elle pas un assouplissement ?
- Un résultat publié (EXP-021) reposait sur un plafond défectueux : quelles autres options n'ont été testées
  qu'à des taux qui divisent le pas ?
```
