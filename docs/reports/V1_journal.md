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

## V1.2 v2 (connexité) et V1.6 (demande provisoire) — 2026-11-18
- Fait : composante principale étiquetée (11 763 nœuds, 21 697 arêtes ; 897 hors composante, 331 exclues, rien supprimé) ; demande provisoire 59 zones, 1 407 740 trajets/j, facteur 2,388 (r station = 0,18).
- Vérifié par : validator (V1.2 v2, 10 mutants tués) ; V1.6 sans validator (contrôle en V1.8).
- Non vérifié : 39 arêtes reconnectables non traitées ; 5 carrefours à feux hors composante ; polygones d'arrondissements.

## V1.5 — moteur Rust V1 — 2026-11-18
- Fait : file par arête, feux Webster `reconstructed`, routage temps à vide + retard, rotation d'interblocage étiquetée, occupation de boucle virtuelle, Parquet ; 11 tests de vérité, 5 lib.
- Chiffres clés : Webster 1,0151/1,0202/1,0166 (limite 1,05) ; Paris 30 000 trajets/h : tout arrive, 30 km/h ; 50 000 : blocage persistant sous routage figé ; 2,4-3,0 s/h simulée.
- Vérifié par : validator, 3 passages (REFUSÉ ×3 : tests, seuil t5, chiffres de doc) ; code validé au dernier passage, corrections de rédaction relues par le PM-manager sans relecture complète.
- Non vérifié : M19 survit ; occupation de boucle plafonnée à 0,73 ; jam_spacing 7,5 m (source à vérifier) ; pas de domaine de surcharge garanti (rupture dès V/C ≈ 1,07).

## V1.7 — performance (+ V1.6 v2) — 2026-11-18
- Fait : colonnes origin_edge/destination_edge (V1.6 v2, 0 non-routable) ; moteur lit les arêtes ; PERF.md étendu ; option --trips / --sector-edges (frontière figée approchée).
- Chiffres clés : Paris 8-9 h, 80 216 trajets : 7,0 s mur (18 fils), 28,9 s pour 12 graines, RAM 281-507 Mo ; vidange 3 h : 80 % arrivés, 5,1 k coincés, 19 km/h à 8 h puis blocage partiel (~16 000 véhicules, cause non diagnostiquée) ; secteur 0,04-0,08 s ; AG : 140-1 280 h-cœur (570-5 100 avec grille), 91-147 h mur sur le PC.
- Vérifié par : agent seul (mesures, exit 0 ; fmt, clippy, 23 tests) ; première série invalidée (colonnes lues à tort), conservée étiquetée ; pas de validator (jalon hors liste ; V1.8 contrôle).
- Non vérifié : frontière figée approchée ; pic RAM non profilé ; coût de l'itération adaptative ; portes suspectes du blocage.

## V1.8 — comparaison simulé/observé (2026-11-18)
- Fait : `pipeline/calib_report.py` + 20 tests (couverture 96 %), rapport v1 (REFUSÉ) puis v2, 3 figures ; 24 fenêtres horaires × 3 graines, demande provisoire, sans split ni calage, sans SQV.
- Chiffres (bruts) : GEH<5 pointe 11,38 % (cible 70 %) ; somme pointe 5 h −55,9 % (h8 : −51,49 %) ; états 78,3 % mais NON INFORMATIF (kappa 0,088, référence « fluide » 84,2 %) ; vitesse hors périph. 7,26 km/h (cible 9,6 ± 15 %), manquée.
- Vérifié par : validator (REFUSÉ 1er passage : verdicts états/vitesse, couverture 49 % ; 2e passage SIGNÉ AVEC RÉSERVES : 14 mutants tués, chiffres recalculés).
- Non vérifié : 10 graines (3 faites), règle 2 « pas de gridlock » non tenue (51-69 k véhicules en route en pointe), biais des fenêtres (méthode la plus favorable : 0,50 vs 0,41/0,20), définition de vitesse de la Ville.
- Besoin sim-engineer : blocage persistant dès la nuit ; 568 arêtes > plafond d'occupation 0,733.

## V1.9 — visualisation web (2026-11-18)
- Fait : `web/` (Canvas 2D, 3,0 Mo), `pipeline/pipeline/web_export.py`, 8 tests (98 %), capture `docs/figures/V1.9_web.png` ; 22 594 arêtes, 23 tranches horaires, 872 capteurs, 6 zones, 2 116 carrefours `reconstructed`.
- Vérifié par : tests + ruff (107 passed). Pas de validator (aucun chiffre de résultat).
- Non vérifié : fluidité 60 i/s, clic capteur, lecture animée (à tester par PM en vrai navigateur) ; débordement du panneau latéral.
