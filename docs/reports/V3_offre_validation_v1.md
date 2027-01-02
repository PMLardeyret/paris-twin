# V3 : relecture de l'offre v3 (§ 10.1 pts 3 à 5), v1

2 janv. 2027, validator. Objet : `S11_apriori_v3_v1.md` (pt 3) et `S11_offre_v3_v1.md` (pts 4 et 5, non commité), au regard de `S10_protocole_go_v3_v3.md` (§ 1, 3, 4, 6, 8, 10.1, ajout daté du 2 janv.) et de la décision du DEC-log du 2 janv. (relance de A). Aucun run du moteur ; ni `offre_v3` ni `sorties_v3` relancés ; aucun fichier suivi modifié. Tous les recalculs sont faits par du code écrit ici (scripts `p3.py` à `p9.py` dans `/tmp/claude-1000/s/207771993470/scratchpad/valid_offre/`), sans importer `offre_v3` ni `sorties_v3`. Lecture des comptages par `feux_reference.stations_admises` seulement (jours et stations de calage).

## VERDICT : SIGNÉ AVEC RÉSERVES

Aucun bloquant pour passer à C (pt 6), sous réserve que C lui-même soit débloqué (ENT-B1, ENT-B2). Tous les chiffres vérifiés de A et de B sont reproduits exactement.

### Bloquants
- Aucun.

### Réserves (à documenter ; à inscrire dans `docs/RESERVES.md`)
- **V3O-R1, « saturante » à faible k_crit (S10-R1, porte 4.1)** : 7 des 11 séries saturantes du secteur ont k_crit hors de 10-25 % (1324 : 3 ; 1309 : 5 ; 4947 : 7 ; 529 et 6208 : 9 ; 4980 : 47 ; 556 : 53). Pour 1324, 34 des 41 heures « congestionnées » (k ≥ k_crit + 5) sont sous 15 %, donc fluides selon les classes de la Ville ; seules 7 sont à k ≥ 15 %. Pour 1309 : 46 sur 76. Sur ces séries, c_s est plausiblement limité par la demande, et φ_e descend à 0,105 (529, arête 15670, γ = 1 par repli), 0,116 (1324) et 0,129 (1309) : environ 195 à 240 véh/h par voie. Calcul conforme au protocole signé ; changer la règle maintenant serait un choix après lecture (N1). À publier dans le rapport GO, et à lire avec S10-R1 (déjà bloquante pour 4.1). Calculé ici.
- **V3O-R2, seuil de l'alerte φ_g** : ADR-013 p.1 écrit « sous 0,44 » ; le protocole écrit « 800 ÷ 1 800 = 0,44 » ; le code (`PHI_ALERTE`, commit feccf63, 1er janv. 22 h 06, avant les données) prend 0,444444. φ_g(G1) = 0,441990 est dans la bande [0,44 ; 0,4444) où les deux lectures divergent : alerte avec la fraction, pas d'alerte avec 0,44 au pied de la lettre. La règle « valeur gardée, alerte, variante publiée » est appliquée avec la fraction : les 103 arêtes G1 sans série saturante portent 0,441990, l'alerte est levée, la variante 0,444444 est publiée (écart de 0,56 %, effet attendu négligeable). Le choix est antérieur aux données mais n'est déclaré nulle part : à écrire dans le rapport. Conséquence de rédaction : « 120 arêtes sur 580 ont φ < 0,44 » (S11_offre § 5) est faux tel qu'écrit ; c'est 120 sous 0,4444 et 17 sous 0,44.
- **V3O-R3, antériorité de la décision de relance** : la ligne du DEC-log (project-manager, 2 janv.) n'est pas commitée et le fichier a été écrit pour la dernière fois à 10 h 35 min 00 s, après la fin de la relance (10 h 30 min 28 s). L'antériorité de la décision n'est donc pas prouvable sur disque. Elle ne change pas le résultat : la condition posée (4 empreintes identiques) est vérifiable et remplie (ci-dessous). Écrire l'heure réelle.
- **V3O-R4, preuve d'étanchéité** : le § 1 demande, pour A et B, les deux empreintes (×3 hors admission, ×1,5 dans l'admission) citées. S11_offre ne les cite pas ; elles n'existent que comme tests synthétiques (`test_etancheite_du_split`, vert ici). Ma preuve sur données est la liste des séries et jours lus (ci-dessous), pas le test des empreintes. À citer ou à déclarer.
- **V3O-R5, τ_g sans IC** : τ_g, v_b et l'occupation critique ĉ_g × τ_g ÷ 3 600 sont publiés sans intervalle. Le § 3.4 n'en prescrit pas, mais ces chiffres servent à lever AUD-R4 et entreront dans le mémoire (règle 3).
- **V3P2-R1 (4842), effet mesuré** : 4842 (1 voie, censurée, x = 435,6 véh/h par voie) ne change pas ĉ(G2+G3) : 640,6 avec, sans, ou comptée à 3 voies. τ_G2 passe de 0,687186 à 0,692942 sans elle (+0,84 %). Poids 1 sur 118 dans π(G2+G3). Calculé ici. Réserve close sur A et B pour le chiffre, à garder pour le rapport.
- **Mineures** : 6 séries censurées ont ρ_s > 1 (455, 1137, 1299, 1906, 5596, 6580 ; n_cong de 1 à 6), artefact d'un quantile de classe sur peu d'heures, sans effet (ρ_g ne prend que des saturantes) ; `contigue` vaut faux pour toute série hors secteur (topologie du secteur seule), colonne à ne pas lire hors secteur ; G3 pour l'occupation critique combine τ de G3 et ĉ de G2+G3 (publié tel quel).
- **AUDIT-R1 (réponse)** : voir pt 6 ; rien n'est touché au sens de la réserve. Constat à garder : S5 et S7 prennent sur les 92 nœuds le plan du run (`feux_secteur_refA_v1`) et le plan reconstruit ailleurs ; ces γ-là diffèrent de ceux de l'audit reconstruit de 0,118 en médiane (de −0,322 à +0,411, 191 approches sur 214 au-delà de 0,05), ce qui montre que confondre les deux audits aurait compté.

