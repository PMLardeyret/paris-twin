//! Test de verite de l'AG (EXP-023, partie A) : deux carrefours isoles independants a demande de
//! Poisson constante ; l'AG doit retrouver le minimum de retard du moteur (balayage exhaustif) et
//! le cycle de Webster C0 = (1,5 L + 5) / (1 - Y). Tolerances fixees AVANT le run dans
//! `docs/EXPERIENCES.md` (EXP-023, commit 636b845) et recopiees ici, jamais assouplies.
//!
//! Geometrie : celle du test `t2` de `tests/truth.rs` (deux approches de 1 000 m, 1 voie,
//! 50 km/h, sorties de 100 m), dupliquee en deux composantes disjointes d'un meme reseau.

use crate::demand::{poisson_arrivals, Trip};
use crate::error::{invalid, Result};
use crate::ga::{self, GaConfig, GaOutcome, NodeSpec, Problem};
use crate::network::{Edge, EdgeConsts, Network};
use crate::params::Params;
use crate::routing::{free_flow_costs, shortest_routes, Routes};
use crate::signals::{webster_cycle, webster_plan, Plan, PlanSource, SignalTable};
use crate::sim::{run_one, Scenario, SimConfig};
use rand::SeedableRng;
use rand_chacha::ChaCha8Rng;
use rayon::prelude::*;
use serde::Serialize;

/// Y des deux carrefours (C0 = 57,14 s et 80,00 s avec L = 10 s).
pub const CASES_Y: [f64; 2] = [0.65, 0.75];
/// Repartition de Y entre les deux phases.
pub const SPLIT: [f64; 2] = [0.55, 0.45];
/// Debut de la mesure (s) : departs a partir de cet instant.
pub const WARM_S: f64 = 600.0;
/// Fin des departs (s).
pub const END_S: f64 = 4200.0;
/// Vidange maximale (s).
pub const DRAIN_S: f64 = 4.0 * 3600.0;
/// Graines communes a tous les candidats.
pub const N_SEEDS: u64 = 30;
/// W1 : retard de l'AG <= W1_RATIO x minimum du balayage.
pub const W1_RATIO: f64 = 1.01;
/// W2 : |C_AG - C0| <= W2_REL x C0.
pub const W2_REL: f64 = 0.10;
/// W3 : |part de vert effectif de la phase 0 - SPLIT[0]| <= W3_ABS.
pub const W3_ABS: f64 = 0.05;
/// Balayage : cycle de 50 a 90 s par pas de 1 s, part de 0,30 a 0,80 par pas de 0,01.
pub const SWEEP_CYCLES: std::ops::RangeInclusive<u32> = 50..=90;
pub const SWEEP_SHARES_PCT: std::ops::RangeInclusive<u32> = 30..=80;

/// Monde du test : reseau, parametres, demande et itineraires par graine.
pub struct TruthWorld {
    pub net: Network,
    pub params: Params,
    pub consts: EdgeConsts,
    pub seeds: Vec<u64>,
    /// Par graine : trajets, itineraires, carrefour (0 ou 1) de chaque trajet.
    pub cases: Vec<(Vec<Trip>, Routes, Vec<usize>)>,
}

/// Retard d'un carrefour, somme sur les graines.
#[derive(Debug, Clone, Copy, Default, PartialEq, Serialize)]
pub struct NodeDelay {
    pub sum_s: f64,
    pub n: u64,
    pub unarrived: u64,
}

impl NodeDelay {
    pub fn mean_s(&self) -> f64 {
        self.sum_s / self.n as f64
    }
}

/// Noeud central du carrefour j.
pub fn center(j: usize) -> usize {
    5 * j + 2
}

/// Aretes d'approche (phase 0, phase 1) du carrefour j.
pub fn approaches(j: usize) -> [usize; 2] {
    [4 * j, 4 * j + 1]
}

