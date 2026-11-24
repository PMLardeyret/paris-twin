//! Routage adaptatif sensible a la capacite (P1, ROADMAP 4a) : reaffectation iterative « type
//! Waze » sur les temps de parcours simules.
//!
//! Iteration k : simulation complete avec les itineraires courants, releve par pas de `tt_bin_s`
//! des vehicule-secondes presents N et des sorties X de chaque arete ; cout de l'arete pour une
//! entree dans le pas b :
//!
//! `c(e, b) = max(c0(e), N(e, b) / max(X(e, b), 1))`
//!
//! ou c0 = temps a vide + retard de feu attendu r^2 / (2C) (routage V1). Le second terme est le
//! temps de sejour moyen par la loi de Little (vehicules presents / debit de sortie) : il vaut
//! file / debit de decharge sur une arete saturee, et devient tres grand sur une arete bloquee
//! (aucune sortie), ce qui porte l'information de capacite et de remontee de file que le cout a
//! vide ignore. Puis une fraction `reassign_frac` des conducteurs guides (`p_guided`), tiree au
//! hasard (graine, iteration), recalcule son itineraire par un plus court chemin dependant du
//! temps depuis son instant de depart ; les autres gardent le leur. Arret quand
//! sum |flux_k - flux_k-1| / sum flux_k-1 < `flow_convergence` (flux = sorties par arete et par
//! heure), ou apres `max_iterations` reaffectations (non converge, rapporte).
//!
//! Relative gap (G1 d), a chaque iteration, sur les couts de la simulation de l'iteration :
//! `RG = sum_i (C_i(itineraire courant) - C_i*) / sum_i C_i*`, sur les trajets routables, ou C
//! est la duree dependante du temps depuis le depart (`td_path_time`) et C* celle du plus
//! court chemin dependant du temps (`td_route_timed`), bornee par C (les couts par pas ne sont
//! pas FIFO : le label-setting peut manquer l'optimum ; ces cas sont comptes `gap_non_fifo`).
//! Calcule aussi sur les seuls guides. Somme sequentielle dans l'ordre des trajets
//! (resultat independant du nombre de fils).

use crate::criteria::{p1_criteria, P1Criteria};
use crate::demand::Trip;
use crate::error::{invalid, Result};
use crate::network::{EdgeConsts, Network};
use crate::params::Params;
use crate::routing::{
    routing_costs, shortest_routes, td_path_time, td_route, td_route_timed, Routes, TdCosts,
    TdScratch,
};
use crate::signals::SignalTable;
use crate::sim::{BinStats, HourTick, Scenario, Sim, SimConfig, SimOutput};
use rand::{RngExt, SeedableRng};
use rand_chacha::ChaCha8Rng;
use rayon::prelude::*;
use std::time::Instant;

/// Reglage de la reaffectation.
#[derive(Debug, Clone, Copy, serde::Serialize)]
pub struct AssignConfig {
    /// Part des conducteurs guides (seuls eligibles a la reaffectation).
    pub p_guided: f64,
    pub reassign_frac: f64,
    pub flow_convergence: f64,
    pub max_iterations: u32,
    pub tt_bin_s: f64,
}

impl AssignConfig {
    /// Section `[adaptation]` des parametres + part guidee (scenario).
    pub fn from_params(p: &Params, p_guided: f64) -> Result<Self> {
        let Some(a) = &p.adaptation else {
            return invalid("parametres : section `adaptation` absente (routage adaptatif)");
        };
        if !(p_guided > 0.0 && p_guided <= 1.0) {
            return invalid("p_guided dans ]0, 1]");
        }
        Ok(Self {
            p_guided,
            reassign_frac: a.reassign_frac,
            flow_convergence: a.flow_convergence,
            max_iterations: a.max_iterations,
            tt_bin_s: a.tt_bin_s,
        })
    }
}

