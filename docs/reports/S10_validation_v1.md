# S10 validation v1 : relecture de la méthode du protocole v3 du GO final (S10_protocole_go_v3_v1)

31 déc. 2026, validator. Commande : ADR-012 (décision 2 : méthode signée avant tout run). Objet : `docs/reports/S10_protocole_go_v3_v1.md` au commit 9c205cb. Méthode seule : aucun run, aucun estimateur, aucun pytest. Lu : code (`splits_guard`, `feux_reference.stations_admises`, `offre_calage`, `calib_report`, `engine/core/src/sim.rs`, `network.rs`, `border.rs`, `engine/cli/src/frozen.rs`), schémas et effectifs (fichiers de calage uniquement, via `splits_guard`). Non lu : `results/sim/GO_v2*`, `docs/reports/GO_provisoire_v2*`, toute donnée de station ou de jour tenus à l'écart, le fichier de splits lui-même (le hook bloque même sa lecture par empreinte : son SHA n'est pas revérifié ici).

```
VERDICT : REFUSÉ
```
La méthode est solide dans son ensemble (ordre offre avant demande, estimateurs fermés, étanchéité prouvée par brouillage, circularités déclarées, une seule lecture des tenues). Elle n'est pas signable en l'état pour neuf points précis, tous corrigeables sans nouvelle conception. La relecture suivante ne portera que sur ces neuf points.

## Bloquants (à corriger avant signature ; correction attendue)

**S10-B1. φ_e ≤ 1/γ_e autorise un débit de saturation non physique (§ 3.2 point 6, § 12.1).** Avec γ_e = 0,3, la règle accepte φ_e jusqu'à 3,3, soit 6 000 uvp/h par voie de vert. Le texte dit lui-même que l'excès est « un défaut du plan, pas de s », puis il le loge dans s. En phase 4, ce s gonflé ferait payer très cher chaque seconde de vert retirée à ces approches : le gain serait mal attribué. *Correction :* plafonner φ_e à 1 (s ≤ 1 800 uvpd/h, Certu p.158, déjà cité au § 12.1). Lister les arêtes plafonnées avec c_s, γ_e et l'écart. Mettre la variante 1/γ_e en sensibilité, sans verdict.

**S10-B2. La descente vers l'arête de contrôle ignore les convergences (§ 3.2 point 2).** La descente continue « tant que le nœud n'a qu'un successeur ». Un nœud à un successeur et plusieurs prédécesseurs est une convergence : l'approche à feux en aval porte aussi d'autres affluents. Lui donner c_s, le débit d'un seul affluent, comme capacité sous-estime sa capacité. S5_offre_audit_v1 § 2 (erreur 2) ne parle que des bifurcations. *Correction :* arrêter la descente à tout nœud qui a plus d'un successeur ou plus d'un prédécesseur (demi-tours exclus), puis appliquer la règle de repli existante (dernière arête de la chaîne, γ = 1). Publier le nombre d'arêtes touchées.

**S10-B3. Le modèle de prévision de C n'est pas celui qui est injecté (§ 5.2 et 5.3).** x_{e,h} est plafonné à Q_e, mais ŷ = f + μ Σ δ U est linéaire sans plafond. Comme A divise Q_e par environ 3 à 9 sur les entrées a priori, et que μ̂ est attendu au-dessus de 1, le plafond va mordre. C estimera alors des δ que la simulation ne pourra pas injecter. *Correction :* dans C2, borne haute de δ_e = min(1,30 ; min_h Q_e / (μ̂ ρ_h P_{e,h})). Si cette borne tombe sous 0,70, l'entrée est classée « limitée par la capacité », δ_e est fixé à cette borne et l'entrée est listée. En C1, publier la part des cellules où le plafond mord avec δ = 1.

**S10-B4. ū sert dans A mais n'est calculé qu'après (§ 0, § 3.2 point 4, § 3.3, § 10.1 points 3 et 5).** φ_e et φ_g contiennent ū, alors que ū sort de `--border-only` à l'étape 5. Le recalcul de φ après coup serait invisible. *Correction :* exécuter `--border-only` (ū, incidence) avant A, ou faire publier par A des capacités en véh/h et ne calculer les φ qu'une fois, après ū. Écrire lequel des deux, et que les φ proposés au fichier de paramètres sont ceux de ce seul calcul.

