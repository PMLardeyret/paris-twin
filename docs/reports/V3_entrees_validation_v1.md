# V3_entrees_validation_v1 : relecture de l'outil de ū, d'E5 et de P4 avant le calcul de C (validator, 2 janv. 2027)

Périmètre : `S10_protocole_go_v3_v3.md` § 5.1 à 5.7, § 6, § 8, § 9.1 (E5), § 9.4 (P4), ajout daté du 2 janv. ; ADR-013 p.6. Arbre relu : `main` = 659e0de. Aucune donnée réelle lue, aucun run du moteur, aucun comptage. Cargo lancé sur une copie `git archive HEAD` de `engine/` en scratchpad (l'arbre de travail a `engine/cli/src/main.rs` modifié par un autre agent, non relu ici).

## 1. Outil de ū (`pipeline/pipeline/ubar_v3.py`, d8544d9) : JUSTE

VERDICT : SIGNÉ AVEC RÉSERVES (aucun bloquant). **L'offre (A) peut utiliser ū calculé par cet outil.**

Conformité à la règle du 2 janv. pt 1, ligne par ligne :
- ū = Σ_c uvp_c N_c ÷ Σ_c N_c : l. 105-109 (`math.fsum`), rapport des sommes sur toutes les graines (une seule agrégation `group_by("classe")` sur toutes les lignes) : conforme, pas de moyenne des rapports par graine.
- N_c = Σ n, toutes sources (aucun filtre sur `source`), toutes arêtes, toutes heures de passage (aucun filtre sur `h_passage`), h_entree ∈ {6, …, 19} bornes incluses (`range(6, 20)`) : conforme.
- 10 graines exigées dans `main` (`GRAINES_GO`) : conforme au nombre.
- uvp lus dans `[vehicle.pcu]` de `docs/params_proposal.toml`, égalité exacte à la table du § 6 exigée, fichier suivi et sans modification non commitée exigés, commit écrit : conforme. La proposition de 659e0de porte bien car, taxi, van 1,0 ; hgv, bus 2,0 ; motorcycle 0,5.
- Classe absente de la table (dont « sans_classe ») : arrêt, contrôlé sur toute l'incidence : conforme (plus strict que le texte, sans effet sur ū).
- Écrits : ū arrondi à 12 décimales et brut, N_c, empreinte de l'incidence, commit ; variante « une fois » bordure seule (`edge_id` = `source`) publiée sans usage : conforme. Le schéma du moteur (`border::incidence_batch` : `source` texte = edge_id en décimal, `edge_id` Int32) rend le filtre `source == edge_id.cast(String)` correct.
- P2 : `--ubar-source` obligatoire, écart relatif ≤ 1e-12 sinon arrêt (`lire_source`) : conforme.

Recalculé par moi (cas construit à la main, 3 graines, lignes hors fenêtre h_entree 5 et 20, passage à h 20 gardé, deux entrées et « interne ») : N_c = car 6, van 2, taxi 5, hgv 2, bus 1 ; ū = (6 + 2 + 5 + 4 + 2) ÷ 16 = 19/16 = 1,1875 ; outil : 1,1875 exact. Variante bordure : (3 + 5 + 2) ÷ 9 = 1,1111… ; outil identique. Hors fenêtre : 90 ; outil : 90.

Réserves (non bloquantes) :
- U-R1 : seul le NOMBRE de graines est contrôlé (10), pas leur identité ; rien ne vérifie que ce sont les graines 1 à 10 des bilans a priori contrôlés par P4 (`S6_BORDURE_SHA256`). À écrire dans `offre_v3_ubar.json` et à contrôler contre la provenance du run `--border-only`.
- U-R2 : une ligne à `h_entree` nulle serait comptée hors fenêtre sans arrêt ; sans effet aujourd'hui (colonne non nullable dans le moteur), à noter.

## 2. E5 `--origin-scale` (b452818) : CONFORME au § 5.2 et au § 9.1

VERDICT : SIGNÉ AVEC RÉSERVES (aucun bloquant propre à E5 ; voir le point 4, qui ne met pas en cause le moteur).

- § 9.1 : « tronçons nés dans le secteur, composition conservée ; N des entrées = arrondi(cible) − départs à l'origine mis à l'échelle » : `origin_scale::scale` (T_h = arrondi(f_h n_h), plus forts restes en entiers sur T_h n_s ÷ n_h, strates (arête d'origine, classe)), `border::prepare_scaled` l. 396-412 et 461 : conforme. Tests annoncés (facteur 1 identique ; arrondi(f n) par heure ; déterministe par graine) : présents, plus conservation à chaque pas et invariance entre 1 et 20 fils.
- Les tests prouvent ce qu'ils annoncent : le décompte par heure et par strate est refait dans le test à partir des trajets (`born`, indépendant de `border`) et des trajets préparés (clé instant + itinéraire), tolérance nulle ; le cas « entrée observée » vérifie N = max(0, arrondi(C) − origine mise à l'échelle) avec au moins une entrée à origine non nulle.
- Limites des tests : (a) « facteur 1 = identique » compare `prepare` et `prepare_scaled` du même code ; l'identité avec le moteur d'AVANT E5 repose sur la non-régression S2_go (`03a75630…`, 10 bilans identiques), faite à 20 fils seulement (PERF.md l. 666) alors que le § 9.0 fixe la référence à 1 et 20 fils ; (b) non testés : entrée a priori absente de `--border-flows` (P = réserve + origine mise à l'échelle, réserve injectée entière) et borne k avec origine mise à l'échelle ; sans effet sur le GO, où les 38 entrées sont listées.
- Choix littéraux du sim-engineer (DEC-log, 1er janv.) : acceptés. Copie à même itinéraire et même instant : n'ajoute aucun aléa, mais crée des départs simultanés identiques (f > 1) ; à écrire comme artefact possible aux origines. Strates aux plus forts restes : total exact, composition à l'unité près, vérifié. Tronçon né sur une entrée = né dans le secteur : cohérent avec la source « interne » d'E6, mais c'est l'origine de l'écart du point 4. P = réserve + origine mise à l'échelle : sans effet hors borne k et entrées non listées.
- Rejoué par moi : `cargo test --release -p twin-core --test e5_origin_scale` 7/7 ; `--lib origin_scale` 2/2 ; `e6_incidence` 4/4 ; suite `twin-core` entière verte ; `cargo clippy --release --all-targets -- -D warnings` propre ; `-p cli` 9/9 hors `options_b3_p1`, qui échoue dans la copie seulement (il cherche `pipeline/pipeline/uturns.py` hors de `engine/`).

Réserves (non bloquantes) : E5-R1 (non-régression à 1 fil à rejouer avec le binaire d'E5, ou écrire pourquoi 20 fils suffit) ; E5-R2 (départs simultanés des copies à déclarer).

## 3. P4 `pipeline/pipeline/entrees_v3.py` (144a78c) : code fidèle au texte, mais le texte est incohérent (point 4)

VERDICT : REFUSÉ pour le démarrage de C sur données (deux bloquants, B1 et B2) ; le code est par ailleurs conforme.

Conforme (relu ligne par ligne) : C = min(M, Q_e), Q_e = s₀ voies φ ÷ ū ; r_h, r̄ (rapport des sommes 6..19), ρ_h écrêté à [0,5 ; 2] ; U = Σ ρ_{h_entrée} n_s ; non identifiée si Σ U < 5 % de Σ ρ P ; C1 μ̂ à δ = 1 sans plafond, alerte [0,5 ; 2,5], parts où μ̂ ρ P > Q publiées ; b_e = min(1,30 ; min_h Q ÷ (μ̂ ρ P)) ; « limitée » si b_e < 0,70 ; bornes δ_I [0,70 ; 1,30] ; résidu GEH, unilatéral par variable d'écart ≥ 0 sur les cellules contraintes (k ≥ 15 % sur ≥ 50 % des jours à k publié) ; `lsq_linear` bvls tol 1e-10 ; une passe ; E5 coupé : interne en terme connu, facteur 1 ; § 5.5 : R_e, R_{e,h}, seuils 2 et 0,5, heures 7-19 à P ≥ 25, largeur (plus petite des tronçons `ok`, moitié hors sens unique), n_larg = max(1, ⌊W ÷ 2,50⌋), T_largeur, T_classe (ĉ_g du groupe fusionné, non évaluable sinon), T_apriori, verdicts, aucun effet sur le calcul ; § 5.7 sans μ ni ρ, origines à l'a priori. Constantes du § 8 : toutes identiques (C_HEURES, C_Y_MIN, C_GEH0, C_CONTRAINT, C_DELTA, C_SIGMA, C_VIS_MIN, C_RHO, alerte μ̂, R_SIGNAL, L_VOIE_MIN ; pointe 8, 9, 17, 18, 19 du § 1). Étanchéité : cibles par `offre_v3.charger_admission` (lots de `splits_guard`), refus d'une série non de calage, `check_artifact` sur le fichier de bordure, tests « étanchéité » et « tenue jamais cible » verts. Contrôle des 10 empreintes a priori de S6 et du nombre 38 dans `main`.

Choix littéraux (DEC-log du 2 janv.) :
- δ = min(1, b_e) pour une entrée non identifiée : accepté ; le texte dit « δ_e = 1 imposé », mais le § 5.3 impose aussi x ≤ Q_e ; l'écart ne joue que si 0,70 ≤ b_e < 1. Ces entrées doivent être listées à part dans S12.
- Régularisation appliquée à δ_I : accepté (lecture naturelle de la somme sur les inconnues bornées), à écrire.
- P_I,h approché par les passages de l'incidence : accepté pour R_I (R_{I,h} = μ̂ ρ_h δ̂_I est exact, seul le poids de R_I change) ; mais le seuil P ≥ 25 véh/h s'applique alors à des passages, pas à des véhicules : à écrire (P4-R3).
- « Marges seules » sans régularisation : accepté ; le § 5.7 ne la nomme pas, à écrire en tête de la sensibilité.

Bloquants :
- **B1 (point 4)** : le modèle du § 5.2 n'est pas celui que le moteur injecte dès qu'une entrée porte des départs à l'origine ; voir § 4. Les tests de P4 n'y voient rien : le monde synthétique met `origine` = 0 à toutes les entrées (`_bilans`, l. 117 du test), et « flux prévu = flux injecté » ne contrôle que le TOTAL par entrée, avec `injecte`, une réécriture de la règle du moteur et non le moteur.
- **B2 (réserve S10v3-R, R4, condition du texte signé)** : § 5.5 : « La définition du champ [largeur_de_chaussee] … **à sourcer** avant le calcul ». Aucune source dans `data/SOURCES.md` ni dans un rapport depuis la signature. Le garde-fou ne peut pas tourner sur données avant.

Réserves (non bloquantes) :
- P4-R1 : Q_e de P4 égale la borne du moteur seulement si D est coupé (le test construit `surcharges(d_coupe=True)`) ; avec E4, la borne des entrées du moteur (`cap_vph`, issue de `capacity_factor` = φ) est en uvp/h et M en véh/h : à tester quand E4 sera codé.
- P4-R2 : `tenseur` moyenne sur les graines présentes dans l'incidence sans exiger les 10 graines du GO ni leur identité avec les bilans (§ 5.1 : « moyenne sur les 10 graines du GO »).
- P4-R3 : voir P_I ci-dessus.
- P4-R4 : les séries sans aucune mesure en pointe sont retirées des cibles (`mesurees`), filtre absent du § 5.1 ; effet à publier (nombre de séries retirées).

Tests rejoués : `uv run pytest tests/test_ubar_v3.py tests/test_entrees_v3.py` (depuis `pipeline/`, `PYTHONPATH=.`) : 24 verts ; couverture `ubar_v3` 95 %, `entrees_v3` 96 % ; `ruff check` propre.

## 4. Constat sur l'injection : incohérence du TEXTE, à corriger avant C ; le moteur n'est pas en cause

Le constat du calibration-scientist (DEC-log, 2 janv.) est juste, et il est plus large que « si E5 est actif ». Notations par (entrée e, heure h) : R = réserve, O = départs à l'origine sur e (a priori), P = R + O.
- Le § 5.2 écrit un flux d'entrée x = μ ρ δ_e P, donc sur P, réserve et origine comprises ; mais la prévision ŷ n'applique δ_e qu'à U_{s,e,h}, tiré de l'incidence de source e, qui ne contient que la réserve ; les départs à l'origine sont dans la source « interne » (E6, même population qu'E5) et prennent μ ρ δ_I, ou 1 si E5 est coupé.
- Le moteur injecte, conformément au § 9.1, une réserve N = arrondi(x) − O′ (O′ = origine mise à l'échelle).
- Écart entre la réserve injectée et la réserve prévue : μρ(δ_e − δ_I) O si E5 est actif ; (μρδ_e − 1) O si E5 est coupé ; pour une entrée observée, C·O÷P − O′ (le terme connu f applique C÷P à la réserve). Cas recalculé ici : R = 100, O = 20, μρ = 1,2, δ_e = 1,1, δ_I = 0,9 ; x = 158,4, O′ = 21,6, réserve injectée 136,8 contre 132 prévue (écart 4,8 = 1,2 × 0,2 × 20) ; E5 coupé : 138,4 contre 132 (écart 6,4) ; entrée observée à C = 150 : 128,4 contre 125 (écart 3,4).
- Conséquence : le total à l'entrée est bien x (donc x ≤ Q_e tient), mais μ̂ et δ̂ sont estimés sur une prévision ŷ qui n'est pas celle du flux que le moteur fera circuler ; la phrase du § 5.3 « le flux prévu est le flux injecté » n'est vraie que pour les totaux. Cet écart grandit avec μ̂ (aucune valeur attendue) et avec la part O÷P.

Ce qui doit changer (le problème est nommé ; la forme revient à PM et au calibration-scientist) :
1. **Texte** : un ajout daté au § 5.2-5.3, signé par PM AVANT C, qui fixe une définition unique du flux d'une entrée listée, pour que le flux écrit dans `bordure_magenta_v4` soit celui que ŷ suppose : réserve au facteur de l'entrée et départs à l'origine au facteur de la source interne (ou à 1 si E5 est coupé), et non μρδ_e × P. La même définition doit régir b_e, « limitée par la capacité », R_e, T_largeur et T_classe, et le terme connu f des entrées observées (réserve = C − O′, et non C × R ÷ P).
2. **Pipeline (P4)** : appliquer cette définition dans `estimer`, `fichiers` et `garde_fou`, et ajouter au monde synthétique des entrées à `origine` > 0, E5 actif et coupé, avec une prévision refaite à la main sur la réserve réellement injectée. Repasse par le validator (code et tests seulement).
3. **Moteur** : rien. Sa règle N = arrondi(C) − O′ est celle du § 9.1 ; c'est la seule qui garde le total observé à une entrée observée.
4. Avant la décision, sans observation : publier, à partir des 10 bilans a priori déjà hachés, Σ O ÷ Σ P par entrée et au total sur 6 à 19 h. Si PM préfère publier l'écart comme limite plutôt que corriger, le seuil de « négligeable » doit être écrit AVANT de lire cette part ; sans seuil écrit d'avance, c'est une correction, pas une limite.

## Verdict global

- **L'outil de ū est-il juste ? OUI** (SIGNÉ AVEC RÉSERVES U-R1, U-R2). L'estimation de l'offre peut l'utiliser.
- **Le calcul des entrées (C) peut-il démarrer sur données ? NON** (REFUSÉ) : B1 (le modèle du § 5.2 n'est pas celui que le moteur injecte ; ajout daté de PM, puis P4 corrigé et revu par le validator) et B2 (définition de `largeur_de_chaussee` à sourcer, condition du texte signé). E5 : conforme (réserves E5-R1, E5-R2).

```
VERDICT : REFUSÉ (démarrage de C) ; SIGNÉ AVEC RÉSERVES (outil de ū, E5)
Bloquants :
- B1 : flux d'entrée du § 5.2 (μρδ_e P) différent du flux que la prévision suppose dès que O > 0 ; écart de réserve μρ(δ_e − δ_I)O, (μρδ_e − 1)O (E5 coupé), C·O÷P − O′ (observées) ; tests de P4 aveugles (origine = 0 partout).
- B2 : largeur de chaussée BD TOPO non sourcée, alors que le § 5.5 l'exige avant le calcul.
Réserves (à documenter dans le mémoire) :
- U-R1, U-R2 ; E5-R1, E5-R2 ; P4-R1 à P4-R4 (ci-dessus).
Vérifié par moi (commandes relancées, chiffres recalculés) :
- pytest 24/24, couverture 95 et 96 %, ruff propre ; cargo e5 7/7, lib 2/2, e6 4/4, twin-core vert, clippy propre (copie de HEAD en scratchpad).
- ū à la main : 19/16 = 1,1875 (outil identique) ; variante 10/9 ; hors fenêtre 90.
- Écarts d'injection à la main : 4,8 ; 6,4 ; 3,4 véh/h sur un cas construit.
Questions qu'un jury poserait sur ce résultat :
- Pourquoi un trajet né sur une arête d'entrée suit-il le facteur des origines internes et non celui de l'entrée qu'il emprunte ?
- Quelle part du flux entrant du secteur part d'une arête d'entrée, et que devient μ̂ si on la traite autrement ?
- ū est pondéré par les passages : pourquoi la composition vue par une boucle et non celle des véhicules ?
```