/// Journal d'une iteration.
#[derive(Debug, Clone, serde::Serialize)]
pub struct IterLog {
    pub iteration: u32,
    pub departed: u64,
    pub arrived: u64,
    pub en_cours: u64,
    pub stuck_total: u64,
    pub rotations_au_rouge: u64,
    /// N1 : rotations d'anneau plein par la regle du cycle bloque.
    pub rotations_cycle: u64,
    /// Releves avec au moins un anneau de files pleines (toute la simulation).
    pub releves_anneau: u64,
    pub first_ring_s: Option<f64>,
    pub end_time_s: f64,
    /// G1 (b) : vehicules coinces distincts / injectes, run entier.
    pub part_coinces_cumules: Option<f64>,
    /// Injectes non arrives / injectes, fin du run.
    pub part_en_cours_fin: Option<f64>,
    /// G1 (c) : vitesse d'Edie sur les heures de pointe simulees (vidange comprise), puis hors
    /// vidange.
    pub edie_pointe_kmh: Option<f64>,
    pub edie_pointe_hors_vidange_kmh: Option<f64>,
    /// G1 (d) : relative gap, RAPPORT (0,143 = 14,3 %) sur couts de Little : tous les trajets
    /// routables, puis guides seuls.
    pub relative_gap: f64,
    pub relative_gap_guided: f64,
    /// Trajets ou l'itineraire courant bat le plus court chemin dependant du temps trouve.
    pub gap_non_fifo: u64,
    pub gap_wall_s: f64,
    /// Variation relative des flux (arete, heure) par rapport a l'iteration precedente.
    pub flow_change: Option<f64>,
    /// Trajets qui ont recalcule apres cette simulation / dont l'itineraire a change.
    pub reassigned: u64,
    pub changed: u64,
    pub sim_wall_s: f64,
    pub route_wall_s: f64,
}

/// Resultat de la reaffectation.
pub struct AssignResult {
    /// Simulation de l'iteration 0 (routage V1), si demandee.
    pub first: Option<SimOutput>,
    /// Simulation finale (iteration convergee ou derniere).
    pub last: SimOutput,
    pub routes: Routes,
    pub log: Vec<IterLog>,
    pub converged: bool,
}

/// Couts dependants du temps a partir des releves d'une simulation (formule en tete de module).
pub fn congested_costs(base: &[f64], bins: &BinStats) -> TdCosts {
    let cost = bins
        .veh_time_s
        .iter()
        .zip(&bins.exits)
        .map(|(vt, ex)| {
            base.iter()
                .zip(vt.iter().zip(ex))
                .map(|(&c0, (&n, &x))| {
                    if n > 0.0 {
                        c0.max(n / f64::from(x.max(1)))
                    } else {
                        c0
                    }
                })
                .collect()
        })
        .collect();
    TdCosts {
        bin_s: bins.bin_s,
        first_bin: bins.first_bin,
        cost,
    }
}

/// Relative gap d'un jeu d'itineraires sur des couts dependants du temps.
#[derive(Debug, Clone, Copy, PartialEq, serde::Serialize)]
pub struct Gap {
    pub all: f64,
    pub guided: f64,
    pub non_fifo: u64,
}

/// Relative gap (definition en tete de module) ; `guided[i]` = trajet guide.
pub fn relative_gap(
    net: &Network,
    trips: &[Trip],
    routes: &Routes,
    costs: &TdCosts,
    guided: &[bool],
) -> Gap {
    let idx: Vec<usize> = (0..trips.len())
        .filter(|&i| routes.trip_route[i].is_some())
        .collect();
    let per: Vec<(f64, f64)> = idx
        .par_iter()
        .map_init(
            || TdScratch::new(net.node_ids.len()),
            |scr, &i| {
                let t = trips[i];
                let Some(r) = routes.trip_route[i] else {
                    return (0.0, 0.0);
                };
                let cur = td_path_time(&routes.paths[r as usize], t.depart_s, costs);
                let best = td_route_timed(net, t.origin, t.dest, t.depart_s, costs, scr)
                    .map_or(cur, |(_, b)| b);
                (cur, best)
            },
        )
        .collect();
    let (mut num, mut den, mut gnum, mut gden) = (0.0, 0.0, 0.0, 0.0);
    let mut non_fifo = 0u64;
    for (&i, &(cur, best)) in idx.iter().zip(&per) {
        if cur < best - 1e-9 {
            non_fifo += 1;
        }
        let best = best.min(cur);
        num += cur - best;
        den += best;
        if guided[i] {
            gnum += cur - best;
            gden += best;
        }
    }
    let r = |a: f64, b: f64| if b > 0.0 { a / b } else { 0.0 };
    Gap {
        all: r(num, den),
        guided: r(gnum, gden),
        non_fifo,
    }
}

