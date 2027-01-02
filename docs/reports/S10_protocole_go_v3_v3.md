# S10 : protocole v3 du GO final (19 janv. 2027), MÉTHODE (v3)

1er janv. 2027, calibration-scientist. Remplace la v2 (`S10_protocole_go_v3_v2.md`, commit 2249d9b, conservée) et la v1 (commit 9c205cb, conservée). La v2 a été refusée par `S10_validation_v2.md` (4 bloquants N1 à N4) ; PM a tranché par **ADR-013, daté du 1er janv. 2027, « avant tout calcul du protocole v3 sur données »**. Intègre aussi `V3_moteur_validation_v1.md`, `E1_webster_capacite_reduite_v2.md`, `S10_sources_v1.md` et les choix des ingénieurs inscrits au DEC-log le 1er janv. Commande : ADR-012. **Conception seule.** Aucun estimateur calculé, aucun run lancé, aucun code modifié, rien de commité. Non lus : `results/sim/GO_v2*`, `docs/reports/GO_provisoire_v2*`, toute station ou tout jour tenus à l'écart. Lus pour cette version, en plus de la v2 : des schémas (colonnes de `network_paris_v12c_v3`, de `bdtopo_appariement_v12c`), les en-têtes de `loops.rs`, `exit_caps.rs`, `network.rs`, `border.rs`, les options de `main.rs`. Aucun effectif nouveau n'a été compté : ceux du § 3.3 sont ceux de la v2, recomptés à l'identique par le validator. Les seuils du GO ne changent pas (PROGRAMME l. 47, ADR-009, ADR-010 p.14, 16, 24). Document complet et autonome.

Convention : « fixé ici » = choix de méthode de ce document, non sourcé, fait sans lecture de résultat nouveau. « repris » = constante déjà commitée. Toute « alerte » est **publiée et sans effet** sur le calcul, sauf mention contraire. Il n'y a plus de branche « sans décision » : chaque décision de PM est dans ADR-013 (§ 15).

## N1 à N4 et ADR-013 : correction et paragraphe

