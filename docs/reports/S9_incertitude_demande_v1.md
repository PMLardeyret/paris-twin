# S9 — Incertitude sur la demande (P4-nuit-1), v1
29 déc. 2026, data-engineer. Branche `nuit-29dec` (ADR-011). **Outil et tests seulement** : données synthétiques, aucun run sur le secteur, aucun résultat pour le mémoire.

## Méthode (`pipeline/pipeline/incertitude_demande.py`)
- **Tirage** (bootstrap de Poisson) : liste de base triée ; chaque trajet repris k ~ Poisson(1) fois ; départ à une seconde uniforme dans la même heure. Tout regroupement (OD x heure compris) a un effectif Poisson(n) ; aucune paire OD absente de la base n'est créée. Graine NumPy par tirage, indépendante de l'ordre des lignes.
- **Plan emboîté** : D ≥ 5 tirages x S ≥ 10 graines moteur, graines moteur distinctes d'un tirage à l'autre.
- **IC 95 %** : moyenne des moyennes par tirage ± t(0,975 ; D-1) x s(moyennes)/√D (t = 2,776 pour D = 5).
- **Composantes** (ANOVA à un facteur) : var moteur = carré moyen intra ; var demande = (CM entre − CM intra)/S, tronquée à 0 (valeur brute conservée).
- **Sorties** : `trips.parquet` et `moteur.log` par tirage, `runs.csv`, `incertitude.json` (hachages base, moteur, tirages). Dossier neuf ou vide exigé.
- **Métriques** : temps perdu (h), sorties d'arêtes, trajets, arrivés, en route à la fin.

## Usage
`uv run python -m pipeline.incertitude_demande --base <demande.parquet> --engine ../engine/target/release/cli --out <dossier> -- <options du moteur sans --trips, --seeds, --out, --summary>`

## Validation (`tests/test_incertitude_demande.py`, 8 tests)
- Modèle connu (D = 5, S = 10, σ demande 2, σ moteur 3, 3 000 répétitions) : couverture entre 93,5 et 96,5 % ; composantes retrouvées (4 et 9) ; l'IC naïf sur 50 runs couvre moins de 80 %.
- Calcul à la main ; effectifs Poisson sur 2 000 tirages.
- Bout en bout, grille 3 x 3 (1 500 trajets de base, moteur release, fixture `params_v1.json`, demi-tours interdits) : deux exécutions identiques. Temps perdu 3,776 h ± 0,161 ; var demande 0,0168 h², var moteur 0,000011 h².

## Limites
- Le tirage ne représente que le bruit d'échantillonnage de la liste. Ni l'erreur de la demande (MOBPRO, gravitaire, facteur d'échelle) ni les variations de niveau d'un jour à l'autre. Sur une grande demande (N trajets, écart relatif 1/√N sur le total), l'IC sera étroit ; les sensibilités demande ±10-20 % restent nécessaires.
- Diffère de `--redraw` du moteur (B3), qui retire aussi les arêtes dans les zones ; ici les paires OD de la base sont conservées. **Pas utilisable en frontière figée** (`--frozen-zone`) : voir S9_validation_v1, R1.
- Graines moteur sans `--assign` : seul l'ordre aux nœuds varie (var moteur quasi nulle sur le cas de test) ; non mesuré avec `--assign`.
- Temps perdu : à lire avec « en route à la fin ».
- Le test de bout en bout est sauté si le moteur release n'est pas construit (cas possible en CI).
