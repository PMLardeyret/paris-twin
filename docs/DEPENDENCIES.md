# Dépendances — lot V1.0 (VALIDÉ par PM sous conditions le 2026-11-18)

Date : 2026-11-17. Statut : **installé le 2026-11-18** par `test-engineer`, relu par `validator` (décision PM 2026-11-18) ; verrous `pipeline/uv.lock` et `engine/Cargo.lock` générés. Vérification initiale faite sans installer, par les API des registres (PyPI, crates.io, npm, GitHub) et en lisant les archives sources téléchargées dans un dossier isolé (hors dépôt). Règle de version : dernière version stable **publiée au plus tard le 2026-11-03** (≥ 14 jours avant le 2026-11-18 ; `exclude-newer = 2026-11-04T00:00:00Z` côté uv), épinglée exactement.

## Vérifications faites / non faites (lire d'abord)
Faites (étapes 1-3 du skill) : nom exact, dépôt source, licence, historique de versions, dates, mainteneurs ; pour les 11 crates Rust directes : somme SHA-256 de l'archive = celle du registre, `build.rs` lus, recherche de motifs réseau/exec/secrets ; pour 5 paquets Python purs (sdist) : SHA-256 conforme, hooks de build lus, motifs recherchés.
**Non faites à l'époque, faites depuis l'installation** (voir « Résultats d'installation ») : `cargo audit`, `pip-audit`. Toujours non faits : `mcp-scan` ; code source des paquets compilés (polars, pyarrow, numpy, shapely, scipy, scikit-learn, osmium : roues binaires, confiance fondée sur éditeur + historique, pas sur lecture) ; **code des dépendances transitives** (énumérées dans les verrous, dates de publication contrôlées, audits de vulnérabilités faits ; code non lu). Les actions GitHub sont épinglées par SHA de commit résolu (les tags sont mutables).

## Python (uv ; Python 3.12.14 installé par uv, validé par PM le 2026-11-18)
| Paquet | Version | Usage | Constats | Verdict |
|---|---|---|---|---|
| polars | 2.1.0 | tables, Parquet | éditeur officiel (pola.rs), 434 versions depuis 2021, licence MIT, roues | OK |
| pyarrow | 26.0.1 | Parquet/GeoParquet, échange polars | Apache Arrow (ASF), Apache-2.0, depuis 2017 | OK |
| geopandas | 1.2.0 | géométrie, appariement capteurs | sdist lu : backend setuptools standard, pas de hook réseau ; BSD-3 | OK |
| shapely | 2.2.0 | Hausdorff, tampons | projet historique (2007), BSD-3, roues GEOS | OK |
| osmium (pyosmium) | 4.3.2 | lecture OSM (brief V1.2) | osmcode.org, BSD-2, depuis 2012 ; nom PyPI `osmium` (pas `pyosmium`) vérifié | OK avec réserve : binaire non lu |
| numpy | 2.5.4 | calcul | NumFOCUS, BSD-3 ; 2.5.5 écartée (publiée il y a 2 j) | OK |
| scikit-learn | 1.9.1 | DBSCAN 30 m (V1.2) | BSD-3, depuis 2011 ; tire scipy, joblib, threadpoolctl | OK |
| scipy | 1.18.1 | transitive de scikit-learn, pas d'usage direct prévu | BSD-3, depuis 2010 | OK (transitive) |
| pytest | 9.2.0 | tests | sdist lu : hatchling, pas de hook ; `--pastebin` est une option explicite, jamais activée | OK |
| pytest-cov | 7.1.0 | couverture | sdist lu : `socket.gethostname()` local seulement | OK |
| ruff | 0.17.3 | lint + format | Astral, MIT ; 0.17.4/0.17.5 écartées (< 14 j). Aligner le hook pre-commit sur la même version | OK |
| pre-commit | 4.7.0 | hooks git | sdist lu : `setup.py` de 3 lignes ; MIT | OK |
| pip-audit | 2.10.1 (2026-06-10) | audit des vulnérabilités Python (outil de dev, après `uv.lock`) | PyPA (pypa/pip-audit), version ≥ 14 j | OK |
| **hypothesis** | (6.170.14) | tests de propriétés (Python) | **depuis peu, le sdist se compile avec maturin et embarque une extension Rust native** : surface supplémentaire pour un gain faible | **REFUS (écarté)** : tirages à graine fixe en pytest ; propriétés côté Rust via proptest |

## Rust (cible MSVC ; rustc 1.94.0 déjà installé, épingler `rust-toolchain.toml`)
| Crate | Version | Usage | Constats | Verdict |
|---|---|---|---|---|
| rayon | 1.12.0 | parallélisme (AG, rejeux) | rayon-rs, 676 M téléchargements, depuis 2015 ; SHA conforme ; pas de build.rs | OK |
| arrow | 60.1.0 (publiée 2026-10-28) | tableaux colonnes | Apache arrow-rs ; SHA conforme ; pas de build.rs direct ; **version exacte retenue, identique à parquet**, aucune version plus récente | OK avec réserve : arbre transitif large |
| parquet | 60.1.0 (publiée 2026-10-28) | sorties Parquet | même dépôt ; **même version qu'arrow** (obligatoire) | OK avec réserve : idem |
| serde | 1.0.229 | sérialisation | dtolnay ; SHA conforme ; build.rs : écrit `OUT_DIR/private.rs` + sonde rustc | OK |
| serde_json | 1.0.157 | config/JSON | build.rs : cfg d'architecture seulement ; 28 déc. 2026 (ADR-010) : 1.0.154 → 1.0.157 (RUSTSEC-2026-0649/0650/0659), dtolnay, publiée le 7 déc. (21 j), `cargo audit` sans avis serde_json | OK |
| clap | 4.6.7 | CLI `cargo run -p cli` | clap-rs ; SHA conforme ; pas de build.rs ; `stdio-fixture.rs` = binaire de test non installé | OK |
| rand | 0.10.3 | tirages | rust-random ; SHA conforme | OK |
| rand_chacha | 0.10.0 | PRNG déterministe, graine (règle 3) | idem | OK |
| anyhow | 1.0.104 | erreurs (cli) | build.rs : sonde `rustc` seulement | OK |
| thiserror | 2.0.21 | erreurs (core) | idem | OK |
| proptest | 1.12.0 | tests de propriétés (dev uniquement) | SHA conforme ; pas de build.rs | OK |
| cargo-audit | 0.22.2 (2026-06-05) | audit RustSec (outil de dev, après `Cargo.lock`) ; `cargo install --locked cargo-audit@0.22.2` | rustsec/rustsec ; 0.23.0 écartée (publiée il y a 8 j) | OK avec réserve : arbre transitif propre, SHA-256 relevé : voir « Résultats d'installation » |

Pas de crate `toml` : la config de paramètres est exportée en JSON par le pipeline (`tomllib`) et lue par le moteur via `serde_json` (DEC-log).
Pas de `unsafe` ajouté par nous ; `rand` 0.10.4 et `clap` 4.6.8 (publiées < 3 j) écartées.

## Web (vendorisé, sans npm à l'exécution)
| Élément | Version | Usage | Constats | Verdict |
|---|---|---|---|---|
| deck.gl | 9.4.1 (publiée 2026-10-28) | vue d'ensemble 60 i/s (V1.9) | visgl, MIT, scripts npm : `build`, `build-bundle`, `prepublishOnly` seulement (aucun `postinstall`) ; 10 mainteneurs | OK avec réserve (maintenue par PM ; installé en V1.9, pas encore installé) : récupérer le bundle autonome, noter son SHA-256 ici, ne rien exécuter de `npm install` ; décision DEC-log possible vers three.js si le bundle pose problème |

## CI et hooks
| Élément | Version | Usage | Constats | Verdict |
|---|---|---|---|---|
| actions/checkout | v7.0.1 (2026-07-20) | CI | GitHub officiel ; épingler par SHA | OK |
| astral-sh/setup-uv | v10.3.1 (2026-10-21, ≥ 14 j) | CI | Astral ; épingler par SHA | OK |
| dtolnay/rust-toolchain | v1 (2022) | CI | seul tag existant, mutable : **épingler par SHA obligatoire** | OK avec réserve |
| Swatinem/rust-cache | v2.9.2 (2026-08-06) | cache CI | communautaire, large usage ; épingler par SHA | OK avec réserve |
| astral-sh/ruff-pre-commit | v0.17.3 | hook ruff | = version ruff ci-dessus | OK |
| gitleaks | action gitleaks/gitleaks-action v3.0.0 (2026-05-30), **CI seulement**, SHA résolu : voir « Résultats d'installation » | secrets | le hook pre-commit gitleaks se construit avec Go (installé par pre-commit) : écarté, condition PM n°5 | OK avec réserve : action non lue ; hook local retiré |
| cargo fmt, clippy | inclus dans rustc 1.94.0 | hook / CI | rustup officiel | OK |
| uv | 0.12.17 | gestionnaire Python | déjà installé (non touché) ; a téléchargé Python 3.12.14 (python-build-standalone, Astral) au premier `uv sync` | OK (téléchargement validé par PM le 2026-11-18) |

## Décisions attendues de PM
Validés tels quels : refus d'hypothesis, scikit-learn (+ scipy), deck.gl, Python 3.12 via uv.

## Réserves acceptées par PM
- RUSTSEC-2026-0543 : `chrono 0.4.45` « unmaintained », transitive d'arrow/parquet 60.1.0 (accepté 2026-11-18). `pip-audit` + `cargo audit` relancés à chaque porte ; toute vraie vulnérabilité = arrêt.

## Procédure d'installation (décision PM 2026-11-18)
1. `test-engineer` installe ; `validator` relit.
2. Génération de `uv.lock` / `Cargo.lock`, puis `pip-audit` + `cargo audit` : **résultat montré à PM avant tout commit des verrous ; toute vulnérabilité connue = arrêt.**
3. Transitives contrôlées (dates de publication), SHA des actions GitHub résolus, ce fichier complété avant commit : fait, voir ci-dessous.

## Résultats d'installation (2026-11-18)
- **SHA des actions (commits résolus par `gh api`)** : actions/checkout v7.0.1 = `3d3c42e5aac5ba805825da76410c181273ba90b1` ; astral-sh/setup-uv v10.3.1 = `18d369b23da25a81e9458561248e1aafff6a70fa` (uv 0.12.17 imposé) ; dtolnay/rust-toolchain v1 = `683b588c487a69d01f6c6ddf40f036ff682cc2c8` ; Swatinem/rust-cache v2.9.2 = `6323deb102c322ba6fcbdcafc7e3dddab59af2b6` (tag annoté déréférencé) ; gitleaks/gitleaks-action v3.0.0 = `e0c47f4f8be36e29cdc102c57e68cb5cbf0e8d1e` (GITLEAKS_VERSION 8.30.1) ; astral-sh/ruff-pre-commit v0.17.3 = `25bcf95026b96e2dd3c0aec3090c3d6ef6ca2e6c`.
- **cargo-audit 0.22.2** : installé par `cargo install --locked` ; SHA-256 de `cargo-audit.exe` = `9bd1e563f1791b103a42004b58ae571d5f1b51c2bb4e9757f844aaed384182e5`.
- **Transitives Python** : `exclude-newer = "2026-11-04T00:00:00Z"` dans `pipeline/pyproject.toml` (règle : publiée au plus tard le 2026-11-03, étendue au verrou) ; versions directes inchangées. `pip-audit -r` sur le verrou exporté (`uv export --frozen`, 62 paquets, `--no-deps`) : aucune vulnérabilité connue, code 0 (`docs/reports/V1.0_audit_v2.md`).
- **Réserve : hatchling supprimé, projet non empaqueté** (`[tool.uv] package = false`, pas de `[build-system]`) ; pytest trouve le code via `pythonpath`.
- **Rust** : crate du moteur nommée `twin-core` (`core` masquerait la bibliothèque standard). `cargo audit` (code 0, 176 crates) : 0 vulnérabilité, 1 avertissement `chrono 0.4.45` non maintenu (RUSTSEC-2026-0543, transitive, accepté par PM).
- **Fraîcheur de `Cargo.lock`** : méthode = `python -I tools/check_lock_freshness.py` (stdlib seule ; API crates.io, ≤ 1 requête/s, date de publication de chaque version verrouillée ; limite : aucune version publiée à partir du 2026-11-04). 174 crates de source registry (+ 2 locales). Premier passage : 21 crates fautives, aucune dépendance directe du lot. Rétrogradées par `cargo update -p <crate>@<v> --precise` : bit-vec 0.10.2→0.10.1, brotli 9.1.3→9.1.1, brotli-decompressor 6.3.2→6.2.0, bumpalo 3.20.4→3.20.3, bytes 1.12.2→1.12.1, cc 1.11.2→1.11.0, clap_lex 1.1.2→1.1.1, errno 0.3.15→0.3.14, flate2 1.1.11→1.1.10, itoa 1.0.19→1.0.18, lz4_flex 0.14.2→0.14.0, regex 1.13.2→1.13.1, regex-automata 0.4.19→0.4.18, regex-syntax 0.8.12→0.8.11, syn 3.0.10→3.0.9, toml_datetime 1.1.3→1.1.2, toml_edit 0.25.19→0.25.17, winnow 1.0.5→1.0.4, zstd 0.14.4→0.14.3, zstd-safe 8.3.0→8.2.0, zstd-sys 2.1.3→2.1.2. Résultat final : 0 crate publiée après le 2026-11-03, 0 date inconnue ; fmt, clippy -D warnings, `cargo test --locked`, `cargo audit` verts (`docs/reports/V1.0_audit_v3.md`). Le script est à relancer à chaque modification du verrou.

## SUMO (N4a, 2026-11-22) : avis docs/reports/N4a_vetting_sumo_v1.md
| Paquet | Version épinglée | Usage | Constats | Verdict | Date |
|---|---|---|---|---|---|
| eclipse-sumo | 1.28.0 (sha256 c8c898237d0a98f7f87ae762195a62114baca7b54394a430a06bbfc166145aa8) | simulateur SUMO (netconvert, sumo) pour N4b | DLR / eclipse-sumo, EPL-2.0 OR GPL-2.0-or-later, tag v1_28_0 présent, pas de sdist, pas de .pth, pip-audit sans vulnérabilité ; binaires (.exe/.dll) non lus, provenance PyPI absente (404) | OK avec réserve (décision PM) | 2026-11-22 |
| sumo-data | 1.28.0 (sha256 48120c1b0174fe7af69a5711d936fc4d3b6d41f28e48326602d7d6d6b6efcc42) | données SUMO (dépendance d'eclipse-sumo) | 0 .py, données et DLL ; pip-audit sans vulnérabilité | OK avec réserve (idem) | 2026-11-22 |

**Provenance (P5, 2026-11-23)** : eclipse-sumo 1.28.0 wheel win_amd64 re-téléchargé (`pip download --no-deps`, dossier neuf hors dépôt) : SHA-256 = c8c898…145aa8, CONCORDE avec PyPI. Hash publié par l'éditeur pour la wheel : NON PUBLIÉ (le dossier officiel `sumo.dlr.de/releases/1.28.0/` ne contient que la source, le .msi, le .zip et le .pkg, avec leur `.sha256` et `.asc`). Source de vérification : `docs/reports/N4a_provenance_v1.md`.

Installation hors dépôt : `C:\Users\pierr\sumo-env` (venv, `pip install --require-hashes --only-binary=:all:`). Non installés : traci, libsumo, sumolib (à vetter avant N4b si utilisés).

## Mise à jour du 28 déc. 2026 (ADR-010)
| Paquet | Version | Usage | Vérifications | Verdict |
|---|---|---|---|---|
| filelock (transitive, dev) | 4.3.0 | verrou de fichiers (outils de dev) | PyPI : attestation de provenance `tox-dev/filelock` (release.yaml) ; publiée le 22 nov. (36 j) ; 0 avis contre 30 sur 4.2.7 ; `pip-audit` propre ; exception `exclude-newer-package` | OK |

`tools/check_lock_freshness.py` signale désormais serde_json 1.0.157 : sa limite par défaut (4 nov.) date du lot initial ; la règle des 14 jours est respectée.
