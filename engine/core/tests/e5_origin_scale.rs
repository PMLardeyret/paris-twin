//! E5 (protocole v3, S10_protocole_go_v3_v3 § 5.2 et § 9.1 ; ADR-013 p.6, D1) :
//! `--origin-scale` (hour, facteur) en mode `--border-flows`, par `border::prepare_scaled`.
//!
//! Tests de verite (tolerances ecrites au DEC-log avant le premier passage ; chaine du CLI :
//! `OriginScale::read`, `border::prepare_scaled`, `Sim::with_exit_signal`) :
//! 1. Facteur 1 a toutes les heures : trajets, itineraires, bilan de bordure et Parquet
//!    identiques au bit pres a l'absence d'option.
//! 2. Facteur f : departs a l'origine de chaque heure = arrondi(f x n) exactement, comptes
//!    independamment ; strate (arete d'origine, classe) a floor / ceil de T n_s / n ; troncon a
//!    floor / ceil de Q / m ; f entier : chaque troncon exactement f fois ; copie = meme instant.
//! 3. Entrees observees : injectes + deficit = max(0, arrondi(C) - departs mis a l'echelle a
//!    l'entree), ces departs comptes independamment.
//! 4. Conservation et invariants a chaque pas, option active.
//! 5. Determinisme par graine ; 6. invariance 1 / 20 fils ; 7. fichiers et entrees refuses.

use arrow::array::{ArrayRef, Float64Array, Int64Array};
use arrow::datatypes::{DataType, Field, Schema};
use arrow::record_batch::RecordBatch;
use rayon::prelude::*;
use std::collections::{BTreeMap, HashMap};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use twin_core::border::{
    prepare, prepare_scaled, rows_csv, BorderFlows, OriginScaleInput, Prepared, Roles, Source,
    LOOKBACK_S,
};
use twin_core::demand::{synthetic_trips, Trip};
use twin_core::network::{EdgeConsts, Network};
use twin_core::origin_scale::OriginScale;
use twin_core::output::{parquet_bytes, write_parquet};
use twin_core::params::Params;
use twin_core::routing::{routing_costs, shortest_routes, Routes};
use twin_core::signals::SignalTable;
use twin_core::sim::{Sim, SimConfig};

fn params() -> Params {
    Params::from_json_str(include_str!("data/params_v1.json")).unwrap()
}

const H0: f64 = 8.0 * 3600.0;
const HOURS: f64 = 2.0;

fn cfg() -> SimConfig {
    SimConfig {
        start_s: H0,
        end_s: H0 + HOURS * 3600.0,
        max_drain_s: 2.0 * 3600.0,
        no_block_box: false,
    }
}

fn tmpdir(tag: &str) -> PathBuf {
    static N: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
    let k = N.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    let d = std::env::temp_dir().join(format!("pt_e5_{tag}_{}_{k}", std::process::id()));
    std::fs::create_dir_all(&d).unwrap();
    d
}

fn write_scale(p: &Path, rows: &[(Option<i64>, Option<f64>)]) {
    let schema = Arc::new(Schema::new(vec![
        Field::new("hour", DataType::Int64, true),
        Field::new("facteur", DataType::Float64, true),
    ]));
    let cols: Vec<ArrayRef> = vec![
        Arc::new(Int64Array::from(
            rows.iter().map(|r| r.0).collect::<Vec<_>>(),
        )),
        Arc::new(Float64Array::from(
            rows.iter().map(|r| r.1).collect::<Vec<_>>(),
        )),
    ];
    let b = RecordBatch::try_new(schema, cols).unwrap();
    write_parquet(std::fs::File::create(p).unwrap(), &b).unwrap();
}

/// Ecrit puis relit un fichier de facteurs (chemin de production).
fn scale_file(f: &[(i64, f64)]) -> OriginScale {
    let d = tmpdir("sc");
    let p = d.join("origines.parquet");
    let rows: Vec<_> = f.iter().map(|&(h, x)| (Some(h), Some(x))).collect();
    write_scale(&p, &rows);
    let s = OriginScale::read(&p);
    std::fs::remove_dir_all(&d).unwrap();
    s.unwrap()
}

