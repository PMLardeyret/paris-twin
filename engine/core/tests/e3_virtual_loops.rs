//! E3 (protocole v3, S10_protocole_go_v3_v2 § 3.4 et § 9 ; modele de file de S8_declaration_v2) :
//! boucles virtuelles `--virtual-loops`. Tests de verite : file imposee -> Q connu ; ecoulement
//! libre -> Q = 0 ; arete aval pleine -> la file se prolonge en amont ; arete aval NON pleine ->
//! la file amont n'est pas comptee (piege B1 de GO_v2_validation_v1) ; empreinte de
//! `edges_hourly` identique avec et sans l'option ; conservation ; invariance 1 / 20 fils avec
//! l'option ; lecture du fichier.

use arrow::array::{ArrayRef, Float64Array, Int64Array, StringArray};
use arrow::datatypes::{DataType, Field, Schema};
use arrow::record_batch::RecordBatch;
use rayon::prelude::*;
use std::collections::HashMap;
use std::path::PathBuf;
use std::sync::Arc;
use twin_core::border::{prepare, BorderFlows, Roles, LOOKBACK_S};
use twin_core::demand::{synthetic_trips, Trip};
use twin_core::loops::{loops_batches, read_loops, resolve, LoopSpec};
use twin_core::network::{Edge, EdgeConsts, Network};
use twin_core::output::{parquet_bytes, write_parquet};
use twin_core::params::Params;
use twin_core::routing::{free_flow_costs, routing_costs, shortest_routes};
use twin_core::signals::SignalTable;
use twin_core::sim::{Scenario, Sim, SimConfig, SimOutput};

fn params() -> Params {
    Params::from_json_str(include_str!("data/params_v1.json")).unwrap()
}

/// Ligne e0 (0 -> 1) -> e1 (1 -> 2) -> e2 (2 -> 3), 50 km/h, sans feu ; (longueur, voies, phi).
fn line(spec: [(f64, u32, f64); 3]) -> Network {
    let edges = spec
        .iter()
        .enumerate()
        .map(|(i, &(length_m, lanes, phi))| Edge {
            id: 10 + i as i32,
            from: i,
            to: i + 1,
            length_m,
            lanes,
            free_speed_mps: 50.0 / 3.6,
            highway: "test".into(),
            capacity_factor: phi,
        })
        .collect();
    let xy = (0..4).map(|i| (i as f64 * 100.0, 0.0)).collect();
    Network::new((0..4).collect(), xy, vec![false; 4], edges).unwrap()
}

/// Colonne des sorties de boucle : (d_m, heure) -> (q_file, arriere_moy_m, arriere_max_m, rang,
/// d_eff_m, d_ramene).
type LoopRows = HashMap<(u64, i32), (f64, f64, f64, i32, f64, bool)>;

fn loop_rows(net: &Network, o: &SimOutput) -> LoopRows {
    let (a, _) = loops_batches(net, std::slice::from_ref(o)).unwrap();
    let f = |n: &str| {
        a.column_by_name(n)
            .unwrap()
            .as_any()
            .downcast_ref::<Float64Array>()
            .unwrap()
            .clone()
    };
    let i32c = |n: &str| {
        a.column_by_name(n)
            .unwrap()
            .as_any()
            .downcast_ref::<arrow::array::Int32Array>()
            .unwrap()
            .clone()
    };
    let ram = a
        .column_by_name("d_ramene")
        .unwrap()
        .as_any()
        .downcast_ref::<arrow::array::BooleanArray>()
        .unwrap()
        .clone();
    let (d, q, tm, tx, de) = (
        f("d_m"),
        f("q_file"),
        f("arriere_moy_m"),
        f("arriere_max_m"),
        f("d_eff_m"),
    );
    let (h, r) = (i32c("hour"), i32c("rang_boucle"));
    (0..a.num_rows())
        .map(|i| {
            (
                (d.value(i).to_bits(), h.value(i)),
                (
                    q.value(i),
                    tm.value(i),
                    tx.value(i),
                    r.value(i),
                    de.value(i),
                    ram.value(i),
                ),
            )
        })
        .collect()
}

fn row(rows: &LoopRows, d: f64, h: i32) -> (f64, f64, f64, i32, f64, bool) {
    rows[&(d.to_bits(), h)]
}