## Vérifié par moi

### 1. Cinq séries refaites, puis un groupe entier (pt 4)
- Tirage : `numpy.random.default_rng(20270103)` (graine du validator), un tirage par catégorie, sur mes propres statuts : saturante hors secteur (120 candidates), censurée non suspecte hors secteur (207), estimable non suspecte du secteur (20), suspecte hors secteur (14), plus 4842. Tirées : 821, 4366, 556, 4633, 4842.
- Recalcul complet (enveloppe, c_s, k_crit, statut, n_cong, jours, NF_nuit, ρ_s, τ_s, bootstrap par jours 500 tirages avec la graine [20270102, série]) : **égal au fichier publié sur tous les champs** pour les 5 séries.

| Série | Groupe, voies | Statut | c_s (IC 95 %) | k_crit % (IC) | n_cong, jours | NF_nuit | τ_s |
|---|---|---|---|---|---|---|---|
| 821 | G1, 2 | saturante | 792,5 (782,7-887,0) | 11 (7-29) | 38, 26 | 0 | 0,4781 |
| 4366 | G1, 2 (50 km/h, hors population) | censurée | 374,95 (349,9-376,0) | 15 (7-15) | 7, 5 | 0 | 1,2270 |
| 556 | G2, 2 (secteur, non homogène) | saturante | 1019,2 (879,2-1047,0) | 53 (13-61) | 138, 10 | 0,0308 | 1,2221 |
| 4633 | G3, 1 | censurée (suspecte) | 700,6 (647,0-795,0) | 29 (9-29) | 65, 9 | 0,0766 | aucune |
| 4842 | G2, 1 | censurée | 435,6 (366,6-445,0) | 15 (7-15) | 11, 5 | 0 | 0,5243 |

  Contrôle de graine : avec une autre graine (99), les bornes d'IC de c_s bougent d'au plus 23 véh/h (556), les bornes hautes ne bougent pas. 556 est saturante avec exactement 10 jours, au seuil `J_CONG_MIN`.
