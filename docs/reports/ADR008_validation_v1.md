# Validation ADR-008 — fiche, bordure, splits v2 (24 nov. 2026)

> Rapport du `validator`, **recopié par le project-manager** (le validator s'est arrêté sur un blocage de `guard-bash.sh`, conformément à la consigne de PM : pas d'autre chemin). Texte du validator, sans retouche de fond.

**VERDICT : REFUSÉ en l'état** (validation incomplète : générateur et vérificateur non rejoués, splits non signables).

| Point | Verdict |
|---|---|
| 1. Fiche | VALIDÉ AVEC RÉSERVES |
| 2. Bordure | AVEC RÉSERVES |
| 3. Splits v2 | **NON VÉRIFIÉ** (commande bloquée par le hook) |
| 4. ADR-008 | AVEC RÉSERVES |

## Complément du 24 nov. (3) — rejeu par PM (point 3, B1)
PM a rejoué lui-même `make_splits_adr008.py` deux fois : **SHA identiques, C8530350…1231 = fichier proposé (v2)** ; `verif_splits_adr008.py --runs-passes` : **6 échecs**, conformes au rapport de l'agent. Le hook `guard-bash` reste inchangé. B1 est donc levé pour la v2 par attestation de PM (non par le validator) ; le validator rejoue la v3 (R-047 : une seule tenue propre) et rend un rapport v2.

## Blocage
`guard-bash.sh` : « écriture dans un fichier verrouillé (params, splits…) ». La commande calculait le SHA de `data/splits_proposal_adr008.json` et de `data/splits.json` puis relançait `make_splits_adr008.py --out <scratchpad>` ; probable faux positif (cite `splits.json`, redirection `>` vers le scratchpad, rien écrit dans `data/`). Non contourné.

## Bloquants
- **B1 (point 3)** : SHA c8530350…1231, déterminisme, les 6 échecs du vérificateur, invisibilité des 12 stations « hors score » via `splits_guard`, « 0 fuite hors secteur » : non rejoués. Pour avancer : PM lève le blocage, ou lance `cd pipeline && uv run python ../tools/make_splits_adr008.py --out <tmp>` deux fois (comparer les SHA) puis `uv run python ../tools/verif_splits_adr008.py --runs-passes`.
- **B2 (indépendance, lu dans le code)** : le vérificateur ne recalcule pas la règle A ; il déduit le secteur des plis nouveaux du fichier contrôlé (`verif_splits_adr008.py` l. 266). L'affectation calage / bordure / tenue n'a pas de second calcul. Seul le lien de premier anneau est recodé à part (cKDTree contre distance brute, np.interp contre searchsorted) et il est indépendant.

## Réserves
- **R1 (bloquante pour l'étiquette)** : les 2 tenues « vues » étaient des stations de **calage** dans le fichier signé (rapport v2 § 2 : « visible → tenue : 2 ») : visibles pour tout traitement passé par `splits_guard`, pas seulement N2 v2. Rien ne prouve que la correction de demande (V1.6, M4 v1.7, H11), qui entre dans le modèle final, ne les a pas utilisées. « Aucune par le calage final » n'est pas démontré ; le contrôle 5 ne couvre que N2 v1 et v2.
- **R2 (bloquante)** : l'une de ces 2 tenues a une paire K3 (série identique) avec une station **visible** hors secteur ; l'autre est à 49 m d'une visible (base v1). Une station dont la série jumelle est visible n'est pas tenue à l'écart. L'étiquette de PM ne le mentionne pas (seul le § 4 du rapport splits le dit).
- R3 (non) : bordure = toute station usable portant une arête d'entrée, sans filtre `observe` (`obs_edges` calculé puis inutilisé, fiche_1 l. 171).
- R4 (non) : la règle « origine dehors, extrémité dedans » ignore les arêtes traversant la fenêtre avec les deux extrémités dehors ; effectif non mesuré.
- R5 (non) : débits de bordure observés imposés les jours de la validation temporelle (41 j) : pas une fuite, mais validation conditionnelle aux entrées observées, à dire comme telle.
- R6 (non) : fiche (b) « paires K3 vers hors fenêtre : 3 » ; le script en compte 46 (27 stations de la fenêtre) ; les 3 sont celles vers des stations usable (filtre non précisé).
- R7 (non) : la fiche décrit `fiche_secteur_3.py` comme « re-tirage du pool » ; il compte carrefours et axes (le re-tirage est dans `_2`). La fiche se dit « non encore revalidée ».
- R8 (non) : `splits_guard` inchangé, seul un code futur honorera `plis_hors_score` : test requis avant l'étape 7.
- R9 (non) : ADR-008 § Conséquences renvoie encore à `ADR008_splits_v1.md`, pas à la v2.

## Vérifié par le validator
- `fiche_secteur_1/2/3.py` : code 0 ; 44 stations, 34 séries K3, 7 groupes (27, 7, 6, 1, 1, 1, 1), 9 calage / 35 hors calage, 530 arêtes (43,7 km), entrées 38 (4 613 m, 7 avec station), sorties 41 (5 403 m, 4), entrées sans station par classe 21/3/3/3/1, 75 carrefours (76 v12c), Magenta ∪ Fbg Saint-Martin ∪ Strasbourg = 16, pool de 40 : 25/6/5/1×4, distances 52/0/0/55/289/456/532 m, chaîne 0→28, 50→22, 100→9, 150→8, 200→7 groupes.
- 35×41×5 = 7 175 ; 3×41×5 = 615 ; 1×41×5 = 205 : exacts.
- Point 4 : l'ADR reprend les trois volets de la décision de PM ; R1 et R2 restent à trancher.

## Questions d'un jury
- Une station dont la série jumelle est visible au calage peut-elle compter comme validation spatiale ?
- Quelle preuve montre que la correction de demande n'a pas lu les 2 anciennes stations de calage ?
- Que valent 3 stations, dont 1 seule propre, comme validation spatiale ?
