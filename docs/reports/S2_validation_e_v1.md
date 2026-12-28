# Validation, sprint GO, étapes d1 (2.1), d2 (`--go-secteur`) et e (2.6) (v1)

28 déc. 2026, validator. Commits 4d8b39b, d22d823 et ff94a81. Aucun run du secteur avec métriques n'a été lancé, aucune métrique du GO n'a été lue.

VERDICT : SIGNÉ AVEC RÉSERVES pour d1, d2 et e. **B1 est à lever avant tout run de l'étape f.**

## Bloquants (à corriger avant l'étape f)
- **B1. Le verdict du GO n'est pas lié aux entrées figées du GO.** `go_preconditions` (calib_report.py) vérifie la demande, le réseau, la bordure et les arêtes simulées. Il ne vérifie ni les paramètres du run ni les plans de feux. Il ne refuse donc pas un run lancé avec `params_sens_offre_s1150_kcrit_refA.json` ou `_s2000_…`, fichiers créés par l'étape e et dont le run est prévu dans ce sprint. Il ne refuse pas non plus un run en référence C (sans `--signal-plans`, prévu comme « T3, borne basse » dans S2_feux_v1). Un tel run sort avec le libellé « GO » ou « NO-GO » au lieu de « SENSIBILITÉ » (seul `border_k` déclenche ce libellé), et la section du verdict n'affiche pas les paramètres. Aujourd'hui, seul le texte de la commande garantit que « la proposition d'offre n'est pas appliquée ». Le code ne le garantit pas.

## Réserves (une ligne chacune, pour RESERVES.md)
- R1 (porte GO final, 19 janv.). L'offre du secteur ne contraint pas le débit. Sur les phases notées, g/C médian = 0,81 : 42 phases sans arête gardent 7 s et la phase opposée prend le reste ; le plancher piéton n'est pas appliqué. Toutes les 184 phases ont g/C ≥ y. Capacité du modèle sur les 20 séries : 2,1 à 8,3 fois la capacité observée (calculé ici). Le débit simulé ≈ la demande chargée, donc le GO provisoire juge surtout la demande et l'affectation, pas « le moteur » (PROGRAMME l. 47). C'est à écrire dans le rapport GO avec ce diagnostic. Le plancher piéton relève de PM.
- R2. Circularité : 24 des 29 séries notées fixent le y de leur propre approche. Effet faible, car le plancher g/C ≥ y ne mord sur aucune des 33 phases observées : seule la répartition Webster en dépend. À dire comme mesure dans l'échantillon (jours de calage, ADR-009 p.4).
- R3. S2_offre_v1 (« trop forte d'un facteur 1,6 à 4,4 ») : facteur non reproduit. Par série : 2,08 à 8,26 ; sur les médianes : 4,4. À corriger (chiffre).
- R4. `results/sim/S2_feux_A_essai_{a,b,c}` (plan A, graines 1-2, même demande et même bordure) sont en fait des sorties du GO déjà calculées. Ne pas les confronter aux comptages avant f ; f régénère tout.
- R5. Les seuils de verdict 10 % / 55 % viennent de PROGRAMME l. 47 et ADR-008, et sont conformes. Les options `--go-seuil-*` permettent d'en changer : seul le libellé « seuils passés en option » le signale. Tout verdict produit avec des seuils autres que ceux par défaut est nul.
- R6. Il n'y a aucun contrôle de la fenêtre du run en mode GO (start-h 6, soit 2 h de chauffe avant 8 h). Un run qui commencerait plus tard passerait.
- R7. `uv run pytest` lancé depuis `pipeline/` échoue (`ModuleNotFoundError: pipeline`) ; `uv run python -m pytest` passe. Vérifier la commande de la CI.
- R8. Une série à plusieurs arêtes prend M = moyenne des arêtes (BB-R3, déjà signé) : c'est le cas de 23 séries sur 29. Si une station compte deux sens confondus, le M est faux d'un facteur 2. Contrôle à faire au rapport GO, sur `geh_par_serie` (rapport M/C par série).

## Conformité des définitions (go_secteur.py)
- GEH (ADR-009 p.2) : unité (série, heure de pointe, jour de calage), part par graine, moyenne et IC de Student sur les graines. **Conforme.** Le GEH sur la moyenne des jours est donné à titre d'information.
- Somme horaire (ADR-009 p.3, ADR-010 p.14) : écart à chaque heure, sur la moyenne des jours de calage, critère sur les 5 heures sans compensation ; la pointe agrégée est donnée à titre d'information. **Conforme** (test `ne_se_compense_pas`).
- Jours et séries (ADR-009 p.4-5, ADR-010 p.15) : 62 jours de calage (mar.-jeu.) ; 29 séries recalculées ici (524, 525, 527, 529, 550, 556, 559, 1248, 1299, 1306, 1308, 1309, 1322, 1324, 1325, 1334, 1341, 1345, 1526, 1547, 1548, 1554, 1558, 4947, 4980, 5024, 6207, 6208, 6743), dont 0 tenue, 0 de bordure et 0 hors calage. Refus si le compte n'est pas 29. **Conforme.**
- Libellé « PROVISOIRE » sous 10 graines ; un run avec `--border-k` est libellé comme une sensibilité. **Conforme**, avec la limite B1.

## Vérifié par moi
- `cargo test --locked --release` : 92 passés, 4 ignorés. Clippy `-D warnings` et `fmt --check` : verts.
- `python -m pytest` : 361 passés, 2 ignorés. Couverture : go_secteur 98 %, feux_reference 94 %, offre_calage 83 %. Ruff check et format : verts.
- `feux_reference --force --verif` relancé : CONFORME. Plans `be83478f…` et CSV `c2ab9173…` identiques au bit près ; stats identiques.
- `offre_calage --verif` : brouillage identique, le témoin change.
- Run a priori de référence C : demande `c1755d40`, bordure `42c163dd`, réseau `d09e7638`, params `4231960d`, soit les mêmes entrées que la commande 2.8. Graines 101-102, distinctes de celles du GO.
- Offre non appliquée : `params.json` avec s = 1 800, sha `4231960d` ; fichier verrouillé non touché par les trois commits. Les fichiers de sensibilité ont les empreintes annoncées.
- Aucune métrique de calage produite depuis le début du sprint (`results/calibration` : dernier fichier du 18 nov.).
- Chiffres recalculés :
  - 184 phases et 92 nœuds ; sources du y : 33 observées, 113 a priori, 20 de classe, plus 42 phases sans arête ;
  - Y max 0,70 ; 43 phases sous le plancher piéton, dont 6 aux nœuds de l'onde ; écart max 16 s ; vert max 73 s ;
  - onde sur 10 feux ; 75 nœuds dans la fenêtre ; 3 plans qui ne servent aucune arête simulée ;
  - 0,17 × 30 000 / 5,5 / 0,811 = 1 143 ; 1 800 × 0,811 = 1 460 ;
  - médianes : 362 et 15 % (n = 211) ; 370 et 11 % (n = 57) ; secteur 285 / max 702 ; voie unique max 983.

## Questions d'un jury
- Si la capacité du modèle dépasse 4 fois l'observé, que valide le GO, le moteur ou la demande ?
- Pourquoi un cycle unique de 90 s et un g/C de 0,81 sur des axes où les carrefours parisiens tournent à 50-60 % ?
- Pourquoi des feux qui dépendent des débits des stations notées ne biaisent-ils pas le GEH ?
- Que vaut le GO si la variante B (80 s, 20 km/h) ou le plancher piéton le renverse ?
