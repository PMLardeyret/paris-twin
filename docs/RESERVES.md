# Réserves ouvertes des rapports de validation

**Règle : `/gate` refuse la porte si une réserve bloquante est ouverte** (statut « gelée » : réserve d'un chantier en pause, hors porte tant qu'il n'est pas repris) (ADR-007, règle 19). Toute réserve émise par `validator` entre ici ; elle en sort quand un rapport postérieur la lève (date dans « Levée le », puis ligne retirée à la mise à jour suivante).

État au 24 nov. 2026. Sources : rapports `docs/reports/*validation*`. Une réserve levée par un rapport postérieur n'est pas listée. « Bloquante » reprend le verdict du validator, « non » à défaut. Portes : P1 = Porte 1 (29 nov.) ; GO/NO-GO = 22 déc. ; P3 = Porte 3 ; P4 = Porte 4 (`docs/PROGRAMME.md`).

| Id | Date | Rapport | Objet | Bloquante (oui / non) | Porte | Levée le |
|---|---|---|---|---|---|---|
| R-001 | 24 nov. | P_chiffres_validation_v1 §1 | Run B v3/v4 mort sans `fin` ni `erreur` (machine éveillée) : décision P1-P10 point 2 non remplie, aucun run B valide | gelée (PM, 24 nov. : N2/N3 en pause, ADR-007 ; non bloquante pour la Porte 1) | Reprise de N2/N3 après le GO / NO-GO (avant toute conclusion sur N2 v2) | |
| R-002 | 24 nov. | P_chiffres_validation_v1 §2 | `N3_runs_depart5h_v2.md` modifié alors que v3 est commité (règle 10) : revenir sur v2, reporter dans le v4 | oui | Avant le prochain commit | 26 nov. (P1_reserves_validation_v1 ; reste : P1-N0) |
| R-003 | 24 nov. | P_chiffres_validation_v1 §4 | P3 REFUSÉ : deux bases de demande mélangées (39de0b82 et 8f18e323). Chiffres corrects : entrants 8 h ÷9,98, internes ×4,8. Un v2 revalidé est requis | oui | Avant toute citation de P3 | |
| R-004 | 21 nov. | L1_L4_H11_validation_v1 | L3 REFUSÉ, parqué (M1, branche `l3-a-lever`) | oui | P3 (Porte 3), si L3 est repris | |
| R-005 | 24 nov. | P_chiffres_validation_v1 §2 | INFRA : ligne P4 « < 0,05 h-cœur » fausse (0,094 ; 0,13-0,16 avec témoins). Le fichier affiche déjà 0,09 / 0,13-0,16 : à re-vérifier | non | Avant commit | 24 nov. (INFRA corrigé : 0,09 ; 0,13-0,16) |
| R-006 | 24 nov. | P_chiffres_validation_v1 §2 | PERF : témoin secteur « 6,2 s par heure » non comparable (inclut demande et routage) ; P4 run 1 non reproductible | non | Avant commit | |
| R-007 | 24 nov. | P_chiffres_validation_v1 §3 | P2 : seuil de détection de veille à rendre relatif (v3 : 121 s pour l'heure 10) ; § 3 doit noter la mort de v3 et v4 (P2 v2) | non | Avant de dater une veille avec `progress.jsonl` | |
| R-008 | 24 nov. | P_chiffres_validation_v1 §4 | `p3.py` dans un scratchpad temporaire : à versionner dans `tools/` | non | Avec le v2 de P3 | |
| R-009 | 24 nov. | P_chiffres_validation_v1 §5 | P4 : « 4,2 % » à corriger en 5,2 % (3 918 / 75 565) ; binaire P4 seulement dans un scratchpad : rejouer `_bis`, retrouver Parquet `9abc080a` | non | Au commit du moteur | |
| R-010 | 24 nov. | P_chiffres_validation_v1 §6 | O5 v2 : « 1 arête chacune » faux (1 : 7 stations ; 2 : 19 ; 3 : 9 ; 4 : 6 ; 5 : 2 ; 9 : 1) | non | P1 | |
| R-011 | 24 nov. | P_chiffres_validation_v1 §7 | `engine/cli/src/frozen.rs` et `progress.rs` non suivis : à ajouter au commit | non | Au commit du moteur | |
| R-012 | 23 nov. | N3_validation_v1 R2, R7 | Sens « entrant » ambigu (~8 %) ; entrants 8 h non homogènes entre rapports | non | GO/NO-GO | |
| R-013 | 23 nov. | N3_validation_v1 R3 | Anneau « propagé, non dissous » | non | GO/NO-GO | |
| R-014 | 23 nov. | N3_validation_v1 R4, R5 | Attribution causale à N1 sur 1 graine ; pas de dispersion, run A hors plage M5 | non | P3 | |
| R-015 | 23 nov. | N3_validation_v1 R6 | O1 mal posée ; tranchée en partie par PM (P1-P10 point 1 : coincés inclut les rotations, pas de somme) | non | P3 | |
| R-016 | 23 nov. | N3_validation_v1 R8 | Coût de N1 confondu ; 30 s = défaut codé ; déterminisme de A non vérifié | non | P3 | |
| R-017 | 22 nov. | N2v2_validation_v1 R1, R3 | Volume d'échange non identifié ; ampleur incomplète | non | P3 | |
| R-018 | 22 nov. | N2v2_validation_v1 R2 | Groupe « milieu » dégradé de 15 points | non | P3 | |
| R-019 | 22 nov. | N2v2_validation_v1 R4, R5 | Pré-enregistrement de λ non prouvable ; `--sans-aa` étiqueté | non | P3 | |
| R-020 | 22 nov. | N2v2_validation_v1 R6 | Constantes de travail absentes de `params_proposal.toml` | non | P3 | |
| R-021 | 22 nov. | N2v2_validation_v1 R7, R9 | Hypothèse « tout-ou-rien » non testée ; prévision par station = moyenne des arêtes | non | P3 | |
| R-022 | 22 nov. | N2v2_validation_v1 R8 | `ruff format` échoue sur 3 fichiers (une partie corrigée par le commit 8150c5d, reste non vérifié) | non | P1 | 9 déc. (PORTE1_validation_v1 : `ruff format --check` code 0, 248 fichiers) |
| R-023 | 22 nov. | N1_validation_v1 R1, R2, R3 | « Bloquée depuis 30 s » mesure l'immobilité rouge compris ; fermeture d'anneau testée à l'instant t seulement ; rouges franchis | non | P3 | |
| R-024 | 22 nov. | N1_validation_v1 R5 | 30 s = constante sans source, absente de `params.toml` ; sensibilité 15/60 s avant tout résultat du mémoire | non | P3 | |
| R-025 | 22 nov. | N1_validation_v1 R6, R7, R8 | Anneau non dissous ; temps +11 à 25 % ; 1 graine, demande contaminée | non | P3 | |
| R-026 | 20 nov. | P1_validation_v1 B1 (reformulé) | Indicateur « coincés » : remplacé par G1(b), coincés cumulés ÷ injectés cumulés ; point 4 du verdict à réexaminer | oui | P3 (avant tout verdict sur la convergence) | |
| R-027 | 20 nov. | P1_validation_v1 R1-R9 | Convergence 2 % peut-être inatteignable ; Waze jour-à-jour ; p_guided = 1 hors plage ; flux ChaCha corrélés sans `--demand-seed` ; autres | non | P3 | |
| R-028 | 20 nov. | P1G_validation_v1 | Départ à froid ; fuite T1 contaminée ; anneau de 2 arêtes à 30 300 s non élucidé | non | P3 | |
| R-029 | 20 nov. | G8_validation_v1 | `params_proposal` : SOURCE circulaire, `p_guided_baseline`, `max_iterations` | non | P3 | |
| R-030 | 21 nov. | H_validation_v1 H1 | Scripts H1 en scratchpad, « non démontré » | non | Avant tout rapport destiné au mémoire | |
| R-031 | 21 nov. | H_validation_v1 H5 | G2 / G6 / G5b : rien installé ni téléchargé | non | GO/NO-GO (G6 si EXP-2) | |
| R-032 | 21 nov. | H_validation_v1 H6 | Libellés « 7-8 h » ambigus ; `min_storage_veh` absent ; seul `provisional.parquet` accepté ; `--force` écrase un rapport versionné ; `drain_h` non utilisé | non | Avant tout rapport destiné au mémoire | |
| R-033 | 21 nov. | H8_validation_v2 | Chemin de table figé par `CARGO_MANIFEST_DIR` ; `uturns_isolated_edges` à documenter ; runs H8 v1-v3 non rejoués avec la table v4 ; 15 reconnexions minimales par inclusion seulement | non | P3 | |
| R-034 | 21 nov. | H9_validation_v1 R2, R3 | Unité = arc OSM (pseudo-réplication) ; « non déclenché » ≠ capacité validée | non | P3 | |
| R-035 | 21 nov. | K1_H10_K3_V12c_validation_v2 K3 | « Minimum 609 h » ; 1 945/1 398 contre 1 934/1 387 non réconciliés | non | P1 | |
| R-036 | 21 nov. | K1_H10_K3_V12c_validation_v2 V1.2c | `intersections.parquet` non régénérable ; 31 `noeud_interne` non branchés ; voies BD TOPO possiblement surestimées | non | GO/NO-GO (feux du secteur) | |
| R-037 | 21 nov. | K1_H10_K3_V12c_validation_v2 K1, H10 | Sources K1 « à vérifier », garde = heuristique ; audit H10 sans puissance | non | P3 | |
| R-038 | 21 nov. | L1_L4_H11_validation_v1 L1, L2 | Lecture « OSM+1 » (v3 décidée M2) ; 43/31 violations usable ⇒ `usable_sensibilite` | non | P3 | |
| R-039 | 21 nov. | L1_L4_H11_validation_v1 L4 | 19 « À VÉRIFIER » restants dans `params_proposal` (M3_sources : 4 confirmées, 3 différentes, 12 non trouvées) | non | P3 (literature-researcher avant la Porte 3) | |
| R-040 | 21 nov. | V1.6-V1.7_validation_v1 R | R1-R12 restants non levés explicitement (R11 : ADR-005 §3 non amendé ; R12 : frontière figée approchée) | non | P3 | |
| R-041 | 20 nov. | V1.6-ctrl_validation_v3 A | Trou de 636 paires de stations consécutives ; débit moyen par pli +29 % ; aucun jour de validation en février et septembre | non | P3 | |
| R-042 | 20 nov. | V1.6-ctrl_validation_v3 D | Texte du Parquet « domicile-travail » à changer à la reconstruction | non | Prochaine reconstruction de la demande | |
| R-044 | 24 nov. | ADR008_splits_v1 | Règle A : fuites tenues/visibles hors fenêtre (12 stations, 27 paires < 200 m en v1) et 2 tenues sur 3 déjà vues par N2 v2 / N3 ; splits non signables | oui | GO / NO-GO (décision PM : options a, b, c de l'ADR-008) | 26 nov. (ADR-008 signé, 432b0e1 ; P1_reserves_validation_v1) |
| R-045 | 24 nov. | ADR003_fiche_secteur_v2 | Fiche secteur et définition des arêtes de bordure non contre-vérifiées par le validator (réserve de PM) ; `verif_fuite_split.py` à étendre (attend 2 plis tenus), `calib_report` ne sait pas exclure la bordure. **26 nov. : fiche v3 et exclusion de la bordure validées (P1_reserves_validation_v1) ; reste ouvert : extension de `verif_fuite_split.py` aux 4 plis tenus (4, 7, 13, 14)** | non | étape 7 | |
| R-046 | 24 nov. | ADR008_validation_v1 B1, B2 | Splits v2 non rejoués (hook) ; le vérificateur ne recalcule pas la règle A (indépendance partielle) | **CLOSE 24 nov. (3)** : rejeu par PM (v2) puis par le validator (v3, SHA 0f93cc6a…c8b4), règle A recalculée par un code distinct | non | — | |
| R-047 | 24 nov. | ADR008_validation_v1 R1, R2 | 2 tenues du secteur étaient du calage dans le fichier signé (correction de demande V1.6/M4/H11 non prouvée sans elles) ; 1 a une jumelle K3 visible, 1 est à 49 m d'une visible | **CLOSE 24 nov. (3)** : décision PM, une seule tenue propre ; vérifié (validation_v2) | non | — | |
| V-R1 | 24 nov. | ADR008_validation_v2 | Chiffres de l'ADR périmés par R-047 (35/37, 7 175/7 585, 3 stations, 615) | non | corrigé 24 nov. (3), rédaction | |
| V-R2 | 24 nov. | ADR008_validation_v2 | « Jamais vue » : la demande V1.6 a utilisé les 869 stations ; prouver que le modèle final ne dérive pas de V1.6 | **non bloquante pour la Porte 1 ; bloquante avant la tâche 2.8** (décision PM 24 nov. 4). Condition : la demande du modèle final ne réutilise ni la demande V1.6 ni son facteur ; correction uniquement sur les stations de calage | tâche 2.8 | 28 déc. (B4i_validation_v2 ; demande c1755d40 seule) |
| V-R3 | 24 nov. | ADR008_validation_v2 | 205 h-capteurs nominal ; les 41 jours hors calage incluent les 20 de réserve (à dire dans le mémoire) | non | étape 7 | |
| V-R4 | 24 nov. | ADR008_validation_v2 | 2 échecs du vérificateur hérités du split du 21 nov. (paire 188/209 m) ; 12 tenues liées par K3 : un module sur base v1 doit les exclure | non | étape 7 | |
| V-R5 | 24 nov. | ADR008_validation_v2 | Contrôle 5 du vérificateur vide en v3 : ne pas le citer comme preuve d'indépendance | non | — | |
| R-048 | 24 nov. | ADR008_validation_v1 R3-R9 | Bordure sans filtre `observe` ; arêtes traversantes ; validation conditionnelle aux entrées ; fiche (b) 3 vs 46 ; `fiche_secteur_3` mal décrit ; test `plis_hors_score` ; renvoi ADR-008 vers v1 | non | P1 | 26 nov. (R3-R8, P1_reserves_validation_v1 ; R9 = P1-N7, à PM) |
| P1-N0 | 26 nov. | P1_reserves_validation_v1 | `N3_runs_depart5h_v4.md` l. 7 et 10 contredisent son en-tête (veille « non vérifiée », « probable ») ; rédaction, à dire dans un v5 si cité | non | Avant toute citation de N3 | |
| P1-N1 | 26 nov. | P1_reserves_validation_v1 | Entrées du secteur : 38 par géométrie, 40 par `network_nodes` (bordure 10 → 11) ; le mode secteur du moteur doit reprendre la définition de la fiche ou re-mesurer | non | tâche 2.2 | 28 déc. (S2_validation_v2) |
| P1-N2 | 26 nov. | P1_reserves_validation_v1 | `splits_guard` lit la bordure par libellé ; un 2e pli mal libellé serait ignoré ; clé explicite `stations.plis_bordure` à décider par PM au prochain fichier de splits | non | prochain fichier de splits | |
| P1-N3 | 26 nov. | P1_reserves_validation_v1 | ADR-008 § 3 se contredit (41 jours / 21 jours) ; base spatiale 1 × 41 × 5 = 205 lit les jours de réserve (105 sur les 21 jours) : amendement de PM | non | avant tout chiffre de validation spatiale | 26 nov. (ADR-008 corrigé sur instruction de PM : 21 jours, base spatiale 105 h-capteurs ; fiche v3 l. 59 dit encore 205, à corriger dans sa v4) |
| P1-N4 | 26 nov. | P1_reserves_validation_v1 | 728/126 = effectifs du fichier de splits ; bases notables effectives 520 calage / 114 tenues / 10 bordure / 6 hors score : publier la base effective | non | étape 7 | |
| P1-N5 | 26 nov. | P1_reserves_validation_v1 | `splits_guard` ne restreint pas aux 21 jours de validation ; `score_stations("tenues")` non branché | non | étape 7 | |
| P1-N6 | 26 nov. | P1_reserves_validation_v1 | Procédure : le producteur a contourné un blocage de `guard-bash` en lisant le fichier de splits avec Read (règle DEC-log du 24 nov.) ; à ratifier ou sanctionner par PM | non | Porte 1 (décision PM) | 26 nov. (ratifiée une fois par PM ; règles dans DEC-log) |
| P1-N7 | 26 nov. | ADR008_validation_v1 R9 | ADR-008 § Conséquences renvoie à `ADR008_splits_v1` au lieu de v3 : correction par PM | non | rédaction | 26 nov. (renvoi vers ADR008_splits_v3 ajouté) |
| R-043 | 19 nov. | V1_diag_validation_v2 V1-V6 | Preuves `results/` non versionnées | non | Avant tout rapport destiné au mémoire | |
| PORTE1-R1 | 9 déc. | PORTE1_validation_v1 | Tests de vérité sur la fixture `params_v1.json` (temps perdu 4 s), pas sur `data/params.toml` (5 s) : Webster et capacité non prouvés avec les valeurs verrouillées | non | Avant la tâche 2.1 | 28 déc. (PORTE1R1_validation_v1) |
| PORTE1-R2 | 9 déc. | PORTE1_validation_v1 | Occupation critique vérifiée seulement à 70 km/h (0,141) ; 0,198 à 50 km/h, 0,330 à 30 km/h, hors plage 10-18 % : seuils d'état de trafic et critère « ≥ 2/3 » en dépendent | non | Avant le calage du secteur (tâche 2.5) | |
| PORTE1-R3 | 9 déc. | PORTE1_validation_v1 | ADR-003 § Conséquences et ADR-007 annexe A (l. 45) décrivent encore l'option B ; rédaction, à corriger par PM | non | rédaction | 28 déc. (ADR-010 point 12) |
| PORTE1-R5 | 9 déc. | PORTE1_validation_v1 | `ADR003_fiche_secteur_v3.md` l. 59 : 205 h-capteurs au lieu de 105 ; pas de v4 | non | Avant la signature de la fiche (tâche 2.5) | |
| PORTE1-R6 | 9 déc. | PORTE1_validation_v1 | Conservation et absence de blocage prouvées sur grille 8 × 8 seulement ; tests Paris ignorés ; anneaux Paris ouverts (R-013, R-025) | non | Avant tout résultat Paris entier | |
| PORTE1-R7 | 9 déc. | PORTE1_validation_v1 | t1 : trajets non routables non bornés (departed + unroutable = 14 000 seulement) | non | — | |
| AUD-B1 | 28 déc. | AUDIT_2026-12-28_v1 | Programme périmé : GO / NO-GO du 22 déc. passé sans ADR (ADR-009 proposé) | oui | Avant toute tâche 2.x | 28 déc. (ADR-009) |
| AUD-B2 | 28 déc. | AUDIT_2026-12-28_v1 | Définitions des critères du GO / NO-GO non fixées (unité GEH, agrégation, jours, graines) | oui | Avant la tâche 2.8 | |
| AUD-B4i | 28 déc. | AUDIT_2026-12-28_v1 | `calib_report` refuse de tourner : stats de demande « contaminées » (V-R2) | oui | Avant la tâche 2.8 | 28 déc. (B4i_validation_v1, sur son objet ; 2.8 reste fermée par B4i-V1 à V3) |
| AUD-R1 | 28 déc. | AUDIT_2026-12-28_v1 | `--sector-edges` n'injecte pas les flux de bordure observés : tâche 2.2 à développer | oui | GO / NO-GO | 28 déc. (S2_validation_v2) |
| AUD-R2 | 28 déc. | AUDIT_2026-12-28_v1 | Secteur : 83 plans de feux (moteur) contre 75 carrefours (fiche) | non | Avant la tâche 2.1 | |
| AUD-R4 | 28 déc. | AUDIT_2026-12-28_v1 | Secteur à 30 km/h : occupation critique du modèle 0,33 (aggrave PORTE1-R2) | oui | Avant le gel candidat du GO v3 (requalifiée le 31 déc., S10_validation_v2 : ne bloque plus l'estimation A) | |
| AUD-R5 | 28 déc. | AUDIT_2026-12-28_v1 | `data/processed`, `demand`, `results` non versionnés, sans manifeste de hashes | non | GO / NO-GO | |
| BB-R1 | 28 déc. | B3B4_validation_v1 | ADR-008 : « 37 stations, ≤ 34 séries » faux ; 29 (ou 27) séries, validation temporelle 3 045 (ou 2 835) h-capteurs | oui | GO / NO-GO (ADR-009) | 28 déc. (ADR-009 point 5) |
| BB-R2 | 28 déc. | B3B4_validation_v1 | 33 paires de doublons entre stations tenues, comptées double | oui | Étape 7 | |
| BB-R3 | 28 déc. | B3B4_validation_v1 | Somme du secteur : agrégation non arrêtée ; 2 arêtes hors secteur incluses | non | Avant la tâche 2.8 | |
| BB-R6 | 28 déc. | B3B4_validation_v1 | `check_k3` ne date pas les paires ; `web_export` passe à v3 ; `--network` par défaut sur l'ancien réseau | non | Avant la tâche 2.8 | |
| R1-V1 | 28 déc. | PORTE1R1_validation_v1 | t5 : surcharge testée à un pas d'une rupture, réponse non monotone ; non-régression seulement | non | — | |
| R1-V2 | 28 déc. | PORTE1R1_validation_v1 | Balayage du 18 nov. remplacé par une conversion à V/C constant ; ADR requis pour généraliser | non | — | |
| R1-V3 | 28 déc. | PORTE1R1_validation_v1 | `webster_formule_et_plan` recalcule avec la formule du code ; borne basse du cycle non testée | non | — | |
| R1-V4 | 28 déc. | PORTE1R1_validation_v1 | Comparaison de la fixture à l'export sautée en CI | non | — | |
| R1-V5 | 28 déc. | PORTE1R1_validation_v1 | V/C nominal 0,88 pour une borne 0,9 | non | — | |
| R1-V6 | 28 déc. | PORTE1R1_validation_v1 | Commentaire « FIXTURE : 4.0 » périmé dans le fichier des paramètres (correction par PM) | non | rédaction | |
| B4i-V1 | 28 déc. | B4i_validation_v1 | Demande : doublons comptés (219 séries, 167 groupes K3), contraire à ADR-002 ; dédupliquer fait passer le facteur de 2,438 à 2,333 | oui | Avant la tâche 2.8 | 28 déc. (B4i_validation_v2) |
| B4i-V2 | 28 déc. | B4i_validation_v1 | 14 stations de calage à séries identiques à 12 tenues notées (8 autres liées à 8 hors score) : ADR de PM | oui | Avant la tâche 2.8 | 28 déc. (B4i_validation_v2) |
| B4i-V3 | 28 déc. | B4i_validation_v1 | `calib_report` écrit en dur « V1.6 calée sur 869 stations » | oui | Avant la tâche 2.8 | 28 déc. (B4i_validation_v2) |
| B4i-R1 à R6 | 28 déc. | B4i_validation_v1 | Traçabilité de la demande (pas de `trips_sha256`, même `source`), demandes dérivées à régénérer, bordure dans le facteur | non | Avant la tâche 2.8 | |
| B4i-W2 | 28 déc. | B4i_validation_v2 | Les 12 séries jumelles des tenues sortent des deux côtés (calage et test) | non | Étape 7 | |
| B4i-W3 | 28 déc. | B4i_validation_v2 | K3 compare les séries tenues sur les jours de calage pour exclure : à écrire dans le mémoire | non | rédaction | |
| B4i-W4 | 28 déc. | B4i_validation_v2 | Jumelles de hors score gardées, dont 3 dans le secteur | non | Avant la tâche 2.8 | |
| B4i-W5 | 28 déc. | B4i_validation_v2 | Flux de bordure et demandes dérivées hors de la preuve V-R2 : même test de brouillage requis | oui | Avant la tâche 2.8 | 28 déc. (S2_validation_v2) |
| B4i-W6 à W8 | 28 déc. | B4i_validation_v2 | Run à lier à la demande (`lie_au_run`), fichier d'arêtes du secteur à citer avec empreinte, sorties de `calib_report` hors `--report` | non | Avant la tâche 2.8 | |
| S2-1 | 28 déc. | S2_validation_v2 | Règle de bordure fixée au DEC-log sans ADR : à ratifier par PM | non | GO / NO-GO | |
| S2-2 | 28 déc. | S2_validation_v2 | 8 des 29 stations de calage à 3 arêtes au plus en aval d'une entrée imposée : à rapporter à part | non | Avant la tâche 2.8 | |
| S2-3 | 28 déc. | S2_validation_v2 | Flux intérieur ignoré aux entrées observées ; fourche Magenta (double compte possible) | non | Avant la tâche 2.8 | |
| S2-4 | 28 déc. | S2_validation_v2 | Réutilisation de tronçons a priori (87 % sur Oberkampf) ; capacité jamais atteinte | non | — | |
| S2-5 | 28 déc. | S2_validation_v2 | Grands axes sans capteur restés a priori (2.3 hors chemin) | non | GO / NO-GO | |
| S2E-B1 | 28 déc. | S2_validation_e_v1 | Le verdict GO ne vérifie ni les paramètres du run ni les plans de feux | oui | Avant la tâche 2.8 | corrigée le 28 déc. (`go_motifs_sensibilite`, tests `test_b1_*`), levée à confirmer par le validator de f |
| S2E-R1 | 28 déc. | S2_validation_e_v1 | Offre du secteur non limitante : g/C médian 0,81, capacité 2,1 à 8,3 fois l'observé ; le GO provisoire juge surtout la demande | non | GO / NO-GO final | |
| S2E-R2 à R8 | 28 déc. | S2_validation_e_v1 | Circularité faible des verts, chiffre « 1,6 à 4,4 » faux dans S2_offre_v1, essais à ne pas confronter, fenêtre non contrôlée, M/C à vérifier par série | non | Avant la tâche 2.8 | R5, R6 traitées par B1 ; R8 contrôlée dans GO_provisoire_v1 (aucune série à sens opposés) ; à confirmer par le validator |
| GO-R1 | 28 déc. | GO_provisoire_v1 (calibration-scientist) | Série 6743 sans aucune heure de pointe utilisable sur les jours de calage (28 séries mesurées sur 29) ; 1306 et 1308 de même C (413,87, 6 jours) : même mesure portée deux fois ? | non | GO / NO-GO final | |
| GO-V-B1 | 28 déc. | GO_validation_v1 | Stations 1306 et 1308 identiques (144 h sur 144) non reliées par K3, toutes deux notées (contraire à ADR-002) | oui | Avant tout nouveau chiffre GO | 28 déc. (ADR-010 p.16 : 1308, copie de 1306, sort des séries notées ; 27 séries ; levée inscrite le 29 déc. sur V6-B3, S6_validation_v1) |
| GO-V-B2 | 28 déc. | GO_validation_v1 | Série 6743 sans donnée sur les jours de calage : 28 séries mesurées pour 29 annoncées (ADR-009 p.5) ; décision de PM | oui | Avant tout nouveau chiffre GO | 28 déc. (ADR-010 p.16, décision PM : 6743 sort du score, 27 séries, garde-fou `go_series` ; levée inscrite le 29 déc. sur V6-B3, S6_validation_v1) |
| GO-V-B3 | 28 déc. | GO_validation_v1 | Texte type faux dans le rapport généré ; corrigé le 28 déc., non relu par le validator | non | GO / NO-GO final | |
| GO-V-B4 | 28 déc. | GO_validation_v1 | Le test juge la demande alors que PROGRAMME dit « juger le moteur » ; NO-GO sans conséquence définie ; décision de PM | oui | GO / NO-GO final | |
| GO-R | 28 déc. | GO_validation_v1 | Options moteur non contrôlées par le verdict ; incertitude d'appariement (~5 pts sur la somme) | non | GO / NO-GO final | |
| S3-1 | 28 déc. | S3_validation_v2 | Couches manquantes : amplitude dépendante des sites (Rivoli fermée aux voitures) ; non bornée | non | GO / NO-GO final | |
| S3-2 | 28 déc. | S3_validation_v2 | 34 % (répartition) est une borne haute : part journalière comparée à une part de pointe | non | GO / NO-GO final | |
| S3-3 | 28 déc. | S3_validation_v2 | Appariement de la station 1559 sur 21615 plausible, non prouvé (environ 4 % de l'écart) | non | Avant GO v2 | |
| S3-4 | 28 déc. | S3_validation_v2 | Run moteur Paris entier en blocage complet avec la demande de calage | oui | Avant la tâche 4.2 | |
| S4-1 | 28 déc. | S4_27series_v1 | K3_court : représentant inchangé (statut, puis plus petit iu_ac) ; groupe 375/376 : 375 (16 h de calage) garde la série, 376 (1 018 h) sort de la demande | non | GO / NO-GO final | |
| S4-2 | 28 déc. | S4_27series_v1 | Demande non déterministe : ±1 trajet entre deux reconstructions à la même graine (sommes dépendant de l'ordre des fils). Corrigée (sommes sur valeurs triées, q en Float64) ; production e07fafc7 inchangée | oui | Avant GO v2 | 28 déc. (validator, relecture de la correction) |
| S4-3 | 28 déc. | S4_27series_v1 | Plans `feux_secteur_refA_v2` (03cf5a6a…) produits, mais `FEUX_GO_SHA256` de `calib_report` épingle encore v1 (be83478f…) : un run avec les plans v2 sera classé SENSIBILITÉ tant que l'épingle n'est pas changée après signature | non | Avant GO v2 | 28 déc. (caduque, S4_validation_v1 : épingle v3) |
| S4P-1 | 28 déc. | S4_plancher_v1 | Plancher piéton = dérivation (IISR art. 110 C ne donne que 6 s et 1 m/s) ; L = largeur de chaussée BD TOPO sans refuge, branches de sortie non comptées, 3 phases sans largeur (nœuds 3574, 5103, 11329) sans plancher ; 4 autres phases ont un plancher calculé avec une arête traversée sans largeur (nœuds 44/1, 3437/0, 4307/0, 7992/0 ; rapport validator S4_validation_v1) | non | GO / NO-GO final | |
| S4P-2 | 28 déc. | S4_plancher_v1 | `FEUX_GO_SHA256` épinglé sur v3 avant signature du validator ; `tools/go_diagnostic.py` pointait v1 par défaut (passé à v3 le 28 déc. ; épingle signée par S4_validation_v1) | non | Avant GO v2 | 28 déc. (S4_validation_v1) |
| S5-B1 | 28 déc. | S5_validation_v1 | Itinéraires : résultat nul de l'affectation non concluant (coût inerte, capacité trop haute, demande basse) | non | GO / NO-GO final | |
| S5-B2 | 28 déc. | S5_validation_v1 | Protocole du GO v2 non gelé (plan, couches, itinéraires) | oui | Avant GO v2 | non levée par S6_validation_v1 (V6-B1, V6-B2) ; corrections du 29 déc. (S6_protocole_go_v2_v2), levée à confirmer par le validator |
| S5-B3 | 28 déc. | S5_validation_v1 | Coefficients BPR non signés : interdits dans un chiffre GO | oui | Avant GO v2 | 29 déc. (S6_validation_v1 ; signés ADR-010 p.25) |
| S5-B4 | 28 déc. | S5_validation_v1 | Proposition de GO en deux tests non signable en l'état (bande TAG, sélection, seuil réseau, occupation à la boucle) | oui | Avant signature | 29 déc. (caduque : ADR-010 p.27, un seul test de GO ; fermée sur V6-B3, S6_validation_v1) |
| S5-R | 28 déc. | S5_validation_v1 | Débit apparent non capacité (boucle en file) ; « toujours fluide » bat le critère des états ; classe non lue par le moteur ; Rivoli | non | GO / NO-GO final | |
| V6-B1 | 29 déc. | S6_validation_v1 | Le verdict GO ne contrôle ni la demande, ni l'affectation (α, β), ni le nombre de graines, ni `drain_h` ; `--demande` lève l'épingle implicite | oui | Avant GO v2 | corrigée le 29 déc. (`go_motifs_sensibilite`, épingles `GO_DEMANDE_SHA256`, `GO_BPR_*`, `GO_GRAINES_MIN`, `GO_DRAIN_H` ; tests `test_b1_*`, `test_v6b1_*`), levée à confirmer par le validator |
| V6-B2 | 29 déc. | S6_validation_v1 | Comparaison des états (p.27) sans métrique, périmètre ni occupation définis | oui | Avant GO v2 | corrigée le 29 déc. (S6_protocole_go_v2_v2 § 1bis ; `calib_report.etats_information`, tests `test_v6b2_*`), levée à confirmer par le validator |
| V6-B3 | 29 déc. | S6_validation_v1 | GO-V-B1, GO-V-B2 sans levée inscrite ; S5-B4 caduque | oui | Avant GO v2 | corrigée le 29 déc. (lignes GO-V-B1, GO-V-B2, S5-B3, S5-B4 ci-dessus), levée à confirmer par le validator |
| V6-R1 | 29 déc. | S6_validation_v1 | « Voué à l'échec » contredit par S5-R2 (« toujours fluide » 76,2 % > 2/3) : l'échec porte sur les heures non fluides | non | GO / NO-GO final | formulation corrigée dans S6_protocole_go_v2_v2 |
| V6-R2 | 29 déc. | S6_validation_v1 | Réponse à la condition p.24 à ratifier par PM ; citation précisée (19 arêtes `lanes` > OSM avant V1.2c ; BD TOPO ≠ OSM sur 31 des 75) | non | GO / NO-GO final | |
| V6-R3 | 29 déc. | S6_validation_v1 | BPR hors `params.toml` ; texte par défaut de `--bpr-source` du moteur dit « NON signées » | non | GO / NO-GO final | |
| V6-R4 | 29 déc. | S6_validation_v1 | `verif_demande_tenues` accepte `bordure_seule` pour tout run (`calib_report` exige `termine`) | non | GO / NO-GO final | |
| V6-R5 | 29 déc. | S6_validation_v1 | Contrôle de reproduction de la bordure sans commande ni conséquence ; SHA tronqués ; commit non cité | non | Avant GO v2 | traité dans S6_protocole_go_v2_v2 § 2, § 4bis, à confirmer par le validator |
| V6-R6 | 29 déc. | S6_validation_v1 | Stations de bordure : 7 au vérificateur, 6 transmises, non expliqué | non | Avant GO v2 | expliqué dans S6_protocole_go_v2_v2 § 6, à confirmer par le validator |
| V6-R7 | 29 déc. | S6_validation_v1 | S3-3 (1559) encore ouverte (voir S5_1559_v1) | non | GO / NO-GO final | |
| V6-R8 | 29 déc. | S6_validation_v1 | « Rien n'est commité » faux (protocole commité en 57bcfdf) | non | Avant GO v2 | corrigé dans S6_protocole_go_v2_v2 |
| V7-R1 | 29 déc. | S6_validation_v2 | Options moteur hors motifs de sensibilité ; à vérifier dans la provenance au relu du run | non | Relu GO v2 | levée le 31 déc. (GO_v2_validation_v1) |
| V7-R2 | 29 déc. | S6_validation_v2 | États simulés = occupation moyenne d'arête, biais à la baisse ; à dire dans le mémoire | non | Mémoire | |
| S7-R | 29 déc. | S7_validation_v1 | Parts de capacité = bornes conditionnées à la demande provisoire ; remesurer sur la configuration v2 avant tout v3 (R1-R10) | non | Avant gel v3 | |
| S9-R1 | 29 déc. | S9_validation_v1 | Outil d'incertitude non utilisable en frontière figée : le tirage ne touche pas les entrées de la zone (phrase du rapport corrigée) | oui, pour tout usage en frontière figée | Phase 4 | |
| S9-R2 | 29 déc. | S9_validation_v1 | R2-R6 : biais de +2,1 % sur le cas de test non signalé, variabilité jour à jour non couverte, effectif utile 5, pas d'IC sur différences appariées, bout en bout sauté en CI | non | Mémoire / Phase 4 | |
| P4N3-R1 | 30 déc. | P4N3_validation_v1 | Test de Webster : W1 et W2 peu discriminants, preuve sur W3 ; dire « plan équivalent à Webster », pas « minimum trouvé » (R1-R6, R8) | non | Mémoire / Phase 4 | |
| P4N3-R7 | 30 déc. | P4N3_validation_v1 | Secteur : 3 graines pour 368 gènes ; réévaluer sur ≥ 10 graines hors échantillon avec IC 95 % | oui, pour tout résultat interprétable de l'AG | Phase 4 | |
| GOV2-R1 | 31 déc. | GO_v2_validation_v1 | `proxy_stock` retiré du rapport GO v2 (règle de chaîne fausse, script hors dépôt) ; à refaire par la boucle virtuelle du protocole v3 | non | GO final | |
| GOV2-R2 | 31 déc. | GO_v2_validation_v1 | Journaliser chaque commande du prochain GO (V-R2, calib_report, contrôle de bordure) ; mentions en dur de `calib_report.py` (l. 170 et 2688) à corriger avant le GO final | non | GO final | |
| S10-N | 31 déc. | S10_validation_v2 | Méthode v3 : N1 (échéance par décision de PM), N2 (règle si D est coupé), N3 (une seule recopie des constantes), N4 (population de A3 : calage seul) | oui | Signature de la méthode v3 | |
| S10-R1 | 31 déc. | S10_validation_v1 | La capacité calée confond goulot local et blocage aval : l'optimiseur attribuera le gain au vert local | oui | Porte de 4.1 | |
| S10-R4 | 31 déc. | S10_validation_v1 | Écrire ce qui passe tel quel à Concorde-Opéra et ce qui serait recalé | oui | Étape 7 | |
| E1-R1 | 1er janv. | sim-engineer (614dbd3), à relire par le validator | Test de vérité « Webster à φ = 0,3 » d'E1 en ÉCHEC, livré tel quel (`#[ignore]`, hors CI) : retard(C0) / minimum = 1,14 à 1,16 (seuil 1,05) ; la formule de Webster donne elle-même 1,07 à 1,09 à 540 véh/h/voie ; 7 à 8 points du moteur inexpliqués | oui | Gel candidat du GO v3 (usage d'E1 à capacité réduite) | diagnostic du 1er janv. (E1_webster_capacite_reduite_v1) : cause NON démontrée ; exclus : pas de temps, arrondis, vert perdu, arrivées ; le débit est juste (+0,3 à +0,5 %), l'excès porte sur le retard (+3 à +5 s à φ = 0,3, +12 à +17 s à φ = 0,15) ; hypothèse : premier départ du vert retardé d'un intervalle 1/s |
