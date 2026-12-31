# S10 : protocole v3 du GO final (19 janv. 2027), MÉTHODE (v2)

31 déc. 2026, calibration-scientist. Remplace la v1 (`S10_protocole_go_v3_v1.md`, commit 9c205cb, conservée), refusée par `S10_validation_v1.md` (9 bloquants). Intègre `S10_sources_v1.md`. Commande : ADR-012. **Conception seule.** Aucun estimateur calculé, aucun run lancé, aucun code modifié, rien de commité. Non lus : `results/sim/GO_v2*`, `docs/reports/GO_provisoire_v2*`, toute station ou tout jour tenus à l'écart. Seuls des effectifs ont été recomptés (B5, § 3.3), sur les stations admises par `splits_guard`. Les seuils du GO ne changent pas (PROGRAMME l. 47, ADR-009, ADR-010 p.14, 16, 24). Document complet et autonome.

Convention : « fixé ici » = choix de méthode de ce document, non sourcé, fait sans lecture de résultat nouveau. « repris » = constante déjà commitée. Toute « alerte » est **publiée et sans effet** sur le calcul, sauf mention contraire. Les paragraphes qui dépendent d'une décision de PM portent la marque **[D1]** à **[D6]** (§ 15) et donnent ce qui s'exécute sans cette décision.

## Bloquants de S10_validation_v1 : correction et paragraphe

| Bloquant | Correction apportée | § |
|---|---|---|
| B1, φ_e ≤ 1/γ_e non physique | φ_e plafonné à 1. Arêtes plafonnées listées avec c_s, γ_e, écart. Variante 1/γ_e en sensibilité | 3.2 pt 6, 12.1, 13 |
| B2, convergences ignorées | Descente arrêtée à tout nœud à plus d'un successeur ou plus d'un prédécesseur (demi-tours exclus), puis repli existant. Nombre d'arêtes publié | 3.2 pt 2 |
| B3, plafond Q_e absent du modèle de C | Borne haute de δ_e = min(1,30 ; min_h Q_e / (μ̂ ρ_h P_{e,h})) ; sous 0,70 : entrée « limitée par la capacité », δ_e fixé à la borne, listée. Part des cellules où le plafond mord à δ = 1 publiée en C1 | 5.3, 5.4 |
| B4, ū utilisé avant d'être calculé | `--border-only` (ū, incidence) exécuté AVANT A. Les φ sont calculés une seule fois ; ce sont ceux qui sont proposés | 0, 3.2, 10.1 |
| B5, effectifs faux ou périmés | Recomptés ici sur les capteurs v4 et la population définie. « μ attendu » retiré (non estimé). La règle de fusion est algorithmique et ne dépend pas de ces chiffres | 1, 3.3, 5.3, 11 |
| B6, choix ouverts dans les passes | Passes réduites à L1 et L2, ordre fixé, déclenchées par la seule santé du moteur. Aucune sélection sur J. L3, L4, L5 deviennent des sensibilités. Déclencheurs sur J et NF retirés | 7, 10.2, 13 |
| B7, décision 1 d'ADR-012 tenue pour ĉ_g seul | Test sur stations tenues étendu à τ_g et ρ_g, même règle. μ̂, r̄, π_{g,h} étiquetés « calé dans l'échantillon, non vérifié hors échantillon ». l_eff : source lue, c'est une hypothèse d'auteurs, étiquetée ainsi. φ_e par série = donnée par arête, pas constante sourcée | 3.4, 10.4, 11.3, 12.3 |
| B8, tests de vérité non discriminants | E1 : total horaire à ≤ 1 véhicule par heure et par voie ou ≤ 1 %, à φ ∈ {0,15 ; 0,30 ; 1}, plus le stockage sous `lanes` modifié. Webster : retard à φ = 0,3. V3d : 1 et 20 fils, toutes options actives. E2 : cas λ_e < 1 | 7, 9 |
| B9, lecture des tenues trop large | 13 tenues liées exclues, jamais lues. Sortie limitée aux agrégats par groupe. Effet d'une réestimation écrit. Décisions de PM par ADR | 1, 10.4, 15 |

Aucun bloquant n'est contesté. Deux remarques, sans effet sur les corrections : B1, la borne à 1 est protocolaire et non physique (Paris mesure jusqu'à 1 906 véh/h de vert par voie, Cerema C p.34-35, d'après S10_sources_v1 § B) ; B3, la borne prise sur le minimum des heures laisse une seule heure chargée fixer δ_e pour toute la fenêtre (limite écrite au § 5.3).

Réserves du validator traitées : R1 (§ 3.1 pt 5, § 13), R2 (§ 3.3, § 13), R3 (§ 4), R4 (§ 10.5, § 11.3), R5 (§ 5.1, § 11.3), R6 (§ 3.1, § 13), R7 (§ 15), R8 (§ 8), R9 (§ 3.4), R10 (§ 9, § 14), R11 (§ 10.1).

## 0. Résumé de la chaîne v3

| Bloc | Grandeur observée | Paramètre du moteur réglé | Degrés de liberté |
|---|---|---|---|
| A0 [D4] | étiquettes OSM de voies réservées (règle a_bas de S7) | `lanes` du réseau simulé (voies générales) | 0 (règle) |
| A | maximum de l'enveloppe débit-occupation horaire, par série | `capacity_factor` de l'arête de contrôle (ni s, ni le plan de feux) | une donnée par série du secteur (33 séries dans le secteur noté) |
| A | médiane de Kaplan-Meier de la capacité par voie, par groupe de classe | `capacity_factor` des autres arêtes du secteur | 3 (2 si G3 fusionne) |
| A | pente de la branche fluide (occupation par véhicule) | équation de mesure de la boucle virtuelle (aucun effet sur la dynamique) | 3 (2 si fusion) |
| B | débit en régime saturé à la sortie observée | `ExitCaps` | 0 ajusté (report direct) + règle de classe |
| C [D1] | comptages intérieurs des séries de calage | flux des 32 entrées a priori, échelle des origines internes | 1 + ≤ 33, bornés |
| D | classe du trajet | équivalent voiture (uvp) | 0 ajusté |

Ordre imposé : flux a priori, incidence et ū (`--border-only`) → A0 → A → B → C → gel candidat → passes (≤ 3, santé du moteur seulement) → gel final → vérification sur stations tenues (une fois) [D2] → run GO et `calib_report` (une fois).

## 1. Données et périmètres (tout passe par `splits_guard`)

| Ensemble | Définition | Lecteur | Effectif |
|---|---|---|---|
| J | jours de calage | `splits_guard.calage_scope()[0]` | 62 (compté ici) |
| E_offre | stations de calage hors jumelles des tenues (ADR-010 p.15) et stations de bordure (visibles) ; une série par groupe K3 (représentant, ADR-002) ; arcs `usable` de `sensor_edges_v4`, paires `doublons_k3_paires_v4` | `feux_reference.stations_admises`, `arcs_observes` | 724 stations, **496 séries** (489 de calage, 7 de bordure), **368 estimables** (compté ici, v4 ; la v1 citait 507 et 375, chiffres de la v3 des capteurs) |
| E_offre ∩ secteur | séries de E_offre ayant une arête dans le secteur noté | idem | 33 (28 de calage, 5 de bordure), dont 25 estimables (compté ici) |
| N27 | séries notées du secteur | `calib_report.go_series` | 27 (ADR-010 p.16 ; la 28e série de calage est 6743, sans donnée) |
| N24 | N27 réduites aux séries qui publient `k` > 0 en pointe | S6_protocole_go_v2_v2 § 1bis ; liste recalculée et publiée | 24 attendues (sans 550, 1554, 6207 ; S5 l. 11) |
| T_offre [D2] | stations tenues notées (`score_scope()["tenues"]`), moins toute station ayant une arête dans le secteur simulé, moins les **13 tenues liées à une station visible** (≤ 200 m, K3, arête inverse : ADR008_splits_v3 l. 56), dédupliquées K3 (ADR-009 p.6) | lecteur à verrou (§ 10.4) | non lu |

