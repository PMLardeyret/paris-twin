//! S5 (ADR-010 p.22c) : affectation statique a l'equilibre (Frank-Wolfe, BPR).
//! Equilibre de Wardrop analytique, conservation, determinisme, limite a vide, capacite des feux.

use twin_core::demand::Trip;
use twin_core::network::{Edge, EdgeConsts, Network};
use twin_core::params::Params;
use twin_core::routing::{routing_costs, shortest_routes};
use twin_core::signals::SignalTable;
use twin_core::static_eq::{bpr_capacity_vph, static_equilibrium, StaticConfig, StaticEq};

fn params() -> Params {
    Params::from_json_str(include_str!("data/params_v1.json")).unwrap()
}

fn cfg(alpha: f64) -> StaticConfig {
    StaticConfig {
        bpr_alpha: alpha,
        bpr_beta: 4.0,
        rel_gap: 1e-6,
        max_iterations: 500,
    }
}

fn edge(id: i32, from: usize, to: usize) -> Edge {
    Edge {
        id,
        from,
        to,
        length_m: 100.0,
        lanes: 1,
        free_speed_mps: 10.0,
        highway: "test".into(),
        capacity_factor: 1.0,
    }
}

/// 0 -o-> 1 ; branche A : 1 -a1-> 2 -a2-> 4 ; branche B : 1 -b1-> 3 -b2-> 4 ; 4 -d-> 5.
fn two_routes() -> Network {
    let edges = vec![
        edge(0, 0, 1), // o
        edge(1, 1, 2), // a1
        edge(2, 2, 4), // a2
        edge(3, 1, 3), // b1
        edge(4, 3, 4), // b2
        edge(5, 4, 5), // d
    ];
    let xy = (0..6).map(|i| (i as f64 * 100.0, (i % 2) as f64)).collect();
    Network::new((0..6).collect(), xy, vec![false; 6], edges).unwrap()
}

fn trips_at(o: usize, d: usize, n: usize, hour: f64) -> Vec<Trip> {
    (0..n)
        .map(|i| Trip {
            origin: o,
            dest: d,
            depart_s: hour * 3600.0 + i as f64 * 3600.0 / n as f64,
        })
        .collect()
}

#[test]
fn deux_routes_equilibre_de_wardrop() {
    let net = two_routes();
    // Branche A : 100 s, 400 veh/h ; branche B : 150 s, 800 veh/h ; connecteurs a cout nul.
    let t0 = vec![0.0, 100.0, 0.0, 150.0, 0.0, 0.0];
    let cap = vec![1e9, 400.0, 1e9, 800.0, 1e9, 1e9];
    let c = cfg(0.15);
    let n = 1000usize;
    let trips = trips_at(0, 5, n, 8.0);
    let eq = static_equilibrium(&net, &t0, &cap, &trips, &c).unwrap();
    let log = eq.logs()[0].clone();
    assert!(log.converged, "non converge : {:?}", log.gaps);
    assert!(log.rel_gap < 1e-6);
    // Equilibre analytique : tA(xA) = tB(n - xA), par bissection.
    let f = |xa: f64| c.bpr(100.0, xa, 400.0) - c.bpr(150.0, n as f64 - xa, 800.0);
    let (mut lo, mut hi) = (0.0, n as f64);
    for _ in 0..200 {
        let m = 0.5 * (lo + hi);
        if f(m) < 0.0 {
            lo = m;
        } else {
            hi = m;
        }
    }
    let xa_star = 0.5 * (lo + hi);
    assert!(
        xa_star > 100.0 && xa_star < 900.0,
        "cas test degenere : {xa_star}"
    );
    let xa = eq.hours[0].flow[1];
    assert!(
        (xa - xa_star).abs() < 1e-3 * n as f64,
        "xA = {xa}, attendu {xa_star}"
    );
    // Couts egaux sur les deux branches (Wardrop).
    let ta = c.bpr(100.0, xa, 400.0);
    let tb = c.bpr(150.0, eq.hours[0].flow[3], 800.0);
    assert!((ta - tb).abs() / ta < 1e-3, "tA = {ta}, tB = {tb}");
    // Iteration 0 = tout ou rien a vide (toute la demande sur A) ; l'ecart decroit au total.
    assert!(log.gaps[0] > log.rel_gap);
    // Conservation par itineraire.
    let pf = eq.od_path_flows(8, 0, 5).unwrap();
    assert_eq!(pf.len(), 2);
    let s: f64 = pf.iter().map(|p| p.1).sum();
    assert!((s - n as f64).abs() < 1e-9 * n as f64);
    // Discretisation : n itineraires, part de A proche de xA (tirage systematique : ecart < 1).
    let (routes, err) = eq.routes(&trips, 7).unwrap();
    assert_eq!(routes.trip_route.len(), n);
    let on_a = routes
        .trip_route
        .iter()
        .filter(|r| routes.paths[r.unwrap() as usize].contains(&1))
        .count();
    assert!(
        (on_a as f64 - xa).abs() <= 1.0,
        "{on_a} trajets sur A, xA = {xa}"
    );
    assert!(err[0].1 < 1e-2, "ecart discret {}", err[0].1);
}