/// Grille 7 x 7, secteur central, demande synthetique partie depuis H0 - LOOKBACK_S, trois
/// classes (i mod 3), entrees observees a 120 veh/h aux heures 8 et 9.
struct World {
    net: Network,
    params: Params,
    signals: SignalTable,
    trips: Vec<Trip>,
    classes: Vec<u16>,
    routes: Routes,
    cost: Vec<f64>,
    keep: Vec<bool>,
    roles: Roles,
    flows: BorderFlows,
}

fn world(n_trips: usize, seed: u64) -> World {
    let net = Network::grid(7, 7, 200.0, 1, 50.0, "secondary", true).unwrap();
    let params = params();
    let signals = SignalTable::reconstruct(&net, &params).unwrap();
    let inside = |(x, y): (f64, f64)| (400.0..=800.0).contains(&x) && (400.0..=800.0).contains(&y);
    let keep: Vec<bool> = net
        .edges
        .iter()
        .map(|e| inside(net.node_xy[e.from]) || inside(net.node_xy[e.to]))
        .collect();
    let trips = synthetic_trips(
        &net,
        n_trips,
        H0 - LOOKBACK_S,
        H0 + HOURS * 3600.0,
        &[],
        seed,
    );
    let classes: Vec<u16> = (0..trips.len()).map(|i| (i % 3) as u16).collect();
    let consts = EdgeConsts::new(&net, &params);
    let cost = routing_costs(&net, &consts, &signals);
    let routes = shortest_routes(&net, &trips, &cost);
    let roles = Roles::topological(&net, &keep).unwrap();
    let mut obs = HashMap::new();
    for e in (0..net.edges.len()).filter(|&e| roles.entry[e]) {
        for h in [8i64, 9] {
            obs.insert((e, h), 120.0);
        }
    }
    let flows = BorderFlows::new(obs, None).unwrap();
    World {
        net,
        params,
        signals,
        trips,
        classes,
        routes,
        cost,
        keep,
        roles,
        flows,
    }
}

struct Run {
    pr: Prepared,
    bytes: Vec<u8>,
    emap: Vec<Option<usize>>,
}

/// Chaine du CLI. `sc` : None = sans l'option (`prepare`), sinon `prepare_scaled`.
fn border_run(w: &World, sc: Option<&OriginScale>, seed: u64, check: bool) -> Run {
    let cfg = cfg();
    let (sub, emap, nmap) = w.net.subnetwork(&w.keep).unwrap();
    let sig = w.signals.restrict(&emap, &nmap, sub.edges.len()).unwrap();
    let cap: Vec<f64> = EdgeConsts::new(&w.net, &w.params)
        .cap_vps
        .iter()
        .map(|c| c * 3600.0)
        .collect();
    let pr = match sc {
        None => prepare(
            &w.net,
            &w.trips,
            &w.routes,
            &w.cost,
            &w.roles,
            &emap,
            sub.edges.len(),
            &w.flows,
            &cap,
            cfg.start_s,
            cfg.end_s,
            seed,
        ),
        Some(s) => prepare_scaled(
            &w.net,
            &w.trips,
            &w.routes,
            &w.cost,
            &w.roles,
            &emap,
            sub.edges.len(),
            &w.flows,
            &cap,
            cfg.start_s,
            cfg.end_s,
            seed,
            Some(OriginScaleInput {
                scale: s,
                classes: &w.classes,
            }),
        ),
    }
    .unwrap();
    let scn = twin_core::sim::Scenario {
        net: &sub,
        params: &w.params,
        signals: &sig,
        trips: &pr.trips,
        routes: &pr.routes,
    };
    let mut sim = Sim::new(scn, cfg, seed)
        .unwrap()
        .with_exit_signal(pr.exit_mask.clone())
        .unwrap();
    let mut steps = 0u64;
    while sim.time() < cfg.end_s + cfg.max_drain_s {
        sim.step();
        steps += 1;
        if check {
            assert_eq!(
                sim.departed(),
                sim.arrived() + sim.count_waiting() + sim.count_on_edges(),
                "conservation violee au pas {steps}"
            );
            if let Err(m) = sim.check_invariants() {
                panic!("invariant viole au pas {steps} : {m}");
            }
        }
    }
    let out = sim.finish();
    let sub_consts = EdgeConsts::new(&sub, &w.params);
    let bytes = parquet_bytes(&sub, &sub_consts, std::slice::from_ref(&out)).unwrap();
    Run { pr, bytes, emap }
}

