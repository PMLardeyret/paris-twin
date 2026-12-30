//! AG niveau 1 sur le secteur a frontiere figee (EXP-023 partie B, fumee ; ADR-011 etape 3).
//!
//! Les itineraires de Paris et la bordure sont calcules UNE fois par graine avec les plans de
//! reference, puis figes pendant l'AG (DEC-log P4-nuit-3) : seule la simulation du sous-reseau
//! est relancee pour chaque individu. Carrefours optimises = noeuds des plans de reference
//! (`--signal-plans`) presents dans le sous-reseau ; les autres plans restent ceux de Paris.
//! Fitness d'un individu = moyenne sur les graines de (temps perdu total + penalite x
//! aretes-heures « bloquees »), `ga::lost_time`.

use crate::border;
use crate::demand::{read_trips, Trip};
use crate::error::{invalid, Result};
use crate::ga::{self, GaConfig, GaOutcome, GenLog, LostTime, NodeSpec, Problem};
use crate::io::{col_f64, col_i64, col_str, read_parquet};
use crate::network::{EdgeConsts, Network};
use crate::params::Params;
use crate::routing::{routing_costs, shortest_routes};
use crate::signals::{pedestrian_violations, read_plans, Plan, PlanSource, SignalTable};
use crate::sim::{Scenario, Sim, SimConfig};
use rayon::prelude::*;
use serde::Serialize;
use std::collections::{BTreeMap, HashMap, HashSet};
use std::path::PathBuf;
use std::time::Instant;

/// Etiquette des sorties tant que la demande est provisoire.
pub const NON_INTERPRETABLE: &str = "NON INTERPRETABLE (demande provisoire)";

/// Entrees et reglages d'un run.
#[derive(Debug, Clone)]
pub struct SectorInputs {
    pub network: PathBuf,
    pub nodes: PathBuf,
    pub intersections: PathBuf,
    pub uturns: PathBuf,
    pub signal_plans: PathBuf,
    pub params: PathBuf,
    pub trips: PathBuf,
    pub sector_edges: PathBuf,
    pub border_flows: PathBuf,
    pub planchers: PathBuf,
    pub start_h: u32,
    pub hours: u32,
    pub drain_h: f64,
    pub seeds: Vec<u64>,
    pub population: usize,
    pub generations: usize,
    pub ga_seed: u64,
    pub penalty_veh_s: f64,
    pub blocked_occupancy: f64,
}

/// Score moyen et detail par graine.
#[derive(Debug, Clone, Serialize)]
pub struct Scored {
    pub score_moyen: f64,
    pub par_graine: Vec<LostTime>,
}

/// Resume du run (JSON), sans les empreintes des entrees (ajoutees par le pilote).
#[derive(Debug, Clone, Serialize)]
pub struct SectorReport {
    pub etiquette: &'static str,
    pub experience: &'static str,
    pub itineraires: &'static str,
    pub entrees_sha256: BTreeMap<String, String>,
    pub fenetre_h: (u32, u32, f64),
    pub graines_simulation: Vec<u64>,
    pub ga: GaConfig,
    pub p_mutation_effective: f64,
    pub penalite_bloque_veh_s: f64,
    pub seuil_bloque: f64,
    pub carrefours_optimises: usize,
    pub genes: usize,
    pub phases_avec_plancher_pieton: usize,
    pub carrefours_exclus_infaisables: BTreeMap<i64, String>,
    pub carrefours_projetes_reference: Vec<i64>,
    pub reference_sous_plancher_pieton: Vec<i64>,
    pub plans_du_secteur: usize,
    pub trajets_par_graine: Vec<usize>,
    pub reference: Scored,
    pub reference_projetee: Scored,
    pub meilleur: Scored,
    pub ga_meilleur_fitness: f64,
    pub evaluations_controlees: u64,
    pub mur_preparation_s: f64,
    pub mur_ag_s: f64,
    pub mur_par_generation_s: Vec<f64>,
    pub fils_rayon: usize,
}

/// Issue d'un run : probleme, AG, meilleurs plans, resume.
pub struct SectorRun {
    pub problem: Problem,
    pub outcome: GaOutcome,
    pub best: Vec<Plan>,
    pub report: SectorReport,
}

/// Planchers pietons {(node_id, phase): plancher ou None}.
pub fn read_floors(p: &std::path::Path) -> Result<HashMap<(i64, i64), Option<f64>>> {
    let b = read_parquet(p)?;
    let n = col_i64(&b, "node_id")?;
    let k = col_i64(&b, "phase")?;
    let f = col_f64(&b, "plancher_s")?;
    let mut out = HashMap::new();
    for i in 0..n.len() {
        let (Some(n), Some(k)) = (n[i], k[i]) else {
            return invalid(format!("planchers ligne {i} : node_id ou phase nul"));
        };
        if out.insert((n, k), f[i]).is_some() {
            return invalid(format!("planchers : (noeud {n}, phase {k}) en double"));
        }
    }
    Ok(out)
}

fn score(l: &LostTime, pen: f64) -> f64 {
    l.lost_veh_s + pen * l.blocked_edge_hours as f64
}

