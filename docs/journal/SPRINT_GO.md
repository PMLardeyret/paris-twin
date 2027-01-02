# Sprint GO (prompt `[P-sprint-GO]` de PM, 28 déc.) — à relire après chaque /clear

**Objectif** : `docs/reports/GO_provisoire_v1.md` (somme horaire par heure de pointe sur la moyenne des jours de calage ; % GEH < 5 par station, heure, jour) au plus tard **lun. 4 janv.** ; version finale pour le 19 janv.

## Chemin critique (depuis PROGRAMME.md, phase 2)
| Ordre | Étape | Agent | validator | État |
|---|---|---|---|---|
| a | Demande : doublons retirés (B4i-V1), 14 jumelles sorties (ADR-010 p.15), libellé « 869 » (B4i-V3) | data-engineer | avec b | à faire |
| b | V-R2 : script de vérification « aucune station tenue » + empreintes | data-engineer | oui | à faire |
| c | 2.2 : flux de bordure observés (AUD-R1) | sim-engineer | oui | à faire |
| d1 | 2.1 : feux, référence synthétique (AUD-R2 d'abord) | sim-engineer | avec e | à faire |
| d2 | `calib_report` secteur : GEH par jour, somme par heure, 29 séries, 55 % / 10 % (AUD-B2, BB-R3, BB-R6) | calibration-scientist | avec f | à faire |
| e | Calage rapide de l'offre (2.6 ; AUD-R4) | calibration-scientist | oui | à faire |
| f | 2.8 : runs ≥ 10 graines, rapport | calibration-scientist | oui | à faire |

**Hors chemin** : 2.3 (a priori existant réutilisé, étiqueté, pour les entrées sans capteur), 2.5 (splits v3 déjà signés), 2.7 (itinéraires de la demande a priori), 2.4, Paris entier.

## Règles de la course
validator une fois par étape chiffrée ; réserve non bloquante = une ligne ; choix techniques au DEC-log ; arrêt seulement pour fichier verrouillé, dépendance, dépense, contradiction avec un critère annoncé ; run > 15 min : fiche EXPERIENCES, arrière-plan, journal (2 h au plus) ; chaque soir un résumé ≤ 10 lignes poussé ; un chiffre mauvais est livré avec son diagnostic.

## Journal
- 28 déc. : décisions consignées (ADR-010 p.14-15), CLAUDE.md redaté, étape a lancée.
- 28 déc. : a et b faits, non commités, validator à passer (`docs/reports/B4i_demande_v2.md` ; facteur 2,356, 501 stations, secteur 29 séries, vérification CONFORME).
- 28 déc. : a et b SIGNÉS AVEC RÉSERVES (B4i_validation_v2), V-R2 levée pour la base ; étape c (2.2) lancée.
- 28 déc. : c (2.2) refusée puis SIGNÉE AVEC RÉSERVES (S2_validation_v2) ; commande 2.8 dans S2_bordure_v2.md. Étape d1 (2.1) lancée.
- 28 déc. : d1 (2.1) fait, plans « référence synthétique A » (S2_feux_v1), validator avec e. Plancher piéton non appliqué (sans source) : à dire dans le rapport GO. d2 lancé.
- 28 déc. : d2 fait (`calib_report --go-secteur`, définitions figées avant tout chiffre réel ; commande f dans le compte rendu : --run results/sim/S2_go/edges_hourly.parquet, --report docs/reports/GO_provisoire_v1.md, --network network_paris_v12c_v3, --secteur-aretes secteur_magenta_score_v1.parquet, --secteur-stations au_moins_une, --go-secteur). e lancée.
- 28 déc. : e (2.6) fait, non commité, validator à passer (`docs/reports/S2_offre_v1.md`) : s = 1 800 non distingué (seul s × g/C mesurable) ; k_crit observé à 30 km/h 17 % [15-21] ; capacité du modèle dans le secteur (g/C réf. A 0,81) 1 460 véh/h/voie contre ~330 observé : AUD-R4 ramenée à ≥ 0,27, non levée ; risque sur le critère d'état.
- 28 déc. : e validée avec réserves ; S2E-B1 (params et plans non vérifiés par le verdict) à corriger avant f. f lancée avec la correction.
- 28 déc. : f fait, non commité, validator à passer. B1 corrigée. Run officiel `results/sim/S2_go` (10 graines, réf. A, params officiels), V-R2 CONFORME. **NO-GO** : somme −41,4 à −42,4 % par heure de pointe, GEH < 5 = 19,4 % ± 0,1. Offre non limitante (v/c max 0,56). M/C médian 0,54. 4 sensibilités sans verdict, aucune ne renverse. `docs/reports/GO_provisoire_v1.md`.
- 28 déc. : f faite et validée : NO-GO provisoire (GO_provisoire_v1). Arrêt : décisions de PM (séries, conséquence du NO-GO, 2.3).
- 28 déc. soir : [P-sprint-GO2] (ADR-010 p.16-20). Ordre : (1) décomposer le 0,54 (docs/reports/S3_deficit_v1.md, <= 20 lignes) ; (2) appliquer 27 séries + plancher piéton, puis corriger la cause dominante (2.4 / 2.3 / 2.7) ; (3) GO_provisoire_v2 au 8 janv., protocole gelé.
- 28 déc. : étape 1 SIGNÉE AVEC RÉSERVES (S3_deficit_v2) : levier (b) par 2.3, puis (a) ; v2 probablement NO-GO (environ 0,83). Étape 2 : 2.3 lancée.
- 28 déc. : 2.3 arrêtée (contrôle anti-robot sur le dépôt Mendeley, non contourné) : PM télécharge trips.gpkg et meta.json. En attendant : 27 séries (p.16) puis plancher piéton (p.19).
- 28 déc. : 27 séries appliquées (S4_27series_v1, règle K3_court ; demande e07fafc7, plans v2) ; non validé. Plancher piéton lancé ; validator ensuite sur les deux.
- 28 déc. : 27 séries + plancher signés (S4_validation_v1), S4-2 levée. ATTENTE PM : trips.gpkg et meta.json dans data/raw/synpop_idf_horl_balac_2021/ (SHA dans SOURCES.md). Ensuite : vérifier SHA, construire demand/a_priori_s3.parquet (2.3), validator, puis GO_provisoire_v2 (plans v3, demande e07fafc7 -> nouvelle).
- 28 déc. : [P-sprint-GO3] (ADR-010 p.21-23). Vague 1 en parallèle (fichiers disjoints) : data-engineer (Mendeley + 1559), calibration-scientist (audit offre + GO deux tests), sim-engineer (affectation statique). Vague 2 : 2.4 et 2.3, diagnostic du blocage Paris.
- 28 déc. : vague 1 et 2.4 livrées (S5_synpop, S5_1559, S5_offre_audit, S5_go_deux_tests, S5_affectation, S5_couches). Synpop : dépôt PM. Validator puis diagnostic du blocage.
- 28 déc. : GO3 refusé pour rejeu en l état (S5_validation_v1) ; blocage Paris diagnostiqué (S5_blocage_v1). ATTENTE PM : gel du protocole, BPR, synpop.
- 29 déc. : protocole GO v2 gelé (ADR-010 p.24-29). Préparation : couches sans Rivoli, bordure à l équilibre, validator. Run tenu jusqu au 4 janv. (attente synpop), puis lancé avec ou sans 2.3.
- 29 déc. : protocole signé (S6_validation_v2, commit e2c44c7). Le 4 janv. : run GO v2 selon S6_protocole_go_v2_v2 (nouveau protocole si synpop déposée avant), puis validator, rapport le 8 au plus tard.
- 29 déc. : capacité chiffrée (S7_capacite_v1, S7_validation_v1). Après le run GO v2 : remesurer les pistes sur la configuration v2.
- 29 déc. : mesures déclarées (S8_declaration_v1), plan B chiffré (S8_planB_eqasim_v1). Installation eqasim : accord PM requis. Run GO v2 le 4 janv. sans en dépendre.
- 29 déc. : PM : pas d'eqasim ; sans synpop au 1er janv., run du 4 sans 2.3 ; capteur à 40 m principal ; mesure partage du vert abandonnée (ADR-010 p.36-38, S8_declaration_v2). Prochaine action : run GO v2 le 4 janv.
- 29 déc. : PM corrige avant tout run : capteur au milieu de la rue en principal ; 20/40/80 m en sensibilités (ADR-010 p.39, second ajout au protocole).
- 30 déc. : ADR-010 p.40-42 ; S2_go identique avec nuit-29dec sans correctifs étape 4. Fusion après le run du 4 janv.
- 31 déc. : [P-sens] ADR-012. GO v2 lancé : NO-GO, signé avec réserves. Méthode v3 (S10_protocole_go_v3_v2) refusée deux fois (N1-N4) : attendre D1-D7 de PM (STATUS), puis v3 de la méthode et relecture des seuls N1-N4. nuit-29dec fusionnée (5686d40). sim-engineer : E6 puis E1. Reprise : STATUS.md, S10_validation_v2.md, S10 v2 § 9 et § 14.
- 1er janv. : E6 (1be6b2a) et E1 (614dbd3) codés ; Webster à φ = 0,3 en échec (E1-R1, bloquante). Suite : diagnostic de l'excès, puis E3 et E3b. Toujours en attente de D1-D7 (PM) pour la v3 de la méthode.
- 1er janv. (2) : diagnostic E1-R1 (68adb31) : cause non démontrée, hypothèse « premier départ du vert retardé de 1/s ». E3 et E3b non commencés (limite de tours) : relancés avec un agent neuf. À faire ensuite : finir la démonstration d'E1-R1 (référence indépendante à corriger), puis cible du test à revoir dans la v3 de la méthode.
- 1er janv. (3) : E3 (8a425bf) et E3b (9399296) codés, tous tests de vérité verts, S2_go identique. Suite : E2 (plafond des sorties), puis fin de la démonstration E1-R1, puis validator sur E6/E1/E3/E3b/E2 en une fois.
- 1er janv. (4) : E2 codé mais NON commité (un test de vérité rouge sur 2 cas ajoutés ; copie de sauvegarde dans .usine/e2_wip/) ; défaut trouvé dans ExitCaps de P4 (reliquat de crédit perdu). Suite : validator sur E6, E1, E3, E3b, E2 et E1-R1, en une fois.
- 1er janv. (5) : validator sur le moteur (V3_moteur_validation_v1) : E6, E1, E3 signés avec réserves ; E2 corrigé selon sa prescription et commité (da0e209) ; erratum EXP-021 (défaut ExitCaps de P4, non corrigé). Reste moteur : nouveau test E1 (référence discrète conservant s·g par cycle, 1e-9 s, note E1_webster_capacite_reduite_v2), puis E5 (si D1) et E4 (sauf D6). Méthode v3 : attendre D1-D7 de PM, puis intégrer N1-N4, la cible E1 et la tolérance E2.
- 1er janv. (6) : nouveau test E1 ROUGE (non commité, copie .usine/e1_wip/) : défaut d'arrondi prouvé dans l'écoulement aux feux (vert epsilon, départ au rouge), réserve MOTEUR-R1. Validator saisi pour trancher le correctif et sa forme (par défaut avec nouvelle empreinte de référence, ou option). Ensuite sim-engineer applique, puis rejeu S2_go pour mesurer l'effet.
- 1er janv. (7) : PM tranche D1-D7 et MOTEUR-R1 (ADR-013). Méthode v3 SIGNÉE AVEC RÉSERVES (S10_protocole_go_v3_v3, S10_validation_v3). Correctif MOTEUR-R1 : par défaut (V3_moteur_validation_v2), à appliquer dans l'ordre de son § 7 : (1) correctif + tests, (2) S2_go `03a75630…` attendu, (3) calib_report GO v1, (4) EXP-023, (5) tableau Webster régénéré, (6) runs v3.
- 1er janv. (8) : MOTEUR-R1 appliqué (8baa64e) ; S2_go : nouvelle empreinte `03a75630…` (8c0b252, EXP-026) ; GO v1 inchangé (MOTEUR_R1_effet_go_v1_v1) ; EXP-023 refait à l'identique (edfb162). Les étapes sur données du protocole v3 peuvent démarrer. Suite : modules pipeline P2-P4 sur données synthétiques (calibration-scientist), P1 (data-engineer), E5 et E4 (sim-engineer).
- 1er janv. (9) : P2 (feccf63, offre_v3) et P3 (6aded62, sorties_v3) codés, tests synthétiques verts, 7 choix littéraux au DEC-log (à relire par le validator au gel). Lacune signalée : le calcul de ū depuis l'incidence (§ 6) ne dit pas comment compter les trajets nés dans le secteur. Suite : P1 (data-engineer), E5 et E4 (sim-engineer), P4 à P7.
- 1er janv. (10) : P1 livré (b8127e5) : 1 192 arêtes de Paris perdent une voie, 58 sur 580 dans le secteur (= S7) ; 1 908 arêtes sans way dans l'extrait OSM (P1-R1). Suite : validator (10 ways d'A0, choix littéraux de P2 et P3, règle de ū) en parallèle de sim-engineer (E5) ; puis P4 ; puis § 10.1 pt 3 sur données.
- 2 janv. (1) : E5 codé (b452818), S2_go sans option = `03a75630…`. Relecture du pipeline : REFUSÉ pour le démarrage de A (V3_pipeline_validation_v1), deux bloquants : A0-B1 (voies à contresens, décision : corriger, règle au DEC-log et en ajout daté du protocole) et U-B2 (règle de ū inscrite mot pour mot, fermé). P2 et P3 conformes. Suite : data-engineer corrige P1 (fichier v2), validator relit ce fichier seul, puis P4 et l'outil de ū (calibration-scientist), puis E4.
- 2 janv. (2) : P1 v2 (ecc46c7) : 122 arêtes corrigées, secteur : 11886 seule. Validator : SIGNÉ AVEC RÉSERVES (V3_pipeline_validation_v2), A0-B1 et U-B2 levés ; l'écart 122 contre 107-109 était une erreur de sa v1. L'estimation A attend le § 10.1 pt 3 (bordure a priori, incidence, ū, audit des feux). En cours : outil de ū et P4 (calibration-scientist). À faire ensuite : bloc des uvp dans la proposition de paramètres (avant ū), pt 3, puis A.
- 2 janv. (3) : outil de ū (d8544d9) et P4 (144a78c) codés ; uvp proposées (659e0de). § 10.1 pt 3 ARRÊTÉ avant tout run : l'audit des feux ignore `--signal-plans` (plans reconstruits au lieu de refA). Décision : corriger le moteur (DEC-log), puis relancer le pt 3 en entier. En cours : validator sur l'outil de ū, E5 et P4 ; sim-engineer sur l'audit.
- 2 janv. (4) : validator sur ū, E5, P4 (V3_entrees_validation_v1) : outil de ū JUSTE (A peut s'en servir), E5 conforme ; C REFUSÉ, 2 bloquants : ENT-B1 (incohérence du texte du § 5.2 sur les départs nés sur une entrée ; ajout daté à signer par PM avant C, puis P4 corrigé et relu) et ENT-B2 (largeur de chaussée à sourcer ; literature-researcher lancé). A et B ne sont pas bloqués.
- 2 janv. (5) : audit des feux corrigé (153d0ec) : avec refA, 214 lignes sur 5 059 changent, sur les 92 nœuds du plan ; S2_go = `03a75630…` ; binaire `d9aafad7…`. Suite : pt 3 relancé en entier avec ce binaire ; rédaction de l'ajout au § 5.2 (ENT-B1) pour signature de PM.
- 2 janv. (6) : § 10.1 pt 3 fait (EXP-027, S11_apriori_v3_v1) : a priori identique à S6, ū = 0,968458566319, audit refA. Projet d'ajout au § 5.2 et § 5.5 (S10_ajout_entrees_v1) relu par le validator (V3_entrees_validation_v2) : 4 changements mot pour mot, v2 en cours, puis signature de PM. Suite : pt 4-5 (A et B, une seule exécution), P4 corrigé, E4.
