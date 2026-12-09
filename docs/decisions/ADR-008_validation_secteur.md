# ADR-008 — Validation du secteur (option A + C)

- **Statut** : DÉCIDÉ par PM le 24 nov. 2026 (décision 1 du compte rendu [P-recadrage]) ; **accepté par PM le 26 nov. 2026** (splits v3 recopiés sur `data/splits.json`, commit 432b0e1). Rédaction corrigée le 26 nov. sur instruction de PM (règle 15 ; réserves P1-N3, P1-N7). Rédigé par le project-manager.
- **Contexte** : ADR-007 décision 5. Dans le secteur Magenta (ADR-003), les plis actuels ne laissent que 9 stations de calage sur 44 ; chaque cible pèse 12,5 points du critère GEH, et le groupe de 27 stations tenues est à 52 m d'une entrée observée (la validation lirait en partie un débit imposé). Fiche : `docs/reports/ADR003_fiche_secteur_v2.md`.

## Décision
1. **Règle A, déterministe, sans tirage.** Dans la fenêtre du secteur :
   - *bordure* = les 8 stations portées par une arête d'entrée, plus les stations en paire K3 (séries identiques) avec elles. Entrées imposées par les flux observés, **jamais cibles** de calage ni de validation ;
   - *tenues à l'écart* = groupes (règle 200 m + séries K3, `tools/make_splits.py`) dont la distance à toute arête d'entrée observée est > 200 m (attendu : 3 singletons) ;
   - *calage* = toutes les autres stations de la fenêtre (35 selon la règle A seule ; **37 après la décision (3)**, qui rend 2 tenues au calage ; ≤ 34 séries après K3).
   Hors fenêtre : plis inchangés. Jours inchangés (62 calage / 41 hors calage). Graine 20261127 consignée, **inutilisée**.