impl TruthWorld {
    pub fn new(params: Params, seeds: &[u64]) -> Result<Self> {
        let mk = |id: usize, from, to, len: f64| Edge {
            id: id as i32,
            from,
            to,
            length_m: len,
            lanes: 1,
            free_speed_mps: 50.0 / 3.6,
            highway: "test".into(),
            capacity_factor: 1.0,
        };
        let mut xy = Vec::new();
        let mut edges = Vec::new();
        for j in 0..2 {
            let dx = 5000.0 * j as f64;
            // 0 = ouest, 1 = sud, 2 = centre, 3 = est, 4 = nord.
            xy.extend([
                (dx - 1000.0, 0.0),
                (dx, -1000.0),
                (dx, 0.0),
                (dx + 100.0, 0.0),
                (dx, 100.0),
            ]);
            let b = 5 * j;
            edges.extend([
                mk(4 * j, b, b + 2, 1000.0),
                mk(4 * j + 1, b + 1, b + 2, 1000.0),
                mk(4 * j + 2, b + 2, b + 3, 100.0),
                mk(4 * j + 3, b + 2, b + 4, 100.0),
            ]);
        }
        let net = Network::new((0..10).collect(), xy, vec![false; 10], edges)?;
        let consts = EdgeConsts::new(&net, &params);
        let s = params.sat_flow_vps_per_lane();
        let cost = free_flow_costs(&net, &consts);
        let cases = seeds
            .iter()
            .map(|&seed| {
                let mut rng = ChaCha8Rng::seed_from_u64(seed);
                let mut tagged: Vec<(Trip, usize)> = Vec::new();
                for (j, big_y) in CASES_Y.iter().enumerate() {
                    for (&o, sk) in approaches(j).iter().zip(SPLIT) {
                        for t in poisson_arrivals(big_y * sk * s, 0.0, END_S, &mut rng) {
                            tagged.push((
                                Trip {
                                    origin: o,
                                    dest: o + 2,
                                    depart_s: t,
                                },
                                j,
                            ));
                        }
                    }
                }
                tagged.sort_by(|a, b| a.0.depart_s.total_cmp(&b.0.depart_s));
                let trips: Vec<Trip> = tagged.iter().map(|x| x.0).collect();
                let node: Vec<usize> = tagged.iter().map(|x| x.1).collect();
                let routes = shortest_routes(&net, &trips, &cost);
                (trips, routes, node)
            })
            .collect();
        Ok(Self {
            net,
            params,
            consts,
            seeds: seeds.to_vec(),
            cases,
        })
    }

    pub fn sim_cfg() -> SimConfig {
        SimConfig {
            start_s: 0.0,
            end_s: END_S,
            max_drain_s: DRAIN_S,
            no_block_box: false,
            node_rules: crate::sim::NodeRules::OFF,
        }
    }

    /// Retard par carrefour (departs >= WARM_S), somme sur les graines (ordre fixe).
    pub fn delays(&self, plans: &[Plan]) -> Result<[NodeDelay; 2]> {
        let mut tot = [NodeDelay::default(); 2];
        for d in self.delays_per_seed(plans)? {
            for j in 0..2 {
                tot[j].sum_s += d[j].sum_s;
                tot[j].n += d[j].n;
                tot[j].unarrived += d[j].unarrived;
            }
        }
        Ok(tot)
    }

    /// Retard par carrefour et par graine (ordre des graines).
    pub fn delays_per_seed(&self, plans: &[Plan]) -> Result<Vec<[NodeDelay; 2]>> {
        let signals = SignalTable::from_plans(self.net.edges.len(), plans.to_vec())?;
        self.seeds
            .par_iter()
            .zip(self.cases.par_iter())
            .map(|(&seed, (trips, routes, node))| {
                let sc = Scenario {
                    net: &self.net,
                    params: &self.params,
                    signals: &signals,
                    trips,
                    routes,
                };
                let out = run_one(sc, Self::sim_cfg(), seed)?;
                let mut d = [NodeDelay::default(); 2];
                for (i, t) in trips.iter().enumerate() {
                    if t.depart_s < WARM_S {
                        continue;
                    }
                    let free = self.consts.free_tt[t.origin] + self.consts.free_tt[t.dest];
                    let a = out.trip_arrival_s[i];
                    let x = &mut d[node[i]];
                    x.n += 1;
                    if a.is_finite() {
                        x.sum_s += a - t.depart_s - free;
                    } else {
                        x.unarrived += 1;
                        x.sum_s += (out.end_time_s - t.depart_s - free).max(0.0);
                    }
                }
                Ok(d)
            })
            .collect()
    }

