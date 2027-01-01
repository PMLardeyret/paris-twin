# V3 moteur : défaut d'arrondi aux feux (MOTEUR-R1), correctif et rejeux (v2)

1er janv. 2027, validator. Suite de `V3_moteur_validation_v1.md`. Objet : `E1_webster_capacite_reduite_v2.md`, le test non commité `e1_webster_verite_du_code_reference_independante` (arbre de travail, main 83d8638), les sondes `.usine/e1_wip/e1r1_v2_sondes.rs`, et la décision de PM (ADR-013 point 9 : correctif accepté sous la forme choisie ici, changement d'empreinte de S2_go accepté).

Le correctif a été essayé dans une COPIE de `engine/` en scratchpad (`copie/engine`, cible de compilation propre), jamais dans l'arbre. Aucune donnée observée lue : seul S2_go a été rejoué, comme mesure de non-régression. Aucun fichier du dépôt n'est modifié hors ce rapport, rien n'est commité.

## Verdict

**Défaut confirmé. Le correctif candidat est le bon, sous la forme « par défaut ». Après correctif, la cible (b) est tenue sur les 423 cas, à 0,0 s.**

## 1. Défaut confirmé ; règle exacte à coder

Vérifié par moi :
- **Test rouge reproduit** dans la copie non corrigée : 53 cas en désaccord sur 423.
- **Sondes relancées UNE PAR UNE** (`--exact`). Lancées ensemble, elles se contaminent : les statiques globaux `MODE` et `SNAP` sont partagés par des tests exécutés en parallèle. Lancées ensemble, j'obtiens 102 « désaccords » factices. À corriger avant tout réemploi (réserve V2-R3).
  - `zz_comptes_variante_moteur` : la référence nourrie de la part de vert du moteur reproduit le moteur. On compte 1 690 départs au rouge (f = 0) et 1 661 départs sur vert epsilon (0 < f ≤ 1e-9), sur 7 758 243 départs (0,043 %). Chiffres du rapport v2 retrouvés.
  - `zz_slivers` : 7 cycles touchés (Y = 0,5 : 110 s ; Y = 0,6 : 62, 70, 110 s ; Y = 0,7 : 50, 70, 90 s). Écart de part de vert au plus 4,7e-13.
  - `zz_regle_robuste_independante_vs_part_moteur` : avec la règle corrigée, aucun départ au rouge ni sur vert epsilon ; écart maximal par véhicule 0 s ; débits égaux.

Le défaut (B) est réel : des véhicules sortent d'une arête à feux pendant un pas sans vert, parce que `a.fract()` garde 0,9999999999999998 et que la sortie accepte tout crédit ≥ 1 − EPS. Le défaut (A) est un artefact flottant de construction des plans, amplifié par le test `f > 0.0`. Tous deux créent de la capacité que s·g n'autorise pas, et seulement à certains cycles.

**Règle exacte à coder** (pas 2 de `Sim::step`, crédit d'écoulement, EPS = 1e-9 déjà déclaré en tête de `sim.rs`) :

```
let f = sc.signals.green_fraction(e, t, dt);
if f > EPS {                       // vert : inchangé
    let ready = ...;               // inchangé
    let cap = self.cap_max[e] + if ready { 1.0 } else { 0.0 };
    *a = (*a + self.cap_step[e] * f).min(cap);
} else {                           // rouge, y compris 0 < f <= EPS
    *a = a.fract();
    if *a >= 1.0 - EPS {           // reliquat 1 - delta : entier mal arrondi
        *a = 0.0;
    }
}
```

La même règle va dans la référence du test (b) (`reference`, pas 2, `EPS_RULE`). Ce changement est décidé APRÈS l'échec et doit être déclaré comme tel dans DEC-log, avec le résultat rouge d'origine (53 cas sur 423) et ce rapport. Ce n'est pas un assouplissement : la tolérance de 1e-9 s ne change pas, c'est la règle d'écoulement qui change, pour le moteur et pour la référence à la fois.

**Pourquoi la règle suffit.** Les seules discontinuités de la règle d'écoulement sont au nombre de trois : le choix vert ou rouge, `fract` au rouge, et le seuil 1 − EPS. Le correctif met un seuil explicite sur les deux premières. Le troisième en avait déjà un. Une différence d'ulp sur f ne peut plus alors changer un nombre de départs, sauf si le crédit exact tombe à 1e-9 près du seuil, ce qui est un cas de mesure nulle.

**Conservation.** Le correctif ne touche que le crédit `acc`. Les véhicules ne bougent que par les opérations de file. Dans la copie corrigée, avec `cargo test --release --no-fail-fast` :
- verts : tous les tests de conservation pas à pas (E1 borne, E2, E3, secteur, frontière), t2, truth, h1, E2, E3, E3b, E6, GA ;
- échecs attendus : les deux sondes de variante, qui comparent le moteur corrigé à l'ancienne règle ;
- échecs hors sujet : deux tests qui cherchent `pipeline/` et `data/` et sont absents de la copie (`options_b3_p1`, `fixture_alignee_sur_params_toml`) : artefacts de la copie, pas du correctif ;
- clippy propre.

Sur S2_go : 10 881 352 sorties au total avant comme après correctif, aucun coincé, aucun véhicule perdu ni créé. Seul effet de bord attendu : la capacité réelle d'une approche ne dépasse plus s·g aux cycles touchés.

## 2. Forme retenue : correctif par défaut, sans option

Raisons :
- (B) est un défaut, pas une convention : une option qui le garderait par défaut laisserait chaque run sans drapeau faux en silence ;
- l'AG du secteur (`ga_sector`, évaluation en mémoire, hors CLI) devrait porter le drapeau aussi ; un oubli recréerait les creux que l'optimiseur exploite ;
- deux chemins de code doublent les tests de vérité ;
- PM accepte le changement d'empreinte (ADR-013 p.9).

Coût en reproductibilité. Avec le correctif par défaut, un rejeu à HEAD ne redonne plus les empreintes historiques. Chaque rapport reste reproductible à son commit et à son binaire, qu'il cite tous :
- S2_go et GO v1 (`05b577f2…`, commit 0a55e52) ;
- GO v2 (binaire `9ed25b26…`) ;
- EXP-022 (binaire `e63a1e01…`) ;
- EXP-023 (journal `33833125…`) ;
- EXP-024.

Le contrôle d'ADR-010 p.41 (« S2_go redonne `05b577f2…` ») est remplacé par « S2_go redonne la nouvelle empreinte de référence ». L'ancienne est consignée à côté.

Avec une option, HEAD redonnerait les anciennes empreintes sans le drapeau, mais le moteur par défaut resterait défectueux, et `calib_report` devrait épingler le drapeau. Je ne la retiens pas.

## 3. Portée

### S2_go rejoué avec le correctif (copie, binaire `870f07a0…`, sortie scratchpad `valid_moteur_v2`)

- Nouvelle empreinte : `03a7563003275bbf314da3379588616f15fa45fae32dacbc8291a0bb295e499d`, identique à 20 fils (23,8 s de mur) et à 1 fil (4 min 30,7 s). Les 10 `bordure_s*.csv` sont identiques à ceux de `results/sim/S2_go/`, ce qui est attendu : la bordure est calculée avant la simulation.
- Ancienne empreinte, même commande, arbre actuel sans correctif : `05b577f2bc1cd56dabcc1e5442b9d3609c643c8805c5dcb03d5e0c6edcd2a034` (v1, § 2).
- Écart des débits, calculé ici sur 87 000 lignes (arête, heure, graine) :
  - par ligne : 0 véhicule sur 98,7 % des lignes, 1 véhicule sur 1 106 lignes, 2 véhicules sur 7 lignes ; médiane 0 ;
  - débit moyen sur 10 graines par (arête, heure) : écart maximal 1,0 véh/h (arête 32 à 11 h : 389,4 contre 388,4), p99 0,7, médiane 0 ; écart relatif maximal 0,40 % sur les arêtes-heures ≥ 100 véh/h, médiane 0 ;
  - somme du secteur par heure : écart de −0,013 % à +0,014 % de 6 h à 19 h (+0,36 % à 20 h, pendant la vidange) ;
  - coincés : 0 avant, 0 après ; temps perdu : écart maximal de 1 384 s sur une ligne (arête, heure, graine), p99 37 s.

### NO-GO v1 et v2

- **GO v1** : les critères portent sur les débits des séries (pire heure −42,4 %, contre un seuil à 10 % ; GEH < 5 à 19,4 %, contre un seuil à 55 %). Avec au plus 1 véh/h d'écart par arête-heure et ±0,014 % sur le secteur, le verdict ne peut pas basculer. Le chiffrage exact reste à faire par `calib_report` (§ 5, étape 3) : je ne l'ai pas lancé ici, pour ne lire aucune observation.
- **GO v2** : non rejoué (autres entrées). Le mécanisme et sa fréquence (0,043 % des départs dans le test) sont les mêmes ; une marge de −37,7 % contre 10 % ne peut pas être couverte. Raisonné, non mesuré.

### EXP-023 (Webster de l'AG) rejoué dans la copie, avant et après correctif

Test `exp023_ag_retrouve_webster`, 24 s de mur :

| | Y = 0,65 avant | Y = 0,65 après | Y = 0,75 avant | Y = 0,75 après |
|---|---|---|---|---|
| Cycle de l'AG (s) | 55,549 | 55,549 | 78,006 | 78,006 |
| Part de la phase 0 | 0,546 | 0,546 | 0,551 | 0,551 |
| Retard de l'AG (s) | 19,311 | 19,311 | 28,177 | 28,177 |
| Minimum du balayage (s), à C | 19,420 à 60 | 19,420 à 60 | 28,324 à **85** | 28,380 à **90** |
| Retard à C0, Webster (s) | 19,701 | 19,726 | 28,645 | 28,676 |
| W1 | 0,9944 | 0,9944 | 0,9948 | 0,9929 |

- Avant correctif, les valeurs publiées d'EXP-023 sont retrouvées.
- Après correctif, W1, W2 et W3 sont tenus. La fitness du meilleur individu est identique au bit près (1 824 016,91 véh·s) : **l'AG n'a pas exploité de minimum factice**.
- Le balayage, lui, en contenait un : le minimum à 85 s pour Y = 0,75 était un creux du défaut ; il passe à 90 s.
- EXP-023 reste valide. La réserve P4N3-R1 (« plan équivalent à Webster », pas « minimum trouvé ») est inchangée.

### Limite Webster (rapport E1 v2, § 2) avec le correctif

Sonde `zz_tableau_v2`, moteur corrigé : les colonnes du moteur égalent la colonne « corrigée ».
- C_min du moteur : φ = 0,15, Y = 0,5 : 76 s (110 s avant) ; φ = 0,3, Y = 0,7 : 114 s (102 s avant).
- Décalage de l'optimum à φ = 0,3 : +6 ; +18 ; +22 s.
- Retards à C0 modifiés de 0,08 s au plus.
La conclusion de la v1 est inchangée : écart au-dessus de la formule à φ < 1, mécanisme non démontré, réserve bloquante pour la porte de 4.1.

Attention : le test (b) et `zz_tableau_v2` donnent des C_min différents à φ = 0,15, Y = 0,5 (88 s contre 76 s). Ils ne définissent pas la moyenne de la même façon et la courbe est plate. Le rapport doit citer une seule définition, pondérée par les véhicules comme t2 (V2-R2).

## 4. Cible (b) après correctif

Copie corrigée, moteur et référence avec la règle du § 1 :
- `e1_webster_verite_du_code_reference_independante` **VERT** : 423 cas sur 423, écart maximal moteur-référence 0,000e0 s sur la moyenne et sur chaque véhicule, débits horaires égaux ;
- `e1_debit_sature_sur_un_nombre_entier_de_cycles` : VERT.

## 5. À rejouer après le correctif, dans cet ordre, avec critères d'acceptation

1. **Commit du correctif** (`sim.rs`, pas 2) et de la référence du test (b) portant la même règle, dans le même commit. DEC-log : règle, cause, échec d'origine (53 sur 423), déclaration « règle changée après échec ». Critères :
   - (b) vert sur les 423 cas × 30 graines à 1e-9 s, débits égaux ; (c) vert ;
   - `cargo test` complet vert, clippy et fmt propres ;
   - un test permanent ajouté : aucun véhicule ne quitte une arête à feux pendant un pas où f ≤ EPS (compte = 0 sur la grille du test (b)) ;
   - sondes : statiques globaux retirés ou tests sérialisés (V2-R3).
2. **S2_go rejoué à HEAD** (commande de `cmd_run_go.sh`, `provisional_v3`, `uturns_osm`). Critères :
   - empreinte identique à 1 fil et à 20 fils ; je l'attends à `03a75630…e499d` (obtenue ici sur la copie) ; tout autre résultat se justifie avant d'aller plus loin ;
   - 10 `bordure_s*.csv` identiques à `results/sim/S2_go/` ;
   - sorties totales 10 881 352, aucun coincé ;
   - ancienne (`05b577f2…`) et nouvelle empreinte consignées dans PERF.md, dans un ajout daté à ADR-010 p.41 et dans RESERVES.md (MOTEUR-R1).
   Puis les identités des options sur la nouvelle référence : E1 à l'identité, E3 avec le fichier synthétique, E2 au plafond de 10⁹ : même nouvelle empreinte.
3. **`calib_report` du GO v1 sur le S2_go corrigé**, mêmes entrées et mêmes séries que GO_provisoire_v1, jours de calage seuls. Critères :
   - publier, par heure de pointe, l'écart de la somme horaire et du GEH < 5 entre l'ancien et le nouveau run ;
   - aucun seuil, le verdict historique n'est pas réécrit ;
   - attendu : écart inférieur à l'IC des graines (± 0,1) ; s'il le dépasse, ou si le verdict bascule, le dire à PM en première ligne.
4. **EXP-023, partie A, rejouée avec le moteur corrigé** (`exp023_ag_retrouve_webster`). Critères de la fiche, inchangés : W1, W2, W3 sur les deux carrefours, et D (journal identique à 1 et 20 fils ; nouvelle empreinte du journal consignée à côté de `33833125…`). Attendu d'après la copie : tenus, même solution, W1 = 0,9944 et 0,9929.
5. **Tableau de limite Webster** (E1 v2 § 2) régénéré sur le moteur corrigé, avec une seule définition de la moyenne.
6. Ensuite seulement : runs v3 et toute optimisation (ADR-013 p.9).

GO v2 (EXP-025), EXP-022 et EXP-024 : pas de rejeu exigé ; leurs rapports restent vrais à leur binaire. Un rejeu du GO v2 « pour mémoire », sans verdict, est recommandé s'il ne coûte qu'un run.

## Synthèse

```
VERDICT : SIGNÉ AVEC RÉSERVES (correctif de MOTEUR-R1, règle du § 1, par défaut)
Bloquants (à corriger avant d'aller plus loin) :
- Étapes 1 et 2 du § 5 (correctif et référence commités, (b) vert, nouvelle empreinte de S2_go consignée)
  avant tout run v3 et toute optimisation.
Réserves (à documenter dans le mémoire) :
- V2-R1 : règle de référence changée après un échec ; déclaré, tolérance inchangée.
- V2-R2 : C_min selon la définition de la moyenne (courbes plates) ; une seule définition dans les rapports.
- V2-R3 : sondes non isolées (statiques globaux partagés entre tests parallèles).
- Effet du correctif sur les NO-GO : raisonné pour le GO v2, à mesurer pour le GO v1 (étape 3).
Vérifié par moi (commandes relancées, chiffres recalculés) :
- Test rouge (53 sur 423) et comptes des sondes (1 690 + 1 661 sur 7 758 243) reproduits.
- Copie corrigée : (b) 423 sur 423 à 0,0 s ; suite complète verte hors artefacts de la copie.
- S2_go corrigé : 03a75630… à 1 et 20 fils, bordure identique, écart ≤ 1 véh/h par arête-heure (moyenne des
  graines), sorties totales inchangées.
- EXP-023 avant et après : mêmes plans, même fitness ; minimum factice du balayage (85 s) identifié.
Questions qu'un jury poserait sur ce résultat :
- Vos véhicules partaient au rouge : combien de vos résultats antérieurs en portent la trace, et comment le
  savez-vous ?
- Pourquoi la référence du test a-t-elle changé après son échec ?
```
