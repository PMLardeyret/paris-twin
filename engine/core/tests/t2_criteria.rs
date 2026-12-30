//! P1-G : regle de non-blocage de carrefour (T2 = P4), criteres P1 (G1) et relative gap.
//! Petits reseaux ; les tests de verite 1-5 du moteur sont dans `truth.rs`.

use twin_core::assign::{adaptive_assignment, AssignConfig};
use twin_core::criteria::p1_criteria;
use twin_core::demand::{synthetic_trips, Trip};
use twin_core::network::{Edge, EdgeConsts, Network};
use twin_core::output::parquet_bytes;
use twin_core::params::Params;
use twin_core::routing::{routing_costs, shortest_routes, Routes};
use twin_core::signals::SignalTable;
use twin_core::sim::{par_replications, Scenario, Sim, SimConfig, SimOutput};

fn params() -> Params {
    Params::from_json_str(include_str!("data/params_v1.json")).unwrap()
}

fn edge(id: i32, from: usize, to: usize, len: f64, speed_mps: f64) -> Edge {
    Edge {
        id,
        from,
        to,
        length_m: len,
        lanes: 1,
        free_speed_mps: speed_mps,
        highway: "test".into(),
        capacity_factor: 1.0,
    }
}

fn cfg(start_s: f64, end_s: f64, drain_s: f64, no_block_box: bool) -> SimConfig {
    SimConfig {
        start_s,
        end_s,
        max_drain_s: drain_s,
        no_block_box,
        node_rules: twin_core::sim::NodeRules::OFF,
    }
}

/// Chaine e0 -> e1 -> e2, stockage 1 chacune ; e1 tres lente (750 s a vide). Le vehicule A part
/// sur e1, le vehicule B sur e0 et doit traverser e1 occupee par A.
fn chain() -> (Network, Vec<Trip>, Routes) {
    let edges = vec![
        edge(0, 0, 1, 7.5, 10.0),
        edge(1, 1, 2, 7.5, 0.01),
        edge(2, 2, 3, 7.5, 10.0),
    ];
    let xy = (0..4).map(|i| (i as f64 * 10.0, 0.0)).collect();
    let net = Network::new((0..4).collect(), xy, vec![false; 4], edges).unwrap();
    let trips = vec![
        Trip {
            origin: 1,
            dest: 2,
            depart_s: 0.0,
        },
        Trip {
            origin: 0,
            dest: 2,
            depart_s: 0.0,
        },
    ];
    let routes = Routes {
        paths: vec![vec![1, 2], vec![0, 1, 2]],
        trip_route: vec![Some(0), Some(1)],
    };
    (net, trips, routes)
}

/// Simule pas a pas : conservation a chaque pas, depassement maximal du stockage.
fn run_checked(sc: Scenario<'_>, c: SimConfig, seed: u64, every: u64) -> (SimOutput, usize) {
    let mut sim = Sim::new(sc, c, seed).unwrap();
    let mut over = 0;
    let mut k = 0u64;
    let drain_end = c.end_s + c.max_drain_s;
    while sim.time() < c.end_s - 1e-9
        || (sim.departed() > sim.arrived() && sim.time() < drain_end - 1e-9)
    {
        sim.step();
        assert_eq!(
            sim.departed(),
            sim.arrived() + sim.count_waiting() + sim.count_on_edges(),
            "conservation au pas {k}"
        );
        if k.is_multiple_of(every) {
            over = over.max(sim.check_invariants().unwrap());
        }
        k += 1;
    }
    (sim.finish(), over)
}

