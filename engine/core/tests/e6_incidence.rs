//! E6 (protocole v3, S10_protocole_go_v3_v2 § 9) : incidence a priori de `--border-only`.
//! Corridor : incidence = reserve sur chaque arete du parcours ; somme par entree = reserve ;
//! somme par classe = effectifs de la demande ; aucune simulation (l'incidence ne prend ni
//! `Sim` ni flux observes) ; invariance au nombre de fils avec l'affectation statique.

use arrow::array::{ArrayRef, Float64Array, Int32Array, StringArray};
use arrow::datatypes::{DataType, Field, Schema};
use arrow::record_batch::RecordBatch;
use std::collections::{BTreeMap, HashMap};
use std::sync::Arc;
use twin_core::border::{
    incidence, incidence_batch, prepare, BorderFlows, IncidenceRow, Roles, LOOKBACK_S,
};
use twin_core::demand::{read_trip_classes, read_trips, synthetic_trips, Trip};
use twin_core::network::{Edge, EdgeConsts, Network};
use twin_core::output::write_parquet;
use twin_core::params::Params;
use twin_core::routing::{routing_costs, shortest_routes, Routes};
use twin_core::signals::SignalTable;
use twin_core::static_eq::{bpr_capacity_vph, static_equilibrium, StaticConfig};

fn params() -> Params {
    Params::from_json_str(include_str!("data/params_v1.json")).unwrap()
}

const T0: f64 = 8.0 * 3600.0;
const T1: f64 = 10.0 * 3600.0;

/// Corridor 0 -> 1 -> ... -> 6 ; gardees e1..e4 : e1 entree, e4 sortie, e2 et e3 interieures.
fn corridor() -> Network {
    let edges = (0..6)
        .map(|i| Edge {
            id: 100 + i as i32,
            from: i,
            to: i + 1,
            length_m: 200.0,
            lanes: 1,
            free_speed_mps: 10.0,
            highway: "test".into(),
            capacity_factor: 1.0,
        })
        .collect();
    let xy = (0..7).map(|i| (i as f64 * 200.0, 0.0)).collect();
    Network::new((0..7).collect(), xy, vec![false; 7], edges).unwrap()
}

/// Trajets : venant de l'exterieur (e0 -> e5), nes a l'entree (e1 -> e5) et a l'interieur
/// (e2 -> e5) ; classes 0..3 en rotation ; departs dans [T0 - LOOKBACK_S, T1).
fn corridor_demand(net: &Network) -> (Vec<Trip>, Vec<u16>, Routes) {
    let mut trips = Vec::new();
    let mut classes = Vec::new();
    let mut trip_route = Vec::new();
    let paths: Vec<Vec<u32>> = vec![
        vec![0, 1, 2, 3, 4, 5],
        vec![1, 2, 3, 4, 5],
        vec![2, 3, 4, 5],
    ];
    let mut i = 0u32;
    let mut t = T0 - LOOKBACK_S;
    while t < T1 {
        let p = (i % 7 % 3) as usize;
        trips.push(Trip {
            origin: paths[p][0] as usize,
            dest: 5,
            depart_s: t,
        });
        classes.push((i % 4) as u16);
        trip_route.push(Some(p as u32));
        i += 1;
        t += 7.0 + f64::from(i % 5);
    }
    assert!(net.edges.len() == 6);
    (trips, classes, Routes { paths, trip_route })
}

