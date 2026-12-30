//! P1-H (H1) : stockage minimal par arete (`engine.min_storage_veh`, option `--min-storage`,
//! desactive par defaut) et journal des anneaux (`SimOutput::ring_log`, diagnostic).

use twin_core::assign::{adaptive_assignment, AssignConfig};
use twin_core::criteria::p1_criteria;
use twin_core::demand::{synthetic_trips, Trip};
use twin_core::network::{Edge, EdgeConsts, Network};
use twin_core::output::parquet_bytes;
use twin_core::params::Params;
use twin_core::routing::{routing_costs, shortest_routes};
use twin_core::signals::SignalTable;
use twin_core::sim::{Scenario, Sim, SimConfig, SimOutput};

fn params(min_storage: Option<u32>) -> Params {
    let mut p = Params::from_json_str(include_str!("data/params_v1.json")).unwrap();
    p.engine.min_storage_veh = min_storage;
    p
}

fn edge(id: i32, from: usize, to: usize, len: f64, lanes: u32) -> Edge {
    Edge {
        id,
        from,
        to,
        length_m: len,
        lanes,
        free_speed_mps: 50.0 / 3.6,
        highway: "test".into(),
        capacity_factor: 1.0,
    }
}

fn cfg(start_s: f64, end_s: f64, drain_s: f64) -> SimConfig {
    SimConfig {
        start_s,
        end_s,
        max_drain_s: drain_s,
        no_block_box: false,
        node_rules: twin_core::sim::NodeRules::OFF,
    }
}

#[test]
fn stockage_minimal_desactive_par_defaut_et_applique_seulement_aux_aretes_courtes() {
    let net = Network::new(
        (0..4).collect(),
        vec![(0.0, 0.0), (5.0, 0.0), (20.0, 0.0), (120.0, 0.0)],
        vec![false; 4],
        vec![
            edge(0, 0, 1, 5.0, 1),   // floor(0,67) -> 1
            edge(1, 1, 2, 15.0, 1),  // 2
            edge(2, 2, 3, 100.0, 1), // 13
            edge(3, 1, 2, 15.0, 2),  // 4
        ],
    )
    .unwrap();
    let def = Params::from_json_str(include_str!("data/params_v1.json")).unwrap();
    assert_eq!(def.engine.min_storage_veh, None, "desactive par defaut");
    assert_eq!(EdgeConsts::new(&net, &def).storage, vec![1, 2, 13, 4]);
    assert_eq!(
        EdgeConsts::new(&net, &params(Some(1))).storage,
        vec![1, 2, 13, 4]
    );
    assert_eq!(
        EdgeConsts::new(&net, &params(Some(3))).storage,
        vec![3, 3, 13, 4]
    );
    let json = include_str!("data/params_v1.json").replacen(
        "\"stuck_time_s\": 300.0",
        "\"stuck_time_s\": 300.0, \"min_storage_veh\": 0",
        1,
    );
    assert!(Params::from_json_str(&json).is_err(), "0 refuse");
}

/// Anneau de 4 aretes de 8 m (stockage 1), 8 trajets de i vers i+2 au meme instant.
fn ring_case() -> (Network, Vec<Trip>) {
    let xy = vec![(0.0, 0.0), (8.0, 0.0), (8.0, 8.0), (0.0, 8.0)];
    let edges = (0..4)
        .map(|i| edge(i as i32, i, (i + 1) % 4, 8.0, 1))
        .collect();
    let net = Network::new((0..4).collect(), xy, vec![false; 4], edges).unwrap();
    let trips = (0..8)
        .map(|k| Trip {
            origin: k % 4,
            dest: (k + 2) % 4,
            depart_s: 8.0 * 3600.0,
        })
        .collect();
    (net, trips)
}

/// Simule pas a pas avec conservation a chaque pas ; renvoie la sortie et le depassement maximal.
fn run_checked(net: &Network, p: &Params, trips: &[Trip], seed: u64) -> (SimOutput, usize) {
    let sig = SignalTable::none(net.edges.len());
    let consts = EdgeConsts::new(net, p);
    let routes = shortest_routes(net, trips, &routing_costs(net, &consts, &sig));
    let sc = Scenario {
        net,
        params: p,
        signals: &sig,
        trips,
        routes: &routes,
    };
    let c = cfg(8.0 * 3600.0, 8.0 * 3600.0 + 600.0, 7200.0);
    let mut sim = Sim::new(sc, c, seed).unwrap();
    let mut over = 0;
    let drain_end = c.end_s + c.max_drain_s;
    while sim.time() < c.end_s - 1e-9
        || (sim.departed() > sim.arrived() && sim.time() < drain_end - 1e-9)
    {
        sim.step();
        assert_eq!(
            sim.departed(),
            sim.arrived() + sim.count_waiting() + sim.count_on_edges(),
            "conservation"
        );
        over = over.max(sim.check_invariants().unwrap());
    }
    (sim.finish(), over)
}

