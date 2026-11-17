---
paths:
  - "pipeline/**"
  - "tests/**"
  - "tools/**"
---
# Règles pipeline Python (chargées seulement quand on touche pipeline/, tests/, tools/)
- `ruff check` et `ruff format --check` propres ; pytest vert ; couverture ≥ 80 % sur les modules qui alimentent un résultat.
- Lecture/écriture en Parquet (pyarrow/polars) ; jamais de CSV intermédiaire pour les gros volumes.
- Chaque script est idempotent, prend ses chemins en argument, écrit un rapport versionné dans `docs/reports/`.
- Ne jamais lire `data/splits.json` pour choisir des données hors des étapes prévues.
- Nouveau paquet : skill `dependency-vetting` d'abord ; ajouter avec version épinglée.
