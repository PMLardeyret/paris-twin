# Journal V1 (5 lignes par jalon)

## V1.0 — squelette et lot de dépendances (2026-11-18)
- Fait : pipeline (uv, Python 3.12.14, 62 paquets verrouillés), engine (cargo, `twin-core` + `cli`, 176 crates verrouillées), CI GitHub, pre-commit, lot validé par PM.
- Chiffres clés : pip-audit 0 vulnérabilité ; cargo audit 0 vulnérabilité + 1 avertissement accepté (chrono, RUSTSEC-2026-0543) ; 21 crates rétrogradées (règle des 14 jours) ; CI verte (python, rust, gitleaks) au push d2f5434.
- Vérifié par : validator (3 relectures, dernier refus purement rédactionnel corrigé, V1.0 validé par PM) ; pre-commit --all-files vert.
- Non vérifié : transitives non relues une à une ; deck.gl non installé (V1.9).
- Durée : ~1 jour (dont 3 relectures).

## V1.1 — comptages nettoyés (2026-11-18)
- Fait : intégrité de data/raw/ (lecture seule), `pipeline/counts.py`, `data/processed/counts.parquet` (50 574 859 lignes, non versionné), 16 tests (couverture 96 %).
- Chiffres clés : lignes finales 17 245 419 / 15 110 381 / 18 219 059 (2023/24/25), 2 420 stations en 2025 ; écart à archive-v1 = 0.
- Vérifié par : validator (recomptage awk indépendant 2025, 11/12 mutants détectés, 6/14 hashes recalculés) ; VALIDÉ avec réserves, corrigées (test, rédaction, params_proposal).
- Non vérifié : 8 hashes bruts non recalculés par le validator ; sensibilité 18/22 h non produite ; constantes 20 h, q>8000, règle des doublons = choix de travail à valider par PM.
- Durée : ~1,5 h agents + 1 h validator (un blocage watchdog).

## V1.2 — réseau et carrefours (2026-11-18)
- Fait : extrait Geofabrik IdF (base OSM 2026-11-17, SHA dans data/SOURCES.md), `network.py`, `intersections.py`, 29 tests verts ; secteur vide.
- Chiffres clés : 22 594 arêtes orientées, 12 526 nœuds, 2 116 carrefours à feux, 39 portes (~35 attendues), périphérique 71,8 km orientés ; sorties déterministes (SHA identiques sur 2 exécutions).
- Vérifié par : data-engineer (tests, ruff) ; pas de validator (aucun chiffre du mémoire).
- Non vérifié : connexité forte, sens uniques vs terrain, 39 portes à trier, 101 carrefours > 50 m de leur nœud, 48 % de voies par défaut ; pas de chiffres d'archive-v1 à comparer.
- Durée : ~1 h.

## V1.4b — appli de relevé terrain (2026-11-18)
- Fait : `tools/survey/index.html` (hors ligne, sans dépendance, export CSV ms), README, 3 tests.
- Vérifié par : tests (colonnes = skill field-survey, export exécuté sous Node), ruff ; pas de validator (aucun chiffre).
- Non vérifié : usage sur téléphone réel (PM avant le 26 nov.), tactile, téléchargement iOS/Android, persistance après rechargement. Écart au skill : event `note` en plus des 4 valeurs.
- Durée : ~2 min agent.

## V1.3 — appariement capteurs ↔ arêtes (2026-11-18)
- Fait : `matching.py`, `fiche.py`, `hausdorff_sym.py`, 59 tests ; règle stricte (décision PM) : 876 représentants matched / 475 ambigus / 55 non appariés ; `usable` 895 (876 + 19 multimodaux), `usable_sensibilite` 980 ; fiche PM générée.
- Chiffres clés : 1 406 stations indépendantes (écart 0) ; matched +3,9 % vs archive-v1 (843), > 1 % et non expliqué au-delà réseau/méthode ; Hausdorff symétrique 697/876.
- Vérifié par : validator (4 passages : 3 REFUSÉ puis VALIDÉ avec réserves) ; recomptage indépendant, 14 mutants tués.
- Non vérifié : 100 arcs au sens peut-être inversé, 34 multimodaux imputés, orientation amont-aval du référentiel, mutant hachage `<f2`, fiche PM (à remplir), R3.
- Durée : ~3 h agents + 1,5 h validator.

## V1.4 — carte des secteurs candidats (2026-11-18)
- Fait : `sectors.py`, 6 tests, `docs/figures/secteurs_candidats.html` (1,36 Mo), 6 zones classées ; `secteur` toujours vide.
- Chiffres clés : 2 415 fenêtres de 1,5 km, 251 valides (≥ 30 stations usable, ≥ 20 carrefours) ; zone 1 Rapée/Austerlitz/Bercy (44 stations, 62 carrefours), 2 Kléber/Iéna, 3 Exelmans/Versailles, 4 Raspail/Montparnasse, 5 Magenta/fg St-Martin, 6 Masséna/Tolbiac.
- Vérifié par : data-engineer (zone 1 recalculée en Python pur) ; pas de validator (jalon hors liste).
- Non vérifié : arrêté des axes préfectoraux introuvable → carte SANS exclusion (à valider PM) ; poids du score = choix de travail ; archive-v1 n'a pas de carte de candidats à comparer ; multimodaux non comptés ; ADR-003 non choisi.
- Durée : ~20 min.
