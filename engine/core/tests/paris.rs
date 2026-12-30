//! Essais sur le reseau de Paris entier (data/processed, lecture seule). Ignores par defaut :
//! `cargo test --release --locked -p twin-core --test paris -- --ignored --nocapture`.
//! Variables : PT_N (liste de demandes horaires, defaut 10000,20000,30000,40000,50000),
//! PT_SEEDS (defaut 1,2,3), PT_PARAMS (JSON de parametres, defaut fixture).

use rayon::prelude::*;
use std::path::{Path, PathBuf};
use twin_core::demand::synthetic_trips;
use twin_core::network::{EdgeConsts, Network};
use twin_core::params::Params;
use twin_core::routing::{free_flow_costs, routing_costs, shortest_routes};
use twin_core::signals::SignalTable;
use twin_core::sim::{Scenario, Sim, SimConfig};

fn root() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../..")
}

fn env_list(name: &str, default: &str) -> Vec<u64> {
    std::env::var(name)
        .unwrap_or_else(|_| default.into())
        .split(',')
        .map(|x| x.trim().parse().unwrap())
        .collect()
}

struct Paris {
    net: Network,
    params: Params,
    signals: SignalTable,
    candidates: Vec<usize>,
}

fn paris() -> Option<Paris> {
    let d = root().join("data/processed");
    let edges = d.join("network_paris.parquet");
    if !edges.exists() {
        eprintln!("[paris] reseau absent, essai saute");
        return None;
    }
    let params = match std::env::var("PT_PARAMS") {
        Ok(p) => Params::from_json_file(Path::new(&p)).unwrap(),
        Err(_) => Params::from_json_str(include_str!("data/params_v1.json")).unwrap(),
    };
    let net = Network::from_parquet(
        &edges,
        &d.join("network_nodes.parquet"),
        Some(&d.join("intersections.parquet")),
    )
    .unwrap();
    let signals = SignalTable::reconstruct(&net, &params).unwrap();
    let candidates = net.main_component_edges();
    Some(Paris {
        net,
        params,
        signals,
        candidates,
    })
}

/// Resultat d'une journee-graine.
#[derive(Debug)]
struct Run {
    n: u64,
    seed: u64,
    departed: u64,
    arrived: u64,
    unroutable: u64,
    stuck: u64,
    rotations_au_rouge: u64,
    drain_end_h: f64,
    speed_kmh: f64,
    max_overflow: f64,
}

fn run(p: &Paris, n: u64, seed: u64) -> Run {
    let cfg = SimConfig {
        start_s: 8.0 * 3600.0,
        end_s: 9.0 * 3600.0,
        max_drain_s: 3.0 * 3600.0,
        no_block_box: false,
        node_rules: twin_core::sim::NodeRules::OFF,
    };
    let trips = synthetic_trips(
        &p.net,
        n as usize,
        cfg.start_s,
        cfg.end_s,
        &p.candidates,
        seed,
    );
    let consts = EdgeConsts::new(&p.net, &p.params);
    let cost = if std::env::var("PT_ROUTING").as_deref() == Ok("free") {
        free_flow_costs(&p.net, &consts)
    } else {
        routing_costs(&p.net, &consts, &p.signals)
    };
    let routes = shortest_routes(&p.net, &trips, &cost);
    let sc = Scenario {
        net: &p.net,
        params: &p.params,
        signals: &p.signals,
        trips: &trips,
        routes: &routes,
    };
    let mut sim = Sim::new(sc, cfg, seed).unwrap();
    let mut max_overflow: f64 = 0.0;
    let end = cfg.end_s + cfg.max_drain_s;
    while sim.time() < end - 1e-9 && (sim.time() < cfg.end_s || sim.departed() > sim.arrived()) {
        sim.step();
        if std::env::var("PT_DIAG").is_ok()
            && sim.time() >= cfg.end_s - 1800.0
            && (sim.time() as u64).is_multiple_of(1800)
        {
            diagnose(p, &sim.edge_states(), sim.time());
        }
        if (sim.time() as u64).is_multiple_of(60) {
            for s in sim.edge_states() {
                max_overflow = max_overflow.max(s.queue as f64 / s.storage as f64);
            }
        }
    }
    let out = sim.finish();
    // Vitesse moyenne 8 h-9 h : vehicule-km sortis / vehicule-heures presents.
    let (mut vkm, mut vh) = (0.0, 0.0);
    for (e, s) in out.stats[0].iter().enumerate() {
        vkm += f64::from(s.exits) * p.net.edges[e].length_m / 1000.0;
        vh += s.veh_time_s / 3600.0;
    }
    Run {
        n,
        seed,
        departed: out.departed,
        arrived: out.arrived,
        unroutable: out.unroutable,
        stuck: out.stuck_total,
        rotations_au_rouge: out.rotations_au_rouge,
        drain_end_h: out.end_time_s / 3600.0,
        speed_kmh: vkm / vh,
        max_overflow,
    }
}

