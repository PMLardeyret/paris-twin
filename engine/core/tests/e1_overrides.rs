//! E1 (protocole v3, S10_protocole_go_v3_v2 § 9 ; S10_validation_v1 B8) : `--sim-overrides`
//! (edge_id, lanes, capacity_factor) sur le sous-reseau simule et la borne Q de la bordure.
//! Tests de verite : sorties de l'heure d'un arc a feux sature = s0 x voies x phi x gamma a
//! <= 1 vehicule par heure et par voie, ou <= 1 %, a phi in {0,15 ; 0,30 ; 1} ; stockage
//! floor(L x voies / 7,5) verifie par une file pleine ; phi = 1 et voies inchangees : empreinte
//! identique ; conservation ; invariance 1 / 20 fils, option active. E1-R1 (V3_moteur_validation_v1
//! § 3, prescrit par le validator) : l'ancien critere Webster a phi = 0,3 est retire et remplace
//! par la verite du code (moteur = reference discrete independante a 1e-9 s, phi in {0,15 ; 0,3 ;
//! 1}) et par le debit sature compte sur un nombre entier de cycles.

use arrow::array::{ArrayRef, Float64Array, Int32Array};
use arrow::datatypes::{DataType, Field, Schema};
use arrow::record_batch::RecordBatch;
use rand::SeedableRng;
use rand_chacha::ChaCha8Rng;
use rayon::prelude::*;
use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::sync::Arc;
use twin_core::border::{override_capacity, prepare, BorderFlows, Prepared, Roles, LOOKBACK_S};
use twin_core::demand::{poisson_arrivals, synthetic_trips, Trip};
use twin_core::network::{read_overrides, Edge, EdgeConsts, EdgeOverride, Network};
use twin_core::output::{parquet_bytes, write_parquet};
use twin_core::params::Params;
use twin_core::routing::{free_flow_costs, routing_costs, shortest_routes, Routes};
use twin_core::signals::{webster_cycle, webster_plan, Plan, PlanSource, SignalTable};
use twin_core::sim::{run_one, Scenario, Sim, SimConfig};

/// Ligne du fichier de surcharges : (edge_id, lanes, capacity_factor).
type Row = (i32, Option<i32>, Option<f64>);

fn params() -> Params {
    Params::from_json_str(include_str!("data/params_v1.json")).unwrap()
}

/// Dossier temporaire unique (tests et fils paralleles : compteur atomique).
fn tmpdir(tag: &str) -> PathBuf {
    static N: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
    let k = N.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    let d = std::env::temp_dir().join(format!("pt_e1_{tag}_{}_{k}", std::process::id()));
    std::fs::create_dir_all(&d).unwrap();
    d
}

/// Ecrit un fichier de surcharges (chemin de production : lu par `read_overrides`).
fn write_ov(path: &Path, rows: &[Row]) {
    let schema = Arc::new(Schema::new(vec![
        Field::new("edge_id", DataType::Int32, false),
        Field::new("lanes", DataType::Int32, true),
        Field::new("capacity_factor", DataType::Float64, true),
    ]));
    let cols: Vec<ArrayRef> = vec![
        Arc::new(Int32Array::from(
            rows.iter().map(|r| r.0).collect::<Vec<_>>(),
        )),
        Arc::new(Int32Array::from(
            rows.iter().map(|r| r.1).collect::<Vec<_>>(),
        )),
        Arc::new(Float64Array::from(
            rows.iter().map(|r| r.2).collect::<Vec<_>>(),
        )),
    ];
    let b = RecordBatch::try_new(schema, cols).unwrap();
    write_parquet(std::fs::File::create(path).unwrap(), &b).unwrap();
}

/// Lit le fichier et l'applique au reseau (meme chemin que le CLI).
fn apply_file(net: &mut Network, tag: &str, rows: &[Row]) -> Vec<usize> {
    let d = tmpdir(tag);
    let p = d.join("ov.parquet");
    write_ov(&p, rows);
    let ov = read_overrides(&p).unwrap();
    std::fs::remove_dir_all(&d).unwrap();
    net.apply_overrides(&ov).unwrap()
}

// ------------------------------------------------------------- carrefour isole (truth.rs)

fn isolated_net() -> Network {
    let mk = |id, from, to, len: f64| Edge {
        id,
        from,
        to,
        length_m: len,
        lanes: 1,
        free_speed_mps: 50.0 / 3.6,
        highway: "test".into(),
        capacity_factor: 1.0,
    };
    let xy = vec![
        (-1000.0, 0.0),
        (0.0, -1000.0),
        (0.0, 0.0),
        (100.0, 0.0),
        (0.0, 100.0),
    ];
    let edges = vec![
        mk(0, 0, 2, 1000.0),
        mk(1, 1, 2, 1000.0),
        mk(2, 2, 3, 100.0),
        mk(3, 2, 4, 100.0),
    ];
    Network::new((0..5).collect(), xy, vec![false; 5], edges).unwrap()
}