#[test]
fn t2_aucun_engagement_sur_une_arete_pleine() {
    let p = params();
    let (net, trips, routes) = chain();
    let sig = SignalTable::none(3);
    let sc = Scenario {
        net: &net,
        params: &p,
        signals: &sig,
        trips: &trips,
        routes: &routes,
    };
    // Reference : B force le passage dans e1 pleine apres stuck_time (surnombre S+1).
    let (o, over) = run_checked(sc, cfg(0.0, 10.0, 3600.0, false), 1, 1);
    assert_eq!(o.arrived, 2);
    assert_eq!(o.stuck_total, 1);
    assert_eq!(over, 1, "le passage force met e1 a S+1");
    assert!(o.trip_arrival_s[1] < 760.0 + 750.0);
    // T2 : B attend que A libere e1 ; jamais de surnombre, aucun passage force.
    let (o, over) = run_checked(sc, cfg(0.0, 10.0, 3600.0, true), 1, 1);
    assert_eq!(o.arrived, 2);
    assert_eq!(o.stuck_total, 0);
    assert_eq!(o.stuck_vehicles, 0);
    assert_eq!(over, 0);
    assert!(o.trip_arrival_s[0] >= 750.0);
    assert!(
        o.trip_arrival_s[1] >= o.trip_arrival_s[0] + 750.0,
        "B entre dans e1 apres la sortie de A"
    );
}

/// Goulot : deux amenees e0 (0 -> 2) et e1 (1 -> 2) de 100 m convergent sur e2 (2 -> 3) de
/// 11 m (stockage 2) tres lente (550 s a vide), puis e3 (3 -> 4). Les tetes des amenees
/// attendent plus de stuck_time une e2 pleine : en reference, passage force (S+1) ; sous T2,
/// refus (compteur `t2_refus`). `shift` decale les departs (une replication par graine).
fn bottleneck(shift: f64) -> (Network, Vec<Trip>, Routes) {
    let edges = vec![
        edge(0, 0, 2, 100.0, 10.0),
        edge(1, 1, 2, 100.0, 10.0),
        edge(2, 2, 3, 11.0, 0.02),
        edge(3, 3, 4, 100.0, 10.0),
    ];
    let xy = vec![
        (0.0, 0.0),
        (0.0, 50.0),
        (100.0, 25.0),
        (111.0, 25.0),
        (211.0, 25.0),
    ];
    let net = Network::new((0..5).collect(), xy, vec![false; 5], edges).unwrap();
    let mut trips = Vec::new();
    let mut trip_route = Vec::new();
    for k in 0..6 {
        for o in 0..2 {
            trips.push(Trip {
                origin: o,
                dest: 4,
                depart_s: 10.0 * f64::from(k) + shift * f64::from(o as u32 + 1),
            });
            trip_route.push(Some(o as u32));
        }
    }
    let routes = Routes {
        paths: vec![vec![0, 2, 3], vec![1, 2, 3]],
        trip_route,
    };
    (net, trips, routes)
}

#[test]
fn t2_change_le_resultat_sur_un_goulot_et_le_refus_est_compte() {
    let p = params();
    let (net, trips, routes) = bottleneck(0.0);
    let sig = SignalTable::none(4);
    let sc = Scenario {
        net: &net,
        params: &p,
        signals: &sig,
        trips: &trips,
        routes: &routes,
    };
    let c = |nbb| cfg(0.0, 3600.0, 4.0 * 3600.0, nbb);
    // Reference : passages forces vers e2 pleine, stockage depasse, aucun refus.
    let (r, over_r) = run_checked(sc, c(false), 1, 1);
    // T2 : refus comptes, stockage jamais depasse, aucun passage force.
    let (t, over_t) = run_checked(sc, c(true), 1, 1);
    eprintln!(
        "[t2 goulot] ref : coinces={} refus={} surnombre={over_r} fin={:.0} ; T2 : coinces={} refus={} surnombre={over_t} fin={:.0}",
        r.stuck_total, r.t2_refus, r.end_time_s, t.stuck_total, t.t2_refus, t.end_time_s
    );
    for o in [&r, &t] {
        assert_eq!(o.departed, 12);
        assert_eq!(o.arrived, 12, "tous arrives (pas de blocage)");
    }
    assert_eq!(r.t2_refus, 0, "reference : aucun refus T2");
    assert!(r.stuck_total > 0, "reference : passage force attendu");
    assert!(over_r >= 1, "reference : e2 a S+1 apres passage force");
    assert!(t.t2_refus > 0, "T2 : le chemin de refus doit etre emprunte");
    assert_eq!(t.stuck_total, 0, "T2 : aucun passage force ni rotation");
    assert_eq!(t.stuck_vehicles, 0);
    assert_eq!(over_t, 0, "T2 : stockage jamais depasse");
    let last = |o: &SimOutput| o.trip_arrival_s.iter().copied().fold(0.0, f64::max);
    assert!(
        last(&t) > last(&r),
        "T2 doit retarder la derniere arrivee ({} contre {})",
        last(&t),
        last(&r)
    );
    let crit = p1_criteria(&net, &t);
    assert!(crit.coinces_sans_objet && crit.part_coinces_cumules.is_none());
    assert_eq!(crit.t2_refus, t.t2_refus);
    assert_eq!(crit.part_en_cours_fin, Some(0.0));
    assert!(p1_criteria(&net, &r)
        .part_coinces_cumules
        .is_some_and(|x| x > 0.0));
}