#[test]
fn e6_corridor_incidence_reserve_et_classes() {
    let net = corridor();
    let keep = vec![false, true, true, true, true, false];
    let roles = Roles::topological(&net, &keep).unwrap();
    assert_eq!(roles.label(1), "entree");
    assert_eq!(roles.label(4), "sortie");
    let (_, emap, _) = net.subnetwork(&keep).unwrap();
    let (trips, classes, routes) = corridor_demand(&net);
    let cost = vec![20.0; 6];
    let inc = incidence(
        &net, &trips, &classes, &routes, &cost, &roles, &emap, T0, T1,
    )
    .unwrap();
    // Reserve et departs a l'origine de l'entree, par l'etape 1 de `prepare` (a priori, puis
    // entree observee : l'incidence ne depend pas des flux observes).
    let cap = vec![1e6; 6];
    for obs in [
        HashMap::new(),
        HashMap::from([((1usize, 8i64), 3.0), ((1, 9), 900.0)]),
    ] {
        let f = BorderFlows::new(obs, None).unwrap();
        let pr = prepare(
            &net, &trips, &routes, &cost, &roles, &emap, 4, &f, &cap, T0, T1, 1,
        )
        .unwrap();
        assert_eq!(pr.rows.len(), 2);
        for row in &pr.rows {
            // Somme par entree (sur l'arete d'entree) = reserve.
            let s: u64 = inc
                .iter()
                .filter(|r| r.source == Some(101) && r.edge_id == 101 && r.h_entree == row.hour)
                .map(|r| r.n)
                .sum();
            assert_eq!(s, row.reserve, "heure {} : somme par entree", row.hour);
            assert!(row.reserve > 0);
            // Incidence = reserve sur chaque arete du parcours (toutes heures de passage).
            for e in [101, 102, 103, 104] {
                let s: u64 = inc
                    .iter()
                    .filter(|r| r.source == Some(101) && r.edge_id == e && r.h_entree == row.hour)
                    .map(|r| r.n)
                    .sum();
                assert_eq!(s, row.reserve, "heure {} arete {e}", row.hour);
            }
            // Internes nes a l'entree = departs a l'origine e1.
            let s: u64 = inc
                .iter()
                .filter(|r| r.source.is_none() && r.edge_id == 101 && r.h_entree == row.hour)
                .map(|r| r.n)
                .sum();
            assert_eq!(s, row.origine, "heure {} : origine", row.hour);
        }
    }
    // Somme par classe = effectifs de la demande : troncons comptes une fois sur la sortie e4,
    // contre le decompte direct des trajets dont le troncon est retenu (depart ou entree a vide
    // dans la fenetre).
    let mut expect: BTreeMap<u16, u64> = BTreeMap::new();
    for ((t, r), &c) in trips.iter().zip(&routes.trip_route).zip(&classes) {
        let entry = match r.unwrap() {
            0 => t.depart_s + cost[0],
            _ => t.depart_s,
        };
        if (T0..T1).contains(&entry) {
            *expect.entry(c).or_default() += 1;
        }
    }
    let mut got: BTreeMap<u16, u64> = BTreeMap::new();
    for r in inc.iter().filter(|r| r.edge_id == 104) {
        *got.entry(r.classe).or_default() += r.n;
    }
    assert_eq!(got, expect);
    assert_eq!(expect.len(), 4);
    // Aucune arete hors secteur ; heures de passage >= heure d'entree ; passage a vide exact :
    // entree a 9 h 59 min 50 s, e2 a +20 s -> 10 h.
    assert!(inc.iter().all(|r| (101..=104).contains(&r.edge_id)));
    assert!(inc.iter().all(|r| r.h_passage >= r.h_entree && r.n > 0));
    let late = [Trip {
        origin: 1,
        dest: 5,
        depart_s: T1 - 10.0,
    }];
    let lr = Routes {
        paths: vec![vec![1, 2, 3, 4, 5]],
        trip_route: vec![Some(0)],
    };
    let one = incidence(&net, &late, &[2], &lr, &cost, &roles, &emap, T0, T1).unwrap();
    let h: Vec<(i32, i64, i64)> = one
        .iter()
        .map(|r| (r.edge_id, r.h_entree, r.h_passage))
        .collect();
    assert_eq!(
        h,
        vec![(101, 9, 9), (102, 9, 10), (103, 9, 10), (104, 9, 10)]
    );
    // Une classe par trajet exigee.
    assert!(incidence(
        &net,
        &trips,
        &classes[1..],
        &routes,
        &cost,
        &roles,
        &emap,
        T0,
        T1
    )
    .is_err());
}

#[test]
fn e6_table_arrow() {
    let rows = vec![
        IncidenceRow {
            source: None,
            classe: 1,
            h_entree: 8,
            edge_id: 7,
            h_passage: 8,
            n: 3,
        },
        IncidenceRow {
            source: Some(42),
            classe: 0,
            h_entree: 9,
            edge_id: 7,
            h_passage: 10,
            n: 1,
        },
    ];
    let names = vec!["bus".to_string(), "car".to_string()];
    let b = incidence_batch(&[(5, rows.clone())], &names).unwrap();
    assert_eq!(b.num_rows(), 2);
    let src = b
        .column_by_name("source")
        .unwrap()
        .as_any()
        .downcast_ref::<StringArray>()
        .unwrap();
    let cls = b
        .column_by_name("classe")
        .unwrap()
        .as_any()
        .downcast_ref::<StringArray>()
        .unwrap();
    assert_eq!((src.value(0), src.value(1)), ("interne", "42"));
    assert_eq!((cls.value(0), cls.value(1)), ("car", "bus"));
    assert!(incidence_batch(&[(5, rows)], &names[..1]).is_err());
}

