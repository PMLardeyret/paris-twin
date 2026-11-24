# O5 : stations de calage dans la fenêtre Magenta (v1)

Fenêtre ADR-003 : x 652 500–654 000, y 6 862 750–6 864 250 (Lambert-93, 1 500 m, bornes basse incluse / haute exclue, comme `pipeline/sectors.py`).

Méthode : stations `usable`, `kind=permanent`, arête appariée de `sensor_edges_v2` ; position = moyenne des milieux d'arêtes (calcul de `sectors.py`, `edge_midpoints`). Filtrage par `splits_guard.restrict_stations` uniquement (aucune lecture directe de `splits.json`, aucun pli tenu listé).

| Compte | Valeur |
|---|---|
| Total dans la fenêtre (contrôle ADR : 44) | **44** (retrouvé) |
| Stations de calage (hors plis 4 et 7) | **9** |
| Hors calage (tenues à l'écart, ou absentes de tout pli) | 35 |

Réserve : « 35 » = 44 − 9, c'est-à-dire tout ce que `restrict_stations` écarte. Le garde-fou n'expose pas la distinction « pli tenu » / « station absente des plis » ; ce n'est donc pas démontré que les 35 sont tous dans les plis 4 et 7. Un tel déséquilibre (35 tenues sur 44) est atypique : à vérifier par PM (plis concentrés géographiquement ?).

Critère PM : 9 < 30 → **ADR-003 non signable en l'état** (la réserve de marge de l'ADR se réalise).

Script jetable (non versionné) : calcul ci-dessus, code de sortie 0.
