# NOTICE: rights, data sources and attributions

Prepared on 9 December 2026, when the repository became public. This file states intent and gives credit; it is not legal advice.

## Code and documents

© 2026 Pierre-Marie Lardeyret. All rights reserved.

This repository holds a master's thesis in progress (EDHEC Business School, defence by 30 June 2027). You are welcome to read it and to cite it with attribution. For any other use (copy, reuse, redistribution), please ask first. An open-source licence may be chosen after the defence.

## Data sources

No raw data is stored in this repository: `data/raw/` and `data/processed/` are git-ignored. [data/SOURCES.md](data/SOURCES.md) lists every source file with its URL, licence, download date and SHA-256.

| Source | Publisher | Licence | Role in the project |
|---|---|---|---|
| Road counts, hourly flow and occupancy, 2023 to 2025, and the sensor reference file | Ville de Paris, Direction de la Voirie et des Déplacements (opendata.paris.fr) | ODbL 1.0 | Observed traffic for calibration and validation; sensor locations |
| Multimodal counts, 2023 to 2025 | Ville de Paris (opendata.paris.fr) | ODbL 1.0 | Additional counting sites |
| Traffic-signal inventory ("Signalisation lumineuse tricolore") | Ville de Paris (opendata.paris.fr) | ODbL 1.0 | Signalised junctions and their signal heads |
| Traffic composition ("Compositions du trafic à Paris") | Ville de Paris (opendata.paris.fr) | Not specified by the publisher; used for research, with the City cited as source | Vehicle mix |
| OpenStreetMap extract for Île-de-France (Geofabrik) | © OpenStreetMap contributors | ODbL 1.0 | Road network |
| BD TOPO®, road sections of Paris | IGN | Licence Ouverte / Open Licence 2.0 (Etalab) | Number of lanes |
| MOBPRO, population census 2023, commuting flows | INSEE | Licence Ouverte / Open Licence 2.0 (Etalab) | Provisional demand |

Planned, not used yet: the eqasim synthetic population pipeline for Île-de-France (code under GPL-2.0) and the Île-de-France Mobilités GTFS feed (ODbL).

Attribution lines:

- Contains information from OpenStreetMap, © OpenStreetMap contributors, available under the Open Database License: <https://www.openstreetmap.org/copyright>.
- Source : Ville de Paris, Direction de la Voirie et des Déplacements, données ouvertes (opendata.paris.fr), licence ODbL.
- Source : IGN, BD TOPO®.
- Source : Insee, recensement de la population 2023, fichier détail « Mobilités professionnelles ».

## Derived tables, maps and figures published here

Some files in this repository are derived from the sources above:

- tables: `docs/reports/H9_capacite_v1.csv`, `docs/reports/H9_capacite_provenance_v1.json`, `docs/reports/H10_phases_v1.csv`, `docs/reports/H8_demitours_v3_exceptions.csv`, `docs/reports/H8_demitours_v4_exceptions.csv`, `docs/reports/K3_doublons_v1.csv`, `docs/reports/K3_doublons_v2.csv`, and the station lists in `data/splits.json` and `data/splits_proposal_adr008.json`;
- maps and figures: the files in `docs/figures/`;
- tables inside the reports in `docs/reports/`.

They combine City of Paris open data and OpenStreetMap data, both under the ODbL, and in places IGN data. To the extent that the tables are derivative databases within the meaning of the ODbL, they are offered under the same licence, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Maps and figures carry the attribution lines above.

## Third-party software

No third-party source code is copied into this repository. Dependencies are listed with pinned versions in [docs/DEPENDENCIES.md](docs/DEPENDENCIES.md), `engine/Cargo.lock` and `pipeline/uv.lock`; each keeps its own licence.

## Use of AI

Most of the code and reports were written by AI agents (Claude Code) under the author's direction. The uses are logged in [docs/AI_LOG.md](docs/AI_LOG.md).