#[test]
fn t2_goulot_deterministe_a_1_et_n_fils() {
    let p = params();
    let sig = SignalTable::none(4);
    let seeds: Vec<u64> = (1..=8).collect();
    let run = |threads: usize| {
        let pool = rayon::ThreadPoolBuilder::new()
            .num_threads(threads)
            .build()
            .unwrap();
        pool.install(|| {
            par_replications(&seeds, |s| {
                let (net, trips, routes) = bottleneck(s as f64);
                let sc = Scenario {
                    net: &net,
                    params: &p,
                    signals: &sig,
                    trips: &trips,
                    routes: &routes,
                };
                let (o, over) = run_checked(sc, cfg(0.0, 3600.0, 4.0 * 3600.0, true), s, 1);
                let consts = EdgeConsts::new(&net, &p);
                let bytes = parquet_bytes(&net, &consts, std::slice::from_ref(&o))?;
                let arr: Vec<u64> = o.trip_arrival_s.iter().map(|x| x.to_bits()).collect();
                Ok((bytes, arr, o.t2_refus, o.stuck_total, over))
            })
            .unwrap()
        })
    };
    let a = run(1);
    let b = run(1);
    let n = run(6);
    assert!(
        a.iter().all(|x| x.2 > 0),
        "T2 non sollicite sur une replication"
    );
    assert!(a.iter().all(|x| x.3 == 0 && x.4 == 0));
    assert_eq!(a, b, "meme graine, sorties differentes");
    assert_eq!(a, n, "sorties differentes a 1 et 6 fils");
}

/// Grille 8 x 8 a feux reconstruits, 1 voie, tres chargee (comme le test 1/N fils de P1).
/// TEMOIN seulement : a cette charge, aucune tete n'attend stuck_time une arete pleine, T2 n'est
/// pas sollicite (`t2_refus == 0`, asserte) ; le chemin T2 est teste sur `bottleneck`.
fn grid_case() -> (Params, Network, SignalTable, Vec<Trip>) {
    let p = params();
    let net = Network::grid(8, 8, 200.0, 1, 50.0, "secondary", true).unwrap();
    let signals = SignalTable::reconstruct(&net, &p).unwrap();
    let trips = synthetic_trips(&net, 9_000, 8.0 * 3600.0, 9.0 * 3600.0, &[], 7);
    (p, net, signals, trips)
}