/// Simule la ligne avec `n` vehicules partis a t = 0, 1, ..., n - 1 (e0 -> e2) et une boucle sur
/// la chaine [e1, e0] ; conservation verifiee a chaque pas. Renvoie la sortie et, a chaque pas,
/// (file de e0, file de e1).
fn run_line(
    net: &Network,
    n: usize,
    spacing_s: f64,
    d_m: &[f64],
    cfg: SimConfig,
    loops: bool,
) -> (SimOutput, Vec<(usize, usize)>) {
    let p = params();
    let consts = EdgeConsts::new(net, &p);
    let trips: Vec<Trip> = (0..n)
        .map(|i| Trip {
            origin: 0,
            dest: 2,
            depart_s: spacing_s * i as f64,
        })
        .collect();
    let routes = shortest_routes(net, &trips, &free_flow_costs(net, &consts));
    let signals = SignalTable::none(3);
    let sc = Scenario {
        net,
        params: &p,
        signals: &signals,
        trips: &trips,
        routes: &routes,
    };
    let mut sim = Sim::new(sc, cfg, 1).unwrap();
    if loops {
        sim = sim
            .with_virtual_loops(vec![LoopSpec {
                serie: "s".into(),
                chain: vec![1, 0],
                voies: 1.0,
                d_m: d_m.to_vec(),
            }])
            .unwrap();
    }
    let mut trace = Vec::new();
    while sim.time() < cfg.end_s + cfg.max_drain_s - 1e-9 {
        sim.step();
        assert_eq!(
            sim.departed(),
            sim.arrived() + sim.count_waiting() + sim.count_on_edges(),
            "conservation"
        );
        let st = sim.edge_states();
        trace.push((st[0].queue, st[1].queue));
    }
    (sim.finish(), trace)
}

const CFG2H: SimConfig = SimConfig {
    start_s: 0.0,
    end_s: 7200.0,
    max_drain_s: 0.0,
    no_block_box: false,
};

/// Arete e1 bloquee (phi = 1e-9 : aucun credit en 2 h) : la file est imposee.
const BLOQUEE: f64 = 1.0e-9;

#[test]
fn e3_file_imposee_q_connu() {
    // 5 vehicules a l'arret sur e1 (100 m) pendant toute la 2e heure : arriere = 5 x 7,5 / voies.
    for (lanes, tail) in [(1u32, 37.5), (2, 18.75)] {
        let net = line([(1000.0, 1, 1.0), (100.0, lanes, BLOQUEE), (100.0, 1, 1.0)]);
        let ds = [10.0, tail - 0.5, tail, tail + 0.5, 60.0];
        let (o, trace) = run_line(&net, 5, 1.0, &ds, CFG2H, true);
        assert!(trace[3600..].iter().all(|&(a, b)| (a, b) == (0, 5)));
        let rows = loop_rows(&net, &o);
        for &d in &ds {
            let (q, tm, tx, rang, de, ram) = row(&rows, d, 1);
            let expect = if d <= tail { 1.0 } else { 0.0 };
            eprintln!("[E3 file imposee] voies={lanes} d={d} : Q={q} (attendu {expect}), arriere {tm}/{tx} m");
            assert_eq!(q, expect, "voies={lanes} d={d}");
            assert_eq!((tm, tx), (tail, tail));
            assert_eq!((rang, de, ram), (0, d, false));
        }
    }
}

#[test]
fn e3_ecoulement_libre_q_nul() {
    // Vehicules espaces de 30 s, capacite 1 800 veh/h, sans feu : aucun vehicule a l'arret.
    let net = line([(1000.0, 1, 1.0), (100.0, 1, 1.0), (100.0, 1, 1.0)]);
    let ds = [20.0, 40.0, 50.0, 80.0];
    let cfg = SimConfig {
        max_drain_s: 600.0,
        ..CFG2H
    };
    let (o, _) = run_line(&net, 230, 30.0, &ds, cfg, true);
    assert!(o.stats[1][1].exits > 100, "la boucle voit du trafic");
    let rows = loop_rows(&net, &o);
    for h in 0..2 {
        for &d in &ds {
            let (q, tm, tx, ..) = row(&rows, d, h);
            assert_eq!((q, tm, tx), (0.0, 0.0, 0.0), "heure {h}, d={d}");
        }
    }
}