#[test]
fn anneau_court_supprime_par_le_stockage_minimal_et_journal_coherent() {
    let (net, trips) = ring_case();
    let (r, _) = run_checked(&net, &params(None), &trips, 1);
    let (m, over_m) = run_checked(&net, &params(Some(3)), &trips, 1);
    let cr = p1_criteria(&net, &r);
    let cm = p1_criteria(&net, &m);
    eprintln!(
        "[h1 anneau] ref : releves anneau {} coinces {} ; stockage 3 : releves anneau {} coinces {}",
        cr.releves_anneau_total, r.stuck_total, cm.releves_anneau_total, m.stuck_total
    );
    for o in [&r, &m] {
        assert_eq!(o.arrived, 8, "tous arrives");
        // Journal des anneaux coherent avec les releves horaires.
        let n: u32 = o.hours.iter().map(|h| h.releves_anneau).sum();
        assert_eq!(o.ring_log.len() as u32, n);
        let amax = o.hours.iter().map(|h| h.anneau_max).max().unwrap_or(0);
        let lmax = o
            .ring_log
            .iter()
            .flat_map(|s| s.rings.iter().map(Vec::len))
            .max()
            .unwrap_or(0);
        assert_eq!(lmax as u32, amax);
        for s in &o.ring_log {
            assert!(s
                .rings
                .iter()
                .all(|x| x.len() >= 2 && x.iter().all(|&e| e < 4)));
        }
    }
    assert!(cr.releves_anneau_total > 0, "reference : anneau attendu");
    assert!(r.stuck_total > 0);
    assert_eq!(cm.releves_anneau_total, 0, "stockage 3 : plus d'anneau");
    assert_eq!(m.stuck_total, 0);
    assert_eq!(over_m, 0);
}

#[test]
fn stockage_minimal_conservation_et_deterministe_a_1_et_n_fils() {
    // Grille 8 x 8 a aretes de 12 m (stockage 1 en reference, 3 sous H1), feux reconstruits,
    // reaffectation (4 iterations, p = 0,5).
    let p = params(Some(3));
    let net = Network::grid(8, 8, 12.0, 1, 50.0, "secondary", true).unwrap();
    let signals = SignalTable::reconstruct(&net, &p).unwrap();
    let trips = synthetic_trips(&net, 3_000, 8.0 * 3600.0, 9.0 * 3600.0, &[], 7);
    let consts = EdgeConsts::new(&net, &p);
    assert!(consts.storage.iter().all(|&s| s == 3));
    let c = cfg(8.0 * 3600.0, 9.0 * 3600.0, 3600.0);
    let mut ac = AssignConfig::from_params(&p, 0.5).unwrap();
    ac.max_iterations = 4;
    let run = |threads: usize| {
        let pool = rayon::ThreadPoolBuilder::new()
            .num_threads(threads)
            .build()
            .unwrap();
        pool.install(|| {
            let r = adaptive_assignment(&net, &p, &signals, &trips, c, 11, &ac, true).unwrap();
            let bytes =
                parquet_bytes(&net, &consts, &[r.first.clone().unwrap(), r.last.clone()]).unwrap();
            let log: Vec<_> = r
                .log
                .iter()
                .map(|l| {
                    (
                        l.departed,
                        l.arrived,
                        l.en_cours,
                        l.stuck_total,
                        l.changed,
                        l.relative_gap.to_bits(),
                    )
                })
                .collect();
            let rings: Vec<_> = r.last.ring_log.iter().map(|s| s.rings.clone()).collect();
            (bytes, r.routes.trip_route, log, rings)
        })
    };
    let a = run(1);
    let b = run(1);
    let n = run(6);
    // Conservation en fin de chaque iteration : injectes = arrives + en cours.
    assert!(a.2.iter().all(|x| x.0 == x.1 + x.2 && x.0 > 0));
    assert_eq!(a, b, "meme graine, sorties differentes");
    assert_eq!(a, n, "sorties differentes a 1 et 6 fils");
    // Le stockage minimal change bien la simulation sur ce reseau.
    let p0 = params(None);
    let c0 = EdgeConsts::new(&net, &p0);
    let s0 = SignalTable::reconstruct(&net, &p0).unwrap();
    let r0 = adaptive_assignment(&net, &p0, &s0, &trips, c, 11, &ac, false).unwrap();
    let r3 = adaptive_assignment(&net, &p, &signals, &trips, c, 11, &ac, false).unwrap();
    assert_ne!(
        parquet_bytes(&net, &c0, &[r0.last]).unwrap(),
        parquet_bytes(&net, &consts, &[r3.last]).unwrap(),
        "le stockage minimal doit changer la simulation"
    );
}