#[test]
fn grille_temoin_t2_non_sollicite_conservation_sans_blocage() {
    let (p, net, signals, trips) = grid_case();
    let consts = EdgeConsts::new(&net, &p);
    let routes = shortest_routes(&net, &trips, &routing_costs(&net, &consts, &signals));
    let sc = Scenario {
        net: &net,
        params: &p,
        signals: &signals,
        trips: &trips,
        routes: &routes,
    };
    for no_block_box in [false, true] {
        let c = cfg(8.0 * 3600.0, 9.0 * 3600.0, 4.0 * 3600.0, no_block_box);
        let (o, over) = run_checked(sc, c, 3, 30);
        let crit = p1_criteria(&net, &o);
        eprintln!(
            "[t2 grille] no_block_box={no_block_box} injectes={} arrives={} fin={:.0} coinces={} distincts={} rotations_au_rouge={} surnombre_max={over} anneaux={} Edie pointe={:?}",
            o.departed,
            o.arrived,
            o.end_time_s,
            o.stuck_total,
            o.stuck_vehicles,
            o.rotations_au_rouge,
            crit.releves_anneau_total,
            crit.edie_pointe_kmh
        );
        assert_eq!(o.departed, 9_000);
        assert_eq!(
            o.arrived, o.departed,
            "blocage generalise (T2={no_block_box})"
        );
        assert_eq!(o.t2_refus, 0, "temoin : T2 non sollicite sur cette grille");
        if no_block_box {
            assert_eq!(over, 0, "T2 : stockage jamais depasse");
        }
    }
}

#[test]
fn grille_temoin_assign_flag_t2_deterministe_a_1_et_n_fils() {
    let (p, net, signals, trips) = grid_case();
    let consts = EdgeConsts::new(&net, &p);
    let c = cfg(8.0 * 3600.0, 9.0 * 3600.0, 3600.0, true);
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
                        l.arrived,
                        l.stuck_total,
                        l.changed,
                        l.relative_gap.to_bits(),
                        l.relative_gap_guided.to_bits(),
                        l.gap_non_fifo,
                        l.part_coinces_cumules.map(f64::to_bits),
                        l.edie_pointe_kmh.map(f64::to_bits),
                    )
                })
                .collect();
            (bytes, r.routes.trip_route, log)
        })
    };
    let a = run(1);
    let b = run(1);
    let c6 = run(6);
    assert!(a.2.iter().any(|x| x.2 > 0), "aucun itineraire change");
    assert_eq!(a, b, "meme graine, sorties differentes");
    assert_eq!(a, c6, "sorties differentes a 1 et 6 fils");
}

#[test]
fn criteres_anneau_coinces_cumules_et_edie() {
    // Anneau de 4 aretes (stockage 1), 40 trajets de i vers i+2 : anneau ferme et regle du
    // coince ; puis une ligne fluide pour la vitesse d'Edie.
    let p = params();
    let xy = vec![(0.0, 0.0), (8.0, 0.0), (8.0, 8.0), (0.0, 8.0)];
    let edges = (0..4)
        .map(|i| edge(i as i32, i, (i + 1) % 4, 8.0, 50.0 / 3.6))
        .collect();
    let net = Network::new((0..4).collect(), xy, vec![false; 4], edges).unwrap();
    let sig = SignalTable::none(4);
    let trips: Vec<Trip> = (0..40)
        .map(|k| Trip {
            origin: k % 4,
            dest: (k + 2) % 4,
            depart_s: 8.0 * 3600.0,
        })
        .collect();
    let consts = EdgeConsts::new(&net, &p);
    let routes = shortest_routes(&net, &trips, &routing_costs(&net, &consts, &sig));
    let sc = Scenario {
        net: &net,
        params: &p,
        signals: &sig,
        trips: &trips,
        routes: &routes,
    };
    let o = Sim::new(
        sc,
        cfg(8.0 * 3600.0, 8.0 * 3600.0 + 600.0, 7200.0, false),
        1,
    )
    .unwrap()
    .run();
    let c = p1_criteria(&net, &o);
    assert_eq!(o.arrived, 40);
    assert!(c.releves_anneau_total > 0 && c.heures_avec_anneau >= 1);
    assert_eq!(c.injectes_cumules, 40);
    assert!(c.coinces_cumules > 0 && c.coinces_cumules <= 40);
    assert_eq!(c.coinces_cumules, o.stuck_vehicles);
    let last = c.heures.last().unwrap();
    assert_eq!(last.coinces_cumules, c.coinces_cumules);
    assert_eq!(last.injectes_cumules, 40);
    assert_eq!(
        c.part_coinces_cumules,
        Some(c.coinces_cumules as f64 / 40.0)
    );
    // Cumul croissant d'heure en heure.
    for w in c.heures.windows(2) {
        assert!(w[1].coinces_cumules >= w[0].coinces_cumules);
    }

    // Ligne fluide : 2 aretes de 1 000 m a 10 m/s, un vehicule a 8 h ; vitesse d'Edie ~ 36 km/h.
    let net = Network::new(
        (0..3).collect(),
        vec![(0.0, 0.0), (1000.0, 0.0), (2000.0, 0.0)],
        vec![false; 3],
        vec![edge(0, 0, 1, 1000.0, 10.0), edge(1, 1, 2, 1000.0, 10.0)],
    )
    .unwrap();
    let sig = SignalTable::none(2);
    let trips = vec![Trip {
        origin: 0,
        dest: 1,
        depart_s: 8.0 * 3600.0,
    }];
    let routes = shortest_routes(&net, &trips, &[100.0, 100.0]);
    let sc = Scenario {
        net: &net,
        params: &p,
        signals: &sig,
        trips: &trips,
        routes: &routes,
    };
    let o = Sim::new(sc, cfg(8.0 * 3600.0, 9.0 * 3600.0, 0.0, false), 1)
        .unwrap()
        .run();
    let c = p1_criteria(&net, &o);
    assert_eq!(c.heures_pointe, vec![8]);
    assert_eq!(c.releves_anneau_total, 0);
    assert_eq!(c.part_coinces_cumules, Some(0.0));
    let v = c.edie_pointe_kmh.unwrap();
    assert!((v - 36.0).abs() < 1.0, "Edie {v}");
}

