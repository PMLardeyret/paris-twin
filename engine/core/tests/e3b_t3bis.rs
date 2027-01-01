//! E3b (protocole v3, S10_protocole_go_v3_v2 § 9 et § 3.4) : T3bis, arc a feux a 30 km/h, boucle
//! virtuelle au milieu de l'arc.
//!
//! Reseau : e0 (0 -> 1, 400 m, amont) -> e1 (1 -> 2, 200 m, arc a feux, 1 voie) -> e2 (2 -> 3,
//! 100 m, 3 voies, aval non limitant) ; approche conflictuelle e3 (4 -> 2, 100 m, sans demande).
//! Feu a 2 phases au noeud 2 (plan de test de E1, gamma = vert effectif / cycle). 30 km/h partout.
//! Boucle : chaine [e1, e0], d = L/2 = 100 m. tau = l_eff / v_libre (valeur de test ; le GO lit
//! tau_g calee, S10 § 3.4). Arrivees de Poisson, 2 h ; heure mesuree : la 2e (1-2 h).
//!
//! Criteres (fixes AVANT le premier passage, sans tolerance dans le document pour « -> ») :
//! - sous la capacite (demande 0,5 x capacite) : file sous le milieu (arriere max < 100 m), Q = 0
//!   exactement, et k_b = q / voies / 3 600 x tau a 1e-12 ;
//! - au-dessus (demande 2 x capacite) : Q >= 0,95 et |k_b - l_eff / 7,5| <= 0,05 x l_eff / 7,5 ;
//! - pour 5 graines chacun.

use arrow::array::{Float64Array, Int32Array, UInt64Array};
use rand::SeedableRng;
use rand_chacha::ChaCha8Rng;
use twin_core::demand::{poisson_arrivals, Trip};
use twin_core::loops::{loop_occupancy_kb, loops_batches, LoopSpec};
use twin_core::network::{Edge, EdgeConsts, Network};
use twin_core::params::Params;
use twin_core::routing::{free_flow_costs, shortest_routes};
use twin_core::signals::{Plan, PlanSource, SignalTable};
use twin_core::sim::{Scenario, Sim, SimConfig};

const V_KMH: f64 = 30.0;

fn params() -> Params {
    Params::from_json_str(include_str!("data/params_v1.json")).unwrap()
}

fn t3bis_net() -> Network {
    let mk = |id: i32, from, to, length_m, lanes| Edge {
        id,
        from,
        to,
        length_m,
        lanes,
        free_speed_mps: V_KMH / 3.6,
        highway: "test".into(),
        capacity_factor: 1.0,
    };
    let edges = vec![
        mk(0, 0, 1, 400.0, 1),
        mk(1, 1, 2, 200.0, 1),
        mk(2, 2, 3, 100.0, 3),
        mk(3, 4, 2, 100.0, 1),
    ];
    let xy = vec![
        (-600.0, 0.0),
        (-200.0, 0.0),
        (0.0, 0.0),
        (100.0, 0.0),
        (0.0, -100.0),
    ];
    Network::new((0..5).collect(), xy, vec![false; 5], edges).unwrap()
}

