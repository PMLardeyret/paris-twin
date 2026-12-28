# S5 : proposition de GO en deux tests (v1) — PROPOSITION, NON APPLIQUÉE

P-sprint-GO3, point (2) ; ADR-010 p.23 : « aucun critère ne change sans signature ». Le GO en vigueur reste celui de PROGRAMME.md l. 47 : somme horaire < 10 % heure par heure et ≥ 55 % de GEH < 5 (station, heure, jour), jours de calage, mêmes séries. Ce document n'a pas d'effet tant que PM n'a pas signé d'ADR. Chiffres de constat : `docs/reports/S5_offre_audit_v1.md` (calculés ici).

## Pourquoi deux tests

PROGRAMME l. 47 dit « on juge le moteur, pas la demande », mais ses deux mesures, somme et GEH, jugent la demande. Le GO v1 a de plus conclu « offre non limitante » à partir d'un v/c simulé de 0,08. Or l'audit montre deux choses :
- à capacité égale, la demande observée ne donne qu'un v/c de 0,17, alors que 23,8 % des heures de pointe observées ne sont pas fluides ;
- un simulé à demande juste resterait donc fluide.

Un seul test mêle les deux causes. Deux tests les séparent.

## Test O : offre, jugée sur les états et l'occupation

| Mesure | Définition | Seuil | Source du seuil |
|---|---|---|---|
| O1. Occupation critique du modèle | Occupation au maximum du nuage (q par voie, k) simulé, séries du secteur | 12-15 % | Natterer et al. 2024 via `CALAGE_RESEARCH.md` l. 131 et 143 |
| O2. Capacité par voie | P95 horaire simulé par voie ÷ P95 observé, sur les séries saturées à l'observé (part non fluide ≥ 1/3 : 7 séries) | à fixer par PM | aucune source de tolérance |
| O3. États de pointe, par heure-capteur-jour | Matrice 4 classes ; exactitude ≥ 2/3, **et** au-dessus de la référence « toujours fluide » (76,2 % ici), **et** rappel des heures non fluides | ≥ 2/3 : CLAUDE.md. Battre la référence naïve et le seuil de rappel : à fixer par PM | — |
| O4. Saturation simulée en pointe | Au moins une série saturée à l'observé l'est aussi au simulé (≥ 30 %) | condition qualitative | ADR-010 p.17 |

**Protocole proposé.** Pour neutraliser la demande, O3 n'est noté que sur les série-heures où le débit simulé est à ±15 % de l'observé. Le ±15 % reprend la bande TAG M3.1 des débits de 700 à 2 700 véh/h (consigne de l'agent calage) ; l'appliquer ici est un choix, à confirmer par PM. Dans S2_go, seules 12 série-heures sur 140 (6 séries) remplissent cette condition (moyenne des jours, `GO_provisoire_v1_diagnostic.json`) : O3 n'est donc évaluable qu'une fois la demande corrigée, ou sur un banc d'offre où les débits observés sont injectés (fonction à demander à sim-engineer).

**Si O échoue** :
- le moteur à son offre actuelle ne reproduit pas la congestion ;
- aucun gain de feux ne peut être annoncé : selon ADR-010 p.17, le résultat devient une limite ;
- suite : calage de l'offre (débit de saturation et multiplicateurs de voies ou de capacité par classe, `CALAGE_RESEARCH` l. 131), qui modifie `params.toml` (PM) ;
- d'après PROGRAMME l. 47, un NO-GO ne change pas le moteur ; le diagnostic de l'occupation (moyenne sur l'arête contre position de la boucle) revient à sim-engineer.

## Test D : demande, jugée sur la somme horaire et le GEH

| Mesure | Définition | Seuil GO | Cible finale |
|---|---|---|---|
| D1 | Écart de la somme horaire, heure par heure, pointe, jours de calage, séries notées | < 10 % (PROGRAMME l. 47) | < 5 % (CLAUDE.md) |
| D2 | GEH < 5 par (station, heure, jour), pointe | ≥ 55 % (PROGRAMME l. 47) | ≥ 70 % calage, ≥ 60 % tenus (CLAUDE.md) |

Ce sont les deux mesures actuelles, inchangées et gelées pour le GO v2 (ADR-010 p.17).

**Si D échoue et O réussit** : l'offre est valide, la demande non. Il faut poursuivre 2.3, 2.4 et 2.7, puis la phase 3. Aucun gain n'est annoncé tant que la demande du secteur n'atteint pas l'observé (ADR-010 p.17).

**Si les deux échouent** : l'offre est à reprendre d'abord (FHWA : offre avant demande). D ne s'interprète pas tant que O n'est pas passé, parce qu'une offre trop large déforme aussi l'affectation à l'équilibre (levier c).

## Ce que les données permettent réellement

- **Observé disponible** : débit q et occupation k par station, heure et jour, sur 62 jours de calage. k est publiée sur 24 des 27 séries ; 550, 1554 et 6207 n'ont pas d'occupation.
- **Saturation** : elle n'est significative que sur 5 à 7 séries (1548, 1558, 4980, 525 et 556 ; 1334 et 6208 vers 36 %). O2 et O4 reposent sur peu de séries : il faut un IC par graine et par jour.
- **Pas de vitesse aux boucles.** v = q × l_eff / k suppose l_eff = 5,5 m (Natterer). La cible de 9,6 km/h porte sur l'intra-muros (`CALAGE_RESEARCH` l. 32-51), pas sur le secteur : ce n'est pas un critère du test O.
- **`etat_trafic` de la Ville** : ses effectifs sont identiques à ceux de nos seuils (audit § 1). Ce n'est pas une information de plus.
- **Capacité** : les boucles ne séparent pas une capacité locale d'une remontée de file. O2 est une borne basse (P95), pas une mesure de s (S2_offre_v1).

## À décider par PM (ADR)

1. Adopter ou non les deux tests au GO.
2. Fixer les seuils de O2 et O3 (référence naïve, rappel).
3. Retenir ou non le protocole « série-heures à demande juste », ou demander un banc d'offre.
4. Autoriser ou non un calage de l'offre avant le GO v2 (`params.toml`).
