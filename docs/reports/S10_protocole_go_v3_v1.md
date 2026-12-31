# S10 : protocole v3 du GO final (19 janv. 2027), MÉTHODE (v1)

31 déc. 2026, calibration-scientist. Commande : ADR-012 (points A à D, contrôle de vraisemblance). **Conception seule.** Aucun estimateur calculé, aucun run lancé, aucun code modifié, rien de commité. Lus : les rapports cités, le code cité, des schémas et des effectifs (étiquetés « effectif lu ici »). Non lus : `results/sim/GO_v2*`, `docs/reports/GO_provisoire_v2*`, toute station ou tout jour tenus à l'écart. À relire par le validator, puis à commiter AVANT tout calcul. Les seuils du GO ne changent pas (PROGRAMME l. 47, ADR-009, ADR-010 p.14, 16, 24).

Convention : « fixé ici » = hyperparamètre de méthode choisi dans ce document, sans lecture de résultat nouveau. « repris » = constante déjà commitée. « à sourcer » = renvoi à la liste du § 12.2. Quand une valeur est fixée en connaissant un chiffre déjà publié, c'est dit.

## 0. Résumé de la chaîne v3

| Bloc | Grandeur observée | Paramètre du moteur réglé | Degrés de liberté |
|---|---|---|---|
| A0 | étiquettes OSM de voies réservées (règle a_bas de S7) | `lanes` du réseau simulé (voies générales) | 0 (règle) |
| A | maximum de l'enveloppe débit-occupation horaire, par série | `capacity_factor` de l'arête de contrôle (pas `saturation_flow_vphgpl`, pas le plan de feux) | ≤ 27 dans le secteur |
| A | médiane de Kaplan-Meier de la capacité par voie, par groupe de classe | `capacity_factor` des autres arêtes du secteur | 3 |
| A | pente de la branche fluide (occupation par véhicule) | équation de mesure de la boucle virtuelle (aucun effet sur la dynamique) | 3 |
| B | débits observés en régime saturé aux sorties | `ExitCaps` (plafond horaire des sorties) | 0 ajusté (report direct) + 45 de classe |
| C | comptages intérieurs des séries de calage | flux horaires des 32 entrées a priori et échelle des origines internes | 1 + ≤ 33, bornés |
| D | classe du trajet | équivalent voiture (uvp) par véhicule | 0 ajusté (6 constantes sourcées) |

Ordre imposé (offre avant demande) : A0 → A → B → flux a priori et incidences → D (ū) → C → gel candidat → passes (≤ 3) → gel final → vérification sur stations tenues (une fois) → run GO et `calib_report` (une fois).

## 1. Données et périmètres (tout passe par `splits_guard`)

| Ensemble | Définition | Lecteur | Effectif |
|---|---|---|---|
| J | jours de calage | `splits_guard.calage_scope()[0]` | 62 (S5_offre_audit_v1 l. 11) |
| E_offre | séries d'estimation de l'offre : stations de calage hors jumelles des tenues (ADR-010 p.15) et stations de bordure (visibles) ; une série par groupe K3 (représentant, ADR-002) ; arcs `usable` | `feux_reference.stations_admises`, comme `offre_calage.py` | 507 séries, 375 estimables (S2_offre_v1 l. 17-18) |
| N27 | séries notées du secteur | `calib_report.go_series` | 27 (ADR-010 p.16) |
| N24 | N27 réduites aux séries qui publient `k` > 0 en pointe | S6_protocole_go_v2_v2 § 1bis ; liste recalculée et publiée | 24 attendues (sans 550, 1554, 6207 ; S5 l. 11) |
| T_offre | stations tenues notées (`score_scope()["tenues"]`), hors toute station ayant une arête dans le secteur simulé, dédupliquées K3 (ADR-009 p.6) | nouveau lecteur à verrou (§ 10.4) | non lu |

