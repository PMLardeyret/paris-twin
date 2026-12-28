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

## Conséquences
Le lot 7 à 11 s'exécute hors des tâches de phase 2, avec cet ADR (règle 17).
