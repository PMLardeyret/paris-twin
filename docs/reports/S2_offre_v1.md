# 2.6 : calage rapide de l'offre, sprint GO étape e (v1)

28 déc. 2026, calibration-scientist. PROGRAMME 2.6, ROADMAP 1d, réserves AUD-R4 et PORTE1-R2. **Aucune métrique du GO lue, aucun run lancé.** Les seules entrées sont les nuages débit-occupation observés et, pour un diagnostic, les plans de la référence A (S2_feux_v1). `data/params.toml` reste inchangé et le GO provisoire tourne avec lui. Rien n'est commité.

## Verdict
| Grandeur | Valeur actuelle | Observé (calculé ici) | Proposition |
|---|---|---|---|
| `supply.saturation_flow_vphgpl` | 1 800 véh/h de vert/voie | **Non identifiable.** Une boucle en section courante, à l'heure, mesure s × g/C, pas s. Capacité horaire par voie observée (enveloppe) : médiane 362 véh/h [IC 95 % 336-393] à 30 km/h ; p90 707 et maximum 983 sur les voies uniques | **Pas de changement.** Plage de sensibilité : 1 150 à 2 000 (dérivation ci-dessous) |
| Occupation critique à 30 km/h | modèle : 0,33 (s × l_eff / v, arc sans feu ; AUD-R4) | **17 %** [15-21] sur les 104 séries à branche descendante ; 15 % [13-17] sur les 211 séries | Nouvelle constante de test : 0,15-0,21 (bande d'un test T3bis sur arc à feux, sim-engineer) |
| Occupation critique à 50 km/h | modèle : 0,198 | 11 % [9-19] (21 séries) ; 11 % [9-15] (57) | Constante de test : 0,09-0,19 |
| Seuils d'état (Ville, 15 / 30 / 50 %) | inchangés | L'occupation critique observée à 30 km/h (15-17 %) tombe à la frontière fluide / pré-saturé | **Pas de changement** : les seuils sont cohérents avec les données |

En une phrase : **les données ne distinguent pas s de 1 800**. En revanche, elles montrent que la capacité par voie du modèle dans le secteur est trop forte d'un facteur 1,6 à 4,4. Le levier est la part de vert de la référence A, plus que s.

## Données (splits respectés)
- **Stations** : 724 stations admises par `feux_reference.stations_admises`, soit 714 de calage hors jumelles des tenues (ADR-010 p.15) et 10 de bordure (entrées visibles). Les stations sont lues par `splits_guard` (split `0f93cc6a…c8b4`).
- **Séries** : 507 séries, une par groupe K3 (représentant, arcs `usable` de `sensor_edges_v3`, ADR-002). 358 ont des arcs homogènes en voies et en vitesse.
- **Heures** : 62 jours de calage, 497 720 heures-séries `usable` avec q et k présents. 375 séries sont estimées (≥ 200 h, enveloppe sur ≥ 4 classes).
- **Preuve d'étanchéité** (`--verif`) : on multiplie par 3 toutes les lignes non admises (autres stations, autres jours, tenues, jumelles, validation, réserve) et la table reste identique. Le témoin (lignes admises × 1,5) la change. **CONFORME.**

## Méthode (fixée avant tout chiffre ; constantes en tête de `pipeline/pipeline/offre_calage.py`)
- **Nuage d'une série** : heures (q / voies, k en %). Les voies viennent du réseau v12c v3.
- **Enveloppe** : quantile 95 % du débit par classe de 2 points d'occupation, sur les classes d'au moins 5 h.
  - q_cap = maximum de l'enveloppe ; k_crit = centre de la classe où ce maximum est atteint.
  - « Branche descendante » : au moins une classe au-delà de k_crit + 5 points.
- **Occupation du modèle à q_cap** : q_cap × l_eff / v_limite, avec l_eff = 5,5 m (params.toml). C'est la convention de `loop_occupancy` à vitesse libre, sans file.
- **Vitesse implicite au maximum** : q_cap × l_eff / k_crit (Edie).
- **Agrégats** : par vitesse limite. On donne la médiane et l'IC 95 % bootstrap (2 000 tirages, graine 20261228).

## Résultats (séries homogènes ; `data/processed/offre_calage_v1_stats.json`)
| Vitesse, sous-ensemble | n | q_cap (véh/h/voie), médiane [IC 95 %] | k_crit (%) | Occupation du modèle à q_cap (%) | Vitesse implicite (km/h) |
|---|---|---|---|---|---|
| 30 km/h, toutes | 211 | 362 [336-393] | 15 [13-17] | 6,6 [6,1-7,2] | 14,0 [12,2-16,2] |
| 30 km/h, branche descendante | 104 | 349 [312-397] | 17 [15-21] | 6,4 [5,7-7,3] | 11,6 [10,1-13,9] |
| 30 km/h, secteur | 20 | 285 [225-352] | 12 [8-18] | 5,2 [4,1-6,5] | 14,0 [11,2-17,5] |
| 50 km/h, toutes | 57 | 370 [288-439] | 11 [9-15] | 4,1 [3,2-4,8] | 17,6 [13,7-23,0] |
| 50 km/h, branche descendante | 21 | 392 [263-485] | 11 [9-19] | 4,3 [2,9-5,3] | 24,0 [8,6-26,0] |

Débit par voie selon le nombre de voies, à 30 km/h (médiane / p90) :

| Voies | Médiane / p90 (véh/h/voie) | Débit de la série, médiane |
|---|---|---|
| 1 | 476 / 707 (n = 61) | 476 |
| 2 | 321 / 555 (n = 107) | 641 |
| 3 | 340 / 481 (n = 37) | 1 019 |

Le débit par voie ne croît pas avec le nombre de voies. Causes probables : voies de bus ou de stationnement comptées dans `lanes` (diagnostic seulement, aucune proposition de multiplicateur : effectifs et contrôles insuffisants).

**Diagnostic, secteur, référence A** (20 séries dont un arc est servi par un plan ; `S2_feux_plans_v1.csv`, empreinte `c2ab9173…`) :
- g/C effectif médian = **0,81** ;
- capacité du modèle = 1 800 × 0,81 = **1 460 véh/h/voie**, contre une capacité observée médiane de 331 véh/h/voie (maximum 702) ;
- s qui ferait de q_cap la capacité du modèle : médiane 445, maximum 866.

Circularité : les verts de A viennent des débits de calage (S2_feux_v1, point 1 du validator). Le g/C de 0,81 vient du partage Webster quand le y de l'approche est faible ; le plancher piéton n'est pas appliqué (S2_feux_v1, « Reste à faire »).

## AUD-R4 et PORTE1-R2 : lecture
1. **Ce que mesure le 0,33.** C'est l'occupation d'un arc **sans feu** qui écoule s = 1 800 véh/h/voie à 30 km/h (test T3). Sur un arc à feux, le modèle plafonne à s × g/C. Son occupation critique vaut donc au moins s × g/C × l_eff / v, à quoi s'ajoute la file sur l'arc (l'occupation du moteur est une moyenne sur l'arc). Calculé ici :
   - **26,8 %** avec le g/C médian de A dans le secteur (0,81) ;
   - 16,5 % avec g/C = 0,5.
2. **L'observé.** k_crit = 15-17 % à 30 km/h. C'est cohérent avec les seuils de la Ville et proche de la bande 12-15 % de Natterer et al. (params.toml, source à vérifier).
3. **Conséquence.** AUD-R4 passe de 0,33 à environ 0,27 (borne basse) dans le secteur. **La réserve n'est pas levée.** Le modèle n'aurait une occupation critique d'environ 17 % que si s × g/C ≤ 0,17 × 30 000 / 5,5 = 927 véh/h/voie. Avec g/C = 0,81, cela demande s ≤ 1 143 ; avec g/C = 0,5, s ≤ 1 855.
4. **Risque pour le GO** (prévision, non mesurée, aucune métrique du GO lue). Le modèle offre 1 460 véh/h/voie là où les boucles plafonnent à environ 330. À demande observée, son occupation restera donc proche de q × l_eff / v, soit environ 6 %. Les états pré-saturé et au-delà seront sous-représentés, ce qui menace le critère « état ≥ 2/3 ». À dire dans le rapport GO.

## Proposition (docs/params_proposal.toml, section `offre_calage`)
- **`supply.saturation_flow_vphgpl`** : 1 800 inchangé. Plage de sensibilité 1 150-2 000.
  - Le bas (1 150, arrondi de 1 143) est le s qui aligne l'occupation critique du modèle (borne basse, g/C de A) sur l'observé.
  - Le haut (2 000) est le « défaut idéal » FHWA cité dans params.toml.
  - Ce n'est **pas** une estimation de s : avec g/C = 0,5, l'observé est compatible avec 1 800.
- **`supply.critical_occupancy_obs_30kmh`** = [0,15 ; 0,21] et **`_50kmh`** = [0,09 ; 0,19] (IC 95 % de la médiane, séries à branche descendante), pour un test T3bis du moteur (arc à feux). Les clés `critical_occupancy_min/max` actuelles (test à 70 km/h) restent inchangées.

## Test en sensibilité (hors GO, étiqueté)
- **Fichiers** : `uv run python -m pipeline.offre_calage --sens s1150_kcrit_refA=1150 s2000_fhwa_ideal=2000`. Chacun est une copie de `params.json` dont seule la clé `saturation_flow_vphgpl` change, avec un champ `etiquette_sensibilite`. Empreintes :
  - `data/processed/params_sens_offre_s1150_kcrit_refA.json` : `ef9fae85263ee730bb15596c17300b41133c79272b0c5d49ac5625df94efce58` ;
  - `data/processed/params_sens_offre_s2000_fhwa_ideal.json` : `71f49b141b0bef6038de348e6e930ebcbe7cba0d09eba23d1c64ec68f4ac8507`.
- **Run** : la commande 2.8 de S2_feux_v1, avec `--params <fichier>`, une sortie dans `results/sim/S2_sens_offre_<étiquette>/` et au moins 3 graines. À lancer **après** le GO provisoire, rapporté à part sous l'étiquette « SENSIBILITÉ, hors GO ».
  - Lecture : somme horaire, GEH et matrice d'états contre le GO.
  - Si s1150 améliore les états sans dégrader les débits, c'est la part de vert qu'il faut revoir (plancher piéton, décision de PM), pas s.
- **Non vérifié** : le moteur ignore-t-il la clé `etiquette_sensibilite` ? Serde n'a pas de `deny_unknown_fields` dans `params.rs`, mais aucun run ne l'a montré. À confirmer par sim-engineer au premier run.
- **Plus pertinent, mais hors de mon rôle** : une sensibilité sur g/C (plancher piéton, ou g/C plafonné), à demander à sim-engineer et à décider par PM.

## Limites
- **Pas de temps horaire.** FHWA mesure les capacités au quart d'heure ; l'heure lisse les pics, donc q_cap est sous-estimé.
- **Débit limité par la demande.** Seule la moitié des séries à 30 km/h montre une branche descendante. Ailleurs, q_cap est une borne basse.
- **Position des boucles.** Elle n'est pas connue par rapport à la ligne d'arrêt. Une boucle remontée par la file d'aval explique des k élevés à faible débit (blocage d'aval, pas capacité propre).
- **Observables différentes.** L'occupation du modèle est une moyenne sur l'arc, celle de la boucle est ponctuelle : la comparaison n'est exacte qu'à vitesse libre.
- **Voies.** Les `lanes` d'OSM / BD TOPO incluent probablement des voies non circulées.
- **Sources à vérifier.** l_eff = 5,5 m et la bande 12-15 % (Natterer et al.) sont marquées « SOURCE A VERIFIER » dans params.toml.
- **Secteur.** Pas de série homogène à 50 km/h dans le secteur.