/// Graine derivee (splitmix64) : flux aleatoires independants par (graine, usage, iteration).
fn derive_seed(seed: u64, salt: u64, k: u64) -> u64 {
    let mut z = seed
        .wrapping_add(salt.wrapping_mul(0x9E37_79B9_7F4A_7C15))
        .wrapping_add(k.wrapping_mul(0xBF58_476D_1CE4_E5B9));
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    z ^ (z >> 31)
}

/// Variation relative des flux (sorties par arete et par heure).
fn flow_change(prev: &SimOutput, cur: &SimOutput) -> f64 {
    let n = prev.stats.len().max(cur.stats.len());
    let mut diff = 0.0;
    let mut tot = 0.0;
    for h in 0..n {
        let a = prev.stats.get(h);
        let b = cur.stats.get(h);
        let m = a.map_or(0, Vec::len).max(b.map_or(0, Vec::len));
        for e in 0..m {
            let x0 = a.and_then(|r| r.get(e)).map_or(0.0, |s| f64::from(s.exits));
            let x1 = b.and_then(|r| r.get(e)).map_or(0.0, |s| f64::from(s.exits));
            diff += (x1 - x0).abs();
            tot += x0;
        }
    }
    if tot > 0.0 {
        diff / tot
    } else {
        0.0
    }
}

fn simulate(
    sc: Scenario<'_>,
    cfg: SimConfig,
    seed: u64,
    bin_s: f64,
    on_hour: impl FnMut(HourTick),
) -> Result<SimOutput> {
    Ok(Sim::new(sc, cfg, seed)?
        .collect_bins(bin_s)?
        .run_with(on_hour))
}

/// P2 (garde-fou) : evenements de progression de la reaffectation, en lecture seule.
#[derive(Debug, Clone, Copy)]
pub enum AssignEvent<'a> {
    /// Fin d'une heure simulee de la simulation de l'iteration `iteration`.
    Hour { iteration: u32, tick: HourTick },
    /// Iteration terminee (simulation, gap, et reaffectation s'il y en a une).
    Iteration(&'a IterLog),
}

/// Reaffectation iterative pour une graine (graine de simulation constante d'une iteration a
/// l'autre : la variation des flux ne vient que des itineraires).
#[allow(clippy::too_many_arguments)]
pub fn adaptive_assignment(
    net: &Network,
    params: &Params,
    signals: &SignalTable,
    trips: &[Trip],
    cfg: SimConfig,
    seed: u64,
    ac: &AssignConfig,
    keep_first: bool,
) -> Result<AssignResult> {
    adaptive_assignment_observed(
        net,
        params,
        signals,
        trips,
        cfg,
        seed,
        ac,
        keep_first,
        |_| {},
    )
}

