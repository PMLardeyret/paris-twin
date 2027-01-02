# V3_entrees_validation_v2 : relecture du TEXTE du projet d'ajout daté (entrées, largeur) (validator, 2 janv. 2027)

Objet : `docs/reports/S10_ajout_entrees_v1.md` (158dd66) et `docs/reports/S10_sources_largeur_v1.md` (e00d16c), en réponse à `V3_entrees_validation_v1.md` (B1, B2). Texte seul : aucun code, aucune donnée, aucun run.

```
VERDICT : SIGNÉ AVEC RÉSERVES, APRÈS les 4 changements de texte D1 à D4 ci-dessous (pas signable tel quel)
Bloquants (à corriger dans le texte avant la signature de PM) :
- D1 : dénominateur de la règle de non-identification à mettre sur R (δ_e ne porte plus que sur la réserve).
- D2 : cellule (c) et b_e = 0 ambigus (origine à F_h estimé ou au pire cas ?).
- D3 : « majorant » et « peut infirmer » faux pour une largeur calculée d'après le nombre de voies.
- D4 : tolérance d'arrondi des tests 3 et 10 non écrite ; elle n'est pas « à l'entier près ».
Réserves (à documenter) :
- b_e au pire cas δ_I = 1,30 : accepté (règle écrite avant calcul, x ≤ Q_e garanti) ; publier les entrées dont le statut en dépend.
- Cellules (a), (b), (c) sans correction : acceptées, comptées en tête de S12 et du rapport GO.
- Largeur : page web sans n° de page, édition de déc. 2026 pour un millésime 2026-09-15, unité implicite (mètre), PDF non lu : non bloquants.
Vérifié par moi :
- Mes trois cas : écarts 0 ; 0 ; 0 (E5 actif : 153,6 − 21,6 = 132 ; E5 coupé : 152 − 20 = 132 ; observée : 150 − 21,6 = 128,4 des deux côtés).
- Algèbre de f : f = f⁰ − μ δ_I V, colonne de δ_I = μ (U_I − V) ; C1 linéaire en μ (δ = δ_I = 1), C2 linéaire en (δ_e, δ_I) à μ̂ fixé : exact.
- Tolérance de D4 dérivée ici (voir pt 1).
Questions qu'un jury poserait :
- Pourquoi une entrée peut-elle être déclarée « limitée par la capacité » par un pire cas de δ_I et non par l'estimation ?
- Quelle part des largeurs BD TOPO du secteur est mesurée, et que vaut le test sur les autres ?
```

## 1. Définition unique du flux (ENT-B1) : c'est ce que j'ai prescrit ; écart annulé ; cohérente avec le moteur

- x = μ ρ_h δ_e R + F_h O, réserve = x − O′ = μ ρ_h δ_e R ; observée : réserve = C − F_h O : c'est exactement le § 4 pt 1 de V3_entrees_validation_v1 (réserve au facteur de l'entrée, origine au facteur interne, f sur C − O′). Le moteur lit le total, retire O′ et tire arrondi(x) − O′ (§ 9.1) : cohérent, moteur inchangé.
- Reste vrai « à l'arrondi près » seulement au sens suivant, calculé ici : dans `origin_scale::scale`, T_h = arrondi(F n_h) puis chaque strate (origine, classe) à ⌊·⌋ ou ⌈·⌉ de T_h n_s ÷ n_h ; donc, par graine, |O′_{e,h} − F_h O_{e,h}| < k_{e,h} + 0,5 et |N − (x − F_h O)| < k_{e,h} + 1, k_{e,h} = nombre de classes présentes parmi les départs à l'origine de e à h (≤ 6). O est une moyenne de graines, O′ un entier par graine. D'où D4.

## 2. Les trois conséquences

- **b_e au pire cas δ_I = 1,30** : changement de règle assumé, pas une conséquence forcée (une contrainte jointe μρ(δ_e R + δ_I O) ≤ Q_e sort de `bvls`, qui ne tient que des bornes). Acceptable : écrit avant le calcul, garde x ≤ Q_e pour tout δ_I admis, identique à la règle signée si O = 0 ou E5 coupé. À publier (phrase ajoutée en D2).
- **f dépendant de μ δ_I** : algèbre juste, linéarité conservée (encadré). Le mot « terme connu » du § 5.2 ne vaut plus pour les entrées observées quand E5 est actif ; le projet l'écrit.
- **Cellules (a), (b), (c)** : ce sont des écarts prévus-injectés résiduels, nommés et listés AVANT le calcul : acceptables sans correction ni passe, à condition que D2 lève l'ambiguïté de (c).