/// Graphe d'attente : arete -> arete suivante de sa tete, si la tete est prete et l'aval plein.
fn diagnose(p: &Paris, st: &[twin_core::sim::EdgeState], t: f64) {
    use std::collections::BTreeMap;
    let full = |x: usize| st[x].queue >= st[x].storage;
    let waits: Vec<Option<usize>> = st
        .iter()
        .map(|s| {
            if s.queue > 0 && s.head_ready {
                s.head_next.filter(|&x| full(x))
            } else {
                None
            }
        })
        .collect();
    let n_full = (0..st.len())
        .filter(|&e| st[e].queue > 0 && full(e))
        .count();
    let n_wait = waits.iter().filter(|w| w.is_some()).count();
    // Cycles du graphe fonctionnel.
    let mut state = vec![0u8; st.len()];
    let (mut ncyc, mut biggest, mut in_cyc) = (0, 0, 0);
    for s0 in 0..st.len() {
        let mut path = vec![];
        let mut e = s0;
        loop {
            if state[e] == 1 {
                let pos = path.iter().position(|&x| x == e).unwrap();
                ncyc += 1;
                biggest = biggest.max(path.len() - pos);
                in_cyc += path.len() - pos;
                break;
            }
            if state[e] == 2 {
                break;
            }
            state[e] = 1;
            path.push(e);
            match waits[e] {
                Some(x) => e = x,
                None => break,
            }
        }
        for &x in &path {
            state[x] = 2;
        }
    }
    // Tetes bloquees : classe, voies, aval signalise, stockage de l'aval, d'autres
    // vehicules de la file veulent-ils une autre sortie (blocage de tete de file) ?
    let mut by_class: BTreeMap<String, usize> = BTreeMap::new();
    let mut multi_lane = 0;
    let mut down_small = 0;
    for (e, w) in waits.iter().enumerate() {
        if let Some(x) = w {
            *by_class.entry(p.net.edges[e].highway.clone()).or_default() += 1;
            if p.net.edges[e].lanes > 1 {
                multi_lane += 1;
            }
            if st[*x].storage <= 3 {
                down_small += 1;
            }
        }
    }
    eprintln!(
        "[diag] t={:.0} aretes pleines={n_full} tetes bloquees par aval plein={n_wait} (multi-voies {multi_lane}, aval stockage<=3 {down_small}) cycles={ncyc} aretes en cycle={in_cyc} plus grand={biggest} classes={by_class:?}",
        t
    );
}

/// ESSAI (hors V1.5, prefigure l'etape 4a) : a chaque iteration, 10 % des trajets (tranche
/// deterministe differente a chaque iteration) recalculent leur itineraire sur les temps de
/// parcours simules de l'heure de pointe (loi de Little : temps passe moyen des sortants,
/// au moins le cout de base). Sert seulement a savoir si l'effondrement vient du routage fige.
#[test]
#[ignore]
fn paris_essai_reaffectation() {
    let Some(p) = paris() else { return };
    let ns = env_list("PT_N", "70000,100000");
    let iters = env_list("PT_ITERS", "4")[0];
    let cfg = SimConfig {
        start_s: 8.0 * 3600.0,
        end_s: 9.0 * 3600.0,
        max_drain_s: 2.0 * 3600.0,
        no_block_box: false,
        node_rules: twin_core::sim::NodeRules::OFF,
    };
    ns.par_iter().for_each(|&n| {
        let trips = synthetic_trips(&p.net, n as usize, cfg.start_s, cfg.end_s, &p.candidates, 1);
        let consts = EdgeConsts::new(&p.net, &p.params);
        let base = routing_costs(&p.net, &consts, &p.signals);
        let mut routes = shortest_routes(&p.net, &trips, &base);
        for k in 0..=iters {
            let sc = Scenario {
                net: &p.net,
                params: &p.params,
                signals: &p.signals,
                trips: &trips,
                routes: &routes,
            };
            let out = Sim::new(sc, cfg, 1).unwrap().run();
            eprintln!(
                "[reaff] N={n} iteration={k} arrives={}/{} coinces={} rotations_au_rouge={} fin={:.2} h",
                out.arrived,
                out.departed,
                out.stuck_total,
                out.rotations_au_rouge,
                out.end_time_s / 3600.0
            );
            if k == iters {
                break;
            }
            let cost: Vec<f64> = out.stats[0]
                .iter()
                .enumerate()
                .map(|(e, s)| {
                    if s.exits > 0 {
                        (s.time_on_edge_s / f64::from(s.exits)).max(base[e])
                    } else if s.veh_time_s > 0.0 {
                        // Arete bloquee sans sortie : au moins l'heure entiere.
                        3600.0_f64.max(base[e])
                    } else {
                        base[e]
                    }
                })
                .collect();
            let idx: Vec<usize> = (0..trips.len())
                .filter(|i| i % 10 == k as usize % 10)
                .collect();
            let sub: Vec<_> = idx.iter().map(|&i| trips[i]).collect();
            let r = shortest_routes(&p.net, &sub, &cost);
            let off = routes.paths.len() as u32;
            routes.paths.extend(r.paths);
            for (j, &i) in idx.iter().enumerate() {
                routes.trip_route[i] = r.trip_route[j].map(|x| x + off);
            }
        }
    });
}