fn grid_case() -> (Network, Vec<f64>, Vec<f64>, Vec<Trip>) {
    let p = params();
    let net = Network::grid(6, 6, 200.0, 1, 50.0, "residential", true).unwrap();
    let consts = EdgeConsts::new(&net, &p);
    let sig = SignalTable::reconstruct(&net, &p).unwrap();
    let t0 = routing_costs(&net, &consts, &sig);
    let (cap, fallback) = bpr_capacity_vph(&net, &consts, &sig);
    assert_eq!(fallback, 0);
    // Demande lourde et deterministe : 2 heures, couples (e, f) tires par un LCG.
    let m = net.edges.len();
    let mut s: u64 = 12345;
    let mut next = || {
        s = s
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        (s >> 33) as usize
    };
    let mut trips = Vec::new();
    for h in [7.0, 8.0] {
        for i in 0..20000 {
            let o = next() % m;
            let d = next() % m;
            trips.push(Trip {
                origin: o,
                dest: d,
                depart_s: h * 3600.0 + (i as f64) * 0.18,
            });
        }
    }
    (net, t0, cap, trips)
}

fn check_paths(net: &Network, eq: &StaticEq, trips: &[Trip]) {
    for t in trips {
        let h = (t.depart_s / 3600.0).floor() as i64;
        let pf = eq.od_path_flows(h, t.origin, t.dest).unwrap();
        let d = eq.od_demand(h, t.origin, t.dest).unwrap();
        let s: f64 = pf.iter().map(|p| p.1).sum();
        assert!((s - d).abs() < 1e-9 * d.max(1.0), "OD {t:?} : {s} != {d}");
        for (p, f) in pf {
            assert!(f >= 0.0);
            assert_eq!(p[0] as usize, t.origin);
            assert_eq!(*p.last().unwrap() as usize, t.dest);
            for w in p.windows(2) {
                let (a, b) = (w[0] as usize, w[1] as usize);
                assert_eq!(net.edges[a].to, net.edges[b].from, "itineraire discontinu");
                assert!(net.turn_allowed(a, b), "enchainement interdit");
            }
        }
    }
}

#[test]
fn conservation_et_flux_par_arete() {
    let (net, t0, cap, trips) = grid_case();
    // Ecart cible du CLI (1e-3, DEC-log S5) : Frank-Wolfe ralentit fortement en dessous.
    let c = StaticConfig {
        rel_gap: 1e-3,
        max_iterations: 200,
        ..cfg(0.15)
    };
    let eq = static_equilibrium(&net, &t0, &cap, &trips, &c).unwrap();
    check_paths(&net, &eq, &trips);
    for (h, sol) in eq.hours.iter().enumerate() {
        let l = &sol.log;
        assert_eq!(l.trips, 20000);
        assert_eq!(l.unroutable_trips, 0);
        assert!(l.converged, "heure {h} : {:?}", l.gaps);
        assert!(l.gaps[0] > 1e-2, "cas peu charge : {}", l.gaps[0]);
        assert!(l.max_vc > 1.0, "cas non sature : {}", l.max_vc);
        assert!(l.shift_vs_free > 0.0);
        assert!(l.vht_h >= l.vht_free_h);
    }
    // Flux par arete = somme des flux par itineraire.
    let mut x = vec![vec![0.0; net.edges.len()]; 2];
    let mut seen = std::collections::BTreeSet::new();
    for t in &trips {
        let h = (t.depart_s / 3600.0).floor() as i64;
        if !seen.insert((h, t.origin, t.dest)) {
            continue;
        }
        for (p, f) in eq.od_path_flows(h, t.origin, t.dest).unwrap() {
            for e in p {
                x[(h - 7) as usize][e as usize] += f;
            }
        }
    }
    for (h, sol) in eq.hours.iter().enumerate() {
        for (e, &v) in sol.flow.iter().enumerate() {
            assert!(
                (v - x[h][e]).abs() < 1e-6 * v.max(1.0),
                "arete {e} : {v} != {}",
                x[h][e]
            );
        }
    }
    // Discretisation : un itineraire par trajet, de son origine a sa destination.
    let (routes, err) = eq.routes(&trips, 3).unwrap();
    assert_eq!(routes.trip_route.len(), trips.len());
    for (t, r) in trips.iter().zip(&routes.trip_route) {
        let p = &routes.paths[r.unwrap() as usize];
        assert_eq!(p[0] as usize, t.origin);
        assert_eq!(*p.last().unwrap() as usize, t.dest);
    }
    for (_, e) in err {
        assert!(e < 0.1, "ecart discret {e}");
    }
    // Trajet inconnu de l'affectation : refuse.
    let alien = Trip {
        origin: 0,
        dest: 1,
        depart_s: 20.0 * 3600.0,
    };
    assert!(eq.routes(&[alien], 3).is_err());
}