- Au-delà des 5 : A1 refait (sans bootstrap) sur les **489 séries** : 0 écart sur n h, NF_nuit, statut, c_s, k_crit, n_cong, jours, ρ_s, τ_s, voies, homogène, groupe, secteur, suspecte. Statuts G1 75, 116, 78 ; G2 49, 86, 29 ; G3 7, 31, 18 ; 16 suspectes ; 187 sur 364 hors 10-25 % (89 dans la population) : conformes au rapport.
- Groupe entier, Kaplan-Meier refait : population 186 séries, identique à `pop_classe`. Effectifs G1 68 (32 événements), G2 93 (38), G3 25 (7).
  - **Fusion** : G3 a 25 < 30 séries et 7 < 10 événements ; G2+G3 = 118 (45) passe ; G1 passe. La règle écrite (« sinon G3 est fusionné avec G2 ») est appliquée sans choix. G3 était attendu à 29 avant A0 et exclusions ; la fusion serait intervenue de toute façon (7 événements).
  - G1 : ĉ = 593,3, IC 508,6-670,4 (2 000 tirages, graine [20270102, 1000], 0 sans médiane), médiane des saturantes 470,9 ; G2+G3 : 640,6, IC 575,0-702,2, 1 sans médiane, 396,8. γ̄ = 0,722222 dans les deux groupes (45 et 143 approches à feux du secteur). **φ_G1 = 0,441990 ; φ_G2+G3 = 0,477227.** Identiques au JSON.
  - τ_g (médiane des τ_s) : G1 0,713084 (65) ; G2 0,687186 (91) ; G3 0,801797 (25) ; v_b 27,77, 28,81, 24,69 km/h ; sans τ_s : 319, 1163, 1949, 5550, 5690. Occupation critique : **11,75 %, 12,23 %, 14,27 %**, toutes dans 10-18 % (AUD-R4 levable au gel candidat, avec T3bis).
- A2 refait : 28 chaînes contiguës ; cas 12, 2, 4, 4, 0, 0 ; seule différence d'étiquette entre topologie du secteur et de Paris : 550 (non estimable). Les 580 arêtes : φ, γ, série porteuse identiques à 0 près ; capacités recalculées identiques ; aucune arête à φ brut > 1 ; aucune réclamée par deux séries. Surcharges : `lanes` = `voies_gen`, `capacity_factor` = φ (D actif) ; 59 arêtes où `voies_gen` ≠ `lanes`.

### 2. Relance de A
- SHA-256 des 4 Parquet de `data/processed/offre_v3_run1_interrompu/` et de la relance : identiques (series 67feed98…76a3, aretes 516c4966…4a23, surcharges ed2e2b8b…78a3, boucles 69c2925b…2322).
- Chronologie sur disque : écriture de l'exécution 1 à 10 h 28 min 27 s ; déplacement à 10 h 29 min 23,60 s, atime de chaque fichier à 10 h 29 min 23,60 s (une seule lecture, compatible avec le calcul des empreintes et rien d'autre) ; relance écrite à 10 h 30 min 28 s ; code `offre_v3.py` inchangé depuis 09 h 32 (commit d8544d9), arbre de `pipeline` propre hors `entrees_v3.py`. `offre_v3_classes.json` n'a été écrit que par la relance (l'erreur survient avant l'écriture) : je l'ai recalculé moi-même (pt 1), identique.
- **Conformité au § 3.2 pt 8** : oui sur le fond. Même code, mêmes entrées, même graine, sorties identiques à l'octet, rien lu entre les deux : c'est une seule estimation exécutée deux fois, pas un second calcul qui aurait pu changer un φ. Réserve V3O-R3 sur la date de la décision.