#[test]
fn relative_gap_positif_sous_congestion_et_nul_sans() {
    // Deux itineraires (A court a 1 voie, B long a 2 voies) ; 2 700 veh/h saturent A.
    let p = params();
    let e = |id, from, to, len, lanes| Edge {
        lanes,
        ..edge(id, from, to, len, 50.0 / 3.6)
    };
    let xy = vec![
        (0.0, 0.0),
        (250.0, 0.0),
        (400.0, 400.0),
        (500.0, 0.0),
        (-100.0, 0.0),
        (600.0, 0.0),
    ];
    let net = Network::new(
        (0..6).collect(),
        xy,
        vec![false; 6],
        vec![
            e(0, 4, 0, 100.0, 2),
            e(1, 0, 1, 250.0, 1),
            e(2, 1, 3, 250.0, 1),
            e(3, 0, 2, 400.0, 2),
            e(4, 2, 3, 400.0, 2),
            e(5, 3, 5, 100.0, 2),
        ],
    )
    .unwrap();
    let sig = SignalTable::none(6);
    let demand = |n: usize| -> Vec<Trip> {
        (0..n)
            .map(|k| Trip {
                origin: 0,
                dest: 5,
                depart_s: k as f64 * 3600.0 / n as f64,
            })
            .collect()
    };
    let c = cfg(0.0, 3600.0, 7200.0, false);
    let mut ac = AssignConfig::from_params(&p, 1.0).unwrap();
    ac.max_iterations = 6;
    let r = adaptive_assignment(&net, &p, &sig, &demand(2700), c, 3, &ac, false).unwrap();
    for l in &r.log {
        eprintln!(
            "[gap] it={} gap={:.4} guides={:.4} non_fifo={}",
            l.iteration, l.relative_gap, l.relative_gap_guided, l.gap_non_fifo
        );
        assert!(l.relative_gap.is_finite() && l.relative_gap >= 0.0);
        // p_guided = 1 : tous les trajets sont guides.
        assert_eq!(l.relative_gap.to_bits(), l.relative_gap_guided.to_bits());
    }
    assert!(r.log[0].relative_gap > 0.05, "goulot sature : gap > 5 %");
    assert!(
        r.log.last().unwrap().relative_gap < r.log[0].relative_gap,
        "le gap doit baisser avec la reaffectation"
    );
    let r = adaptive_assignment(&net, &p, &sig, &demand(200), c, 3, &ac, false).unwrap();
    assert!(r.log.iter().all(|l| l.relative_gap == 0.0));
}
