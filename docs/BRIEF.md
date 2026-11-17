# Brief maître — paris-twin, V1 de bout en bout

> Document de référence pour la construction autonome de la V1. Lire en entier avant de commencer. Il prime sur toute habitude de l'agent ; `CLAUDE.md` et `docs/decisions/` priment sur lui.

## 1. Mission
Construire un jumeau numérique du trafic routier de **Paris intra-muros** (+ périphérique) : un simulateur à files d'attente en Rust qui simule 100 % de la demande, des feux à temps fixe, des capteurs appariés, et une visualisation web statique. La V1 n'a pas à être calée : elle doit **tourner de bout en bout, être testée, et dire honnêtement ce qui n'est pas encore vrai**.

La question du mémoire (ne pas dériver) : un jumeau validé sur le trafic observé peut-il guider une politique de feux qui change le comportement des conducteurs ? Les étapes après la V1 : calage, optimisation génétique, adaptation (reports, évaporation).

## 2. Ce qui existe déjà (ne pas refaire)
- `data/raw/` : comptages routiers permanents 2023-2025 (+ 2024 pour les JO), référentiel des tronçons, inventaire des feux, compositions du trafic, multimodal, MOBPRO ; hashes dans `data/SOURCES.md`. **Ne jamais supprimer ni retélécharger** sans contrôle d'intégrité préalable (skill `data-archive`) : la Ville ne garde en ligne que 13 mois glissants.
- `data/params.toml` : constantes sourcées, verrouillées (PM seul).
- `docs/decisions/ADR-*.md` : décisions déjà prises par PM (périmètres, traitement des capteurs). Elles s'appliquent telles quelles.
- `docs/reports/archive-v1/` : rapports de la première tentative (téléchargement, nettoyage, appariement, carte des candidats) — chiffres de référence pour vérifier que la V1 retrouve les mêmes ordres de grandeur (ex. 1 406 stations indépendantes en 2025, 843 arcs observés).
- `../paris-twin-archive/` (si présent) : ancien dépôt, **lecture seule**. On peut s'inspirer de sa logique (nettoyage, appariement : ~99 % de couverture de tests) mais tout code est réécrit proprement dans la nouvelle structure, avec ses tests.
- `data/field/` (si présent) : relevés terrain de PM, verrouillés.

## 3. Structure du dépôt
```
pipeline/        Python 3.12, uv, polars + pyarrow, geopandas/shapely, pyosmium ; un module par étape, CLI par argument
engine/          workspace Rust (cible MSVC) : crate `core` (modèle, feux, routage, sorties), crate `cli` (exécutions, graines) ; rayon ; sorties Parquet
web/             site statique : HTML + modules ES, sans build ni serveur ni clé d'API ; deck.gl (ou three.js) vendorisé ; données binaires précalculées dans web/data/ (non versionné)
tools/survey/    appli de relevé terrain : une page HTML hors ligne, sans dépendance
tests/           pytest (pipeline) ; les tests Rust vivent dans engine/
data/raw/        données brutes (hors git) · data/processed/ : produits intermédiaires Parquet (hors git)
demand/          matrices de demande (hors git)
results/         sorties de simulation (hors git) ; figures versionnées dans docs/figures/
docs/reports/    rapports versionnés <étape>_vN.md (jamais écrasés)
```
Commandes : `uv run python -m pipeline.<module>` (pas de `make` sous Windows), `cargo run -p cli --release -- <args>`.