### 3. pt 3 (a priori, audit, ū)
- ū recalculé depuis `incidence.parquet` par la règle de l'ajout daté pt 1 (toutes sources, h_entree 6 à 19 inclus, 10 graines, rapport des sommes, fractions exactes) : **0,968458566319**, N_c identiques (total 10 535 523). Moyenne des rapports par graine, pour mémoire : 0,968458569598 (la règle ne la prend pas). Classes de l'incidence : exactement les 6 de la table ; aucune ligne hors fenêtre ; toutes les arêtes de l'incidence sont dans le secteur simulé.
- Variante « bordure, une fois » : 0,970637886901, Σ = 509 432 = Σ `reserve` des 10 bilans (heures 6 à 19, et toutes heures : même total) ; égalité aussi **cellule par cellule** (graine, entrée, heure) : 0 écart sur 5 320. Part née sur une entrée : 14 630 ÷ 524 062 = 0,027917, 1897 : 0,4188 (recalculés).
- Audit : 5 059 approches, 2 126 plans ; 214 lignes sur les 92 nœuds refA, toutes appariées à `feux_secteur_refA_v3` (phase, vert, cycle égaux, 214 sur 214) ; les 42 lignes refA sans approche sont des phases à `edge_id` nul (piétons). Hors refA, la colonne `green_share` est identique (écart maximal 0) à celle de l'audit reconstruit `signals_audit_v12c_refC_v1` (4a34469a…). Binaire copié : d9aafad7…cd39, égal au rapport ; 153d0ec est bien ancêtre de 43e53a0 ; le journal de l'audit porte « 92 plan(s) reference_synthetique_A remplacent les plans reconstruits ».
- Fichiers a priori contre `results/sim/S6_bordure_v2` : les 10 bilans, les 10 affectations discrètes et le flux d'équilibre sont identiques ; `affectation_statique.json` ne diffère que par `heures/*/secs` et `mur_s` ; la provenance que par le bloc `incidence`.

### 4. B
- Recalcul complet des 570 lignes : C_e, source, p, q̃ et niveau, π, ρ, plafond en véh/h et `plafond_uvp_h` = ū × plafond : écart maximal 2,3e-13. Une seule sortie observée : 21185, série 4980 (chaîne 21184, 21185, « feu dans la chaîne »), C_e = 359,35 = c_s ; p de 0,0345 (7 h) à 0,7931 (16 h), p = 0 à 6 h ; q̃ par tranche à 6 et 7 h, à l'heure de 8 à 20 h ; réduction maximale 0,3277 (12 h) ; 13 alertes, toutes sur 21185. Conforme au § 4.1 (seuil 30 %, ≥ 20 jours, ≥ 5 valeurs, replis dans l'ordre).
- Règle de classe : effectifs (séries avec `k`, séries de ρ) G1 68 et 22, G2 93 et 24, G3 25 et 2 ; G3 fusionné par la règle ; ρ_G1 = 0,754710 (22), ρ_G2+G3 = 0,740663 (26) ; π identiques à 3e-17 ; réduction maximale 0,0325. Aucun plafond > C_e.
- Lisible par le moteur (règles de `ExitCapsFile::read`, `new` et `build`, relues dans `exit_caps.rs`, sans lancer le moteur) : colonnes Int64, Int64, Float64 sans nul ; 38 arêtes, toutes de rôle `sortie` ou `entree_sortie` ; heures 0-23 ; 15 heures (6 à 20) par arête, donc les heures de départs 6 à 19 exigées par `build` pour `--start-h 6 --hours 14`, et 20 pour la vidange ; aucun doublon ; plafonds finis et ≥ 0. Séries-heures imposées : 14 (7 à 20 h), dont 5 de pointe sur 135 cellules.

