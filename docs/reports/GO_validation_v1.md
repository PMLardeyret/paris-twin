# Validation de l'étape f (GO provisoire v1), validator, 28 déc. 2026

Objet : `docs/reports/GO_provisoire_v1.md`, run `results/sim/S2_go`, `calib_report --go-secteur`, `go_secteur.py`, `tools/go_diagnostic.py`, levée de S2E-B1. Diff non commité du 28 déc. (HEAD `0a55e52`).

VERDICT : SIGNÉ AVEC RÉSERVES. Le NO-GO provisoire et ses deux chiffres sont signés. Ce qui a été signé est l'état du diff au 28 déc. ; les bloquants V-B1 à V-B4 sont à lever avant tout nouveau chiffre de GO et avant le GO final du 19 janv.

## Bloquants (à corriger avant d'aller plus loin)
- **V-B1. Une série dupliquée est notée deux fois (ADR-002, ADR-009 p.5).** Les séries 1306 et 1308 sont la même mesure. Sur les jours de calage, leurs seules heures avec un `q` non nul sont les mêmes 144 (6 jours × 24 h), et les valeurs sont identiques sur 144/144. La règle K3 ne les relie pas : aucune paire dans `doublons_k3_paires_v3`. Elles sont notées sur des arcs différents (102 d'un côté, 103 et 104 de l'autre ; M = 230 contre 15). Effet sur ce NO-GO (calculé ici) : sans 1308, la somme passe de −41,4/−42,4 % à −39,4/−40,7 % et le GEH de 19,4 à 19,5 %. Le verdict ne change pas, mais la règle est violée dans l'ensemble noté.
- **V-B2. ADR-009 p.5 annonce « 29 séries », ce qui ne peut pas être tenu. Décision de PM requise.** La première donnée de la série 6743 date du 2025-12-22 à 12 h, après le dernier jour de calage (12-18) et après tous les jours de validation et de réserve. Au plus 28 séries sont donc mesurables, et 27 séries distinctes après V-B1 : 28 × 21 × 5 = 2 940 heures-capteurs au lieu des 3 045 annoncées. Le garde-fou `SERIES_ATTENDUES = 29` compte les séries appariées, pas les séries mesurées : il laisse passer une série vide. La partie générée du rapport dit « 29 séries », le diagnostic dit 28.
- **V-B3. Le rapport généré affirme des choses fausses sur les entrées du run (à corriger avant le commit).**
  - § « Écarts » 6 : « Feux `reconstructed` (Webster par classe de voie) ». Le run utilise les 92 plans de la référence synthétique A.
  - Même point, et § « En-tête » : « paramètres `engine/core/tests/data/params_v1.json` … DIFFÉRENT » et « issus d'une fixture ». Le run utilise `params.json` `4231960d`, la conversion officielle. Remarque : les valeurs `vehicle` utilisées pour l'occupation (5,5 / 7,5) sont identiques dans les deux fichiers.
  - § « Écarts » 7 : « 10 graines non lancées ».
  - § « Écarts » 1 : 17,1 % (GEH sur la moyenne des jours, une information) est présenté comme le GEH de pointe, à côté du verdict de 19,4 %.
  - Origine : un modèle de texte de `calib_report` qui n'a pas suivi le mode GO. C'est du code, donc la correction repasse par le validator, en relecture du diff seulement.
- **V-B4. Le critère ne répond plus à sa propre question. Décision de PM requise (contradiction avec un critère annoncé).** PROGRAMME l. 47 dit que le GO « juge le moteur, pas la demande » et qu'un NO-GO réduit le périmètre « au secteur à flux de bordure figés ». Or le test tourne déjà sur ce périmètre réduit. Et le diagnostic, que je confirme, montre que le test juge la demande et l'affectation, pas le moteur :
  - l'offre ne mord jamais : occupation simulée max 0,27, 97 % de station-heures fluides, vitesses à la limitation ;
  - aucune correction de la demande n'est sur le chemin du sprint.

  Un NO-GO n'a donc aucune conséquence définie. Les agents ne peuvent pas trancher ce point.