#[test]
fn deterministe_bit_a_bit_quel_que_soit_le_nombre_de_fils() {
    let (net, t0, cap, trips) = grid_case();
    let c = StaticConfig {
        rel_gap: 1e-4,
        max_iterations: 60,
        ..cfg(0.15)
    };
    let run = |threads: usize| {
        let pool = rayon::ThreadPoolBuilder::new()
            .num_threads(threads)
            .build()
            .unwrap();
        pool.install(|| {
            let eq = static_equilibrium(&net, &t0, &cap, &trips, &c).unwrap();
            let r = eq.routes(&trips, 11).unwrap().0;
            (eq, r)
        })
    };
    let (a, ra) = run(1);
    let (b, rb) = run(8);
    for (x, y) in a.hours.iter().zip(&b.hours) {
        let bits = |v: &[f64]| v.iter().map(|f| f.to_bits()).collect::<Vec<_>>();
        assert_eq!(bits(&x.flow), bits(&y.flow));
        assert_eq!(bits(&x.log.gaps), bits(&y.log.gaps));
        assert_eq!(bits(&x.log.lambdas), bits(&y.log.lambdas));
    }
    assert_eq!(ra.paths, rb.paths);
    assert_eq!(ra.trip_route, rb.trip_route);
    // Meme graine, deux appels : identiques ; autre graine : tirage different.
    let (rc, _) = a.routes(&trips, 11).unwrap();
    assert_eq!(rc.trip_route, ra.trip_route);
    let (rd, _) = a.routes(&trips, 12).unwrap();
    assert_ne!(rd.trip_route, ra.trip_route);
}

#[test]
fn sans_congestion_egal_au_plus_court_chemin_a_vide() {
    let (net, t0, cap, trips) = grid_case();
    let eq = static_equilibrium(&net, &t0, &cap, &trips, &cfg(0.0)).unwrap();
    for l in eq.logs() {
        assert!(l.converged);
        assert_eq!(l.iterations, 0);
        assert!(l.rel_gap < 1e-12, "{}", l.rel_gap);
    }
    let (r, err) = eq.routes(&trips, 1).unwrap();
    let base = shortest_routes(&net, &trips, &t0);
    for (i, (a, b)) in r.trip_route.iter().zip(&base.trip_route).enumerate() {
        let pa = &r.paths[a.unwrap() as usize];
        let pb = &base.paths[b.unwrap() as usize];
        assert_eq!(pa, pb, "trajet {i}");
    }
    for (_, e) in err {
        assert_eq!(e, 0.0);
    }
}

#[test]
fn capacite_reduite_par_la_part_de_vert() {
    let p = params();
    let net = Network::grid(3, 3, 200.0, 2, 50.0, "residential", true).unwrap();
    let consts = EdgeConsts::new(&net, &p);
    let sig = SignalTable::reconstruct(&net, &p).unwrap();
    let (cap, _) = bpr_capacity_vph(&net, &consts, &sig);
    let mut signalled = 0;
    for (e, &ce) in cap.iter().enumerate() {
        let base = consts.cap_vps[e] * 3600.0;
        match sig.edge_signal[e] {
            None => assert_eq!(ce, base),
            Some((pi, k)) => {
                let pl = &sig.plans[pi as usize];
                let g = pl.effective_green(k as usize) / pl.cycle_s;
                assert!((ce - base * g).abs() < 1e-9 * base);
                assert!(ce < base);
                signalled += 1;
            }
        }
    }
    assert!(signalled > 0);
}

#[test]
fn reglage_invalide_refuse() {
    let net = two_routes();
    let t0 = vec![1.0; 6];
    let cap = vec![100.0; 6];
    let trips = trips_at(0, 5, 3, 8.0);
    for c in [
        StaticConfig {
            bpr_alpha: -1.0,
            ..cfg(0.15)
        },
        StaticConfig {
            bpr_beta: 0.5,
            ..cfg(0.15)
        },
        StaticConfig {
            rel_gap: 0.0,
            ..cfg(0.15)
        },
    ] {
        assert!(static_equilibrium(&net, &t0, &cap, &trips, &c).is_err());
    }
    let mut bad = cap.clone();
    bad[2] = 0.0;
    assert!(static_equilibrium(&net, &t0, &bad, &trips, &cfg(0.15)).is_err());
}