#[test]
#[ignore]
fn paris_balayage_de_demande() {
    let Some(p) = paris() else { return };
    let ns = env_list("PT_N", "10000,20000,30000,40000,50000");
    let seeds = env_list("PT_SEEDS", "1,2,3");
    eprintln!(
        "[paris] {} aretes, {} dans la grande composante, {} plans",
        p.net.edges.len(),
        p.candidates.len(),
        p.signals.plans.len()
    );
    let jobs: Vec<(u64, u64)> = ns
        .iter()
        .flat_map(|&n| seeds.iter().map(move |&s| (n, s)))
        .collect();
    let runs: Vec<Run> = jobs.par_iter().map(|&(n, s)| run(&p, n, s)).collect();
    for r in &runs {
        eprintln!(
            "[paris] N={} graine={} injectes={} arrives={} non_routables={} coinces={} rotations_au_rouge={} fin={:.2} h vitesse_8h={:.1} km/h depassement_max={:.2}",
            r.n, r.seed, r.departed, r.arrived, r.unroutable, r.stuck, r.rotations_au_rouge, r.drain_end_h, r.speed_kmh, r.max_overflow
        );
    }
}

/// Premier anneau de files pleines (P1-G, point validator) : demande `PT_TRIPS` (Parquet de
/// trajets), fenetre `PT_START_H` (defaut 8) + 1 h, graine `PT_SEED` (defaut 1), itineraires de
/// l'iteration 0 (comme `adaptive_assignment`). Imprime les aretes du premier anneau releve.
#[test]
#[ignore]
fn paris_premier_anneau() {
    let Some(p) = paris() else { return };
    let Ok(trips_path) = std::env::var("PT_TRIPS") else {
        eprintln!("[anneau] PT_TRIPS absent, essai saute");
        return;
    };
    let start_h: f64 = std::env::var("PT_START_H").map_or(8.0, |x| x.parse().unwrap());
    let seed = env_list("PT_SEED", "1")[0];
    let trips = twin_core::demand::read_trips(&root().join(trips_path), &p.net).unwrap();
    let cfg = SimConfig {
        start_s: start_h * 3600.0,
        end_s: (start_h + 1.0) * 3600.0,
        max_drain_s: 3600.0,
        no_block_box: false,
        node_rules: twin_core::sim::NodeRules::OFF,
    };
    let consts = EdgeConsts::new(&p.net, &p.params);
    let routes = shortest_routes(&p.net, &trips, &routing_costs(&p.net, &consts, &p.signals));
    let sc = Scenario {
        net: &p.net,
        params: &p.params,
        signals: &p.signals,
        trips: &trips,
        routes: &routes,
    };
    let mut sim = Sim::new(sc, cfg, seed).unwrap();
    let end = cfg.end_s + cfg.max_drain_s;
    while sim.time() < end - 1e-9 {
        sim.step();
        if !(sim.time() as u64).is_multiple_of(60) {
            continue;
        }
        let rings = sim.rings();
        if rings.is_empty() {
            continue;
        }
        let st = sim.edge_states();
        for r in &rings {
            eprintln!("[anneau] t={:.0} s, {} aretes :", sim.time(), r.len());
            for &e in r {
                let ed = &p.net.edges[e];
                eprintln!(
                    "  edge_id={} node_id {} -> {} highway={} longueur={:.1} m voies={} file={}/{}",
                    ed.id,
                    p.net.node_ids[ed.from],
                    p.net.node_ids[ed.to],
                    ed.highway,
                    ed.length_m,
                    ed.lanes,
                    st[e].queue,
                    st[e].storage
                );
            }
        }
        return;
    }
    eprintln!("[anneau] aucun anneau jusqu'a {end:.0} s");
}
