//! B3 (retirage de la demande par graine) et P1 (routage adaptatif sensible a la capacite) :
//! tests unitaires sur petits reseaux.

use arrow::array::{ArrayRef, Float64Array, Int64Array, StringArray};
use arrow::datatypes::{DataType, Field, Schema};
use arrow::record_batch::RecordBatch;
use std::fs::File;
use std::sync::Arc;
use twin_core::assign::{
    adaptive_assignment, adaptive_assignment_observed, AssignConfig, AssignEvent,
};
use twin_core::demand::{poisson_redraw, read_trip_table, Trip, TripTable};
use twin_core::network::{Edge, EdgeConsts, Network};
use twin_core::output::write_parquet;
use twin_core::params::Params;
use twin_core::routing::{routing_costs, shortest_routes, td_route, TdCosts, TdScratch};
use twin_core::signals::SignalTable;
use twin_core::sim::{Scenario, Sim, SimConfig};

fn params() -> Params {
    Params::from_json_str(include_str!("data/params_v1.json")).unwrap()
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

// ---------------------------------------------------------------- B3 : retirage

fn table() -> TripTable {
    // 3 zones, 2 heures ; aretes : zone 0 -> {0, 1}, zone 1 -> {2}, zone 2 -> {3, 4}.
    let mut trips = Vec::new();
    let mut oz = Vec::new();
    let mut dz = Vec::new();
    let zone_edges = [vec![0usize, 1], vec![2], vec![3, 4]];
    let mut k = 0usize;
    for h in 0..2u32 {
        for a in 0..3u32 {
            for z in 0..3u32 {
                if a == z {
                    continue;
                }
                let n = 20 + 10 * (a + z + h) as usize;
                for _ in 0..n {
                    let eo = &zone_edges[a as usize];
                    let ed = &zone_edges[z as usize];
                    trips.push(Trip {
                        origin: eo[k % eo.len()],
                        dest: ed[(k / 2) % ed.len()],
                        depart_s: f64::from(h) * 3600.0 + (k % 3600) as f64,
                    });
                    oz.push(a);
                    dz.push(z);
                    k += 1;
                }
            }
        }
    }
    TripTable {
        trips,
        origin_zone: oz,
        dest_zone: dz,
        zones: vec!["a".into(), "b".into(), "c".into()],
    }
}

#[test]
fn b3_retirage_deterministe_et_variable_selon_la_graine() {
    let t = table();
    let a = poisson_redraw(&t, 11);
    let b = poisson_redraw(&t, 11);
    let c = poisson_redraw(&t, 12);
    assert_eq!(a, b, "meme graine => meme demande");
    assert_ne!(a, c, "graines differentes => demandes differentes");
    assert!(a.windows(2).all(|w| w[0].depart_s <= w[1].depart_s));
}

#[test]
fn b3_retirage_esperance_et_zones() {
    // Esperance du total = taille de la liste ; variance de Poisson (= moyenne).
    let t = table();
    let n = t.trips.len() as f64;
    let zone_of = |e: usize| match e {
        0 | 1 => 0,
        2 => 1,
        _ => 2,
    };
    let r = 200;
    let mut tot = 0.0;
    let mut tot2 = 0.0;
    for s in 0..r {
        let d = poisson_redraw(&t, s);
        // Aretes toujours dans le support de la liste, departs dans les heures de la liste.
        for tr in &d {
            assert!(tr.origin <= 4 && tr.dest <= 4);
            assert_ne!(
                zone_of(tr.origin),
                zone_of(tr.dest),
                "aucune cellule intra-zone"
            );
            assert!((0.0..7200.0).contains(&tr.depart_s));
            assert_eq!(tr.depart_s.fract(), 0.0);
        }
        let x = d.len() as f64;
        tot += x;
        tot2 += x * x;
    }
    let m = tot / f64::from(r as u32);
    let v = tot2 / f64::from(r as u32) - m * m;
    let se = (n / f64::from(r as u32)).sqrt();
    assert!((m - n).abs() < 4.0 * se, "moyenne {m} vs liste {n}");
    assert!(v > 0.6 * n && v < 1.5 * n, "variance {v} vs Poisson {n}");
}

#[test]
fn b3_lecture_liste_avec_zones() {
    let net = Network::corridor(&[(100.0, 1, 36.0, 1.0); 3]).unwrap();
    let schema = Schema::new(vec![
        Field::new("origin_edge", DataType::Int64, false),
        Field::new("destination_edge", DataType::Int64, false),
        Field::new("depart_s", DataType::Float64, false),
        Field::new("origin_zone", DataType::Utf8, false),
        Field::new("dest_zone", DataType::Utf8, false),
    ]);
    let cols: Vec<ArrayRef> = vec![
        Arc::new(Int64Array::from(vec![1, 0])),
        Arc::new(Int64Array::from(vec![2, 2])),
        Arc::new(Float64Array::from(vec![30_000.0, 29_000.0])),
        Arc::new(StringArray::from(vec!["z2", "z1"])),
        Arc::new(StringArray::from(vec!["z3", "z3"])),
    ];
    let batch = RecordBatch::try_new(Arc::new(schema), cols).unwrap();
    let path = std::env::temp_dir().join(format!("pt_b3_{}.parquet", std::process::id()));
    write_parquet(File::create(&path).unwrap(), &batch).unwrap();
    let t = read_trip_table(&path, &net).unwrap();
    std::fs::remove_file(&path).ok();
    assert_eq!(t.zones, vec!["z1", "z2", "z3"]);
    assert_eq!(t.trips[0].origin, 0);
    assert_eq!(t.trips[0].depart_s, 29_000.0);
    assert_eq!(t.origin_zone, vec![0, 1]);
    assert_eq!(t.dest_zone, vec![2, 2]);
}

// ---------------------------------------------------------------- P1 : anneaux

#[test]
fn p1_detecteur_d_anneau_sur_un_anneau_bloque() {
    // Anneau de 4 aretes courtes (stockage 2), sans feux ; chaque trajet va de l'arete i a
    // l'arete i+2 : toutes les tetes de file veulent l'arete suivante, pleine => anneau de 4.
    let p = params();
    let xy = vec![(0.0, 0.0), (11.0, 0.0), (11.0, 11.0), (0.0, 11.0)];
    let edges = (0..4)
        .map(|i| edge(i as i32, i, (i + 1) % 4, 11.0, 1))
        .collect();
    let net = Network::new((0..4).collect(), xy, vec![false; 4], edges).unwrap();
    let signals = SignalTable::none(4);
    let trips: Vec<Trip> = (0..40)
        .map(|k| Trip {
            origin: k % 4,
            dest: (k + 2) % 4,
            depart_s: 0.0,
        })
        .collect();
    let consts = EdgeConsts::new(&net, &p);
    let routes = shortest_routes(&net, &trips, &routing_costs(&net, &consts, &signals));
    let sc = Scenario {
        net: &net,
        params: &p,
        signals: &signals,
        trips: &trips,
        routes: &routes,
    };
    let cfg = SimConfig {
        start_s: 0.0,
        end_s: 600.0,
        max_drain_s: 3600.0,
        no_block_box: false,
        node_rules: twin_core::sim::NodeRules::OFF,
    };
    let out = Sim::new(sc, cfg, 1).unwrap().run();
    let h0 = out.hours[0];
    eprintln!("[anneau] {h0:?} premier={:?}", out.first_ring_s);
    assert_eq!(out.departed, 40);
    assert_eq!(out.arrived, 40, "la regle du coince doit vider l'anneau");
    assert!(h0.releves_anneau > 0, "anneau non detecte");
    assert_eq!(h0.anneau_max, 4);
    assert_eq!(h0.releves_grand_anneau, 0);
    assert!(h0.vehicules_coinces > 0);
    assert_eq!(h0.departs, 40);
    assert!(out.first_ring_s.is_some());
}

// ---------------------------------------------------------------- P1 : routage dependant du temps

/// Deux itineraires de 0 a 3 : A = 0-1-3 court a 1 voie, B = 0-2-3 long a 2 voies.
/// Aretes : 0 entree (n4 -> n0), 1 A1, 2 A2, 3 B1, 4 B2, 5 sortie (n3 -> n5).
fn two_routes() -> Network {
    let xy = vec![
        (0.0, 0.0),
        (250.0, 0.0),
        (400.0, 400.0),
        (500.0, 0.0),
        (-100.0, 0.0),
        (600.0, 0.0),
    ];
    let edges = vec![
        edge(0, 4, 0, 100.0, 2),
        edge(1, 0, 1, 250.0, 1),
        edge(2, 1, 3, 250.0, 1),
        edge(3, 0, 2, 400.0, 2),
        edge(4, 2, 3, 400.0, 2),
        edge(5, 3, 5, 100.0, 2),
    ];
    Network::new((0..6).collect(), xy, vec![false; 6], edges).unwrap()
}

#[test]
fn p1_plus_court_chemin_dependant_du_temps() {
    let net = two_routes();
    let mut c0 = vec![10.0; 6];
    c0[1] = 20.0;
    c0[2] = 20.0;
    c0[3] = 30.0;
    c0[4] = 30.0;
    // Pas 0 : A libre ; pas 1 : A tres charge.
    let mut c1 = c0.clone();
    c1[1] = 500.0;
    let costs = TdCosts {
        bin_s: 900.0,
        first_bin: 0,
        cost: vec![c0, c1],
    };
    let mut scr = TdScratch::new(net.node_ids.len());
    assert_eq!(
        td_route(&net, 0, 5, 0.0, &costs, &mut scr),
        Some(vec![0, 1, 2, 5])
    );
    assert_eq!(
        td_route(&net, 0, 5, 1000.0, &costs, &mut scr),
        Some(vec![0, 3, 4, 5])
    );
    // Entree dans A juste avant la fin du pas 0 : cout du pas d'entree (A).
    assert_eq!(
        td_route(&net, 0, 5, 880.0, &costs, &mut scr),
        Some(vec![0, 1, 2, 5])
    );
    // Apres le dernier pas : dernier pas.
    assert_eq!(
        td_route(&net, 0, 5, 9000.0, &costs, &mut scr),
        Some(vec![0, 3, 4, 5])
    );
    assert_eq!(td_route(&net, 5, 0, 0.0, &costs, &mut scr), None);
    assert_eq!(td_route(&net, 2, 2, 0.0, &costs, &mut scr), Some(vec![2]));
}

// ---------------------------------------------------------------- P1 : reaffectation

fn demand(n: usize) -> Vec<Trip> {
    // Debit regulier sur 1 h (3 600 / n s).
    (0..n)
        .map(|k| Trip {
            origin: 0,
            dest: 5,
            depart_s: k as f64 * 3600.0 / n as f64,
        })
        .collect()
}

fn ac(max_iterations: u32) -> AssignConfig {
    let mut a = AssignConfig::from_params(&params(), 1.0).unwrap();
    a.max_iterations = max_iterations;
    a
}

const HOUR: SimConfig = SimConfig {
    start_s: 0.0,
    end_s: 3600.0,
    max_drain_s: 7200.0,
    no_block_box: false,
    node_rules: twin_core::sim::NodeRules::OFF,
};

#[test]
fn p1_reaffectation_soulage_le_goulot() {
    // 2 700 veh/h > capacite de A (1 voie) : le routage V1 met tout le monde sur A (plus court
    // a vide) ; la reaffectation doit en reporter une partie sur B et reduire le temps total.
    let p = params();
    let net = two_routes();
    let signals = SignalTable::none(net.edges.len());
    let trips = demand(2700);
    let r = adaptive_assignment(&net, &p, &signals, &trips, HOUR, 3, &ac(30), true).unwrap();
    for l in &r.log {
        eprintln!("[reaff] {l:?}");
    }
    let first = r.first.as_ref().unwrap();
    let ttt = |o: &twin_core::sim::SimOutput| -> f64 {
        o.trip_arrival_s
            .iter()
            .zip(&trips)
            .map(|(a, t)| a - t.depart_s)
            .sum()
    };
    let (t0, t1) = (ttt(first), ttt(&r.last));
    eprintln!(
        "[reaff] iterations={} converge={} temps total iter0={t0:.0} s final={t1:.0} s",
        r.log.len(),
        r.converged
    );
    // Conservation et arrivee de tous les vehicules a chaque iteration.
    for l in &r.log {
        assert_eq!(l.departed, l.arrived + l.en_cours);
        assert_eq!(l.arrived, 2700);
    }
    // Iteration 0 = routage V1 : personne sur B.
    let on_b = |o: &twin_core::sim::SimOutput| -> u32 { o.stats.iter().map(|h| h[3].exits).sum() };
    assert_eq!(on_b(first), 0);
    assert!(on_b(&r.last) > 300, "report sur B : {}", on_b(&r.last));
    assert!(t1 < 0.8 * t0, "temps total {t1} vs {t0}");
    assert!(r.log[0].changed > 0);
}

#[test]
fn p1_reaffectation_deterministe() {
    let p = params();
    let net = two_routes();
    let signals = SignalTable::none(net.edges.len());
    let trips = demand(2700);
    let run = || adaptive_assignment(&net, &p, &signals, &trips, HOUR, 5, &ac(6), false).unwrap();
    let a = run();
    let b = run();
    assert_eq!(a.routes.paths, b.routes.paths);
    assert_eq!(a.routes.trip_route, b.routes.trip_route);
    assert_eq!(
        a.last
            .trip_arrival_s
            .iter()
            .map(|x| x.to_bits())
            .collect::<Vec<_>>(),
        b.last
            .trip_arrival_s
            .iter()
            .map(|x| x.to_bits())
            .collect::<Vec<_>>()
    );
    let la: Vec<_> = a
        .log
        .iter()
        .map(|l| (l.arrived, l.changed, l.flow_change.map(f64::to_bits)))
        .collect();
    let lb: Vec<_> = b
        .log
        .iter()
        .map(|l| (l.arrived, l.changed, l.flow_change.map(f64::to_bits)))
        .collect();
    assert_eq!(la, lb);
}

/// P2 (garde-fou) : la reaffectation observee donne les memes itineraires et arrivees au bit
/// pres ; une ligne d'iteration par simulation, des heures numerotees par iteration.
#[test]
fn p2_reaffectation_observee_sans_effet() {
    let p = params();
    let net = two_routes();
    let signals = SignalTable::none(net.edges.len());
    let trips = demand(2700);
    let a = adaptive_assignment(&net, &p, &signals, &trips, HOUR, 5, &ac(6), true).unwrap();
    let mut hours = Vec::new();
    let mut iters = Vec::new();
    let b = adaptive_assignment_observed(&net, &p, &signals, &trips, HOUR, 5, &ac(6), true, |ev| {
        match ev {
            AssignEvent::Hour { iteration, tick } => hours.push((iteration, tick.hour)),
            AssignEvent::Iteration(l) => iters.push(l.iteration),
        }
    })
    .unwrap();
    assert_eq!(a.routes.paths, b.routes.paths);
    assert_eq!(a.routes.trip_route, b.routes.trip_route);
    let bits = |r: &twin_core::assign::AssignResult| -> Vec<u64> {
        r.last.trip_arrival_s.iter().map(|x| x.to_bits()).collect()
    };
    assert_eq!(bits(&a), bits(&b));
    assert_eq!(iters, (0..b.log.len() as u32).collect::<Vec<_>>());
    assert!(!hours.is_empty());
    assert!(hours.iter().all(|&(k, _)| (k as usize) < b.log.len()));
    assert!(hours.windows(2).all(|w| w[0] < w[1]));
}

#[test]
fn p1_sans_congestion_rien_ne_change() {
    // Demande faible : couts simules = couts a vide, aucun itineraire ne change, convergence
    // des la premiere reaffectation.
    let p = params();
    let net = two_routes();
    let signals = SignalTable::none(net.edges.len());
    let trips = demand(200);
    let r = adaptive_assignment(&net, &p, &signals, &trips, HOUR, 1, &ac(30), false).unwrap();
    assert!(r.converged);
    assert_eq!(r.log.len(), 2);
    assert_eq!(r.log[0].changed, 0);
    assert_eq!(r.log[1].flow_change, Some(0.0));
}

#[test]
fn p1_reaffectation_identique_a_1_et_n_fils() {
    // Grille 8 x 8 a feux reconstruits, surchargee : routage initial et reaffectation (rayon)
    // executes dans un pool de 1 fil puis de 6 fils ; sorties Parquet identiques octet a octet
    // (meme SHA), memes itineraires, meme journal d'iterations.
    use twin_core::demand::synthetic_trips;
    use twin_core::output::parquet_bytes;
    let p = params();
    let net = Network::grid(8, 8, 200.0, 1, 50.0, "secondary", true).unwrap();
    let signals = SignalTable::reconstruct(&net, &p).unwrap();
    let trips = synthetic_trips(&net, 9_000, 8.0 * 3600.0, 9.0 * 3600.0, &[], 7);
    let cfg = SimConfig {
        start_s: 8.0 * 3600.0,
        end_s: 9.0 * 3600.0,
        max_drain_s: 3600.0,
        no_block_box: false,
        node_rules: twin_core::sim::NodeRules::OFF,
    };
    let consts = EdgeConsts::new(&net, &p);
    let run = |threads: usize| {
        let pool = rayon::ThreadPoolBuilder::new()
            .num_threads(threads)
            .build()
            .unwrap();
        pool.install(|| {
            let r = adaptive_assignment(&net, &p, &signals, &trips, cfg, 9, &ac(8), true).unwrap();
            let bytes =
                parquet_bytes(&net, &consts, &[r.first.clone().unwrap(), r.last.clone()]).unwrap();
            let log: Vec<_> = r
                .log
                .iter()
                .map(|l| {
                    (
                        l.arrived,
                        l.stuck_total,
                        l.reassigned,
                        l.changed,
                        l.flow_change.map(f64::to_bits),
                    )
                })
                .collect();
            (bytes, r.routes.paths, r.routes.trip_route, log)
        })
    };
    let a = run(1);
    let b = run(6);
    eprintln!(
        "[fils] iterations={} changes={:?}",
        a.3.len(),
        a.3.iter().map(|x| x.3).collect::<Vec<_>>()
    );
    assert!(
        a.3.iter().any(|x| x.3 > 0),
        "la reaffectation doit changer des itineraires"
    );
    assert_eq!(a.0, b.0, "Parquet different entre 1 et 6 fils");
    assert_eq!(a.1, b.1);
    assert_eq!(a.2, b.2);
    assert_eq!(a.3, b.3);
}