/// `adaptive_assignment` avec un observateur de progression (P2). L'observateur ne recoit que
/// des copies ou des references en lecture seule : resultats identiques au bit pres.
#[allow(clippy::too_many_arguments)]
pub fn adaptive_assignment_observed(
    net: &Network,
    params: &Params,
    signals: &SignalTable,
    trips: &[Trip],
    cfg: SimConfig,
    seed: u64,
    ac: &AssignConfig,
    keep_first: bool,
    mut observe: impl FnMut(AssignEvent<'_>),
) -> Result<AssignResult> {
    let consts = EdgeConsts::new(net, params);
    let base = routing_costs(net, &consts, signals);
    let mut routes = shortest_routes(net, trips, &base);
    let mut grng = ChaCha8Rng::seed_from_u64(derive_seed(seed, 1, 0));
    let guided: Vec<bool> = (0..trips.len())
        .map(|_| grng.random::<f64>() < ac.p_guided)
        .collect();
    let mut log = Vec::new();
    let mut first = None;
    let mut prev: Option<SimOutput> = None;
    let mut converged = false;
    let mut k = 0u32;
    loop {
        let ts = Instant::now();
        let sc = Scenario {
            net,
            params,
            signals,
            trips,
            routes: &routes,
        };
        let mut out = simulate(sc, cfg, seed, ac.tt_bin_s, |tick| {
            observe(AssignEvent::Hour { iteration: k, tick });
        })?;
        let sim_wall_s = ts.elapsed().as_secs_f64();
        let change = prev.as_ref().map(|p| flow_change(p, &out));
        let Some(bins) = out.bins.take() else {
            return invalid("releve des temps de parcours absent");
        };
        let costs = congested_costs(&base, &bins);
        drop(bins);
        let tg = Instant::now();
        let gap = relative_gap(net, trips, &routes, &costs, &guided);
        let gap_wall_s = tg.elapsed().as_secs_f64();
        let crit = p1_criteria(net, &out);
        let mut entry = IterLog {
            iteration: k,
            departed: out.departed,
            arrived: out.arrived,
            en_cours: out.en_cours,
            stuck_total: out.stuck_total,
            rotations_au_rouge: out.rotations_au_rouge,
            rotations_cycle: out.rotations_cycle,
            releves_anneau: out.hours.iter().map(|d| u64::from(d.releves_anneau)).sum(),
            first_ring_s: out.first_ring_s,
            end_time_s: out.end_time_s,
            part_coinces_cumules: crit.part_coinces_cumules,
            part_en_cours_fin: crit.part_en_cours_fin,
            edie_pointe_kmh: crit.edie_pointe_kmh,
            edie_pointe_hors_vidange_kmh: crit.edie_pointe_hors_vidange_kmh,
            relative_gap: gap.all,
            relative_gap_guided: gap.guided,
            gap_non_fifo: gap.non_fifo,
            gap_wall_s,
            flow_change: change,
            reassigned: 0,
            changed: 0,
            sim_wall_s,
            route_wall_s: 0.0,
        };
        if change.is_some_and(|c| c < ac.flow_convergence) {
            converged = true;
            observe(AssignEvent::Iteration(&entry));
            log.push(entry);
            prev = Some(out);
            break;
        }
        if k >= ac.max_iterations {
            observe(AssignEvent::Iteration(&entry));
            log.push(entry);
            prev = Some(out);
            break;
        }
        // Reaffectation d'une fraction des guides sur les temps simules.
        let tr = Instant::now();
        let mut rrng = ChaCha8Rng::seed_from_u64(derive_seed(seed, 2, u64::from(k)));
        let pick: Vec<usize> = (0..trips.len())
            .filter(|&i| {
                let u = rrng.random::<f64>();
                guided[i] && routes.trip_route[i].is_some() && u < ac.reassign_frac
            })
            .collect();
        let new_paths: Vec<Option<Vec<u32>>> = pick
            .par_iter()
            .map_init(
                || TdScratch::new(net.node_ids.len()),
                |scr, &i| {
                    let t = trips[i];
                    td_route(net, t.origin, t.dest, t.depart_s, &costs, scr)
                },
            )
            .collect();
        let mut changed = 0u64;
        for (&i, p) in pick.iter().zip(new_paths) {
            let (Some(p), Some(r)) = (p, routes.trip_route[i]) else {
                continue;
            };
            if routes.paths[r as usize] != p {
                routes.trip_route[i] = Some(routes.paths.len() as u32);
                routes.paths.push(p);
                changed += 1;
            }
        }
        routes.compact();
        entry.reassigned = pick.len() as u64;
        entry.changed = changed;
        entry.route_wall_s = tr.elapsed().as_secs_f64();
        observe(AssignEvent::Iteration(&entry));
        log.push(entry);
        if k == 0 && keep_first {
            first = Some(out);
        } else {
            prev = Some(out);
        }
        if k == 0 && keep_first {
            prev.clone_from(&first);
        }
        k += 1;
    }
    let Some(last) = prev else {
        return invalid("aucune simulation");
    };
    Ok(AssignResult {
        first,
        last,
        routes,
        log,
        converged,
    })
}

/// Resume d'une simulation (fichier `--summary` du CLI).
#[derive(Debug, Clone, serde::Serialize)]
pub struct SimSummary {
    pub first_hour: u32,
    pub departed: u64,
    pub arrived: u64,
    pub en_cours: u64,
    pub unroutable: u64,
    pub stuck_total: u64,
    pub rotations_au_rouge: u64,
    /// Rotations au rouge par heure (somme sur les aretes).
    pub rotations_au_rouge_par_heure: Vec<u64>,
    /// N1 : rotations d'anneau plein par la regle du cycle bloque (run, puis par heure), dont
    /// au rouge (aussi comptees dans `rotations_au_rouge`), et duree de blocage utilisee (s).
    pub rotations_cycle: u64,
    pub rotations_cycle_par_heure: Vec<u64>,
    pub rotations_cycle_au_rouge: u64,
    pub cycle_stuck_time_s: f64,
    pub first_ring_s: Option<f64>,
    pub end_time_s: f64,
    pub hours: Vec<crate::sim::HourDiag>,
    /// Vehicules distincts passes par la regle du coince (run entier).
    pub stuck_vehicles: u64,
    /// T2 : passages forces refuses (0 hors T2).
    pub t2_refus: u64,
    /// Profil du pas (temps mur par phase, compteurs ; non deterministe).
    pub profile: crate::sim::StepProfile,
}

impl SimSummary {
    pub fn of(o: &SimOutput) -> Self {
        Self {
            first_hour: o.first_hour,
            departed: o.departed,
            arrived: o.arrived,
            en_cours: o.en_cours,
            unroutable: o.unroutable,
            stuck_total: o.stuck_total,
            rotations_au_rouge: o.rotations_au_rouge,
            rotations_au_rouge_par_heure: o
                .stats
                .iter()
                .map(|h| h.iter().map(|s| u64::from(s.rotations_au_rouge)).sum())
                .collect(),
            rotations_cycle: o.rotations_cycle,
            rotations_cycle_par_heure: o
                .stats
                .iter()
                .map(|h| h.iter().map(|s| u64::from(s.rotations_cycle)).sum())
                .collect(),
            rotations_cycle_au_rouge: o.rotations_cycle_au_rouge,
            cycle_stuck_time_s: o.cycle_stuck_time_s,
            first_ring_s: o.first_ring_s,
            end_time_s: o.end_time_s,
            hours: o.hours.clone(),
            stuck_vehicles: o.stuck_vehicles,
            t2_refus: o.t2_refus,
            profile: o.profile,
        }
    }
}

/// Resume d'une replication (graine).
#[derive(Debug, Clone, serde::Serialize)]
pub struct RunSummary {
    /// T2 / P4 : regle de non-blocage de carrefour active.
    pub no_block_box: bool,
    /// Criteres P1 (G1) de la simulation finale, et de l'iteration 0 si reaffectation.
    pub criteria: P1Criteria,
    pub criteria_iter0: Option<P1Criteria>,
    pub seed: u64,
    /// Origine de la demande (liste figee, retirage de Poisson avec sa graine, OD, synthetique).
    pub demand: String,
    pub trips: usize,
    pub prep_wall_s: f64,
    pub sim_wall_s: f64,
    /// Simulation finale (iteration convergee ou derniere si reaffectation).
    pub result: SimSummary,
    /// Iteration 0 (routage V1), si reaffectation.
    pub iter0: Option<SimSummary>,
    pub assign: Option<AssignConfig>,
    pub converged: Option<bool>,
    pub iterations: Vec<IterLog>,
}

/// Serialise les resumes en JSON.
pub fn summaries_json(v: &[RunSummary]) -> Result<String> {
    Ok(serde_json::to_string_pretty(v)?)
}
