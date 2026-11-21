# H8 validation v2 — validator, 2026-11-21 (consigné par project-manager)

**Verdict v3 : SIGNÉ AVEC RÉSERVES, 1 bloquant (justification des 24 « reconnexion » : 11 fausses). Verdict v4 : SIGNÉ AVEC RÉSERVES, 0 bloquant.** B1, B2, B3 (v1) levés.

## v3 (passe 2)
- B1 : t5 asserté, domaine 11 800 confirmé (V/C 1,019-1,082 interdits ; 1,008-1,060 OSM boulevards ; 12 500 : 5/10 graines vidangées, graine 2 à 1,093) ; test chemin de production OSM (28 demi-tours interdits sur 224) ; sabotage J2 : le test échoue (h8_uturns.rs:271). Deux anciens tests remplacés conformes à J1/J2, pas un affaiblissement.
- B3 : 21 couples en référence, 18 en OSM (10 communs) recalculés.
- J1 : 2 `no_u_turn` explicites interdits (relations 4223770 et 14463005) ; 0 non routable (204 055 et 80 216) ; CSV = 37 lignes (13 seule sortie + 24 reconnexion), 0 nœud de bordure.
- Bloquant : 11 « reconnexion » justifiées à tort (la reconnexion rouvrait tout le groupe).

## v4 (passe 3, ciblée)
- Reconnexion minimale : 28 permis contre OSM (13 + 15), tous nécessaires (retrait seul recalculé) ; ordre inverse et 4 ordres aléatoires : 15 reconnexions. Butte Mortemart 16711↔16712 : choix dépendant de l'ordre (convention à documenter), minimal par inclusion, minimum absolu non prouvé. Composante principale 21 691 arêtes = cible.
- Table v4 SHA `003c6d0b…8fbc`, 8 715 permis / 9 277 ; seuls 9 couples diffèrent de la v3 ; 6 arêtes isolées identiques Rust/Python et en provenance ; 0 non routable ; SHA `1cbbe7ae…e86c` identique à 1 et 18 fils (8-9 h, 2 itérations).
- Réserves a-e vérifiées (chemin par défaut depuis `engine/`, plus de sortie silencieuse, SHA de table dans `calib_report`, libellé `truth.rs`, §5 des limites). Tests : cargo 54 ok / 4 ignorés, pytest 203, ruff propre.

## Réserves restantes
- `CARGO_MANIFEST_DIR` fige le chemin : un binaire d'un autre worktree lit sans alerte la table du premier (la provenance consigne nom + SHA, pas le chemin).
- Champ `uturns_isolated_edges` ajouté sans renommer `provenance_run_v2` : à documenter (DEC-log) ; absent des anciens runs (mention omise, pas « non consignée »).
- Pour le mémoire : t5 et J2 testés sur grille seulement ; « tours d'îlot » = interprétation ; runs H8 v1-v3 non rejoués avec la table v4 ; 15 minimal par inclusion seulement.
- Hors H8 : à 10 h, sans réaffectation, 63 266 véhicules sur 204 055 (31 %) encore en route, 8 517 coincés : le blocage persiste.