/// La classe lue suit l'ordre de `read_trips` (tri stable par depart, egalites comprises).
#[test]
fn e6_classes_dans_l_ordre_des_trajets() {
    let net = corridor();
    let depart = [30.0, 10.0, 20.0, 10.0, 30.0, 10.0];
    let origin: Vec<i32> = (0..6).map(|i| 100 + i).collect();
    let classe: Vec<String> = (0..6).map(|i| format!("c{i}")).collect();
    let schema = Arc::new(Schema::new(vec![
        Field::new("origin_edge", DataType::Int32, false),
        Field::new("destination_edge", DataType::Int32, false),
        Field::new("depart_s", DataType::Float64, false),
        Field::new("classe", DataType::Utf8, false),
    ]));
    let cols: Vec<ArrayRef> = vec![
        Arc::new(Int32Array::from(origin.clone())),
        Arc::new(Int32Array::from(vec![105; 6])),
        Arc::new(Float64Array::from(depart.to_vec())),
        Arc::new(StringArray::from(classe)),
    ];
    let dir = std::env::temp_dir().join(format!("pt_e6_{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    let p = dir.join("trips.parquet");
    let b = RecordBatch::try_new(schema.clone(), cols.clone()).unwrap();
    write_parquet(std::fs::File::create(&p).unwrap(), &b).unwrap();
    let trips = read_trips(&p, &net).unwrap();
    let (names, cls) = read_trip_classes(&p).unwrap().unwrap();
    assert_eq!(cls.len(), trips.len());
    for (t, c) in trips.iter().zip(&cls) {
        // Ligne d'origine = indice de l'arete d'origine ; sa classe est "c<ligne>".
        assert_eq!(names[usize::from(*c)], format!("c{}", t.origin));
    }
    let order: Vec<usize> = trips.iter().map(|t| t.origin).collect();
    assert_eq!(order, vec![1, 3, 5, 2, 0, 4]);
    // Sans colonne `classe` : None.
    let s2 = Arc::new(Schema::new(schema.fields()[..3].to_vec()));
    let b2 = RecordBatch::try_new(s2, cols[..3].to_vec()).unwrap();
    let p2 = dir.join("sans_classe.parquet");
    write_parquet(std::fs::File::create(&p2).unwrap(), &b2).unwrap();
    assert!(read_trip_classes(&p2).unwrap().is_none());
    std::fs::remove_dir_all(&dir).unwrap();
}

/// V3d (S10-B8) : option active, 1 fil contre 20 fils. Chaine complete de `--border-only` :
/// affectation statique (parallele) -> itineraires discrets par graine -> incidence -> Parquet.
#[test]
fn e6_invariance_au_nombre_de_fils() {
    let p = params();
    let net = Network::grid(7, 7, 200.0, 1, 50.0, "secondary", true).unwrap();
    let signals = SignalTable::reconstruct(&net, &p).unwrap();
    let consts = EdgeConsts::new(&net, &p);
    let cost = routing_costs(&net, &consts, &signals);
    let (cap, _) = bpr_capacity_vph(&net, &consts, &signals);
    let inside = |(x, y): (f64, f64)| (400.0..=800.0).contains(&x) && (400.0..=800.0).contains(&y);
    let keep: Vec<bool> = net
        .edges
        .iter()
        .map(|e| inside(net.node_xy[e.from]) || inside(net.node_xy[e.to]))
        .collect();
    let roles = Roles::topological(&net, &keep).unwrap();
    let (_, emap, _) = net.subnetwork(&keep).unwrap();
    let trips = synthetic_trips(&net, 4000, T0 - LOOKBACK_S, T1, &[], 5);
    let classes: Vec<u16> = (0..trips.len()).map(|i| (i % 3) as u16).collect();
    let names = vec!["a".to_string(), "b".to_string(), "c".to_string()];
    let cfg = StaticConfig {
        bpr_alpha: 0.15,
        bpr_beta: 4.0,
        rel_gap: 1e-4,
        max_iterations: 50,
    };
    let chain = || -> Vec<u8> {
        let eq = static_equilibrium(&net, &cost, &cap, &trips, &cfg).unwrap();
        let per_seed: Vec<(u64, Vec<IncidenceRow>)> = [1u64, 2]
            .iter()
            .map(|&s| {
                let (routes, _) = eq.routes(&trips, s).unwrap();
                let inc = incidence(
                    &net, &trips, &classes, &routes, &cost, &roles, &emap, T0, T1,
                )
                .unwrap();
                (s, inc)
            })
            .collect();
        let b = incidence_batch(&per_seed, &names).unwrap();
        let mut buf = Vec::new();
        write_parquet(&mut buf, &b).unwrap();
        buf
    };
    let run = |n: usize| {
        rayon::ThreadPoolBuilder::new()
            .num_threads(n)
            .build()
            .unwrap()
            .install(chain)
    };
    let a = run(1);
    let b = run(20);
    assert!(a.len() > 1000);
    assert_eq!(a, b, "incidence differente a 1 et 20 fils");
    // Sans affectation statique : plus court chemin a vide, meme resultat par construction.
    let r0 = shortest_routes(&net, &trips, &cost);
    assert!(
        !incidence(&net, &trips, &classes, &r0, &cost, &roles, &emap, T0, T1)
            .unwrap()
            .is_empty()
    );
}