/// Troncon ne dans le secteur, calcule independamment de `border` : prefixe garde de
/// l'itineraire d'un trajet parti dans la fenetre. Cle = (instant, itineraire du sous-reseau).
struct Born {
    hour: i64,
    origin: usize,
    classe: u16,
    key: (u64, Vec<u32>),
}

fn born(w: &World, emap: &[Option<usize>]) -> Vec<Born> {
    let c = cfg();
    let mut out = Vec::new();
    for (i, (t, r)) in w.trips.iter().zip(&w.routes.trip_route).enumerate() {
        let Some(r) = r else { continue };
        if !(t.depart_s >= c.start_s && t.depart_s < c.end_s) {
            continue;
        }
        let path = &w.routes.paths[*r as usize];
        let run: Vec<u32> = path
            .iter()
            .take_while(|&&e| w.keep[e as usize])
            .map(|&e| emap[e as usize].unwrap() as u32)
            .collect();
        if run.is_empty() {
            continue;
        }
        out.push(Born {
            hour: (t.depart_s / 3600.0).floor() as i64,
            origin: path[0] as usize,
            classe: w.classes[i],
            key: (t.depart_s.to_bits(), run),
        });
    }
    out
}

/// Copies de chaque troncon ne dans le secteur, lues sur les trajets prepares (les departs a
/// l'origine sont en tete, `origine_secteur` trajets).
fn copies(w: &World, r: &Run) -> (Vec<Born>, Vec<u64>) {
    let b = born(w, &r.emap);
    let mut idx: HashMap<(u64, Vec<u32>), usize> = HashMap::new();
    for (i, x) in b.iter().enumerate() {
        assert!(
            idx.insert(x.key.clone(), i).is_none(),
            "monde de test : deux troncons de meme cle"
        );
    }
    let mut n = vec![0u64; b.len()];
    let head = r.pr.origine_secteur as usize;
    for (t, k) in r.pr.trips[..head].iter().zip(&r.pr.routes.trip_route) {
        let path = r.pr.routes.paths[k.unwrap() as usize].clone();
        let key = (t.depart_s.to_bits(), path);
        let Some(&i) = idx.get(&key) else {
            panic!("copie sans original (instant ou itineraire change)");
        };
        n[i] += 1;
    }
    // Aucun troncon venant de l'exterieur n'est un troncon ne dans le secteur apres la tete.
    (b, n)
}

/// Demande preparee au bit pres : (origine, destination, instant), itineraires, bilan.
type PrBits = (
    Vec<(usize, usize, u64)>,
    Vec<Vec<u32>>,
    Vec<Option<u32>>,
    String,
);

fn pr_bits(p: &Prepared) -> PrBits {
    (
        p.trips
            .iter()
            .map(|t| (t.origin, t.dest, t.depart_s.to_bits()))
            .collect(),
        p.routes.paths.clone(),
        p.routes.trip_route.clone(),
        rows_csv(&p.rows),
    )
}

// ------------------------------------------------------------- 1. facteur 1 = identite

#[test]
fn e5_facteur_un_identique_au_bit_pres_a_l_absence_d_option() {
    let w = world(6000, 11);
    let one = scale_file(&[(8, 1.0), (9, 1.0)]);
    for seed in [1u64, 2] {
        let a = border_run(&w, None, seed, false);
        let b = border_run(&w, Some(&one), seed, false);
        assert!(
            a.pr.origine_secteur > 100,
            "trop peu de troncons nes dans le secteur"
        );
        assert_eq!(
            pr_bits(&a.pr),
            pr_bits(&b.pr),
            "graine {seed} : demande differente"
        );
        assert_eq!(a.bytes, b.bytes, "graine {seed} : Parquet different");
        assert!(a.pr.origines.is_empty());
        assert!(b
            .pr
            .origines
            .iter()
            .all(|r| r.n == r.cible && r.cible == r.injectes));
    }
}

// ------------------------------------------------------------- 2. arrondi(f x n) par heure

