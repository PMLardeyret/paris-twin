# S10 : projet d'ajout daté au protocole v3, entrées (ENT-B1, ENT-B2), v1

2 janv. 2027, calibration-scientist. **Projet, à signer par PM avant le calcul des entrées (C).** Répond à `V3_entrees_validation_v1.md` § 3 et § 4 (B1, B2). Conception seule : aucun code, aucun calcul sur données, aucun comptage ni bilan lu. Lus : protocole v3 signé (§ 5, 8, 9.1), `S10_sources_largeur_v1.md`, en-tête de `origin_scale.rs`, règle d'injection de `border.rs`, ADR-013 p.6, DEC-log du 2 janv. Le texte sous le trait se recopie tel quel à la fin de `S10_protocole_go_v3_v3.md`.

---
**Ajout daté du 2 janv. 2027, avant le calcul des entrées (C)** (suite de `V3_entrees_validation_v1.md` : REFUSÉ pour le démarrage de C, bloquants B1 et B2 ; code de P4 conforme au texte, moteur conforme au § 9.1).

**1. Flux d'une entrée listée (§ 5.2 et 5.3 ; B1). Définition unique. Elle remplace x = μ ρ_h δ_e P.**
- Notations, par entrée e et heure h, moyenne des 10 graines a priori : R = réserve ; O = départs à l'origine sur l'arête d'entrée ; P = R + O. F_h = facteur de la source interne : F_h = μ ρ_h δ_I si E5 est actif, F_h = 1 si E5 est coupé. O′ = F_h × O (départs à l'origine mis à l'échelle).
- Règle : la réserve prend le facteur de l'entrée ; les départs à l'origine prennent F_h.
- Entrée non observée (32) : **x = μ ρ_h δ_e R + F_h O**. E5 actif : x = μ ρ_h (δ_e R + δ_I O). E5 coupé : x = μ ρ_h δ_e R + O. Réserve = x − O′ = μ ρ_h δ_e R dans les deux cas.
- Entrée observée (6) : x = C = min(M, Q_e), inchangé. **Réserve = C − O′**, soit C − μ ρ_h δ_I O si E5 est actif et C − O si E5 est coupé. Jamais C × R ÷ P.
- Prévision : ŷ = f + μ Σ_{e∈A} δ_e U_{s,e,h} + terme interne. U est inchangé : l'incidence de source e ne porte que la réserve. Terme interne inchangé : μ δ_I U_{s,I,h} si E5 est actif ; incidence interne à l'a priori si E5 est coupé.
- Le moteur ne change pas. Il lit le total x, retire O′, puis tire N = arrondi(x) − O′ dans la réserve (§ 9.1). Avec cette définition, N est la réserve prévue, à l'arrondi entier du moteur près.
- Contrôle sur le cas du validator (R = 100, O = 20, μ ρ = 1,2, δ_e = 1,1, δ_I = 0,9, C = 150 ; refait à la main ici). E5 actif : x = 132 + 21,6 = 153,6 ; O′ = 21,6 ; réserve injectée 132 ; prévue 1,2 × 1,1 × 100 = 132 ; écart 0 (4,8 avant). E5 coupé : x = 132 + 20 = 152 ; O′ = 20 ; injectée 132 ; prévue 132 ; écart 0 (6,4 avant). Observée, E5 actif : injectée 150 − 21,6 = 128,4 ; prévue C − O′ = 128,4 ; écart 0 (3,4 avant). Observée, E5 coupé : 130 des deux côtés.