| Point | Correction apportée | § |
|---|---|---|
| **N1**, décision possible après la lecture des chiffres | Toutes les décisions sont dans ADR-013 (1er janv. 2027), antérieur à toute étape sur données (la première, § 10.1 pt 3, est prévue le 5 janv.). Tableau « décision, date, première étape touchée » au § 15. La phrase du § 3.3 de la v2 (« si PM décide l'écrêtage avant le gel candidat… ») est supprimée. Après son échéance, un ADR ne peut ouvrir qu'une sensibilité (ADR-013, Conséquences) | 3.3, 10.1, 15 |
| **N2**, « ū = 1 si D est coupé » contre « φ calculés une seule fois » | Les φ sont calculés une fois, avec ū. Si D est coupé (ADR-013 p.3), **une seule conversion déclarée** au gel candidat : chaque `capacity_factor` et chaque `plafond_uvp_h` sont divisés par ū ; rien n'est réestimé ; les capacités en véh/h sont identiques dans les deux cas. Contrôle de ū au gel candidat : ū recalculé à partir des uvp gelées = ū utilisé dans A, sinon arrêt | 3.2 pt 4 et 8, 6, 10.1 pt 8, 10.3 |
| **N3**, recopie des constantes contre le gel | Une seule recopie (§ 10.1 pt 7), avant le gel candidat. Les étiquettes issues de la vérification sur stations tenues ne vont que dans `docs/params_proposal.toml` et dans l'en-tête du rapport GO. Le fichier de paramètres verrouillé n'est plus modifié après cette recopie | 10.1 pt 7, 10.3, 10.4, 12.3 |
| **N4**, stations de bordure dans A3 et A2 | Principal : A2 et A3 (Kaplan-Meier, τ_g, ρ_g, π_{g,h}) sur les **séries de calage seules**, à la lettre d'ADR-012. « Avec bordure » = sensibilité. Conséquence écrite : les arêtes d'entrée observées reçoivent la règle de classe ; G3 compte 29 séries estimables | 1, 3.2, 3.3, 5.2, 13 |
| ADR-013 p.1 (D3) | φ ≤ 1 ; pas de plancher ; sous 0,44 : valeur gardée, alerte, variante à 0,44 publiée (sensibilité obligatoire) | 3.2 pt 6, 3.3, 12.1, 13 |
| ADR-013 p.2 (D4a) | A0 est principal : voies réservées retirées d'après OSM avant le calage ; « sans A0 » = sensibilité | 3.0, 13 |
| ADR-013 p.3 (D6) | E4 coupé s'il n'est pas vert le 10 janv. au soir ; règle de conversion de N2 | 6, 9, 10.1, 14 |
| ADR-013 p.4 (D7) | 2RM à 0,5 uvp (Cerema 2016) ; 0,3 (Certu 2010) en variante | 6, 13 |
| ADR-013 p.5 (D4b) | Au plus 2 passes correctives (3 passes en tout), seulement si le moteur se bloque (V3b, V3c) ou perd des véhicules (V3a) ; aucun choix sur le résultat | 10.2 |
| ADR-013 p.6 (D1) | C avec niveau libre μ, profil ρ_h et échelle δ_I est principal. Garde-fou : rapport flux estimé / a priori publié par entrée ; rapport > 2 ou < 0,5 signalé ; **règle du contrôle de vraisemblance (largeur, classe) écrite ici, avant calcul** | 5.2 à 5.6 |
| ADR-013 p.7 (D2) | Lecture unique des stations tenues, exécutée. Condition écrite avant la lecture : aucune constante ni méthode ne change après ; le résultat est seulement rapporté | 10.4 |
| ADR-013 p.8 (D5) | Seule décision restante ; avant l'étape 7 ; sans effet sur le GO v3 | 10.5, 15 |
| ADR-013 p.9 (MOTEUR-R1) | **Préalable à tout run v3** : correctif appliqué, test de référence vert et commité, nouvelle empreinte de S2_go consignée à côté de l'ancienne | 9.0, 10.1 pt 2 |
| Moteur, état réel | § 9 réécrit sur ce qui est codé (E6 1be6b2a, E1 614dbd3, E3 8a425bf, E3b 9399296, E2 da0e209) ; cible du test d'E1 remplacée ; tolérance d'E2 en véhicules ; réserves R-E3-1 à R-E3-4 | 3.4, 4.3, 9 |
| Réserves de S10_validation_v2 | Repère Natterer écrit « non comparable directement » ; commentaire sur μ̂ de C1 ; levée d'AUD-R4 « par construction » ; transfert de μ̂ étiqueté hypothèse | 3.3, 5.3, 10.1 pt 8, 10.5, 12.1 |

Aucun point n'est contesté. Un écart est déclaré : N1 demandait D5 « avant le run GO » ; ADR-013 p.8 la place « avant l'étape 7 ». Rien dans le GO v3 ne dépend de D5 ; la proposition du § 10.5 est écrite et datée ici, avant tout calcul, et toute modification ultérieure devra être déclarée comme faite après lecture des résultats de Magenta.

Précisions ajoutées parce que les corrections les rendaient nécessaires (liste complète à relire, § 16 pt 6) : date de coupe d'E5 avancée avant C ; signalement du garde-fou étendu au rapport horaire ; passe corrective refusée si seul le déterminisme échoue ; la version de C « marges seules » de la v2 devient une sensibilité de calcul, sans run ; heure 20 ajoutée au fichier des plafonds de sortie.

## 0. Résumé de la chaîne v3

| Bloc | Grandeur observée | Paramètre du moteur réglé | Degrés de liberté |
|---|---|---|---|
| A0 | étiquettes OSM de voies réservées (règle a_bas de S7) | `lanes` du réseau simulé (voies générales) | 0 (règle) |
| A | maximum de l'enveloppe débit-occupation horaire, par série de calage | `capacity_factor` de l'arête de contrôle (ni s, ni le plan de feux) | une donnée par série de calage du secteur (28 au plus) |
| A | médiane de Kaplan-Meier de la capacité par voie, par groupe de classe | `capacity_factor` des autres arêtes du secteur | 3 (2 si G3 fusionne) |
| A | pente de la branche fluide (occupation par véhicule) | équation de mesure de la boucle virtuelle (aucun effet sur la dynamique) | 3 (2 si fusion) |
| B | débit en régime saturé à la sortie observée | plafond des sorties (`--exit-caps`) | 0 ajusté (report direct) + règle de classe |
| C | comptages intérieurs des séries de calage | flux des 32 entrées a priori, échelle des origines internes | 1 + ≤ 33, bornés |
| D | classe du trajet | équivalent voiture (uvp) | 0 ajusté |

Ordre imposé : préalable moteur (MOTEUR-R1) → flux a priori, incidence et ū (`--border-only`) → A0 → A → B → C → recopie unique des constantes → gel candidat → passes (≤ 3, santé du moteur seulement) → gel final → vérification sur stations tenues (une fois) → run GO et `calib_report` (une fois).

## 1. Données et périmètres (tout passe par `splits_guard`)

| Ensemble | Définition | Lecteur | Effectif |
|---|---|---|---|
| J | jours de calage | `splits_guard.calage_scope()[0]` | 62 (compté en v2) |
| E_offre | **stations de calage seules**, hors jumelles des tenues (ADR-010 p.15) ; une série par groupe K3 (représentant, ADR-002) ; arcs `usable` de `sensor_edges_v4`, paires `doublons_k3_paires_v4` | `feux_reference.stations_admises`, `arcs_observes`, filtre « calage » | **489 séries, 364 estimables** (compté en v2, retrouvé par le validator) |
| E_bordure | stations de bordure (visibles, non notées) | idem, filtre « bordure » | 7 séries, 4 estimables ; **sensibilité « avec bordure » seulement** pour A2 et A3 |
| E_offre ∩ secteur | séries de E_offre ayant une arête dans le secteur noté | idem | 28 (les 5 séries de bordure du secteur sont hors de E_offre) ; 25 estimables sur les 33 séries calage + bordure, partage non compté ici |
| N27 | séries notées du secteur | `calib_report.go_series` | 27 (ADR-010 p.16 ; la 28e série de calage est 6743, sans donnée) |
| N24 | N27 réduites aux séries qui publient `k` > 0 en pointe | S6_protocole_go_v2_v2 § 1bis ; liste recalculée et publiée | 24 attendues (sans 550, 1554, 6207 ; S5 l. 11) |
| T_offre | stations tenues notées (`score_scope()["tenues"]`), moins toute station ayant une arête dans le secteur simulé, moins les **13 tenues liées à une station visible** (≤ 200 m, K3, arête inverse : ADR008_splits_v3 l. 56), dédupliquées K3 (ADR-009 p.6) | lecteur à verrou (§ 10.4) | non lu |

- Les stations de bordure gardent leurs deux usages déjà décidés, qui ne sont pas un calage de l'offre : flux imposés aux 6 entrées observées (ADR-010 p.20) et profil ρ_h de C (ADR-013 p.6).
- Les 13 tenues liées sont obtenues par la règle du vérificateur `tools/verif_splits_adr008.py` ; le lecteur s'arrête si leur nombre n'est pas 13.
- Colonnes lues de `counts.parquet` : `iu_ac`, `t_start_local`, `q`, `k`, `usable`. Lignes `usable` seules. `k` en % divisé par 100. Définition de `k` : « temps de présence de véhicules sur la boucle en pourcentage d'un intervalle de temps fixe (une heure pour les données fournies) » (notice de la Ville, 7 juin 2019, p. 1, § 1.1 ; S10_sources_v1, ajout).
- Heures : A et B, 0 à 23 h ; C, 7 à 19 h (fenêtre simulée 6 h + 14 h, l'heure 6 sert de chauffe) ; vraisemblance, pointe 8, 9, 17, 18, 19 h.
- **Preuve d'étanchéité, pour chaque module A, B, C** : multiplier par 3 les `q` et `k` de toutes les lignes non admises (bordure comprise pour A) ne change aucune sortie (empreinte identique) ; multiplier par 1,5 les lignes admises la change. Les deux empreintes sont citées.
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
| Flux des entrées sans capteur | La part vue par une série notée | Les entrées vues par aucune série ; le partage entre entrées qui alimentent les mêmes séries | Régularisation, bornes ; liste publiée ; garde-fou du § 5.5 |
| Demande sous congestion | Une borne basse (le débit observé) | La demande quand le débit est plafonné | Résidu unilatéral (§ 5.3) |
| Deux-roues vus par les boucles | Rien (S3_deficit_v2) | Oui ou non | Principal : toutes classes comptées ; sensibilité sans 2RM |
| Variabilité d'un jour à l'autre | La distribution observée | Sa reproduction : la simulation est un jour moyen ; les états, non linéaires, y sont lissés | Limite écrite ; sensibilité demande +10 % |

## 3. A. Offre calée sur les observations

### 3.0 A0, voies générales (ADR-013 p.2)
- Règle a_bas de S7_capacite_v1 § A (a), inchangée : voies générales = `lanes` − positions `designated` de `psv:lanes`, `bus:lanes`, `bicycle:lanes` (ou `lanes:psv` / `lanes:bus` si plus grand), dans le sens de l'arête, jamais sous 1.
- Appliquée à toutes les arêtes de Paris (colonne `voies_gen`, fichier `voies_generales_v1.parquet`) : même normalisation par voie à l'estimation et à l'application. Le réseau de routage reste `network_paris_v12c_v3`.
- Dans le secteur simulé, `voies_gen` passe au moteur par la colonne `lanes` du fichier de `--sim-overrides` (E1 : stockage = ⌊L × voies / 7,5⌋ et écoulement ; jamais l'affectation statique ni le routage de Paris).
- Condition : le validator relit la règle sur 10 ways tirés au hasard avant l'estimation A.
- Sensibilité : « sans A0 » (`voies_gen` = `lanes`).

### 3.1 A1, diagramme fondamental par série (toutes les séries de E_offre)
Nuage de la série s : heures (jour ∈ J, h ∈ 0..23), couples (q, k).
1. Classes d'occupation de 2 points ; enveloppe = quantile 0,95 de q par classe d'au moins 5 heures ; **c_s = maximum de l'enveloppe** (véh/h, toute la section) ; **k_crit,s** = centre de la classe du maximum. Série estimable si ≥ 200 heures et ≥ 4 classes (constantes reprises de `offre_calage.py`).
2. Signature nocturne : NF_nuit,s = part des heures 1 à 4 h avec k ≥ 15 %. **Occupation suspecte** si NF_nuit,s ≥ 5 %. Fixé en connaissant S7 l. 72 (1548 à 27 %, 1547 à 11 %, 4947 à 4 %, 556 à 3 %, 1558 à 2 %) : le seuil classe 1548, la série notée la plus saturée, en suspecte. La partition « entre 4 et 11 % » n'est établie que sur les séries du secteur. Sensibilité déclarée : 1548 traitée en saturante.
3. Statut :
   - **saturante** : une classe d'enveloppe au-delà de k_crit,s + 5 points, ET n_cong,s ≥ 30 heures avec k ≥ k_crit,s + 5 points, sur ≥ 10 jours distincts, ET occupation non suspecte ;
   - **censurée** sinon : c_s est une borne basse ;
   - **non estimable** : traitée comme une arête sans capteur.
4. Incertitude : bootstrap par jours (500 tirages, graine 20270102), IC 95 % par percentiles de c_s et k_crit,s.
5. Publié par série : n heures, c_s, IC, k_crit,s, statut, n_cong, NF_nuit, voies, groupe, et **ρ_s = médiane de q aux heures à k ≥ k_crit,s + 5 points, rapportée à c_s** (pièce de S10-R1 : part du débit qui reste quand la file couvre la boucle).
6. Le même calcul est fait à part sur les 7 séries de E_bordure, pour la seule sensibilité « avec bordure » ; ses sorties n'entrent dans aucun fichier du principal.

### 3.2 A2, application aux arêtes qui contrôlent les séries du secteur
Pour chaque série s de E_offre (**calage seul**) ayant une arête dans le secteur simulé :
1. Chaîne = arêtes `usable` et `observe` du représentant (`sensor_edges_v4`), dans l'ordre `seq`.
2. Arêtes de contrôle E*(s) : les arêtes de la chaîne dont le nœud aval porte un plan dans le run. Si le nœud aval de la dernière arête de la chaîne n'en porte pas, on descend d'arête en arête, sur 3 arêtes au plus, **tant que le nœud franchi a exactement un successeur et un seul prédécesseur** (demi-tours exclus) ; la première arête à feux rencontrée entre dans E*(s). Dès qu'un nœud a plus d'un successeur (bifurcation) ou plus d'un prédécesseur (convergence), ou après 3 arêtes : repli, la dernière arête de la chaîne entre dans E*(s) avec γ = 1. Publiés : nombre d'arêtes par cas (feu dans la chaîne, feu atteint par descente, repli par bifurcation, repli par convergence, repli par longueur).
3. γ_e = vert effectif / cycle de l'approche, lu dans `--signals-audit` avec les plans du run (`feux_secteur_refA_v3` sur ses nœuds, plans reconstruits ailleurs) ; γ_e = 1 sans feu.
4. **Série saturante :** capacité publiée en véh/h (c_s), puis φ_e = ū × c_s / (s₀ × voies_e × γ_e). s₀ = `supply.saturation_flow_vphgpl` (1 800, inchangé) ; voies_e = `voies_gen` ; ū = uvp moyen (§ 6), **connu à ce stade** (§ 10.1 pt 3), calculé avec les uvp du § 6. ū ne vaut jamais 1 par défaut : si D est coupé, c'est la conversion du pt 8 qui s'applique.
5. **Série censurée ou suspecte :** φ_e = max(φ_g(e), ū × c_s / (s₀ × voies_e × γ_e)).
6. **Plafond : φ_e ≤ 1** (s ≤ 1 800 uvpd/h, Certu p.158, lu par S7 ; ADR-013 p.1 : jamais au-dessus de la capacité théorique, pas de plancher). Les arêtes plafonnées sont listées avec c_s, γ_e et l'écart (c_s − s₀ × voies_e × γ_e / ū) : sur elles le plan de référence donne moins de capacité que l'observé, et le débit simulé restera sous l'observé. Variante φ_e ≤ 1 / γ_e : sensibilité, sans verdict.
7. Arête réclamée par deux séries : celle qui a une arête notée sur e, sinon la plus proche en nombre d'arêtes, sinon le plus petit c_s.
8. Les φ_e et φ_g sont calculés **une seule fois** (fichier `offre_v3_aretes.parquet`) ; aucun recalcul après C, après une passe ou après la décision sur D. **Règle si D est coupé** (E4 non vert le 10 janv. au soir, ADR-013 p.3) : le moteur compte alors 1 véhicule pour 1 uvp ; le fichier passé à `--sim-overrides` porte `capacity_factor` = φ / ū pour chaque arête (conversion unique, faite au gel candidat, sans nouveau plafonnement : le facteur peut atteindre 1 / ū, ce qui représente toujours 1 800 uvp/h pour la composition moyenne). Avec D : `capacity_factor` = φ. Dans les deux cas la capacité d'une arête en véhicules par heure est s₀ × voies × φ × γ / ū : A, B et C ne changent pas. Test : égalité de s₀ × voies × `capacity_factor` entre les deux fichiers, au facteur ū près, à 1e-12 en relatif. E1 admet un facteur supérieur à 1 (`read_overrides` ne refuse que les valeurs ≤ 0 ou non finies ; lu dans `network.rs`).
9. Statut des φ_e : **données par arête**, comme les flux de bordure. Ce ne sont pas des constantes sourcées et elles ne vont pas dans le fichier de paramètres.
10. À écrire dans le rapport du GO : φ_e absorbe voies inutilisables, frictions, tournants gênés, part de vert réelle inférieure au plan et blocage aval moyen. Il est exogène et constant ; l'optimiseur de la phase 4 ne le modifiera pas. Si une part de φ_e vient du vert ou de l'aval, le gain d'un plan optimisé est mal attribué (S10-R1). Obligation pour la phase 4 : gain recalculé avec φ_g écrêté à 0,44.
11. **Arêtes portées par une série de bordure seulement** (dont les arêtes d'entrée observées) : règle de classe du § 3.3, comme toute arête sans série de calage. La capacité propre tirée de la série de bordure n'existe que dans la sensibilité « avec bordure ». Conséquence pour les flux imposés : § 5.2.

### 3.3 A3, multiplicateur par groupe de classe pour les autres arêtes
- Population : séries estimables de E_offre (**calage seul**), `homogene` (mêmes voies et même vitesse limite sur tous les arcs), vitesse limite ≤ 30 km/h, occupation non suspecte. Le secteur simulé n'a que des arêtes à 15, 20 ou 30 km/h (3, 53, 524).
- Groupes : **G1** = primary ; **G2** = secondary ; **G3** = tertiary, residential, living_street, unclassified. Les `_link` suivent leur classe mère.
- Effectifs comptés en v2 (capteurs v4, `lanes` avant A0, avant l'exclusion des occupations suspectes), retrouvés par le validator :

| Groupe | Séries, calage + bordure | Estimables, calage + bordure | **Estimables, calage seul (population du principal)** | dont secteur (calage + bordure) |
|---|---|---|---|---|
| G1 primary | 118 | 85 | **83** | 5 |
| G2 secondary | 112 | 92 | **92** | 8 |
| G3 (tertiary 29, residential 13) | 42 | 30 (21 + 9) | **29** | 7 |

  Le nombre d'événements (séries saturantes) n'est pas compté ici : il exige l'estimateur. Repère périmé, sur la v3 des capteurs et le critère plus large « branche descendante » : 47, 43 et 14 (S10_validation_v1, B5).
- Variable : x_s = c_s / voies_s (véh/h par voie générale). Événement si la série est saturante, censure à droite sinon.
- Estimateur : Kaplan-Meier entre séries. À chaque valeur d'événement x_i, n_i = nombre de séries avec x ≥ x_i, d_i = événements à x_i (événements avant censures à valeur égale) ; S(x) = Π_{x_i ≤ x} (1 − d_i / n_i) ; **ĉ_g = plus petit x tel que S(x) ≤ 0,5**.
- Règle de fusion, algorithmique : un groupe exige ≥ 30 séries et ≥ 10 événements **comptés au moment du calcul** (après A0 et exclusions). Sinon G3 est fusionné avec G2 ; sinon les trois groupes. Médiane non atteinte après fusion : φ_g = 1, « capacité de classe non identifiée ». La règle et ses seuils sont ceux de la v1. Conséquence connue, dite ici : avec la population du principal, G3 compte 29 séries estimables avant A0 et exclusions ; si ce nombre ne monte pas, G3 fusionne avec G2 par la règle, sans choix.
- Multiplicateur : γ̄_g = médiane des γ_e des arêtes du secteur simulé du groupe g dont le nœud aval porte un plan ; **φ_g = ū × ĉ_g / (s₀ × γ̄_g)**, plafonné à 1. Appliqué à toute arête du secteur simulé qui n'est dans aucun E*(s).
- Garde-fou (ADR-013 p.1) : φ_g < 800 / 1 800 = 0,44 déclenche une alerte (Cerema A p.4, B p.35, lus par S7). **La valeur estimée est gardée.** La variante écrêtée à 0,44 est publiée (sensibilité obligatoire). Aucune autre issue n'est prévue.
- Repère publié, sans effet, **non comparable directement** : 395 (zone 1) et 357 (zone 2) en 2023 (Natterer et al., arXiv:2408.09836, § 4, tableau 4). C'est une capacité de diagramme de réseau (moyenne par voie-km d'une zone), pas une capacité d'approche ; l'unité écrite dans la source, « veh/lane-km/h », est ambiguë (S10_sources_v1 pt 1c ; S10_validation_v2).
- Publié : par groupe, n, événements, part censurée, ĉ_g, IC 95 % (bootstrap sur les séries, 2 000 tirages), médiane des seules saturantes (borne basse), γ̄_g, φ_g ; et la variante normalisée par le γ reconstruit de chaque série (S10-R2), en sensibilité.
- Limites à écrire : censure informative (les rues à forte capacité saturent moins), biais de sens inconnu. L'estimateur est appliqué entre séries, pas entre intervalles d'un site ; l'usage de Kaplan-Meier pour la capacité est contesté par deux prépublications non lues (S10_sources_v1 pt 3b) : le rapport ne dira pas « méthode du produit-limite » sans cette réserve.

### 3.4 A4, occupation simulée comparable à celle d'une boucle
- **Position** : boucle virtuelle à la distance d du nœud aval de l'arc Ville, le long de la chaîne, de l'aval vers l'amont. Principale : milieu (longueur de la chaîne / 2). Sensibilités : 20, 40, 80 m. Chaîne plus courte que d : d ramené à la longueur de la chaîne (colonnes `d_eff_m`, `d_ramene` du moteur), séries listées (S8).
- **Modèle de file, celui de S8_declaration_v2, tel qu'il est codé (E3, `loops.rs`, DEC-log du 1er janv.)** :
  - un véhicule est à l'arrêt s'il est dans la file de l'arête avec `earliest_exit_s` ≤ t (t = début du pas, état lu après les mouvements du pas) ;
  - sur l'arête de rang j (0 = aval), l'arrière de la file vaut n_arrêt × `jam_spacing_m` / voies de l'arête du réseau **simulé** (surcharges E1 comprises), plafonné à L_j ;
  - il n'est prolongé au rang j + 1 que si l'arête de rang j est **pleine** au sens du moteur (file ≥ stockage, même critère que `move_edge`) ; une arête pleine compte pour toute sa longueur ;
  - Q(d) = part des secondes de l'heure où l'arrière de la file est ≥ d (d > 0) ; colonne `q_file`.
- **Réserve R-E3-1** : « pleine » s'entend au sens du compte (véhicules en mouvement et surnombre du coincé compris). Q(d) est donc surestimé en amont juste après un vert. `part_pleine` (part de l'heure où l'arête est pleine, fichier `virtual_loops_edges.parquet`) est publiée à côté de Q pour chaque série.
- **Régime fluide** : occupation par véhicule τ.
  - Par série : F_s = heures de J avec k ≤ 10 % et q / voies ≥ 50 véh/h/voie ; τ_s = Σ k / Σ (q / (3 600 × voies)) sur F_s (secondes) ; ≥ 200 heures, occupation non suspecte.
  - Par groupe : τ_g = médiane des τ_s de la population du § 3.3 (calage seul ; ≥ 10 séries, sinon mêmes fusions).
  - Lecture : vitesse à la boucle v_b,g = l_eff / τ_g. Alerte hors de 5 à 30 km/h.
- **Longueur effective** l_eff = `vehicle.occupancy_eff_length_m` = 5,5 m. Source lue : Natterer, Loder et Bogenberger (2024), arXiv:2408.09836, § 2.2, « we make the assumption that s=0.0055 km » (S10_sources_v1 pt 1a). **C'est une hypothèse des auteurs, pas une mesure, dans une prépublication.** Valeur gardée ; étiquetée ainsi dans `params_proposal.toml` et en tête du rapport GO. Elle n'agit que sur le plafond d'occupation de file (l_eff / 7,5 = 0,73) et sur la lecture de v_b ; le terme fluide ne dépend que de τ_g. Sensibilité : occupation de file à 1,0.
- **Formule** : k_b = Q × l_eff / `jam_spacing_m` + (1 − Q) × (q_sim / voies / 3 600) × τ_g, plafonné à l_eff / `jam_spacing_m`. Q = `q_file` ; q_sim = `flow_veh` × 3 600 / `secondes` (débit de l'arête qui porte la boucle) ; voies = voies de la série (colonne `voies` du fichier des boucles, qui ne sert qu'à k_b).
- **Principal : τ_g.** Sensibilité : τ_s. Témoin : occupation moyenne d'arête (définition du GO v2).
- Approximations à écrire (S10-R9) : passages supposés uniformes dans l'heure ; file répartie également entre les voies ; une file propre à un feu intermédiaire de la chaîne n'est pas vue ; les véhicules en décharge sont comptés à l'arrêt jusqu'à leur sortie ; les états simulés sont classés sur la moyenne des graines.
- Occupation critique du modèle à la boucle, publiée par groupe : ĉ_g × τ_g / 3 600. Elle sert à lever AUD-R4 (§ 10.1 pt 8).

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
- Sur la population du § 3.3 (calage seul, séries avec `k`) : π_{g,h} = moyenne des p_{s,h} ; ρ_g = médiane, sur les séries saturantes ayant ≥ 30 heures à k ≥ 30 %, de (médiane de q à k ≥ 30 %) / c_s ; ≥ 10 séries, sinon mêmes fusions ; non identifié : pas de règle (plafond = C_e).
- **plafond_{e,h} = C_e × (1 − π_{g,h} × (1 − ρ_g)).**
- Alerte si la réduction dépasse 10 % (Cerema A p.2, B p.32, lus par S7 ; pertes de site, non transférables).
- Sorties par classe : residential 16 (dont l'arête `entree_sortie`), living_street 8, primary 6, tertiary 5, secondary 3. La règle de classe porte 37 sorties sur 38 : c'est un a priori, pas une mesure. Sensibilité : sans la règle.

### 4.3 Application et limites
- Fichier `sorties_v3.parquet`, lu par `--exit-caps` (E2, `exit_caps.rs`) : `edge_id`, `hour` (heure d'horloge, 0 à 23), **`plafond_uvp_h`** (= ū × plafond ; nom de colonne fixé par le moteur), puis, ignorées par le moteur : source (`observee` / `classe`), p, q̃, C_e, série. Heures écrites : 6 à 20 (le moteur exige toutes les heures de départs de la fenêtre pour chaque arête listée et prend les heures de vidange tant que le fichier les couvre).
- **Si D est coupé** : `plafond_uvp_h` = plafond en véh/h (colonne divisée par ū, même conversion unique qu'au § 3.2 pt 8). Tant qu'E4 n'existe pas, le moteur compte 1 véhicule pour 1 uvp et l'inscrit dans la provenance.
- `ExitCaps` ne plafonne que les fins d'itinéraire. Le moteur applique λ_e × plafond, λ_e = fins / passages sur les tronçons injectés de la graine, fenêtre entière, publié par graine dans `plafonds_sortie_s<graine>.csv` ; arête sans passage : λ_e = 1. En frontière figée λ_e vaut 1, sauf sur l'arête `entree_sortie`. Le crédit de frontière garde son reliquat (`carry` = true pour `--exit-caps` ; la règle d'origine de P4, défectueuse, n'est gardée que pour `--frozen-zone`, réserve P4-R-exitcaps).
- Limite (S10-R3) : un plafond « attendu sur les jours », appliqué à un jour moyen, lisse les blocages ; l'effet réel n'est pas linéaire.
- Non testé dans E2 : un plafond en aval d'un feu (capacité × γ). Réserve à citer dans le rapport GO.
- Circularité : la série 4980 est « imposée » aux heures où p_{e,h} > 0, soit au plus 5 cellules de pointe sur 135. Ces séries-heures sont listées avant le run. **Le verdict reste sur les 27 séries** (ADR-010 p.16 et 24) ; les critères sont aussi publiés sans elles, et l'écart est écrit en première ligne.

## 5. C. Entrées sans capteur (ADR-013 p.6)

### 5.1 Entrées et sorties du calcul
- Flux a priori P_{e,h} (réserve + départs à l'origine) des 38 entrées : sortie de `--border-only`, demande `provisional_couches_v2` (`c52027fd…`), affectation statique BPR 0,15 / 4 (ADR-010 p.25), **inchangées** (itinéraires figés, ADR-010 p.40). Contrôle : les fichiers a priori reproduisent les empreintes de S6_protocole_go_v2_v2 § 2 ; sinon arrêt.
- Limite (S10-R5) : ces itinéraires ont été affectés avec les anciennes capacités, 3 à 9 fois plus hautes que celles de la v3 (S5 § 3). Ils ne sont pas cohérents avec l'offre v3.
- `--border-k` : **absent** (règle principale) ; un run qui le passe est classé SENSIBILITÉ (`go_motifs_sensibilite`, existant).
- Incidence (E6, `incidence.parquet`) : colonnes `seed`, `source` (edge_id de l'entrée, ou « interne » pour les trajets nés dans le secteur), `classe`, `h_entree`, `edge_id`, `h_passage`, `n`. n(source, classe, h_entrée, arête, h_passage) = moyenne sur les 10 graines du GO.
- Cibles : y_{s,h} = débit moyen sur J de la série s ∈ N27, h ∈ 7..19 (définition de `calib_report.observed`). Jamais une station tenue, de bordure ou hors score.
- Valeur simulée d'une série = moyenne simple de ses arêtes notées (`calib_report.station_sim`), appliquée de même à l'incidence.

### 5.2 Modèle
- Entrées observées O (6) : flux imposé C_{e,h} = min(M, Q_e) (ADR-010 p.20), terme connu f_{s,h}. Q_e = s₀ × voies_e × φ_e / ū.
- **Conséquence de N4** : sur une arête d'entrée observée qui n'est dans aucun E*(s) de calage, φ_e est la règle de classe. Le flux observé M peut alors dépasser Q_e et être écrêté. Publié avant le run : les cellules (entrée, heure) où M > Q_e, et le flux écrêté. Ces cellules sont calculées par la même formule que le moteur ; la sensibilité « avec bordure » rend à ces arêtes leur capacité propre.
- Profil : r_h = Σ_{e∈O} C_{e,h} / Σ_{e∈O} P_{e,h} ; ρ_h = r_h / r̄, r̄ = rapport des sommes sur 6..19 h ; ρ_h écrêté à [0,5 ; 2], écrêtages publiés. Source : stations de bordure, non notées.
- Entrées a priori A (32) et source interne I : **x_{e,h} = μ × ρ_h × δ_e × P_{e,h}**.
- Prévision : ŷ_{s,h} = f_{s,h} + μ × Σ_{e∈A∪I} δ_e × U_{s,e,h}, avec U_{s,e,h} = Σ_{h_entrée} ρ_{h_entrée} × n_s(e, h_entrée, h).
- Entrée **non identifiée** : Σ_{s,h} U_{s,e,h} < 5 % de Σ_h ρ_h P_{e,h} ; δ_e = 1 imposé, liste publiée.
- **Si E5 (`--origin-scale`) n'est pas vert le 7 janv. au soir**, donc avant C : la source interne reste à l'a priori (facteur 1, terme connu ; ni μ, ni ρ_h, ni δ_I ne s'y appliquent), et le rapport le dit. La règle est fixée ici pour que le flux prévu reste le flux injecté.

### 5.3 Estimateur
- Résidu en unités de GEH : e_{s,h} = (ŷ − y) / (5 × √max(y, 25)).
- Cellule **contrainte** : part des jours de J avec k ≥ 15 % à (s, h) ≥ 0,5 (séries sans `k` : jamais contraintes). Résidu unilatéral, min(0, e) ; mise en œuvre par une variable d'écart ≥ 0.
- **Étape C1 (niveau)** : μ̂ = argmin Σ e² avec δ = 1. Aucune valeur attendue n'est avancée : le rapport de 0,64 de S3_deficit_v2 portait sur la demande sans couches et ne s'applique pas ici. Alerte si μ̂ sort de [0,5 ; 2,5], publiée, sans effet. **Publié en C1 : part des cellules (e, h) et part du flux où μ̂ ρ_h P_{e,h} > Q_e à δ = 1.**
- **Limite de C1, à commenter dans S12** : μ̂ est estimé sans le plafond Q_e. S'il est biaisé vers le haut, b_e l'est vers le bas, et des entrées sont déclarées « limitées par la capacité » à tort. La part publiée ci-dessus le rend visible ; le rapport S12 doit la commenter, à côté de la liste des entrées « limitées par la capacité ». Aucun calcul n'est ajouté et rien n'est corrigé.
- **Étape C2 (répartition, bornée)** :
  - borne haute de chaque entrée : b_e = min(1,30 ; min_{h ∈ 6..19, P_{e,h} > 0} Q_e / (μ̂ ρ_h P_{e,h})) ;
  - si b_e < 0,70 : entrée **« limitée par la capacité »**, δ_e = b_e fixé, sortie des inconnues, listée ;
  - sinon 0,70 ≤ δ_e ≤ b_e ; source interne : 0,70 ≤ δ_I ≤ 1,30 ;
  - δ̂ = argmin Σ e(μ̂, δ)² + Σ_e ((δ_e − 1) / 0,30)². `scipy.optimize.lsq_linear` (1.18.1, déjà au lot), méthode `bvls`, tolérance 1e-10.
- Conséquence : x_{e,h} ≤ Q_e pour toute entrée et toute heure ; **le flux prévu est le flux injecté**.
- Limite : la borne prise sur l'heure la plus chargée vaut pour toute la fenêtre.
- Une seule passe C1 puis C2. Pas d'alternance, pas de retour depuis la simulation.
- Sorties : `bordure_magenta_v4.parquet` (edge_id, hour, q_obs_vph, source ∈ {`observe`, `estime_C`}), 38 entrées, heures 6 à 19 ; `origines_v3.parquet` (hour, facteur = μ̂ × ρ_h × δ̂_I ; facteur 1 si E5 est coupé).

### 5.4 Publié (écart à l'a priori)
- Par entrée : P, x, δ̂_e, b_e, statut (identifiée, non identifiée, limitée par la capacité, à une borne), part vue ; μ̂, r̄, ρ_h, δ̂_I ; régression de x sur P (pente, R²) ; total du secteur avant et après.
- Aucun seuil TAG n'est cité : TAG M3.1 § 8.3 n'a pas pu être lu (S10_sources_v1 pt 2).
- Validation croisée par série (information) : C1 et C2 refaits sans les cellules de la série, puis sa prévision ; part de GEH < 5 en pointe, à côté de la valeur dans l'échantillon.
- Si plus de la moitié des entrées identifiées sont à une borne : écrit « structure a priori incompatible avec les comptages à ±30 % ». Les bornes ne sont pas élargies.

### 5.5 Garde-fou d'ADR-013 p.6 : rapport à l'a priori et contrôle de vraisemblance (règle écrite avant calcul)
**Rapports publiés**, pour chacune des 32 entrées a priori et pour la source interne :
- R_e = Σ_{h=6..19} x_{e,h} / Σ_{h=6..19} P_{e,h} (rapport sur la fenêtre) ;
- R_{e,h} = x_{e,h} / P_{e,h} = μ̂ × ρ_h × δ̂_e, par heure.

**Signalement.** L'entrée est signalée « haute » si R_e > 2, ou si R_{e,h} > 2 à une heure de 7 à 19 h où P_{e,h} ≥ 25 véh/h (`C_Y_MIN`). Elle est signalée « basse » si R_e < 0,5, ou si R_{e,h} < 0,5 aux mêmes heures. Une entrée peut porter les deux signalements. La source interne est signalée par la même règle ; elle n'a pas de rue : contrôle « non évaluable ».

**Données du contrôle**, pour une entrée signalée (arête e) :
- classe de voie : `highway`, d'où le groupe g(e) du § 3.3 et sa capacité de classe par voie ĉ_g (véh/h par voie) ;
- voies : `voies_gen` ;
- largeur de la rue : champ `largeur_de_chaussee` (m) de BD TOPO (`troncon_de_route`, fichier du 2026-11-21 inscrit dans `data/SOURCES.md`), pour les tronçons `bdtopo_cleabs` de l'arête quand `bdtopo_statut` = `ok` ; plusieurs tronçons : la plus petite largeur ; largeur par sens W_e = largeur si `oneway`, largeur / 2 sinon. Largeur absente, nulle, ou appariement autre que `ok` : « largeur non évaluable ». La définition du champ dans le descriptif de BD TOPO n'a pas été relue ici : **à sourcer** avant le calcul ;
- nombre de voies que la largeur peut porter : n_larg,e = max(1, ⌊W_e / 2,50⌋), 2,50 m étant la plus petite largeur de voie du guide Certu (D p.77, lu par S7, copie tierce : « 2,50 à 3,50 m »).

**Tests** (débits en véhicules par heure ; pointe = maximum sur 6..19 h) :
- T_largeur : max_h x_{e,h} ≤ s₀ × n_larg,e / ū (débit théorique à plein vert de la largeur) ;
- T_classe : max_h x_{e,h} / voies_e ≤ ĉ_{g(e)} ; non évaluable si la capacité de classe n'est pas identifiée ;
- T_apriori (signalement bas) : max_h P_{e,h} / voies_e > ĉ_{g(e)}, ou max_h P_{e,h} > s₀ × n_larg,e / ū. Il est évaluable dès qu'une de ses deux parties l'est, et vrai si une partie évaluable est vraie.

**Verdict par entrée signalée**, sans appréciation :
- signalement haut : « vraisemblable » si T_largeur et T_classe sont évaluables et tenus ; « invraisemblable » si l'un des deux, évaluable, échoue ; « non évaluable » sinon ;
- signalement bas : « baisse expliquée par la rue » si T_apriori est vrai (l'a priori dépassait ce que la classe ou la largeur portent) ; « baisse non expliquée » s'il est évaluable et faux ; « non évaluable » sinon.

**Effet : aucun sur le calcul.** Aucun flux, aucune borne, aucune constante ne change après ce contrôle ; il n'ouvre ni réestimation ni passe. Publié en tête de S12 et du rapport GO : nombre d'entrées signalées, leur part du flux entrant estimé, la liste avec R_e, les heures en cause, largeur, classe, voies, les trois tests et le verdict. Toute entrée « invraisemblable » ou « baisse non expliquée » est proposée au validator comme réserve.

Remarque : x_{e,h} ≤ Q_e tient déjà par construction (§ 5.3). T_largeur échoue donc seulement si les voies retenues dépassent ce que la largeur porte ; T_classe est plus strict que la construction, d'un facteur γ̄_g.

### 5.6 Lecture de « jamais la structure OD »
- C change le niveau (μ), le profil horaire (ρ_h), les marges d'entrée (δ_e) et l'échelle des origines internes (δ_I). Il ne change pas la distribution des itinéraires et des sorties sachant l'entrée : `draw_routes` conserve la composition de la réserve de chaque (entrée, heure), à l'arrondi près ; sans réserve pour l'heure, repli sur la réserve de toute la fenêtre (`border.rs`).
- Écart à la doctrine, tranché : ADR-013 p.6 laisse le niveau global libre au-delà de ±30 % autour de l'a priori et amende la règle de `docs/ROADMAP.md` l. 101 pour les entrées sans capteur du secteur, sous le garde-fou du § 5.5. Les marges δ_e restent bornées à ±30 % (règle interne, sans source publiée : S10_sources_v1 pt 6).

### 5.7 Sensibilité de calcul « marges seules » (ancienne version par défaut de la v2)
- x_{e,h} = m_e × P_{e,h} ; origines internes inchangées ; pas de μ, pas de ρ_h ; 0,70 ≤ m_e ≤ min(1,30 ; min_h Q_e / P_{e,h}) ; mêmes résidus, même solveur, une passe.
- Calculée et publiée dans S12 (résidus, entrées aux bornes, prévision dans l'échantillon) ; **aucun run**. Elle montre ce que donne la doctrine telle qu'elle était écrite avant ADR-013.

## 6. D. Couches de véhicules

| Classe | uvp | Source |
|---|---|---|
| car, taxi | 1,0 | définition de l'uvp (convention) |
| van | 1,0 | **non sourcé** : aucune valeur trouvée (S10_sources_v1 pt 5) ; convention « véhicule léger » |
| hgv | 2,0 | Certu, guide Carrefours urbains, p.156 (copie tierce), lu par S7 ; mesures 1,7 à 2,5 (Cerema C p.47-48) |
| bus | 2,0 | idem ; articulé 3 (sensibilité) |
| motorcycle | 0,5 | ADR-013 p.4 ; Cerema A p.1, B p.5, lus par S7 ; 0,3 selon Certu p.156 en variante |

- Moteur (E4, à coder) : un véhicule de classe c consomme uvp_c de crédit d'écoulement, de stock et de plafond de sortie. Sans section `[vehicle.pcu]` : comportement actuel bit à bit.
- Comptage : `flow_veh` reste un nombre de véhicules, toutes classes ; une colonne par classe permet la sensibilité « 2RM non comptés ».
- Les capacités observées sont en véhicules mélangés par heure. Conversion par ū = uvp moyen des tronçons a priori du secteur, fenêtre 6-19 h, lu dans l'incidence de `--border-only` (colonne `classe`, moyenne des graines), avec les uvp de ce tableau, **fixé avant A** et inscrit dans `offre_v3_classes.json`.
- Effet attendu faible : sur la demande v2 entière, ū = 0,9639 avec 2RM à 0,5 et 0,9267 à 0,3 (effectifs de S6 l. 74 ; recalculé par le validator).
- **Sort de D** (ADR-013 p.3) : si E4 n'est pas vert le 10 janv. au soir, la lecture de la classe est abandonnée pour le GO v3. ū garde sa valeur et son rôle de conversion ; la règle des § 3.2 pt 8 et 4.3 s'applique ; le rapport écrit « composition uniforme, aucun effet de classe dans la dynamique ». La section `[vehicle.pcu]` n'est alors pas recopiée dans le fichier verrouillé (elle reste dans la proposition, étiquetée « non utilisée par le GO v3 »).
- **Contrôle de ū au gel candidat** : ū recalculé à partir des uvp gelées (celles de `params.json` si D est actif ; celles de `docs/params_proposal.toml` au commit du pt 3 si D est coupé) et de l'incidence gelée doit égaler le ū inscrit dans `offre_v3_classes.json` à 1e-12. Sinon arrêt : pas de gel candidat tant que la recopie n'est pas remise aux valeurs de ce tableau (erreur de copie, pas un choix) ; A n'est pas recalculé.
- Limite : bus et taxis roulent en réalité dans les voies réservées retirées par A0 ; le moteur les laisse dans les voies générales.

## 7. Contrôle de vraisemblance (avant le GO) : information

- Run : configuration candidate gelée, 10 graines, fenêtre du GO. Séries N24, pointe, jours de J.
- Observé : état de chaque (série, heure, jour) par `calib_report.etat` sur `k`. Simulé : boucle virtuelle principale, moyenne des graines, par (série, heure).
- Mesures (base heures-capteurs-jours, définitions de S7_capacite_v1) : NF_obs, NF_sim ; rappel R ; fausse alarme FA ; J = R − FA ; les mêmes au seuil 30 % (R30, FA30) ; matrice 4 × 4, kappa, référence « toujours fluide », détail par heure et par série ; base « moyenne des jours » à côté.
- Publiés à côté : sans les séries-heures imposées par B ; sans les séries à occupation suspecte ; témoin moyenne d'arête ; positions 20, 40, 80 m ; τ_s ; `part_pleine` (R-E3-1) ; accord « la file atteint la boucle » (Q ≥ 5 %, seuil de S8, non sourcé) contre « observé non fluide ».
- Repères déjà publiés (S7 § B) : base R = 7,5 %, FA = 4,1 %, NF simulé 4,2 % contre 23,8 % observé ; s = 800 : R = 9,2 %, FA = 17,8 %.
- **Statut : information.** Aucun seuil, aucun déclencheur, aucune sélection ne s'appuie sur R, FA, J ou NF (règle 19 ; ADR-012, Conséquences).
- **Santé du moteur (règle 2 de CLAUDE.md), seules conditions d'arrêt**, sur le même run :
  - V3a : conservation, écart sortant/entrant médian des nœuds intérieurs < 1 % (« le moteur perd des véhicules ») ;
  - V3b : aucun passage forcé (règle du coincé) sur une arête notée en pointe (« le moteur se bloque ») ;
  - V3c : véhicules distincts coincés ≤ 1 % des injectés sur la fenêtre (« le moteur se bloque ») ;
  - V3d : même empreinte en deux exécutions, et à 1 fil comme à 20 fils, **toutes les options v3 actives ensemble** (R-E3-3 : ce cas n'est pas encore testé ; il l'est au gel candidat, avant la passe 1).

## 8. Constantes de méthode (toutes fixées avant calcul ; choix de méthode non sourcés, sauf mention)

| Nom | Valeur | Origine |
|---|---|---|
| `BIN_K`, `Q_ENV`, `MIN_BIN`, `MIN_H`, `MIN_BINS`, `DESC_PTS` | 2 pts ; 0,95 ; 5 h ; 200 h ; 4 ; 5 pts | repris, `offre_calage.py` |
| `N_CONG_MIN`, `J_CONG_MIN` | 30 h ; 10 jours | fixé en v1 |
| `NUIT_H`, `K_NUIT`, `NF_NUIT_MAX` | 1-4 h ; 15 % ; 5 % | fixé en v1, chiffres de S7 connus |
| `BOOT_JOURS`, `BOOT_SERIES`, `SEED` | 500 ; 2 000 ; 20270102 | fixé en v1 |
| `V_MAX_POP` | 30 km/h | fixé en v1 |
| `KM_N_MIN`, `KM_EV_MIN` | 30 ; 10 | fixé en v1, inchangé après le recomptage et après N4 |
| `PHI_MAX` | 1 | Certu p.158 ; ADR-013 p.1 |
| alerte φ_g | 0,44 | Cerema A p.4, B p.35 ; ADR-013 p.1 |
| `DESCENTE_MAX` | 3 arêtes | S5_offre_audit_v1 § 2 |
| `K_LIBRE`, `Q_LIBRE_MIN`, `TAU_N_MIN` | 10 % ; 50 véh/h/voie ; 10 séries | fixé en v1 |
| alerte v_b | 5 à 30 km/h | fixé en v1 |
| `K_B`, `B_JOURS_MIN`, `B_N_MIN`, tranches | 30 % ; 20 ; 5 ; 6-9, 10-15, 16-19 h | seuil de la Ville ; fixé en v1 |
| `C_HEURES`, `C_Y_MIN`, `C_GEH0` | 7..19 ; 25 véh/h ; 5 | fixé en v1 ; seuil GEH de CLAUDE.md |
| `C_CONTRAINT` | k ≥ 15 % sur ≥ 50 % des jours | seuil de la Ville ; fixé en v1 |
| `C_DELTA`, `C_SIGMA` | [0,70 ; 1,30] ; 0,30 | règle interne (ROADMAP l. 101), sans source publiée |
| `C_VIS_MIN`, `C_RHO`, alerte μ̂ | 5 % ; [0,5 ; 2] ; [0,5 ; 2,5] | fixé en v1 |
| `R_SIGNAL` | > 2 ou < 0,5 | ADR-013 p.6 |
| `L_VOIE_MIN` | 2,50 m | Certu D p.77 (lu par S7) ; usage fixé ici |
| V3a, V3c | 1 % ; 1 % | fixé en v1 |
| seuil « file atteint la boucle » | Q ≥ 5 % | S8, non sourcé |
| `T_TOL` | [0,80 ; 1,25] | fixé en v2 |
| `N_PASSES_MAX` | 3 (1 + 2 correctives) | ADR-013 p.5 |

## 9. Changements du moteur et du pipeline, tests de vérité

### 9.0 Préalable à tout run v3 (ADR-013 p.9, réserve MOTEUR-R1)
Défaut prouvé le 1er janv. (`E1_webster_capacite_reduite_v2.md` § 0) : à l'étape 2 de `sim.rs`, un vert de durée quasi nulle compte comme vert, et un reliquat de crédit de 1 − δ laisse partir un véhicule au rouge ; 0,043 % des départs de la grille de test. **Aucun run v3 (y compris `--border-only` et `--signals-audit` du § 10.1 pt 3) et aucune optimisation ne démarre avant que les quatre points suivants soient faits et commités** :
1. correctif appliqué par sim-engineer, **dans la forme choisie par le validator** (candidat du diagnostic : part de vert ≤ EPS traitée comme rouge ; au rouge, reliquat ≥ 1 − EPS ramené à 0) ;
2. test de vérité `e1_webster_verite_du_code_reference_independante` **vert et commité** (cible (b) ci-dessous) ; la référence porte la règle corrigée, changement déclaré au DEC-log comme décidé après l'échec ;
3. run S2_go rejoué : **nouvelle empreinte consignée à côté de l'ancienne** (`05b577f2bc1cd56dabcc1e5442b9d3609c643c8805c5dcb03d5e0c6edcd2a034`, 1 et 20 fils, V3_moteur_validation_v1 § 2), effet sur les chiffres du GO v1 mesuré et publié ; ADR-010 p.41 est amendé en ce sens par ADR-013 ;
4. test de Webster de l'AG (EXP-023) refait avec le moteur corrigé (optimizer ; hors budget de ce protocole).

La nouvelle empreinte devient la référence de non-régression : toute option absente, le run S2_go rejoué la redonne, avec les 10 fichiers de bordure, à 1 fil et à 20 fils. `docs/PERF.md` mis à jour après chaque changement.

### 9.1 Moteur : ce qui est codé au 1er janv. et ce qui reste

| # | État | Option et fichiers, tels que codés | Test de vérité et réserves (V3_moteur_validation_v1) |
|---|---|---|---|
| E6 | codé (1be6b2a), signé avec réserves | `--border-only` écrit `incidence.parquet` : `seed`, `source`, `classe`, `h_entree`, `edge_id`, `h_passage`, `n`. La classe n'est lue que pour ce comptage ; colonne absente de la demande : classe « sans_classe » | 4 tests verts : incidence = réserve sur chaque arête du parcours ; somme par entrée = réserve ; somme par classe = effectifs ; invariance 1 / 20 fils. **Reste à faire au § 10.1 pt 3** : rejeu des fichiers a priori de S6, empreintes citées |
| E1 | codé (614dbd3), signé avec réserves | `--sim-overrides` (Parquet : `edge_id`, `lanes`, `capacity_factor` ; nul = inchangé ; le facteur **remplace** celui de l'arête) ; exige `--sector-edges` ; appliqué au sous-réseau simulé (stockage, écoulement) et à la borne Q des entrées observées ; jamais à l'affectation statique ni au routage de Paris | Verts : sorties au feu saturé à φ ∈ {0,15 ; 0,30 ; 1}, 1 et 2 voies, à ≤ 1 véh/h/voie ou ≤ 1 % (écarts relevés 0,28 à 0,50 %) ; stockage par file pleine ; identité au bit près ; borne Q ; invariance 1 / 20 fils. **Cible Webster remplacée** (§ 9.2) |
| E3 | codé (8a425bf), signé avec réserves | `--virtual-loops` (Parquet : `serie`, `rang` (0 = aval, contigu), `edge_id`, `voies`, `d_m` texte « d1;d2 ») ; incompatible avec `--assign` et `--border-only` ; chaîne non contiguë ou arête absente : refus. Sorties : `virtual_loops.parquet` (`seed`, `serie`, `d_m`, `d_eff_m`, `d_ramene`, `hour`, `edge_id_boucle`, `rang_boucle`, `flow_veh`, `secondes`, `q_file`, `arriere_moy_m`, `arriere_max_m`) et `virtual_loops_edges.parquet` (`seed`, `serie`, `rang`, `edge_id`, `hour`, `lanes`, `storage`, `n_arret_moy_voie`, `n_arret_max_voie`, `part_pleine`) | 7 tests verts : file imposée (Q exact, 1 et 2 voies) ; écoulement libre (Q = 0) ; aval plein (prolongation) ; aval non plein (file amont non comptée) ; `edges_hourly` identique avec et sans l'option. Réserves : **R-E3-1** (arête pleine au sens du compte ; `part_pleine` publiée à côté de Q, § 3.4) ; **R-E3-3** (V3d toutes options ensemble, au gel candidat) ; **R-E3-4** (la dynamique dépend de l'ordre des nœuds : à déclarer dans le rapport GO) |
| E3b | codé (9399296), signé avec réserves | T3bis : arc à feux à 30 km/h, boucle au milieu | 2 tests verts, tolérances fixées avant le premier passage (DEC-log) : sous la capacité (0,5 ×), Q = 0 exact et k_b = terme fluide ; au-dessus (2 ×), Q ≥ 0,95 et \|k_b − l_eff / 7,5\| ≤ 5 % du plafond, 5 graines, 2e heure. **R-E3-2** : seuls les deux extrêmes sont testés ; le contrôle du terme fluide est tautologique |
| E2 | codé (da0e209), commité après la correction prescrite | `--exit-caps` (Parquet : `edge_id`, `hour` 0-23, `plafond_uvp_h`) ; exige `--border-flows` ; arêtes admises : `sortie`, `entree_sortie` ; λ_e par graine dans `plafonds_sortie_s<graine>.csv` ; `carry` = true | Verts : sorties de l'heure = min(capacité, λ × plafond) à ≤ 1 véhicule ; cas λ_e < 1 explicite ; identité ; fils. **Tolérance de remplissage en véhicules** (§ 9.3). Non testé : plafond en aval d'un feu |
| E5 | à coder ; coupé s'il n'est pas vert le 7 janv. au soir (§ 5.2) | `--origin-scale` (hour, facteur) : tronçons nés dans le secteur, composition conservée ; N des entrées = arrondi(cible) − départs à l'origine mis à l'échelle | Facteur 1 : identique ; facteur f : arrondi(f × n) par heure ; déterministe par graine |
| E4 | à coder ; coupé s'il n'est pas vert le 10 janv. au soir (ADR-013 p.3) | Lecture de `classe` dans la dynamique, section `[vehicle.pcu]` | Tous uvp = 1 : empreinte identique ; flux 100 % à uvp 2 : sorties de l'heure divisées par 2 à ≤ 1 % ; mélange moitié 1, moitié 2 : capacité / 1,5 ; stock d'une file de bus = stock / 2 ; conservation par classe |

Jamais coupés : E6, E1, E3, E3b (ADR-012 A et décision 3), E2 (existe). Le défaut de `ExitCaps` du mode sous-réseau (P4-R-exitcaps) ne touche pas ce protocole : `--frozen-zone` n'y est pas utilisé.

### 9.2 E1 : cible du test de vérité à capacité réduite (remplace « Webster à φ = 0,3 » de la v2)
Ce paragraphe est l'ajout daté demandé par V3_moteur_validation_v1 § 3 ; il doit être signé avant tout run à φ < 1. Le critère de la v2 (retard(C0) ≤ 1,05 × minimum à φ = 0,3) était mal posé : la formule complète de Webster donne elle-même 1,07 à 1,09 à φ = 0,3 (recalculé par le validator). Il est abandonné à φ < 1 et remplacé par :
- **(a)** φ = 1 : test t2 existant, inchangé (vérité du modèle face à Webster dans son domaine) ;
- **(b)** φ ∈ {0,15 ; 0,30 ; 1} : vérité du code. Retard moyen du moteur = retard d'une **référence discrète indépendante** qui applique la règle écrite et conserve s × g par cycle, sur les **mêmes listes d'arrivées**, pour chaque cycle de la grille (30 à 120 s, pas de 2 s) et pour C0, Y ∈ {0,5 ; 0,6 ; 0,7}, 30 graines, **à 1e-9 s près** (retard, instants, débits horaires). S'y ajoute le débit au feu saturé compté sur un nombre entier de cycles : \|sorties − N × s × g\| < 1 véhicule (`e1_debit_sature_sur_un_nombre_entier_de_cycles`, vert, lève R-E1-2) ;
- **(c)** φ < 1 : écart moteur − formule complète de Webster, à C0 et à l'optimum numérique de la formule, et décalage de l'optimum, **publiés comme limite, sans seuil**. Tableau à régénérer avec le moteur corrigé. Valeurs du moteur avant correctif (E1_webster_capacite_reduite_v2 § 2) : à φ < 1, +0,9 à +17 s, optimum plus long de 6 à 42 s ; à φ = 0,3, optimum à 60, 86, 102 s contre 54, 68, 92 s pour la formule.

État au 1er janv. : (b) rouge (53 cas sur 423), cause = MOTEUR-R1 ; non commité. Condition : (b) vert et commité (§ 9.0). Réserve E1-R1 : non bloquante pour le gel candidat une fois (b) vert ; **bloquante pour la porte de 4.1**, avec S10-R1 (à φ < 1, l'AG retrouve l'optimum du moteur, pas celui de Webster).

### 9.3 E2 : tolérance du test de remplissage, en véhicules (correction après échec, déclarée)
Le critère de la v2 (« l'arête amont se remplit à t = stock / (arrivée − plafond) à ±1 pas ») était mal posé en véhicules entiers ; il a échoué sur deux cas (−1,1 s et +1,2 s), sans défaut du moteur (V3_moteur_validation_v1 § 4). Critère en vigueur, dérivé par le validator **après** l'échec et inscrit comme tel au DEC-log, l'échec d'origine étant conservé :
- instant de remplissage : \|t − t_prédit\| ≤ dt + 1 / (a − P), a = arrivée et P = plafond en véhicules par seconde ;
- fenêtre « avant » arrêtée au dernier pas où la file ≤ stockage − ⌈a × dt⌉ ;
- débits à ±1 véhicule (inchangé).
Aucune autre tolérance n'a changé.

### 9.4 Pipeline

| # | Pipeline | Agent | Test |
|---|---|---|---|
| P1 | `voies_generales.py` (A0, Paris entier) | data-engineer | cas de S7 (`busway:left=lane`, sens unique, `:backward`) ; 10 ways relus par le validator |
| P2 | `offre_v3.py` (A1 à A4) ; population en paramètre (défaut : calage seul) ; écrit le fichier de `--sim-overrides` (`surcharges_v3.parquet` : `edge_id`, `lanes`, `capacity_factor`) et celui de `--virtual-loops` (`boucles_v3.parquet`) | calibration-scientist | nuage synthétique à capacité et k_crit connus ; série censurée ; signature nocturne ; descente avec bifurcation, convergence, longueur ; plafond φ = 1 ; Kaplan-Meier contre un exemple calculé à la main ; fusions ; série de bordure ignorée par défaut ; conversion par 1 / ū (§ 3.2 pt 8) ; étanchéité |
| P3 | `sorties_v3.py` (B) ; colonne `plafond_uvp_h`, heures 6 à 20 | calibration-scientist | p, q̃ et replis ; plafond ≤ C_e ; fichier accepté par `exit_caps::build` ; conversion si D est coupé ; étanchéité |
| P4 | `entrees_v3.py` (C, § 5.2 à 5.5 et § 5.7) | calibration-scientist | flux connus retrouvés sans bruit ; borne b_e active ; entrée limitée par la capacité ; cellule contrainte ; entrée non identifiée ; flux prévu = flux injecté ; cas E5 coupé ; garde-fou : entrée signalée haute, basse, largeur non évaluable, chaque verdict sur un cas construit ; validation croisée ; étanchéité |
| P5 | `calib_report` : épingles v3 dans `go_motifs_sensibilite`, section « Vraisemblance v3 », lecture de `virtual_loops.parquet` et de `part_pleine`, mentions du § 11.3 | calibration-scientist | un run v2 garde son classement actuel ; un run sans une épingle v3 est classé SENSIBILITÉ |
| P6 | `offre_tenues.py` (§ 10.4), à verrou, agrégats seulement | calibration-scientist écrit, validator exécute | refuse si sa sortie existe ; refuse hors commit de gel final ; refuse si les tenues liées ne sont pas 13 ; sur données synthétiques, aucune sortie ne porte d'identifiant de série |
| P7 | `params_json` : export de `[vehicle.pcu]` | calibration-scientist | aller-retour TOML → JSON |

## 10. Ordre, passes, gel, vérification

### 10.1 Ordre
1. Méthode v3 (ce document) signée par le validator, commitée. Toutes les décisions de PM sont déjà prises (ADR-013, 1er janv.).
2. **Préalable moteur du § 9.0** (MOTEUR-R1) fait et commité. P1 à P4 codés et testés sur données synthétiques. Aucun estimateur sur données réelles avant le point 4.
3. **`--border-only` a priori (E6)** : P, incidence, **ū** (uvp du § 6, proposées dans `docs/params_proposal.toml`, commit cité). `--signals-audit` pour les γ_e. Contrôle des empreintes a priori de S6.
4. A0, A1 à A4 sur J, ū connu. Rapport `S11_offre_v3_v1.md`. Le validator recalcule 5 séries à la main. **AUD-R4 ne bloque pas ce point** (requalifiée, S10_validation_v2).
5. B. Même rapport.
6. C (§ 5.2 à 5.5 ; E5 vert avant ce point, sinon source interne à l'a priori), garde-fou, sensibilité de calcul du § 5.7. Rapport `S12_entrees_v3_v1.md`.
7. **Recopie unique des constantes** par PM dans le fichier de paramètres verrouillé, à partir de `docs/params_proposal.toml` (§ 12.3), après la date de coupe d'E4 (10 janv. au soir) et avant le gel candidat. Elles portent l'étiquette « calé dans l'échantillon ». **Ce fichier n'est plus modifié ensuite**, ni après le gel candidat, ni après le gel final, ni après la lecture des stations tenues.
8. **Gel candidat** : ajout daté au protocole, SHA-256 complets. Conditions :
   - contrôle de ū (§ 6) ; état de D arrêté ; conversion par 1 / ū faite si D est coupé ;
   - T3bis vert ; V3d vert avec toutes les options v3 actives ensemble (R-E3-3) ;
   - **AUD-R4 levée par le validator** : occupation critique du modèle à la boucle, ĉ_g × τ_g / 3 600, entre 10 et 18 %, ou écart justifié. Le rapport écrit que cette levée est acquise **par construction de l'équation de mesure** (τ et ĉ viennent tous deux des données ; la dynamique du moteur n'est pas changée), ce qui suppose T3bis vert ;
   - S7-R fermée (absorbée par A, ADR-012).
9. Passes (§ 10.2), gel final (§ 10.3), vérification sur stations tenues (§ 10.4), puis run GO et `calib_report --go-secteur`, une seule fois.

### 10.2 Passes : déterministes, santé du moteur seulement (ADR-013 p.5)
- A, B, C sont des estimateurs fermés : aucune boucle de réglage entre la simulation et eux.
- Passe 1 = configuration candidate. **Si elle tient V3a à V3d, elle est la configuration du GO**, quels que soient R, FA, J et NF.
- Une passe corrective n'est ouverte que si **V3a, V3b ou V3c** échoue (le moteur perd des véhicules ou se bloque). Au plus **2 passes correctives**, dans cet ordre fixe :
  1. un défaut de code prouvé par un test de vérité qui échoue (test existant ou test ajouté pour le défaut) : **L1**, correction du code, méthode inchangée, nouvelle passe ;
  2. sinon, si V3b ou V3c échoue : **L2**, `--no-block-box` (option existante), nouvelle passe ;
  3. sinon (V3a échoue sans défaut prouvé, ou L2 déjà actif) : arrêt.
- Si V3d échoue seul (déterminisme), aucune passe corrective n'est ouverte : ce n'est ni un blocage ni une perte de véhicules. Arrêt, PM tranche.
- L2, une fois activé, le reste. Une passe L1 peut suivre une passe L2 seulement si un défaut est prouvé.
- **Configuration du GO = la première passe qui tient V3a à V3d.** Si aucune ne tient au bout de 3 passes, ou au jeudi 14 janv. à 18 h : pas de run GO v3 ; le rapport le dit et renvoie au GO v2 (NO-GO signé) ; PM tranche.
- Chaque passe : cause écrite, ajout daté signé par le validator AVANT le run, fiche dans `docs/EXPERIENCES.md`. Toutes les passes sont publiées.
- `calib_report --go-secteur` n'est lancé sur aucune passe.
- Les anciens leviers L3 (capacités à la borne haute de l'IC), L4 (sorties sans règle de classe) et L5 (bornes de C à [0,5 ; 2]) sont des sensibilités (§ 13) ; aucune n'est promue.

### 10.3 Gelé avant le run de GO (SHA-256 complets, ajout « Gel v3 »)
Commit du code (correctif MOTEUR-R1 compris) ; binaire ; **nouvelle empreinte de référence de S2_go, et l'ancienne** ; fichier de paramètres verrouillé et `params.json` ; `docs/params_proposal.toml` ; `network_paris_v12c_v3` (`d09e7638…`) ; `voies_generales_v1.parquet` ; `offre_v3_series.parquet`, `offre_v3_classes.json` (ū compris), `offre_v3_aretes.parquet` ; `surcharges_v3.parquet` ; `sorties_v3.parquet` ; `bordure_magenta_v4.parquet` ; `origines_v3.parquet` ; `boucles_v3.parquet` ; `incidence.parquet` ; demande `provisional_couches_v2` (`c52027fd…`) ; plans `feux_secteur_refA_v3` (`8c968984…`) ; `secteur_magenta_simule_v1`, `secteur_magenta_score_v1`, `sensor_edges_v4`, `doublons_k3_paires_v4` ; appariement BD TOPO et fichier BD TOPO du garde-fou ; empreinte du fichier de splits (`0f93cc6a…c8b4`, telle qu'enregistrée par `splits_guard.provenance`) ; fichiers a priori de bordure et flux d'équilibre (S6 § 2) ; liste des séries-heures imposées par B ; liste des cellules d'entrée écrêtées (§ 5.2) ; état de D et d'E5 ; numéro de la passe retenue et état de L2 ; absence de `--border-k`. `calib_report` épingle ces empreintes ; tout run qui en diffère est classé SENSIBILITÉ.

### 10.4 Vérification sur les stations tenues à l'écart (ADR-013 p.7)
- **Condition écrite avant la lecture (ADR-013 p.7) : aucune constante ni méthode ne change après cette lecture ; le résultat n'est que rapporté (succès ou réserve).** Rien n'est réestimé, aucune donnée tenue n'entre dans le calage, aucune passe n'est ouverte, aucun fichier gelé n'est modifié, quel que soit le résultat.
- **Quand** : après le commit de gel final, avant le run GO. **Une fois** : `offre_tenues.py` écrit `results/calibration/v3_tenues_offre.json` et refuse de tourner si le fichier existe. Exécutée par le validator ; inscrite dans `docs/EXPERIENCES.md`.
- **Lu** : stations de T_offre (§ 1), jours de calage seulement, colonnes `q`, `k`, `usable`. Aucune sortie de simulation. Les 13 tenues liées, la tenue du secteur et les 12 hors score ne sont pas lues.
- **Calculé** : A1 sur chaque série tenue, en mémoire ; puis, avec les règles, groupes et fusions des § 3.3, 3.4 et 4.2 : ĉ_g^T, τ_g^T, ρ_g^T.
- **Écrit : des moyennes et agrégats par groupe seulement** (n, événements, ĉ_g^T, τ_g^T, ρ_g^T, IC bootstrap, rapport à la valeur calée, verdict). **Jamais une ligne par série tenue**, ni dans le fichier, ni dans un journal.
- **Test, une constante à la fois, même règle pour les trois** : valeur tenue / valeur calée ∈ [0,80 ; 1,25], pour chaque groupe identifié au calage et évaluable chez les tenues. Groupe non évaluable : test regroupé sur la médiane des rapports à la valeur du groupe. Rien d'évaluable : « non évaluable », qui n'est pas un succès.
- **Étiquettes qui en résultent**, écrites **seulement** dans `docs/params_proposal.toml` et en tête du rapport GO : ĉ_g, τ_g, ρ_g portent « vérifié hors échantillon », « échec hors échantillon » ou « non évaluable ». μ̂, r̄, ρ_h, π_{g,h}, δ̂ portent toujours « calé dans l'échantillon, non vérifié hors échantillon ». Le fichier verrouillé garde l'étiquette du pt 7.
- **Si un test échoue** : le run GO a lieu sur la configuration gelée. Échec de ĉ_g : première ligne du rapport « offre de classe non vérifiée hors échantillon », et réserve bloquante pour la tâche 4.1. Échec de τ_g : les états simulés sont publiés avec cette mention. Échec de ρ_g : la règle de classe de B est publiée avec cette mention.
- **Irréversible** : toute réestimation de l'offre après cette lecture rend les stations tenues non indépendantes pour l'offre, jusqu'à l'étape 7 comprise.
- Ne couvre pas : les capacités par série, π_{g,h}, C, les états simulés. Leur preuve hors échantillon reste l'étape 7.

### 10.5 Ce qui est transféré à Concorde-Opéra (ADR-008 décision 2 ; S10-R4, bloquante pour l'étape 7, pas pour le GO ; ADR-013 p.8)
Proposition datée du 1er janv., écrite avant tout calcul, à fixer par ADR avant l'étape 7. Aucune étape du GO v3 n'en dépend.
- **Figé, transféré tel quel** : s₀, uvp, l_eff, `jam_spacing_m` ; ĉ_g, τ_g, ρ_g, π_{g,h} ; toutes les constantes du § 8 ; μ̂. **Transférer μ̂ est une hypothèse** : elle suppose que le déficit de l'a priori est le même dans l'espace ; étiquetée ainsi.
- **Recalculé par formule, sans ajustement** : φ_g = ū × ĉ_g / (s₀ × γ̄_g) avec le γ̄_g et le ū du secteur de transfert.
- **Non transféré** : les capacités par série (toutes les arêtes reçoivent la règle de classe) ; δ_e (= 1) ; δ_I (= 1).
- **Données locales, au même titre que la bordure de Magenta** : flux des entrées observées du secteur de transfert et profil ρ_h qui en découle ; plafond de ses sorties observées.
- Une variante « méthode rejouée » (A2 et C refaits sur les séries de Concorde-Opéra) serait un recalage : elle ne peut pas porter le nom de transfert.
- La validation temporelle de l'étape 7 est affaiblie par C : mêmes séries, jours voisins d'une moyenne ajustée. À écrire dans le rapport de l'étape 7.

## 11. Circularités, degrés de liberté, mentions obligatoires

### 11.1 Circularités
| Circularité | Effet | Traitement |
|---|---|---|
| C ajuste les entrées sur les comptages des 27 séries du GO | Somme horaire ajustée presque par construction ; GEH dans l'échantillon | Mention n° 1 du § 11.3 ; ≤ 34 inconnues bornées contre 351 cellules ; profil tiré de la bordure ; validation croisée publiée ; garde-fou du § 5.5 ; étape 7 |
| B plafonne la sortie 21185 avec le débit de la série notée 4980 | Débit simulé ≤ observé aux heures saturées ; double emploi avec A | Séries-heures listées avant le run ; critères publiés avec et sans ; verdict sur 27 |
| A donne à chaque série notée sa propre capacité | Le débit simulé ne dépasse plus le maximum observé de la série | Dit ; ne garantit rien sur le niveau moyen |
| A (capacité et τ) contre les états | En régime fluide, k simulé = τ × débit : la frontière à 15 % est bien placée dès que le débit l'est. L'occupation critique du modèle est une propriété de l'équation de mesure, pas du moteur | τ par groupe ; R30 et FA30 publiés à part ; états en information seulement |
| Plans de référence tirés des débits de calage | γ_e dépend faiblement des débits observés | Déjà déclaré (S2_offre_v1) |
| Passes | Aucune : la sélection ne lit aucune observation | § 10.2 |

### 11.2 Degrés de liberté
| Bloc | Inconnues | Observations |
|---|---|---|
| A, par série | 1 donnée (c_s) ; k_crit, τ_s, ρ_s pour diagnostic | ≥ 200 heures, environ 1 400 nominales |
| A, groupes | ĉ_g et τ_g : 3 + 3 (2 + 2 si G3 fusionne) | estimables, calage seul : 83, 92, 29 avant A0 et exclusions (§ 3.3) |
| B, observée | 0 (report) | ≤ 62 jours par heure, 1 sortie |
| B, classe | π_{g,h} : 15 heures par groupe ; ρ_g : 1 par groupe | même population que A |
| C | μ, ≤ 32 δ_e, δ_I ; ρ_h reporté | 27 × 13 = 351 cellules de jour moyen |
| D | 0 | sans objet |
| Vraisemblance | 0 | 24 × 5 = 120 cellules ; 6 147 heures-capteurs-jours (S5 l. 17) |
| GO | 0 | 27 × 5 cellules pour la somme ; 27 × 5 × 62 nominales pour le GEH |

### 11.3 Mentions obligatoires en tête du rapport GO v3 (générées par `calib_report`)
1. Le GO v3 est un test **dans l'échantillon** : entrées, capacités et sorties sont calées sur les séries et les jours qui servent aux critères. Il montre que le moteur porte une configuration calée (pas de blocage, propagation, états), pas qu'il prévoit.
2. Étiquette de chaque constante calée et résultat de la vérification sur stations tenues (§ 10.4) : succès ou réserve, rien d'autre.
3. Un φ sous 0,44 est un produit (voies, frictions, vert réel, aval), pas un débit de saturation.
4. l_eff = 5,5 m est une hypothèse d'auteurs.
5. Les itinéraires sont ceux du GO v2, affectés avec les anciennes capacités.
6. Séries-heures imposées par B, et les deux calculs.
7. Simulation d'un jour moyen ; états simulés classés sur la moyenne des graines.
8. L'incertitude sur la demande n'est pas couverte (ADR-010 p.42).
9. Décisions d'ADR-013 appliquées ; état de D (E4) et d'E5 ; conversion par 1 / ū si D est coupé.
10. Garde-fou de C : entrées signalées, verdicts, part du flux (§ 5.5) ; μ̂ et la part des cellules où le plafond mord (§ 5.3).
11. Entrées observées écrêtées par la capacité de classe (§ 5.2).
12. Moteur : ancienne et nouvelle empreintes de S2_go (MOTEUR-R1) ; limite à capacité réduite (§ 9.2 c) ; `part_pleine` (R-E3-1) ; dépendance à l'ordre des nœuds (R-E3-4) ; plafond en aval d'un feu non testé.

## 12. Garde-fous, sources, constantes à proposer

### 12.1 Garde-fous
| Grandeur | Garde-fou | Effet | Source |
|---|---|---|---|
| φ_e, φ_g | ≤ 1 | plafond | 1 800 uvpd/h, Certu p.158 (lu par S7) ; ADR-013 p.1 ; borne protocolaire : Paris mesure jusqu'à 1 906 (Cerema C p.34-35) |
| φ_g | ≥ 0,44 | alerte, valeur gardée, variante publiée | Cerema A p.4, B p.35 (lus par S7) ; ADR-013 p.1 |
| ĉ_g | repère 357 à 395 | publié, sans effet, **non comparable directement** (capacité de diagramme de réseau, unité ambiguë) | Natterer et al., § 4, tableau 4 (lu, S10_sources) |
| k_crit médian par groupe | 10 à 25 % | alerte | 11,6 à 14,3 % = 21 à 26 véh/km/voie (zone 1 seulement) × 5,5 m, calcul du projet ; 15 à 21 % : S2_offre_v1 |
| occupation critique du modèle à la boucle | 10 à 18 % | condition de levée d'AUD-R4 | PORTE1-R2 |
| v_b,g | 5 à 30 km/h | alerte | non sourcé |
| réduction de classe de B | ≤ 10 % | alerte | Cerema A p.2, B p.32 (lus par S7) |
| μ̂ | 0,5 à 2,5 | alerte | non sourcé |
| δ_e | 0,70 à 1,30 et capacité | borne | règle interne (ROADMAP l. 101) |
| R_e, R_{e,h} | > 2 ou < 0,5 | signalement et contrôle de vraisemblance, sans effet sur le calcul | ADR-013 p.6 |

### 12.2 État des sources (d'après S10_sources_v1 et S7_sources_saturation_v1)
| Point | État |
|---|---|
| l_eff = 5,5 m | lu : hypothèse des auteurs (Natterer et al., § 2.2), prépublication |
| Densité critique 21 à 26 | lu : zone 1 seulement ; « 12 à 14 % » est un calcul du projet |
| Seuils 15 / 30 / 50 % | lus et confirmés : notice de la Ville, 7 juin 2019, p. 3 |
| Position des stations | lue et confirmée : notice, p. 1, § 1.2 ; aucune distance |
| TAG M3.1 | **non lu, aucune valeur citable** |
| Borne ±30 % | **aucune source publiée** ; règle interne, amendée par ADR-013 p.6 pour le niveau |
| uvp de l'utilitaire léger | **non trouvé** |
| Largeur de voie 2,50 à 3,50 m | lu par S7 : Certu D p.77 (copie tierce) ; aucun abattement chiffré |
| `largeur_de_chaussee` (BD TOPO) | champ présent dans le fichier brut ; **définition non relue, à sourcer** |
| Kaplan et Meier (1958) ; Brilon, Geistefeldt et Regler (2005) ; Cassidy (1998) | références confirmées, textes non lus ; usage de Kaplan-Meier pour la capacité contesté par deux prépublications non lues |
| `jam_spacing_m` = 7,5 m | convention MATSim, non vérifiée |
| Cerema, Certu (pages) | lus par S7, citations exactes non relevées ; guide Certu sur copie tierce |
| HCM | non ouvert ; aucune valeur du HCM n'est utilisée |

### 12.3 À proposer dans `docs/params_proposal.toml` (PM recopie une fois, § 10.1 pt 7)
- `[vehicle.pcu]` : car, taxi = 1,0 ; van = 1,0 (non sourcé) ; hgv, bus = 2,0 ; motorcycle = 0,5 (ADR-013 p.4). Proposé au pt 3 (ū en dépend) ; recopié au pt 7 si D est actif.
- `[offre_v3]` : ĉ_g, φ_g, τ_g par groupe, avec IC, effectifs, empreinte de `offre_v3_classes.json`, commit de la méthode. Proposés à la fin du pt 6, étiquetés « calé dans l'échantillon ». **L'étiquette du § 10.4 est ajoutée dans la proposition seulement, après la lecture des tenues.**
- `[sorties_v3]` : ρ_g ; π_{g,h} par renvoi au fichier ; « calé dans l'échantillon ».
- `[entrees_v3]` : bornes, poids ; μ̂ et r̄, « calé dans l'échantillon ».
- `vehicle.occupancy_eff_length_m` : inchangé, commentaire « hypothèse d'auteurs ».
- `supply.saturation_flow_vphgpl` : inchangé à 1 800.
- Les φ_e et c_s par série restent dans les fichiers Parquet gelés : ce sont des données par arête.

## 13. Sensibilités déclarées (après le gel final, sans verdict, aucune promue)
- Par calcul, sans run : C « marges seules » (§ 5.7).
- Par post-traitement, sans run : position 20, 40, 80 m ; τ_s ; occupation de file à 1,0 ; 2RM non comptés.
- Par run (16) : capacité +10 % et −10 % ; demande +10 % et −10 % ; B sans règle de classe ; capacités à la borne haute de l'IC ; C à [0,5 ; 2] ; 2RM à 0,3 uvp (ADR-013 p.4) ; sans A0 ; profil sans l'entrée 21615 (S3-3) ; **φ_g écrêté à 0,44 (obligatoire, ADR-013 p.1)** ; sans D ; φ_e ≤ 1 / γ_e ; 1548 traitée en saturante ; **A2 et A3 avec bordure** (N4) ; φ_g normalisé par le γ reconstruit de chaque série.
- Si D est coupé : « sans D » est le principal et n'est pas rejoué ; « 2RM à 0,3 » se réduit au changement de ū dans la conversion (15 runs).

## 14. Calendrier, heures-cœur, risques

Base de coût : un run complet avec affectation statique = 5 min 56 s à 20 fils, soit 2,0 h-cœur au plus (S5_affectation_v1 l. 23).

| Dates | sim-engineer | data-engineer | calibration-scientist | validator |
|---|---|---|---|---|
| 1er - 2 janv. | | lit P1 | | relit cette v3 (N1 à N4, ADR-013, § 9) ; choisit la forme du correctif MOTEUR-R1 |
| 2 - 4 janv. | correctif MOTEUR-R1 ; test (b) vert, commité ; rejeu de S2_go, deux empreintes, effet sur le GO v1 (4 h-cœur) | P1 (< 0,5 h-cœur) | P2 à P4 sur données synthétiques | relance le test (b) ; 10 ways de A0 |
| 5 janv. | `--border-only` a priori, `--signals-audit` (2 h-cœur) | | ū | |
| 6 - 7 janv. | E5 (coupé s'il n'est pas vert le 7 au soir) | appui | A0 à A4, B (< 1 h-cœur) | recalcul de 5 séries |
| 8 janv. | E4 | | C, garde-fou ; propositions de constantes | étanchéité A, B, C |
| 9 - 10 janv. | E4 (coupé s'il n'est pas vert le 10 au soir) | | P5 à P7 | |
| 11 janv. | | | recopie unique par PM ; contrôle de ū ; gel candidat ; passe 1 (2 h-cœur) | lève AUD-R4 ; V3d toutes options ; signe le gel candidat |
| 12 - 14 janv. | L1, L2 si besoin | | passes 2 et 3 (4 h-cœur) | signe chaque ajout avant le run |
| 14 janv. | | | gel final | vérification sur stations tenues (< 0,5 h-cœur) |
| 15 - 16 janv. | | | run GO, `calib_report`, rapport (2 h-cœur) ; sensibilités (32 h-cœur) | |
| 17 - 18 janv. | | | corrections de rédaction | contre-vérification (2 h-cœur) |
| 19 janv. | | | | GO / NO-GO par PM |

Total : 50 h-cœur au plus (4 + 0,5 + 2 + 1 + 2 + 4 + 0,5 + 2 + 32 + 2 ; borne haute : mur × 20 fils). Aucun run ne dépasse 15 min de mur ; une fiche `EXPERIENCES.md` par passe est exigée quand même. Le test de Webster de l'AG à refaire (EXP-023, ADR-013 p.9) est au budget de l'optimizer.

**Dates de coupe.** Préalable moteur (§ 9.0) fait le 4 janv. au soir, sinon le pt 3 et l'estimation glissent jour pour jour. E5 vert le 7 janv. au soir, sinon coupé. E4 vert le 10 janv. au soir, sinon coupé (ADR-013 p.3). Gel candidat au plus tard le 13 janv. ; au-delà, pas de run GO v3 le 19 janv. (PM tranche).

Risques :
1. Le correctif MOTEUR-R1 tarde ou change les chiffres du GO v1 plus qu'attendu : tout le calendrier en dépend.
2. Blocage du secteur une fois les capacités divisées par 3 à 9 (S7 : 888 coincés à s = 800). Seul L2 y répond ; s'il ne suffit pas, il n'y a pas de GO v3.
3. Arêtes plafonnées à φ = 1 : le débit simulé y reste sous l'observé, par construction.
4. Kaplan-Meier non identifié pour un groupe : φ_g = 1. G3 à 29 séries : fusion probable avec G2.
5. C limité : entrées « limitées par la capacité » ou aux bornes ; entrées signalées par le garde-fou.
6. Entrées observées écrêtées par la capacité de classe (N4) : le flux imposé peut rester sous l'observé.
7. Si les boucles sont près des lignes d'arrêt, le milieu de la rue ne reproduira pas les états.
8. Réserves ouvertes qui touchent ce protocole : MOTEUR-R1 (préalable), AUD-R4 (jusqu'au gel candidat), E1-R1 et S10-R1 (porte de 4.1), GO-V-B4 (ce qu'un GO dans l'échantillon prouve), AUD-B2, S10-R4 (étape 7), R-E3-1 à R-E3-4, P4-R-exitcaps (hors de ce protocole).
9. Non traité : vitesses libres, routage itératif dans le secteur (2.7), carrefours à priorité, bus et taxis en voie réservée, variabilité d'un jour à l'autre, population synthétique.

## 15. Décisions de PM : toutes prises, sauf D5

Toutes sont dans `docs/decisions/ADR-013_decisions_methode_v3.md`, **daté du 1er janv. 2027**. À cette date aucun estimateur v3 n'a tourné et aucun run v3 n'existe. Chaque décision précède donc la première étape sur données qu'elle touche.

| Décision (ADR-013) | Réponse | Première étape sur données touchée (§ 10.1) | Date prévue de cette étape | § |
|---|---|---|---|---|
| p.1, D3 : capacité bornée | oui : ≤ théorique, pas de plancher, alerte et variante à 0,44 | pt 4 (A) | 6 janv. | 3.2, 3.3 |
| p.2, D4a : voies réservées retirées | oui | pt 4 (A0) | 6 janv. | 3.0 |
| p.4, D7 : 2RM à 0,5 uvp | oui ; 0,3 en variante | pt 3 (ū) | 5 janv. | 6 |
| p.6, D1 : niveau libre, avec garde-fou | oui | pt 6 (C) | 8 janv. | 5 |
| p.3, D6 : coupe d'E4 au 10 janv. | oui | pt 8 (gel candidat) | 11 janv. | 6, 9 |
| p.5, D4b : 2 passes correctives au plus | oui | pt 9 (passes) | 12 janv. | 10.2 |
| p.7, D2 : lecture unique des tenues | oui, rien ne change après | pt 9 (après le gel final) | 14 janv. | 10.4 |
| p.9, MOTEUR-R1 | correctif avant tout run v3 | pt 2 | 2 - 4 janv. | 9.0 |
| p.8, D5 : transfert à Concorde-Opéra | **plus tard, avant l'étape 7** | aucune étape du GO v3 ; étape 7 | après le 19 janv. | 10.5 |

**Décisions restantes : aucune, hors D5.** Après son échéance, un ADR ne peut plus changer le calcul principal du GO v3 ; il ne peut ouvrir qu'une sensibilité (ADR-013, Conséquences).

Réglés sans décision à prendre, inchangés depuis la v2 : les séries-heures imposées par B restent dans le dénominateur, les deux calculs sont publiés ; le contrôle de vraisemblance est une information ; les itinéraires du GO v2 sont gardés (ADR-010 p.40).

## 16. À contre-vérifier par le validator (ces seuls points)
1. **N1** : § 15 (dates) ; phrase du § 3.3 supprimée ; plus aucune branche « sans décision ».
2. **N2** : § 3.2 pt 8, § 4.3, § 6 : conversion unique par 1 / ū si D est coupé, sans nouveau plafonnement (facteur jusqu'à 1 / ū) ; contrôle de ū au gel candidat.
3. **N3** : § 10.1 pt 7, § 10.4, § 12.3 : une seule recopie, placée après la date de coupe d'E4 et avant le gel candidat ; étiquettes des tenues hors du fichier verrouillé.
4. **N4** : § 1, § 3.2 (tête et pt 11), § 3.3, § 3.4, § 4.2 : calage seul ; conséquence sur les entrées observées (§ 5.2) ; sensibilité « avec bordure » (§ 13).
5. **ADR-013** : p.1 (§ 3.3), p.2 (§ 3.0), p.3 (§ 6), p.4 (§ 6), p.5 (§ 10.2), p.6 (§ 5.5, règle du contrôle de vraisemblance), p.7 (§ 10.4, condition en tête), p.8 (§ 10.5), p.9 (§ 9.0).
6. **Précisions de cette version, non demandées mot pour mot** : date de coupe d'E5 au 7 janv., avant C (§ 5.2) ; signalement du garde-fou étendu au rapport horaire, seuil P ≥ 25 véh/h (§ 5.5) ; `L_VOIE_MIN` = 2,50 m et largeur par sens = largeur / 2 hors sens unique (§ 5.5) ; pas de passe corrective si V3d échoue seul (§ 10.2) ; C « marges seules » en sensibilité de calcul sans run (§ 5.7) ; heures 6 à 20 du fichier des plafonds (§ 4.3) ; D5 après le run GO, contre la lettre de N1 (tête du document).
7. **§ 9** : colonnes et options relevées dans le code (`main.rs`, `loops.rs`, `exit_caps.rs`, `network.rs`, `border.rs`) ; cible (a) à (c) d'E1 ; tolérance d'E2 ; réserves R-E3-1 à R-E3-4.
8. Réserves de S10_validation_v2 : Natterer (§ 3.3, § 12.1), μ̂ de C1 (§ 5.3), AUD-R4 (§ 10.1 pt 8), hypothèse du transfert de μ̂ (§ 10.5).
9. Non vérifié ici : pages des sources ; définition du champ `largeur_de_chaussee` ; forme finale du correctif MOTEUR-R1 (non encore choisie à l'heure de ce document) ; partage calage / bordure des 25 séries estimables du secteur ; contenu du GO v2 (interdit) ; SHA du fichier de splits (cité d'après les rapports antérieurs).

---
**Signature (1er janv. 2027).** Méthode SIGNÉE AVEC RÉSERVES par le validator, sans bloquant (`S10_validation_v3.md`), avant tout calcul du protocole v3 sur données. Décisions de PM : ADR-013 (1er janv. 2027).
**Correction de rédaction R1 (sans nouvelle relecture, règle 15)** : au § 9.0, la reprise du test de Webster de l'AG (EXP-023) avec le moteur corrigé est un préalable à toute OPTIMISATION, pas aux runs v3 (ADR-013 p.9). Les préalables aux runs v3 sont : correctif MOTEUR-R1 appliqué, test de référence vert et commité, ancienne et nouvelle empreintes de S2_go consignées.
**Réserves à tenir (S10_validation_v3)** : R2, le correctif modifie aussi la référence du test (règle choisie seulement, diff publié, tous les tests E relancés) ; R3, si l'ADR sur D5 s'écarte du § 10.5, le transfert est publié selon les deux règles ; R4, définition du champ de largeur de chaussée à sourcer avant C ; R5, part du flux observé écrêtée aux entrées en tête du rapport GO.

---
**Ajout daté du 2 janv. 2027, avant toute estimation sur données** (suite de `V3_pipeline_validation_v1.md` : REFUSÉ pour le démarrage de A, deux bloquants ; code de P2 et P3 conforme).
1. **ū (§ 6), règle du validator reprise mot pour mot (U-B2 ; remplace la lecture du DEC-log du 1er janv.)** :
   - ū = Σ_c uvp_c × N_c ÷ Σ_c N_c, avec N_c = Σ n sur les lignes de `incidence.parquet` du run `--border-only` a priori de classe c, **toutes sources** (edge_id d'entrée et « interne »), toutes arêtes, toutes heures de passage, **h_entree ∈ {6, …, 19} bornes incluses**, sommé sur les 10 graines du GO (rapport des sommes, égal au rapport des moyennes de graines ; pas la moyenne des rapports par graine).
   - uvp_c : table du § 6 (car, taxi, van 1,0 ; hgv, bus 2,0 ; motorcycle 0,5), celles de la proposition commitée citée au § 10.1 pt 3. Une classe de l'incidence absente de la table (dont « sans_classe ») : arrêt, jamais un défaut à 1. La demande `provisional_couches_v2` (empreinte c52027fd…) a exactement les 6 classes de la table.
   - Sens : chaque tronçon pèse le nombre d'arêtes du secteur qu'il parcourt, donc ū est la composition des passages sur les arêtes du secteur, la grandeur que voit une boucle quand elle compte des véhicules mélangés. C'est la seule moyenne « des tronçons » que l'incidence donne directement.
   - Écrits dans `offre_v3_classes.json` : ū à 1e-12, N_c par classe, empreinte de l'incidence, commit de la proposition des uvp. Publié à côté, sans usage : la variante « un tronçon une fois » restreinte aux tronçons de bordure (lignes `edge_id` = `source`).
2. **A0 (§ 3.0), voies à contresens (A0-B1)** : décision du 2 janv., prise avant A : corriger, dans l'esprit d'ADR-013 p.2 (les voies réservées sont retirées du nombre de voies). Règle écrite avant le calcul : Sur une arête d'un way à sens unique, les voies du sens opposé ne sont pas des voies de l'arête. Si le `lanes` du réseau égale le `lanes` total du way dans OSM, et que le way porte `lanes:forward` < `lanes` ou `lanes:backward` ≥ 1, le nombre de voies de départ devient `lanes:forward` s'il est étiqueté, sinon `lanes` − `lanes:backward` (sens lus dans le sens de circulation de l'arête). La règle a_bas s'applique ensuite, inchangée, aux voies réservées du sens de l'arête ; jamais sous 1. Si le `lanes` du réseau n'égale pas le total du way (voies venues d'une autre source), l'arête reste inchangée et elle est comptée à part. Fichier : `voies_generales_v2.parquet` (le v1 est gardé) ; extrait OSM inchangé. Le fichier corrigé repasse par le validator, seul, avant A.
3. Réserves non bloquantes de cette relecture : `docs/RESERVES.md` (V3P-R).
