# Rapport final V1 — 2026-11-18 (v1)

Aucun chiffre ci-dessous n'est un résultat du mémoire : demande PROVISOIRE, moteur V1, pas de calage, pas de split, secteur non choisi.

## Fait (V1.0 → V1.9, détail dans `V1_journal.md`)
- V1.0 dépôt + CI + lot de dépendances ; V1.1 données ; V1.2 réseau (+ v2 connexité : composante principale 11 763 nœuds / 21 697 arêtes, 96,0 %) ; V1.3 appariement capteurs ; V1.4 secteurs candidats (6 zones) ; V1.5 moteur Rust (11 tests de vérité) ; V1.6 demande provisoire (59 zones, 1,41 M trajets/j, facteur 2,388, r = 0,18) ; V1.7 performance ; V1.8 comparaison simulé/observé ; V1.9 visualisation web.
- Performance : Paris 8-9 h, 80 216 trajets, 7,0 s par graine (18 fils) ; RAM 281-507 Mo ; projection AG 140-1 280 h-cœur (570-5 100 avec grille).

## Vérifié, par qui, comment
- `validator` : V1.1, V1.2 v2, V1.3 (2 REFUSÉ), V1.5 (3 passages), V1.8 (REFUSÉ puis signé avec réserves, 14 mutants tués, chiffres recalculés indépendamment).
- Tests : 107 pytest verts, ruff propre ; Rust : fmt, clippy, tests verts.
- V1.6, V1.7, V1.9 : tests seulement, pas de relecture complète du `validator`.

## Non vérifié
- Aucune cible du CLAUDE.md n'est atteinte ni évaluable proprement : GEH pointe 11,4 % (70 %), somme pointe −55,9 %, états 78,3 % NON INFORMATIF (kappa 0,088 ; « toujours fluide » 84,2 %), vitesse 7,26 km/h (9,6 ± 15 %).
- Règle 2 « pas de gridlock » non tenue sous la demande V1.6 : blocage partiel persistant sous routage figé (~2 % des arêtes, 51-69 k véhicules en route en pointe), cause non diagnostiquée (portes suspectes). La V/C a priori ne prédit pas la rupture (≈ 1,07 selon la graine).
- Chiffres V1.8 : 3 graines sur 10, fenêtres horaires depuis réseau vide (méthode la plus favorable des trois : Σ simulé/observé 0,50 contre 0,41 et 0,20).
- Définition de la vitesse de la Ville ; `speed_kmh` du moteur (16,7) vs Edie (7,9) ; frontière figée du secteur ; demande = navetteurs voiture seulement ; 568 arêtes au-dessus du plafond d'occupation 0,733 ; mutant M19 survivant ; constantes 4 s/phase, 7,5 m, 1 800 véh/h sans source primaire ; SQV non calculé (formule non vérifiée) ; fluidité de l'interface web à tester en vrai navigateur.

## Décisions techniques
Voir `docs/decisions/DEC-log.md` (V1.2 v2, V1.5, V1.6, V1.7, V1.8, V1.9) et `docs/params_proposal.toml` (aucune écriture dans le fichier verrouillé des constantes).

## Décisions attendues de PM
- Accord de push (6 commits locaux : V1.2 v2, V1.6, V1.5, V1.7, V1.8, V1.9).
- Secteur (ADR-003) ; ADR-004, 006 ; fiche V1.3 (R3 → 25 m ?) ; tri des 39 portes (5 incomplètes) ; 39 arêtes reconnectables (recommandation : ne pas toucher le graphe en V1) ; 5 carrefours à feux hors composante (ids 1155, 1433, 1516, 1713, 1999 ; nœud 10600).
- Sources avant tout passage dans le fichier verrouillé des constantes : 4 s/phase, 7,5 m, 1 800 véh/h, Natterer 2024/2025, constantes V1.6 (2 trajets/navetteur, TRANS = 5, poids des portes). PDF SQV (Friedrich 2019).
- Rattrapage de consignes annoncé (non reçu).
- Hors CC : sauvegarde `data/raw/`, DVD/CADA, séjours terrain, appli de relevé avant le 26 nov., serveur avant le 30 nov., axes préfectoraux.

## Temps et tokens
Non mesurés par le projet ; à lire dans `/usage`.

## Prochaines étapes proposées
1. `sim-engineer` : diagnostiquer le blocage persistant (portes, routage) et le plafond d'occupation ; viser une journée continue sans gridlock (prérequis de tout calage).
2. Choix du secteur, puis splits (PM), puis calage de l'offre avec 10 graines.
3. `validator` sur V1.6/V1.7 (frontière figée) avant usage dans le mémoire.
4. Question de jury à préparer : pourquoi la V/C a priori ne prédit-elle pas l'effondrement ?