**S10-B5. Des effectifs et chiffres sont faux ou périmés (§ 1, § 3.3, § 5.3, § 11).**
- Groupes de classe : le § 3.3 annonce primary 132 (67 à branche descendante), secondary 129 (62), tertiary 31 (8), residential 10 (6). Ce sont les séries à vitesse modale de 30 km/h, **sans** le filtre « voies homogènes, tous arcs ≤ 30 km/h » que le § 3.3 définit. Sur la population définie, `offre_calage_v1.parquet` donne **87 (47), 93 (43), 21 (8), 10 (6)** (calculé ici). G3 n'a alors que 31 séries : à une série de KM_N_MIN = 30. Le § 11 (« 132, 129, 41 ») est faux de même.
- E_offre « 507 séries, 375 estimables » : ces chiffres viennent de `sensor_edges_v3` et `doublons_k3_paires_v3` (empreintes des entrées de `offre_calage_v1_stats.json`, vérifiées ici). Or le protocole gèle `sensor_edges_v4` et `doublons_k3_paires_v4` ; avec ces fichiers, `arcs_observes` donne **496 séries admises** (calculé ici).
- « μ attendu vers 1,5 » (§ 5.3) vient du rapport a priori/observé de 0,64, mesuré sur le run S2_go, c'est-à-dire sur la demande sans couches (S3_deficit_v2, en-tête et ligne (a)). Il ne s'applique pas à `provisional_couches_v2`.
*Correction :* recompter sur v4 avec la population définie, corriger le § 3.3 et le § 11, et vérifier que la règle de fusion ne dépend pas de ces chiffres. Remplacer « μ attendu » par une valeur recalculée sur les fichiers a priori v2, ou par la mention « non estimé ». Ces chiffres repassent par le validator.

**S10-B6. Les passes laissent des choix ouverts après lecture (§ 10.2).**
1. Si plusieurs déclencheurs sont atteints, rien ne dit quel levier passe en premier.
2. Le cas le plus probable n'a pas de levier : un déclencheur atteint avec R > FA (sous-prédiction). L3 et L4 n'existent que pour FA > R.
3. « Séries proches des sorties » (L4) n'est pas défini.
4. L5 est un assouplissement de la doctrine décidé par PM après avoir vu le résultat : c'est le cas qu'ADR-009 point 3 a refusé.
5. « J le plus haut » transforme un indicateur d'information en critère de sélection dans l'échantillon. C'est contraire à ADR-012 (Conséquences) et à la règle 19 tant qu'aucun ADR ne le décide.
*Correction :* ordre de priorité fixe des leviers ; définition chiffrée de « proche » ; règle écrite pour un déclencheur sans levier applicable (arrêt, passe 1 retenue) ; L5 retiré des passes (il reste une sensibilité du § 13). La sélection est tranchée par PM en Q9 (mon avis plus bas). Sans ADR, la règle par défaut est la première passe qui tient V3a à V3d.

