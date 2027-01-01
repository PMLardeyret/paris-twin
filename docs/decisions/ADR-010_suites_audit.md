# ADR-010 — Suites techniques et publication de l'audit du 28 déc.

- **Statut : DÉCIDÉ par PM le 28 déc. 2026** (réponse écrite en session), consigné par le project-manager.

## Contexte
Liste d'approbation issue de `docs/reports/AUDIT_2026-12-28_v1.md`, points 7 à 13 ; les points 1 à 6 sont dans ADR-009.

## Décisions
7. Corriger les 2 tests de vérité pour 5 s de temps perdu. **Condition** : la nouvelle tolérance de t5 est justifiée par le calcul, pas ajustée pour passer ; le validator l'écrit explicitement.
8. `serde_json` mis à jour (≥ 1.0.157), version **exacte** épinglée, publiée il y a plus de 14 jours.
9. `filelock` mis à jour en 4.3.0 **sous réserve** : éditeur habituel (tox-dev), pas un homonyme ; même règle des 14 jours.
10. Hook pre-commit activé après le point 9 (`unzip` : installé par PM).
11. Demande a priori régénérée **sans les stations tenues à l'écart** (réserve V-R2), après copie de l'ancien fichier en `provisional_v1.parquet` avec son empreinte.
12. Mentions du relevé terrain barrées et datées dans ADR-003 et ADR-007 annexe A, sans suppression.
13. Push de 77e7361 après vérification (`git show --stat`, gitleaks, aucune donnée personnelle ajoutée).

**Mémoire des agents** : non commitée ; `.claude/agent-memory/` ajouté à `.gitignore` et sauvegardé sur le NAS.

## Décisions du sprint GO (PM, 28 déc., prompt `[P-sprint-GO]`)
14. Somme horaire : écart **par heure de pointe, sur la moyenne des jours de calage** (précise ADR-009 point 3).
15. Les **14 stations de calage jumelles des 12 stations tenues** (B4i-V2) sortent du calage.

## Décisions après le GO provisoire (PM, 28 déc. soir, prompt `[P-sprint-GO2]`)
16. **27 séries notées** au lieu de 29 (6743 sans donnée en calage, 1308 copie de 1306) ; amende ADR-009 point 5.
17. Conséquence d'un NO-GO : secteur à frontière figée conservé, **à condition** que le repli n'annonce des gains que si la demande du secteur atteint les niveaux observés **et** que des carrefours saturent en pointe ; sinon le résultat est présenté comme une limite.
18. **Tâche 2.3 autorisée**, après vérification de la licence.
19. **Plancher piéton réglementaire** appliqué aux plans de référence **et** aux contraintes de l'optimiseur.
20. **Règle de bordure S2 ratifiée** (entrées observées au flux observé, bornées par la capacité).

Plan : étape 1, décomposition du déficit (avant 2.3) ; étape 2, correction par la cause dominante (2.4 couches, repris avant le GO ; 2.3 ; 2.7) ; étape 3, **même test, critères et protocole gelés** : `GO_provisoire_v2.md` au plus tard le ven. 8 janv., final le 19 janv.

## Décisions `[P-sprint-GO3]` (PM, 28 déc.)
21. Population synthétique (DOI 10.17632/p3v8zmps2w.1) : récupération par l'API publique de Mendeley Data autorisée, seulement si l'URL de téléchargement est sur data.mendeley.com ; empreinte contrôlée, lecture par GDAL, rien n'est exécuté.
22. GO v2 du 8 janv. : trois leviers en parallèle — (a) tâche 2.4, composition centrale 2022 des sites les plus proches du secteur (licence : usage recherche, Ville citée, limite « 2022 » documentée) ; (b) tâche 2.3 ; (c) **affectation statique à l'équilibre sur Paris entier** (MSA ou Frank-Wolfe, temps croissant avec le débit selon la capacité) pour les flux d'entrée a priori, à la place du plus court chemin à vide.
23. Avant le rejeu : audit de l'offre (états observés contre v/c simulé) et proposition de GO en deux tests (**proposition seulement** : aucun critère ne change sans signature).

