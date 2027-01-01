# S10 validation v3 : troisième relecture, limitée, de la méthode du protocole v3 du GO final

1er janv. 2027, validator. Objet : `docs/reports/S10_protocole_go_v3_v3.md` (sur disque, non commité), avec `docs/decisions/ADR-013_decisions_methode_v3.md` (commit 66b6bc9) et `docs/reports/V3_moteur_validation_v1.md`.

Relecture limitée, comme annoncé dans S10_validation_v2 : N1 à N4, fidélité à ADR-013, § 9 confronté au code, précisions ajoutées par l'auteur. Aucun run, aucun test relancé (un test rouge non commité est dans l'arbre), aucune donnée tenue, aucun fichier verrouillé. J'ai fait un seul comptage (heures et classes, sans enveloppe) sur les stations et jours de calage admis par `splits_guard`, pour le point laissé « non compté » par l'auteur.

```
VERDICT : SIGNÉ AVEC RÉSERVES
```
Aucun bloquant. Les réserves ci-dessous se corrigent par la rédaction (règle 15) ou sont à suivre dans `docs/RESERVES.md`. Aucune ne change un chiffre ni une règle de calcul.

## 1. N1 à N4

| Point | Levé ? | Vérifié |
|---|---|---|
| N1 | **oui** | ADR-013 est daté du 1er janv. (commit 66b6bc9), avant la première étape sur données (§ 10.1 pt 3, le 5 janv.). Le tableau du § 15 donne décision, étape et date. La phrase du § 3.3 v2 est supprimée. Il n'y a plus de branche « sans décision ». ADR-013 (Conséquences) interdit qu'un ADR postérieur à son échéance change le principal. |
| N2 | **oui** | Conversion unique à φ divisé par ū si D est coupé, faite au gel candidat, sans recalcul (§ 3.2 pt 8, § 4.3). Le code l'admet : `network.rs` l. 142 ne refuse qu'un facteur non fini ou ≤ 0, donc un facteur supérieur à 1 passe. Contrôle de ū au gel (§ 6), avec la source des uvp définie dans les deux cas et un test à 1e-12. |
| N3 | **oui** | Une seule recopie au pt 7, après la coupe d'E4 et avant le gel candidat. Le fichier verrouillé n'est plus modifié ensuite. Les étiquettes de la lecture des tenues vont seulement dans la proposition et dans l'en-tête du rapport GO (§ 10.1 pt 7, § 10.4, § 12.3). |
| N4 | **oui** | A2, A3, τ_g, ρ_g et π_{g,h} portent sur les séries de calage seules. La conséquence pour les entrées observées est écrite et publiée avant le run (§ 5.2). « Avec bordure » est une sensibilité (§ 13). Comptage fait ici : dans le secteur noté, 28 séries de calage dont **22 estimables**, et 5 de bordure dont 3 estimables (total 25, comme annoncé ; le partage manquait au § 1). |