#[test]
fn e3_arete_aval_pleine_file_prolongee_en_amont() {
    // 20 vehicules, e1 bloquee (stockage 13) : e1 pleine, le reste a l'arret sur e0.
    // Regle du coince (reference) : un passage force porte e1 a 14, e0 garde 6 -> 100 + 6 x 7,5.
    // T2 (no_block_box) : pas de passage force, e1 = 13, e0 = 7 -> 100 + 7 x 7,5.
    for (nbb, e1n, tail) in [(false, 14usize, 145.0), (true, 13, 152.5)] {
        let net = line([(1000.0, 1, 1.0), (100.0, 1, BLOQUEE), (100.0, 1, 1.0)]);
        let ds = [50.0, 100.0, tail - 1.0, tail, tail + 1.0, 1100.0, 5000.0];
        let cfg = SimConfig {
            no_block_box: nbb,
            ..CFG2H
        };
        let (o, trace) = run_line(&net, 20, 1.0, &ds, cfg, true);
        assert!(trace[3600..].iter().all(|&x| x == (20 - e1n, e1n)));
        let rows = loop_rows(&net, &o);
        for &d in &ds {
            let (q, tm, tx, rang, de, ram) = row(&rows, d, 1);
            let expect = if d <= tail { 1.0 } else { 0.0 };
            eprintln!("[E3 aval plein] T2={nbb} d={d} : Q={q} (attendu {expect}), arriere {tm} m, rang {rang}, d_eff {de}");
            assert_eq!(q, expect, "T2={nbb} d={d}");
            assert_eq!((tm, tx), (tail, tail));
            assert_eq!(rang, i32::from(d > 100.0));
            assert_eq!((de, ram), (d.min(1100.0), d > 1100.0));
        }
    }
}

#[test]
fn e3_arete_aval_non_pleine_file_amont_non_comptee() {
    // Piege B1 : e0 a son propre goulet (1 vehicule / 600 s), e1 bloquee mais jamais pleine
    // (<= 12 < 13 en 2 h). La file a l'arret sur e0 (>= 18 vehicules) n'est PAS comptee.
    let s0 = params().sat_flow_vps_per_lane();
    let phi0 = 1.0 / 600.0 / s0;
    let net = line([(1000.0, 1, phi0), (100.0, 1, BLOQUEE), (100.0, 1, 1.0)]);
    let ds = [7.5, 30.0, 52.5, 90.0, 100.0, 101.0, 150.0, 500.0];
    let (o, trace) = run_line(&net, 30, 1.0, &ds, CFG2H, true);
    let h1 = &trace[3600..7200];
    assert!(
        h1.iter().all(|&(a, b)| b < 13 && a >= 18),
        "premisse : aval non plein, amont charge"
    );
    let rows = loop_rows(&net, &o);
    // Sorties par arete : e1 jamais pleine, e0 a l'arret en moyenne >= 17 par voie.
    let (_, b) = loops_batches(&net, std::slice::from_ref(&o)).unwrap();
    let col = |n: &str| {
        b.column_by_name(n)
            .unwrap()
            .as_any()
            .downcast_ref::<Float64Array>()
            .unwrap()
            .clone()
    };
    let (mean, full) = (col("n_arret_moy_voie"), col("part_pleine"));
    // Lignes de l'heure 1 : graine, heure, serie, rang -> indices 2 (rang 0) et 3 (rang 1).
    assert_eq!(full.value(2), 0.0);
    assert!(mean.value(3) >= 17.0, "e0 a l'arret : {}", mean.value(3));
    // Reference pas a pas : part des pas avec file(e1) x 7,5 >= d (la file compte aussi le
    // vehicule en mouvement pendant ses 7,2 s ; au plus 12 entrees dans l'heure, 8 pas chacune).
    let arrivals = (h1[h1.len() - 1].1 - h1[0].1) as f64 + 1.0;
    for &d in &ds {
        let (q, _, tx, ..) = row(&rows, d, 1);
        let reference = h1.iter().filter(|x| x.1 as f64 * 7.5 >= d).count() as f64 / 3600.0;
        eprintln!("[E3 aval non plein] d={d} : Q={q:.5}, reference file {reference:.5}, arriere max {tx} m");
        assert!(tx < 100.0);
        if d > 100.0 {
            assert_eq!(q, 0.0, "file amont comptee a d={d}");
        }
        assert!(q <= reference + 1e-12 && reference - q <= arrivals * 8.0 / 3600.0 + 1e-12);
    }
}

// ------------------------------------------------------------- frontiere figee (grille)

const CFG: SimConfig = SimConfig {
    start_s: 8.0 * 3600.0,
    end_s: 10.0 * 3600.0,
    max_drain_s: 2.0 * 3600.0,
    no_block_box: false,
};