- Les stations de bordure dans E_offre sont un ajout à ADR-012, qui dit « séries de calage » (précédent : S2_offre_v1). Sensibilité déclarée : A3 sans bordure.
- Les 13 tenues liées sont obtenues par la règle du vérificateur `tools/verif_splits_adr008.py` ; le lecteur s'arrête si leur nombre n'est pas 13.
- Colonnes lues de `counts.parquet` : `iu_ac`, `t_start_local`, `q`, `k`, `usable`. Lignes `usable` seules. `k` en % divisé par 100. Définition de `k` : « temps de présence de véhicules sur la boucle en pourcentage d'un intervalle de temps fixe (une heure pour les données fournies) » (notice de la Ville, 7 juin 2019, p. 1, § 1.1 ; S10_sources_v1, ajout).
- Heures : A et B, 0 à 23 h ; C, 7 à 19 h (fenêtre simulée 6 h + 14 h, l'heure 6 sert de chauffe) ; vraisemblance, pointe 8, 9, 17, 18, 19 h.
- **Preuve d'étanchéité, pour chaque module A, B, C** : multiplier par 3 les `q` et `k` de toutes les lignes non admises ne change aucune sortie (empreinte identique) ; multiplier par 1,5 les lignes admises la change. Les deux empreintes sont citées.
- Jamais lus avant l'étape 7 : les 21 jours de validation, les 20 jours de réserve, la station tenue du secteur, les 12 stations hors score, les 13 tenues liées.

## 2. Ce qui est identifiable, ce qui ne l'est pas

| Question | Identifiable | Non identifiable | Traitement |
|---|---|---|---|
| Capacité d'une série qui sature | Le débit horaire soutenu maximal de la section | s, la part de vert réelle, les voies utiles, le blocage aval, les frictions : seul leur produit est vu. Le maximum de l'enveloppe peut aussi être limité par la demande ou par l'aval, et non par l'approche locale (S10-R1) | Le produit va dans `capacity_factor`. Un φ sous 0,44 **n'est pas un débit de saturation**. ρ_s publié par série (§ 3.1). Réserve bloquante pour 4.1 |
| Données horaires | La capacité soutenue sur l'heure ; l'état horaire au sens de la Ville (même agrégation que `etat_trafic`, S5 l. 23) | La capacité au quart d'heure ; une heure qui mélange deux régimes tombe sous la courbe (biais vers le bas, ampleur inconnue ; références du § 12.2, non lues) | Paramètre horaire pour un moteur alimenté et noté à l'heure ; statut « saturante » exigeant ; sensibilité capacité +10 % |
| Série qui ne sature jamais | Une borne basse de la capacité | La capacité | Censure à droite ; Kaplan-Meier par groupe ; plancher par arête |
| Position de la boucle | « généralement implantées entre les principales intersections » (notice, p. 1, § 1.2) ; aucune distance | La distance à la ligne d'arrêt | Principal : milieu de la rue (ADR-010 p.39) ; 20, 40, 80 m en sensibilité |
| Occupation par véhicule | Le rapport longueur effective / vitesse locale | Les deux séparément | Longueur effective = hypothèse publiée (§ 3.4) ; vitesse à la boucle calée |
| État aval des sorties sans capteur | Rien dans le secteur | Tout | Règle de classe, a priori ; sensibilité sans la règle |
| Flux des entrées sans capteur | La part vue par une série notée | Les entrées vues par aucune série ; le partage entre entrées qui alimentent les mêmes séries | Régularisation, bornes ; liste publiée |
| Demande sous congestion | Une borne basse (le débit observé) | La demande quand le débit est plafonné | Résidu unilatéral (§ 5.3) |
| Deux-roues vus par les boucles | Rien (S3_deficit_v2) | Oui ou non | Principal : toutes classes comptées ; sensibilité sans 2RM |
| Variabilité d'un jour à l'autre | La distribution observée | Sa reproduction : la simulation est un jour moyen ; les états, non linéaires, y sont lissés | Limite écrite ; sensibilité demande +10 % |

## 3. A. Offre calée sur les observations

### 3.0 A0, voies générales [D4]
- Règle a_bas de S7_capacite_v1 § A (a), inchangée : voies générales = `lanes` − positions `designated` de `psv:lanes`, `bus:lanes`, `bicycle:lanes` (ou `lanes:psv` / `lanes:bus` si plus grand), dans le sens de l'arête, jamais sous 1.
- Appliquée à toutes les arêtes de Paris (colonne `voies_gen`) : même normalisation par voie à l'estimation et à l'application. Le réseau de routage reste `network_paris_v12c_v3`. `voies_gen` sert à l'estimation et à la simulation du secteur (stockage = ⌊L × voies_gen / 7,5⌋, occupation par voie).
- Condition : le validator relit la règle sur 10 ways tirés au hasard avant l'estimation A.
- **Sans [D4] :** `voies_gen` = `lanes` partout dans ce document. Sensibilité « sans A0 » gardée dans l'autre cas.

### 3.1 A1, diagramme fondamental par série (toutes les séries de E_offre)
Nuage de la série s : heures (jour ∈ J, h ∈ 0..23), couples (q, k).
1. Classes d'occupation de 2 points ; enveloppe = quantile 0,95 de q par classe d'au moins 5 heures ; **c_s = maximum de l'enveloppe** (véh/h, toute la section) ; **k_crit,s** = centre de la classe du maximum. Série estimable si ≥ 200 heures et ≥ 4 classes (constantes reprises de `offre_calage.py`).
2. Signature nocturne : NF_nuit,s = part des heures 1 à 4 h avec k ≥ 15 %. **Occupation suspecte** si NF_nuit,s ≥ 5 %. Fixé en connaissant S7 l. 72 (1548 à 27 %, 1547 à 11 %, 4947 à 4 %, 556 à 3 %, 1558 à 2 %) : le seuil classe 1548, la série notée la plus saturée, en suspecte. La partition « entre 4 et 11 % » n'est établie que sur les séries du secteur. Sensibilité déclarée : 1548 traitée en saturante.
3. Statut :
   - **saturante** : une classe d'enveloppe au-delà de k_crit,s + 5 points, ET n_cong,s ≥ 30 heures avec k ≥ k_crit,s + 5 points, sur ≥ 10 jours distincts, ET occupation non suspecte ;
   - **censurée** sinon : c_s est une borne basse ;
   - **non estimable** : traitée comme une arête sans capteur.
4. Incertitude : bootstrap par jours (500 tirages, graine 20270102), IC 95 % par percentiles de c_s et k_crit,s.
5. Publié par série de calage et de bordure : n heures, c_s, IC, k_crit,s, statut, n_cong, NF_nuit, voies, groupe, et **ρ_s = médiane de q aux heures à k ≥ k_crit,s + 5 points, rapportée à c_s** (pièce de S10-R1 : part du débit qui reste quand la file couvre la boucle).

### 3.2 A2, application aux arêtes qui contrôlent les séries du secteur
Pour chaque série s de E_offre ayant une arête dans le secteur simulé :
1. Chaîne = arêtes `usable` et `observe` du représentant (`sensor_edges_v4`), dans l'ordre `seq`.
2. Arêtes de contrôle E*(s) : les arêtes de la chaîne dont le nœud aval porte un plan dans le run. Si le nœud aval de la dernière arête de la chaîne n'en porte pas, on descend d'arête en arête, sur 3 arêtes au plus, **tant que le nœud franchi a exactement un successeur et un seul prédécesseur** (demi-tours exclus) ; la première arête à feux rencontrée entre dans E*(s). Dès qu'un nœud a plus d'un successeur (bifurcation) ou plus d'un prédécesseur (convergence), ou après 3 arêtes : repli, la dernière arête de la chaîne entre dans E*(s) avec γ = 1. Publiés : nombre d'arêtes par cas (feu dans la chaîne, feu atteint par descente, repli par bifurcation, repli par convergence, repli par longueur).
3. γ_e = vert effectif / cycle de l'approche, lu dans `--signals-audit` avec les plans du run (`feux_secteur_refA_v3` sur ses nœuds, plans reconstruits ailleurs) ; γ_e = 1 sans feu.
4. **Série saturante :** capacité publiée en véh/h (c_s), puis φ_e = ū × c_s / (s₀ × voies_e × γ_e). s₀ = `supply.saturation_flow_vphgpl` (1 800, inchangé) ; ū = uvp moyen (§ 6), **déjà connu à ce stade** (§ 10.1 pt 3) ; ū = 1 si D est coupé.
5. **Série censurée ou suspecte :** φ_e = max(φ_g(e), ū × c_s / (s₀ × voies_e × γ_e)).
6. **Plafond : φ_e ≤ 1** (s ≤ 1 800 uvpd/h, Certu p.158, lu par S7). Les arêtes plafonnées sont listées avec c_s, γ_e et l'écart (c_s − s₀ × voies_e × γ_e / ū) : sur elles le plan de référence donne moins de capacité que l'observé, et le débit simulé restera sous l'observé. Variante φ_e ≤ 1 / γ_e : sensibilité, sans verdict.
7. Arête réclamée par deux séries : celle qui a une arête notée sur e, sinon la plus proche en nombre d'arêtes, sinon le plus petit c_s.
8. Les φ_e sont calculés **une seule fois** ; aucun recalcul après C ou après une passe.
9. Statut des φ_e : **données par arête**, comme les flux de bordure. Ce ne sont pas des constantes sourcées et elles ne vont pas dans `params.toml`.
10. À écrire dans le rapport du GO : φ_e absorbe voies inutilisables, frictions, tournants gênés, part de vert réelle inférieure au plan et blocage aval moyen. Il est exogène et constant ; l'optimiseur de la phase 4 ne le modifiera pas. Si une part de φ_e vient du vert ou de l'aval, le gain d'un plan optimisé est mal attribué (S10-R1). Obligation pour la phase 4 : gain recalculé avec φ_g écrêté à 0,44.

### 3.3 A3, multiplicateur par groupe de classe pour les autres arêtes
- Population : séries estimables de E_offre, `homogene` (mêmes voies et même vitesse limite sur tous les arcs), vitesse limite ≤ 30 km/h, occupation non suspecte. Le secteur simulé n'a que des arêtes à 15, 20 ou 30 km/h (3, 53, 524).
- Groupes : **G1** = primary ; **G2** = secondary ; **G3** = tertiary, residential, living_street, unclassified. Les `_link` suivent leur classe mère.
- Effectifs recomptés ici (capteurs v4, `lanes` avant A0, avant l'exclusion des occupations suspectes) :

| Groupe | Séries de la population | Estimables | dont calage seul | dont secteur |
|---|---|---|---|---|
| G1 primary | 118 | 85 | 83 | 5 |
| G2 secondary | 112 | 92 | 92 | 8 |
| G3 (tertiary 29, residential 13) | 42 | 30 (21 + 9) | 29 | 7 |

  Hors population : 104 séries à plus de 30 km/h, 120 séries à 30 km/h ou moins mais non homogènes. Le nombre d'événements (séries saturantes) n'est pas compté ici : il exige l'estimateur. Repère périmé, sur la v3 des capteurs et le critère plus large « branche descendante » : 47, 43 et 14 (S10_validation_v1, B5).
- Variable : x_s = c_s / voies_s (véh/h par voie générale). Événement si la série est saturante, censure à droite sinon.
- Estimateur : Kaplan-Meier entre séries. À chaque valeur d'événement x_i, n_i = nombre de séries avec x ≥ x_i, d_i = événements à x_i (événements avant censures à valeur égale) ; S(x) = Π_{x_i ≤ x} (1 − d_i / n_i) ; **ĉ_g = plus petit x tel que S(x) ≤ 0,5**.
- Règle de fusion, algorithmique : un groupe exige ≥ 30 séries et ≥ 10 événements **comptés au moment du calcul** (après A0 et exclusions). Sinon G3 est fusionné avec G2 ; sinon les trois groupes. Médiane non atteinte après fusion : φ_g = 1, « capacité de classe non identifiée ». La règle ne dépend d'aucun effectif de ce document. Conséquence prévisible, dite ici : G3 est au seuil (30 avec la bordure, 29 sans) et fusionnera probablement avec G2.
- Multiplicateur : γ̄_g = médiane des γ_e des arêtes du secteur simulé du groupe g dont le nœud aval porte un plan ; **φ_g = ū × ĉ_g / (s₀ × γ̄_g)**, plafonné à 1. Appliqué à toute arête du secteur simulé qui n'est dans aucun E*(s).
- Garde-fou [D3] : φ_g < 800 / 1 800 = 0,44 déclenche une alerte (Cerema A p.4, B p.35, lus par S7). **La valeur estimée est gardée** (avis du validator, Q2) ; la variante écrêtée à 0,44 est une sensibilité obligatoire. Si PM décide l'écrêtage avant le gel candidat, c'est la variante qui devient principale.
- Repère publié, sans effet : capacité par voie du diagramme de réseau parisien, 395 (zone 1) et 357 (zone 2) en 2023 (Natterer et al., arXiv:2408.09836, § 4, tableau 4 ; unité écrite « veh/lane-km/h » ; S10_sources_v1 pt 1c).
- Publié : par groupe, n, événements, part censurée, ĉ_g, IC 95 % (bootstrap sur les séries, 2 000 tirages), médiane des seules saturantes (borne basse), γ̄_g, φ_g ; et la variante normalisée par le γ reconstruit de chaque série (S10-R2), en sensibilité.
- Limites à écrire : censure informative (les rues à forte capacité saturent moins), biais de sens inconnu. L'estimateur est appliqué entre séries, pas entre intervalles d'un site ; l'usage de Kaplan-Meier pour la capacité est contesté par deux prépublications non lues (S10_sources_v1 pt 3b) : le rapport ne dira pas « méthode du produit-limite » sans cette réserve.

### 3.4 A4, occupation simulée comparable à celle d'une boucle
- **Position** : boucle virtuelle à la distance d du nœud aval de l'arc Ville, le long de la chaîne, de l'aval vers l'amont. Principale : milieu (L/2). Sensibilités : 20, 40, 80 m. Chaîne plus courte que d : d ramené à la longueur de la chaîne, séries listées (S8).
- **Modèle de file, celui de S8_declaration_v2, inchangé** : un véhicule est à l'arrêt s'il est dans la file de l'arête avec `earliest_exit_s` ≤ t ; l'arrière de la file vaut n_arrêt × `jam_spacing_m` / voies depuis la ligne d'arrêt du nœud aval de la chaîne ; il n'est prolongé sur l'arête amont que quand l'arête aval est pleine. Q(d) = part de l'heure où l'arrière de la file dépasse d.
- **Régime fluide** : occupation par véhicule τ.
  - Par série : F_s = heures de J avec k ≤ 10 % et q / voies ≥ 50 véh/h/voie ; τ_s = Σ k / Σ (q / (3 600 × voies)) sur F_s (secondes) ; ≥ 200 heures, occupation non suspecte.
  - Par groupe : τ_g = médiane des τ_s de la population du § 3.3 (≥ 10 séries, sinon mêmes fusions).
  - Lecture : vitesse à la boucle v_b,g = l_eff / τ_g. Alerte hors de 5 à 30 km/h.
- **Longueur effective** l_eff = `vehicle.occupancy_eff_length_m` = 5,5 m. Source lue : Natterer, Loder et Bogenberger (2024), arXiv:2408.09836, § 2.2, « we make the assumption that s=0.0055 km » (S10_sources_v1 pt 1a). **C'est une hypothèse des auteurs, pas une mesure, dans une prépublication.** Valeur gardée ; étiquetée ainsi dans `params_proposal.toml` et en tête du rapport GO. Elle n'agit que sur le plafond d'occupation de file (l_eff / 7,5 = 0,73) et sur la lecture de v_b ; le terme fluide ne dépend que de τ_g. Sensibilité : occupation de file à 1,0.
- **Formule** : k_b = Q × l_eff / `jam_spacing_m` + (1 − Q) × (q_sim / voies / 3 600) × τ_g, plafonné à l_eff / `jam_spacing_m`.
- **Principal : τ_g.** Sensibilité : τ_s. Témoin : occupation moyenne d'arête (définition du GO v2).
- Approximations à écrire (S10-R9) : passages supposés uniformes dans l'heure ; file répartie également entre les voies ; une file propre à un feu intermédiaire de la chaîne n'est pas vue ; les véhicules en décharge sont comptés à l'arrêt jusqu'à leur sortie ; les états simulés sont classés sur la moyenne des graines.
- Occupation critique du modèle à la boucle, publiée par groupe : ĉ_g × τ_g / 3 600. Elle sert à lever AUD-R4 (§ 10.1 pt 9).

## 4. B. Remontée de file depuis l'aval : plafond des sorties

Sorties = arêtes de rôle `sortie` ou `entree_sortie` (38). Capacité horaire de e (véh/h) : C_e = s₀ × voies_e × φ_e × γ_e / ū.

### 4.1 Sortie observée
- Sortie e observée par la série s (de calage, avec `k`, occupation non suspecte) si e est dans la chaîne de s ou dans sa descente (§ 3.2 pt 2). Deux sorties portent une série de calage (3654 / 550 et 21185 / 4980) ; 550 ne publie pas `k`. **Une seule sortie observée est donc possible : 21185, série 4980** (S10_validation_v1, R3).
- Régime saturé : k ≥ 30 % (« 30 % ≤ K < 50 % Saturé », notice de la Ville, p. 3).
- p_{e,h} = part des jours de J avec k ≥ 30 % à l'heure h (≥ 20 jours utilisables, sinon règle de classe pour cette heure).
- q̃_{e,h} = médiane des débits des jours saturés à l'heure h si ≥ 5 ; sinon de la tranche (6-9, 10-15, 16-19 h) si ≥ 5 ; sinon de toutes les heures si ≥ 5 ; sinon p_{e,h} = 0.
- **plafond_{e,h} = (1 − p) × C_e + p × min(q̃, C_e).**
- Double emploi, déclaré : 4980 reçoit sa capacité propre (A) et un plafond tiré de son propre débit saturé (B), sur la même chaîne.

### 4.2 Sorties sans capteur (règle de classe)
- Sur la population du § 3.3 (séries avec `k`) : π_{g,h} = moyenne des p_{s,h} ; ρ_g = médiane, sur les séries saturantes ayant ≥ 30 heures à k ≥ 30 %, de (médiane de q à k ≥ 30 %) / c_s ; ≥ 10 séries, sinon mêmes fusions ; non identifié : pas de règle (plafond = C_e).
- **plafond_{e,h} = C_e × (1 − π_{g,h} × (1 − ρ_g)).**
- Alerte si la réduction dépasse 10 % (Cerema A p.2, B p.32, lus par S7 ; pertes de site, non transférables).
- Sorties par classe : residential 16 (dont l'arête `entree_sortie`), living_street 8, primary 6, tertiary 5, secondary 3. La règle de classe porte 37 sorties sur 38 : c'est un a priori, pas une mesure. Sensibilité : sans la règle.

### 4.3 Application et limites
- Fichier `sorties_v3.parquet` : edge_id, hour, plafond en uvp/h (= ū × plafond), source (`observee` / `classe`), p, q̃, C_e, série.
- `ExitCaps` ne plafonne que les fins d'itinéraire (`sim.rs` l. 843-859). Le moteur multiplie le plafond par λ_e = part des passages injectés sur e qui se terminent sur e. En frontière figée λ_e vaut 1, sauf sur l'arête `entree_sortie`.
- Limite (S10-R3) : un plafond « attendu sur les jours », appliqué à un jour moyen, lisse les blocages ; l'effet réel n'est pas linéaire.
- Circularité : la série 4980 est « imposée » aux heures où p_{e,h} > 0, soit au plus 5 cellules de pointe sur 135. Ces séries-heures sont listées avant le run. **Le verdict reste sur les 27 séries** (ADR-010 p.16 et 24) ; les critères sont aussi publiés sans elles, et l'écart est écrit en première ligne.

## 5. C. Entrées sans capteur

Le § 5.2 à 5.4 décrit la version complète, qui exige **[D1]**. Sans [D1], c'est le § 5.6 qui s'exécute.

### 5.1 Entrées et sorties du calcul
- Flux a priori P_{e,h} (réserve + départs à l'origine) des 38 entrées : sortie de `--border-only`, demande `provisional_couches_v2` (`c52027fd…`), affectation statique BPR 0,15 / 4 (ADR-010 p.25), **inchangées** (itinéraires figés, ADR-010 p.40). Contrôle : les fichiers a priori reproduisent les empreintes de S6_protocole_go_v2_v2 § 2 ; sinon arrêt.
- Limite (S10-R5) : ces itinéraires ont été affectés avec les anciennes capacités, 3 à 9 fois plus hautes que celles de la v3 (S5 § 3). Ils ne sont pas cohérents avec l'offre v3.
- `--border-k` : **absent** (règle principale) ; un run qui le passe est classé SENSIBILITÉ (`go_motifs_sensibilite`, existant).
- Incidence (sortie E6) : n(source, classe, h_entrée, arête, h_passage) = tronçons a priori ; source = entrée, ou « interne » pour les trajets nés dans le secteur.
- Cibles : y_{s,h} = débit moyen sur J de la série s ∈ N27, h ∈ 7..19 (définition de `calib_report.observed`). Jamais une station tenue, de bordure ou hors score.
- Valeur simulée d'une série = moyenne simple de ses arêtes notées (`calib_report.station_sim`), appliquée de même à l'incidence.

### 5.2 Modèle [D1]
- Entrées observées O (6) : flux imposé C_{e,h} = min(M, Q_e) (ADR-010 p.20), terme connu f_{s,h}. Q_e = s₀ × voies_e × φ_e / ū.
- Profil : r_h = Σ_{e∈O} C_{e,h} / Σ_{e∈O} P_{e,h} ; ρ_h = r_h / r̄, r̄ = rapport des sommes sur 6..19 h ; ρ_h écrêté à [0,5 ; 2], écrêtages publiés. Source : stations de bordure, non notées.
- Entrées a priori A (32) et source interne I : **x_{e,h} = μ × ρ_h × δ_e × P_{e,h}**.
- Prévision : ŷ_{s,h} = f_{s,h} + μ × Σ_{e∈A∪I} δ_e × U_{s,e,h}, avec U_{s,e,h} = Σ_{h_entrée} ρ_{h_entrée} × n_s(e, h_entrée, h).
- Entrée **non identifiée** : Σ_{s,h} U_{s,e,h} < 5 % de Σ_h ρ_h P_{e,h} ; δ_e = 1 imposé, liste publiée.

### 5.3 Estimateur [D1]
- Résidu en unités de GEH : e_{s,h} = (ŷ − y) / (5 × √max(y, 25)).
- Cellule **contrainte** : part des jours de J avec k ≥ 15 % à (s, h) ≥ 0,5 (séries sans `k` : jamais contraintes). Résidu unilatéral, min(0, e) ; mise en œuvre par une variable d'écart ≥ 0.
- **Étape C1 (niveau)** : μ̂ = argmin Σ e² avec δ = 1. Aucune valeur attendue n'est avancée : le rapport de 0,64 de S3_deficit_v2 portait sur la demande sans couches et ne s'applique pas ici. Alerte si μ̂ sort de [0,5 ; 2,5], publiée, sans effet. **Publié en C1 : part des cellules (e, h) et part du flux où μ̂ ρ_h P_{e,h} > Q_e à δ = 1.**
- **Étape C2 (répartition, bornée)** :
  - borne haute de chaque entrée : b_e = min(1,30 ; min_{h ∈ 6..19, P_{e,h} > 0} Q_e / (μ̂ ρ_h P_{e,h})) ;
  - si b_e < 0,70 : entrée **« limitée par la capacité »**, δ_e = b_e fixé, sortie des inconnues, listée ;
  - sinon 0,70 ≤ δ_e ≤ b_e ; source interne : 0,70 ≤ δ_I ≤ 1,30 ;
  - δ̂ = argmin Σ e(μ̂, δ)² + Σ_e ((δ_e − 1) / 0,30)². `scipy.optimize.lsq_linear` (1.18.1, déjà au lot), méthode `bvls`, tolérance 1e-10.
- Conséquence : x_{e,h} ≤ Q_e pour toute entrée et toute heure ; **le flux prévu est le flux injecté**.
- Limite : la borne prise sur l'heure la plus chargée vaut pour toute la fenêtre.
- Une seule passe C1 puis C2. Pas d'alternance, pas de retour depuis la simulation.
- Sorties : `bordure_magenta_v4.parquet` (edge_id, hour, q_obs_vph, source ∈ {`observe`, `estime_C`}), 38 entrées, heures 6 à 19 ; `origines_v3.parquet` (hour, facteur = μ̂ × ρ_h × δ̂_I).

### 5.4 Publié (écart à l'a priori)
- Par entrée : P, x, δ̂_e, b_e, statut (identifiée, non identifiée, limitée par la capacité, à une borne), part vue ; μ̂, r̄, ρ_h, δ̂_I ; régression de x sur P (pente, R²) ; total du secteur avant et après.
- Aucun seuil TAG n'est cité : TAG M3.1 § 8.3 n'a pas pu être lu (S10_sources_v1 pt 2).
- Validation croisée par série (information) : C1 et C2 refaits sans les cellules de la série, puis sa prévision ; part de GEH < 5 en pointe, à côté de la valeur dans l'échantillon.
- Si plus de la moitié des entrées identifiées sont à une borne : écrit « structure a priori incompatible avec les comptages à ±30 % ». Les bornes ne sont pas élargies.

### 5.5 Lecture de « jamais la structure OD » [D1]
- C change le niveau (μ), le profil horaire (ρ_h), les marges d'entrée (δ_e) et l'échelle des origines internes (δ_I). Il ne change pas la distribution des itinéraires et des sorties sachant l'entrée : `draw_routes` conserve la composition de la réserve de chaque (entrée, heure), à l'arrondi près ; sans réserve pour l'heure, repli sur la réserve de toute la fenêtre (`border.rs` l. 222-233, 377-407).
- Écarts à la doctrine, à trancher par ADR : le niveau μ est libre, alors que la doctrine du projet borne la correction à ±30 % **autour de l'a priori** (`docs/ROADMAP.md` l. 101, tâche 5a ; règle interne, sans source publiée : S10_sources_v1 pt 6) ; ρ_h et δ_I sont des ajouts à ADR-012.

### 5.6 Version exécutée sans [D1] (doctrine telle qu'écrite)
- x_{e,h} = m_e × P_{e,h} pour les 32 entrées a priori ; origines internes inchangées (E5 inutile) ; pas de μ, pas de ρ_h.
- 0,70 ≤ m_e ≤ min(1,30 ; min_h Q_e / P_{e,h}) ; sous 0,70 : « limitée par la capacité », m_e fixé à la borne.
- m̂ = argmin Σ e² + Σ_e ((m_e − 1) / 0,30)², mêmes résidus, mêmes cellules contraintes, même solveur, une passe. Mêmes publications.
- Le rapport dit alors que le niveau de la demande n'a pas été corrigé au-delà de ±30 %.

## 6. D. Couches de véhicules

| Classe | uvp | Source |
|---|---|---|
| car, taxi | 1,0 | définition de l'uvp (convention) |
| van | 1,0 | **non sourcé** : aucune valeur trouvée (S10_sources_v1 pt 5) ; convention « véhicule léger » |
| hgv | 2,0 | Certu, guide Carrefours urbains, p.156 (copie tierce), lu par S7 ; mesures 1,7 à 2,5 (Cerema C p.47-48) |
| bus | 2,0 | idem ; articulé 3 (sensibilité) |
| motorcycle | 0,5 | Cerema A p.1, B p.5, lus par S7 ; 0,3 selon Certu p.156 (sensibilité) |

- Moteur : un véhicule de classe c consomme uvp_c de crédit d'écoulement, de stock et de plafond de sortie. Sans section `[vehicle.pcu]` : comportement actuel bit à bit.
- Comptage : `flow_veh` reste un nombre de véhicules, toutes classes ; une colonne par classe permet la sensibilité « 2RM non comptés ».
- Les capacités observées sont en véhicules mélangés par heure. Conversion par ū = uvp moyen des tronçons a priori du secteur, fenêtre 6-19 h, lu dans l'incidence de `--border-only`, **fixé avant A**.
- Effet attendu faible : sur la demande v2 entière, ū = 0,9639 avec 2RM à 0,5 et 0,9267 à 0,3 (effectifs de S6 l. 74 ; recalculé par le validator).
- Limite : bus et taxis roulent en réalité dans les voies réservées retirées par A0 ; le moteur les laisse dans les voies générales.
- Les valeurs sont proposées dans `params_proposal.toml` ; PM les recopie.

## 7. Contrôle de vraisemblance (avant le GO) : information

- Run : configuration candidate gelée, 10 graines, fenêtre du GO. Séries N24, pointe, jours de J.
- Observé : état de chaque (série, heure, jour) par `calib_report.etat` sur `k`. Simulé : boucle virtuelle principale, moyenne des graines, par (série, heure).
- Mesures (base heures-capteurs-jours, définitions de S7_capacite_v1) : NF_obs, NF_sim ; rappel R ; fausse alarme FA ; J = R − FA ; les mêmes au seuil 30 % (R30, FA30) ; matrice 4 × 4, kappa, référence « toujours fluide », détail par heure et par série ; base « moyenne des jours » à côté.
- Publiés à côté : sans les séries-heures imposées par B ; sans les séries à occupation suspecte ; témoin moyenne d'arête ; positions 20, 40, 80 m ; τ_s ; accord « la file atteint la boucle » (Q ≥ 5 %, seuil de S8, non sourcé) contre « observé non fluide ».
- Repères déjà publiés (S7 § B) : base R = 7,5 %, FA = 4,1 %, NF simulé 4,2 % contre 23,8 % observé ; s = 800 : R = 9,2 %, FA = 17,8 %.
- **Statut : information.** Aucun seuil, aucun déclencheur, aucune sélection ne s'appuie sur R, FA, J ou NF (règle 19 ; ADR-012, Conséquences). Les déclencheurs de la v1 sont retirés.
- **Santé du moteur (règle 2 de CLAUDE.md), seules conditions d'arrêt**, sur le même run :
  - V3a : conservation, écart sortant/entrant médian des nœuds intérieurs < 1 % ;
  - V3b : aucun passage forcé (règle du coincé) sur une arête notée en pointe ;
  - V3c : véhicules distincts coincés ≤ 1 % des injectés sur la fenêtre ;
  - V3d : même empreinte en deux exécutions, et à 1 fil comme à 20 fils, **toutes les options v3 actives**.

## 8. Constantes de méthode (toutes fixées avant calcul ; choix de méthode non sourcés, sauf mention)

| Nom | Valeur | Origine |
|---|---|---|
| `BIN_K`, `Q_ENV`, `MIN_BIN`, `MIN_H`, `MIN_BINS`, `DESC_PTS` | 2 pts ; 0,95 ; 5 h ; 200 h ; 4 ; 5 pts | repris, `offre_calage.py` |
| `N_CONG_MIN`, `J_CONG_MIN` | 30 h ; 10 jours | fixé ici |
| `NUIT_H`, `K_NUIT`, `NF_NUIT_MAX` | 1-4 h ; 15 % ; 5 % | fixé ici, chiffres de S7 connus |
| `BOOT_JOURS`, `BOOT_SERIES`, `SEED` | 500 ; 2 000 ; 20270102 | fixé ici |
| `V_MAX_POP` | 30 km/h | fixé ici |
| `KM_N_MIN`, `KM_EV_MIN` | 30 ; 10 | fixé en v1, inchangé après le recomptage |
| `PHI_MAX` | 1 | Certu p.158 ; borne protocolaire |
| `DESCENTE_MAX` | 3 arêtes | S5_offre_audit_v1 § 2 |
| `K_LIBRE`, `Q_LIBRE_MIN`, `TAU_N_MIN` | 10 % ; 50 véh/h/voie ; 10 séries | fixé ici |
| alerte v_b | 5 à 30 km/h | fixé ici |
| `K_B`, `B_JOURS_MIN`, `B_N_MIN`, tranches | 30 % ; 20 ; 5 ; 6-9, 10-15, 16-19 h | seuil de la Ville ; fixé ici |
| `C_HEURES`, `C_Y_MIN`, `C_GEH0` | 7..19 ; 25 véh/h ; 5 | fixé ici ; seuil GEH de CLAUDE.md |
| `C_CONTRAINT` | k ≥ 15 % sur ≥ 50 % des jours | seuil de la Ville ; fixé ici |
| `C_DELTA`, `C_SIGMA` | [0,70 ; 1,30] ; 0,30 | règle interne (ROADMAP l. 101), sans source publiée |
| `C_VIS_MIN`, `C_RHO`, alerte μ̂ | 5 % ; [0,5 ; 2] ; [0,5 ; 2,5] | fixé ici |
| V3a, V3c | 1 % ; 1 % | fixé ici |
| seuil « file atteint la boucle » | Q ≥ 5 % | S8, non sourcé |
| `T_TOL` | [0,80 ; 1,25] | fixé ici |
| `N_PASSES_MAX` | 3 | fixé ici |

## 9. Changements nécessaires et tests de vérité

Chaque option est absente par défaut ; sans elle, le run S2_go rejoué redonne `05b577f2…` et les 10 fichiers de bordure à l'identique (ADR-010 p.41), à 1 fil et à 20 fils. `docs/PERF.md` mis à jour après chaque changement. `--virtual-loops` n'existe sur aucune branche (`main` contient `nuit-29dec`, commit 5686d40) : **E3 part de zéro**.

| # | Moteur (sim-engineer), dans cet ordre | Test de vérité |
|---|---|---|
| E6 | `--border-only` écrit `incidence.parquet` (source, classe, h_entrée, arête, h_passage, n) ; lecture de `classe` pour ce seul comptage | Corridor : incidence = réserve sur chaque arête du parcours ; somme par entrée = réserve ; somme par classe = effectifs de la demande ; aucune simulation lancée ; fichiers a priori du GO v2 reproduits à l'identique |
| E1 | `--sim-overrides` (edge_id, lanes, capacity_factor) : sous-réseau simulé et borne Q de la bordure ; pas l'affectation statique | Arc à feux saturé, à φ ∈ {0,15 ; 0,30 ; 1} : **sorties de l'heure = s₀ × voies × φ × γ à ≤ 1 véhicule par heure et par voie, ou ≤ 1 %** ; `lanes` modifié : stockage = ⌊L × voies / 7,5⌋ vérifié par une file pleine ; φ = 1 et voies inchangées : empreinte identique ; **Webster : retard moyen à φ = 0,3 contre la formule, tolérance du test existant, non élargie** ; conservation |
| E3 | `--virtual-loops` (fichier : série, chaîne de l'aval vers l'amont, voies, liste de d) ; modèle de file de S8 ; sortie par (série, d, heure, graine) : Q(d), débit de l'arête qui porte la boucle, file moyenne et maximale par arête | File imposée : Q connu ; écoulement libre : Q = 0 ; arête aval pleine : la file se prolonge en amont ; arête aval non pleine : la file amont n'est pas comptée ; empreinte de `edges_hourly` identique avec et sans l'option |
| E3b | T3bis : arc à feux à 30 km/h, boucle au milieu | Sous la capacité, file sous le milieu : Q = 0 et k_b = q / voies / 3 600 × τ ; au-dessus : Q → 1 et k_b → l_eff / 7,5 |
| E2 | `--exit-caps` (edge_id, hour, plafond uvp/h) en mode `--border-flows`, par `Sim::with_exit_caps`, avec λ_e | Corridor : sorties de l'heure = min(capacité, λ × plafond) à ≤ 1 véhicule par heure ; plafond < arrivée : l'arête amont se remplit à t = stock / (arrivée − plafond) à ±1 pas, puis son débit tombe au plafond ; **cas λ_e < 1 explicite sur une arête `entree_sortie`** |
| E5 [D1] | `--origin-scale` (hour, facteur) : tronçons nés dans le secteur, composition conservée ; N des entrées = arrondi(cible) − départs à l'origine mis à l'échelle | Facteur 1 : identique ; facteur f : arrondi(f × n) par heure ; déterministe par graine |
| E4 | Lecture de `classe` dans la dynamique, section `[vehicle.pcu]` | Tous uvp = 1 : empreinte identique ; flux 100 % à uvp 2 : sorties de l'heure divisées par 2 à ≤ 1 % ; mélange moitié 1, moitié 2 : capacité / 1,5 ; stock d'une file de bus = stock / 2 ; conservation par classe |

Jamais coupés : E6, E1, E3, E3b (ADR-012 A et décision 3). Ordre de coupe en cas de retard : E5 (origines internes laissées à l'a priori, δ_I retiré), puis E4 avec l'accord de PM [D6], puis la règle de classe de B.

| # | Pipeline | Agent | Test |
|---|---|---|---|
| P1 | `voies_generales.py` (A0, Paris entier) | data-engineer | cas de S7 (`busway:left=lane`, sens unique, `:backward`) ; 10 ways relus par le validator |
| P2 | `offre_v3.py` (A1 à A4) | calibration-scientist | nuage synthétique à capacité et k_crit connus ; série censurée ; signature nocturne ; descente avec bifurcation, convergence, longueur ; plafond φ = 1 ; Kaplan-Meier contre un exemple calculé à la main ; fusions ; étanchéité |
| P3 | `sorties_v3.py` (B) | calibration-scientist | p, q̃ et replis ; plafond ≤ C_e ; étanchéité |
| P4 | `entrees_v3.py` (C, § 5.2-5.4 et § 5.6) | calibration-scientist | flux connus retrouvés sans bruit ; borne b_e active ; entrée limitée par la capacité ; cellule contrainte ; entrée non identifiée ; flux prévu = flux injecté ; validation croisée ; étanchéité |
| P5 | `calib_report` : épingles v3 dans `go_motifs_sensibilite`, section « Vraisemblance v3 », lecture des boucles, mentions du § 11.3 | calibration-scientist | un run v2 garde son classement actuel ; un run sans une épingle v3 est classé SENSIBILITÉ |
| P6 [D2] | `offre_tenues.py` (§ 10.4), à verrou, agrégats seulement | calibration-scientist écrit, validator exécute | refuse si sa sortie existe ; refuse hors commit de gel final ; refuse si les tenues liées ne sont pas 13 ; sur données synthétiques, aucune sortie ne porte d'identifiant de série |
| P7 | `params_json` : export de `[vehicle.pcu]` | calibration-scientist | aller-retour TOML → JSON |

## 10. Ordre, passes, gel, vérification

### 10.1 Ordre
1. Protocole v2 signé par le validator, commité. ADR de PM sur [D1] à [D4] : sans lui, les versions par défaut s'exécutent.
2. E6, E1, P1 à P4 : codés, testés, commités. Aucun estimateur sur données réelles avant le point 4.
3. **`--border-only` a priori (E6)** : P, incidence, **ū**. Contrôle des empreintes a priori du GO v2.
4. A0 (si [D4]), A1 à A4 sur J, ū connu. Rapport `S11_offre_v3_v1.md`. Le validator recalcule 5 séries à la main. **AUD-R4 ne bloque pas ce point** (requalifiée, S10-R11).
5. B. Même rapport.
6. C (§ 5.2-5.4 avec [D1], sinon § 5.6). Rapport `S12_entrees_v3_v1.md`.
7. PM recopie les constantes proposées (§ 12.3) dans `data/params.toml`.
8. E3, E3b, E2, puis E5 et E4, verts.
9. **Gel candidat** : ajout daté au protocole, SHA-256 complets. Conditions : T3bis vert ; **AUD-R4 levée par le validator** (occupation critique du modèle à la boucle, ĉ_g × τ_g / 3 600, entre 10 et 18 %, ou écart justifié) ; S7-R fermée (absorbée par A, ADR-012).
10. Passes (§ 10.2), gel final (§ 10.3), vérification sur stations tenues (§ 10.4) [D2], puis run GO et `calib_report --go-secteur`, une seule fois.

### 10.2 Passes : déterministes, santé du moteur seulement [D4]
- A, B, C sont des estimateurs fermés : aucune boucle de réglage entre la simulation et eux.
- Passe 1 = configuration candidate. **Si elle tient V3a à V3d, elle est la configuration du GO**, quels que soient R, FA, J et NF.
- Sinon, dans cet ordre fixe, 3 passes au plus :
  1. un défaut de code prouvé par un test de vérité qui échoue (test existant ou test ajouté pour le défaut) : **L1**, correction du code, méthode inchangée, nouvelle passe ;
  2. sinon, si V3b ou V3c échoue : **L2**, `--no-block-box` (option existante), nouvelle passe ;
  3. sinon (V3a ou V3d échoue sans défaut prouvé, ou L2 déjà actif) : arrêt.
- L2, une fois activé, le reste. Une passe L1 peut suivre une passe L2 seulement si un défaut est prouvé.
- **Configuration du GO = la première passe qui tient V3a à V3d.** Si aucune ne tient au bout de 3 passes, ou au jeudi 14 janv. à 18 h : pas de run GO v3 ; le rapport le dit et renvoie au GO v2 (NO-GO signé) ; PM tranche.
- Chaque passe : cause écrite, ajout daté signé par le validator AVANT le run, fiche dans `docs/EXPERIENCES.md`. Toutes les passes sont publiées.
- `calib_report --go-secteur` n'est lancé sur aucune passe.
- **Sans [D4] (les passes sont un ajout à ADR-012) : une seule passe.** Si elle ne tient pas V3a à V3d, pas de run GO v3.
- Les anciens leviers L3 (capacités à la borne haute de l'IC), L4 (sorties sans règle de classe) et L5 (bornes de C à [0,5 ; 2]) sont des sensibilités (§ 13) ; aucune n'est promue.

### 10.3 Gelé avant le run de GO (SHA-256 complets, ajout « Gel v3 »)
Commit du code ; binaire ; `data/params.toml` et `params.json` ; `network_paris_v12c_v3` (`d09e7638…`) ; `voies_generales_v1.parquet` ; `offre_v3_series.parquet`, `offre_v3_classes.json`, `offre_v3_aretes.parquet` ; `sorties_v3.parquet` ; `bordure_magenta_v4.parquet` ; `origines_v3.parquet` ; `boucles_v3.parquet` ; `incidence.parquet` et ū ; demande `provisional_couches_v2` (`c52027fd…`) ; plans `feux_secteur_refA_v3` (`8c968984…`) ; `secteur_magenta_simule_v1`, `secteur_magenta_score_v1`, `sensor_edges_v4`, `doublons_k3_paires_v4` ; empreinte du fichier de splits (`0f93cc6a…c8b4`, telle qu'enregistrée par `splits_guard.provenance`) ; fichiers a priori de bordure et flux d'équilibre (S6 § 2) ; liste des séries-heures imposées par B ; numéro de la passe retenue et état de L2 ; absence de `--border-k`. `calib_report` épingle ces empreintes ; tout run qui en diffère est classé SENSIBILITÉ.

### 10.4 Vérification sur les stations tenues à l'écart [D2]
- **Quand** : après le commit de gel final, avant le run GO. **Une fois** : `offre_tenues.py` écrit `results/calibration/v3_tenues_offre.json` et refuse de tourner si le fichier existe. Exécutée par le validator ; inscrite dans `docs/EXPERIENCES.md`.
- **Lu** : stations de T_offre (§ 1), jours de calage seulement, colonnes `q`, `k`, `usable`. Aucune sortie de simulation. Les 13 tenues liées, la tenue du secteur et les 12 hors score ne sont pas lues.
- **Calculé** : A1 sur chaque série tenue, en mémoire ; puis, avec les règles, groupes et fusions des § 3.3, 3.4 et 4.2 : ĉ_g^T, τ_g^T, ρ_g^T.
- **Écrit : des agrégats par groupe seulement** (n, événements, ĉ_g^T, τ_g^T, ρ_g^T, IC bootstrap, rapport à la valeur calée, verdict). **Jamais une ligne par série tenue**, ni dans le fichier, ni dans un journal.
- **Test, une constante à la fois, même règle pour les trois** : valeur tenue / valeur calée ∈ [0,80 ; 1,25], pour chaque groupe identifié au calage et évaluable chez les tenues. Groupe non évaluable : test regroupé sur la médiane des rapports à la valeur du groupe. Rien d'évaluable : « non évaluable », qui n'est pas un succès.
- **Étiquettes qui en résultent** (dans `params_proposal.toml` et en tête du rapport GO) : ĉ_g, τ_g, ρ_g portent « vérifié hors échantillon », « échec hors échantillon » ou « non évaluable ». μ̂, r̄, ρ_h, π_{g,h}, δ̂ portent toujours **« calé dans l'échantillon, non vérifié hors échantillon »**.
- **Si un test échoue** : rien n'est réestimé ; aucune donnée tenue n'entre dans le calage ; aucune passe supplémentaire. Le run GO a lieu sur la configuration gelée. Échec de ĉ_g : première ligne du rapport « offre de classe non vérifiée hors échantillon », et réserve bloquante pour la tâche 4.1. Échec de τ_g : les états simulés sont publiés avec cette mention. Échec de ρ_g : la règle de classe de B est publiée avec cette mention.
- **Irréversible** : toute réestimation de l'offre après cette lecture rend les stations tenues non indépendantes pour l'offre, jusqu'à l'étape 7 comprise.
- Ne couvre pas : les capacités par série, π_{g,h}, C, les états simulés. Leur preuve hors échantillon reste l'étape 7.
- **Sans [D2] : rien n'est lu.** ĉ_g, τ_g, ρ_g portent « non vérifié hors échantillon » ; le GO est prononcé avec cette mention.

### 10.5 Ce qui est transféré à Concorde-Opéra (ADR-008 décision 2 ; S10-R4, bloquante pour l'étape 7, pas pour le GO) [D5]
Proposition, à fixer par ADR avant l'étape 7 :
- **Figé, transféré tel quel** : s₀, uvp, l_eff, `jam_spacing_m` ; ĉ_g, τ_g, ρ_g, π_{g,h} ; toutes les constantes du § 8 ; μ̂ (avec [D1]).
- **Recalculé par formule, sans ajustement** : φ_g = ū × ĉ_g / (s₀ × γ̄_g) avec le γ̄_g et le ū du secteur de transfert.
- **Non transféré** : les capacités par série (toutes les arêtes reçoivent la règle de classe) ; δ_e (= 1) ; δ_I (= 1).
- **Données locales, au même titre que la bordure de Magenta** : flux des entrées observées du secteur de transfert et profil ρ_h qui en découle ; plafond de ses sorties observées.
- Une variante « méthode rejouée » (A2 et C refaits sur les séries de Concorde-Opéra) serait un recalage : elle ne peut pas porter le nom de transfert.
- La validation temporelle de l'étape 7 est affaiblie par C : mêmes séries, jours voisins d'une moyenne ajustée. À écrire dans le rapport de l'étape 7.

## 11. Circularités, degrés de liberté, mentions obligatoires

### 11.1 Circularités
| Circularité | Effet | Traitement |
|---|---|---|
| C ajuste les entrées sur les comptages des 27 séries du GO | Somme horaire ajustée presque par construction ; GEH dans l'échantillon | Mention n° 1 du § 11.3 ; ≤ 34 inconnues bornées contre 351 cellules ; profil tiré de la bordure ; validation croisée publiée ; étape 7 |
| B plafonne la sortie 21185 avec le débit de la série notée 4980 | Débit simulé ≤ observé aux heures saturées ; double emploi avec A | Séries-heures listées avant le run ; critères publiés avec et sans ; verdict sur 27 |
| A donne à chaque série notée sa propre capacité | Le débit simulé ne dépasse plus le maximum observé de la série | Dit ; ne garantit rien sur le niveau moyen |
| A (capacité et τ) contre les états | En régime fluide, k simulé = τ × débit : la frontière à 15 % est bien placée dès que le débit l'est | τ par groupe ; R30 et FA30 publiés à part ; états en information seulement |
| Plans de référence tirés des débits de calage | γ_e dépend faiblement des débits observés | Déjà déclaré (S2_offre_v1) |
| Passes | Aucune : la sélection ne lit aucune observation | § 10.2 |

### 11.2 Degrés de liberté
| Bloc | Inconnues | Observations |
|---|---|---|
| A, par série | 1 donnée (c_s) ; k_crit, τ_s, ρ_s pour diagnostic | ≥ 200 heures, environ 1 400 nominales |
| A, groupes | ĉ_g et τ_g : 3 + 3 (2 + 2 si G3 fusionne) | estimables : 85, 92, 30 avant exclusions (§ 3.3) |
| B, observée | 0 (report) | ≤ 62 jours par heure, 1 sortie |
| B, classe | π_{g,h} : 14 heures par groupe ; ρ_g : 1 par groupe | même population que A |
| C | μ, ≤ 32 δ_e, δ_I ; ρ_h reporté (sans [D1] : ≤ 32 m_e) | 27 × 13 = 351 cellules de jour moyen |
| D | 0 | sans objet |
| Vraisemblance | 0 | 24 × 5 = 120 cellules ; 6 147 heures-capteurs-jours (S5 l. 17) |
| GO | 0 | 27 × 5 cellules pour la somme ; 27 × 5 × 62 nominales pour le GEH |

### 11.3 Mentions obligatoires en tête du rapport GO v3 (générées par `calib_report`)
1. Le GO v3 est un test **dans l'échantillon** : entrées, capacités et sorties sont calées sur les séries et les jours qui servent aux critères. Il montre que le moteur porte une configuration calée (pas de blocage, propagation, états), pas qu'il prévoit.
2. Étiquette de chaque constante calée (§ 10.4).
3. Un φ sous 0,44 est un produit (voies, frictions, vert réel, aval), pas un débit de saturation.
4. l_eff = 5,5 m est une hypothèse d'auteurs.
5. Les itinéraires sont ceux du GO v2, affectés avec les anciennes capacités.
6. Séries-heures imposées par B, et les deux calculs.
7. Simulation d'un jour moyen ; états simulés classés sur la moyenne des graines.
8. L'incertitude sur la demande n'est pas couverte (ADR-010 p.42).
9. Version de C exécutée (§ 5.2-5.4 ou § 5.6) et état de [D1] à [D4].

## 12. Garde-fous, sources, constantes à proposer

### 12.1 Garde-fous
| Grandeur | Garde-fou | Effet | Source |
|---|---|---|---|
| φ_e, φ_g | ≤ 1 | plafond | 1 800 uvpd/h, Certu p.158 (lu par S7) ; borne protocolaire : Paris mesure jusqu'à 1 906 (Cerema C p.34-35) |
| φ_g | ≥ 0,44 | alerte [D3] | Cerema A p.4, B p.35 (lus par S7) |
| ĉ_g | repère 357 à 395 par voie | publié, sans effet | Natterer et al., § 4, tableau 4 (lu, S10_sources) |
| k_crit médian par groupe | 10 à 25 % | alerte | 11,6 à 14,3 % = 21 à 26 véh/km/voie (zone 1 seulement) × 5,5 m, calcul du projet ; 15 à 21 % : S2_offre_v1 |
| occupation critique du modèle à la boucle | 10 à 18 % | condition de levée d'AUD-R4 | PORTE1-R2 |
| v_b,g | 5 à 30 km/h | alerte | non sourcé |
| réduction de classe de B | ≤ 10 % | alerte | Cerema A p.2, B p.32 (lus par S7) |
| μ̂ | 0,5 à 2,5 | alerte | non sourcé |
| δ_e, m_e | 0,70 à 1,30 et capacité | borne | règle interne (ROADMAP l. 101) |

### 12.2 État des sources (d'après S10_sources_v1)
| Point | État |
|---|---|
| l_eff = 5,5 m | lu : hypothèse des auteurs (Natterer et al., § 2.2), prépublication |
| Densité critique 21 à 26 | lu : zone 1 seulement ; « 12 à 14 % » est un calcul du projet |
| Seuils 15 / 30 / 50 % | lus et confirmés : notice de la Ville, 7 juin 2019, p. 3 |
| Position des stations | lue et confirmée : notice, p. 1, § 1.2 ; aucune distance |
| TAG M3.1 | **non lu, aucune valeur citable** ; retiré du § 5.4 |
| Borne ±30 % | **aucune source publiée** ; règle interne |
| uvp de l'utilitaire léger | **non trouvé** |
| Kaplan et Meier (1958) ; Brilon, Geistefeldt et Regler (2005) ; Cassidy (1998) | références confirmées, textes non lus ; usage de Kaplan-Meier pour la capacité contesté par deux prépublications non lues |
| `jam_spacing_m` = 7,5 m | convention MATSim, non vérifiée |
| Cerema, Certu (pages) | lus par S7, citations exactes non relevées ; guide Certu sur copie tierce |
| HCM | non ouvert ; aucune valeur du HCM n'est utilisée |

### 12.3 À proposer dans `docs/params_proposal.toml` (PM recopie)
- `[vehicle.pcu]` : car, taxi = 1,0 ; van = 1,0 (non sourcé) ; hgv, bus = 2,0 ; motorcycle = 0,5.
- `[offre_v3]` : ĉ_g, φ_g, τ_g par groupe, avec IC, effectifs, empreinte de `offre_v3_classes.json`, commit de la méthode, **et leur étiquette du § 10.4**. Proposés après la vérification sur stations tenues quand [D2] est accordé.
- `[sorties_v3]` : ρ_g (avec étiquette) ; π_{g,h} par renvoi au fichier, étiqueté « calé dans l'échantillon ».
- `[entrees_v3]` : bornes, poids ; μ̂ et r̄ étiquetés « calé dans l'échantillon ».
- `vehicle.occupancy_eff_length_m` : inchangé, commentaire « hypothèse d'auteurs ».
- `supply.saturation_flow_vphgpl` : inchangé à 1 800.
- Les φ_e et c_s par série restent dans les fichiers Parquet gelés : ce sont des données par arête.

## 13. Sensibilités déclarées (après le gel final, sans verdict, aucune promue)
- Par post-traitement, sans run : position 20, 40, 80 m ; τ_s ; occupation de file à 1,0 ; 2RM non comptés.
- Par run (16) : capacité +10 % et −10 % ; demande +10 % et −10 % ; B sans règle de classe ; capacités à la borne haute de l'IC ; C à [0,5 ; 2] ; 2RM à 0,3 uvp ; sans A0 ; profil sans l'entrée 21615 (S3-3) ; φ_g écrêté à 0,44 (obligatoire) ; sans D ; φ_e ≤ 1 / γ_e ; 1548 traitée en saturante ; A3 sans bordure ; φ_g normalisé par le γ reconstruit de chaque série.

## 14. Calendrier, heures-cœur, risques

Base de coût : un run complet avec affectation statique = 5 min 56 s à 20 fils, soit 2,0 h-cœur au plus (S5_affectation_v1 l. 23).

| Dates | sim-engineer | data-engineer | calibration-scientist | validator |
|---|---|---|---|---|
| 31 déc. - 2 janv. | chiffre E1 à E6 | lit P1 | | relit les 9 points de la v2 ; requalifie AUD-R4 |
| 2 - 5 janv. | E6, E1 ; rejeu des empreintes (4 h-cœur) | P1 (< 0,5 h-cœur) | P2 à P4 sur données synthétiques | tests de vérité ; 10 ways de A0 |
| 5 janv. | `--border-only` a priori (2 h-cœur) | | ū | |
| 6 - 7 janv. | E3, E3b | appui | A0 à A4, B (< 1 h-cœur) | recalcul de 5 séries |
| 8 janv. | E2 | | C ; propositions de constantes | étanchéité A, B, C |
| 9 - 10 janv. | E5, E4 (coupables) | | P5 à P7 | |
| 11 janv. | | | gel candidat ; passe 1 (2 h-cœur) | lève AUD-R4 ; signe le gel candidat |
| 12 - 14 janv. | L1, L2 si besoin | | passes 2 et 3 (4 h-cœur) | signe chaque ajout avant le run |
| 14 janv. | | | gel final | vérification sur stations tenues (< 0,5 h-cœur) |
| 15 - 16 janv. | | | run GO, `calib_report`, rapport (2 h-cœur) ; sensibilités (32 h-cœur) | |
| 17 - 18 janv. | | | corrections de rédaction | contre-vérification (2 h-cœur) |
| 19 janv. | | | | GO / NO-GO par PM |

Total : 50 h-cœur au plus (borne haute : mur × 20 fils). Aucun run ne dépasse 15 min de mur ; une fiche `EXPERIENCES.md` par passe est exigée quand même.

**Dates de coupe.** E6 et E1 verts le 5 janv. au soir, sinon l'estimation glisse jour pour jour. E3 et E3b verts le 8 janv. au soir. Gel candidat au plus tard le 13 janv. ; au-delà, pas de run GO v3 le 19 janv. (PM tranche). E5 puis E4 sont coupés s'ils ne sont pas verts le 10 janv. au soir.

Risques :
1. E3 part de zéro et ne peut pas être coupé.
2. Blocage du secteur une fois les capacités divisées par 3 à 9 (S7 : 888 coincés à s = 800). Seul L2 y répond ; s'il ne suffit pas, il n'y a pas de GO v3.
3. Arêtes plafonnées à φ = 1 : le débit simulé y reste sous l'observé, par construction.
4. Kaplan-Meier non identifié pour un groupe : φ_g = 1.
5. C limité : entrées « limitées par la capacité » ou aux bornes ; sans [D1], niveau non corrigé au-delà de ±30 %.
6. Si les boucles sont près des lignes d'arrêt, le milieu de la rue ne reproduira pas les états.
7. Réserves ouvertes qui touchent ce protocole : AUD-R4 (jusqu'au gel candidat), GO-V-B4 (ce qu'un GO dans l'échantillon prouve), AUD-B2, S10-R1 (porte de 4.1), S10-R4 (étape 7).
8. Non traité : vitesses libres, routage itératif dans le secteur (2.7), carrefours à priorité, bus et taxis en voie réservée, variabilité d'un jour à l'autre, population synthétique.

## 15. Ce que PM doit trancher par ADR (liste fermée)

| # | Décision | Paragraphes qui en dépendent | Exécuté sans décision |
|---|---|---|---|
| D1 | C avec niveau libre μ, profil ρ_h et échelle des origines internes δ_I : amende la règle « ±30 % autour de l'a priori » et ajoute à ADR-012 (avis du validator : oui, par ADR) | § 5.2 à 5.5, E5, § 10.5 (μ̂) | § 5.6 : marges d'entrée à ±30 % de l'a priori, rien d'autre |
| D2 | Lecture unique, en agrégats, des stations tenues hors secteur et non liées, sur les jours de calage, pour ĉ_g, τ_g, ρ_g ; GO prononcé même en cas d'échec, avec réserve bloquante pour 4.1 (avis : oui, sous ces conditions) | § 10.4, P6, étiquettes des § 11.3 et 12.3 | aucune lecture ; constantes « non vérifiées hors échantillon » |
| D3 | Lecture de « borné » (ADR-012 A) : plafond à 1, alerte sous 0,44 sans écrêtage (avis : confirmer) | § 3.2 pt 6, § 3.3, § 12.1 | valeur estimée gardée ; variante à 0,44 en sensibilité obligatoire |
| D4 | Ajouts à ADR-012 : A0 (voies générales, règle de S7) et passes L1 / L2 limitées à la santé du moteur (avis : oui ; pas de sélection sur J) | § 3.0, § 10.2 | voies inchangées ; une seule passe |
| D5 | Ce qui est figé dans le transfert à Concorde-Opéra | § 10.5 | sans effet sur le GO ; bloque l'étape 7 |
| D6 | Accord pour couper D (E4) en cas de retard au 10 janv. | § 9, § 14 | D n'est pas coupé ; le gel candidat glisse |

Réglés par défaut, sans décision à prendre (un ADR ne serait requis que pour faire autrement) : les séries-heures imposées par B restent dans le dénominateur, les deux calculs sont publiés (ex-Q3) ; le contrôle de vraisemblance est une information (ex-Q5) ; les itinéraires du GO v2 sont gardés (ex-Q7, ADR-010 p.40) ; 2RM à 0,5 uvp, 0,3 en sensibilité (ex-Q8, acté quand PM recopie la constante).

## 16. À contre-vérifier par le validator (les neuf points, et ce qui a changé avec eux)
1. B1 : plafond à 1 aux § 3.2, 3.3 et 12.1 ; variante au § 13.
2. B2 : règle de descente du § 3.2 pt 2, et son test en P2.
3. B3 : borne b_e, statut « limitée par la capacité », égalité entre flux prévu et flux injecté ; même règle au § 5.6.
4. B4 : ordre du § 10.1 (pt 3 avant pt 4) ; E6 lit `classe` pour le seul comptage.
5. B5 : effectifs recomptés ici (496 séries, 368 estimables ; population : 85, 92, 30 estimables ; 29 en calage seul pour G3 ; 33 séries dans le secteur dont 25 estimables). Méthode du comptage : `offre_calage.charger` et `nuage`, heures et classes d'occupation comptées, aucune enveloppe calculée. Les sorties par classe sont reprises du validator (residential 16 avec l'arête `entree_sortie`).
6. B6 : § 10.2 ne lit aucune observation ; § 7 sans déclencheur.
7. B7 : extension à τ_g et ρ_g ; étiquettes ; statut de l_eff.
8. B8 : tolérances du § 9.
9. B9 : T_offre du § 1, sortie en agrégats, phrase sur l'irréversibilité, § 15.
10. Choix de cette version non demandés par le validator : § 5.6 (version de C sans ADR) ; § 10.5 (proposition de transfert) ; date d'arrêt des passes avancée au 14 janv. ; repère Natterer au § 12.1 ; sensibilité « occupation de file à 1,0 ».
11. Non vérifié ici : pages des sources ; contenu du GO v2 (interdit) ; SHA du fichier de splits (cité d'après les rapports antérieurs).