## Réserves (à documenter dans le mémoire ; une ligne chacune dans RESERVES.md)
- R1. **S2E-B1 levée.** Je l'ai vérifié en relançant le verdict sur 4 runs : `S2_go` donne NO-GO. `refC`, `s1150` et `borderk` sortent en « SENSIBILITÉ », avec leurs motifs. Ce qui reste : `go_motifs_sensibilite` ne contrôle pas `--no-block-box`, `--min-storage`, `--uturns-legacy` / `--uturns-interdits`, `--redraw` / `--demand-seed`, `--frozen-zone`, le fichier `--intersections` ni `drain_h`. Un run qui utilise ces options sortirait avec un verdict. Pour `S2_go`, la provenance montre les valeurs par défaut.
- R2. **Somme horaire.** À chaque heure, « jours communs » = 0. La somme additionne des moyennes calculées sur des jours différents : 1 jour pour 1325, 6 pour 1306, 1308 et 1554, 47 à 62 pour les autres. C'est conforme à ADR-010 p.14, mais il faut l'écrire.
- R3. **Moyenne sur la chaîne d'arêtes (BB-R3).** Dans trois séries, le débit varie fortement le long de la chaîne : 5024 (×66), 4947 (×18), 1324 (×4). En contrôle seulement, prendre l'arête au plus fort débit au lieu de la moyenne donne une somme de −36,8 à −37,8 % et un GEH de 22,3 % (calculé ici). L'incertitude due à l'appariement vaut donc environ 5 pts sur la somme. Elle ne renverse pas le verdict.
- R4. **IC ± 0,1.** Ils ne reflètent que l'aléa du moteur : même liste de trajets pour toutes les graines (`redraw` = faux). Ce n'est ni une précision sur la demande ni une précision du résultat.
- R5. **Étiquetage des figures.** Les trois figures `GO_provisoire_v1_*.svg` portent « PROVISOIRE », mais pas « référence synthétique » (feux A).
- R6. **Référence fausse dans le diagnostic.** Le § 3 attribue la « correction bornée à +30 % » à la « tâche 2.4 ». Or 2.4 désigne les couches 2RM, utilitaires, etc. (PROGRAMME l. 41) ; la borne de ±30 % vient de ROADMAP 5a.
- R7. **Le facteur d'échelle de la demande a été calculé sur `network_paris.parquet`.** Les identifiants et la topologie sont les mêmes que dans v12c_v3, mais 340 des 1 768 arcs de capteurs ont un nombre de voies différent. Écart mineur, à mentionner.
- R8. **Plausibilité.** Aucune vitesse au-dessus de la limitation, aucun débit au-dessus de 1 800 × voies (max 840 véh/h/voie), 0 véhicule coincé, 0 débordement. Mais l'occupation critique (10-18 %) et l'état saturé ne sont jamais testés, puisque l'occupation simulée ne dépasse pas 0,27.

## Recherche d'un bug qui expliquerait le M/C médian de 0,54 (aucun trouvé)
- **Unités.** Aux 6 entrées observées, Σ M / Σ q_obs = 1,004 sur 6-19 h. Le débit simulé est donc bien en véh/h, comme q.
- **Heures et fuseau.**
  - `t_start_local` = UTC+1 de janvier à mars et en novembre-décembre, UTC+2 d'avril à octobre.
  - Corrélation entre M et q_obs aux entrées : 0,9998 au décalage 0, contre 0,955 et 0,963 à ±1 h.
  - Sur 6-19 h, les profils normalisés de M et de C diffèrent de 0,6 pt au plus, et M/C reste entre 0,48 et 0,61.
- **Demande « 8-19 h ».**
  - La demande couvre 0 à 86 399 s, avec 1 023 502 départs entre 6 h et 20 h.
  - Le fichier est déjà multiplié par le facteur : 589 707 × 2,356 ≈ 1 388 980 trajets. Aucun facteur n'a été oublié.
- **Départs hors secteur perdus.**
  - Conservation vérifiée sur les 10 graines : injectés = arrivés = 75 261, 0 en cours, 0 coincé.
  - 15 969 trajets de la demande partent du sous-réseau entre 6 h et 20 h, soit exactement le nombre « origine secteur » du run.
  - `border::prepare` découpe chaque traversée du secteur et refuse un tronçon qui entrerait ailleurs que par une entrée.
  - Non vérifié : la comparaison avec un run Paris entier sur la même demande. Il n'en existe pas, et les runs Paris existants sont bloqués (Edie 0,4 km/h).
