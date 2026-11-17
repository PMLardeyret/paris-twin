---
paths:
  - "engine/**"
---
# Règles moteur Rust (chargées seulement quand on touche engine/)
- `cargo fmt`, `cargo clippy --all-targets -- -D warnings`, `cargo test` verts avant commit (le hook rust-gate le vérifie).
- Pas d'`unwrap()`/`expect()` hors tests ; erreurs typées (`thiserror`).
- Parallélisme par graine/journée avec `rayon` ; aucune dépendance au nombre de cœurs dans les résultats (déterminisme bit à bit).
- Toute constante physique lue depuis `data/params.toml`.
- Après tout changement de structure : temps par heure simulée, secteur et Paris entier, dans `docs/PERF.md`.
- Référence de conception pour la parallélisation : QSim distribuée en Rust/MPI de Laudan et al. (TU Berlin, 2024) et MATSim DSim (2025).
- Nouvelle crate : skill `dependency-vetting` d'abord.