Ce que cette définition change, ligne par ligne :
- **Terme f des entrées observées.** f_{s,h} = Σ_{e∈O} Σ_{h_entrée} ((C − F O) ÷ R) × n_s(e, h_entrée, h), C, F, O et R pris à h_entrée. E5 coupé : f reste un terme connu. E5 actif : f = f⁰ − μ δ_I V, avec f⁰ = Σ (C ÷ R) × n_s et V = Σ ρ_{h_entrée} (O ÷ R) × n_s. La colonne de δ_I devient μ (U_I − V). C1 reste linéaire en μ (δ = 1), C2 reste linéaire en δ (μ̂ fixé).
- **b_e.** b_e = min(1,30 ; min sur h ∈ 6..19 à R > 0 de (Q_e − F_h^max O) ÷ (μ̂ ρ_h R)), jamais sous 0. F_h^max = 1,30 μ̂ ρ_h si E5 est actif (borne haute de δ_I, `C_DELTA`), 1 si E5 est coupé. Raison : b_e est fixé avant δ̂_I ; le pire cas garde des bornes simples et x ≤ Q_e pour tout δ_I admis. Avec O = 0, c'est la formule signée.
- **« Limitée par la capacité ».** Règle inchangée (b_e < 0,70 : δ_e = b_e fixé, listée), avec le nouveau b_e. Si les départs à l'origine seuls dépassent Q_e à une heure, b_e = 0 : réserve nulle sur la fenêtre, entrée listée à part (« origine seule au-dessus de Q_e »).
- **Part publiée en C1** : cellules où x > Q_e à δ = 1. E5 actif : x = μ̂ ρ_h P, inchangé. E5 coupé : x = μ̂ ρ_h R + O.
- **x ≤ Q_e** : tient par b_e, sauf sur les cellules « origine seule au-dessus de Q_e », listées.
- **« Le flux prévu est le flux injecté »** devient : vrai pour le total de l'entrée et pour chacune de ses deux parts (réserve, départs à l'origine), en moyenne des graines, à l'arrondi entier du moteur près, hors cellules listées ci-dessous.
- **R_e et R_{e,h} (§ 5.5).** Définitions gardées, avec le nouveau x : R_e = Σ x ÷ Σ P ; R_{e,h} = x ÷ P. L'égalité R_{e,h} = μ̂ ρ_h δ̂_e ne tient plus ; R_{e,h} = (μ̂ ρ_h δ̂_e R + F_h O) ÷ P. Seuils 2 et 0,5, heures 7 à 19, P ≥ 25 véh/h : inchangés. Publié à côté, sans signalement : le rapport de la réserve seule, μ̂ ρ_h δ̂_e. Source interne : inchangée (F_h).
- **T_largeur, T_classe** : mêmes inégalités, avec le nouveau x (tout ce qui circule sur l'arête : réserve et départs à l'origine). **T_apriori** : sur P, inchangé.
- **« Marges seules » (§ 5.7).** x = m_e R + O ; entrée observée : réserve = C − O ; 0,70 ≤ m_e ≤ min(1,30 ; min sur h à R > 0 de (Q_e − O) ÷ R), jamais sous 0. Le reste du § 5.7 est inchangé.
- **Fichiers écrits pour le moteur.** Colonnes inchangées. `bordure_magenta_v4` : lignes `estime_C`, `q_obs_vph` = x de cette définition (total de l'entrée) ; lignes `observe`, `q_obs_vph` = M, inchangé. `origines_v3` : inchangé (`facteur` = μ̂ ρ_h δ̂_I ; 1 si E5 est coupé). Le F_h qui entre dans x est la valeur écrite dans `origines_v3`, la même à l'heure près. Tableau par entrée : R, O, O ÷ P, réserve estimée et x ajoutés.
- **Cellules listées, publiées avec leur écart, sans correction ni seconde passe** : (a) entrée observée où C < O′ (le moteur met la réserve à 0, le modèle la compte négative ; écart O′ − C) ; (b) entrée observée où R = 0 et C − O′ > 0 (non représentée dans f ; le moteur replie sur la réserve de la fenêtre) ; (c) « origine seule au-dessus de Q_e ».
- **Publié en tête de S12, en information** : Σ O ÷ Σ P par entrée et au total, 6 à 19 h (10 bilans a priori). L'écart est corrigé, non publié comme limite : aucun seuil de « négligeable » n'est écrit.
- Les départs à l'origine sur une arête d'entrée figurent dans x_e et dans la source interne : les deux ne se somment jamais.

Inchangé : résidu, cellules contraintes, C1 puis C2 en une passe, solveur et tolérance ; bornes [0,70 ; 1,30] et poids 0,30 ; profil ρ_h (C et P sont des totaux) ; U ; règle de non-identification, dénominateur Σ ρ_h P compris ; δ = min(1, b_e) des entrées non identifiées ; toutes les constantes du § 8 ; verdicts et absence d'effet du garde-fou ; § 9.1 (E5) ; décision D1 d'ADR-013 p.6.

**2. Largeur de chaussée (§ 5.5 ; B2, réserve R4). Source lue. Aucun changement de règle.**
- Source : IGN, « Tronçon de route - Documentation BDTopo (édition de décembre 2026) », https://bdtopoexplorer.ign.fr/troncon_de_route, lue le 2 janv. 2027 (`S10_sources_largeur_v1.md`). Citations : « Représente la largeur de la chaussée, d'accotement à accotement. » ; « En ville, elle représente la largeur mesurée de trottoir à trottoir. » ; « Cette valeur, indicative, a été mesurée ou estimée sur le terrain ou sur orthophotos dans une partie des cas, » puis « et est calculée d'après le nombre de voies dans les cas restants. »
- La règle signée reste applicable telle quelle : plus petite largeur des tronçons `ok`, moitié hors sens unique, n_larg = max(1, ⌊W_e ÷ 2,50⌋), largeur absente ou nulle « non évaluable » (la source donne « 0,0 » aux tronçons fictifs).
- Majorant. De trottoir à trottoir, la largeur couvre toute la chaussée. Elle est donc au moins égale à la largeur offerte à la circulation générale ; n_larg majore le nombre de voies utiles. La source ne dit rien du stationnement, des bandes cyclables ni des couloirs de bus.
- Ce que le test peut conclure : un dépassement (T_largeur en échec ; partie largeur de T_apriori vraie) vaut a fortiori. Ce qu'il ne peut pas conclure : T_largeur tenu n'établit pas que la rue porte le flux ; partie largeur de T_apriori fausse n'exclut pas une rue trop étroite. Dans un verdict « vraisemblable », la preuve positive repose sur T_classe seul.
- Circularité. Quand la largeur est calculée d'après le nombre de voies (celui de BD TOPO, barème non publié), le test compare deux décomptes de voies (OSM après A0, BD TOPO), pas une mesure. La source ne donne ni la part de ces cas ni le moyen de les reconnaître.
- Hors sens unique, la moitié de la largeur est une hypothèse de symétrie : le majorant n'est alors pas garanti par sens.
- **Mention obligatoire, à côté de chaque verdict du § 5.5** : « Largeur BD TOPO : valeur indicative, de trottoir à trottoir en ville (IGN, documentation BD TOPO, tronçon de route, édition de déc. 2026). Elle majore la largeur offerte à la circulation générale ; stationnement, bandes cyclables et couloirs de bus non documentés. Le test de largeur peut infirmer, il ne peut pas confirmer. Origine de la valeur inconnue pour ce tronçon : si elle est calculée d'après le nombre de voies, le test est circulaire. Hors sens unique, partage par moitié supposé. »
- Publication ajoutée, sans effet : le nombre de voies de BD TOPO du tronçon retenu, s'il est dans le fichier brut (non vérifié ici).
- § 12.2, ligne `largeur_de_chaussee` : « lu sur la page web de l'IGN, citations ci-dessus ». Restent en réserve non bloquante : descriptif PDF non lu (pas de numéro de page) ; documentation de déc. 2026 pour un millésime du 2026-09-15 ; unité non écrite sur la page (mètre supposé) ; précision et arrondi non lus.

**3. Tests synthétiques à ajouter à P4 avant C (repasse par le validator, code et tests seulement).**
1. Monde avec `origine` > 0 sur au moins une entrée non observée et une entrée observée, et une entrée témoin à `origine` = 0 ; δ_e ≠ δ_I. E5 actif : μ, δ_e, δ_I retrouvés sans bruit. Même monde, E5 coupé : μ, δ_e retrouvés.
2. Cas du validator en test unitaire : réserves 132, 132 et 128,4 ; l'ancienne formule y échoue de 4,8, 6,4 et 3,4.
3. Prévision refaite à la main sur la réserve injectée : à partir des deux fichiers écrits et des bilans a priori, sans appeler `injecte`, N = max(0, arrondi(min(`q_obs_vph`, Q_e)) − arrondi(`facteur` × O)) ; ŷ reconstruit par N ÷ R × incidence de la réserve, plus `facteur` × incidence interne ; égal à la prévision de l'estimateur par part (réserve, origine) et non au total seul, à l'arrondi près.
4. Entrée observée : f construit sur C − O′, E5 actif et coupé ; colonne de δ_I égale à μ (U_I − V).
5. b_e avec O > 0 : x ≤ Q_e à δ_I = 1,30 ; cas « origine seule au-dessus de Q_e » ; cellules (a) et (b) listées.
6. Garde-fou : R_e et R_{e,h} sur le nouveau x ; une entrée signalée par la seule part des départs à l'origine ; T_largeur et T_classe sur le nouveau x ; mention de largeur présente à côté de chaque verdict.
7. « Marges seules » avec O > 0. Égalité entre le F_h de x et `facteur` de `origines_v3`.
8. Non-régression : avec `origine` = 0 partout, sorties identiques à celles du code signé (144a78c).

**4. À contre-vérifier par le validator.**
1. La définition est-elle celle du § 4 pt 1 de sa relecture ? Les trois écarts du cas chiffré sont-ils nuls ?
2. Algèbre de f quand E5 est actif (f⁰, V, colonne de δ_I) ; linéarité de C1 et de C2 conservée.
3. b_e au pire cas δ_I = 1,30 : conséquence de la définition, ou changement de règle ? Il peut déclarer « limitée » une entrée qui ne le serait pas à δ̂_I.
4. b_e = 0 sur toute la fenêtre quand l'origine seule dépasse Q_e à une heure : lecture littérale du minimum sur les heures ; acceptable ?
5. Cellules (a), (b), (c) publiées sans correction : limites acceptables, ou nouvel écart entre prévu et injecté ?
6. Dénominateur Σ ρ_h P gardé pour la non-identification, alors que δ_e ne porte plus que sur R.
7. R_e sur le total x : est-ce « le rapport entre le flux estimé et l'a priori » d'ADR-013 p.6 ?
8. Tolérance d'arrondi des tests : E5 arrondit par heure puis par strate (arête d'origine, classe) ; O′ du moteur n'est F_h × O qu'à l'entier près.
9. B2 : la page web (édition postérieure au millésime, sans numéro de page) suffit-elle à lever R4 ? La mention obligatoire dit-elle tout ce que le test ne peut pas conclure ?
10. Au premier run avec ces fichiers : colonnes `injectes` et `origine` des bilans du moteur égales aux parts prévues, par entrée et par heure.

**5. Non vérifié ici.** Aucune part O ÷ P n'a été lue : l'ampleur de la correction est inconnue. Le nombre de cellules (a), (b), (c) est inconnu. La présence du nombre de voies dans le fichier BD TOPO n'a pas été contrôlée. Le descriptif PDF de BD TOPO n'a pas été lu.