    /// Plan du carrefour j a cycle `c` et part de vert effectif `share0` pour la phase 0.
    pub fn plan_cs(&self, j: usize, c: f64, share0: f64) -> Result<Plan> {
        let sig = &self.params.signals;
        let a = sig.yellow_s + sig.all_red_s - sig.lost_time_per_phase_s;
        let eff = c - 2.0 * sig.lost_time_per_phase_s;
        let g = [share0 * eff - a, (1.0 - share0) * eff - a];
        if g.iter().any(|x| *x < sig.min_green_s - 1e-9) {
            return invalid(format!(
                "balayage : C={c} part={share0} sous le vert minimal"
            ));
        }
        let ap = approaches(j);
        Plan::from_greens(
            center(j),
            vec![vec![ap[0]], vec![ap[1]]],
            &g,
            0.0,
            sig,
            PlanSource::Test,
        )
    }

    /// C0 de Webster du carrefour j.
    pub fn c0(&self, j: usize) -> f64 {
        webster_cycle(2.0 * self.params.signals.lost_time_per_phase_s, CASES_Y[j])
    }

    /// Plan de Webster (C0, verts proportionnels a y) du carrefour j.
    pub fn webster(&self, j: usize) -> Result<Plan> {
        let y = [CASES_Y[j] * SPLIT[0], CASES_Y[j] * SPLIT[1]];
        let ap = approaches(j);
        webster_plan(
            center(j),
            vec![vec![ap[0]], vec![ap[1]]],
            &y,
            Some(self.c0(j)),
            &self.params.signals,
            PlanSource::Test,
        )
    }

    pub fn problem(&self) -> Result<Problem> {
        let specs = (0..2)
            .map(|j| {
                let ap = approaches(j);
                NodeSpec {
                    node: center(j),
                    node_id: center(j) as i64,
                    phase_edges: vec![vec![ap[0]], vec![ap[1]]],
                    phase_edge_ids: vec![vec![ap[0] as i64], vec![ap[1] as i64]],
                    ped_floor_s: vec![None, None],
                }
            })
            .collect();
        Problem::new(specs, &self.params.signals, PlanSource::GaCandidate)
    }
}

/// Part de vert effectif de la phase 0.
pub fn share0(p: &Plan) -> f64 {
    let e0 = p.effective_green(0);
    e0 / (e0 + p.effective_green(1))
}

/// Point du balayage.
#[derive(Debug, Clone, Copy, Serialize)]
pub struct SweepPoint {
    pub cycle_s: f64,
    pub share0: f64,
    pub mean_delay_s: [f64; 2],
}

/// Balayage exhaustif du moteur (memes plans sur les deux carrefours, decalage 0).
pub fn sweep(w: &TruthWorld) -> Result<Vec<SweepPoint>> {
    let grid: Vec<(f64, f64)> = SWEEP_CYCLES
        .flat_map(|c| SWEEP_SHARES_PCT.map(move |s| (f64::from(c), f64::from(s) / 100.0)))
        .collect();
    grid.par_iter()
        .map(|&(c, s)| {
            let plans = vec![w.plan_cs(0, c, s)?, w.plan_cs(1, c, s)?];
            let d = w.delays(&plans)?;
            Ok(SweepPoint {
                cycle_s: c,
                share0: s,
                mean_delay_s: [d[0].mean_s(), d[1].mean_s()],
            })
        })
        .collect()
}