2. **Test de transfert C** : le secteur 2 Concorde / Opéra (34 stations, 74 carrefours, ADR-003) est simulé avec les paramètres calés sur Magenta **figés, sans recalage**. GEH et critères de `CLAUDE.md` rapportés séparément. Résultat présenté comme transfert spatial, pas comme validation du calage.
3. **Validation temporelle** : les stations de calage sont aussi évaluées sur les **21 jours de validation** (37 stations × 21 jours × 5 h = 3 885 heures-capteurs de pointe, maximum nominal). Les 20 jours de réserve restent intacts jusqu'à l'évaluation finale ; la validation temporelle ne les consomme pas. Le critère « ≥ 60 % des GEH < 5 sur stations et jours tenus à l'écart » est rapporté sur deux bases distinctes : spatial (1 station × 21 jours × 5 h = 105 heures-capteurs nominales, **illustratif**, sans puissance) et temporel.
4. **Intégrité** : **aucune station tenue à l'écart n'a servi à caler**, y compris dans les essais antérieurs (N2, N3, runs B). Le validator le vérifie sur les rapports et les commandes avant la Porte 1 ; sans cette preuve, le test spatial est annoncé comme non indépendant.
5. ~~**Relevé** (tâche 2.1, option B) : comptages manuels de 15 min sur les 4 entrées principales sans capteur.~~ **RETIRÉE le 26 nov. 2026 (PM, option A d'ADR-007, amendement en attente de signature).** Les 4 entrées sans capteur (Fbg Saint-Martin, Bd de Bonne-Nouvelle, Bd de la Villette, Bd du Temple) viennent de l'a priori de demande (tâche 2.3), étiquetées « a priori, sans capteur ». Pas de cible.
6. **Arêtes de bordure** : définition de la fiche (38 entrées dont 7 avec station ; 41 sorties dont 4) acceptée par PM **sous réserve du validator** (réserve ouverte : `docs/RESERVES.md`).

## Décision de PM du 24 nov. (2) — fuites de la règle A, option (a)
- Les **12 stations tenues voisines** du secteur (liées à moins de 200 m, par K3 ou par arête inverse, aux stations devenues visibles) **sortent du score**. Les chaînes de 200 m ne sont pas suivies au-delà (les 32 ne sont pas retirées).
- Les **3 tenues du secteur sont gardées**, étiquetées : « 2 vues par un diagnostic abandonné (N2 v2), aucune par le calage final ».
- **Aucun résultat de N2 ou N3 n'entre dans le modèle final** (ni paramètre, ni correction, ni critère de choix).
- **Preuves principales** : validation temporelle (21 jours de validation, réserve intacte) et transfert C (Concorde-Opéra, paramètres figés). La **validation spatiale du secteur est secondaire** et présentée comme telle.
- Conséquence sur la décision 4 ci-dessus : « aucune station tenue à l'écart n'a servi à caler » est remplacé par « aucune n'a servi au calage final ; 2 des 3 ont été vues par un diagnostic abandonné ».
- Suite : fichier de splits à regénérer sans les 12 stations (calibration-scientist), puis validator sur fiche, bordure et splits ; signature de PM ensuite.

## Décision de PM du 24 nov. (3) — R-047 : ne tenir que la station propre
- PM a rejoué `make_splits_adr008.py` (deux fois, SHA identiques à la v2) et `verif_splits_adr008.py` (6 échecs) ; le hook reste inchangé.
- **Une seule station tenue dans le secteur** : la station propre (jamais vue par un traitement postérieur au split du 21 nov. ; la demande V1.6 a utilisé toutes les stations, V-R2 ; sans lien avec une visible), **105 heures-capteurs** (1 × 21 jours de validation × 5 h). Les 2 autres, vues par N2 v2 (l'une a une jumelle K3 visible, l'autre est à 49 m d'une visible), **reviennent au calage**, comme dans le fichier signé du 21 nov. : elles ne sont plus tenues ; l'étiquette « aucune par le calage final » devient sans objet.
- La **validation spatiale du secteur est illustrative** (1 station) : elle ne porte aucun critère d'acceptation. Les preuves principales restent la validation temporelle (21 jours de validation, réserve intacte jusqu'à l'évaluation finale) et le transfert C. Le critère « tenus à l'écart ≥ 60 % » est rapporté sur ces deux bases, la base spatiale étant dite sans puissance.
- Les 12 stations hors score (décision (a)) sont inchangées. Splits v3 : `docs/reports/ADR008_splits_v3.md` (SHA `0f93cc6a…c8b4`, 37 calage, 10 bordure, 1 tenue propre dans le secteur). Échecs attendus du vérificateur : 2, hérités du split du 21 nov. (même paire à 188 m selon les sommets, 209 m selon les milieux) ; le validator les inscrit en réserve non bloquante.

## Constat à l'application de la règle A (24 nov., `docs/reports/ADR008_splits_v1.md` ; splits retenus : `docs/reports/ADR008_splits_v3.md`)
La règle A appliquée à la lettre **n'est pas signable en l'état** : (i) 12 stations tenues hors fenêtre sont liées (≤ 200 m, K3, arêtes inverses) aux 37 stations qui deviennent visibles dans le secteur ; (ii) 2 des 3 tenues du secteur ont déjà servi (N2 v2 a ajusté dessus ; N3 les comptait dans ses 701 stations de diagnostic), si bien que la décision 4 n'est pas tenue : seule 1 tenue sur 3 est propre (105 heures-capteurs sur les 21 jours de validation). Options pour PM : (a) sortir du score les 12 (ou 32 en suivant les chaînes) stations tenues voisines ; (b) ne tenir que la station propre ; (c) amender la règle A. Rien n'est recopié sur `data/splits.json`. Les décisions 2 (test C), 3 (validation temporelle, 21 jours de validation) et 5 (comptages) ne dépendent pas de ce choix.

## Conséquences
- Nouveau fichier de splits préparé **à part** : `data/splits_proposal_adr008.json` (+ `tools/make_splits_adr008.py`, `docs/reports/ADR008_splits_v3.md`, v1 et v2 remplacées). PM le recopie sur `data/splits.json` après signature ; aucun agent n'écrit dans `data/splits.json`.
- Les stations de la fenêtre sortent du contrôle large de Paris (ADR-007 décision 5).
- La validation spatiale est faible (1 station tenue) : le mémoire ne la présente pas comme une validation, seulement comme illustration.
- Le seuil GO/NO-GO porte sur 37 stations de calage (dont 2 qui devaient être tenues) ; validation de splits v3 : `docs/reports/ADR008_validation_v2.md` (SIGNÉ AVEC RÉSERVES V-R1 à V-R5, non bloquantes).
- Critères d'acceptation de `CLAUDE.md` inchangés ; le seuil GO / NO-GO du 22 déc. (< 10 % somme horaire, ≥ 55 % GEH < 5) s'évalue sur les stations de calage du secteur, validation temporelle comprise.

## Signature Accepte par PML
PM : PML Date : 26/11/2026
