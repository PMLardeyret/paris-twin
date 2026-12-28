# ADR-007 — Recadrage : le secteur d'abord, phase 2 sans relevé complet, règles de travail

* **Statut** : PROPOSÉ par le tuteur (Claude, claude.ai) le 23 nov. 2026 ; **SIGNÉ par PM le 24 nov. 2026, option feux B**. Appliqué par `[P-recadrage]`.
* **Amendement du 26 nov. 2026** (décision 4 : option A, pas de relevé terrain), rédigé le 9 déc. 2026 ; **signé par PM le 9 déc. 2026** (bloc final).
* **Remplace** : les décisions D5, D6 et D7 du 19 nov. (`DEC-log.md` l. 63-65) ; la phase 2 de `docs/PROGRAMME.md` ; la mention « feux relevés sur le terrain » d'ADR-001 et de CLAUDE.md.
* **Pièce** : `docs/reports/AUDIT\_2026-11-23\_v2.md`, audit vérifié sur le dépôt au commit `64e04f1`.

## Contexte

Le 19 nov., le relevé terrain (D5) et le serveur (D6) ont été retirés, et le calage suspendu à une journée continue de Paris entier (D7). `PROGRAMME.md` n'a pas été réécrit et le GO / NO-GO n'a plus de date (`STATUS.md` l. 3). Cinq jours ont suivi sur le blocage de Paris entier, que `PERF.md` (l. 49-58) annonçait le 18 nov. et que la méthode traite après la demande a priori (`ROADMAP.md`, étapes 2 et 3, puis 4a). ADR-001 dit l'ordre inverse : « Porte de calage du secteur avec flux de bordure observés d'abord ; Paris entier comme décor dynamique ensuite. »

## Décisions

1. **Ordre (annule D7).** Le secteur se cale d'abord, à frontière figée, flux de bordure observés. Son calage ne dépend pas d'une journée continue de Paris entier. Paris entier devient une tâche de fond (décision 8) ; il n'est exigé que pour la tâche 4.2 du programme, le rejeu des 50 meilleurs plans.
2. **Fidélité.** « Copier Paris le plus fidèlement possible » (PM, 20 nov.) s'applique au secteur. Le reste de Paris est un décor (ADR-001). Tout raffinement nomme le critère de CLAUDE.md qu'il fait progresser ; sinon il attend.
3. **Secteur.** Le critère de choix est celui du BRIEF (V1.4) et de la ROADMAP (0e) : au moins 30 stations avec débit et 20 carrefours à feux. ADR-003 est corrigé sur ce point et signé à part. Le nombre de stations de calage n'est pas un critère de choix ; il règle le plan de validation (décision 5).
4. **Feux du secteur (révise D5).** Cocher une case :

   * \[ ] **A. Référence synthétique seule** (`ROADMAP.md` 1f) : cycles par plage horaire tirés des sources publiées, verts de Webster bornés par les débits observés, onde verte sur l'axe majeur ; étiquetée « référence synthétique » partout.
   * \[x] **B. A, plus un relevé d'une journée** sur l'axe majeur (15 à 20 carrefours : cycle, verts, décalages), avec l'appli V1.4b. Recommandé par le tuteur : le gain du mémoire se mesure contre ce plan.

   Dans les deux cas : la demande à la Ville est envoyée et datée dans `CONTACTS.md` ; des plans reçus remplacent la référence ; la méthode de reconstruction est testée sur les plans réels publiés des Grands Boulevards (Cerema, 2014, annexe 3) ; les résultats sont des gains relatifs, donnés pour trois plans de référence plausibles au moins.

   **Amendement du 26 nov. 2026 (PM) : option A retenue, pas de relevé terrain.** L'option B (relevé d'une journée, appli V1.4b) est abandonnée. Les feux du secteur sont la référence synthétique de la tâche 2.1, entrée `docs/reports/FEUX_reference_tuteur_v1.md`, étiquetée « référence synthétique » partout ; des plans reçus de la Ville la remplacent. Les autres exigences de la décision 4 restent. La tâche 1.c et le test de l'appli (1.f) tombent.