## Gel du GO v2 (PM, 29 déc.)
24. **Protocole gelé** : mêmes seuils, 27 séries, jours de calage, ≥ 10 graines, plans avec plancher piéton (`feux_secteur_refA_v3`), bordure observée figée, couches en composition centrale.
25. **BPR α = 0,15, β = 4 : signés** (affectation statique à l'équilibre pour les flux a priori).
26. **Composition : calcul principal SANS Rivoli** (site fermé aux voitures, composition atypique), variante AVEC publiée.
27. **Un seul test de GO.** États du trafic (observé contre simulé) rapportés à côté, **à titre d'information, déclarés à l'avance**. Repli en cas de NO-GO inchangé (p. 14 et 17).
28. Blocage de Paris : report après le 19 janv. ; début de correction le **20 janv.**, budget d'une semaine au plus (nécessaire au rejeu Paris entier en phase 4).
29. Population synthétique : PM dépose les fichiers dès que possible ; sans eux, test sans 2.3, dit dans le rapport.

**Condition du p. 24, réponse (project-manager, 29 déc.) : aucune cause à la fois chiffrée et sourcée** de la capacité excessive (S5_offre_audit_v1, S2_offre_v1, S5_validation R1). Débit de saturation non identifiable par les boucles ; `lanes` dépasse l'OSM d'avant V1.2c sur 19 arêtes et la BD TOPO diffère d'OSM sur 31 des 75 arêtes appariées ; voies de bus ou de stationnement : cause candidate, non prouvée ; g/C et calcul du v/c : erreurs sans effet (médiane 0,086 → 0,094). **Gel SANS correction d'offre**, rien à recopier dans `params.toml` à ce titre. Le rapport v2 écrit que le modèle ne peut pas reproduire la saturation observée, faute de correction d'offre.

## Capacité, hors protocole du GO v2 (PM, 29 déc.)
30. Réponse « aucune cause sourcée » sur l'offre **ratifiée** ; GO v2 gelé tel quel.
31. BPR : recopiés par PM dans `data/params.toml`, pas d'exception.
32. **Piste capacité, lancée tout de suite, HORS protocole du GO v2** : (a) voies OSM (bus, stationnement, vélo) ; (b) débit de saturation effectif à Paris (CERTU/Cerema, sourcé) ; (c) partage du vert et cycles contre le réglementaire ; (d) remontées de file et stockage ; (e) v/c sur l'heure de pointe. Part de chaque piste chiffrée sur les arêtes observées du secteur en pointe. Valeurs sourcées proposées dans `params_proposal`. Un protocole v3 n'est gelé avant le 19 janv. que si une cause sourcée apparaît. Run GO v2 au 4 janv., avancé si la population synthétique arrive avant.

## Remesure après le GO v2, et plan B de la population (PM, 29 déc.)
33. **Pas de protocole v3 maintenant** ; les pistes capacité sont remesurées après le run du GO v2.
34. La remesure ajoute, **déclarés à l'avance et à titre d'information** (aucun effet sur le verdict) : (1) l'occupation simulée **à la position du capteur** (la file atteint-elle la boucle ?), comparée aux états observés, au lieu de la moyenne d'arête ; (2) le partage du vert des plans de référence sur les axes observés, comparé à Webster sur les débits observés.
35. **Plan B population synthétique** : sans dépôt des fichiers au 1er janv., estimer le coût d'une génération par eqasim ≥ 1.6 sur le NAS (RAM, durée, dépendances passées au vetting). **Rien n'est installé sans accord de PM.**

## Position des capteurs, partage du vert, plan B (PM, 29 déc.)
36. **Plan B eqasim : non.** Sans les fichiers de la population synthétique au 1er janv., run du 4 janv. **sans 2.3**, dit dans le rapport.
37. Position du capteur : hypothèse principale désignée **avant le run, 40 m** de la ligne d'arrêt (aucune source contraire trouvée) ; 20 m, 80 m et milieu de la rue en sensibilités, sans verdict.
38. Partage du vert contre Webster (p.34, mesure 2) : **abandonné**, comparaison circulaire.
39. **Correction du p.37, avant tout run (PM, 29 déc.)** : hypothèse principale de position = **milieu de la rue** (milieu de l'arc Ville), seule position appuyée sur une source (notice des capteurs permanents) ; 20, 40 et 80 m de la ligne d'arrêt = sensibilités, sans verdict.

## Suites du run de nuit (PM, 30 déc.)
40. **Itinéraires figés pendant la recherche de l'AG : confirmé** (ADR-001 : recherche à demande figée, puis les 50 meilleurs rejoués avec adaptation).
41. **Fusion de `nuit-29dec` après le run GO v2 du 4 janv.**, sans les correctifs de l'étape 4. Avant la fusion, le run S2_go rejoué avec la branche doit donner une empreinte identique ; sinon, dire à PM ce qui change. **Vérifié le 30 déc.** : avec la demande d'origine (`demand/provisional_v3.parquet`, `c1755d40…`), la branche sans les correctifs redonne `05b577f2…` et les 10 fichiers de bordure à l'identique. À refaire si la branche change. **Ajout du 1er janv. 2027 (ADR-013 p.9)** : le correctif du défaut d'arrondi aux feux (MOTEUR-R1, commit 8baa64e) change l'empreinte de référence de S2_go : ancienne `05b577f2…a034` (binaires jusqu'à `ae5ff9b3…`), nouvelle `03a75630…e499d` (binaire `aad6d7d8…1f32`), identique à 1 et 20 fils, fichiers de bordure inchangés (EXP-026). Effet sur les chiffres du GO v1 : au plus 0,011 point sur la somme horaire et 0,013 point sur le GEH (`MOTEUR_R1_effet_go_v1_v1.md`).
42. **Le rapport du GO v2 écrit comme limite** : l'incertitude sur la demande n'est pas couverte (l'outil de tirage est inutilisable à frontière figée, S9-R1) ; les intervalles ne reflètent que les graines du moteur.

## Conséquences
Le lot 7 à 11 s'exécute hors des tâches de phase 2, avec cet ADR (règle 17).