fn scored(l: Vec<LostTime>, pen: f64) -> Scored {
    Scored {
        score_moyen: l.iter().map(|x| score(x, pen)).sum::<f64>() / l.len() as f64,
        par_graine: l,
    }
}

/// Lance l'AG du secteur. `on_gen` : journal de progression (generation, mur depuis le debut
/// de l'AG).
pub fn run(a: &SectorInputs, mut on_gen: impl FnMut(&GenLog, f64)) -> Result<SectorRun> {
    if a.hours == 0
        || a.start_h + a.hours > 24
        || !a.drain_h.is_finite()
        || a.drain_h < 0.0
        || a.seeds.is_empty()
    {
        return invalid("secteur : fenetre ou graines invalides");
    }
    if !a.penalty_veh_s.is_finite() || a.penalty_veh_s < 0.0 {
        return invalid("secteur : penalite invalide");
    }
    let t0 = Instant::now();
    let cfg_sim = SimConfig {
        start_s: f64::from(a.start_h) * 3600.0,
        end_s: f64::from(a.start_h + a.hours) * 3600.0,
        max_drain_s: a.drain_h * 3600.0,
        no_block_box: false,
        node_rules: crate::sim::NodeRules::OFF,
    };
    let params = Params::from_json_file(&a.params)?;
    let mut net = Network::from_parquet(&a.network, &a.nodes, Some(&a.intersections))?;
    net.load_osm_uturns(&a.uturns)?;
    let ext = read_plans(&a.signal_plans, &net, &params.signals)?;
    let ext_nodes: HashSet<i64> = ext.iter().map(|p| net.node_ids[p.node]).collect();
    let signals = SignalTable::reconstruct(&net, &params)?.with_external_plans(&net, ext)?;
    let trips_all = read_trips(&a.trips, &net)?;
    // Secteur ; roles controles contre la colonne `role`, comme le CLI.
    let eidx = net.edge_index();
    let b = read_parquet(&a.sector_edges)?;
    let mut keep = vec![false; net.edges.len()];
    let mut listed = Vec::new();
    for (i, v) in col_i64(&b, "edge_id")?.into_iter().enumerate() {
        let Some(&e) = v
            .and_then(|x| i32::try_from(x).ok())
            .and_then(|x| eidx.get(&x))
        else {
            return invalid(format!("aretes du secteur ligne {i} : edge_id inconnu"));
        };
        keep[e] = true;
        listed.push(e);
    }
    let roles = border::Roles::topological(&net, &keep)?;
    if b.first()
        .is_some_and(|x| x.schema().column_with_name("role").is_some())
    {
        let r = col_str(&b, "role")?;
        if listed
            .iter()
            .zip(&r)
            .any(|(e, r)| r.as_deref() != Some(roles.label(*e)))
        {
            return invalid("roles du fichier des aretes differents des roles topologiques");
        }
    }
    let flows = border::BorderFlows::read(&a.border_flows, &net, &roles, None)?;
    let (sub, edge_map, node_map) = net.subnetwork(&keep)?;
    let sig_sub = signals.restrict(&edge_map, &node_map, sub.edges.len())?;
    let sub_consts = EdgeConsts::new(&sub, &params);
    let consts = EdgeConsts::new(&net, &params);
    let cost = routing_costs(&net, &consts, &signals);
    let cap_vph: Vec<f64> = consts.cap_vps.iter().map(|c| c * 3600.0).collect();
    let t_lo = cfg_sim.start_s - border::LOOKBACK_S;
    let window: Vec<Trip> = trips_all
        .iter()
        .filter(|x| x.depart_s >= t_lo && x.depart_s < cfg_sim.end_s)
        .copied()
        .collect();
    // Demande figee : memes itineraires pour toutes les graines ; bordure tiree par graine.
    let routes = shortest_routes(&net, &window, &cost);
    let prepared: Vec<border::Prepared> = a
        .seeds
        .par_iter()
        .map(|&s| {
            border::prepare(
                &net,
                &window,
                &routes,
                &cost,
                &roles,
                &edge_map,
                sub.edges.len(),
                &flows,
                &cap_vph,
                cfg_sim.start_s,
                cfg_sim.end_s,
                s,
            )
        })
        .collect::<Result<_>>()?;
    let t_prep = t0.elapsed().as_secs_f64();
    let floors = read_floors(&a.planchers)?;
    let mut specs = Vec::new();
    let mut plan_idx = Vec::new();
    let mut ref_plans = Vec::new();
    let mut excluded = BTreeMap::new();
    for (pi, p) in sig_sub.plans.iter().enumerate() {
        let id = sub.node_ids[p.node];
        if !ext_nodes.contains(&id) {
            continue;
        }
        let mut fl = Vec::with_capacity(p.phases.len());
        for k in 0..p.phases.len() {
            let Some(f) = floors.get(&(id, k as i64)) else {
                return invalid(format!("planchers : (noeud {id}, phase {k}) absent"));
            };
            fl.push(*f);
        }
        let spec = NodeSpec {
            node: p.node,
            node_id: id,
            phase_edges: p.phases.iter().map(|ph| ph.edges.clone()).collect(),
            phase_edge_ids: p
                .phases
                .iter()
                .map(|ph| {
                    ph.edges
                        .iter()
                        .map(|&e| i64::from(sub.edges[e].id))
                        .collect()
                })
                .collect(),
            ped_floor_s: fl,
        };
        // Carrefour infaisable (planchers + interverts > cycle maximal) : garde sa reference.
        if let Err(e) = Problem::new(vec![spec.clone()], &params.signals, PlanSource::GaCandidate) {
            excluded.insert(id, format!("{e}"));
            continue;
        }
        specs.push(spec);
        plan_idx.push(pi);
        ref_plans.push(p.clone());
    }
    let pb = Problem::new(specs, &params.signals, PlanSource::GaCandidate)?;
    let (ref_genome, projected) = pb.encode(&ref_plans)?;
    let mut ref_viol = Vec::new();
    for (s, p) in pb.specs.iter().zip(&ref_plans) {
        let g: Vec<f64> = p.phases.iter().map(|ph| ph.green_s).collect();
        if !pedestrian_violations(&g, &s.ped_floor_s)?.is_empty() {
            ref_viol.push(s.node_id);
        }
    }
    let eval = |plans: &[Plan]| -> Result<Vec<LostTime>> {
        let mut all = sig_sub.plans.clone();
        for (k, &pi) in plan_idx.iter().enumerate() {
            all[pi] = plans[k].clone();
        }
        let table = SignalTable::from_plans(sub.edges.len(), all)?;
        a.seeds
            .par_iter()
            .zip(prepared.par_iter())
            .map(|(&s, pr)| {
                let sc = Scenario {
                    net: &sub,
                    params: &params,
                    signals: &table,
                    trips: &pr.trips,
                    routes: &pr.routes,
                };
                let o = Sim::new(sc, cfg_sim, s)?
                    .with_exit_signal(pr.exit_mask.clone())?
                    .run();
                ga::lost_time(
                    &sub,
                    &sub_consts,
                    &pr.trips,
                    &pr.routes,
                    &o,
                    f64::NEG_INFINITY,
                    a.blocked_occupancy,
                )
            })
            .collect()
    };
    let pen = a.penalty_veh_s;
    let reference = scored(eval(&ref_plans)?, pen);
    let reference_projetee = scored(eval(&pb.decode(&ref_genome)?)?, pen);
    let cfg = GaConfig {
        population: a.population,
        generations: a.generations,
        elite: (a.population / 10).max(1),
        ..GaConfig::brief(a.ga_seed)
    };
    let tg = Instant::now();
    let mut walls = Vec::new();
    let outcome = ga::run(
        &pb,
        &cfg,
        &[ref_genome],
        |plans| Ok(scored(eval(plans)?, pen).score_moyen),
        |l| {
            let w = tg.elapsed().as_secs_f64();
            walls.push(w);
            on_gen(l, w);
        },
    )?;
    let t_ga = tg.elapsed().as_secs_f64();
    let best = pb.decode(&outcome.best)?;
    pb.check(&best)?;
    let meilleur = scored(eval(&best)?, pen);
    let report = SectorReport {
        etiquette: NON_INTERPRETABLE,
        experience: "EXP-023 partie B (fumee)",
        itineraires: "figes : routage de Paris (a vide + retard aux feux de reference) et \
                      bordure calcules une fois par graine avec les plans de reference",
        entrees_sha256: BTreeMap::new(),
        fenetre_h: (a.start_h, a.hours, a.drain_h),
        graines_simulation: a.seeds.clone(),
        ga: cfg,
        p_mutation_effective: 1.0 / pb.n_genes() as f64,
        penalite_bloque_veh_s: pen,
        seuil_bloque: a.blocked_occupancy,
        carrefours_optimises: pb.specs.len(),
        genes: pb.n_genes(),
        phases_avec_plancher_pieton: pb
            .specs
            .iter()
            .flat_map(|s| &s.ped_floor_s)
            .filter(|f| f.is_some())
            .count(),
        carrefours_exclus_infaisables: excluded,
        carrefours_projetes_reference: projected,
        reference_sous_plancher_pieton: ref_viol,
        plans_du_secteur: sig_sub.plans.len(),
        trajets_par_graine: prepared.iter().map(|p| p.trips.len()).collect(),
        reference,
        reference_projetee,
        meilleur,
        ga_meilleur_fitness: outcome.best_fitness,
        evaluations_controlees: outcome.evaluations,
        mur_preparation_s: t_prep,
        mur_ag_s: t_ga,
        mur_par_generation_s: walls,
        fils_rayon: rayon::current_num_threads(),
    };
    Ok(SectorRun {
        problem: pb,
        outcome,
        best,
        report,
    })
}

/// JSON indente d'un objet serialisable (pilotes sans dependance directe a serde_json).
pub fn to_json<T: Serialize>(t: &T) -> Result<String> {
    Ok(serde_json::to_string_pretty(t)?)
}
