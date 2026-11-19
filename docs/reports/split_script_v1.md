# Script de proposition des splits — v1 (2026-11-20)

Tâche : décision PM E6 / D7 (DEC-log 2026-11-19 et 2026-11-20). Agent : calibration-scientist.
Statut : **proposition**. Le fichier de splits verrouillé n'a été ni lu ni écrit ; PM le recopie.

## Commande

```
cd pipeline
uv run python ../tools/make_splits.py            # --out, --seed, --proc en option
```

Sorties (dossier `results/`, ignoré par git) :
- `results/split_proposal/splits_proposal.json` — SHA-256 `9328856c1d5bbe5dca1a45b7cebe81a56f02f9f4471bfce62d84e69252c7ec83`
- `results/split_proposal/splits_proposal_resume.md` — SHA-256 `60b5686d3f1aed2f49e8f77297dc56fa40072ccb8b95aba35e412beedb9fc036`

Idempotence : deux exécutions successives, code de sortie 0, hashes identiques (calculé ici).
Entrées hachées dans le JSON (`entrees_sha256`) : `sensor_edges.parquet`, `counts.parquet`.

## Règles et sources

| Élément | Valeur | Source |
|---|---|---|
| Jours | 104 jours de `jours_retenus(2025)` (mardi-jeudi hors fériés et vacances zone C) | CLAUDE.md ; `pipeline/demand_provisional.py`, importé en lecture seule |
| Lots | calage 60 % / validation 20 % / réserve 20 % → 62 / 21 / 21 (arrondi au plus proche, réserve = reste) | CLAUDE.md, ROADMAP 0f, PROGRAMME 2.5 ; arrondi calculé ici |
| Stations | 876 stations permanentes `usable` (identifiant `iu_ac`), aucune paire dans un même `q_group` (vérifié) | `docs/reports/V1.3_matching_v1.md` ; DEC-log 2026-11-18 (règle stricte, 876) |
| Plis | 10 | ROADMAP 0f, CALAGE_RESEARCH étape 0 |
| Graine | 20261120 (date de la tâche) ; deux flux indépendants (`SeedSequence.spawn`) pour jours et stations | choix de travail |

## Stratification (choix de travail, justifiés dans l'en-tête du script)

- **Jours** : strate = jour de semaine ; dans chaque strate, blocs chronologiques de 5 jours (3 C + 1 V + 1 R, permutation tirée au hasard) ; le reliquat (4 jours) complète les cibles globales au hasard. Équilibre saisonnier sans strates mois × jour trop petites (2 à 4 jours).
- **Stations** : strate = quartile du débit horaire moyen (heures `usable`, 104 jours) ; seuils empiriques 208,7 / 299,0 / 457,1 véh/h (calculé ici) ; 4 stations sans débit mesuré = strate à part. Affectation tournante aux plis : tailles 88 ×6, 87 ×4 ; écart ≤ 1 par strate. Le débit sert seulement à équilibrer, jamais de cible.

## Distribution (calculé ici)

| lot | jan | fév | mar | avr | mai | juin | juil | août | sep | oct | nov | déc | total | mar. | mer. | jeu. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| calage | 7 | 5 | 6 | 5 | 7 | 6 | 2 | 0 | 7 | 5 | 8 | 4 | 62 | 21 | 21 | 20 |
| validation | 3 | 0 | 3 | 2 | 1 | 4 | 1 | 0 | 1 | 2 | 1 | 3 | 21 | 7 | 7 | 7 |
| réserve | 2 | 1 | 3 | 1 | 2 | 2 | 0 | 0 | 5 | 1 | 2 | 2 | 21 | 7 | 8 | 6 |

Plis : débit moyen par pli 353,6 à 371,6 véh/h (détail par pli et par strate : fichier `_resume.md`).

## Vérifications

- Disjonction : contrôlée dans le script (`verifier`, lève une erreur sinon) et rechargée à part depuis le JSON : 104 jours distincts, intersections deux à deux vides ; 876 stations distinctes.
- Garde-fou : le script refuse toute écriture sous `data/` (testé sur une racine factice) ; aucun chemin vers le fichier de splits dans le code (testé).
- Format compatible avec `pipeline/splits_guard.py` (autre agent) : `jours.calage`, `stations.plis`, `stations.plis_tenus_a_l_ecart`. Ce dernier vaut `"choix PM"` : le garde-fou refusera de tourner tant que PM n'y met pas une liste de plis.
- Tests : `tests/test_make_splits.py`, 9 tests verts ; `ruff check` et `ruff format --check` propres sur les deux fichiers.

## Points ouverts pour PM

1. **2025-05-15 (jeudi) n'a aucune donnée `usable`** et tombe en réserve. Le garder (règle indépendante des données) ou l'exclure avant de figer (la répartition change alors).
2. Désigner le ou les plis tenus à l'écart (`plis_tenus_a_l_ecart`).
3. Validation : 0 jour en février (6 jours retenus ce mois-là) ; août vide par construction (vacances).
4. Limite : plis tirés station par station, sans regroupement spatial (deux sens d'un même axe peuvent être dans des plis différents) ; la fuite spatiale entre plis voisins n'est pas mesurée.
5. Les quartiles de débit utilisent les 104 jours (dont validation et réserve) : usage d'équilibrage seulement, à confirmer par le validator.