5. **Validation du secteur.** Avant tout calage du secteur, PM arrête sur la fiche secteur : les stations de bordure (entrées imposées, jamais cibles), les stations intérieures de calage et celles tenues à l'écart. Le tirage se fait par groupes (règle des 200 m et séries identiques K3), avec une graine écrite avant le tirage. Les jours ne changent pas. Les stations du secteur sortent du contrôle large de Paris. C'est permis parce qu'aucun calage n'a encore utilisé les stations tenues à l'écart (validator, N3). `data/splits.json` reste modifié par PM seul.
6. **GO / NO-GO : mardi 22 déc. 2026.** Règle inchangée (`PROGRAMME.md`) : secteur à frontière figée, flux de bordure observés ; GO si l'écart de la somme horaire est inférieur à 10 % et si 55 % au moins des heures-capteurs de pointe ont un GEH inférieur à 5. Les « relevés des 1-3 et 8-10 déc. » sont remplacés par les feux de la décision 4. NO-GO : `PLAN\_B\_SUMO.md`, sur le secteur et sa couronne de 1 km. *(Remplacé le 28 déc. 2026 par ADR-009 : 19 janv. 2027, sans bascule SUMO.)*
7. **Critères.** Seuls valent les critères de CLAUDE.md. « 0 anneau », « coincés < 1 % » et « moteur sans blocage persistant » sont des indicateurs de diagnostic, pas des critères. La règle 2 (« pas de gridlock ») se lit à demande nominale, comme le test n° 5 du moteur.
8. **Paris entier, tâche de fond.** Une expérience à la fois, fiche d'abord (décision 10). Ordre : pré-équilibre statique des itinéraires ; demande a priori (tâche 2.3) ; sensibilité à la règle du véhicule coincé. Tout changement de cette règle ou du stockage est un ADR de PM : c'est la physique du moteur en saturation.
9. **Calcul (révise D6).** Jusqu'au GO / NO-GO, tout tourne sur le portable : veille désactivée sur secteur, un seul run lourd à la fois, 2 h de mur au plus par run sauf accord écrit. La location d'un serveur se décide au GO / NO-GO, sur le coût mesuré dans `INFRA.md`.
10. **Protocole d'expérience.** Tout run de plus de 15 min de mur a une fiche avant son lancement (annexe D). Elle est inscrite dans `docs/EXPERIENCES.md` avec son résultat, même négatif. Avant de proposer une expérience, on vérifie dans ce registre qu'elle n'a pas été faite.
11. **Décisions.** Une décision de PM est un ADR, écrit avant l'exécution (`project-manager.md`). `DEC-log.md` ne reçoit que les choix des agents. Remontent à PM : la liste du § 5.2 du brief, tout écart à `PROGRAMME.md` ou à un ADR, et la physique du moteur (décision 8). Si une consigne de PM ou du tuteur sort du programme, le manager l'écrit en première ligne (« HORS PROGRAMME ») et attend l'ADR.
12. **Réserves.** Chaque réserve d'un « SIGNÉ AVEC RÉSERVES » entre dans `docs/RESERVES.md` : objet, bloquante ou non, porte où elle doit être levée. `/gate` refuse la porte si une réserve bloquante est ouverte.
13. **Rituel.** `/next` chaque jour de travail, comme le prévoit `PROGRAMME.md`. Un prompt `\[P-…]` sert seulement à appliquer un ADR. Trois décisions au plus par compte rendu. Le lundi : `/status`, `/usage`, audit du tuteur sur le dépôt.

## Conséquences

* En pause, sans rien lancer : sous-réseau Est, SUMO sur Paris (N4b), suites de N2 et N3, campagne P1.
* `PROGRAMME.md`, CLAUDE.md et `STATUS.md` sont mis à jour selon les annexes A et B. ADR-001 reçoit une ligne « amendé par ADR-007 (feux du secteur) ».
* Si Paris entier ne s'écoule pas au 28 févr., le rejeu « Paris entier » devient une limite documentée, comme le prévoit déjà `PLAN\_B\_SUMO.md`.
* Coût pour PM : cette signature, puis la fiche secteur le ven. 27 nov. ; avec l'option B, une journée à Paris avant le 11 déc.

## Annexe A — Programme : fin de la phase 1 et phase 2

**Porte 1 (dim. 29 nov.)** : secteur signé (ADR-003), tests de vérité verts, `/gate`. ~~Avec l'option B : appli de relevé testée (tâche 1.f). La tâche 1.c (séjours terrain) est retirée ou réduite à une journée.~~ *(Barré le 28 déc. 2026 : option A, amendement signé le 9 déc.)*

**Phase 2 · 30 nov.-22 déc. — Secteur : feux, bordure, offre**