**Écart sur D5** (avant l'étape 7, pas avant le run GO) : **acceptable**. Aucun calcul du GO v3 n'en dépend. La proposition du § 10.5 est datée du 1er janv., avant tout calcul, et toute modification ultérieure sera déclarée « après lecture des résultats de Magenta ». Réserve S10-V3-R3 ci-dessous.

## 2. Fidélité à ADR-013
- **p.1 (D3)** : φ ≤ 1, pas de plancher, alerte et variante à 0,44 obligatoire (§ 3.2 pt 6, § 3.3, § 13) ✔.
- **p.2 (D4a)** : A0 principal, « sans A0 » en sensibilité ✔.
- **p.3 (D6)** : E4 coupé s'il n'est pas vert le 10 janv. au soir, avec la règle de N2 ✔.
- **p.4 (D7)** : 2RM à 0,5, variante à 0,3 ✔.
- **p.5 (D4b)** : au plus 2 passes correctives, ouvertes seulement sur V3a, V3b ou V3c (perte de véhicules ou blocage), ordre L1 puis L2, aucune lecture d'observation. V3d seul entraîne l'arrêt. C'est conforme à la lettre : le déterminisme n'est ni un blocage ni une perte ✔.
- **p.6 (D1)**, garde-fou du § 5.5 :
  - R_e sur la fenêtre, seuils 2 et 0,5 ✔ ;
  - contrôle de vraisemblance par la largeur (BD TOPO, voies portables à 2,50 m) et par la classe (ĉ_g), règle et verdicts écrits avant calcul ✔ ;
  - effet nul sur le calcul : c'est une lecture fidèle, l'ADR ne prévoit pas d'action ✔ ;
  - les entrées « invraisemblables » sont proposées en réserve ✔ ;
  - l'ajout du rapport horaire ne sert qu'au signalement : accepté.
  ρ_h et δ_I ne figurent pas en toutes lettres au p.6, mais la question D1 posée à PM (S10_protocole v2, § 15) les nommait : couverts par le « oui ».
- **p.7 (D2)** : la condition est reprise mot pour mot en tête du § 10.4 ; sortie en moyennes et agrégats par groupe ✔.
- **p.8 (D5)** : voir plus haut ✔.
- **p.9 (MOTEUR-R1)** : § 9.0, correctif dans la forme choisie par le validator, test de référence vert et commité, deux empreintes de S2_go, effet sur le GO v1, EXP-023 refait ✔. Une sur-contrainte est à clarifier (S10-V3-R1).
Rien d'omis. Seul ajout : la précision sur EXP-023 (S10-V3-R1).

## 3. § 9 confronté au code
- **E1** : `read_overrides` (`network.rs` l. 124-150) accepte un facteur > 0 fini et des voies ≥ 1 ✔.
- **E2** : `exit_caps.rs`. Colonnes `edge_id`, `hour` 0-23, `plafond_uvp_h`. Toutes les heures de départ sont exigées (h0 à h1 − 1), les heures de vidange sont prises si le fichier les couvre (l. 170-190). Donc « heures 6 à 20 » est exact pour la fenêtre 6 h + 14 h avec 1 h de vidange ✔.
- **E3** : `loops.rs`. Colonnes `q_file`, `d_eff_m`, `d_ramene`, `part_pleine` présentes ✔.
- **E6** : colonne `h_entree` présente (`border.rs`, test `e6_incidence.rs`) ✔.
- **Cible d'E1 (§ 9.2)** : (a) t2 inchangé à φ = 1 ; (b) vérité du code contre une référence discrète indépendante à 1e-9 s, plus le débit saturé sur un nombre entier de cycles, ce qui lève R-E1-2 ; (c) écart à la formule de Webster à φ < 1 publié comme limite, sans seuil. Conforme à V3_moteur_validation_v1 § 3. La règle 2 (Webster) n'est tenue qu'à φ = 1 : c'est écrit, et E1-R1 reste bloquante pour la porte de 4.1 ✔.
- **Tolérance d'E2 (§ 9.3)** : |t − t_prédit| ≤ dt + 1 sur (a − P), dérivée après l'échec, déclarée au DEC-log, échec d'origine conservé, aucune autre tolérance changée ✔.
- **Préalable MOTEUR-R1 (§ 9.0)** : il couvre tout run v3, `--border-only` et `--signals-audit` compris, ainsi que toute optimisation ✔. L'ancienne empreinte est citée en entier ✔.

## 4. Précisions de l'auteur (§ 16 pt 6)
- **Coupe d'E5 au 7 janv., avant C** : acceptée, nécessaire pour que le flux prévu reste le flux injecté.
- **Signalement horaire à P ≥ 25 véh/h** : accepté, information seule.
- **Arrêt sans passe si V3d échoue seul** : accepté, conforme à D4b.
- **C « marges seules » en sensibilité de calcul sans run** : accepté.
- **Heures 6 à 20 des plafonds** : acceptées, conformes au code.
- **`L_VOIE_MIN` = 2,50 m et largeur par sens** : acceptés. La règle est permissive (le plus de voies possible), ce qui rend T_largeur indulgent ; à dire dans S12.

## Réserves
- **S10-V3-R1 (rédaction, sans nouvelle relecture)** : le § 9.0 fait de EXP-023 (point 4) un préalable à **tout run v3**. ADR-013 p.9 n'impose « avant tout run v3 » qu'au test de référence ; EXP-023 est une tâche de l'optimizer, absente du calendrier du § 14. À écrire : les points 1 à 3 précèdent tout run v3 ; le point 4 précède toute optimisation. Sinon, l'inscrire au calendrier.
- **S10-V3-R2** : le correctif MOTEUR-R1 modifie à la fois le moteur et la référence « indépendante », après l'échec. La référence ne reçoit que la règle choisie par le validator. Son diff est publié au DEC-log. Tous les tests E1, E2, E3, E3b et E6 sont relancés verts sur le moteur corrigé avant le pt 3.
- **S10-V3-R3** : si l'ADR de D5 s'écarte du § 10.5, le transfert est publié selon les deux règles (proposition du 1er janv. et règle adoptée). Sinon le transfert ne peut pas être présenté comme fixé avant les résultats.
- **S10-V3-R4** : la définition de `largeur_de_chaussee` doit être sourcée avant le pt 6. Sinon les verdicts T_largeur et T_apriori portent « définition non sourcée ».
- **S10-V3-R5** : ajouter en première ligne du rapport GO la part du flux observé écrêtée aux entrées observées (conséquence de N4, § 5.2), et pas seulement la liste des cellules.
- **Restent ouvertes, sans changement** : S10-R1 et E1-R1 (porte de 4.1), S10-R4 (étape 7), AUD-R4 (jusqu'au gel candidat, levée « par construction » écrite), GO-V-B4, R-E3-1 à R-E3-4, P4-R-exitcaps (hors protocole).

## Ce qui peut démarrer dès la signature, et ce qui attend MOTEUR-R1
**Dès la signature, sans lecture de comptages ni run du moteur :**
- le correctif MOTEUR-R1 lui-même et son test de référence ;
- E5 et E4 (code et tests) ;
- P1 à P7 sur données synthétiques ;
- P1 appliqué à OSM (A0, règle des voies générales), avec la relecture des 10 ways par le validator ;
- la recherche de la définition de `largeur_de_chaussee`.

**Attend MOTEUR-R1 (§ 9.0 pts 1 à 3 faits et commités) :**
- `--border-only` et `--signals-audit` (pt 3), donc ū et les γ_e ;
- par l'ordre imposé, tous les estimateurs sur données réelles : A1 à A4, B, C (pts 4 à 6) ;
- tout run de configuration, gel ou passe ;
- la lecture des tenues et le run GO.
Toute optimisation attend en plus EXP-023 refait.

## Vérifié par moi
- ADR-013 relu en entier ; chaque point est retrouvé à son paragraphe.
- `network.rs` l. 124-150, `exit_caps.rs` l. 1-90 et 160-190, `loops.rs` (schémas l. 443 et 472) relus.
- Comptage : secteur noté, 28 séries de calage (22 estimables) et 5 de bordure (3 estimables).
- Cohérence interne : 15 heures de π par groupe (6 à 20) ; 16 runs de sensibilité (15 si D est coupé) ; 50 h-cœur inchangés.
- Non vérifié : tests relancés (interdit, arbre avec un test rouge) ; forme finale du correctif ; empreinte du fichier de splits (le hook la bloque) ; pages des sources.