## Fichiers (SHA-256)
| Fichier | SHA-256 |
|---|---|
| `pipeline/pipeline/offre_calage.py` | voir git (non commité) |
| `data/processed/offre_calage_v1.parquet` (une ligne par série) | `322f67cb4af22734d8aa9c18702ab6d914841fe46a2e1eb3766b9c9136aa2a24` |
| `data/processed/offre_calage_v1_stats.json` | empreintes des entrées dans `entrees_sha256` |
| Entrées | `counts` `aa9fa399…`, `sensor_edges_v3` `5414cfbe…`, réseau v12c v3 `d09e7638…`, paires K3 v3 `738534bf…`, `params.json` `4231960d…`, score `5114b637…` |

Reconstruction (depuis `pipeline/`) : `uv run python -m pipeline.offre_calage --force`, puis `--verif`. Déterministe : tri par station, bootstrap à graine fixe.

## Tests
`tests/test_offre_calage.py` : 12 tests sur données synthétiques, couverture du module 83 %.
- enveloppe : capacité et k_crit retrouvés, borne basse sans branche descendante, séries courtes écartées ;
- formules d'occupation du modèle et d'Edie ;
- bootstrap déterministe ;
- filtre stations / jours ;
- homogénéité et doublons K3 ;
- g/C de la référence A ;
- `build` et `main` ;
- fichier de sensibilité à une seule clé changée.

`pytest` complet : 361 passés, 2 ignorés. `ruff check` et `ruff format --check` : verts sur tout le dépôt.

## À contre-vérifier par le validator
1. Étanchéité : `--verif`, et le choix d'admettre les 10 stations de bordure (précédent : `feux_reference`).
2. L'argument « s non identifiable » et la dérivation de 1 143 : 0,17 × 30 000 / 5,5 / 0,811.
3. Le g/C médian de 0,81 de la référence A, lu dans `S2_feux_plans_v1.csv` (min sur les arcs servis de chaque série).
4. L'affirmation que le 0,33 vaut pour un arc sans feu (test T3, `truth.rs` l. 397).
5. AUD-R4 : à garder ouverte ou à requalifier (la valeur de 0,27 est une borne basse analytique ; le modèle n'a pas été mesuré).