|#|Tâche|Qui|Agent|Fini quand|
|-|-|-|-|-|
|2.1|Feux du secteur : référence synthétique (ROADMAP 1f), méthode testée sur les Grands Boulevards. ~~Option B : relevé d'une journée par PM, import par le skill `field-survey`~~ *(barré le 28 déc. 2026)*|CC, ~~PM~~|sim-engineer|plans chargés et étiquetés, écart mesuré sur l'axe publié|
|2.2|Mode secteur à flux de bordure observés. Part de `--sector-edges` (V1.7) ; entrées mises à l'échelle par arête de bordure et par heure sur les comptages, correction bornée|CC|sim-engineer|conservation et déterminisme verts sur le secteur|
|2.3|Demande a priori : population synthétique publiée (Hörl et Balac, 2021), licence et contenu vérifiés d'abord (skill `data-archive`) ; sinon eqasim à 10 % (G6, étapes E0 à E3)|CC|data-engineer|profil horaire et parts interne, échange, transit comparés à V1.7|
|2.5|Validation du secteur (décision 5)|CC, PM verrouille|calibration-scientist|fiche signée|
|2.6|Calage de l'offre : débit de saturation réglé sur les maxima des nuages débit-occupation observés (ROADMAP 1d) → `params\_proposal.toml`|CC, PM valide|calibration-scientist|proposition sourcée|
|2.7|Routage itératif en mode secteur (`--assign` refuse aujourd'hui `--sector-edges`)|CC|sim-engineer|convergence mesurée|
|2.8|Calage rapide du secteur et rapport (skill `calibration-report`)|CC|calibration-scientist, puis validator|chiffres du GO / NO-GO|
|2.9|Plan B prêt : étapes 1 et 2 de `PLAN\_B\_SUMO.md` sur le secteur, si 2.1 à 2.6 sont finies le ven. 11 déc.|CC|sim-engineer|réseau SUMO du secteur chargé|

Reportée après le GO / NO-GO : 2.4 (couches 2RM, utilitaires, taxis, bus, PL).

## Annexe B — CLAUDE.md

Décisions figées, ligne « Calé strictement » : remplacer « feux relevés sur le terrain » par « feux relevés, reçus de la Ville ou référence synthétique étiquetée ».
Dates butoirs : « GO/NO-GO moteur Rust vs SUMO : mar. 22 déc. 2026 (ADR-007) ».

Règles à ajouter :

17. **Le programme fait foi.** Une tâche hors de la phase courante de `docs/PROGRAMME.md`, ou contraire à un ADR, ne s'exécute pas : le manager l'annonce en première ligne (« HORS PROGRAMME ») et attend un ADR de PM. Les décisions de PM vont dans un ADR, jamais dans `DEC-log.md`.
18. **Pas de run long sans fiche.** Au-delà de 15 min de mur : fiche dans `docs/EXPERIENCES.md` avant le lancement, accord de PM, un seul run lourd à la fois, 2 h au plus. Le résultat y est consigné, même négatif. Une expérience déjà inscrite n'est pas refaite.
19. **Réserves suivies.** Toute réserve du validator entre dans `docs/RESERVES.md` (objet, bloquante ou non, porte). Une porte ne passe pas avec une réserve bloquante ouverte. Seuls les critères de ce fichier sont des critères ; un indicateur de diagnostic n'en devient un que par ADR.

## Annexe C — Fichiers verrouillés (PM seul, facultatif)

`.claude/agents/project-manager.md`, section « Ce que tu ne fais jamais », deux lignes à ajouter :

* « Exécuter une consigne qui sort de la phase courante de `docs/PROGRAMME.md` ou contredit un ADR, sans l'avoir signalée (« HORS PROGRAMME ») et sans ADR de PM. »
* « Consigner une décision de PM dans `DEC-log.md`. »

Aucun changement de hook n'est proposé : un hook ne voit pas la durée d'un run, et un hook mal écrit bloque toutes les commandes. La règle 18 repose sur le manager, qui a respecté la règle de coût le 20 nov. (campagne P1 non lancée faute d'accord).

## Annexe D — Gabarits

Fiche d'expérience (`docs/EXPERIENCES.md`, une par expérience) :

```
### EXP-nnn — <titre> (<date>)
Hypothèse : <ce qu'on croit vrai>
Prédiction : <chiffre attendu si l'hypothèse est vraie ; chiffre si elle est fausse>
Référence gelée : <run de comparaison, SHA du binaire, des paramètres, de la demande, du réseau>
Un seul changement : <lequel>
Règle de décision : <si … alors … ; sinon …>
Coût maximal : <minutes de mur, cœurs> ; arrêt automatique à <durée>
Accord PM : accepté par PM (24 nov. 2026)F
Résultat : <chiffres, rapport, décision appliquée>
```

Ligne de `docs/RESERVES.md` :

```
| Id | Date | Rapport | Objet | Bloquante (oui / non) | Porte | Levée le |
```

## Signature

Option feux : B
PM : Pierre-Marie  Date : 24/11/2026

Amendement, option feux : A (décision du 26/11/2026)
PM : PM  Date : 09/12/2026

