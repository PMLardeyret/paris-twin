# H8 validation v1 — validator, 2026-11-20/21 (consigné par project-manager)

**Verdict : SIGNÉ AVEC RÉSERVES, 3 bloquants. Mode OSM et mode par défaut ne servent à aucune campagne (H7/T1) tant que B1 et B2 ne sont pas levés.**

## Bloquants
- **B1 — t5 (non-blocage en surcharge)** : en mode par défaut, 5 graines sur 10 ne vidangent pas en 3 h (2, 7, 8, 9, 10). La graine 2 bloque à V/C 1,09, dans le domaine déclaré 1,03-1,09 (5 469 arrivés sur 12 500, 4 923 coincés) ; le rapport écrit « V/C ≈ 1,11 ». L'assertion a été remplacée par un affichage. Aucun test t5 ne passe par le chemin de production (Dijkstra par arêtes, mode OSM) ; sur grille tout à double sens la règle OSM permet tous les demi-tours.
- **B2 — défaut CLI vs I3** : I3 = « interdits sauf si OSM les permet ». Sans fichier, le CLI interdit tous les demi-tours et écarte 411 trajets non routables (0,2 % de la demande), comptés seulement dans `non_routables` ; `calib_report` n'affiche pas `uturn_mode`. **Décision PM requise.**
- **B3 — chiffre faux §2** : couples d'arêtes inverses en anneau (rings.csv, 7-10 h, simulation finale) : 21 en référence, **18 en OSM** (pas 21). La liste « référence seule » oublie 8600/8601 et 18390-18393. « Tous `permis_osm` » confirmé dans les deux sens.

## Réserves (à documenter)
- 39 demi-tours permis contre OSM (14 « seule sortie » avec motif d'interdiction + 25 « reconnexion »), dont 2 contre un `no_u_turn` explicite (Maréchal Leclerc 9583→9584, Gambetta 21068→21069) : **à ratifier par PM**. 145 des 587 « seule sortie » sont des nœuds de bordure (impasses créées par la découpe).
- « OSM les permet » = « OSM ne les interdit pas » : sur 8 114 `permis_osm`, 1 809 (22 %) sont hors carrefour, dont 1 069 à des feux (Charenton 1788/1789 = lignes d'arrêt de feux directionnels sur voie à double sens : demi-tour en pleine voie).
- Tours d'îlot classés « chaussée séparée » : 73 interdits avec Hausdorff > 20 m, 75 reliant des rues de noms différents (~15 % probablement des tours d'îlot) ; 151 `no_u_turn` à `via` way non appliqués.
- `subnetwork` recalcule la « seule sortie » : en recherche secteur, des demi-tours deviennent permis alors qu'ils sont interdits dans Paris (AG en deux temps : règle différente aux deux étapes).
- h9 = heure de vidange comptée dans « h7-h9 » sans le dire (même ambiguïté que H6) ; 3 graines, même liste de trajets, pas d'IC ; « pas d'effet en mode OSM » = « non détecté » ; l'explication « OSM permet les demi-tours d'anneau » n'est pas testée.
- Neutraliser `turn_allowed` fait échouer 5 tests h8 (pas 4).

## Vérifié
cargo fmt/clippy `-D warnings` verts, cargo test 53 ok / 4 ignorés ; pytest 199, ruff propre ; tableau §3 recalculé, toutes cellules et étendues identiques (« coincés » = véhicules distincts) ; SHA : legacy `e1f8bb9a…bdb7` à 1 et 18 fils, OSM `6e655243…9602` à 1 et 18 fils, tous interdits `3796bbca…362f` (18 fils seulement) ; table demi-tours (SHA `07efedfe…`, PBF `5c68edbe…`, réseau `88080e16…`), 9 277 / 8 726 / 551 conformes ; tags OSM relus dans le PBF : 4517273 (1788/1789) `primary`, sans oneway, sans restriction ; 20577/20579 `oneway=yes` + `dual_carriageway=yes` (interdit à juste titre) ; Gravelle `tertiary` double sens sans restriction. `splits.json` lu par aucun fichier H8.

## Questions de jury
Un tag absent vaut-il autorisation ? Pourquoi un mode par défaut qui perd de la demande ? Le moteur garantit-il l'absence de blocage avec la règle effectivement utilisée ? Les anneaux viennent-ils du placement gravitaire des origines plutôt que de la règle ?