**S10-B7. ADR-012 décision 1 n'est tenue que pour ĉ_g (§ 10.4, § 12.3).** Seules les constantes vérifiées sur les stations tenues sont « sourcées par les données ». Le § 12.3 propose aussi au fichier de paramètres, comme « calé sur données », τ_g, ρ_g, π_{g,h}, μ̂ et r̄, qui ne sont pas vérifiés (τ_g l'est « pour information »). De plus, ADR-012 A exige une « longueur effective sourcée », alors que l_eff = 5,5 m est « à sourcer » (§ 12.2 point 1). *Correction :*
- étendre le test du § 10.4 à τ_g et ρ_g, avec la même règle de réussite que ĉ_g ;
- pour μ̂, r̄ et π_{g,h} (ou τ_g et ρ_g si l'extension est refusée), porter l'étiquette « calé dans l'échantillon, non vérifié hors échantillon » dans `docs/params_proposal.toml` et en tête du rapport GO ;
- l_eff : source vérifiée avant le gel candidat ; à défaut, règle écrite (valeur gardée et étiquetée « non sourcée » dans le rapport GO).
Les φ_e par série sont des données par arête (comme les flux de bordure) : le dire, ne pas les présenter comme des constantes sourcées.

**S10-B8. Les tests de vérité des options moteur ne discriminent pas aux valeurs attendues (§ 9, règle 2).**
- E1 tolère ±1 véhicule par cycle. Aux φ attendus (0,11 à 0,35, § 3.3), une voie à g/C ≈ 0,45 et un cycle de 90 s écoule environ 2 à 6 véhicules par cycle : la tolérance vaut 15 à 50 % de la capacité.
- « Webster inchangé » n'est vérifié qu'à φ = 1.
- L'invariance au nombre de fils n'est demandée qu'options absentes.
*Correction :*
- E1 : tolérance sur le total horaire (≤ 1 véhicule par heure et par voie, ou ≤ 1 %), à φ ∈ {0,15 ; 0,30 ; 1}, plus le stockage sous `lanes` modifié ;
- Webster : test du retard à φ = 0,3 ;
- V3d : à 1 et à 20 fils, toutes options v3 actives ;
- E2 : un cas λ_e < 1 explicite (arête `entree_sortie`).

**S10-B9. La lecture unique des tenues doit limiter ce qu'elle consomme (§ 10.4).** C'est la seule action irréversible du protocole.
- ADR008_splits_v3 l. 56 recense 13 tenues notées hors secteur liées à une station visible (≤ 200 m, K3, arête inverse). Elles ne sont pas indépendantes du calage et le § 1 ne les exclut pas.
- Le script n'est pas tenu de n'écrire que des agrégats.
- Rien n'est dit de l'effet d'une réestimation ultérieure.
*Correction :*
- exclure ces 13 du test, ou les publier à part ;
- `offre_tenues.py` n'écrit que les agrégats par groupe (n, événements, ĉ_g^T, τ_g^T, ρ_g^T, IC, verdict), jamais une ligne par série tenue ;
- écrire que toute réestimation de l'offre après cette lecture rend les tenues non indépendantes pour l'offre jusqu'à l'étape 7 ;
- les réponses de PM aux Q3, Q5, Q6 et Q9 vont dans un ADR (règle 17), pas seulement dans un ajout au protocole.

## Réserves (à documenter ; à inscrire dans `docs/RESERVES.md`)

- **S10-R1 (bloquante pour la porte de 4.1).** Identifiabilité de A : la branche descendante, qui définit une série « saturante », est la signature d'un blocage aval ou de frictions, pas d'un goulot local. Une file derrière un feu local, à boucle au milieu de la rue, écoule environ c sur l'heure (branche plate). Le maximum de l'enveloppe peut donc être limité par la demande ou par l'aval, et non par l'approche locale. Or φ_e est appliqué à l'approche locale et proportionnel à son vert : l'optimiseur attribuera au vert local ce qui vient de l'aval. Ce n'est pas bloquant pour le GO, qui juge la vraisemblance de la simulation, mais c'est bloquant pour l'interprétation du gain. Pièces attendues : par série saturante, publier ρ_s = médiane de q à k ≥ k_crit + 5 points, rapportée à c_s ; en phase 4, gain recalculé avec φ_g écrêté à 0,44.
- **S10-R2.** Kaplan-Meier entre séries, sous censure informative (les rues à forte capacité saturent moins) : déclaré, biais de sens inconnu ; référence (Brilon et al., 2005) à relire. Normaliser par le γ̄_g du secteur des séries de tout Paris, dont les plans sont reconstruits, ajoute un biais (§ 16 point 5) : publier la variante normalisée par le γ reconstruit de chaque série.
- **S10-R3.** B : le plafond « attendu » ((1 − p) C + p q̃) appliqué à un jour moyen lisse les blocages (l'effet n'est pas linéaire). À écrire. Seules deux sorties portent une série de calage (calculé ici : 3654 / 550, qui ne publie pas `k`, et 21185 / 4980), donc une seule sortie observée est possible : 4980, l'une des séries les plus saturées. Elle reçoit à la fois sa capacité propre (A) et un plafond tiré de son propre débit saturé (B), sur la même chaîne. À lister comme cas de double emploi.
- **S10-R4.** C et critères du GO : la somme horaire est ajustée presque par construction (μ, ρ_h). Le GO v3 devient un test de capacité du moteur à porter une configuration calée dans l'échantillon (pas de blocage, propagation, états), pas un test de prévision. Le même ajustement affaiblit la validation temporelle de l'étape 7 : mêmes séries, jours voisins d'une moyenne ajustée. **Bloquante pour l'étape 7 (ADR-008 décision 2) :** écrire dès maintenant ce qui est transféré à Concorde-Opéra (φ_g, τ_g, π, ρ, μ̂ ? δ = 1 ?), sans quoi le transfert est soit un recalage, soit un échec certain par la demande.
- **S10-R5.** Q7 : les itinéraires figés sont affectés (BPR) avec les anciennes capacités, 3 à 9 fois plus hautes que les capacités v3. Ils sont incohérents avec l'offre v3 : limite à écrire. La valeur de `--border-k` en v3 n'est pas fixée (`border.rs` l. 380-387 la borne autour de l'a priori) : à épingler.
- **S10-R6.** Le seuil de signature nocturne a été fixé en sachant qu'il classe 1548, la série notée la plus saturée (99,6 %), en « suspecte » (déclaré). La partition « entre 4 et 11 % » n'est prouvée que sur les séries du secteur. Sensibilité à ajouter : 1548 traitée en saturante.
- **S10-R7.** Fidélité à ADR-012, ajouts à lister comme tels : A0 ; origines internes et δ_I (E5) ; profil ρ_h ; les passes ; les stations de bordure dans la population de A3, alors qu'ADR-012 dit « ces séries », c'est-à-dire de calage (sensibilité sans bordure). Le niveau μ est libre, alors que la doctrine ±30 % s'applique « autour de l'a priori » (source : `docs/ROADMAP.md` l. 101, tâche 5a ; doctrine interne, pas littérature) : PM l'amende par ADR (Q4). « Borné » (ADR-012 A) est lu comme « ≤ 1, alerte sous 0,44 » : lecture à faire confirmer par PM (Q2).
- **S10-R8.** Seuils non sourcés, à garder déclarés comme choix de méthode : N_CONG_MIN, J_CONG_MIN, NF_NUIT_MAX, K_LIBRE, Q_LIBRE_MIN, v_b ≥ 5 km/h, μ̂ ∈ [0,5 ; 2,5], C_RHO, C_VIS_MIN, C_CONTRAINT (50 %), KM_N_MIN et KM_EV_MIN, T_TOL, V_J_MIN, V_NF, N_PASSES_MAX, le seuil Q(d) ≥ 5 % de S8. Toute alerte doit dire « publiée, sans effet » (μ̂ ne le dit pas).
- **S10-R9.** k_b suppose des passages uniformes dans l'heure (terme (1 − Q) q τ) et une file répartie également entre les voies : approximation à écrire. Les états simulés sont classés sur la moyenne des graines : à écrire.
- **S10-R10.** Faisabilité : `--virtual-loops` n'existe sur aucune branche. `git grep` sur `nuit-29dec` ne trouve que l'occupation moyenne d'arête (`output.rs` l. 28) : E3 part de zéro. E3 et E3b ne peuvent pas être coupés (ADR-012 A, dernier point, et décision 3), il faut leur fixer une date de coupe. Ordre de coupe que je retiens, compatible avec celui du § 14 : E5, puis E4 (accord de PM), puis la règle de classe de B ; jamais E1, E3, E6. Le budget de 40 h-cœur est cohérent (recalculé ici).
- **S10-R11.** AUD-R4 : requalifiable. Elle ne bloque plus le début de l'estimation A sur les données ; elle reste bloquante avant le gel candidat. Elle se lève sur T3bis vert et sur une occupation critique simulée à la boucle virtuelle comprise entre 10 et 18 %, ou justifiée. S7-R : absorbée par A (ADR-012, Conséquences), à fermer au gel candidat sauf objection de PM. GO-V-B4 reste ouverte : ADR-012 ne dit pas ce qu'un GO v3 dans l'échantillon prouve.

## Vérifié par moi (commandes relancées, chiffres recalculés)

- **Réseau du secteur simulé** (`secteur_magenta_simule_v1` joint à `network_paris_v12c_v3`), tout recalculé ici :
  - 580 arêtes : 37 `entree`, 37 `sortie`, 1 `entree_sortie`, 505 `interieur`, soit 38 entrées et 38 sorties ✔ ;
  - vitesses limites 15, 20 et 30 km/h : 3, 53 et 524 arêtes ✔ ;
  - sorties par classe : residential 15, living_street 8, primary 6, tertiary 5, secondary 3, plus l'arête `entree_sortie` (residential) ✔ ;
  - `bordure_magenta_v3_stats.json` : 6 entrées observées, 32 a priori ✔.
- **Séries de calage dans le secteur noté** : 28 (calculé ici). La 28e est 6743, sans donnée en calage (ADR-010 p.16) : cela explique l'écart avec les 27 de `go_series` ✔. Sorties portant une série de calage : 2 ✔ (3654 / 550, 21185 / 4980).
- **ū**, recalculé à partir des effectifs de S6_protocole_go_v2_v2 l. 74 : 0,9639 (2RM à 0,5) et 0,9267 (2RM à 0,3) ✔.
- **Effectifs de groupe** : faux sur la population définie (S10-B5). 496 séries admises en v4, contre 507 en v3.
- **Chiffres cités** :
  - signature nocturne (S7_capacite_v1 l. 72 : 1548 27 %, 1547 11 %, 4947 4 %, 556 3 %, 1558 2 %) ✔ ;
  - 6 147 heures-capteurs-jours et 76,2 % (S5_offre_audit_v1 l. 17) ✔ ;
  - 507 et 375 (S2_offre_v1 l. 17-18) ✔, mais en v3 ;
  - 351 = 27 × 13 et 120 = 24 × 5 ✔ ;
  - 5 min 56 s × 20 fils = 1,98 h-cœur ✔, total de 40 h-cœur ✔ ;
  - ±30 % : sourcé par `docs/ROADMAP.md` l. 101 (le protocole le dit « à sourcer »).
- **Code relu** :
  - `sim.rs` l. 843-859 : `ExitCaps` ne plafonne que la sortie en fin d'itinéraire (`last`) ✔. En frontière figée, un tronçon se termine sur toute arête de sortie (`frozen.rs` l. 1-23), donc λ_e ≈ 1 sauf sur `entree_sortie` : la correction λ est sans effet, mais juste.
  - `network.rs` l. 118 : capacité = s × voies × `capacity_factor`, stockage = ⌊L × voies / 7,5⌋ ✔.
  - `sim.rs` l. 696-711 : crédit ∝ part de vert, reliquat fractionnaire gardé au rouge ✔.
  - `border.rs` l. 222-233 et 377-407 : `draw_routes` conserve la composition de la réserve par (entrée, heure), pour une cible quelconque, à l'arrondi près. Sans réserve de l'heure, repli sur la réserve de toute la fenêtre (§ 16 point 7 ✔, avec cette nuance).
  - `splits_guard` et `stations_admises` : E_offre exclut tenues, hors score et jumelles, et refuse sinon ✔. Aucun lecteur de données tenues n'existe aujourd'hui : P6 est bien à écrire.
- **§ 16 point 9** : le § 10.4 ne lit que les jours de calage, exclut la tenue du secteur et (via `score_scope`) les 12 hors score. Il ne consomme ni jour de validation ni jour de réserve ✔. Il consomme l'indépendance des tenues pour l'offre (S10-B9).
- **Non vérifié** : SHA du fichier de splits (lecture bloquée par le hook) ; pages des sources du § 12.2 ; contenu du GO v2 (interdit).

## Avis sur les 9 questions à PM (§ 15)

| # | Avis | Motif |
|---|---|---|
| Q1 | **oui** | Normalisation par voie identique à l'estimation et à l'application. Condition : les 10 ways relus avant A ; la sensibilité « sans A0 » est gardée. |
| Q2 | **non** | Écrêter à 0,44 réintroduirait l'excès de capacité qui rendait le GO v2 vide, contre ADR-012 décision 1. En contrepartie : la lecture de « borné » est confirmée par ADR ; le rapport dit que φ < 0,44 n'est pas un débit de saturation mais un produit (frictions, aval) ; la variante à 0,44 est obligatoire pour la robustesse du gain en phase 4 (S10-R1). |
| Q3 | **non** | Les seuils et les 27 séries sont gelés (ADR-010 p.16 et 24) ; seul un ADR les change. L'enjeu est petit : une seule sortie peut être observée (4980), soit au plus 5 cellules sur 135 pour la somme (calculé ici). Publier les deux calculs, comme prévu. |
| Q4 | **oui, par ADR** | Lecture conforme à « totaux et profils » : marges d'entrée, structure conditionnelle conservée (vérifié dans `border.rs`). Mais le niveau libre s'écarte de « ±30 % autour de l'a priori » (ROADMAP 5a) : amendement explicite. δ_I et ρ_h sont listés comme ajouts. |
| Q5 | **non** | Seuils non sourcés, jugés dans l'échantillon : une porte serait un critère fabriqué (règle 19). |
| Q6 | **oui, sous conditions** | Prévu par ADR-012 décision 1. Conditions de S10-B9 : agrégats seulement, exclusion des 13 tenues liées, extension à τ_g et ρ_g, ADR. Prononcer le GO même en cas d'échec : oui, avec la réserve bloquante pour 4.1 telle qu'écrite. |
| Q7 | **oui** | Itinéraires figés : ADR-010 p.40. La limite de S10-R5 est écrite. |
| Q8 | **oui** | 0,5 (Cerema 2016) en principal, 0,3 en sensibilité. L'incertitude dominante reste « 2RM comptés ou non », déjà en sensibilité. |
| Q9 | **non tel qu'écrit** | Je recommande : passes limitées à L1 et L2 (santé du moteur, déclenchées par V3a à V3d) ; configuration du GO = première passe qui tient V3a à V3d, sans sélection sur J ; L3 et L4 publiés comme sensibilités ; L5 retiré. Sinon, ADR-012 décision 1 (« pas un réglage après lecture ») est contournée par un choix sur l'indicateur d'états, qui est aussi un critère de `CLAUDE.md` (≥ 2/3 bien classés). |

## Points du § 16
1. Aucun hyperparamètre fixé sur un résultat nouveau, pour autant que je puisse le vérifier. Les deux cas fixés en connaissant un chiffre sont déclarés, mais « μ attendu » est périmé (S10-B5), et la partition nocturne n'est prouvée que dans le secteur (S10-R6).
2. Effectifs « lus ici » : réseau, sorties, entrées ✔ ; groupes ✘ (S10-B5) ; 28 contre 27 expliqué par 6743 ✔.
3. ū ✔.
4. La règle des arêtes de contrôle est conforme à S5 pour les bifurcations, pas pour les convergences (S10-B2) ; φ_e ≤ 1/γ_e est refusé (S10-B1).
5. γ̄_g : accepté, avec la réserve S10-R2.
6. `ExitCaps` et λ_e : conformes au code ; plafond attendu : S10-R3.
7. C : le poids est cohérent (e = 1 correspond à un GEH d'environ 5), le résidu unilatéral est juste dans son principe, l'absence d'alternance est acceptée, la composition est conservée ✔. Mais le plafond Q_e manque dans le modèle (S10-B3).
8. Tolérance et déclencheurs non sourcés : S10-R8 ; leur usage pour sélectionner : S10-B6.
9. ✔, voir ci-dessus.
10. `--virtual-loops` absent de `nuit-29dec` (S10-R10).

## Questions qu'un jury poserait sur ce résultat
- Votre « capacité » de 200 à 620 véh/h/voie est 3 à 9 fois sous la littérature : est-ce encore une capacité, ou un résidu qui absorbe tout ce que le moteur ne sait pas faire ?
- Si la congestion d'une série vient du carrefour aval, pourquoi l'optimiseur traite-t-il le vert local comme le levier ?
- Vous avez calé entrées, capacités et sorties sur les 27 séries qui servent au GO : que prouve un GO dans l'échantillon, et en quoi la validation temporelle sur les mêmes séries est-elle indépendante ?
- Kaplan-Meier suppose une censure non informative ; les rues qui ne saturent jamais sont-elles un tirage au hasard ?
- Qu'est-ce qui, dans le transfert à Concorde-Opéra, est figé, et qu'est-ce qui est recalé ?
- Qui a choisi les seuils de méthode (30 heures, 10 jours, 5 %, ±30 %), et avant ou après avoir vu quoi ?