/// Verdict d'un carrefour.
#[derive(Debug, Clone, Serialize)]
pub struct NodeVerdict {
    pub y_total: f64,
    pub c0_s: f64,
    pub ga_cycle_s: f64,
    pub ga_share0: f64,
    pub ga_offset_s: f64,
    pub ga_mean_delay_s: f64,
    pub ga_unarrived: u64,
    pub sweep_min_delay_s: f64,
    pub sweep_argmin_cycle_s: f64,
    pub sweep_argmin_share0: f64,
    pub webster_c0_mean_delay_s: f64,
    /// Diagnostic : retard(C0, verts de Webster) / minimum du balayage.
    pub webster_over_sweep_min: f64,
    pub w1_ratio: f64,
    pub w1: bool,
    pub w2_rel_gap: f64,
    pub w2: bool,
    pub w3_abs_gap: f64,
    pub w3: bool,
}

/// Rapport complet du test de verite.
#[derive(Debug, Clone, Serialize)]
pub struct TruthReport {
    pub ga: GaConfig,
    pub seeds: Vec<u64>,
    pub nodes: Vec<NodeVerdict>,
    pub w_all: bool,
    pub ga_best_fitness_veh_s: f64,
    pub ga_evaluations: u64,
}

/// AG sur les deux carrefours (population initiale tiree au hasard, aucun individu de Webster).
/// Fitness = retard total (vehicule-secondes) des deux carrefours sur toutes les graines.
pub fn run_ga(w: &TruthWorld, cfg: &GaConfig) -> Result<(Problem, GaOutcome)> {
    let pb = w.problem()?;
    let out = ga::run(
        &pb,
        cfg,
        &[],
        |plans| {
            let d = w.delays(plans)?;
            Ok(d[0].sum_s + d[1].sum_s)
        },
        |_| {},
    )?;
    Ok((pb, out))
}

/// Verdict W1-W3 a partir de l'issue de l'AG et du balayage.
pub fn verdict(
    w: &TruthWorld,
    pb: &Problem,
    cfg: &GaConfig,
    out: &GaOutcome,
    curve: &[SweepPoint],
) -> Result<TruthReport> {
    let best = pb.decode(&out.best)?;
    let d = w.delays(&best)?;
    let web = w.delays(&[w.webster(0)?, w.webster(1)?])?;
    let mut nodes = Vec::new();
    for j in 0..2 {
        let Some(m) = curve
            .iter()
            .min_by(|a, b| a.mean_delay_s[j].total_cmp(&b.mean_delay_s[j]))
        else {
            return invalid("balayage vide");
        };
        let c0 = w.c0(j);
        let ga_d = d[j].mean_s();
        let w1_ratio = ga_d / m.mean_delay_s[j];
        let w2_rel_gap = (best[j].cycle_s - c0).abs() / c0;
        let s0 = share0(&best[j]);
        let w3_abs_gap = (s0 - SPLIT[0]).abs();
        nodes.push(NodeVerdict {
            y_total: CASES_Y[j],
            c0_s: c0,
            ga_cycle_s: best[j].cycle_s,
            ga_share0: s0,
            ga_offset_s: best[j].offset_s,
            ga_mean_delay_s: ga_d,
            ga_unarrived: d[j].unarrived,
            sweep_min_delay_s: m.mean_delay_s[j],
            sweep_argmin_cycle_s: m.cycle_s,
            sweep_argmin_share0: m.share0,
            webster_c0_mean_delay_s: web[j].mean_s(),
            webster_over_sweep_min: web[j].mean_s() / m.mean_delay_s[j],
            w1_ratio,
            w1: w1_ratio <= W1_RATIO,
            w2_rel_gap,
            w2: w2_rel_gap <= W2_REL,
            w3_abs_gap,
            w3: w3_abs_gap <= W3_ABS,
        });
    }
    let w_all = nodes.iter().all(|n| n.w1 && n.w2 && n.w3);
    Ok(TruthReport {
        ga: cfg.clone(),
        seeds: w.seeds.clone(),
        nodes,
        w_all,
        ga_best_fitness_veh_s: out.best_fitness,
        ga_evaluations: out.evaluations,
    })
}