/// Sorties de la 2e heure de l'approche 0 saturee (demande 2 x capacite), surchargee a
/// (voies, phi) ; (sorties, s0 x voies x phi x gamma).
fn saturated_exits(lanes: u32, phi: f64) -> (f64, f64) {
    let p = params();
    let mut net = isolated_net();
    // Aval a 3 voies pour que l'approche reste le seul goulet.
    let changed = apply_file(
        &mut net,
        &format!("sat{lanes}_{phi}"),
        &[(0, Some(lanes as i32), Some(phi)), (2, Some(3), None)],
    );
    assert_eq!(changed, vec![0, 2]);
    assert_eq!(
        (net.edges[0].lanes, net.edges[0].capacity_factor),
        (lanes, phi)
    );
    assert_eq!((net.edges[2].lanes, net.edges[2].capacity_factor), (3, 1.0));
    let s0 = p.sat_flow_vps_per_lane();
    let cap = s0 * f64::from(lanes) * phi;
    let mut rng = ChaCha8Rng::seed_from_u64(3);
    let trips: Vec<Trip> = poisson_arrivals(2.0 * cap, 0.0, 7200.0, &mut rng)
        .into_iter()
        .map(|t| Trip {
            origin: 0,
            dest: 2,
            depart_s: t,
        })
        .collect();
    let plan = Plan::from_greens(
        2,
        vec![vec![0], vec![1]],
        &[20.3, 17.6],
        0.37,
        &p.signals,
        PlanSource::Test,
    )
    .unwrap();
    let gamma = plan.effective_green(0) / plan.cycle_s;
    let expected = cap * gamma * 3600.0;
    let signals = SignalTable::from_plans(4, vec![plan]).unwrap();
    let consts = EdgeConsts::new(&net, &p);
    assert!((consts.cap_vps[0] - cap).abs() < 1e-12);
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
    let out = run_one(sc, cfg, 1).unwrap();
    (f64::from(out.stats[1][0].exits), expected)
}

#[test]
fn e1_sorties_de_l_heure_au_feu_sature() {
    for lanes in [1u32, 2] {
        for phi in [0.15, 0.30, 1.0] {
            let (q, expected) = saturated_exits(lanes, phi);
            let err = (q - expected).abs();
            let ok = err <= f64::from(lanes) || err <= 0.01 * expected;
            eprintln!(
                "[E1 feu] voies={lanes} phi={phi} : sorties {q} veh/h, s0.voies.phi.gamma = \
                 {expected:.2} veh/h, ecart {err:.2} veh/h ({:.3} %, {:.2} veh/h/voie) {}",
                100.0 * err / expected,
                err / f64::from(lanes),
                if ok { "OK" } else { "ECHEC" }
            );
            assert!(
                ok,
                "voies={lanes} phi={phi} : {q} contre {expected:.2} (ecart {err:.2})"
            );
        }
    }
}

// ------------------------------------------------------------- stockage sous `lanes`

/// Ligne e0 (1 km) -> e1 (100 m, mesuree) -> e2 (100 m, goulet phi = 0,01) -> e3 (100 m).
/// Plus grand nombre de vehicules sur e1 avant toute application de la regle du coince, et sur
/// tout le run ; stockage de e1.
fn full_queue(lanes_e1: Option<i32>) -> (usize, usize, usize) {
    let p = params();
    let mk = |id: i32, len: f64| Edge {
        id,
        from: id as usize,
        to: id as usize + 1,
        length_m: len,
        lanes: 1,
        free_speed_mps: 50.0 / 3.6,
        highway: "test".into(),
        capacity_factor: 1.0,
    };
    let edges = vec![mk(0, 1000.0), mk(1, 100.0), mk(2, 100.0), mk(3, 100.0)];
    let xy = (0..5).map(|i| (i as f64 * 100.0, 0.0)).collect();
    let mut net = Network::new((0..5).collect(), xy, vec![false; 5], edges).unwrap();
    apply_file(
        &mut net,
        &format!("stock{lanes_e1:?}"),
        &[(1, lanes_e1, None), (2, None, Some(0.01))],
    );
    let consts = EdgeConsts::new(&net, &p);
    let trips: Vec<Trip> = (0..300)
        .map(|i| Trip {
            origin: 0,
            dest: 3,
            depart_s: 2.0 * f64::from(i),
        })
        .collect();
    let routes = shortest_routes(&net, &trips, &free_flow_costs(&net, &consts));
    let signals = SignalTable::from_plans(4, vec![]).unwrap();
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
        max_drain_s: 600.0,
        no_block_box: false,
    };
    let mut sim = Sim::new(sc, cfg, 1).unwrap();
    let (mut before_stuck, mut overall) = (0usize, 0usize);
    while sim.time() < cfg.end_s + cfg.max_drain_s {
        sim.step();
        let n = sim.edge_states()[1].queue;
        overall = overall.max(n);
        if sim.stuck_total() == 0 {
            before_stuck = before_stuck.max(n);
        }
        assert_eq!(
            sim.departed(),
            sim.arrived() + sim.count_waiting() + sim.count_on_edges()
        );
    }
    (before_stuck, overall, consts.storage[1])
}

#[test]
fn e1_stockage_sous_lanes_modifie_file_pleine() {
    let p = params();
    assert_eq!(p.vehicle.jam_spacing_m, 7.5);
    for (lanes, expect) in [(None, 13usize), (Some(3), 40), (Some(2), 26)] {
        let (full, overall, storage) = full_queue(lanes);
        let formula = (100.0 * f64::from(lanes.unwrap_or(1)) / 7.5).floor() as usize;
        eprintln!(
            "[E1 stockage] voies={lanes:?} : file pleine {full} veh (avant coince), max {overall}, \
             stockage {storage}, floor(L x voies / 7,5) = {formula}"
        );
        assert_eq!((storage, formula), (expect, expect));
        assert_eq!(full, storage, "file pleine != stockage");
        assert!(overall <= storage + 1);
    }
}