struct World {
    net: Network,
    params: Params,
    signals: SignalTable,
    trips: Vec<Trip>,
    routes: twin_core::routing::Routes,
    cost: Vec<f64>,
    keep: Vec<bool>,
    roles: Roles,
}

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

/// Chaines de 3 aretes du sous-reseau, de l'aval vers l'amont (premiere arete entrante non
/// demi-tour), une sur quatre, avec d = 20, 40, 80, 100 (milieu) et 900 m (ramene).
fn chains(sub: &Network) -> Vec<LoopSpec> {
    let pred = |e: usize| {
        sub.in_edges[sub.edges[e].from]
            .iter()
            .copied()
            .find(|&x| sub.edges[x].from != sub.edges[e].to)
    };
    (0..sub.edges.len())
        .step_by(4)
        .filter_map(|e| {
            let a = pred(e)?;
            let b = pred(a)?;
            Some(LoopSpec {
                serie: format!("s{e}"),
                chain: vec![e, a, b],
                voies: 1.0,
                d_m: vec![20.0, 40.0, 80.0, 100.0, 900.0],
            })
        })
        .collect()
}

/// Chaine du CLI en mode `--border-flows` : (octets de `edges_hourly`, octets des deux tables de
/// boucles, nombre de (serie, d, heure) avec Q > 0).
fn border_run(w: &World, loops: bool, seed: u64) -> (Vec<u8>, Vec<u8>, usize) {
    let (sub, emap, nmap) = w.net.subnetwork(&w.keep).unwrap();
    let sig = w.signals.restrict(&emap, &nmap, sub.edges.len()).unwrap();
    let cap: Vec<f64> = EdgeConsts::new(&w.net, &w.params)
        .cap_vps
        .iter()
        .map(|c| c * 3600.0)
        .collect();
    let sub_consts = EdgeConsts::new(&sub, &w.params);
    let mut obs = HashMap::new();
    for (i, e) in (0..w.net.edges.len())
        .filter(|&e| w.roles.entry[e])
        .enumerate()
    {
        if i % 2 == 0 {
            obs.insert((e, 8), 5000.0);
            obs.insert((e, 9), 150.0);
        }
    }
    let flows = BorderFlows::new(obs, None).unwrap();
    let pr = prepare(
        &w.net,
        &w.trips,
        &w.routes,
        &w.cost,
        &w.roles,
        &emap,
        sub.edges.len(),
        &flows,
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
    let mut sim = Sim::new(sc, CFG, seed).unwrap();
    if loops {
        sim = sim.with_virtual_loops(chains(&sub)).unwrap();
    }
    let mut sim = sim.with_exit_signal(pr.exit_mask.clone()).unwrap();
    while sim.time() < CFG.end_s + CFG.max_drain_s {
        sim.step();
        assert_eq!(
            sim.departed(),
            sim.arrived() + sim.count_waiting() + sim.count_on_edges()
        );
    }
    let out = sim.finish();
    let edges = parquet_bytes(&sub, &sub_consts, std::slice::from_ref(&out)).unwrap();
    let mut lb = Vec::new();
    let mut busy = 0;
    if loops {
        let (a, b) = loops_batches(&sub, std::slice::from_ref(&out)).unwrap();
        write_parquet(&mut lb, &a).unwrap();
        write_parquet(&mut lb, &b).unwrap();
        let q = a
            .column_by_name("q_file")
            .unwrap()
            .as_any()
            .downcast_ref::<Float64Array>()
            .unwrap();
        busy = q.iter().flatten().filter(|&x| x > 0.0).count();
    }
    (edges, lb, busy)
}

#[test]
fn e3_empreinte_edges_hourly_identique_avec_et_sans_option() {
    let w = world(6000);
    for seed in [1u64, 2] {
        let (a, _, _) = border_run(&w, false, seed);
        let (b, lb, busy) = border_run(&w, true, seed);
        eprintln!("[E3 empreinte] graine {seed} : (serie, d, heure) avec Q > 0 : {busy}");
        assert_eq!(a, b, "edges_hourly change avec l'option (graine {seed})");
        assert!(!lb.is_empty());
        assert!(busy > 0, "cas trivial : aucune file vue");
    }
}

#[test]
fn e3_invariance_au_nombre_de_fils_option_active() {
    let w = world(6000);
    let chain = || -> Vec<(Vec<u8>, Vec<u8>, usize)> {
        [1u64, 2, 3, 4]
            .par_iter()
            .map(|&s| border_run(&w, true, s))
            .collect()
    };
    let run = |n: usize| {
        rayon::ThreadPoolBuilder::new()
            .num_threads(n)
            .build()
            .unwrap()
            .install(chain)
    };
    assert_eq!(
        run(1),
        run(20),
        "sorties differentes a 1 et 20 fils, boucles actives"
    );
}

// ------------------------------------------------------------- fichier d'entree

fn tmpfile(tag: &str) -> PathBuf {
    let d = std::env::temp_dir().join(format!("pt_e3_{tag}_{}", std::process::id()));
    std::fs::create_dir_all(&d).unwrap();
    d.join("loops.parquet")
}

/// Ligne du fichier : (serie, rang, edge_id, voies, d_m).
type FileRow<'a> = (&'a str, i64, i64, f64, &'a str);

fn write_loops(path: &PathBuf, rows: &[FileRow<'_>]) {
    let schema = Arc::new(Schema::new(vec![
        Field::new("serie", DataType::Utf8, false),
        Field::new("rang", DataType::Int64, false),
        Field::new("edge_id", DataType::Int64, false),
        Field::new("voies", DataType::Float64, false),
        Field::new("d_m", DataType::Utf8, false),
    ]));
    let cols: Vec<ArrayRef> = vec![
        Arc::new(StringArray::from(
            rows.iter().map(|r| r.0).collect::<Vec<_>>(),
        )),
        Arc::new(Int64Array::from(
            rows.iter().map(|r| r.1).collect::<Vec<_>>(),
        )),
        Arc::new(Int64Array::from(
            rows.iter().map(|r| r.2).collect::<Vec<_>>(),
        )),
        Arc::new(Float64Array::from(
            rows.iter().map(|r| r.3).collect::<Vec<_>>(),
        )),
        Arc::new(StringArray::from(
            rows.iter().map(|r| r.4).collect::<Vec<_>>(),
        )),
    ];
    let b = RecordBatch::try_new(schema, cols).unwrap();
    write_parquet(std::fs::File::create(path).unwrap(), &b).unwrap();
}

#[test]
fn e3_lecture_du_fichier() {
    let net = line([(1000.0, 1, 1.0), (100.0, 2, 1.0), (100.0, 1, 1.0)]);
    let p = tmpfile("ok");
    // Lignes dans le desordre ; deux series ; ordre du fichier conserve.
    write_loops(
        &p,
        &[
            ("B", 0, 12, 1.0, "50"),
            ("A", 1, 10, 2.0, "20;40; 80;55.5"),
            ("A", 0, 11, 2.0, "20;40; 80;55.5"),
        ],
    );
    let raw = read_loops(&p).unwrap();
    assert_eq!(raw.len(), 2);
    assert_eq!((raw[0].serie.as_str(), raw[1].serie.as_str()), ("B", "A"));
    assert_eq!(raw[1].chain_ids, vec![11, 10]);
    assert_eq!(raw[1].d_m, vec![20.0, 40.0, 80.0, 55.5]);
    let specs = resolve(&raw, &net).unwrap();
    assert_eq!(specs[1].chain, vec![1, 0]);
    assert_eq!(specs[1].voies, 2.0);
    let bad: [&[FileRow<'_>]; 6] = [
        &[("A", 0, 11, 1.0, "20"), ("A", 0, 10, 1.0, "20")], // rang en double
        &[("A", 0, 11, 1.0, "20"), ("A", 2, 10, 1.0, "20")], // rangs non contigus
        &[("A", 0, 11, 1.0, "0")],                           // d <= 0
        &[("A", 0, 11, 1.0, "20;x")],                        // d illisible
        &[("A", 0, 11, 1.0, "20"), ("A", 1, 10, 2.0, "20")], // voies differentes
        &[("A", 0, 11, 0.0, "20")],                          // voies <= 0
    ];
    for (k, rows) in bad.iter().enumerate() {
        let q = tmpfile(&format!("bad{k}"));
        write_loops(&q, rows);
        assert!(read_loops(&q).is_err(), "cas {k} accepte");
    }
    // Chaine non contigue (e0 puis e2 : e2 n'arrive pas au noeud amont de e0) ; arete absente.
    let q = tmpfile("nc");
    write_loops(&q, &[("A", 0, 10, 1.0, "20"), ("A", 1, 12, 1.0, "20")]);
    assert!(resolve(&read_loops(&q).unwrap(), &net).is_err());
    write_loops(&q, &[("A", 0, 99, 1.0, "20")]);
    assert!(resolve(&read_loops(&q).unwrap(), &net).is_err());
}