/// Graines du test (1..=N_SEEDS).
pub fn seeds() -> Vec<u64> {
    (1..=N_SEEDS).collect()
}

/// Diagnostic hors echantillon (sans verdict) : retard moyen par carrefour sur d'autres graines.
#[derive(Debug, Clone, Serialize)]
pub struct Holdout {
    pub seeds: Vec<u64>,
    /// Plan de l'AG tel quel.
    pub ga: [f64; 2],
    /// Plan de l'AG, decalage remis a 0 (part du gain due au decalage sur les graines du run).
    pub ga_offset0: [f64; 2],
    /// Minimum du balayage (cycle, part) du run, decalage 0.
    pub sweep_argmin: [f64; 2],
    /// Webster (C0, verts proportionnels a y).
    pub webster: [f64; 2],
    /// Ecart apparie par graine (retard moyen AG - Webster), moyenne et IC 95 % (Student).
    pub ecart_ag_webster: [Ci; 2],
    /// Ecart apparie par graine (retard moyen AG - minimum du balayage).
    pub ecart_ag_balayage: [Ci; 2],
}

/// Moyenne et intervalle de confiance a 95 %.
#[derive(Debug, Clone, Copy, Serialize)]
pub struct Ci {
    pub mean: f64,
    pub lo: f64,
    pub hi: f64,
}

/// Quantile 0,975 de la loi de Student a 29 degres de liberte (table usuelle : 2,045).
pub const T975_DF29: f64 = 2.045;

/// IC 95 % de la moyenne de `x` (exactement 30 valeurs : quantile de Student a 29 ddl).
pub fn ci30(x: &[f64]) -> Result<Ci> {
    if x.len() != 30 {
        return invalid("IC : 30 valeurs attendues (quantile de Student a 29 ddl)");
    }
    let n = x.len() as f64;
    let m = x.iter().sum::<f64>() / n;
    let sd = (x.iter().map(|v| (v - m).powi(2)).sum::<f64>() / (n - 1.0)).sqrt();
    let h = T975_DF29 * sd / n.sqrt();
    Ok(Ci {
        mean: m,
        lo: m - h,
        hi: m + h,
    })
}

/// Reevalue le plan de l'AG, le minimum du balayage et Webster sur `seeds`.
pub fn holdout(
    params: Params,
    ga_plans: &[Plan],
    argmin: [(f64, f64); 2],
    seeds: &[u64],
) -> Result<Holdout> {
    let w = TruthWorld::new(params, seeds)?;
    let m = |d: [NodeDelay; 2]| [d[0].mean_s(), d[1].mean_s()];
    let zero: Vec<Plan> = ga_plans
        .iter()
        .map(|p| Plan {
            offset_s: 0.0,
            ..p.clone()
        })
        .collect();
    let am = vec![
        w.plan_cs(0, argmin[0].0, argmin[0].1)?,
        w.plan_cs(1, argmin[1].0, argmin[1].1)?,
    ];
    let web = vec![w.webster(0)?, w.webster(1)?];
    let (g, a, b) = (
        w.delays_per_seed(ga_plans)?,
        w.delays_per_seed(&web)?,
        w.delays_per_seed(&am)?,
    );
    let diff = |r: &[[NodeDelay; 2]], j: usize| -> Vec<f64> {
        g.iter()
            .zip(r)
            .map(|(x, y)| x[j].mean_s() - y[j].mean_s())
            .collect()
    };
    Ok(Holdout {
        seeds: seeds.to_vec(),
        ga: m(w.delays(ga_plans)?),
        ga_offset0: m(w.delays(&zero)?),
        sweep_argmin: m(w.delays(&am)?),
        webster: m(w.delays(&web)?),
        ecart_ag_webster: [ci30(&diff(&a, 0))?, ci30(&diff(&a, 1))?],
        ecart_ag_balayage: [ci30(&diff(&b, 0))?, ci30(&diff(&b, 1))?],
    })
}
