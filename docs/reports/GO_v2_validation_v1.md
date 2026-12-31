# Validation du run GO v2 gelé (ADR-012 p.4), v1

31 déc. 2026, validator. Objet : `docs/reports/GO_provisoire_v2.md` (NO-GO), `docs/reports/GO_provisoire_v2_variante_rivoli.md`, `results/sim/GO_v2/`, `results/sim/GO_v2_avec_rivoli/`, EXP-025. Référentiel : S6_protocole_go_v2_v2 (§ 1, 1bis, 2, 4, 4bis, 5), S6_validation_v2 (V7-R1), S8_declaration_v2, ADR-010 p.36, 39, 42, ADR-012. Simulation non relancée (aucun doute sur le déterminisme : le § 4bis reproduit à l'octet les sorties du run `--border-only` du 29 déc.). Lecture : jours et séries de calage seulement (`splits_guard.calage_scope`). Aucun fichier verrouillé touché, rien commité.

```
VERDICT : SIGNÉ AVEC RÉSERVES (verdict NO-GO et conformité au protocole) ;
          la sous-section « Mesure déclarée (1) … proxy_stock » est REFUSÉE en l'état (B1).

Bloquants (à corriger avant d'aller plus loin) :
- B1. Lignes 20 m et 40 m du tableau proxy_stock : artefact de la règle choisie par l'agent, pas
  une file. Toutes les « files atteintes » (8 série-heures à 20 m, 12 à 40 m) viennent d'une arête
  AMONT de la chaîne testée sur un reste d − D_j de 0,6 à 2,7 m, avec un storage_fill de 2 à 4 %
  (moins d'un véhicule, en mouvement compris), alors que l'arête aval n'est jamais pleine
  (fill 5-34 %). Détail : 20 m → 1299 (arête 5797, reste 2,7 m, fill 0,02-0,03) et 1334
  (arête 254, reste 1,1 m) ; 40 m → 1334 (arête 254, reste 21,1 m, fill 0,27), 1345 (arête 20404,
  reste 0,6 m, fill 0,03-0,04), 1548 (arête 11885, reste 0,9 m, fill 0,02-0,03). D'où la
  non-monotonie (0 à 80 m, 12 à 40 m) et une « précision 49,8 % / 58,3 % » à 40 m qui a l'air
  d'un signal. La règle contredit S8_declaration_v2 (modèle de file : l'arrière de la file
  « est prolongé sur l'arête amont quand l'arête aval est pleine ») : avec cette lecture, je
  trouve 0 série-heure atteinte à toutes les positions (L/2, 20, 40, 80 m). La conclusion
  (heures non fluides manquées) ne change pas ; le tableau, si. Les lignes 20/40 m ne doivent
  être ni citées ni reprises dans le protocole v3 tant que la règle n'est pas mise en accord
  avec S8 (ou l'écart explicitement tranché) et recalculée.
- B2. proxy_stock.json n'a pas de code dans le dépôt (aucun script ne l'écrit ; results/ est
  ignoré par git). Un chiffre publié sans code qui le régénère n'existe pas : le script doit être
  commité avec le recalcul de B1. J'ai reproduit les chiffres actuels exactement par une
  réimplémentation indépendante, ce qui prouve qu'ils suivent la règle décrite, pas qu'elle est
  juste.

Réserves (à documenter dans le mémoire) :
- R1. Limite 3 : « 4,2 % des série-heures non fluides en simulation contre 23,8 % à l'observé
  (base a) » compare deux bases. Même base : 4,2 % contre 26,7 % (b, 120 série-heures), ou 4,9 %
  contre 23,8 % (a, pondéré par les 6 147 heures-jours, calculé ici). Rédaction (règle 15).
- R2. Limite 5 : « Cela explique l'absence d'états saturés » est affirmé sous un titre « non
  vérifié ici ». Écrire « cohérent avec », pas « explique » : le diagnostic ADR-012 n'est pas testé
  sur ce run. Rédaction.
- R3. Les commandes V-R2 et calib_report, et le contrôle § 4bis, n'ont laissé aucune trace de
  commande (pas de cmd.txt, pas de journal du sha256sum -c). Seul le run a sa ligne de commande
  (/usr/bin/time). L'ordre 4bis → V-R2 → calib_report n'est attesté que par les horodatages
  (08:07 / 08:10 / 08:10). Je l'ai rattrapé en refaisant 4bis (11/11 OK) et calib_report (même
  sortie), mais le prochain GO doit journaliser chaque commande.
- R4. Mentions héritées (point 5 de la demande) : confirmées en dur dans calib_report.py
  (l. 170 : `demand/provisional.parquet` ; l. 2688 : « Demande voiture seule »). Sans effet sur
  les chiffres : l'empreinte citée est bien c52027fd… et le moteur ne lit pas `classe`. La
  déclaration de la section finale est exacte. À corriger dans le code avant le GO final
  (protocole v3, point D : les couches deviendront lues, la mention deviendrait fausse).
- R5. Métriques recalculées non identiques au bit : 93 écarts au dernier chiffre (≈ 1e-15,
  ordre de sommation de polars). Rapport Markdown identique (à la ligne de commit près).
  Sans effet ; à savoir si une empreinte de metrics_*.json sert un jour de preuve.
- R6. « 4,5 Go » : /usr/bin/time donne 4 522 792 Kio (4,31 Gio, 4,63 Go). Typo d'unité.
- R7. GEH < 5 du verdict = 19,96 % ± 0,05 pts (calculé ici) ; « ± 0,1 » du rapport est un
  arrondi à une décimale, défendable, mais l'IC réel est deux fois plus étroit.

Vérifié par moi (commandes relancées, chiffres recalculés) :
- Binaire engine/target/release/cli : sha256 9ed25b26…f38a3, conforme. 14 fichiers de S6 v2 § 2 :
  sha256sum relancé, 14/14 conformes (15/15 avec le binaire). engine/ et pipeline/ : aucun
  changement entre e2c44c7 et 515f656 (seul tools/s7_* ajouté).
- Ligne de commande du run (run.log, /usr/bin/time) identique à S6 v1 § 4 ; variante Rivoli
  identique avec les substitutions de § 5. Sortie 0, 5:23.76 de mur, 1 980 % CPU (20 fils).
- § 4bis relancé : sha256sum -c --strict, 11/11 OK, code 0.
- Empreintes : edges_hourly 8156d690… (= out_sha256 de la provenance), provenance 5d179104…,
  V-R2 8f74712c… (verdict CONFORME, splits 0f93cc6a…), proxy_stock c47dee3e…, Rivoli
  bc479d0d… (V-R2 CONFORME, classée SENSIBILITÉ par le code, pas de verdict).
- V7-R1, dans provenance_demande.json : redraw = faux, demand_seed = null ; no_block_box = faux ;
  rel_gap = 0,001 et max_iterations = 100 (défauts du CLI, main.rs l. 473-474, aucune option
  passée) ; min_storage_veh = null, qui VAUT la valeur officielle : null = clé absente, le moteur
  prend unwrap_or(1) (network.rs l. 110), et le fichier de paramètres verrouillé dit
  explicitement « min_storage_veh … n'est PAS proposé : absent = 1, comportement de référence ».
  En plus : cycle_stuck_time_s = 30 = défaut DÉCISION PM N1 (DEC-log 2026-11-22), sans effet
  ici (rotations_cycle = 0) ; uturn_mode = osm (décision PM J1). V7-R1 : levée pour ce run.
- Physique du run (run.log, 10 graines) : injectés = arrivés (76 442 pour la graine 1),
  en_cours 0, non_routables 0, coincés 0, rotations 0, anneaux 0 : pas de perte, pas de gridlock.
  Affectation statique 15/15 convergée, écart max 9,75e-4.
- calib_report relancé avec la commande exacte du protocole, sorties redirigées vers le
  scratchpad (/tmp/claude-1000/s/207771993470/scratchpad/rerun2/). Le Markdown régénéré est
  identique au texte commité avant la section ajoutée, sauf la ligne « commit » (515f656 au lieu
  de d3348ad). Le texte commité jusqu'à la ligne précédant « ## Limites et mesures déclarées »
  a pour sha256 9084b02c…801788 : texte généré INTACT.
- Recalcul indépendant (mon code, pas calib_report), 27 séries toutes de calage, 62 jours, aucun
  jour hors calage lu. Somme horaire : 8 h −34,35 %, 9 h −36,40 %, 17 h −35,90 %, 18 h −36,67 %,
  19 h −37,69 % (IC ± 0,12 à 0,14) ; Σ C 12 598 / 12 783 / 12 568 / 13 070 / 13 186 : identiques
  au rapport. GEH < 5 par jour : 19,96 %, 6 762 unités (437 heures-jours à q nul exclues).
  États, base (a) : 6 147, 74,7 % bien classés, 94 / 1 461, kappa 0,056, « toujours fluide »
  76,2 % ; base (b) : 120, 72,5 %, 2 / 32, kappa 0,049, « toujours fluide » 73,3 % ; occupation
  simulée max 23,9 % ; 24 séries avec occupation. Tout concorde. NO-GO confirmé : les deux
  critères échouent d'un facteur > 3.
- Section finale contre les sources : limite 1 = ADR-010 p.36 tel que remplacé par ADR-012
  (run le 31 déc., sans 2.3) : fidèle. Limite 2 = ADR-010 p.42 : fidèle. Position principale L/2
  et sensibilités 20/40/80 m sans verdict = ADR-010 p.39 et S6 v2 second ajout : fidèle. Règle
  proxy « storage_fill × L ≥ d » = S8 l. 25 pour une arête seule ; extension aux chaînes : voir B1.
- proxy_stock réimplémenté : mêmes chiffres que le rapport (L/2 : 0 ; 20 m : 8 série-heures,
  110 / 1 461, 482 alarmes ; 40 m : 12, 319 / 1 461, 640 ; 80 m : 0) ; chaînes toutes contiguës
  (u de l'arête aval = v de l'arête amont) ; variante conforme au modèle de file de S8 : 0 partout.

Questions qu'un jury poserait sur ce résultat :
- Le moteur sous-estime de 36 % les débits de pointe et ne sature nulle part : qu'est-ce qui
  prouve que le défaut vient de l'offre et des entrées (ADR-012), et pas de la structure de la
  demande (r = 0,24) ?
- Pourquoi lancer un GO dont on n'attendait rien ? Qu'apprend-on de plus que S5/S7 ?
- La comparaison des états n'est jamais au-dessus de « toujours fluide » : à quoi sert un critère
  d'exactitude que la référence naïve dépasse seule ?
- Vos IC sont de ± 0,1 pt : ils ne mesurent que l'aléa du moteur. Quelle est l'incertitude
  réelle, demande comprise ?
- Votre mesure de file à 40 m donne 58 % de précision et à 80 m rien : comment une file peut-elle
  atteindre 40 m sans atteindre 20 m sur la même série (1345, 1548) ?
- Qui a choisi la règle d'extension aux chaînes du proxy, et pourquoi n'est-elle pas celle de la
  déclaration écrite avant le run ?
```
