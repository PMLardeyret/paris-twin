# Journal des choix techniques des agents

Une ligne par choix pris sans PM (règle 5.1 du brief). PM peut contester une ligne ; elle devient alors un ADR.

| Date | Agent | Choix | Raison | Alternative écartée |
|---|---|---|---|---|
| 2026-11-17 | project-manager | Lot V1.0 : versions = dernière stable publiée ≥ 14 j avant la date de vérification | limiter le risque d'une version fraîchement compromise | dernière version absolue |
| 2026-11-17 | project-manager | hypothesis écarté ; propriétés via proptest (Rust) et tirages à graine fixe (pytest) | son sdist embarque désormais une extension Rust (maturin) : surface inutile | hypothesis épinglé |
| 2026-11-17 | project-manager | scikit-learn pour DBSCAN (V1.2) | évite d'écrire un clustering ; scipy déjà transitif | clustering maison avec KD-tree |
| 2026-11-18 | project-manager (PM) | Pas de crate `toml` : le pipeline exporte le fichier de paramètres TOML en JSON (tomllib), le moteur le lit via serde_json | une dépendance de moins | crate `toml` |
| 2026-11-18 | project-manager (PM) | gitleaks en CI seulement (action épinglée par SHA), pas en hook pre-commit | le hook installerait Go | hook local gitleaks |
| 2026-11-18 | project-manager (PM) | Avertissement cargo audit RUSTSEC-2026-0543 (chrono 0.4.45 « unmaintained », transitive d'arrow/parquet 60.1.0) accepté en réserve ; pip-audit + cargo audit relancés à chaque porte, vraie vulnérabilité = arrêt | pas une vulnérabilité ; pas d'alternative Parquet sans arrow | autre bibliothèque Parquet |
| 2026-11-18 | project-manager | Projet Python non empaqueté (plus de build-system hatchling) ; `exclude-newer` uv au 2026-11-04 pour appliquer la règle des 14 jours aux transitives ; SHA pour le hook ruff ; setup-uv et gitleaks à version fixe | validator V1.0 : hatchling hors lot et non épinglé, transitives < 3 j | ajouter hatchling au lot |
| 2026-11-18 | project-manager (PM) | Installation par test-engineer, relue par validator ; pip-audit + cargo audit avant tout commit des verrous, vulnérabilité connue = arrêt | `devops` écarté par PM | — |
| 2026-11-18 | data-engineer | Voies par sens si `lanes` absent (V1.2) : motorway 2, trunk 2, primary 2, secondary 1, tertiary 1, unclassified 1, residential 1, living_street 1, `_link` comme la classe mère. `lanes` OSM sur double sens = total, réparti par sens en `max(1, lanes // 2)` ; `lanes:forward/backward` prioritaires. Arête marquée `lanes_source = default` | Choix de travail non sourcé ; 8 242 des 10 234 arêtes `residential` sont en défaut | Une voie partout ; lanes/2 arrondi au supérieur |
| 2026-11-18 | data-engineer | Vitesse si `maxspeed` absent : motorway 70, residential 30, living_street 20, autres 50 km/h (`speed_source = default`) ; alias FR:urban 50, FR:zone30 30 | Choix de travail ; Paris : 30 km/h généralisé, périphérique 70 | Vitesse libre unique |
| 2026-11-18 | data-engineer | Graphe : `highway=service` exclu ; contour de Paris (rel. ref:INSEE=75056) élargi de 150 m ; arêtes < 15 m contractées (rayon <= 30 m, jamais un nœud de bordure) ; nœuds à feu OSM jamais fusionnés par le degré 2 ; stockage = longueur x voies / 7,5 m | Choix de travail ; constantes dans docs/params_proposal.toml | Garder `service` ; seuil 10 ou 25 m |
| 2026-11-18 | data-engineer | Portes : nœuds de bordure touchés par une arête motorway/trunk/primary (et `_link`), DBSCAN 300 m | Choix de travail ; donne 39 portes pour ~35 attendues | Toutes classes (centaines de points) |
| 2026-11-18 | data-engineer | Feux : catégories `Feux Tricolores` et `de Façade`, un point par ouvrage, DBSCAN 30 m, nœud le plus proche parmi les nœuds à >= 3 voisins distincts ou à feu OSM | Les degrés orientés ratent les carrefours de sens uniques ; rattachement > 50 m marqué `loin` | Degré orienté >= 6 (339 `loin`) |