/// (Q, arriere max (m), debit de l'arc porteur (veh/h), k_b, terme fluide, capacite (veh/h)) de
/// la 2e heure, demande = `ratio` x capacite.
fn t3bis(ratio: f64, seed: u64) -> (f64, f64, f64, f64, f64, f64) {
    let p = params();
    let net = t3bis_net();
    let plan = Plan::from_greens(
        2,
        vec![vec![1], vec![3]],
        &[20.3, 17.6],
        0.37,
        &p.signals,
        PlanSource::Test,
    )
    .unwrap();
    let gamma = plan.effective_green(0) / plan.cycle_s;
    let cap_vph = p.sat_flow_vps_per_lane() * gamma * 3600.0;
    let signals = SignalTable::from_plans(4, vec![plan]).unwrap();
    let consts = EdgeConsts::new(&net, &p);
    let mut rng = ChaCha8Rng::seed_from_u64(seed);
    let trips: Vec<Trip> = poisson_arrivals(ratio * cap_vph / 3600.0, 0.0, 7200.0, &mut rng)
        .into_iter()
        .map(|t| Trip {
            origin: 0,
            dest: 2,
            depart_s: t,
        })
        .collect();
    let routes = shortest_routes(&net, &trips, &free_flow_costs(&net, &consts));
    let sc = Scenario {
        net: &net,
        params: &p,
        signals: &signals,
        trips: &trips,
        routes: &routes,
    };
    let cfg = SimConfig {
        start_s: 0.0,
        end_s: 7200.0,
        max_drain_s: 0.0,
        no_block_box: false,
    };
    let out = Sim::new(sc, cfg, seed)
        .unwrap()
        .with_virtual_loops(vec![LoopSpec {
            serie: "t3bis".into(),
            chain: vec![1, 0],
            voies: 1.0,
            d_m: vec![100.0],
        }])
        .unwrap()
        .run();
    let (a, _) = loops_batches(&net, std::slice::from_ref(&out)).unwrap();
    assert_eq!(a.num_rows(), 2);
    let f = |n: &str| {
        a.column_by_name(n)
            .unwrap()
            .as_any()
            .downcast_ref::<Float64Array>()
            .unwrap()
            .value(1)
    };
    let hour = a
        .column_by_name("hour")
        .unwrap()
        .as_any()
        .downcast_ref::<Int32Array>()
        .unwrap()
        .value(1);
    let edge = a
        .column_by_name("edge_id_boucle")
        .unwrap()
        .as_any()
        .downcast_ref::<Int32Array>()
        .unwrap()
        .value(1);
    let q_vph = a
        .column_by_name("flow_veh")
        .unwrap()
        .as_any()
        .downcast_ref::<UInt64Array>()
        .unwrap()
        .value(1) as f64;
    assert_eq!((hour, edge), (1, 1));
    assert_eq!(q_vph, f64::from(out.stats[1][1].exits));
    assert_eq!(f("secondes"), 3600.0);
    let (q, tail_max) = (f("q_file"), f("arriere_max_m"));
    let l_eff = p.vehicle.occupancy_eff_length_m;
    let jam = p.vehicle.jam_spacing_m;
    let tau = l_eff / (V_KMH / 3.6);
    let kb = loop_occupancy_kb(q, q_vph, 1.0, tau, l_eff, jam);
    let fluid = q_vph / 1.0 / 3600.0 * tau;
    (q, tail_max, q_vph, kb, fluid, cap_vph)
}

#[test]
fn e3b_t3bis_sous_la_capacite_q_nul_et_kb_fluide() {
    for seed in 1..=5u64 {
        let (q, tail_max, q_vph, kb, fluid, cap) = t3bis(0.5, seed);
        eprintln!(
            "[E3b sous] graine {seed} : capacite {cap:.0} veh/h, debit {q_vph} veh/h, arriere max \
             {tail_max} m, Q = {q}, k_b = {kb:.6}, fluide = {fluid:.6}"
        );
        assert!(
            tail_max < 100.0,
            "premisse : file sous le milieu ({tail_max} m)"
        );
        assert_eq!(q, 0.0);
        assert!((kb - fluid).abs() <= 1e-12);
    }
}

#[test]
fn e3b_t3bis_au_dessus_de_la_capacite_q_vers_1() {
    let p = params();
    let cap_kb = p.vehicle.occupancy_eff_length_m / p.vehicle.jam_spacing_m;
    for seed in 1..=5u64 {
        let (q, tail_max, q_vph, kb, _, cap) = t3bis(2.0, seed);
        eprintln!(
            "[E3b au-dessus] graine {seed} : capacite {cap:.0} veh/h, debit {q_vph} veh/h, \
             arriere max {tail_max} m, Q = {q:.5}, k_b = {kb:.5} (plafond {cap_kb:.5})"
        );
        assert!(q >= 0.95, "Q = {q} < 0,95");
        assert!((kb - cap_kb).abs() <= 0.05 * cap_kb, "k_b = {kb}");
    }
}
