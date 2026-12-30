//! S2 (PROGRAMME 2.2) : secteur a frontiere figee, flux de bordure observes.
//! Conservation a chaque pas, determinisme bit a bit, sortie au credit d'ecoulement.

use std::collections::HashMap;
use twin_core::border::{prepare, BorderFlows, Prepared, Roles, Source, LOOKBACK_S};
use twin_core::demand::{synthetic_trips, Trip};
use twin_core::network::{EdgeConsts, Network};
use twin_core::output::parquet_bytes;
use twin_core::params::Params;
use twin_core::routing::{routing_costs, shortest_routes, Routes};
use twin_core::signals::SignalTable;
use twin_core::sim::{Scenario, Sim, SimConfig, SimOutput};

fn params() -> Params {
    Params::from_json_str(include_str!("data/params_v1.json")).unwrap()
}

const CFG: SimConfig = SimConfig {
    start_s: 8.0 * 3600.0,
    end_s: 10.0 * 3600.0,
    max_drain_s: 2.0 * 3600.0,
    no_block_box: false,
    node_rules: twin_core::sim::NodeRules::OFF,
};

struct World {
    net: Network,
    params: Params,
    signals: SignalTable,
    trips: Vec<Trip>,
    routes: Routes,
    cost: Vec<f64>,
    keep: Vec<bool>,
    roles: Roles,
}

/// Grille 7 x 7 a feux, secteur = aretes dont une extremite est dans le carre central
/// [400, 800] m (bordure sur les quatre cotes), demande synthetique sur Paris-grille.
fn world(n_trips: usize) -> World {
    let params = params();
    let net = Network::grid(7, 7, 200.0, 1, 50.0, "secondary", true).unwrap();
    let signals = SignalTable::reconstruct(&net, &params).unwrap();
    let consts = EdgeConsts::new(&net, &params);
    let cost = routing_costs(&net, &consts, &signals);
    let inside = |(x, y): (f64, f64)| (400.0..=800.0).contains(&x) && (400.0..=800.0).contains(&y);
    let keep: Vec<bool> = net
        .edges
        .iter()
        .map(|e| inside(net.node_xy[e.from]) || inside(net.node_xy[e.to]))
        .collect();
    let trips = synthetic_trips(&net, n_trips, CFG.start_s - LOOKBACK_S, CFG.end_s, &[], 11);
    let routes = shortest_routes(&net, &trips, &cost);
    let roles = Roles::topological(&net, &keep).unwrap();
    World {
        net,
        params,
        signals,
        trips,
        routes,
        cost,
        keep,
        roles,
    }
}

/// Flux observes : la moitie des entrees ; 8 h, une sur deux au-dessus de la capacite (borne de
/// capacite), 9 h nul. `k` : sensibilite.
fn flows(w: &World, k: Option<f64>) -> BorderFlows {
    let mut obs = HashMap::new();
    for (i, e) in (0..w.net.edges.len())
        .filter(|&e| w.roles.entry[e])
        .enumerate()
    {
        if i % 2 == 0 {
            let m = if i % 4 == 0 { 5000.0 } else { 100.0 + i as f64 };
            obs.insert((e, 8), m);
            obs.insert((e, 9), 0.0);
        }
    }
    BorderFlows::new(obs, k).unwrap()
}

fn run_k(
    w: &World,
    seed: u64,
    check_each_step: bool,
    k: Option<f64>,
) -> (Prepared, SimOutput, Vec<u8>) {
    let (sub, emap, nmap) = w.net.subnetwork(&w.keep).unwrap();
    let sig = w.signals.restrict(&emap, &nmap, sub.edges.len()).unwrap();
    let f = flows(w, k);
    let cap: Vec<f64> = EdgeConsts::new(&w.net, &w.params)
        .cap_vps
        .iter()
        .map(|c| c * 3600.0)
        .collect();
    let pr = prepare(
        &w.net,
        &w.trips,
        &w.routes,
        &w.cost,
        &w.roles,
        &emap,
        sub.edges.len(),
        &f,
        &cap,
        CFG.start_s,
        CFG.end_s,
        seed,
    )
    .unwrap();
    let sc = Scenario {
        net: &sub,
        params: &w.params,
        signals: &sig,
        trips: &pr.trips,
        routes: &pr.routes,
    };
    let mut sim = Sim::new(sc, CFG, seed)
        .unwrap()
        .with_exit_signal(pr.exit_mask.clone())
        .unwrap();
    let mut steps = 0u64;
    while sim.time() < CFG.end_s + CFG.max_drain_s {
        sim.step();
        steps += 1;
        if check_each_step {
            let en_cours = sim.count_waiting() + sim.count_on_edges();
            assert_eq!(
                sim.departed(),
                sim.arrived() + en_cours,
                "conservation violee au pas {steps}"
            );
            if let Err(m) = sim.check_invariants() {
                panic!("invariant viole au pas {steps} : {m}");
            }
        }
    }
    let out = sim.finish();
    let consts = EdgeConsts::new(&sub, &w.params);
    let bytes = parquet_bytes(&sub, &consts, std::slice::from_ref(&out)).unwrap();
    (pr, out, bytes)
}

fn run(w: &World, seed: u64, check_each_step: bool) -> (Prepared, SimOutput, Vec<u8>) {
    run_k(w, seed, check_each_step, None)
}