## 4. Périmètre de la V1 (ordre imposé ; un commit par jalon, tests verts)
| Jalon | Contenu | Critère de sortie |
|---|---|---|
| V1.0 | Squelette : uv, ruff, pytest, cargo workspace, CI GitHub (pytest + ruff + fmt + clippy + test), pre-commit (ruff, gitleaks, cargo fmt). **Lot unique de dépendances** (Python et Rust), versions épinglées, chacune passée au skill `dependency-vetting`, listé dans `docs/DEPENDENCIES.md` et **validé une fois par PM** | CI verte ; `DEPENDENCIES.md` approuvé |
| V1.1 | Données : contrôle d'intégrité de `data/raw/` (skill `data-archive`) ; nettoyage des comptages selon ADR-002 (décalage horaire, changements d'heure, `etat_barre`, journées ≥ 20 h, doublons) → `data/processed/counts.parquet` | rapport ; écart aux chiffres de `archive-v1` < 1 % ou expliqué |
| V1.2 | Réseau : extrait OSM Île-de-France Geofabrik daté et hashé dans `data/raw/osm/`, lu avec pyosmium ; Paris intra-muros + périphérique ; fusion des arêtes courtes ; voies par défaut selon la classe de voie si `lanes` absent (consigné dans DEC-log) ; vitesses ; capacité de stockage ; ~35 portes ; attribut `secteur`. Feux de l'inventaire regroupés en carrefours (DBSCAN 30 m puis nœud OSM le plus proche). Feux éteints en zone 30 : seulement si deux versions de l'inventaire sont disponibles, sinon étiqueté « non fait » | `data/processed/network_paris.parquet`, `data/processed/intersections.parquet` ; nombres d'arêtes, de carrefours, de portes |
| V1.3 | Appariement capteurs ↔ arêtes selon ADR-002 (Hausdorff 20 m, représentant apparié d'abord, `observe=false` pour les doublons) | `data/processed/sensor_edges.parquet` ; rapport d'ambiguïtés ; fiche de vérification pour PM (10 tirés au hasard + ambigus) |
| V1.4 | Carte des secteurs candidats : fenêtres de 1,5 km regroupées en zones distinctes ; ≥ 30 stations avec débit, ≥ 20 carrefours à feux ; axes préfectoraux exclus si `data/raw/axes_prefectoraux/` existe (sinon chercher l'arrêté du préfet de police, citer l'URL, étiqueter « à valider par PM », ou produire la carte sans exclusion en le disant). Confirme ou infirme le secteur provisoire choisi par PM (ADR-003) | `docs/figures/secteurs_candidats.html` (< 10 Mo) ; 3 à 6 zones classées |
| V1.4b | Appli de relevé terrain (skill `field-survey`) : une page HTML hors ligne, un bouton par couleur et par tête de feu, horodatage à la milliseconde, export CSV au format du skill. **À livrer avant le 26 nov.** | `tools/survey/index.html` ; PM la teste sur son téléphone |
| V1.5 | Moteur V1 : file d'attente par arête (stockage + écoulement), règle de véhicule coincé (300 s, comptée), feux à temps fixe (base Webster par classe de voie, étiquetée `reconstructed`), plus court chemin en temps, graine, sorties Parquet par (arête, heure, graine) : débit, occupation, vitesse, temps perdu | 5 tests de vérité verts (conservation ; Webster selon `sim-engineer.md` : arrivées de Poisson, retard à C₀ ≤ 1,05 × minimum ; diagramme fondamental ; déterminisme ; pas de gridlock) |
| V1.6 | Demande provisoire, **étiquetée « provisoire »** : zones = 20 arrondissements + portes ; MOBPRO pour les navettes ; modèle gravitaire doublement contraint sur les temps à vide ; profil horaire tiré des comptages ; un seul facteur d'échelle ajusté sur les arcs observés. En attendant eqasim ≥ 1.6.0 sur le serveur | `demand/provisional.parquet` ; méthode et limites documentées |
| V1.7 | Performance : temps pour 1 h de pointe avec la demande V1.6, secteur seul et Paris entier, sur le PC de PM | `docs/PERF.md` ; projection h-cœur pour l'AG (ADR-001) |
| V1.8 | Premier rapport simulé vs observé (skill `calibration-report`), toutes stations confondues, **sans split** (les splits arrivent en phase 2), sans calage | `docs/reports/V1.8_comparaison_v1.md` : GEH par tranche, états, vitesses — chiffres bruts, pas de conclusion |
| V1.9 | Visualisation : relecture d'une journée simulée sur Paris (état de trafic par arête et par tranche de 15 min, un octet par arête et par tranche, ~10 Mo), capteurs superposés (observé vs simulé), secteurs candidats ; option : bâtiments Apur extrudés. Fluidité à vérifier par PM (objectif 60 images/s en vue d'ensemble) | `web/` lançable par `python -m http.server` ; capture dans `docs/figures/` |

**Hors V1** : calage SPSA et correction OD, eqasim complet, AG, adaptation, évaporation. Ne pas commencer.

## 5. Règles de la construction autonome
1. **Tu décides les choix techniques par défaut** (bibliothèques du lot V1.0, formats, structures, paramètres de méthode non physiques) et tu les consignes dans `docs/decisions/DEC-log.md` (date, choix, raison, alternative écartée). Ne pas interrompre PM pour ça.
2. **Tu demandes à PM, sans t'arrêter de travailler sur ce qui n'en dépend pas,** pour : confirmer le secteur ; toute valeur de `data/params.toml` ; dépenser de l'argent ou louer une machine ; toute dépendance hors du lot V1.0 approuvé (après `dependency-vetting`) ; supprimer des données ; tout ce qui contredit un ADR. Les questions vont dans `docs/STATUS.md` (« Décisions attendues de PM ») et dans ton compte rendu.
3. **Vérifie tout ce que tu affirmes** : relance les tests, recalcule au moins trois chiffres de chaque rapport ; `validator` relit chaque jalon qui produit un chiffre (V1.1, V1.3, V1.5, V1.8).
4. **Si un jalon bloque** plus de deux tentatives, documente le blocage, passe au jalon suivant s'il n'en dépend pas, et remonte-le dans le rapport final.
5. **Budget** : `scout` pour explorer, un sous-agent à la fois, pas d'agent teams ni de `/batch`. Rapports de jalon ≤ 15 lignes.
6. **Honnêteté** : toute valeur provisoire, reconstituée ou non vérifiée est étiquetée comme telle dans les fichiers et les figures.
7. **Git** : jamais de `git add -A` ; ajouter les fichiers nommément ; aucun fichier > 10 Mo commité.

## 6. Rapport final de la V1 (`docs/reports/V1_FINAL_v1.md`)
Fait / vérifié par qui et comment / **non vérifié** / décisions techniques prises (renvoi au DEC-log) / décisions attendues de PM / temps et tokens consommés si connus / prochaines étapes proposées. Puis mise à jour de `docs/STATUS.md`.