- Colonnes lues de `counts.parquet` : `iu_ac`, `t_start_local`, `q`, `k`, `usable`. Lignes `usable` seules. `k` en % divisé par 100.
- Heures : A et B, 0 à 23 h ; C, 7 à 19 h (la fenêtre simulée est 6 h + 14 h, l'heure 6 sert de chauffe) ; vraisemblance, pointe 8, 9, 17, 18, 19 h.
- **Preuve d'étanchéité, pour chaque module A, B, C** (précédent : `offre_calage --verif`) : multiplier par 3 les `q` et `k` de toutes les lignes non admises ne change aucune sortie (empreinte identique) ; multiplier par 1,5 les lignes admises la change. Le rapport d'exécution cite les deux empreintes.
- Jamais lus avant l'étape 7 : les 21 jours de validation, les 20 jours de réserve, la station tenue du secteur, les 12 stations hors score. La seule lecture de stations tenues est celle du § 10.4.

## 2. Ce qui est identifiable, ce qui ne l'est pas

| Question | Identifiable | Non identifiable | Traitement |
|---|---|---|---|
| Capacité d'une série qui sature | Le débit horaire soutenu maximal (capacité horaire effective du goulot qui commande la série) | Le débit de saturation s, la part de vert réelle, les voies utiles, le blocage aval : seul leur produit est vu (S2_offre_v1, verdict) | Le produit est appliqué à `capacity_factor` ; s = 1 800 et le plan de référence restent inchangés |
| Données horaires | La capacité soutenue sur l'heure, et l'état horaire au sens de la Ville (même agrégation que `etat_trafic`, S5 l. 23) | La capacité au quart d'heure, le facteur de pointe dans l'heure ; une heure qui mélange deux régimes tombe sous la courbe (biais vers le bas, sens connu, ampleur inconnue) | Le moteur est alimenté et noté à l'heure : le paramètre calé est une capacité horaire, cohérente avec l'usage. Statut « saturante » exigeant (§ 3.1) ; sensibilité capacité +10 % |
| Série qui ne sature jamais | Une borne basse de la capacité (maximum observé) | La capacité | Observation censurée à droite ; Kaplan-Meier par groupe (§ 3.3) ; plancher par arête (§ 3.2) |
| Position de la boucle | Rien (S8_declaration_v2) | La distance à la ligne d'arrêt | Hypothèse principale : milieu de la rue (ADR-010 p.39) ; 20, 40, 80 m en sensibilité |
| Occupation par véhicule | Le rapport longueur effective / vitesse locale (pente de la branche fluide) | La longueur effective et la vitesse séparément | Longueur effective sourcée (5,5 m, à sourcer), vitesse à la boucle calée (§ 3.4) |
| État aval des sorties sans capteur | Rien dans le secteur | Tout | Règle de classe estimée sur E_offre (§ 4.2), étiquetée a priori ; sensibilité sans la règle |
| Flux des entrées sans capteur | La part vue par au moins une série notée | Les entrées vues par aucune série ; la répartition entre entrées qui alimentent les mêmes séries | Régularisation vers l'a priori recentré, bornes ±30 % ; liste des entrées non identifiées publiée (§ 5) |
| Demande sous congestion | Une borne basse (le débit observé) | La demande quand le débit est plafonné | Résidu unilatéral sur les cellules contraintes (§ 5.3) |
| Deux-roues vus par les boucles | Rien (S3_deficit_v2) | Oui ou non | Principal : toutes les classes comptées (convention de la demande v2) ; sensibilité sans 2RM |
| Variabilité d'un jour à l'autre | La distribution observée | Sa reproduction : la simulation est un jour moyen (les états, non linéaires, sont sous-estimés par un jour moyen) | Limite écrite ; sensibilité demande +10 % |

## 3. A. Offre calée sur les observations

### 3.0 A0, voies générales (si Q1 = oui ; sinon `lanes` inchangé partout dans ce document)
- Règle a_bas de S7_capacite_v1 § A (a), inchangée : voies générales = `lanes` − positions `designated` de `psv:lanes`, `bus:lanes`, `bicycle:lanes` (ou `lanes:psv` / `lanes:bus` si plus grand), dans le sens de l'arête, jamais sous 1.
- Appliquée à toutes les arêtes de Paris (colonne `voies_gen`), pour que la normalisation par voie soit la même à l'estimation (Paris) et à l'application (secteur). Le réseau de routage reste `network_paris_v12c_v3` (Q7) ; `voies_gen` ne sert qu'à l'estimation et à la simulation du secteur (stockage = ⌊L × voies_gen / 7,5⌋, occupation par voie).
- Condition : le validator relit la règle sur 10 ways tirés au hasard (S7 § D.2, jamais fait) avant l'estimation A.

### 3.1 A1, diagramme fondamental par série (toutes les séries de E_offre)
Nuage de la série s : heures (jour ∈ J, h ∈ 0..23), couples (q, k).
1. Classes d'occupation de 2 points ; enveloppe = quantile 0,95 de q par classe d'au moins 5 heures ; **c_s = maximum de l'enveloppe** (véh/h, toute la section) ; **k_crit,s** = centre de la classe du maximum. Série estimable si ≥ 200 heures et ≥ 4 classes (constantes reprises de `offre_calage.py` : `BIN_K`, `Q_ENV`, `MIN_BIN`, `MIN_H`, `MIN_BINS`).
2. Signature nocturne : NF_nuit,s = part des heures 1 à 4 h avec k ≥ 15 %. **Occupation suspecte** si NF_nuit,s ≥ 5 % (fixé ici, en connaissant S7 l. 72 : 1548 à 27 %, 1547 à 11 %, les autres ≤ 4 % ; tout seuil entre 4 et 11 % donne la même partition sur ces chiffres publiés).
3. Statut :
   - **saturante** (capacité identifiée) : une classe d'enveloppe au-delà de k_crit,s + 5 points (`DESC_PTS`, repris), ET n_cong,s ≥ 30 heures avec k ≥ k_crit,s + 5 points, réparties sur ≥ 10 jours distincts (fixé ici), ET occupation non suspecte ;
   - **censurée** sinon : c_s est une borne basse ;
   - **non estimable** : traitée comme une arête sans capteur.
4. Incertitude : bootstrap par jours (rééchantillonnage des jours de J avec remise, 500 tirages, graine 20270102), IC 95 % par percentiles de c_s et k_crit,s. Publié ; aucune règle n'en dépend, sauf le levier L3 (§ 10.2).
5. Publié par série : n heures, c_s, IC, k_crit,s, statut, n_cong, NF_nuit, voies, groupe.

### 3.2 A2, application aux arêtes qui contrôlent les séries du secteur
Pour chaque série s de E_offre ayant une arête dans le secteur simulé :
1. Chaîne = arêtes `usable` et `observe` du représentant (`sensor_edges_v4`), dans l'ordre `seq`.
2. Arêtes de contrôle E*(s) : les arêtes de la chaîne dont le nœud aval porte un plan dans le run ; si le nœud aval de la dernière arête de la chaîne n'en porte pas, on descend tant que le nœud n'a qu'un successeur (demi-tour exclu), sur 3 arêtes au plus (règle de S5_offre_audit_v1 § 2, erreur 2) ; la première arête à feux rencontrée entre dans E*(s) ; sinon (bifurcation sans feu, ou 3 arêtes dépassées), la dernière arête de la chaîne y entre avec γ = 1.
3. γ_e = vert effectif / cycle de l'approche, lu dans `--signals-audit` avec les plans du run (`feux_secteur_refA_v3` sur ses nœuds, plans reconstruits ailleurs) ; γ_e = 1 sans feu.
4. **Série saturante :** φ_e = ū × c_s / (s₀ × voies_e × γ_e), avec s₀ = `supply.saturation_flow_vphgpl` (1 800, inchangé), voies_e = `voies_gen`, ū = uvp moyen par véhicule (§ 6 ; ū = 1 si D est coupé).
5. **Série censurée ou suspecte :** φ_e = max(φ_g(e), ū × c_s / (s₀ × voies_e × γ_e)) : la règle de classe (§ 3.3), jamais sous la borne basse observée.
6. Borne physique : φ_e ≤ 1 / γ_e (capacité horaire ≤ s₀ × voies, vert continu). Les arêtes où φ_e > 1 sont listées (« le plan de référence donne moins de capacité que l'observé ») : c'est un défaut du plan, pas de s.
7. Arête réclamée par deux séries : celle qui a une arête notée sur e, sinon la plus proche en nombre d'arêtes, sinon le plus petit c_s.
8. Ce que cela suppose, à écrire dans le rapport du GO : φ_e absorbe voies inutilisables, frictions, tournants gênés, part de vert réelle inférieure au plan et blocage aval moyen. Il est **exogène et constant** ; l'optimiseur de la phase 4 ne le modifiera pas. Si une part de φ_e vient en réalité du vert ou du blocage aval, le gain d'un plan optimisé est mal attribué (sens non identifiable).

### 3.3 A3, multiplicateur par groupe de classe pour les autres arêtes
- Population : séries estimables de E_offre, tous arcs à vitesse limite ≤ 30 km/h, voies homogènes (`homogene`), occupation non suspecte. Le secteur simulé n'a que des arêtes à 15, 20 ou 30 km/h (effectif lu ici : 3, 53, 524).
- Groupes (fixés ici, sur les effectifs lus ici dans `offre_calage_v1.parquet`, à 30 km/h : primary 132 séries estimables dont 67 à branche descendante, secondary 129 dont 62, tertiary 31 dont 8, residential 10 dont 6 ; aucune série en living_street) : **G1** = primary ; **G2** = secondary ; **G3** = tertiary, residential, living_street, unclassified. Les `_link` suivent leur classe mère.
- Variable : x_s = c_s / voies_s (véh/h par voie générale). Événement si la série est saturante, censure à droite sinon.
- Estimateur : Kaplan-Meier entre séries. Valeurs triées ; à chaque valeur d'événement x_i, n_i = nombre de séries avec x ≥ x_i, d_i = événements à x_i (événements avant censures à valeur égale) ; S(x) = Π_{x_i ≤ x} (1 − d_i / n_i) ; **ĉ_g = plus petit x tel que S(x) ≤ 0,5**.
- Effectifs minimaux (fixés ici) : ≥ 30 séries et ≥ 10 événements dans le groupe. Sinon G3 est fusionné avec G2 ; sinon les trois groupes sont fusionnés. Médiane non atteinte (S reste > 0,5) après fusion : **pas de multiplicateur, φ_g = 1**, publié comme « capacité de classe non identifiée ».
- Multiplicateur : γ̄_g = médiane des γ_e des arêtes du secteur simulé du groupe g dont le nœud aval porte un plan ; **φ_g = ū × ĉ_g / (s₀ × γ̄_g)**, plafonné à 1. Appliqué à toute arête du secteur simulé qui n'est dans aucun E*(s). La capacité d'une approche reste proportionnelle à son vert (le partage du plan est conservé).
- Garde-fou : φ_g < 800 / 1 800 = 0,44 déclenche une alerte (bas de la fourchette « très urbain, approche < 50 km/h », Cerema, fiche A p.4 et rapport B p.35, lus : S7_sources_saturation_v1 § 2). **Par défaut la valeur estimée est gardée** (ADR-012 décision 1) ; écrêtage à 0,44 seulement si PM répond oui à Q2. Attendu : l'alerte se déclenchera, les cinq séries saturantes déjà publiées ont un s apparent de 200 à 621 (S5 § 3), soit 0,11 à 0,35.
- Publié : par groupe, n, événements, ĉ_g, IC 95 % (bootstrap sur les séries, 2 000 tirages, graine 20270102), médiane des seules saturantes (borne basse), γ̄_g, φ_g.
- Limites à écrire : la censure n'est pas indépendante de la capacité (les rues à forte capacité portent plus de trafic) ; biais de sens inconnu. L'estimateur est celui de la méthode du produit-limite, appliqué ici entre séries et non entre intervalles d'un même site (à sourcer).

### 3.4 A4, occupation simulée comparable à celle d'une boucle
- **Position** : boucle virtuelle à d du nœud aval de l'arc Ville, le long de la chaîne (définitions de S8_declaration_v2). Principale : milieu (L/2). Sensibilités : 20, 40, 80 m.
- **Régime de file** : Q(d) = part de l'heure où l'arrière de la file à l'arrêt dépasse d (S8).
- **Régime fluide** : occupation par véhicule τ, estimée sur les données.
  - Par série : F_s = heures de J avec k ≤ 10 % et q / voies ≥ 50 véh/h/voie (fixés ici) ; τ_s = Σ k / Σ (q / (3 600 × voies)) sur F_s (secondes) ; ≥ 200 heures, occupation non suspecte.
  - Par groupe : τ_g = médiane des τ_s de la population du § 3.3 (≥ 10 séries, sinon mêmes fusions).
  - Lecture : vitesse à la boucle v_b,g = l_eff / τ_g, avec l_eff = `vehicle.occupancy_eff_length_m` = 5,5 m (à sourcer). Garde-fou (alerte) : v_b,g entre 5 et 30 km/h (30 = limite ; 5 = ordre de grandeur, non sourcé).
- **Formule** (remplace le terme `5,5 / v_mouvement` de S8, resté sans valeur) : k_b = Q × l_eff / `jam_spacing_m` + (1 − Q) × (q_sim / voies / 3 600) × τ_g, plafonné à l_eff / `jam_spacing_m` (0,73).
- **Principal : τ_g** (3 valeurs, vérifiables sur stations tenues, non ajustées série par série). Sensibilité : τ_s. Témoin : occupation moyenne d'arête (définition du GO v2).
- Conséquence sur les réserves : AUD-R4 et PORTE1-R2 (occupation critique du modèle 0,33 à 30 km/h) se jugent désormais sur la boucle virtuelle ; test T3bis au § 9.

## 4. B. Remontée de file depuis l'aval : plafond des sorties

Sorties = arêtes de rôle `sortie` ou `entree_sortie` (38 : `bordure_magenta_v3_stats.json`). Capacité horaire de e (véh/h) : C_e = s₀ × voies_e × φ_e × γ_e / ū.

### 4.1 Sorties observées
- Sortie e observée par la série s (de calage, avec `k`, occupation non suspecte) si e est dans la chaîne de s ou dans sa descente de 3 arêtes (§ 3.2). Effectif lu ici : 2 arêtes de sortie portent une arête notée d'une série de calage ; la descente peut en ajouter. Conflit : règle du § 3.2 point 7.
- Régime saturé : k ≥ 30 % (seuil « saturé » de la Ville, CLAUDE.md ; fixé ici, indépendant de k_crit).
- p_{e,h} = part des jours de J avec k ≥ 30 % à l'heure h (≥ 20 jours utilisables, sinon règle de classe pour cette heure).
- q̃_{e,h} = médiane des débits des jours saturés à l'heure h si ≥ 5 ; sinon de la tranche (6-9, 10-15, 16-19 h) si ≥ 5 ; sinon de toutes les heures si ≥ 5 ; sinon p_{e,h} = 0.
- **plafond_{e,h} = (1 − p) × C_e + p × min(q̃, C_e)** : capacité attendue sur les jours, cohérente avec un jour moyen simulé.

### 4.2 Sorties sans capteur (règle de classe)
- Sur la population du § 3.3 (séries avec `k`) : π_{g,h} = moyenne des p_{s,h} ; ρ_g = médiane, sur les séries saturantes ayant ≥ 30 heures à k ≥ 30 %, de (médiane de q à k ≥ 30 %) / c_s ; ≥ 10 séries, sinon mêmes fusions.
- **plafond_{e,h} = C_e × (1 − π_{g,h} × (1 − ρ_g))**.
- Garde-fou (alerte, pas d'écrêtage) : réduction supérieure à 10 % (pertes par blocage aval observées sur site, 4 % seul et 10 % cumulé avec stationnement et bus : Cerema, fiche A p.2, rapport B p.32, lus ; non transférables selon S7_sources § 3). Aucune règle chiffrée de blocage entre carrefours n'existe dans les sources lues (S7_sources § 4).
- Effectif lu ici des sorties par classe : residential 15, living_street 8, primary 6, tertiary 5, secondary 3 (plus l'arête `entree_sortie`). La règle de classe porte donc la quasi-totalité des sorties : elle est un a priori, pas une mesure. Sensibilité déclarée : sans la règle (plafond = C_e).

### 4.3 Application
- Fichier `sorties_v3.parquet` : edge_id, hour, plafond en uvp/h (= ū × plafond), source (`observee` / `classe`), p, q̃, C_e, série.
- Le plafond observé porte sur tout le débit de l'arête ; `ExitCaps` ne s'applique qu'aux véhicules en fin d'itinéraire. Le moteur multiplie donc le plafond par λ_e = part des passages injectés sur e qui se terminent sur e (calculée par le moteur, fenêtre entière).
- **Circularité, traitée ainsi** : une série notée dont le débit saturé sert de plafond est « imposée » aux heures où p_{e,h} > 0. Ces séries-heures sont listées avant le run. Les critères du GO sont publiés avec et sans elles. Leur sortie du dénominateur est une décision de PM (Q3) ; sans réponse, le verdict reste sur les 27 séries et l'écart entre les deux calculs est écrit en première ligne.

## 5. C. Entrées sans capteur

### 5.1 Entrées et sorties du calcul
- Flux a priori P_{e,h} (réserve + départs à l'origine) des 38 entrées : `bordure_s1.csv` de `--border-only`, demande `provisional_couches_v2` (`c52027fd…`), affectation statique BPR 0,15 / 4 (ADR-010 p.25), inchangées (Q7). Contrôle : les fichiers a priori reproduisent les empreintes de S6_protocole_go_v2_v2 § 2 ; sinon arrêt.
- Incidence (nouvelle sortie du moteur, § 9 E6) : n(source, h_entrée, arête, h_passage) = tronçons a priori ; source = entrée, ou « interne » pour les trajets nés dans le secteur.
- Cibles : y_{s,h} = débit moyen sur J de la série s ∈ N27, h ∈ 7..19 (même définition que `calib_report.observed`). Jamais une station tenue, de bordure ou hors score.
- Valeur simulée d'une série = moyenne simple de ses arêtes notées (`calib_report.station_sim`) ; la même moyenne est appliquée à l'incidence.

### 5.2 Modèle
- Entrées observées O (6) : flux imposé C_{e,h} = min(M, Q_e) (ADR-010 p.20), terme connu f_{s,h}.
- Profil : r_h = Σ_{e∈O} C_{e,h} / Σ_{e∈O} P_{e,h} ; ρ_h = r_h / r̄, r̄ = rapport des sommes sur 6..19 h. ρ_h écrêté à [0,5 ; 2] (fixé ici ; écrêtages publiés). Source du profil : stations de bordure, qui ne sont pas notées.
- Entrées a priori A (32) et source interne I : **x_{e,h} = μ × ρ_h × δ_e × P_{e,h}**, plafonné à Q_e = s₀ × voies_e × φ_e / ū.
- Prévision linéaire : ŷ_{s,h} = f_{s,h} + μ × Σ_{e∈A∪I} δ_e × U_{s,e,h}, avec U_{s,e,h} = Σ_{h_entrée} ρ_{h_entrée} × n_s(e, h_entrée, h).
- Entrée **non identifiée** : Σ_{s,h} U_{s,e,h} < 5 % de Σ_h ρ_h P_{e,h} (fixé ici) ; δ_e = 1 imposé, liste publiée.

### 5.3 Estimateur
- Résidu en unités de GEH : e_{s,h} = (ŷ − y) / (5 × √max(y, 25)).
- Cellule **contrainte** : part des jours de J avec k ≥ 15 % à (s, h) ≥ 0,5 (séries sans `k` : jamais contraintes). Son résidu est unilatéral, min(0, e) : le débit observé y borne la demande par le bas. Mise en œuvre : variable d'écart ≥ 0 par cellule contrainte.
- **Étape C1 (niveau)** : μ̂ = argmin Σ e² avec δ = 1. Garde-fou (alerte) : μ̂ hors de [0,5 ; 2,5] (fixé ici ; l'a priori était à 0,64 de l'observé aux entrées, S3_deficit_v2 B4, soit un μ attendu vers 1,5).
- **Étape C2 (répartition, bornée)** : δ̂ = argmin Σ e(μ̂, δ)² + Σ_e ((δ_e − 1) / 0,30)², sous **0,70 ≤ δ_e ≤ 1,30** (doctrine : correction bornée à ±30 %). Lecture du poids : un écart à la borne coûte autant qu'une cellule à GEH 5. `scipy.optimize.lsq_linear` (déjà au lot, 1.18.1), méthode `bvls`, tolérance 1e-10.
- Une seule passe C1 puis C2. Pas d'alternance, pas de retour depuis la simulation.
- Sorties : `bordure_magenta_v4.parquet` (edge_id, hour, q_obs_vph, source ∈ {`observe`, `estime_C`}) pour les 38 entrées, heures 6 à 19 ; `origines_v3.parquet` (hour, facteur = μ̂ × ρ_h × δ̂_I).

### 5.4 Publié (écart à l'a priori, règle TAG M3.1, à sourcer)
- Par entrée : P, x, δ̂_e, borne active, part vue ; μ̂, r̄, ρ_h, δ̂_I ; régression de x sur P (pente, R²) ; total du secteur avant et après ; part des entrées identifiées à une borne.
- Validation croisée par série (information) : pour chaque série, C1 et C2 refaits sans ses cellules, puis sa prévision linéaire ; part de GEH < 5 en pointe, à côté de la valeur dans l'échantillon.
- **Si plus de la moitié des entrées identifiées sont à une borne** : écrit « structure a priori incompatible avec les comptages à ±30 % ». Les bornes ne sont pas élargies ; la variante [0,5 ; 2] reste une sensibilité.

### 5.5 Lecture de « jamais la structure OD »
C change le niveau (μ), le profil horaire (ρ_h) et les marges d'entrée (δ_e, ±30 %). Il ne change pas la distribution des itinéraires et des sorties sachant l'entrée : le moteur conserve la composition de la réserve (`border.rs`, `draw_routes`). La matrice entrée × sortie du secteur ne bouge que par ses marges de ligne. C'est la lecture retenue de la règle ; à confirmer par PM (Q4).

## 6. D. Couches de véhicules

| Classe (`classe` de la demande) | uvp | Source |
|---|---|---|
| car, taxi | 1,0 | définition de l'uvp |
| van | 1,0 | à sourcer (aucune valeur lue pour l'utilitaire léger) |
| hgv | 2,0 | Certu, guide Carrefours urbains, p.156, lu (S7_sources § 3) ; mesures 1,7 à 2,5 (Cerema C p.47-48) |
| bus | 2,0 | idem ; articulé 3 (sensibilité) |
| motorcycle | 0,5 | Cerema, fiche A p.1 et rapport B p.5, lus ; 0,3 selon Certu p.156 (sensibilité) ; choix à confirmer (Q8) |

- Moteur : un véhicule de classe c consomme uvp_c de crédit d'écoulement, de stock et de plafond de sortie. Sans section `[vehicle.pcu]` dans les paramètres : comportement actuel bit à bit.
- Comptage : `flow_veh` reste un nombre de véhicules, toutes classes (principal, convention de la demande v2 : un seul facteur sur VP et couches) ; une colonne par classe permet la sensibilité « 2RM non comptés ».
- **Les capacités observées sont en véhicules mélangés par heure.** Conversion par ū = uvp moyen des tronçons a priori du secteur, fenêtre 6-19 h, lu dans la sortie de `--border-only`, fixé avant C.
- Effet attendu faible, par construction : sur la demande v2 entière, ū = 0,96 avec 2RM à 0,5 et 0,93 à 0,3 (calculé ici à partir des effectifs par classe de S6_protocole_go_v2_v2 § 2). D ne change le résultat que là où la composition s'écarte de la moyenne.
- Limite : bus et taxis roulent en réalité dans les voies réservées retirées par A0 ; le moteur les laisse dans les voies générales. Non traité.

## 7. Contrôle de vraisemblance (avant le GO)

- Run : configuration candidate gelée, 10 graines, fenêtre du GO. Séries N24, pointe, jours de J.
- Observé : état de chaque (série, heure, jour) par `calib_report.etat` sur `k`. Simulé : boucle virtuelle principale, moyenne des graines, par (série, heure).
- Mesures (base heures-capteurs-jours, définitions de S7_capacite_v1 pour rester comparables) :
  - NF_obs, NF_sim (non fluide = k ≥ 15 %) ;
  - rappel R = part des heures-capteurs-jours observées non fluides dont la (série, heure) simulée est non fluide ; fausse alarme FA = même part parmi les observées fluides ; **J = R − FA** ;
  - mêmes mesures au seuil 30 % (saturé ou bloqué) : R30, FA30. Elles ne sont pas acquises par construction (§ 11), ce sont les plus informatives ;
  - matrice 4 × 4, kappa, référence « toujours fluide », détail par heure et par série ;
  - base « moyenne des jours » à côté.
- Publiés à côté : sans les séries-heures imposées par B ; sans les séries à occupation suspecte ; témoin moyenne d'arête ; positions 20, 40, 80 m ; τ_s.
- Santé du moteur (règle 2 de CLAUDE.md), sur le même run : **V3a** conservation (écart sortant/entrant médian des nœuds intérieurs < 1 %) ; **V3b** aucun passage forcé sur une arête notée en pointe ; **V3c** véhicules distincts coincés ≤ 1 % des injectés sur la fenêtre ; **V3d** deux exécutions, même empreinte.
- Repères déjà publiés (S7 § B) : base R = 7,5 %, FA = 4,1 %, NF simulé 4,2 % contre 23,8 % observé ; s = 800 : R = 9,2 %, FA = 17,8 %.
- **Statut proposé.** V3a à V3d : conditions d'arrêt (un moteur qui ne les tient pas ne produit pas de chiffre). R, FA, J, NF : **information**, plus un rôle de déclencheur d'amendement (§ 10.2) : J < 0,25 ou NF_sim / NF_obs hors de [0,5 ; 1,5]. Ces deux valeurs sont proposées, non sourcées, et jugées dans l'échantillon. En faire une porte est une décision de PM par ADR (Q5).

## 8. Constantes de méthode (toutes fixées avant calcul)

| Nom | Valeur | Origine |
|---|---|---|
| `BIN_K`, `Q_ENV`, `MIN_BIN`, `MIN_H`, `MIN_BINS`, `DESC_PTS` | 2 pts ; 0,95 ; 5 h ; 200 h ; 4 ; 5 pts | repris, `offre_calage.py` (DEC-log 28 déc.) |
| `N_CONG_MIN`, `J_CONG_MIN` | 30 h ; 10 jours | fixé ici |
| `NUIT_H`, `K_NUIT`, `NF_NUIT_MAX` | 1-4 h ; 15 % ; 5 % | fixé ici (chiffres S7 connus) |
| `BOOT_JOURS`, `BOOT_SERIES`, `SEED` | 500 ; 2 000 ; 20270102 | fixé ici |
| `V_MAX_POP` | 30 km/h | fixé ici |
| `KM_N_MIN`, `KM_EV_MIN` | 30 ; 10 | fixé ici |
| `K_LIBRE`, `Q_LIBRE_MIN`, `TAU_N_MIN` | 10 % ; 50 véh/h/voie ; 10 séries | fixé ici |
| `K_B`, `B_JOURS_MIN`, `B_N_MIN`, tranches | 30 % ; 20 ; 5 ; 6-9, 10-15, 16-19 h | seuil Ville ; fixé ici |
| `C_HEURES`, `C_Y_MIN`, `C_GEH0` | 7..19 ; 25 véh/h ; 5 | fixé ici ; seuil GEH de CLAUDE.md |
| `C_CONTRAINT` | k ≥ 15 % sur ≥ 50 % des jours | seuil Ville ; fixé ici |
| `C_DELTA`, `C_SIGMA`, `C_VIS_MIN`, `C_RHO` | [0,70 ; 1,30] ; 0,30 ; 5 % ; [0,5 ; 2] | doctrine ±30 % ; fixé ici |
| `V_J_MIN`, `V_NF` | 0,25 ; [0,5 ; 1,5] | proposé, non sourcé |
| `T_TOL` | [0,80 ; 1,25] | fixé ici, non sourcé (§ 10.4) |
| `N_PASSES_MAX` | 3 | fixé ici |

## 9. Changements nécessaires et tests de vérité

Chaque option est absente par défaut ; sans elle, le run S2_go rejoué redonne `05b577f2…` et les 10 fichiers de bordure à l'identique (contrôle d'ADR-010 p.41), à 1 fil et à 20 fils. `docs/PERF.md` mis à jour après chaque changement.

| # | Moteur (sim-engineer) | Test de vérité |
|---|---|---|
| E1 | `--sim-overrides` (edge_id, lanes, capacity_factor) : appliqué au sous-réseau simulé et à la borne Q de la bordure, pas à l'affectation statique | Arc à feux saturé : débit horaire = s₀ × voies × φ × γ à ±1 véhicule par cycle ; φ = 1 et voies inchangées : empreinte identique ; Webster et conservation inchangés |
| E2 | `--exit-caps` (edge_id, hour, plafond uvp/h) en mode `--border-flows`, par `Sim::with_exit_caps`, avec λ_e | Corridor : sorties de l'heure = min(capacité, λ × plafond) à ±1 ; plafond < arrivée : l'arête amont se remplit à t = stock / (arrivée − plafond) à ±1 pas, puis son débit tombe au plafond |
| E3 | `--virtual-loops` (S8) : par (série, d, heure, graine), Q(d), débit au passage, file moyenne et maximale | File imposée : Q connu ; écoulement libre : Q = 0 ; empreinte de `edges_hourly` identique avec et sans l'option |
| E3b | T3bis : arc à feux à 30 km/h, boucle au milieu | Occupation à la capacité = c / voies / 3 600 × τ quand la file n'atteint pas le milieu ; passe à l_eff / 7,5 quand elle l'atteint |
| E4 | Lecture de `classe`, section `[vehicle.pcu]` | Tous uvp = 1 : empreinte identique ; flux 100 % à uvp 2 : débit saturé divisé par 2 ; mélange moitié 1, moitié 2 : capacité / 1,5 ; stock d'une file de bus = stock / 2 ; conservation par classe |
| E5 | `--origin-scale` (hour, facteur) : tronçons nés dans le secteur, composition conservée ; N des entrées = arrondi(cible) − départs à l'origine mis à l'échelle | Facteur 1 : identique ; facteur f : arrondi(f × n) par heure ; déterministe par graine |
| E6 | `--border-only` écrit `incidence.parquet` et ū | Corridor : incidence = réserve sur chaque arête du parcours ; somme par entrée = réserve ; aucune simulation lancée |

| # | Pipeline | Agent | Test |
|---|---|---|---|
| P1 | `voies_generales.py` (A0, Paris entier) | data-engineer | cas de S7 (`busway:left=lane`, sens unique, `:backward`) ; 10 ways relus par le validator |
| P2 | `offre_v3.py` (A1 à A4) | calibration-scientist | nuage synthétique à capacité et k_crit connus ; série censurée ; signature nocturne ; Kaplan-Meier contre un exemple calculé à la main ; fusions de groupes ; étanchéité |
| P3 | `sorties_v3.py` (B) | calibration-scientist | p, q̃ et replis sur données synthétiques ; plafond ≤ C_e ; étanchéité |
| P4 | `entrees_v3.py` (C) | calibration-scientist | réseau synthétique : flux connus retrouvés sans bruit ; borne active ; cellule contrainte ; entrée non identifiée ; validation croisée ; étanchéité |
| P5 | `calib_report` : épingles v3 dans `go_motifs_sensibilite`, section « Vraisemblance v3 », lecture des boucles | calibration-scientist | un run v2 garde son classement actuel (tests `test_go_secteur` verts) ; un run sans une épingle v3 est classé SENSIBILITÉ |
| P6 | `offre_tenues.py` (§ 10.4), à verrou | calibration-scientist écrit, validator exécute | refuse de tourner si sa sortie existe ; refuse hors commit de gel |
| P7 | `params_json` : export de `[vehicle.pcu]` | calibration-scientist | aller-retour TOML → JSON |

## 10. Ordre, itérations, gel, vérification

### 10.1 Ordre
1. Protocole signé par le validator, commité (SHA_P). PM répond aux questions du § 15 ; ses réponses sont un ajout daté au protocole, avant tout calcul.
2. E1 à E6, P1 à P7 : codés, testés, commités. Aucun estimateur sur données réelles avant le point 3.
3. A0, A1, A2, A3, A4 sur J. Rapport `S11_offre_v3_v1.md`. Le validator recalcule 5 séries à la main.
4. B. Rapport dans le même fichier.
5. `--border-only` : P, incidence, ū ; contrôle des empreintes a priori du GO v2.
6. C. Rapport `S12_entrees_v3_v1.md`.
7. PM recopie les constantes proposées (§ 12.3) dans `data/params.toml`.
8. Gel candidat : ajout daté au protocole avec les SHA-256 complets.
9. Passes (§ 10.2).
10. Gel final (§ 10.3), puis vérification sur stations tenues (§ 10.4), puis run GO et `calib_report --go-secteur`, une seule fois.

### 10.2 Itérations permises et règle d'arrêt
- A, B, C sont des estimateurs fermés : aucune boucle de réglage entre la simulation et eux.
- **Trois configurations au plus** sont confrontées aux observations (contrôle de vraisemblance, jours de calage). Passe 1 = configuration principale de ce document.
- Une passe suivante n'est permise que si la précédente échoue V3a à V3d, ou si un déclencheur du § 7 est atteint. Elle change **un seul** levier de la liste fermée :
  - L1 : correction d'un défaut de code prouvé par un test de vérité qui échoue (la méthode ne change pas) ;
  - L2 : `--no-block-box` (option existante), si V3b ou V3c échoue ;
  - L3 : capacités à la borne haute de leur IC bootstrap (séries et groupes), si FA > R ;
  - L4 : sorties sans capteur sans règle de classe, si FA30 > R30 sur les séries proches des sorties ;
  - L5 : bornes de C à [0,5 ; 2], seulement avec l'accord écrit de PM (doctrine).
- Chaque passe : cause écrite, ajout daté au protocole signé par le validator AVANT le run, fiche dans `docs/EXPERIENCES.md`. Toutes les passes sont publiées.
- Arrêt : première passe sans déclencheur, ou troisième passe, ou ven. 15 janv. 18 h. **Configuration du GO = parmi les passes qui tiennent V3a à V3d, celle au J le plus haut ; à égalité, la première.** Aucune ne tient : pas de run GO v3 ; le rapport le dit et renvoie au GO v2 gelé ; PM tranche.
- `calib_report --go-secteur` (somme horaire, GEH) n'est lancé sur aucune passe. Il ne l'est qu'une fois, sur la configuration retenue.
- Ce choix parmi trois configurations est un calage dans l'échantillon (un degré de liberté discret) : à écrire tel quel.
- Sensibilités (§ 13) : lancées après le gel final, sans verdict ; aucune n'est promue.

### 10.3 Gelé avant le run de GO (SHA-256 complets, ajout « Gel v3 »)
Commit du code ; binaire `engine/target/release/cli` ; `data/params.toml` et `params.json` ; `network_paris_v12c_v3` (`d09e7638…`) ; `voies_generales_v1.parquet` ; `offre_v3_series.parquet`, `offre_v3_classes.json`, `offre_v3_aretes.parquet` ; `sorties_v3.parquet` ; `bordure_magenta_v4.parquet` ; `origines_v3.parquet` ; `boucles_v3.parquet` ; demande `provisional_couches_v2` (`c52027fd…`) ; plans `feux_secteur_refA_v3` (`8c968984…`) ; `secteur_magenta_simule_v1`, `secteur_magenta_score_v1`, `sensor_edges_v4`, `doublons_k3_paires_v4` ; `data/splits.json` (`0f93cc6a…c8b4`) ; fichiers a priori de bordure et flux d'équilibre (empreintes de S6 § 2) ; liste des séries-heures imposées par B ; numéro de la passe retenue. `calib_report` épingle ces empreintes ; tout run qui en diffère est classé SENSIBILITÉ.

### 10.4 Vérification sur les stations tenues à l'écart
- **Quand** : après le commit de gel final, avant le run GO. **Une fois** : `offre_tenues.py` écrit `results/calibration/v3_tenues_offre.json` et refuse de tourner si le fichier existe. Exécutée par le validator ; inscrite dans `docs/EXPERIENCES.md`.
- **Lu** : stations de T_offre (§ 1), **jours de calage seulement**, colonnes `q`, `k`, `usable`. Aucune sortie de simulation. Aucun jour de validation ni de réserve. Pas la station tenue du secteur.
- **Calculé** : A1 sur chaque série tenue ; ĉ_g^T et τ_g^T avec les règles des § 3.3 et 3.4, mêmes groupes, mêmes fusions.
- **Test** : pour chaque groupe identifié au calage et évaluable chez les tenues, ĉ_g^T / ĉ_g ∈ [0,80 ; 1,25]. Groupe non évaluable : test regroupé sur la médiane de Kaplan-Meier de x_s / ĉ_g(s). Rien d'évaluable : « non évaluable », qui n'est pas un succès. τ_g^T / τ_g et les IC bootstrap sont publiés pour information.
- **Si le test échoue** : rien n'est réestimé ; aucune donnée tenue n'entre dans le calage ; aucune passe supplémentaire. Le run GO a lieu sur la configuration gelée. Le rapport porte en première ligne « offre de classe non vérifiée hors échantillon ». Une réserve bloquante est inscrite pour la tâche 4.1 (l'optimiseur agit sur des approches dont la capacité vient de la règle de classe). La suite est une décision de PM par ADR (Q6).
- Ce que cette vérification ne couvre pas : les capacités par série (propres à chaque série), B, C, les états simulés. Leur preuve hors échantillon reste l'étape 7 (21 jours de validation, transfert Concorde-Opéra).

## 11. Circularités et degrés de liberté

| Circularité | Effet | Traitement |
|---|---|---|
| C ajuste les entrées sur les comptages des 27 séries, qui portent aussi la somme horaire et le GEH du GO | Les deux critères deviennent une qualité d'ajustement dans l'échantillon | Dit en tête du rapport GO ; ≤ 34 inconnues bornées contre 351 cellules ; profil tiré des stations de bordure, non notées ; validation croisée par série publiée à côté ; preuve à l'étape 7 |
| B plafonne une sortie avec le débit d'une série notée | Débit simulé ≤ observé aux heures saturées, par construction | Séries-heures imposées listées avant le run, critères publiés avec et sans (Q3) |
| A donne à chaque série notée sa propre capacité | Le débit simulé ne dépasse plus le maximum observé de la série ; le GEH ne peut plus être manqué par excès au-delà | Dit ; ne garantit rien sur le niveau moyen |
| A (capacité et τ) contre le contrôle des états | Dans le régime fluide, k simulé = τ × débit : la frontière fluide / pré-saturé est bien placée dès que le débit l'est | τ par groupe et non par série ; R30 et FA30 publiés à part : un état saturé exige que la file atteigne la boucle, ce que rien n'impose |
| Plans de référence tirés des débits de calage (S2_offre_v1, « Circularité ») | γ_e dépend faiblement des débits observés | Inchangé, déjà déclaré |
| Choix d'une passe parmi 3 sur J | Sélection dans l'échantillon | Liste fermée, tout publié, 1 degré de liberté discret |

| Bloc | Inconnues ajustées | Observations |
|---|---|---|
| A, par série | 1 (c_s), plus k_crit et τ_s pour diagnostic | ≥ 200 heures, environ 1 400 nominales (62 jours × 24 h) |
| A, groupes | 3 ĉ_g, 3 τ_g | séries estimables à 30 km/h : 132, 129, 41 (effectifs lus ici) |
| B, observées | 0 (report) | ≤ 62 jours par (sortie, heure) |
| B, classe | 42 π_{g,h}, 3 ρ_g | même population que A |
| C | μ, ≤ 32 δ_e, δ_I ; ρ_h reporté | 27 × 13 = 351 cellules de jour moyen |
| D | 0 | sans objet |
| Vraisemblance | 0 (1 choix parmi 3) | 24 × 5 = 120 cellules ; 6 147 heures-capteurs-jours (S5 § 1) |
| GO | 0 | 27 × 5 cellules pour la somme ; 27 × 5 × 62 nominales pour le GEH |

## 12. Garde-fous, sources, constantes à proposer

### 12.1 Garde-fous
| Grandeur | Garde-fou | Effet | Source |
|---|---|---|---|
| φ_g | ≥ 0,44 | alerte (écrêtage si Q2 = oui) | Cerema A p.4, B p.35, lus (S7_sources § 2) |
| φ_e | ≤ 1 / γ_e | écrêtage | 1 800 uvpd/h, Certu p.158, lu (S7_sources § 1) |
| k_crit médian par groupe | 10 à 25 % | alerte | 12 à 15 % : à sourcer ; 15 à 21 % : S2_offre_v1 |
| v_b,g | 5 à 30 km/h | alerte | limite réglementaire ; bas non sourcé |
| réduction de classe de B | ≤ 10 % | alerte | Cerema A p.2, B p.32, lus (S7_sources § 3) |
| μ̂ | 0,5 à 2,5 | alerte | fixé ici |
| δ_e | 0,70 à 1,30 | borne | doctrine du calage, à sourcer |
| uvp | tableau du § 6 | valeur | Certu p.156 ; Cerema A p.1, B p.5, C p.47-48, lus |

### 12.2 À sourcer (vérification bibliographique, literature-researcher)
1. Natterer, Loder et Bogenberger (2024), arXiv 2408.09836 : longueur effective 5,5 m, densité critique 21 à 26 véh/km/voie, soit 12 à 14 % (marqué « SOURCE A VERIFIER » dans `params.toml`).
2. TAG unité M3.1 : contrôles des changements apportés par l'estimation de matrice (pente, R², totaux par secteur), page et tableau.
3. Méthode du produit-limite appliquée à la capacité avec observations censurées (Brilon, Geistefeldt et Regler, 2005, de mémoire, non relu) ; Kaplan et Meier (1958).
4. Biais d'agrégation temporelle du diagramme fondamental et facteur de pointe horaire (HCM ; Cassidy, 1998, de mémoire, non relu).
5. Équivalent uvp de l'utilitaire léger.
6. Origine de la borne ±30 % de la correction de demande.
7. Seuils des états de la Ville (15, 30, 50 %) : document de la Ville (vérifiés seulement par recoupement avec `etat_trafic`, S5 l. 23).
8. `jam_spacing_m` = 7,5 m : source inscrite dans `params.toml`, non relue ici.

### 12.3 À proposer dans `docs/params_proposal.toml` (PM recopie)
- `[vehicle.pcu]` : car, taxi, van = 1,0 ; hgv, bus = 2,0 ; motorcycle = 0,5.
- `[offre_v3]` : φ_g et ĉ_g par groupe, τ_g, avec IC, effectifs, empreinte de `offre_v3_classes.json` et commit de la méthode comme source (« calé sur données », ADR-012 décision 1).
- `[sorties_v3]` : ρ_g ; renvoi au fichier pour π_{g,h}.
- `[entrees_v3]` : bornes de δ, poids, μ̂ et r̄ obtenus.
- `supply.saturation_flow_vphgpl` : inchangé à 1 800.
- Les valeurs par arête et par série restent dans les fichiers Parquet gelés, pas dans `params.toml`.

## 13. Sensibilités déclarées (après le gel final, sans verdict)
Position 20, 40, 80 m et τ_s (même run, post-traitement) ; capacité ±10 % ; demande ±10 % ; B sans règle de classe ; C à [0,5 ; 2] ; 2RM à 0,3 uvp ; 2RM non comptés (post-traitement) ; sans A0 ; profil sans l'entrée 21615 (S3-3) ; φ_g écrêté à 0,44 ; sans D. Soit 11 runs au plus.

## 14. Calendrier, heures-cœur, risques

Base de coût : un run complet avec affectation statique = 5 min 56 s à 20 fils, soit 2,0 h-cœur au plus ; simulation du secteur seule = 23 s (S5_affectation_v1 l. 23).

| Dates | sim-engineer | data-engineer | calibration-scientist | validator |
|---|---|---|---|---|
| 31 déc. - 2 janv. | lit § 9, chiffre E1-E6 | lit P1 | corrige S10 après relecture | relit S10 ; lève ou requalifie AUD-R4 et S7-R pour ouvrir 2.6 |
| 2 - 7 janv. | E1, E2, E6, puis E3, E5, E4 ; rejeu des empreintes (4 h-cœur) | P1 (< 0,5 h-cœur) | P2 à P7 sur données synthétiques | tests de vérité au fil de l'eau ; 10 ways de A0 |
| 8 janv. | appui | appui | A0 à A4, B (< 1 h-cœur) | recalcul de 5 séries |
| 9 janv. | `--border-only` (2 h-cœur) | | C, ū ; propositions de constantes | étanchéité A, B, C |
| 10 janv. | | | gel candidat ; passe 1 (2 h-cœur) | signe le gel candidat |
| 11 - 14 janv. | L1, L2 si besoin | | passes 2 et 3 (4 h-cœur) | signe chaque ajout avant le run |
| 15 janv. | | | gel final | vérification sur stations tenues (< 0,5 h-cœur) |
| 16 janv. | | | run GO, `calib_report`, rapport (2 h-cœur) ; sensibilités (22 h-cœur) | |
| 17 - 18 janv. | | | corrections de rédaction | contre-vérification du rapport GO (2 h-cœur) |
| 19 janv. | | | | GO / NO-GO par PM |

Total : 40 h-cœur au plus (borne haute : mur × 20 fils). Aucun run ne dépasse 15 min de mur ; une fiche `EXPERIENCES.md` par passe est exigée quand même (§ 10.2).

Risques :
1. **Six options moteur en cinq jours.** Ordre de coupe proposé au manager si E1, E2, E6 ne sont pas verts le 6 janv. : D (E4, effet attendu faible), puis E5 (origines internes laissées à l'a priori, δ_I retiré), puis la règle de classe de B. Couper D contredit ADR-012 : accord de PM requis.
2. **Blocage du secteur** une fois les capacités divisées par 3 à 9 et la demande relevée (S7 : 888 coincés à s = 800). Leviers L2 et L3 seulement.
3. **Kaplan-Meier non identifié** pour un groupe : φ_g = 1, les arêtes sans capteur gardent la capacité actuelle.
4. **C aux bornes** : le déficit de demande ne se referme pas à ±30 % si la répartition a priori est fausse (S3 : 86,6 % d'échanges avec une porte contre 73 % publiés).
5. **Position des boucles** : si les boucles sont près des lignes d'arrêt, le milieu de la rue ne reproduira pas les états, quelle que soit l'offre.
6. **Deux séries notées deviennent imposées** (sorties) : dénominateur du GO en question (Q3).
7. **Réserves bloquantes ouvertes qui touchent ce protocole** : AUD-R4 (avant 2.6), GO-V-B4 (le test juge-t-il le moteur ou la demande : C déplace la question), AUD-B2.
8. **Population synthétique absente** : l'a priori reste la demande provisoire à couches ; C la corrige en niveau, pas en structure.
9. **Non traité par ce protocole** : vitesses libres, routage itératif dans le secteur (2.7), capacité des carrefours à priorité, bus et taxis en voie réservée, variabilité d'un jour à l'autre.

## 15. Questions à PM (liste fermée, oui / non)

| # | Question | Recommandation | Sans réponse |
|---|---|---|---|
| Q1 | Appliquer la règle de voies a_bas de S7 (voies générales, étiquettes OSM) à l'estimation et au réseau simulé ? | oui | non (voies inchangées) |
| Q2 | Écrêter le multiplicateur de classe à 0,44 (bas de la fourchette Cerema) quand l'estimation est en dessous ? | non | non |
| Q3 | Retirer du dénominateur des critères du GO les séries-heures notées dont le débit observé sert de plafond de sortie ? | oui (même logique que la bordure, ADR-008 § 1) | non ; les deux calculs publiés |
| Q4 | Accepter C tel qu'écrit (niveau libre, profil des entrées observées, marges d'entrée à ±30 %) comme conforme à « totaux et profils, jamais la structure OD » ? | oui | bloque C |
| Q5 | Faire du contrôle de vraisemblance une porte avec seuils (J ≥ 0,25 et NF_sim / NF_obs dans [0,5 ; 1,5]) ? | non (information et déclencheur) | non |
| Q6 | Autoriser la lecture unique de q et k des stations tenues hors secteur, sur les jours de calage, pour vérifier A, et prononcer le GO même si elle échoue (avec réserve bloquante pour 4.1) ? | oui | bloque le § 10.4 ; le GO porte « non vérifié » |
| Q7 | Garder les itinéraires a priori du GO v2 (affectation statique inchangée), l'offre calée ne s'appliquant qu'à la simulation du secteur ? | oui | oui |
| Q8 | Deux-roues motorisés à 0,5 uvp en principal (Cerema 2016), 0,3 en sensibilité (Certu 2010) ? | oui | oui |
| Q9 | Permettre jusqu'à 3 configurations de la liste fermée du § 10.2, la mieux classée sur J étant celle du GO ? | oui | 1 seule passe |

## 16. À contre-vérifier par le validator avant signature
1. Aucun hyperparamètre du § 8 n'a été choisi sur un résultat nouveau ; les deux cas fixés en connaissant un chiffre publié (signature nocturne, μ attendu) sont déclarés.
2. Les effectifs « lus ici » (groupes de classe, sorties par classe, 2 sorties portant une série de calage, 38 entrées et 38 sorties) ; l'écart entre 28 séries de calage ayant une arête dans le secteur noté (compté ici) et les 27 de `go_series`.
3. ū = 0,96 et 0,93 à partir des effectifs de S6 § 2.
4. La règle des arêtes de contrôle (§ 3.2) contre S5_offre_audit_v1 § 2, et le choix φ_e ≤ 1 / γ_e.
5. Le choix du rapport à γ̄_g du secteur (§ 3.3) plutôt qu'au γ de chaque série hors secteur (plans reconstruits).
6. La formule du plafond attendu (§ 4.1) et la correction λ_e, contre `sim.rs` l. 845-859 (`ExitCaps` ne plafonne que les fins d'itinéraire).
7. C : le poids du § 5.3, le résidu unilatéral, l'absence d'alternance ; que `border.rs` conserve bien la composition de la réserve pour une cible quelconque.
8. La tolérance [0,80 ; 1,25] et les déclencheurs (0,25 ; [0,5 ; 1,5]) : non sourcés.
9. Que le § 10.4 ne consomme ni jour de validation, ni jour de réserve, ni la station tenue du secteur.
10. Non vérifié ici : l'existence d'un début de `--virtual-loops` sur la branche `nuit-29dec` (cherché sur `main` seulement) ; le contenu de `results/sim/GO_v2*` (interdit) ; les pages des sources du § 12.2.