#[test]
fn e5_departs_par_heure_arrondi_exact_et_composition_conservee() {
    let w = world(6000, 11);
    let cases: [[(i64, f64); 2]; 4] = [
        [(8, 0.37), (9, 1.8)],
        [(8, 2.0), (9, 0.0)],
        [(8, 0.5), (9, 3.0)],
        [(8, 1.234_567), (9, 0.999)],
    ];
    for f in cases {
        let sc = scale_file(&f);
        let fac: BTreeMap<i64, f64> = f.iter().copied().collect();
        for seed in [1u64, 5] {
            let r = border_run(&w, Some(&sc), seed, false);
            let (b, n) = copies(&w, &r);
            // Par heure : n_h et T_h independants.
            let mut n_h: BTreeMap<i64, u64> = BTreeMap::new();
            let mut got_h: BTreeMap<i64, u64> = BTreeMap::new();
            for (x, &c) in b.iter().zip(&n) {
                *n_h.entry(x.hour).or_default() += 1;
                *got_h.entry(x.hour).or_default() += c;
            }
            for (&h, &nh) in &n_h {
                let t = (fac[&h] * nh as f64).round() as u64;
                assert_eq!(got_h[&h], t, "{f:?} graine {seed} heure {h} : n = {nh}");
                let row = r.pr.origines.iter().find(|x| x.hour == h).unwrap();
                assert_eq!((row.n, row.cible, row.injectes), (nh, t, t));
            }
            assert_eq!(r.pr.origine_secteur, got_h.values().sum::<u64>());
            // Strates (heure, origine, classe) : quota a floor / ceil de T n_s / n ; troncon a
            // floor / ceil de Q / m.
            let mut strata: BTreeMap<(i64, usize, u16), Vec<usize>> = BTreeMap::new();
            for (i, x) in b.iter().enumerate() {
                strata
                    .entry((x.hour, x.origin, x.classe))
                    .or_default()
                    .push(i);
            }
            for ((h, _, _), v) in &strata {
                let t = (fac[h] * n_h[h] as f64).round() as u64;
                let exact = t as f64 * v.len() as f64 / n_h[h] as f64;
                let q: u64 = v.iter().map(|&i| n[i]).sum();
                assert!(
                    q == exact.floor() as u64 || q == exact.ceil() as u64,
                    "{f:?} strate : {q} pour {exact}"
                );
                let m = v.len() as u64;
                for &i in v {
                    assert!(n[i] == q / m || n[i] == q.div_ceil(m), "{f:?} troncon");
                }
                if fac[h].fract() == 0.0 {
                    assert!(v.iter().all(|&i| n[i] == fac[h] as u64), "{f:?} f entier");
                }
            }
        }
    }
}

// ------------------------------------------------------------- 3. N des entrees observees

#[test]
fn e5_entrees_observees_n_egal_cible_moins_origines_mises_a_l_echelle() {
    let w = world(8000, 11);
    let sc = scale_file(&[(8, 2.5), (9, 0.4)]);
    let r = border_run(&w, Some(&sc), 3, false);
    let (b, n) = copies(&w, &r);
    let mut orig: HashMap<(i32, i64), u64> = HashMap::new();
    for (x, &c) in b.iter().zip(&n) {
        if w.roles.entry[x.origin] {
            *orig.entry((w.net.edges[x.origin].id, x.hour)).or_default() += c;
        }
    }
    let mut with_origin = 0;
    for row in r.pr.rows.iter().filter(|x| x.source == Source::Observe) {
        let o = orig.get(&(row.edge_id, row.hour)).copied().unwrap_or(0);
        assert_eq!(row.origine, o, "entree {} heure {}", row.edge_id, row.hour);
        let want = (row.cible.round() as u64).saturating_sub(o);
        assert_eq!(row.injectes + row.deficit, want, "entree {}", row.edge_id);
        if o > 0 {
            with_origin += 1;
        }
    }
    assert!(
        with_origin > 0,
        "aucune entree observee avec depart a l'origine"
    );
    // Sans l'option, les departs a l'origine ne sont pas mis a l'echelle : bilans differents.
    let a = border_run(&w, None, 3, false);
    assert_ne!(rows_csv(&a.pr.rows), rows_csv(&r.pr.rows));
}

