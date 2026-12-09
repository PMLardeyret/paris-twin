# paris-twin

**A digital twin of Paris road traffic, built to test one thing: does a traffic-signal plan optimised on a validated model still pay off once drivers react to it?**

[![ci](https://github.com/PMLardeyret/paris-twin/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/PMLardeyret/paris-twin/actions/workflows/ci.yml)

Master's thesis in progress by [Pierre-Marie Lardeyret](https://github.com/PMLardeyret), EDHEC Business School (Master in Management and MSc in Data Analytics & Artificial Intelligence, 2026-2027).
Registered title: *Can a Digital Twin Validated on Observed Traffic Guide a Policy That Changes Driver Behaviour? Traffic Signal Optimisation in Paris Under Driver Adaptation.*

> [!IMPORTANT]
> **Status on 9 December 2026: work in progress.** The engine, the data pipeline and the validation protocol exist. The model is **not calibrated yet**, and **no figure in this repository is a research result**. Next milestone: a go/no-go decision on the custom engine on 22 December 2026.

![Static web viewer: simulated occupancy over Paris and counting stations](docs/figures/V1.9_web.png)

*Static web viewer, 8 am slot. Lines: simulated occupancy per road segment. Dots: counting stations, blue when the simulation is below the observed flow, grey within ±20%, red above. Black squares: candidate study sectors. The red banner is drawn by the viewer itself: "PROVISIONAL demand, engine V1, no calibration, no conclusion".*

## The question

A signal plan optimised in a simulator is judged against the traffic that simulator was given. Once the plan is on the street, drivers re-route and some trips disappear. The thesis measures the gap between the gain of an optimised plan **with demand frozen** and the gain of the same plan **once drivers have adapted**.

**Validate → Optimise → Let drivers react → Explain.**

1. **Validate** a simulator of Paris against the City's loop-detector counts (flow and occupancy) and its published average speed, on days and stations set aside in advance.
2. **Optimise** fixed-time signal plans in one study sector with a genetic algorithm, under the French signal regulations.
3. **Let drivers react**: replay the 50 best plans over the whole city, with navigation-style re-routing and bounded traffic evaporation. The 2024 Olympic Games serve as a natural experiment.
4. **Explain** where the gain goes.

## Where it stands

| Piece | State on 9 December 2026 | Evidence |
|---|---|---|
| Road network | Paris inside the ring road, plus the ring road, from OpenStreetMap: 12,526 nodes, 22,594 edges, 2,116 signalised junctions | [network report](docs/reports/V1.2_network_v2.md) |
| Sensors | City of Paris hourly counts, 2023 to 2025. 2,001 stations with a flow series reduce to 1,406 independent ones once duplicated series are grouped; of these, 876 are matched to a network edge, 475 are ambiguous and 55 unmatched | [matching report](docs/reports/V1.3_matching_v1.md) |
| Engine | Rust, one queue per edge (storage and discharge), fixed-time signals, no rendering, bit-for-bit deterministic for a given seed, in sequence or in parallel. One peak hour of Paris (80,216 trips) takes 7.0 s per seed on a laptop | [truth tests](engine/core/tests/truth.rs), [V1 final report](docs/reports/V1_FINAL_v1.md) |
| Demand | Provisional, and labelled as such: a gravity model on INSEE commuting flows. The planned prior is a synthetic population (eqasim) plus layers for other vehicle classes, corrected within bounds by the counts | [demand report](docs/reports/V1.6_demande_v3.md) |
| Signal plans | No public dataset gives signal timings for Paris. Plans are reconstructed (Webster, by road class) and labelled `reconstructed` | [timing research](docs/TIMING_RESEARCH.md), [signals.rs](engine/core/src/signals.rs) |
| Study sector | Chosen and signed: a 1.5 km window around boulevard de Magenta, with 44 stations with a flow series and 75 signalised junctions | [ADR-003](docs/decisions/ADR-003_secteur_etude.md) |
| Held-out data | Fixed before any calibration: 62 calibration days, 21 validation days and 20 reserve days of 2025; neighbouring stations stay in the same fold | [ADR-008](docs/decisions/ADR-008_validation_secteur.md), [splits](data/splits.json) |
| Calibration | Not started. The first uncalibrated comparison (18 November, all stations, provisional demand) is far from the targets: 11.4% of peak sensor-hours with GEH < 5, for a target of 70%. It is published as is | [comparison report](docs/reports/V1.8_comparaison_v2.md) |
| Whole-city runs | At realistic demand, whole-city runs still end in partial gridlock. By decision, that work now comes after the study sector | [ADR-007](docs/decisions/ADR-007_recadrage.md) |
| Optimisation and driver adaptation | Not started, planned for January and February 2027. An iterative re-routing module already exists in the engine | [programme](docs/PROGRAMME.md), [assign.rs](engine/core/src/assign.rs) |

### Next decision: 22 December 2026

The rule is written in [ADR-007](docs/decisions/ADR-007_recadrage.md). On the study sector, with a frozen boundary and observed boundary flows, the custom engine is kept if the error on the hourly sum of flows is under 10% and at least 55% of peak sensor-hours have GEH < 5. Otherwise the thesis moves to SUMO on the sector and a ring of about 1 km ([plan B](docs/PLAN_B_SUMO.md)). The research question does not change.

### Acceptance criteria, announced before calibration

| Criterion | Target |
|---|---|
| Hourly sum of flows, instrumented edges of the sector | error < 5% |
| GEH < 5, peak sensor-hours, calibration stations | ≥ 70% |
| GEH < 5, held-out stations and days | ≥ 60% |
| Traffic state by occupancy (free < 15%, pre-saturated 15-30%, saturated 30-50%, blocked > 50%) | ≥ 2/3 correctly classified |
| Mean speed inside Paris, 7 am to 9 pm | 9.6 km/h ± 15% |
| 2024 Olympic Games reproduced by evaporation | −18% ± 5 points |
| Gain of the best plan | holds on held-out days, with demand ±10-20%, capacity ±10%, at least 10 seeds |

GEH = √(2(M − C)² / (M + C)), always per hourly slot. Source: [CLAUDE.md](CLAUDE.md).

## How it is built: one student, a team of AI agents, written rules

The repository is built by one student directing a team of AI coding agents (Claude Code sub-agents). The first end-to-end version, from network to web viewer, was committed in a single day, 18 November 2026 (15 commits between 11:28 and 23:21), from one master brief ([docs/BRIEF.md](docs/BRIEF.md)). What makes that output usable for research is the set of rules around it.

```mermaid
flowchart LR
    PM["Student<br/>question, criteria, signed decisions"]
    MGR["project-manager<br/>reads status and programme, delegates"]
    SPEC["Specialist agents<br/>engine, data, calibration, tests"]
    VAL["validator<br/>adversarial, cannot edit files"]
    PM -->|"/next, /gate"| MGR
    MGR --> SPEC
    SPEC -->|"code, data, figures"| VAL
    VAL -->|"refused"| SPEC
    VAL -->|"signed, with reservations"| MGR
    MGR -->|"summary, decisions left to the student"| PM
```

**Ten agents** ([.claude/agents/](.claude/agents/)): `project-manager` (the entry point), `scout` (cheap, read-only), `sim-engineer`, `data-engineer`, `calibration-scientist`, `optimizer`, `test-engineer`, `literature-researcher`, `thesis-editor` and `validator`. **Four skills** ([.claude/skills/](.claude/skills/)): `calibration-report`, `data-archive`, `dependency-vetting`, `field-survey`. **Four commands**: `/next`, `/status`, `/gate`, `/v1`.

The rules, all in [CLAUDE.md](CLAUDE.md):

- **No number without a source.** Constants live in [`data/params.toml`](data/params.toml), which only the student may edit; agents propose changes in a separate file.
- **Independent, adversarial review.** The [`validator`](.claude/agents/validator.md) has no file-editing tools: it re-runs the code, recomputes figures and looks for leaks. Of 22 validation reports so far, at least 9 refuse one or more deliverables. One example: it refused a split proposal after measuring that 66 of the 73 pairs of stations sitting on the same road segment fell into different folds ([report](docs/reports/V1.6-ctrl_validation_v1.md)); the splits were redrawn by groups.
- **Hooks back the rules with code** ([.claude/hooks/](.claude/hooks/)): `guard-bash` blocks dangerous or costly commands and writes to locked files, `protect-splits` keeps locked files for the student alone, `rust-gate` runs clippy and the tests after any change to the engine, `ai-log` records each session.
- **Held-out data fixed first.** Calibration, validation and reserve days are disjoint and were drawn before any calibration ([ADR-008](docs/decisions/ADR-008_validation_secteur.md)).
- **Decisions are written down.** The student signs decision records ([docs/decisions/](docs/decisions/)); agents log their technical choices. A [reservations register](docs/RESERVES.md) (61 entries) blocks a gate while a blocking reservation is open. An [experiment register](docs/EXPERIENCES.md) (22 entries) requires a written sheet before any run longer than 15 minutes, and records negative results.
- **Supply chain.** Dependencies go through a vetting procedure and are pinned ([docs/DEPENDENCIES.md](docs/DEPENDENCIES.md)); CI actions are pinned by commit hash; every push is scanned for secrets.
- **The student writes the thesis.** Agents produce numbers, figures, checks and proofreading, not the argument.

A second assistant, outside the agent team, acts as tutor: it reads the repository, drafts decision records for the student to sign and audits the process ([its instructions](projet-claude/INSTRUCTIONS_PROJET.md)).

## What went wrong, and what changed

- **First attempt, October to mid-November 2026: code restarted from scratch, data and decisions kept.** Tasks were handed out one at a time, the guard hooks were silently inoperative on Windows, and an overwritten report left a figure unverifiable. The new repository starts from a single master brief, tested hooks and versioned reports ([docs/LESSONS.md](docs/LESSONS.md)).
- **First week of the new repository, 18 to 23 November: five days off plan.** After the one-day build, the work drifted to a whole-city gridlock that the plan had scheduled for later, while the programme was no longer up to date. An [audit](docs/reports/AUDIT_2026-11-23_v2.md) traced the chain of causes, the tutor's own errors included. The answer is [ADR-007](docs/decisions/ADR-007_recadrage.md): the sector first, a dated go/no-go, a programme that is binding, and the two registers above.

## Run the checks

Raw data is not stored in the repository; [data/SOURCES.md](data/SOURCES.md) lists every file with its URL, licence, download date and hash. Without it, a fresh clone runs the test suites, as CI does on every push.

```bash
# Rust engine (toolchain 1.94.0, pinned in engine/rust-toolchain.toml)
cd engine
cargo fmt --check
cargo clippy --all-targets --locked -- -D warnings
cargo test --locked

# Python pipeline (Python 3.12, uv)
cd ../pipeline
uv sync --extra dev --frozen
uv run ruff check ..
uv run pytest
```

On the last commit of `main`, CI passes 72 Rust tests (4 diagnostic tests are ignored by default) and 274 Python tests (18 more are skipped when the local data is absent).

## Repository map

| Path | Content |
|---|---|
| [`engine/`](engine/) | Rust workspace: `core` (network, demand, routing, signals, simulation, assignment, criteria) and `cli` |
| [`pipeline/`](pipeline/) | Python package: counts, network, sensor matching, sectors, provisional demand, calibration report, web export |
| [`tools/`](tools/) | Analysis scripts, split generation and verification, offline field-survey page |
| [`tests/`](tests/) | Python tests |
| [`web/`](web/) | Static viewer: no server, no external script |
| [`data/`](data/) | Parameters with their sources, splits, list of data sources |
| [`docs/`](docs/) | Brief, programme, status, decision records, 110 reports, journal, registers |
| [`.claude/`](.claude/) | Agents, skills, hooks, commands |
| [`CLAUDE.md`](CLAUDE.md) | The project's rules, read by every agent |

## Dates

Go/no-go on the engine: 22 December 2026. Thesis outline: 11 January 2027. Writing complete: 31 March 2027. Defence: by 30 June 2027.

## Use of AI

Almost all the code and reports here were written by AI agents under the student's direction: 61 of the 65 commits made up to 26 November 2026 carry a Claude co-author line. The student sets the question and the acceptance criteria, signs the decisions, holds the locked files and writes the thesis argument. Uses are logged in [docs/AI_LOG.md](docs/AI_LOG.md), as EDHEC requires.

## Data, rights and credits

Data sources, their licences and the status of the files published here are in [NOTICE.md](NOTICE.md). The build method (one exhaustive brief, a first version built in one go, a static viewer) is borrowed from Charles de Lassence's project "Paris transit and traffic in 3D", as noted in [docs/LESSONS.md](docs/LESSONS.md).

The working language of the project is French: reports, decision records, agent instructions and code comments.