## 3. ENT-B2 : R4 levée

Source primaire de l'IGN, URL, date de lecture, citations mot pour mot de la définition : c'est ce que demandait R4. Les réserves résiduelles ne sont pas bloquantes : une page web se cite par URL et date ; l'écart d'édition porte sur la documentation d'un attribut, pas sur les valeurs ; unité implicite (mètre) à contrôler par une plage plausible au premier calcul, sans effet sur la règle. Mais la source dit elle-même que la valeur est « calculée d'après le nombre de voies dans les cas restants », barème non publié : le texte ne peut pas l'appeler majorant dans ces cas (D3).

## 4. Σ O ÷ Σ P en information, sans seuil : conforme

Mon point 4 n'exigeait un seuil que si l'écart était publié comme limite. Il est corrigé : information sans seuil, conforme.

## 5. Phrases exactes à changer (D1 à D4)

**D1.** Dans « Inchangé : … ; règle de non-identification, dénominateur Σ ρ_h P compris ; … », remplacer par : « règle de non-identification, avec le dénominateur Σ_h ρ_h R_{e,h} au lieu de Σ_h ρ_h P_{e,h} (δ_e ne porte que sur la réserve ; identique à la règle signée si O = 0) ; ». Retirer la question 6 du § 4 du projet.

**D2.** Remplacer « Si les départs à l'origine seuls dépassent Q_e à une heure, b_e = 0 : réserve nulle sur la fenêtre, entrée listée à part (« origine seule au-dessus de Q_e »). » par : « Si F_h^max O_{e,h} ≥ Q_e à une heure h de 6 à 19 h, b_e = 0 : réserve nulle sur toute la fenêtre (le minimum sur les heures, § 5.3), entrée listée à part (« origine seule au-dessus de Q_e »), avec à chaque heure F_h^max O (valeur de la borne) et F̂_h O (valeur estimée). La cellule (c) est une heure où F̂_h O > Q_e. Publié, sans effet : les entrées dont le statut (limitée, à une borne, b_e = 0) serait différent avec F_h = μ̂ ρ_h δ̂_I au lieu de F_h^max. » Ajouter à la liste des cellules : « Nombre et flux des cellules (a), (b), (c) en tête de S12 et du rapport GO, à côté de la part écrêtée (R5). »

**D3.** Remplacer « Majorant. De trottoir à trottoir, la largeur couvre toute la chaussée. » par « Majorant, pour une valeur mesurée ou estimée : de trottoir à trottoir, la largeur couvre toute la chaussée. Pour une valeur calculée d'après le nombre de voies (barème non publié), le sens de l'écart est inconnu. » Remplacer « Ce que le test peut conclure : un dépassement (…) vaut a fortiori. » par « Ce que le test peut conclure : un dépassement (…) vaut a fortiori si la valeur est mesurée ou estimée ; l'origine de la valeur n'étant pas connue par tronçon, un échec de T_largeur est proposé en réserve, jamais présenté comme établi. » Dans la mention obligatoire, remplacer « Le test de largeur peut infirmer, il ne peut pas confirmer. » par « Pour une valeur mesurée, le test de largeur peut infirmer, il ne peut pas confirmer ; pour une valeur calculée d'après le nombre de voies, il ne peut ni l'un ni l'autre, et l'origine de la valeur est inconnue pour ce tronçon. »

**D4.** Au § 3 du projet, test 3, remplacer « à l'arrondi près » par « à |écart| < k_{e,h} + 1 véhicule par graine et par (entrée, heure), k_{e,h} = nombre de classes présentes parmi les départs à l'origine de e à h (plus forts restes par strate d'E5) ; tolérance écrite avant le premier passage ». Au § 4 du projet, point 10, ajouter : « même tolérance, par graine ; écarts publiés, pas de correction ».

Après D1 à D4, le texte peut être signé par PM. Le code de P4 et les 8 tests du § 3 repassent ensuite par le validator.