- **Correspondance arêtes-séries.** Aucune paire K3 parmi les 29 séries. Les `edge_id` sont identiques entre les deux réseaux. Mais il y a V-B1 et R3 : ensemble, ils expliquent environ 6 pts de la somme, pas 42.
- **Ce qui conforte l'attribution à la demande (calculé ici, depuis `demand_provisional_stats.json`).** Le facteur 2,356 égalise les SOMMES sur 501 stations. Après mise à l'échelle, la médiane de C / M sur ces stations vaut 1,70, soit un M/C médian d'environ 0,59 sur tout Paris. Le 0,54 du secteur est donc le même phénomène : charges a priori concentrées sur peu d'arcs (r = 0,23). Ce n'est pas un défaut de l'extraction du secteur.
- **Conclusion sur le diagnostic du rapport.** Il est défendable : offre non limitante, demande a priori et affectation figée. Deux corrections sont nécessaires :
  - « 1306/1308 : à contre-vérifier » est maintenant prouvé (V-B1) ;
  - l'incertitude d'appariement (R3) est à ajouter.

## Vérifié par moi
- **Mon propre code** (`/tmp/claude-1000/s/207771993470/scratchpad/recalc.py`), avec une sélection des séries indépendante : partition des plis, jumelles par union-find, filtre `usable`, secteur noté.
  - J'obtiens les mêmes 29 séries, dont 28 mesurées, et 6 792 unités.
  - GEH < 5 par jour : **19,43 % ± 0,14**.
  - Somme, heure par heure (8, 9, 17, 18, 19 h) : **−41,54 / −42,12 / −41,41 / −41,35 / −42,45 %**.
  - GEH sur la moyenne des jours : 16,93 %. M/C médian : 0,543, avec 22 séries sur 28 sous 0,8.
- **Moteur relancé** avec la commande de `cmd_run_go.sh` (vers `results/sim/validator_rerun_S2_go`, 23,7 s) : `edges_hourly.parquet` est identique au bit près (sha256 `05b577f2…a034`). Les bilans de bordure des graines 1, 5 et 10 sont identiques.
- **`calib_report --go-secteur` relancé** sur 4 runs (vers `results/calibration/validator_rerun_f`). La sortie de `S2_go` est identique au rapport livré, hors titre et chemins des figures. `tools/go_diagnostic.py` relancé : JSON identique.
- **Tests.**
  - `python -m pytest` : 373 passés, 2 ignorés.
  - `ruff check` : propre ; `ruff format --check` : 278 fichiers déjà formatés.
  - `cargo test --locked --release` : 92 passés, 4 ignorés.
- **Trois chiffres recalculés au hasard.**
  - Part des entrées a priori : 13 467 / (13 467 + 9 136) = 59,6 %, aucune entrée-heure bornée.
  - Simulé fluide : 337 / 349 = 96,6 %.
  - Pointe agrégée : Σ C = 66 274, Σ M = 38 588, soit −41,8 %.
- **Fuites.**
  - Observé lu sur les 62 jours de calage seulement ; une assertion vérifie qu'aucun jour de validation ou de réserve n'est lu.
  - Aucune station tenue et aucune jumelle de tenue dans le secteur noté.
  - Les 12 jumelles retirées sont les jumelles `usable` ; ADR-010 p.15 en compte 14, dont 2 non `usable`.
  - V-R2 : `verif_demande_tenues_s2_go.json` est CONFORME.
  - Pour la série 6743, je n'ai lu que l'étendue des dates, pas les valeurs.
- **Note.** Le hook `guard-bash` a bloqué une commande en LECTURE seule qui citait le fichier de splits (il l'a prise pour une écriture). Je l'ai lu avec l'outil Read et `splits_guard.SPLITS`, sans rien écrire.

## Questions qu'un jury poserait
- Le GO devait juger le moteur. Le moteur n'atteint jamais la congestion (occupation max 0,27). Qu'a-t-on validé, exactement ?
- Pourquoi un facteur d'échelle unique, qui égalise les sommes à Paris, devrait-il reproduire les débits d'un secteur central, alors que r = 0,23 ?
- Comment deux identifiants de la Ville portant la même série ont-ils échappé à la règle K3, et combien d'autres cas de ce genre existe-t-il hors du secteur ?
- Pourquoi annoncer 29 séries quand l'une d'elles n'existe qu'à partir du 22 déc. 2025 ?
- Que signifie un IC de ± 0,1 pt quand les 10 graines partagent la même liste de trajets ?
- Si le NO-GO ramène au secteur à frontière figée, où le GO a déjà été jugé, quel est le plan B ?