// ------------------------------------------------------------- frontiere figee (border.rs)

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
    routes: Routes,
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

fn entries(w: &World) -> Vec<usize> {
    (0..w.net.edges.len())
        .filter(|&e| w.roles.entry[e])
        .collect()
}

/// Entrees observees : une sur deux, 5000 veh/h a 8 h (borne Q active), 150 a 9 h.
fn flows(w: &World) -> BorderFlows {
    let mut obs = HashMap::new();
    for (i, &e) in entries(w).iter().enumerate() {
        if i % 2 == 0 {
            obs.insert((e, 8), 5000.0);
            obs.insert((e, 9), 150.0);
        }
    }
    BorderFlows::new(obs, None).unwrap()
}

/// Chaine du CLI en mode `--border-flows` avec surcharges optionnelles : (bilan, octets du
/// Parquet des sorties, pic de depassement du stockage).
fn border_run(
    w: &World,
    ov: Option<&[Row]>,
    seed: u64,
    check_each_step: bool,
) -> (Prepared, Vec<u8>) {
    let (mut sub, emap, nmap) = w.net.subnetwork(&w.keep).unwrap();
    let changed = match ov {
        Some(rows) => apply_file(&mut sub, &format!("b{seed}_{}", rows.len()), rows),
        None => Vec::new(),
    };
    let sig = w.signals.restrict(&emap, &nmap, sub.edges.len()).unwrap();
    let cap: Vec<f64> = EdgeConsts::new(&w.net, &w.params)
        .cap_vps
        .iter()
        .map(|c| c * 3600.0)
        .collect();
    let sub_consts = EdgeConsts::new(&sub, &w.params);
    let cap_border = if changed.is_empty() {
        cap.clone()
    } else {
        override_capacity(&cap, &emap, &changed, &sub_consts.cap_vps).unwrap()
    };
    let pr = prepare(
        &w.net,
        &w.trips,
        &w.routes,
        &w.cost,
        &w.roles,
        &emap,
        sub.edges.len(),
        &flows(w),
        &cap_border,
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
    let bytes = parquet_bytes(&sub, &sub_consts, std::slice::from_ref(&out)).unwrap();
    (pr, bytes)
}

/// Surcharges non triviales : entrees a phi 0,3 et 2 voies (une sur deux), interieures a
/// phi 0,15 (une sur trois).
fn ov_rows(w: &World) -> Vec<Row> {
    let mut v = Vec::new();
    for (i, &e) in entries(w).iter().enumerate() {
        v.push((w.net.edges[e].id, (i % 2 == 0).then_some(2), Some(0.3)));
    }
    for (k, e) in (0..w.net.edges.len())
        .filter(|&e| w.keep[e] && !w.roles.entry[e])
        .enumerate()
    {
        if k % 3 == 0 {
            v.push((w.net.edges[e].id, None, Some(0.15)));
        }
    }
    v
}

#[test]
fn e1_identite_phi_1_voies_inchangees_empreinte_identique() {
    let w = world(5000);
    let id_rows: Vec<Row> = (0..w.net.edges.len())
        .filter(|&e| w.keep[e])
        .map(|e| {
            let ed = &w.net.edges[e];
            (ed.id, Some(ed.lanes as i32), Some(1.0))
        })
        .collect();
    for seed in [1u64, 2] {
        let (pa, a) = border_run(&w, None, seed, false);
        let (pb, b) = border_run(&w, Some(&id_rows), seed, false);
        assert_eq!(
            a, b,
            "graine {seed} : empreinte differente sous surcharge identite"
        );
        assert_eq!(pa.rows, pb.rows);
        assert_eq!(pa.trips.len(), pb.trips.len());
    }
    // Vecteur de capacites de la borne : identique au bit pres sous l'identite.
    let (mut sub, emap, _) = w.net.subnetwork(&w.keep).unwrap();
    let changed = apply_file(&mut sub, "id", &id_rows);
    let cap: Vec<f64> = EdgeConsts::new(&w.net, &w.params)
        .cap_vps
        .iter()
        .map(|c| c * 3600.0)
        .collect();
    let c2 = override_capacity(
        &cap,
        &emap,
        &changed,
        &EdgeConsts::new(&sub, &w.params).cap_vps,
    )
    .unwrap();
    assert_eq!(
        cap.iter().map(|x| x.to_bits()).collect::<Vec<_>>(),
        c2.iter().map(|x| x.to_bits()).collect::<Vec<_>>()
    );
}

#[test]
fn e1_borne_q_de_la_bordure_et_conservation() {
    let w = world(6000);
    let rows = ov_rows(&w);
    let (pr, _) = border_run(&w, Some(&rows), 1, true);
    let s0 = w.params.sat_flow_vps_per_lane() * 3600.0;
    let lanes_of: HashMap<i32, i32> = rows.iter().map(|r| (r.0, r.1.unwrap_or(1))).collect();
    let mut n_bound = 0;
    for r in pr.rows.iter().filter(|r| r.hour == 8 && r.m_obs.is_some()) {
        // Q = s0 x voies surchargees x 0,3 (grille a 1 voie, facteur 1) < 5000 : borne active.
        let q = s0 * f64::from(lanes_of[&r.edge_id]) * 0.3;
        assert_eq!(r.borne, 1);
        assert!(
            (r.cible - q).abs() < 1e-9,
            "arete {} : {} != {q}",
            r.edge_id,
            r.cible
        );
        n_bound += 1;
    }
    assert!(n_bound >= 2);
    // Sans surcharge, la borne reste la capacite nominale (s0 x 1 voie).
    let (p0, _) = border_run(&w, None, 1, false);
    assert!(p0
        .rows
        .iter()
        .filter(|r| r.hour == 8 && r.m_obs.is_some())
        .all(|r| (r.cible - s0).abs() < 1e-9));
}

#[test]
fn e1_invariance_au_nombre_de_fils_option_active() {
    let w = world(6000);
    let rows = ov_rows(&w);
    let chain = || -> Vec<Vec<u8>> {
        [1u64, 2, 3, 4]
            .par_iter()
            .map(|&s| border_run(&w, Some(&rows), s, false).1)
            .collect()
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
    assert_eq!(
        a, b,
        "sorties differentes a 1 et 20 fils, surcharges actives"
    );
    // L'option change bien les sorties.
    assert_ne!(a[0], border_run(&w, None, 1, false).1);
}

#[test]
fn e1_fichier_de_surcharges_refuse_si_invalide() {
    let d = tmpdir("invalide");
    let p = d.join("ov.parquet");
    for bad in [
        vec![(1, Some(2), None), (1, None, Some(0.5))],
        vec![(1, Some(0), None)],
        vec![(1, None, Some(0.0))],
        vec![(1, None, Some(-0.2))],
        vec![],
    ] {
        write_ov(&p, &bad);
        assert!(read_overrides(&p).is_err(), "{bad:?} accepte");
    }
    write_ov(&p, &[(2, None, Some(0.4)), (0, Some(3), None)]);
    let ov = read_overrides(&p).unwrap();
    assert_eq!(
        ov,
        vec![
            EdgeOverride {
                edge_id: 2,
                lanes: None,
                capacity_factor: Some(0.4)
            },
            EdgeOverride {
                edge_id: 0,
                lanes: Some(3),
                capacity_factor: None
            }
        ]
    );
    std::fs::remove_dir_all(&d).unwrap();
    let mut net = isolated_net();
    assert_eq!(net.apply_overrides(&ov).unwrap(), vec![2, 0]);
    assert_eq!((net.edges[2].lanes, net.edges[2].capacity_factor), (1, 0.4));
    assert_eq!((net.edges[0].lanes, net.edges[0].capacity_factor), (3, 1.0));
    // Arete absente du reseau simule : erreur.
    let missing = [EdgeOverride {
        edge_id: 99,
        lanes: Some(1),
        capacity_factor: None,
    }];
    assert!(net.apply_overrides(&missing).is_err());
}

// ------------------------------------------------------------- E1-R1 : verite du code
//
// Prescrit par le validator (docs/reports/V3_moteur_validation_v1.md § 3, cible (b)) : a
// phi in {0,15 ; 0,3 ; 1}, le retard moyen du moteur au carrefour isole de t2 egale celui d'une
// reference discrete INDEPENDANTE, sur les MEMES listes d'arrivees, pour chaque cycle de la grille
// (30 a 120 s au pas de 2 s, plus C0) ; et le debit au feu sature, compte sur un nombre entier de
// cycles, egale celui de la reference. Le critere « retard(C0) <= 1,05 x minimum » a phi < 1 est
// abandonne (cible mal posee, § 3 point 1) ; a phi = 1, t2 (`truth.rs`) reste inchange.
//
// La reference n'appelle aucun code d'ecoulement du moteur (ni `Sim`, ni `EdgeConsts`, ni
// `green_fraction`) : elle lit les donnees du plan (cycle, decalage, fenetres de vert effectif)
// et les parametres (s0, espacement a l'arret, pas), et applique la regle ecrite dans l'en-tete
// de `sim.rs` :
//   1. departs du pas [t, t + dt) vers la file d'origine ;
//   2. credit : au vert (part f > 1e-9 du pas), c <- min(c + s.dt.f, max(s.dt, 1) + [tete prete]) ;
//      au rouge (f <= 1e-9), seul le reliquat fractionnaire est garde (c <- partie fractionnaire
//      de c), ramene a 0 s'il vaut >= 1 - 1e-9 (MOTEUR-R1 : regle CHANGEE APRES L'ECHEC du premier
//      passage, 53 cas sur 423, prescrite par le validator, V3_moteur_validation_v2 § 1 ; meme
//      regle dans `sim.rs` ; tolerance TOL inchangee) ;
//      la tete est prete si sa sortie au plus tot est < t + dt ; l'offre conserve s.g par cycle ;
//   3. sorties dans l'ordre FIFO : tete prete, credit >= 1 (a 1e-9 pres), aval non plein ; la
//      sortie a lieu a max(sortie au plus tot, t) et consomme 1 ; puis l'aval (derniere arete,
//      ni feu ni capacite) rend a destination les vehicules dont la sortie au plus tot est
//      < t + dt, a max(sortie au plus tot, t) ;
//   4. entrees depuis la file d'origine tant que l'arete compte moins que son stockage
//      floor(L x voies / espacement), a max(depart, t) ; sortie au plus tot = entree + L / v.
// Les deux approches ne partagent aucune arete aval : elles sont independantes.

/// Tolerance prescrite par le validator (V3_moteur_validation_v1 § 3 (b)), ecrite AVANT le premier
/// passage, jamais assouplie : 1e-9 s sur le retard moyen (et sur chaque instant d'arrivee), 1e-9
/// vehicule sur les debits (entiers : egalite).
const TOL: f64 = 1e-9;
/// Tolerance numerique de la regle (credit >= 1, vert f > EPS, reliquat < 1 - EPS ; meme valeur
/// declaree dans `sim.rs`).
const EPS_RULE: f64 = 1e-9;
const W_WARM: f64 = 600.0;
const W_END: f64 = 600.0 + 3600.0;
const PHIS: [f64; 3] = [0.15, 0.3, 1.0];
const V_MPS: f64 = 50.0 / 3.6;

/// Ecart hors tolerance (NaN compris).
fn bad(x: f64) -> bool {
    x.is_nan() || x > TOL
}
const L_APPROACH: f64 = 1000.0;
const L_DOWN: f64 = 100.0;

/// Fenetres de vert effectif d'une phase : [off + a + mC, off + b + mC), lues dans le plan.
#[derive(Clone, Copy, Debug)]
struct Green {
    c: f64,
    off: f64,
    a: f64,
    b: f64,
}

impl Green {
    fn of(plan: &Plan, k: usize) -> Self {
        Self {
            c: plan.cycle_s,
            off: plan.offset_s,
            a: plan.phases[k].eff_start_s,
            b: plan.phases[k].eff_end_s,
        }
    }

    /// Part du pas [t, t + dt) dans l'union des fenetres (recalculee ici, dt <= C).
    fn frac(&self, t: f64, dt: f64) -> f64 {
        let m0 = ((t - self.off) / self.c).floor() as i64 - 1;
        let mut s = 0.0;
        for m in m0..=m0 + 2 {
            let lo = self.off + self.a + m as f64 * self.c;
            let hi = self.off + self.b + m as f64 * self.c;
            s += ((t + dt).min(hi) - t.max(lo)).max(0.0);
        }
        (s / dt).min(1.0)
    }

    /// Offre de credit sur n cycles entiers (n C multiple du pas) = n s g, a 1e-9 vehicule.
    fn check_offer(&self, cap_step: f64, dt: f64) {
        let n = (1..=12u32)
            .find(|&n| {
                let k = f64::from(n) * self.c / dt;
                (k - k.round()).abs() < 1e-6
            })
            .expect("aucun nombre entier de cycles multiple du pas");
        let steps = (f64::from(n) * self.c / dt).round() as u64;
        let offer: f64 = (0..steps)
            .map(|k| cap_step * self.frac(k as f64 * dt, dt))
            .sum();
        let sg = f64::from(n) * (cap_step / dt) * (self.b - self.a);
        assert!(
            (offer - sg).abs() <= 1e-9,
            "offre {offer} != n s g = {sg} sur {n} cycles ({self:?})"
        );
    }
}

/// Sorties de la reference pour une approche.
struct RefOut {
    /// Instant d'arrivee a destination, par vehicule (ordre de `dep`).
    arrival_s: Vec<f64>,
    /// Pas de sortie de l'approche, par vehicule.
    exit_step: Vec<u64>,
    /// Sorties de l'approche par heure (instant du pas).
    exits_by_hour: Vec<u64>,
}

/// Reference discrete d'une approche (une voie ou plus), departs `dep` tries.
fn reference(dep: &[f64], g: Green, lanes: u32, down_lanes: u32, phi: f64, p: &Params) -> RefOut {
    let dt = p.engine.dt_s;
    let s0 = p.supply.saturation_flow_vphgpl / 3600.0;
    let cap_step = s0 * f64::from(lanes) * phi * dt;
    let storage = (L_APPROACH * f64::from(lanes) / p.vehicle.jam_spacing_m).floor() as usize;
    let storage_down = (L_DOWN * f64::from(down_lanes) / p.vehicle.jam_spacing_m).floor() as usize;
    let (ftt, ftt_down) = (L_APPROACH / V_MPS, L_DOWN / V_MPS);
    g.check_offer(cap_step, dt);
    let n = dep.len();
    let mut out = RefOut {
        arrival_s: vec![f64::NAN; n],
        exit_step: vec![u64::MAX; n],
        exits_by_hour: Vec::new(),
    };
    let mut waiting = std::collections::VecDeque::new();
    let mut queue: std::collections::VecDeque<(usize, f64)> = std::collections::VecDeque::new();
    let mut down: std::collections::VecDeque<(usize, f64)> = std::collections::VecDeque::new();
    let (mut acc, mut next, mut done, mut k) = (0.0f64, 0usize, 0usize, 0u64);
    while done < n {
        assert!(k < 10_000_000, "reference : pas de fin");
        let t = k as f64 * dt;
        // 1. departs du pas.
        while next < n && dep[next] < t + dt {
            waiting.push_back(next);
            next += 1;
        }
        // 2. credit.
        let f = g.frac(t, dt);
        if f > EPS_RULE {
            let ready = queue.front().is_some_and(|&(_, e)| e < t + dt);
            let cap = cap_step.max(1.0) + if ready { 1.0 } else { 0.0 };
            acc = (acc + cap_step * f).min(cap);
        } else {
            acc = acc.fract();
            if acc >= 1.0 - EPS_RULE {
                acc = 0.0;
            }
        }
        // 3. sorties de l'approche, puis arrivees a destination.
        while let Some(&(i, e)) = queue.front() {
            if e >= t + dt || acc < 1.0 - EPS_RULE {
                break;
            }
            assert!(
                down.len() < storage_down,
                "hors domaine de la reference : aval plein au pas {k}"
            );
            queue.pop_front();
            acc -= 1.0;
            let x = e.max(t);
            out.exit_step[i] = k;
            let h = (t / 3600.0).floor() as usize;
            if out.exits_by_hour.len() <= h {
                out.exits_by_hour.resize(h + 1, 0);
            }
            out.exits_by_hour[h] += 1;
            down.push_back((i, x + ftt_down));
        }
        while let Some(&(i, e)) = down.front() {
            if e >= t + dt {
                break;
            }
            down.pop_front();
            out.arrival_s[i] = e.max(t);
            done += 1;
        }
        // 4. entrees depuis la file d'origine.
        while let Some(&i) = waiting.front() {
            if queue.len() >= storage {
                break;
            }
            waiting.pop_front();
            queue.push_back((i, dep[i].max(t) + ftt));
        }
        k += 1;
    }
    out
}

/// Carrefour isole de t2 a (voies, phi) sur les deux approches, aval a `down` voies (meme chemin
/// de surcharge que le CLI).
fn iso_net(lanes: u32, phi: f64, down: u32, tag: &str) -> Network {
    let mut net = isolated_net();
    let l = Some(lanes as i32);
    apply_file(
        &mut net,
        tag,
        &[
            (0, l, Some(phi)),
            (1, l, Some(phi)),
            (2, Some(down as i32), None),
            (3, Some(down as i32), None),
        ],
    );
    net
}

/// Arrivees de Poisson par approche (meme generateur que t2), taux `rates` (veh/s).
fn arrivals(rates: [f64; 2], t1: f64, seed: u64) -> Vec<Trip> {
    let mut rng = ChaCha8Rng::seed_from_u64(seed);
    let mut trips = Vec::new();
    for (k, r) in rates.iter().enumerate() {
        for t in poisson_arrivals(*r, 0.0, t1, &mut rng) {
            trips.push(Trip {
                origin: k,
                dest: k + 2,
                depart_s: t,
            });
        }
    }
    trips.sort_by(|a, b| a.depart_s.total_cmp(&b.depart_s));
    trips
}

fn engine_run(
    net: &Network,
    p: &Params,
    plan: &Plan,
    trips: &[Trip],
    end_s: f64,
    seed: u64,
    bin: f64,
) -> twin_core::sim::SimOutput {
    let consts = EdgeConsts::new(net, p);
    let routes = shortest_routes(net, trips, &free_flow_costs(net, &consts));
    let signals = SignalTable::from_plans(4, vec![plan.clone()]).unwrap();
    let sc = Scenario {
        net,
        params: p,
        signals: &signals,
        trips,
        routes: &routes,
    };
    let cfg = SimConfig {
        start_s: 0.0,
        end_s,
        max_drain_s: 4.0 * 3600.0,
        no_block_box: false,
    };
    Sim::new(sc, cfg, seed)
        .unwrap()
        .collect_bins(bin)
        .unwrap()
        .run()
}

/// Comparaison moteur / reference pour un cas : (retard moyen moteur, retard moyen reference,
/// ecart max par vehicule, debits egaux, premier desaccord).
struct Cmp {
    d_eng: f64,
    d_ref: f64,
    max_dev: f64,
    flows_equal: bool,
    first: Option<String>,
}

fn compare(phi: f64, y: [f64; 2], cycle: f64, seed: u64, net: &Network, p: &Params) -> Cmp {
    let s = p.sat_flow_vps_per_lane() * phi;
    let trips = arrivals([y[0] * s, y[1] * s], W_END, seed);
    let plan = webster_plan(
        2,
        vec![vec![0], vec![1]],
        &y,
        Some(cycle),
        &p.signals,
        PlanSource::Test,
    )
    .unwrap();
    assert!((plan.cycle_s - cycle).abs() < 1e-9);
    let out = engine_run(net, p, &plan, &trips, W_END, seed, 3600.0);
    let ftt = L_APPROACH / V_MPS + L_DOWN / V_MPS;
    let (mut se, mut sr, mut n) = (0.0, 0.0, 0u64);
    let mut max_dev = 0.0f64;
    let mut first = None;
    let mut flows_equal = true;
    for k in 0..2 {
        let idx: Vec<usize> = (0..trips.len()).filter(|&i| trips[i].origin == k).collect();
        let dep: Vec<f64> = idx.iter().map(|&i| trips[i].depart_s).collect();
        let r = reference(&dep, Green::of(&plan, k), 1, 1, phi, p);
        for (j, &i) in idx.iter().enumerate() {
            let (ae, ar) = (out.trip_arrival_s[i], r.arrival_s[j]);
            let dev = (ae - ar).abs();
            if bad(dev) {
                max_dev = max_dev.max(if dev.is_nan() { f64::INFINITY } else { dev });
                first.get_or_insert_with(|| {
                    format!(
                        "phi={phi} C={cycle:.3} graine {seed} approche {k} vehicule {j} : depart \
                         {:.6}, arrivee moteur {ae:.9}, reference {ar:.9} (sortie reference au \
                         pas {})",
                        dep[j], r.exit_step[j]
                    )
                });
            } else {
                max_dev = max_dev.max(dev);
            }
            if trips[i].depart_s >= W_WARM {
                se += ae - trips[i].depart_s - ftt;
                sr += ar - trips[i].depart_s - ftt;
                n += 1;
            }
        }
        let hours = out.stats.len().max(r.exits_by_hour.len());
        for h in 0..hours {
            let e = out.stats.get(h).map_or(0, |s| u64::from(s[k].exits));
            let q = r.exits_by_hour.get(h).copied().unwrap_or(0);
            if e != q {
                flows_equal = false;
                first.get_or_insert_with(|| {
                    format!(
                        "phi={phi} C={cycle:.3} graine {seed} approche {k} heure {h} : sorties \
                         moteur {e}, reference {q}"
                    )
                });
            }
        }
    }
    Cmp {
        d_eng: se / n as f64,
        d_ref: sr / n as f64,
        max_dev,
        flows_equal,
        first,
    }
}

/// (b) : retard moyen et debits du moteur = reference independante, a 1e-9 s, pour chaque cycle
/// de la grille et C0, Y in {0,5 ; 0,6 ; 0,7}, phi in {0,15 ; 0,3 ; 1}, 30 graines.
#[test]
fn e1_webster_verite_du_code_reference_independante() {
    let p = params();
    let l_total = 2.0 * p.signals.lost_time_per_phase_s;
    let seeds: Vec<u64> = (1..=30).collect();
    let mut failures = Vec::new();
    for phi in PHIS {
        let net = iso_net(1, phi, 1, &format!("verite{phi}"));
        for big_y in [0.5, 0.6, 0.7] {
            let y = [0.55 * big_y, 0.45 * big_y];
            let c0 = webster_cycle(l_total, big_y);
            let mut grid: Vec<f64> = (15..=60).map(|k| 2.0 * k as f64).collect();
            grid.push(c0);
            let mut worst_mean = 0.0f64;
            let mut worst_veh = 0.0f64;
            let mut curve = Vec::new();
            for &c in &grid {
                let res: Vec<Cmp> = seeds
                    .par_iter()
                    .map(|&sd| compare(phi, y, c, sd, &net, &p))
                    .collect();
                let m = seeds.len() as f64;
                let de: f64 = res.iter().map(|r| r.d_eng).sum::<f64>() / m;
                let dr: f64 = res.iter().map(|r| r.d_ref).sum::<f64>() / m;
                let dev_mean = res
                    .iter()
                    .map(|r| (r.d_eng - r.d_ref).abs())
                    .fold((de - dr).abs(), f64::max);
                worst_mean = worst_mean.max(dev_mean);
                worst_veh = res.iter().map(|r| r.max_dev).fold(worst_veh, f64::max);
                if bad(dev_mean) || res.iter().any(|r| bad(r.max_dev) || !r.flows_equal) {
                    let n_bad = res
                        .iter()
                        .filter(|r| {
                            bad((r.d_eng - r.d_ref).abs()) || bad(r.max_dev) || !r.flows_equal
                        })
                        .count();
                    let first = res.iter().find_map(|r| r.first.clone()).unwrap_or_default();
                    failures.push(format!(
                        "phi={phi} Y={big_y} C={c:.3} : retard moteur {de:.9}, reference \
                         {dr:.9}, ecart {dev_mean:.3e} s ; {n_bad} graines sur 30 en desaccord ; \
                         premier : {first}"
                    ));
                }
                curve.push((c, de, dr));
            }
            let (cm, dm, _) = curve[..grid.len() - 1]
                .iter()
                .copied()
                .min_by(|a, b| a.1.total_cmp(&b.1))
                .unwrap();
            let d0 = curve[grid.len() - 1].1;
            eprintln!(
                "[E1 verite] phi={phi} Y={big_y} : C0={c0:.2} s retard moteur(C0)={d0:.4} s, \
                 minimum moteur {dm:.4} s a C={cm} s ; ecart max moteur-reference : moyenne \
                 {worst_mean:.3e} s, vehicule {worst_veh:.3e} s"
            );
            let pts: Vec<String> = curve
                .iter()
                .map(|(c, d, _)| format!("{c:.2}:{d:.4}"))
                .collect();
            eprintln!(
                "[E1 verite] phi={phi} Y={big_y} courbe moteur (C:retard) {}",
                pts.join(" ")
            );
        }
    }
    assert!(
        failures.is_empty(),
        "{} cas en desaccord (tolerance {TOL} s) :\n{}",
        failures.len(),
        failures.join("\n")
    );
}

/// (c) : debit au feu sature compte sur un nombre entier de cycles (60 cycles de 60 s, fenetre
/// [3 600, 7 200) s commencant et finissant au rouge de l'approche). Critere ecrit avant le
/// passage : egalite avec la reference (au vehicule pres, tolerance 1e-9) et
/// |sorties - N s g| < 1 vehicule (la tete est toujours prete, le plafond ne lie pas, le credit
/// aux deux bornes est un reliquat dans [0, 1)).
#[test]
fn e1_debit_sature_sur_un_nombre_entier_de_cycles() {
    let p = params();
    let plan = Plan::from_greens(
        2,
        vec![vec![0], vec![1]],
        &[25.0, 25.0],
        0.0,
        &p.signals,
        PlanSource::Test,
    )
    .unwrap();
    let c = plan.cycle_s;
    assert_eq!(c, 60.0);
    let g = plan.effective_green(0);
    let (c_from, c_to) = (60u64, 120u64); // cycles [60, 120) : t in [3 600, 7 200) s
    let n_cyc = (c_to - c_from) as f64;
    for lanes in [1u32, 2] {
        for phi in PHIS {
            let net = iso_net(lanes, phi, 3, &format!("satcyc{lanes}_{phi}"));
            let s = p.sat_flow_vps_per_lane() * f64::from(lanes) * phi;
            let trips = arrivals([2.0 * s, 0.0], 7200.0, 3);
            let out = engine_run(&net, &p, &plan, &trips, 7200.0, 3, c);
            let bins = out.bins.as_ref().unwrap();
            assert_eq!(bins.first_bin, 0);
            let q_eng: u64 = (c_from..c_to)
                .map(|b| u64::from(bins.exits[b as usize][0]))
                .sum();
            let dep: Vec<f64> = trips.iter().map(|t| t.depart_s).collect();
            let r = reference(&dep, Green::of(&plan, 0), lanes, 3, phi, &p);
            let q_ref = r
                .exit_step
                .iter()
                .filter(|&&k| {
                    let b = ((k as f64 * p.engine.dt_s) / c).floor() as u64;
                    (c_from..c_to).contains(&b)
                })
                .count() as u64;
            let expected = n_cyc * s * g;
            let err = q_eng as f64 - expected;
            eprintln!(
                "[E1 debit entier] voies={lanes} phi={phi} : {n_cyc} cycles, sorties moteur \
                 {q_eng}, reference {q_ref}, N s g = {expected:.4} (ecart {err:+.4} veh, \
                 {:+.4} %)",
                100.0 * err / expected
            );
            assert!(
                (q_eng as f64 - q_ref as f64).abs() <= TOL,
                "voies={lanes} phi={phi} : moteur {q_eng} != reference {q_ref}"
            );
            assert!(
                err.abs() < 1.0,
                "voies={lanes} phi={phi} : {q_eng} contre N s g = {expected:.4}"
            );
        }
    }
}

/// MOTEUR-R1 (V3_moteur_validation_v2 § 5, point 1) : aucun vehicule ne quitte une arete a feux
/// pendant un pas ou sa part de vert vaut f <= EPS, sur la grille du test (b) (phi, Y, cycles de
/// 30 a 120 s et C0, 30 graines). Sorties par pas lues dans les releves du moteur (pas de 1 s).
#[test]
fn e1_aucun_depart_d_une_arete_a_feux_quand_f_sous_eps() {
    let p = params();
    let dt = p.engine.dt_s;
    let l_total = 2.0 * p.signals.lost_time_per_phase_s;
    let seeds: Vec<u64> = (1..=30).collect();
    let mut total = 0u64;
    let mut at_red = 0u64;
    for phi in PHIS {
        let net = iso_net(1, phi, 1, &format!("rouge{phi}"));
        let s = p.sat_flow_vps_per_lane() * phi;
        for big_y in [0.5, 0.6, 0.7] {
            let y = [0.55 * big_y, 0.45 * big_y];
            let mut grid: Vec<f64> = (15..=60).map(|k| 2.0 * k as f64).collect();
            grid.push(webster_cycle(l_total, big_y));
            for &c in &grid {
                let plan = webster_plan(
                    2,
                    vec![vec![0], vec![1]],
                    &y,
                    Some(c),
                    &p.signals,
                    PlanSource::Test,
                )
                .unwrap();
                let (n, r) = seeds
                    .par_iter()
                    .map(|&sd| {
                        let trips = arrivals([y[0] * s, y[1] * s], W_END, sd);
                        let out = engine_run(&net, &p, &plan, &trips, W_END, sd, dt);
                        let bins = out.bins.as_ref().unwrap();
                        assert_eq!(bins.first_bin, 0);
                        let (mut n, mut r) = (0u64, 0u64);
                        for (k, ex) in bins.exits.iter().enumerate() {
                            let t = k as f64 * dt;
                            for (e, &x) in ex.iter().enumerate().take(2) {
                                let q = u64::from(x);
                                n += q;
                                if plan.green_fraction(e, t, dt) <= 1e-9 {
                                    r += q;
                                }
                            }
                        }
                        (n, r)
                    })
                    .reduce(|| (0, 0), |a, b| (a.0 + b.0, a.1 + b.1));
                total += n;
                at_red += r;
            }
        }
    }
    eprintln!("[MOTEUR-R1] departs des approches a feux : {total}, dont avec f <= 1e-9 : {at_red}");
    assert!(total > 7_000_000);
    assert_eq!(at_red, 0, "{at_red} departs avec f <= EPS");
}