### 5. Étanchéité
- Lu par A et par B (même filtre) : 486 413 heures, **422 séries avec données sur 489**, **62 jours** ; liste complète dans `lus_A.json` du dossier de travail. Intersection avec les tenues : 0 ; hors score : 0 ; bordure : 0 ; jumelles des tenues : 0 ; séries hors des stations de calage de `splits_guard.calage_scope` : 0 ; jours hors du lot de calage : 0. Les 489 séries publiées sont toutes de lot « calage ». Empreinte du fichier de splits inscrite par A : 0f93cc6a…c8b4.
- Tests relancés : `test_offre_v3`, `test_sorties_v3`, `test_ubar_v3`, `test_verif_fuite_split` : 46 verts.

### 6. AUDIT-R1
- Cherché dans `docs/reports`, `results`, `tools`, `pipeline` : toute commande ou journal qui combine `--signals-audit` et `--signal-plans`. Un seul journal d'audit porte des plans externes : `results/sim/V3_apriori/audit_feux/run.log` (10 h 17, binaire corrigé).
- S5 (`S5_offre_audit_v1`, `tools/s5_audit_offre.py`) : audit lancé **sans** `--signal-plans` (CSV 4a34469a…, « plans reconstruits ») ; sur les 92 nœuds, γ est pris dans le plan du run (`feux_secteur_refA_v1`), pas dans l'audit. Non touché.
- S7 (`S7_capacite_v1`) : reprend le g/C de contrôle de S5. Non touché.
- H9 (`tools/h9_capacite.py`) : réimplémente `SignalTable::reconstruct`, sans la CLI ni plan externe. Non touché. H10 : audit sans `--signal-plans`. Non touché.
- S4 (`S4_plancher_v1`) : dit que la CLI « s'arrête après l'audit, avant de lire `--signal-plans` » ; aucun γ n'y est lu. S2 (`S2_feux_v1`) : audit sans plans externes.
- Conclusion : aucun γ antérieur n'a été lu sur un audit « avec plans externes » de l'ancien binaire. AUDIT-R1 peut être close sur ce point.

### Chiffres recalculés au hasard (en plus de ce qui précède)
h-cœur 0,035 (60,43 + 60,12 + 4,18 s CPU) ; « 32 arêtes portées par une série, 548 par la classe » ; « 6 non estimables du secteur, n h 0, 141, 22 » ; « 30 séries avec un tirage non estimable » ; π(G2+G3, 12 h) = 0,1071 ; « 59 arêtes voies_gen ≠ lanes » ; 78 lignes de boucles sur 28 séries. Tous exacts.

## Questions qu'un jury poserait
1. Une série « saturante » dont 34 heures congestionnées sur 41 sont fluides au sens de la Ville (1324) : comment appelez-vous capacité ce qui est peut-être la demande maximale observée ?
2. φ_e = 0,105 sur une arête à 3 voies : quelle physique explique 195 véh/h par voie à saturation, et le moteur n'y crée-t-il pas une congestion artificielle dès que la demande simulée dépasse l'observée ?
3. γ̄ = 0,7222 dans les deux groupes vient du plan de référence synthétique : si la vraie part de vert diffère, φ_g absorbe l'erreur ; le gain d'un plan optimisé n'est-il pas alors mal attribué ?
4. Votre alerte à 0,44 tombe sur 0,4420 : avec le seuil écrit dans l'ADR, il n'y aurait pas d'alerte. Qui a choisi la fraction, et quand ?
5. Kaplan-Meier suppose une censure non informative ; or les rues à forte capacité saturent moins. De combien ĉ_g peut-il être biaisé, et dans quel sens ?
6. Pourquoi aucun intervalle sur τ_g, alors que l'occupation critique qui lève AUD-R4 en dépend ?
7. A a tourné deux fois : qu'est-ce qui prouve qu'aucun résultat de la première exécution n'a guidé la seconde ?
