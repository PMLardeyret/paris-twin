# État du projet — 2026-11-20
Jalon courant : V1 terminée (V1.0-V1.9, rapport `docs/reports/V1_FINAL_v1.md`), aucune cible atteinte. Chantier actif : diagnostic du blocage du moteur (offre avant demande), puis V1.8 en journée continue.
Prochaine échéance : 2026-11-29 — secteur définitif (ADR-003). GO / NO-GO moteur Rust vs SUMO : date à rebaser après le diagnostic (l'ancienne date du 22 déc. reposait sur le relevé terrain, abandonné).
Règle : STATUS.md est mis à jour dans le même commit que chaque jalon ; push à chaque commit de jalon (le statut validé / non relu est dans `docs/reports/V1_journal.md`, pas dans git).

## Fait depuis le dernier point
- 2026-11-20 soir · H1-H6 validés par le validator (SIGNÉ AVEC RÉSERVES, 0 bloquant, `docs/reports/H_validation_v1.md`) : arêtes courtes non démontrées (H1), départ 5 h = meilleure préchauffe (H2), parallélisme SHA identique à 1 et 18 fils (H4 VALIDÉ), G6/G2/G5b livrés (rien installé), calib_report corrigé (réserves : libellés de fenêtre ambigus, `min_storage_veh`). Tests : cargo vert, pytest 189 ok (`tests/conftest.py` isole le vrai split). Décisions I1-I4 (DEC-log) : **départ 5 h = standard ; chiffres à 7 h étiquetés « préchauffe insuffisante »**.
- Split G7 copié par PM dans `data/` (fichier non versionné : à toi de décider de le commiter).
- 2026-11-19 · CI : python rouge (ruff format + test_demand_provisional sans data/processed) corrigé, CI verte au push 1b77a4f. Règle 16 complétée (vérifier la CI après chaque push).
- 2026-11-19 · Diagnostic du blocage (sim-engineer, `docs/reports/V1_diag_blocage_v1.md`, non encore validé) : (a) occupation > 1 = définition (9 arêtes > 1, max 1,096), pas un bug ; (b) 16,7 km/h = biais du survivant, Edie 7,9 est la bonne mesure (optimiste) ; (c) rotations_au_rouge 8-9 h, 3 graines : 13/15/13 (fenêtre 7-9 h), 27/24/17 (continu 0-9 h) ; (d) cause = routage figé sans terme de capacité, anneau de 42 arêtes SE fermé vers 8 h 16-8 h 21 selon la graine (fenêtre 7-9 h) ; en journée continue le blocage commence dès 3 h 40 côté porte de Vincennes (diagnostic v2, relecture en cours).
- 2026-11-19 · validator V1.6 et V1.7 : VALIDÉ AVEC RÉSERVES, 3 bloquants avant la phase 2 (`docs/reports/V1.6-V1.7_validation_v1.md`) : B1 les tests écrasent le fichier de stats source des chiffres V1.6 ; B2 aucun garde-fou contre la fuite des splits ; B3 `--trips` = même demande pour toutes les graines, l'IC V1.8 ne mesure pas la variabilité de la demande.
- 2026-11-19 : 7 commits locaux poussés (origin/main = af90f01) ; décisions PM D1-D13 consignées dans `docs/decisions/DEC-log.md`.
- V1.0-V1.9 commitées. Lot de dépendances V1.0 approuvé par PM (DEPENDENCIES.md).
- V1.2 : réseau issu de l'extrait Geofabrik Île-de-France `.osm.pbf` (daté 2026-11-17, `osm/ile-de-france-latest.osm.pbf`, lu avec pyosmium 4.3.2, hashé dans `data/SOURCES.md`), pas de l'ancien `paris_highways.osm` (conservé dans SOURCES.md pour mémoire).

## En cours (agent, tâche, attendu le)
- **H8 (prioritaire, pas lancé)** : demi-tours interdits par défaut (sauf si OSM les permet), départ 5 h, 3 graines, 5 réaffectations, validator. Puis H7 (demande reconstruite, T1 sur stations de calage).
- Rien ne tourne. B3 livré, P1 codé mais critère NON atteint (validator : SIGNÉ AVEC RÉSERVES, `docs/reports/P1_validation_v1.md`). Suite bloquée sur tes décisions ci-dessous.

## Bloqué
- Calage : rien ne démarre avant V1.8 en journée continue, elle-même dépendante du blocage moteur.

## À faire par PM (100 % humain)
- [ ] Sauvegarder `data/raw/` hors du PC
- [ ] Créer le projet Claude et connecter le dépôt GitHub
- [ ] DVD (plans de feux) : réponse ? sinon saisine CADA si rien sous un mois après l'accusé de réception
- [ ] Remplir la fiche V1.3 (`docs/reports/V1.3_fiche_pm.md`) ; trancher la règle arête unique / marge 30 m ; trier les 39 portes
- [ ] Récupérer le PDF de Friedrich et al. (2019), TRR 2673(4), 722-732, DOI 10.1177/0361198119838849 (accès EDHEC) → `data/raw/` (sans lui, V1.8 sans SQV)
- [ ] Recopier `data/splits.json` à partir du script proposé dans `tools/` (à venir)
- [ ] Mesure NAS (i7-14700, 28 fils) : temps d'une graine Paris 8-9 h, quand tu me le diras
- [ ] Trancher les 5 carrefours à feux hors composante ; sources des 4 s/phase, 7,5 m, 1 800 véh/h avant le fichier verrouillé des constantes ; Natterer 2024/2025
- [ ] Tester `web/` en navigateur

## Décisions attendues de PM
- **P1-G (G1-G8) : G1/G5 non atteints.** Départ à 7 h (7-9 h + 1 h, 3 graines, 5 réaff., p = 0,5) : anneaux h8 Réf 17,7 / T1 17,3 / T1+T2 22,7 ; coincés 3,4 % ; en route à 10 h 25,5 / 22,1 / 23,1 % ; Edie h8 12,0 / 12,8 / 12,5 km/h. T1 améliore Edie h8, vidange, en route ; pas les anneaux h8. T2 n'apporte rien (cette version). Départ à 8 h masquait la congestion (réseau vide). Moteur validé (`P1G_validation_v1.md` + 2e passage). À trancher : juger P1 au départ à 7 h (reco oui) ; lancer ou non P1 ≥ 20 réaffectations (G5 non rempli, reco non) ; gap seulement à la dernière itération (coût ÷3-4, reco oui) ; suite : profil de départs eqasim (G6 faisabilité non lancée) ; calib_report REFUSÉ 2 fois (libellés de fenêtre en dur) : le faire corriger ou le laisser hors des résultats.
- **Split G7** : JSON prêt (SHA 3d002526…4af9f, plis 4 et 7 tenus à l'écart, graine 20261121, 0 fuite 200 m, validator AVEC RÉSERVES). À recopier par toi. T1 contaminée (toutes stations/jours) : à reconstruire sur stations de calage.
- **P1 (F1) : critère non atteint** (1 graine, 2 réaffectations : anneaux de nuit 366 → 338 (0 exigé), coincés en pointe 2,70 → 2,36 % (< 1 % exigé), variation des flux 15,9 % (cible < 2 %) ; B3 livré, 0,1 s/graine). **Bloquant avant les 680 h-cœur (~68 h réelles) : la définition des « coincés » ne peut pas servir de critère** : son dénominateur grossit avec les bloqués (17 h : 0,49 % alors que le réseau est bloqué, vitesse d'Edie 0,24 km/h). À trancher : (a) nouvelle définition (reco : coincés ÷ véhicules injectés cumulés, + vitesse d'Edie en pointe) ; (b) p_guided = 1 hors plage {0,3 ; 0,5 ; 0,7} (reco : 0,5 pour le run principal, 1 en équilibre de base documenté) ; (c) suite : profil de départs eqasim d'abord (reco), ou campagne sur la demande actuelle (non recommandé), ou profilage du pas sous blocage (75-90× plus lent qu'en fluide). Réserves à documenter : conclusion « demande de nuit » = hypothèse contredite en partie (8-9 h + vidange : relevés avec anneau 43 → 19) ; P4 (non-blocage aux carrefours) cause concurrente non écartée ; seuil de 2 % peut-être inatteignable à 10 % de recalcul sans amortissement ; comparaison V1 → +P1 incomplète (iter 0 non écrit).
- **Contrôle de la demande (E2) : la demande n'est PAS corrigée.** (a) Profil horaire : il égale les comptages (≤ 3,0 % d'écart en 7-21 h, h0/h8 = 0,50) ; le défaut est conceptuel (profil de flux tous véhicules appliqué à une couche qui représente le trafic total (MOBPRO × 2,388), et non des navetteurs (décision PM F2) : 21,7 % des départs entre 21 h et 6 h, contre 5-9 % pour l'EGT tous modes). Aucune source de départs voiture 0-23 h accessible (Omnil 403, NetMob25 qualitatif, microdonnées EGT réservées) ; pas de facteur manuel. Repli proposé : profil de départs d'eqasim (EMP 2019 / ENTD), déjà prévu en phase 2. (b) Portes : 12/39 sans capteur usable à 1,5 km (30,9 % des entrées) ; l'Est (Vincennes, Gravelle, A4) = 19,6 % des entrées sans capteur proche ; corrélation de rang demande/observé 0,21 ; Wilson, Marcel Boyer, P10 surpondérées ×2-×5. Proposition : pondérer les portes par le débit des capteurs d'accès. (c) Avant/après identique (parquet identique, SHA-256 35c90ace…) : anneaux inchangés (8 h 16-21 fenêtre ; 3 h 37-42 continu). **À trancher : (1) P1 sur la demande actuelle, en signalant qu'elle n'est pas corrigée ; (2) d'abord un profil de départs sourcé (eqasim) puis P1 ; (3) pondération des portes par capteurs d'accès. Ma reco : (3) puis P1 en même temps que le profil eqasim si possible, sinon (1) avec l'étiquette « demande provisoire non corrigée ».**
- **Splits (v2, hash 81c98a9f…, 0 fuite à 100 m, validator AVEC RÉSERVES)** : (1) **seuil de regroupement 100 m ou 200 m** : les débits de stations à 100-200 m se ressemblent autant que celles à ≤ 100 m (GEH<5 : 43-47 % contre 37 % ; 31 % à 200-400 m) ; 200 m est faisable (115 groupes, max 60 < taille de pli 87), 300 m non ; ma reco : 200 m ; (2) le 2025-05-15 (aucune donnée usable, en réserve) : garder ou exclure ; (3) plis tenus à l'écart (le garde-fou refuse désormais une liste vide ou un pli inconnu) ; (4) aucun jour de validation en février. Puis recopie du JSON par toi.
- Crate `toml =1.2.1` : installer ? (reco : non, JSON suffit).
- **P2-P7, accord requis (rien lancé)** — P2 export `veh_time_s` (Edie par arête), ne plus agréger `speed_kmh` : OUI, petit, supprime l'ambiguïté 16,7/7,9 ; P3 `occupancy` : documenter ou plafonner le surnombre S+1 + indicateur « arête à S+1 toute l'heure » : OUI avant le critère états de trafic ; P4 règle de non-blocage de carrefour / priorités aux nœuds sans feu (ADR) : à ne décider qu'après P1, c'est elle qui empêche les anneaux, mais elle change le moteur et demande ton ADR ; P5 retirée ; P6 plafond d'occupation 0,733 (5,5/7,5) : je PROPOSE, sans modifier, une revue sourcée (rend la classe « bloqué » quasi inatteignable) ; P7 voies/classe de Daumesnil 8464 et Gravelle : intégré à E2 en partie, vérification OSM par data-engineer après E2 ; P8 variance inter-graines : couvert par B3.
- Diagnostic d) requalifié en hypothèse (E1), pas de 3e passe : deux goulots (Daumesnil 8464, ensemble Gravelle), part concentration/volume non établie.
- B1-B3 accordés (E4) ; ADR-005 §3 (projection RAM eqasim) non livré : amender l'ADR ou le faire livrer.
- Secteur définitif (ADR-003) avant le 29 nov. : zone 1 (Rapée/Austerlitz/Bercy) provisoire.
- ADR-004 (décomposition du gain, rejeu sans adaptation, proposé par le tuteur) ; ADR-006 (demande élastique et JO). Rien n'est codé dessus avant l'ADR.
- V1.0 : crate `core` renommée `twin-core` ; `pytest` se lance depuis `pipeline/` ; `ci.yml` utilise gitleaks-action (licence possible si dépôt d'organisation).
- SQV : formule, f et seuils NON vérifiés (`docs/reports/SQV_source_v1.md`).

## Abandonné / en sommeil
- Relevé terrain (séjours 1-3, 8-10, 15-17 déc.) ABANDONNÉ : plans de feux demandés à la Ville (DVD). V1.4b (appli de relevé, `tools/survey/`) = plan B, en sommeil. Les feux Webster reconstruits sont l'hypothèse de travail, étiquetés `reconstructed` partout.
- Location de serveur : abandonnée ; échéance du 30 nov. retirée.

## Risques actifs
- Plans de feux non publics : résultat dépendant de l'hypothèse Webster tant que la DVD ne répond pas.
- Moteur : blocage sous demande provisoire non diagnostiqué ; une journée continue à 3 graines n'a pas terminé en plus de 2 h.
- Quota hebdomadaire : surveiller `/usage`.
