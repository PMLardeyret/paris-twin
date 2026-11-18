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