#[test]
fn s2_conservation_a_chaque_pas() {
    let w = world(6000);
    let n_entry = w.roles.entry.iter().filter(|&&x| x).count();
    let n_exit = w.roles.exit.iter().filter(|&&x| x).count();
    assert!(n_entry >= 8 && n_exit >= 8, "bordure trop petite");
    let (pr, out, _) = run(&w, 1, true);
    // Toute la demande preparee est injectee ou comptee non routable (aucune).
    assert_eq!(out.departed + out.unroutable, pr.trips.len() as u64);
    assert_eq!(out.unroutable, 0);
    assert_eq!(out.departed, out.arrived + out.en_cours);
    // Les deux sources et la borne de capacite sont sollicitees.
    let obs: Vec<_> = pr
        .rows
        .iter()
        .filter(|r| r.source == Source::Observe)
        .collect();
    assert!(obs.iter().any(|r| r.borne == 1) && obs.iter().any(|r| r.borne == 0));
    assert!(pr
        .rows
        .iter()
        .any(|r| r.source == Source::APriori && r.injectes > 0));
    // Bilan de bordure : injectes venant de l'exterieur + departs a l'origine = trajets.
    let ext: u64 = pr.rows.iter().map(|r| r.injectes).sum();
    assert_eq!(ext + pr.origine_secteur, pr.trips.len() as u64);
    for r in &obs {
        let cible = (r.cible.round() as u64).saturating_sub(r.origine);
        assert_eq!(
            r.injectes + r.deficit,
            cible,
            "quota de {} h {}",
            r.edge_id,
            r.hour
        );
        assert!(r.cible <= r.m_obs.unwrap() + 1e-9);
    }
    // Sensibilite k = 2 : conservation et bornes [P / 2, 2 P] tenues.
    let (pk, ok, _) = run_k(&w, 1, true, Some(2.0));
    assert_eq!(ok.departed, ok.arrived + ok.en_cours);
    for r in pk.rows.iter().filter(|r| r.source == Source::Observe) {
        let p = (r.reserve + r.origine) as f64;
        assert!(r.cible >= p / 2.0 - 1e-9 && r.cible <= p * 2.0 + 1e-9);
    }
    assert!(pk.rows.iter().any(|r| r.borne == 2) && pk.rows.iter().any(|r| r.borne == -2));
    eprintln!(
        "[S2 conservation] trajets={} injectes={} arrives={} en_cours_fin={} coinces={}",
        pr.trips.len(),
        out.departed,
        out.arrived,
        out.en_cours,
        out.stuck_total
    );
}

#[test]
fn s2_determinisme_bit_a_bit() {
    let w = world(6000);
    let (pa, a, ba) = run(&w, 3, false);
    let (pb, b, bb) = run(&w, 3, false);
    assert_eq!(ba, bb, "meme graine : sorties Parquet differentes");
    assert_eq!(a.trip_arrival_s.len(), b.trip_arrival_s.len());
    assert!(a
        .trip_arrival_s
        .iter()
        .zip(&b.trip_arrival_s)
        .all(|(x, y)| x.to_bits() == y.to_bits()));
    assert_eq!(pa.rows, pb.rows);
    // Autre graine : autres instants d'injection (la graine agit).
    let (_, _, bc) = run(&w, 4, false);
    assert_ne!(ba, bc);
    // Les fils de rayon n'interviennent pas dans une replication : un pool a 1 fil donne le
    // meme resultat que le pool global.
    let one = rayon::ThreadPoolBuilder::new()
        .num_threads(1)
        .build()
        .unwrap()
        .install(|| run(&w, 3, false).2);
    assert_eq!(ba, one);
}

#[test]
fn s2_sortie_au_credit_d_ecoulement() {
    // Couloir 0 -> 1 -> 2 : e0 entree, e1 sortie ; capacite de e1 = moitie de celle de e0 ;
    // 1 depart par seconde (au-dela des deux capacites).
    // Sans masque, les vehicules en fin d'itineraire sortent sans capacite ; avec le masque,
    // le debit de sortie est borne par la capacite de e1.
    let p = params();
    let net = Network::corridor(&[(100.0, 1, 36.0, 1.0), (100.0, 1, 36.0, 0.5)]).unwrap();
    let sig = SignalTable::reconstruct(&net, &p).unwrap();
    let trips: Vec<Trip> = (0..3600)
        .map(|i| Trip {
            origin: 0,
            dest: 1,
            depart_s: CFG.start_s + i as f64,
        })
        .collect();
    let routes = Routes {
        paths: vec![vec![0, 1]],
        trip_route: vec![Some(0); trips.len()],
    };
    let sc = Scenario {
        net: &net,
        params: &p,
        signals: &sig,
        trips: &trips,
        routes: &routes,
    };
    let cfg = SimConfig {
        end_s: CFG.start_s + 3600.0,
        ..CFG
    };
    let free = Sim::new(sc, cfg, 1).unwrap().run();
    let capped = Sim::new(sc, cfg, 1)
        .unwrap()
        .with_exit_signal(vec![false, true])
        .unwrap()
        .run();
    let consts = EdgeConsts::new(&net, &p);
    let cap_h = consts.cap_vps[1] * 3600.0;
    let exits = |o: &SimOutput| o.stats[0][1].exits as f64;
    assert!(
        exits(&capped) <= cap_h + 1.0,
        "{} > capacite {cap_h}",
        exits(&capped)
    );
    assert!(exits(&free) > exits(&capped));
    assert_eq!(capped.departed, capped.arrived + capped.en_cours);
    assert!(Sim::new(sc, cfg, 1)
        .unwrap()
        .with_exit_signal(vec![true])
        .is_err());
}
