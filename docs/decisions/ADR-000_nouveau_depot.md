# ADR-000 — Nouveau dépôt, données et décisions conservées

- **Statut** : accepté par PM (17 nov. 2026)
- **Décision** : le projet repart dans un dépôt neuf `paris-twin` ; l'ancien est renommé `paris-twin-archive` (lecture seule). Sont conservés : `data/raw/` (+ `SOURCES.md`), `data/params.toml`, `data/field/` et `data/splits.json` s'ils existent, `docs/CONTACTS.md`, `docs/AI_LOG.md`, les rapports de la phase 1 (dans `docs/reports/archive-v1/`), les ADR-001 et ADR-002. Le code est réécrit selon `docs/BRIEF.md`.
- **Raisons** : les comptages 2024-2025 ne sont plus tous en ligne ; les décisions D1-D5, R1-R3 et ADR-001 ont été prises sur des faits vérifiés ; la nouvelle méthode (brief maître + V1 autonome) se pose mieux sur une structure propre.
- **Conséquences** : la V1 doit retrouver les chiffres de référence de la phase 1 (1 406 stations indépendantes, 843 arcs observés) ou expliquer l'écart.