// ------------------------------------------------------------- 4 a 6. conservation, graine, fils

#[test]
fn e5_conservation_a_chaque_pas_option_active() {
    let w = world(6000, 11);
    let sc = scale_file(&[(8, 1.7), (9, 0.6)]);
    let r = border_run(&w, Some(&sc), 1, true);
    let none = border_run(&w, None, 1, false);
    assert_ne!(r.bytes, none.bytes, "l'option doit changer les sorties");
}

#[test]
fn e5_deterministe_par_graine() {
    let w = world(6000, 11);
    let sc = scale_file(&[(8, 0.63), (9, 1.41)]);
    let a = border_run(&w, Some(&sc), 4, false);
    let b = border_run(&w, Some(&sc), 4, false);
    let c = border_run(&w, Some(&sc), 5, false);
    assert_eq!(pr_bits(&a.pr), pr_bits(&b.pr));
    assert_eq!(a.bytes, b.bytes);
    let (_, na) = copies(&w, &a);
    let (_, nc) = copies(&w, &c);
    assert_ne!(na, nc, "la selection doit dependre de la graine");
    assert_ne!(a.bytes, c.bytes);
}

#[test]
fn e5_invariance_au_nombre_de_fils_option_active() {
    let w = world(6000, 11);
    let sc = scale_file(&[(8, 0.63), (9, 1.41)]);
    let chain = || -> Vec<Vec<u8>> {
        [1u64, 2, 3, 4]
            .par_iter()
            .map(|&s| border_run(&w, Some(&sc), s, false).bytes)
            .collect()
    };
    let run = |n: usize| {
        rayon::ThreadPoolBuilder::new()
            .num_threads(n)
            .build()
            .unwrap()
            .install(chain)
    };
    assert_eq!(run(1), run(20), "sorties differentes a 1 et 20 fils");
}

// ------------------------------------------------------------- 7. refus

#[test]
fn e5_fichier_et_entrees_refuses() {
    let d = tmpdir("bad");
    let p = d.join("f.parquet");
    let read = |rows: &[(Option<i64>, Option<f64>)]| {
        write_scale(&p, rows);
        OriginScale::read(&p)
    };
    let ok = |h: i64, f: f64| (Some(h), Some(f));
    assert!(read(&[ok(8, 1.0), ok(9, 2.0)]).is_ok());
    assert!(read(&[ok(8, 1.0), ok(8, 2.0)]).is_err(), "doublon");
    assert!(read(&[ok(24, 1.0)]).is_err(), "heure 24");
    assert!(read(&[ok(-1, 1.0)]).is_err(), "heure negative");
    assert!(read(&[ok(8, -0.5)]).is_err(), "facteur negatif");
    assert!(read(&[ok(8, f64::NAN)]).is_err(), "NaN");
    assert!(read(&[(Some(8), None)]).is_err(), "nul");
    assert!(read(&[(None, Some(1.0))]).is_err(), "heure nulle");
    assert!(read(&[]).is_err(), "vide");
    std::fs::remove_dir_all(&d).unwrap();
    // Heure de la fenetre absente ; une classe par trajet exigee.
    let w = world(500, 11);
    let c = cfg();
    let (sub, emap, _) = w.net.subnetwork(&w.keep).unwrap();
    let cap = vec![1e9; w.net.edges.len()];
    let go = |s: &OriginScale, classes: &[u16]| {
        prepare_scaled(
            &w.net,
            &w.trips,
            &w.routes,
            &w.cost,
            &w.roles,
            &emap,
            sub.edges.len(),
            &w.flows,
            &cap,
            c.start_s,
            c.end_s,
            1,
            Some(OriginScaleInput { scale: s, classes }),
        )
    };
    let e = go(&scale_file(&[(8, 1.0)]), &w.classes)
        .unwrap_err()
        .to_string();
    assert!(e.contains("absente"), "{e}");
    assert!(go(&scale_file(&[(8, 1.0), (9, 1.0)]), &w.classes[1..]).is_err());
    assert!(go(&scale_file(&[(8, 1.0), (9, 1.0)]), &w.classes).is_ok());
}
