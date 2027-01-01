//! E2 (protocole v3, S10_protocole_go_v3_v2 § 4.3 et § 9 ; S10_validation_v1, remarque sur
//! `ExitCaps`) : `--exit-caps` (edge_id, hour, plafond uvp/h) en mode `--border-flows`, par
//! `Sim::with_exit_caps`, avec lambda_e = part des passages injectes sur e qui se terminent sur e.
//!
//! Tests de verite (chaine du CLI : `border::prepare`, `exit_caps::passages`, `exit_caps::build`,
//! `Sim::with_exit_signal` puis `with_exit_caps`) :
//! 1. Corridor : sorties de l'heure de l'arete de sortie = min(capacite, lambda x plafond) a
//!    <= 1 vehicule par heure (lambda = 1, plafond sous, au-dessus de la capacite, nul).
//! 2. Plafond < arrivee : l'arete de sortie se remplit a t = stock / (arrivee - plafond) a
//!    +-1 pas, puis son debit d'entree (sortie de l'arete amont) tombe au plafond ; l'arete amont
//!    se remplit a son tour selon la meme loi. « stock » = place libre de l'arete a l'instant ou
//!    le plafond commence a s'appliquer (premiere sortie au plafond pour l'arete de sortie ;
//!    instant ou l'arete aval est pleine pour l'arete amont) : vitesses de 50 km/h, le temps de
//!    parcours a vide n'est pas neglige.
//! 3. Cas lambda_e < 1 explicite sur une arete `entree_sortie` (la moitie des troncons la
//!    traverse et continue dans le secteur) : lambda = 0,5, fins de l'heure = min(C, lambda x P)
//!    a <= 1 vehicule, debit total de l'arete = P.
//!    Plus : plafond tres grand = bordure S2 sans l'option, au bit pres ; conservation et
//!    invariants a chaque pas ; invariance 1 / 20 fils, option active ; fichier refuse si invalide.

use arrow::array::{ArrayRef, Float64Array, Int32Array, Int64Array};
use arrow::datatypes::{DataType, Field, Schema};
use arrow::record_batch::RecordBatch;
use rayon::prelude::*;
use std::collections::{BTreeMap, HashMap};
use std::path::PathBuf;
use std::sync::Arc;
use twin_core::border::{prepare, BorderFlows, Prepared, Roles, LOOKBACK_S};
use twin_core::demand::{synthetic_trips, Trip};
use twin_core::exit_caps::{build, passages, CapRow, ExitCapsFile};
use twin_core::network::{Edge, EdgeConsts, Network};
use twin_core::output::{parquet_bytes, write_parquet};
use twin_core::params::Params;
use twin_core::routing::{routing_costs, shortest_routes, Routes};
use twin_core::signals::SignalTable;
use twin_core::sim::{Sim, SimConfig, SimOutput};

fn params() -> Params {
    Params::from_json_str(include_str!("data/params_v1.json")).unwrap()
}

const H0: f64 = 8.0 * 3600.0;

fn cfg(hours: f64, drain_h: f64) -> SimConfig {
    SimConfig {
        start_s: H0,
        end_s: H0 + hours * 3600.0,
        max_drain_s: drain_h * 3600.0,
        no_block_box: false,
    }
}

/// Dossier temporaire unique (tests et fils paralleles : compteur atomique).
fn tmpdir(tag: &str) -> PathBuf {
    static N: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
    let k = N.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    let d = std::env::temp_dir().join(format!("pt_e2_{tag}_{}_{k}", std::process::id()));
    std::fs::create_dir_all(&d).unwrap();
    d
}

/// Ecrit puis relit un fichier de plafonds (chemin de production).
fn caps_file(net: &Network, exit: &[bool], rows: &[(i32, i64, f64)]) -> ExitCapsFile {
    let d = tmpdir("caps");
    let p = d.join("caps.parquet");
    write_caps(&p, rows);
    let f = ExitCapsFile::read(&p, net, exit);
    std::fs::remove_dir_all(&d).unwrap();
    f.unwrap()
}

fn write_caps(p: &std::path::Path, rows: &[(i32, i64, f64)]) {
    let schema = Arc::new(Schema::new(vec![
        Field::new("edge_id", DataType::Int32, false),
        Field::new("hour", DataType::Int64, false),
        Field::new("plafond_uvp_h", DataType::Float64, false),
    ]));
    let cols: Vec<ArrayRef> = vec![
        Arc::new(Int32Array::from(
            rows.iter().map(|r| r.0).collect::<Vec<_>>(),
        )),
        Arc::new(Int64Array::from(
            rows.iter().map(|r| r.1).collect::<Vec<_>>(),
        )),
        Arc::new(Float64Array::from(
            rows.iter().map(|r| r.2).collect::<Vec<_>>(),
        )),
    ];
    let b = RecordBatch::try_new(schema, cols).unwrap();
    write_parquet(std::fs::File::create(p).unwrap(), &b).unwrap();
}

/// Monde de test : reseau parent, aretes gardees, demande et itineraires de Paris « entier ».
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

impl World {
    fn new(net: Network, keep: Vec<bool>, trips: Vec<Trip>, signals: Option<SignalTable>) -> Self {
        let params = params();
        let signals = signals.unwrap_or_else(|| SignalTable::none(net.edges.len()));
        let consts = EdgeConsts::new(&net, &params);
        let cost = routing_costs(&net, &consts, &signals);
        let routes = shortest_routes(&net, &trips, &cost);
        assert!(routes.trip_route.iter().all(Option::is_some));
        let roles = Roles::topological(&net, &keep).unwrap();
        Self {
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
}

/// Resultat d'une chaine `--border-flows` (+ `--exit-caps`).
struct Run {
    pr: Prepared,
    out: SimOutput,
    rows: Vec<CapRow>,
    bytes: Vec<u8>,
    edge_map: Vec<Option<usize>>,
}

/// Chaine du CLI : sous-reseau, bordure (toutes entrees a priori sauf `flows`), plafonds x
/// lambda si `caps`, simulation pas a pas (`probe` apres chaque pas ; conservation et
/// invariants controles si `check`).
fn border_run(
    w: &World,
    flows: &BorderFlows,
    caps: Option<&ExitCapsFile>,
    cfg: SimConfig,
    seed: u64,
    check: bool,
    mut probe: impl FnMut(f64, &Sim),
) -> Run {
    let (sub, emap, nmap) = w.net.subnetwork(&w.keep).unwrap();
    let sig = w.signals.restrict(&emap, &nmap, sub.edges.len()).unwrap();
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
        flows,
        &cap,
        cfg.start_s,
        cfg.end_s,
        seed,
    )
    .unwrap();
    let sc = twin_core::sim::Scenario {
        net: &sub,
        params: &w.params,
        signals: &sig,
        trips: &pr.trips,
        routes: &pr.routes,
    };
    let mut sim = Sim::new(sc, cfg, seed)
        .unwrap()
        .with_exit_signal(pr.exit_mask.clone())
        .unwrap();
    let mut rows = Vec::new();
    if let Some(f) = caps {
        let lam = passages(&pr.routes, sub.edges.len()).unwrap();
        let (c, r) = build(
            f,
            &w.net,
            &emap,
            &lam,
            cfg.start_s,
            cfg.end_s,
            cfg.max_drain_s,
        )
        .unwrap();
        rows = r;
        sim = sim.with_exit_caps(c).unwrap();
    }
    let mut steps = 0u64;
    while sim.time() < cfg.end_s + cfg.max_drain_s {
        let t = sim.time();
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
        probe(t, &sim);
    }
    let out = sim.finish();
    let sub_consts = EdgeConsts::new(&sub, &w.params);
    let bytes = parquet_bytes(&sub, &sub_consts, std::slice::from_ref(&out)).unwrap();
    Run {
        pr,
        out,
        rows,
        bytes,
        edge_map: emap,
    }
}

fn no_obs() -> BorderFlows {
    BorderFlows::new(HashMap::new(), None).unwrap()
}

/// Arete de test (vitesse 50 km/h).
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

/// Corridor e0 (hors secteur) -> e1 (entree) -> e2 (interieure) -> e3 (sortie) -> e4 (hors
/// secteur) ; arrivees deterministes a `a_vph` sur e0 depuis H0 - LOOKBACK_S.
fn corridor(lanes: [u32; 5], lens: [f64; 5], a_vph: f64, hours: f64) -> World {
    let edges: Vec<Edge> = (0..5)
        .map(|i| edge(i as i32, i, i + 1, lens[i], lanes[i]))
        .collect();
    let xy = (0..6).map(|i| (i as f64 * 500.0, 0.0)).collect();
    let net = Network::new((0..6).collect(), xy, vec![false; 6], edges).unwrap();
    let keep = vec![false, true, true, true, false];
    let n = (a_vph * hours) as usize;
    let t0 = H0 - 60.0;
    let trips = (0..n)
        .map(|k| Trip {
            origin: 0,
            dest: 4,
            depart_s: t0 + k as f64 * 3600.0 / a_vph,
        })
        .collect();
    let w = World::new(net, keep, trips, None);
    assert_eq!(
        (0..5).map(|e| w.roles.label(e)).collect::<Vec<_>>(),
        vec!["interieur", "entree", "interieur", "sortie", "interieur"]
            .into_iter()
            .enumerate()
            .map(|(i, l)| if w.keep[i] { l } else { "interieur" })
            .collect::<Vec<_>>()
    );
    w
}

// ------------------------------------------------------------- 1. min(capacite, lambda x P)

#[test]
fn e2_sorties_de_l_heure_min_capacite_plafond() {
    let s0 = params().sat_flow_vps_per_lane() * 3600.0;
    // (plafond, arrivee) : plafond sous la capacite, au-dessus, nul, et arrivee sous le plafond.
    for (plafond, a) in [
        (900.0, 1500.0),
        (2500.0, 2400.0),
        (0.0, 600.0),
        (1500.0, 1000.0),
        // Taux qui ne divisent pas le pas (reliquat du credit de frontiere).
        (1000.0, 1500.0),
        (1234.5, 2400.0),
    ] {
        let w = corridor([3, 3, 3, 1, 3], [300.0, 300.0, 300.0, 300.0, 300.0], a, 3.0);
        let c = s0; // e3 : une voie, sans feu
        let f = caps_file(
            &w.net,
            &w.roles.exit,
            &[(3, 8, plafond), (3, 9, plafond), (3, 10, plafond)],
        );
        let r = border_run(&w, &no_obs(), Some(&f), cfg(3.0, 0.0), 1, true, |_, _| {});
        let s3 = r.edge_map[3].unwrap();
        assert!(r
            .rows
            .iter()
            .all(|x| x.lambda == 1.0 && x.fins == x.passages));
        let q = f64::from(r.out.stats[1][s3].exits);
        // Arrivee sous le plafond et la capacite : tout ce qui arrive sort.
        let expected = c.min(plafond).min(a);
        let err = (q - expected).abs();
        eprintln!(
            "[E2 min] plafond {plafond} uvp/h, arrivee {a} veh/h, capacite {c} : sorties 9 h \
             {q}, attendu {expected}, ecart {err} {}",
            if err <= 1.0 { "OK" } else { "ECHEC" }
        );
        assert!(err <= 1.0, "plafond {plafond} : {q} contre {expected}");
        if plafond > 0.0 && plafond < c.min(a) {
            assert!(r.out.exit_cap_waits > 0);
        }
    }
}

// ------------------------------------------------------------- 2. remplissage

#[test]
fn e2_remplissage_a_stock_sur_arrivee_moins_plafond() {
    // Cas 1 : a = 3 600 veh/h (1/s), P = 1 800 uvp/h (0,5/s), taux commensurables au pas.
    // Cas 2 et 3, ajoutes apres le cas 1 : taux qui ne divisent pas le pas (P = 1 000 uvp/h),
    // a = 3 600 puis 7 200 veh/h.
    // CORRECTION APRES ECHEC, prescrite par le validator (V3_moteur_validation_v1 § 4) : la
    // tolerance d'origine (+-1 pas sur l'instant de remplissage, fenetre « avant » terminee au
    // remplissage) a echoue sur les cas 2 et 3 (e2 a -1,1 s ; e3 a +1,2 s et 198 entrees sur 200).
    // Mecanisme : comptage net en vehicules entiers (1 vehicule = 1 / (a - P) s) et pas de
    // transition ou l'arete n'a plus ⌈a dt⌉ places. Tolerance en vehicules : |t - t_predit| <=
    // dt + 1 / (a - P) ; fenetre « avant » arretee au dernier pas ou la file <= stockage - ⌈a dt⌉ ;
    // debits a +-1 vehicule (inchanges). Echec d'origine consigne dans DEC-log.
    let mut fails = Vec::new();
    for (a, p, lanes) in [
        (3600.0, 1800.0, 3),
        (3600.0, 1000.0, 3),
        (7200.0, 1000.0, 5),
    ] {
        fails.extend(fill_case(a, p, lanes));
    }
    assert!(fails.is_empty(), "criteres non tenus : {fails:?}");
}

/// `lanes` : voies de e0, e1, e2 (amont de la sortie e3, 2 voies).
fn fill_case(a: f64, p: f64, lanes: u32) -> Vec<String> {
    let w = corridor(
        [lanes, lanes, lanes, 2, 3],
        [300.0, 300.0, 300.0, 750.0, 300.0],
        a,
        3.0,
    );
    let f = caps_file(
        &w.net,
        &w.roles.exit,
        &(8..11).map(|h| (3, h, p)).collect::<Vec<_>>(),
    );
    let dt = params().engine.dt_s;
    // (t, file e2, file e3, arrives) apres chaque pas.
    let mut log: Vec<(f64, usize, usize, u64)> = Vec::new();
    let mut storage = (0usize, 0usize);
    let (_, emap, _) = w.net.subnetwork(&w.keep).unwrap();
    let (s2i, s3i) = (emap[2].unwrap(), emap[3].unwrap());
    let r = border_run(&w, &no_obs(), Some(&f), cfg(2.0, 0.0), 1, true, |t, sim| {
        let st = sim.edge_states();
        storage = (st[s2i].storage, st[s3i].storage);
        log.push((t, st[s2i].queue, st[s3i].queue, sim.arrived()));
    });
    let st2 = (300.0 * f64::from(lanes) / 7.5).floor() as usize;
    assert_eq!(storage, (st2, 200), "stockage : floor(L x voies / 7,5)");
    let (a_s, p_s) = (a / 3600.0, p / 3600.0);
    // Plafond < arrivee : premiere sortie au plafond, place libre de e3 a cet instant.
    let mut fails = Vec::new();
    let tag = format!("a = {a}, P = {p}");
    let i0 = log.iter().position(|x| x.3 >= 1).unwrap();
    let (t0, n0) = (log[i0].0, log[i0].2);
    let pred3 = t0 + (storage.1 - n0) as f64 / (a_s - p_s);
    let i3 = log.iter().position(|x| x.2 >= storage.1).unwrap();
    let t3 = log[i3].0;
    // Diagnostic : entrees et sorties de e3 entre la premiere sortie et le remplissage.
    let inflow = |i: usize, j: usize| -> f64 {
        (log[j].2 as f64 - log[i].2 as f64) + (log[j].3 as f64 - log[i].3 as f64)
    };
    let outflow = |i: usize, j: usize| -> f64 { log[j].3 as f64 - log[i].3 as f64 };
    let tol = dt + 1.0 / (a_s - p_s);
    let ok3 = (t3 - pred3).abs() <= tol;
    eprintln!(
        "[E2 remplissage {tag}] e3 : premiere sortie t0 = {t0}, file {n0}, stock libre {} ; \
         pleine a {t3}, attendu {pred3:.1} (ecart {:.1} s) {} ; entre t0 et t3 : {} entrees \
         (fluide {:.1}), {} sorties (fluide {:.1})",
        storage.1 - n0,
        t3 - pred3,
        if ok3 { "OK" } else { "ECHEC" },
        inflow(i0, i3),
        a_s * (t3 - t0),
        outflow(i0, i3),
        p_s * (t3 - t0)
    );
    if !ok3 {
        fails.push(format!("{tag} : e3 pleine a {t3}, attendu {pred3:.2}"));
    }
    // Puis le debit d'entree de e3 (= sortie de e2) tombe au plafond ; avant, il valait a.
    let (win, pre) = (600usize, 100usize);
    let after = inflow(i3, i3 + win);
    // Fin de la fenetre « avant » : dernier pas ou la file de e3 <= stockage - ⌈a dt⌉.
    let room = (a_s * dt).ceil() as usize;
    let j3 = log[..=i3]
        .iter()
        .rposition(|x| x.2 + room <= storage.1)
        .unwrap();
    let before = inflow(j3 - pre, j3);
    let okq = (before - a_s * pre as f64).abs() <= 1.0 && (after - p_s * win as f64).abs() <= 1.0;
    eprintln!(
        "[E2 remplissage {tag}] entree de e3 : {before} veh sur les {pre} s avant (attendu {}), \
         {after} veh sur les {win} s apres (attendu {:.2}) {}",
        a_s * pre as f64,
        p_s * win as f64,
        if okq { "OK" } else { "ECHEC" }
    );
    if !okq {
        fails.push(format!("{tag} : debits {before} / {after}"));
    }
    // L'arete amont e2 se remplit ensuite selon la meme loi, depuis l'instant ou e3 est pleine.
    let m2 = log[i3].1;
    let pred2 = t3 + (storage.0 - m2) as f64 / (a_s - p_s);
    let i2 = log.iter().position(|x| x.1 >= storage.0).unwrap();
    let t2 = log[i2].0;
    let ok2 = (t2 - pred2).abs() <= tol;
    eprintln!(
        "[E2 remplissage {tag}] e2 : file {m2} quand e3 est pleine ; pleine a {t2}, attendu \
         {pred2:.1} (ecart {:.1} s) {} ; entre t3 et t2 : {} sorties de e3 (fluide {:.1})",
        t2 - pred2,
        if ok2 { "OK" } else { "ECHEC" },
        outflow(i3, i2),
        p_s * (t2 - t3)
    );
    if !ok2 {
        fails.push(format!("{tag} : e2 pleine a {t2}, attendu {pred2:.2}"));
    }
    assert_eq!(r.out.stuck_total, 0);
    fails
}

// ------------------------------------------------------------- 3. lambda < 1, entree_sortie

/// 0 -e0-> 1 -X-> 2 ; 2 -Z-> 4 (hors secteur) ; 2 -Y-> 3 -W-> 5 (hors secteur).
/// Gardees : X (entree_sortie), Y (sortie). Trajets alternes e0 -> Z (finissent sur X) et
/// e0 -> W (traversent X puis Y).
fn fourche(a_vph: f64, hours: f64) -> (World, usize, usize) {
    let edges = vec![
        edge(0, 0, 1, 300.0, 3),
        edge(1, 1, 2, 300.0, 2),
        edge(2, 2, 4, 300.0, 3),
        edge(3, 2, 3, 600.0, 3),
        edge(4, 3, 5, 300.0, 3),
    ];
    let xy = vec![
        (0.0, 0.0),
        (300.0, 0.0),
        (600.0, 0.0),
        (1200.0, 0.0),
        (600.0, 300.0),
        (1500.0, 0.0),
    ];
    let net = Network::new((0..6).collect(), xy, vec![false; 6], edges).unwrap();
    let keep = vec![false, true, false, true, false];
    let n = (a_vph * hours) as usize;
    let trips = (0..n)
        .map(|k| Trip {
            origin: 0,
            dest: if k % 2 == 0 { 2 } else { 4 },
            depart_s: H0 - 60.0 + k as f64 * 3600.0 / a_vph,
        })
        .collect();
    let w = World::new(net, keep, trips, None);
    assert_eq!(w.roles.label(1), "entree_sortie");
    assert_eq!(w.roles.label(3), "sortie");
    (w, 1, 3)
}

#[test]
fn e2_lambda_inferieur_a_1_sur_entree_sortie() {
    let (a, p) = (3600.0, 1200.0);
    let (w, x, _) = fourche(a, 3.0);
    let s0 = params().sat_flow_vps_per_lane() * 3600.0;
    let c = 2.0 * s0; // X : 2 voies, sans feu
    let f = caps_file(
        &w.net,
        &w.roles.exit,
        &(8..11).map(|h| (1, h, p)).collect::<Vec<_>>(),
    );
    let r = border_run(&w, &no_obs(), Some(&f), cfg(3.0, 0.0), 1, true, |_, _| {});
    let sx = r.edge_map[x].unwrap();
    let row = r.rows.iter().find(|r| r.hour == 9).unwrap();
    assert_eq!(row.edge_id, 1);
    // Trajets alternes : la moitie des passages finit sur X (a un troncon pres, nombre impair).
    assert!(
        row.passages.abs_diff(2 * row.fins) <= 1,
        "{} / {}",
        row.fins,
        row.passages
    );
    assert_eq!(row.lambda, row.fins as f64 / row.passages as f64);
    assert!((row.lambda - 0.5).abs() < 1e-3);
    assert_eq!(row.taux_vph, row.lambda * p);
    // Fins d'itineraire sur X pendant l'heure de 9 h.
    let ends_x: Vec<bool> =
        r.pr.trips
            .iter()
            .zip(&r.pr.routes.trip_route)
            .map(|(_, k)| r.pr.routes.paths[k.unwrap() as usize].last() == Some(&(sx as u32)))
            .collect();
    let h1 = (H0 + 3600.0, H0 + 7200.0);
    let fins = r
        .out
        .trip_arrival_s
        .iter()
        .zip(&ends_x)
        .filter(|(t, &e)| e && **t >= h1.0 && **t < h1.1)
        .count() as f64;
    let total = f64::from(r.out.stats[1][sx].exits);
    let expected = c.min(row.lambda * p);
    eprintln!(
        "[E2 lambda] X entree_sortie : lambda {} ({} fins / {} passages), fins 9 h {fins} \
         (attendu min(C = {c}, lambda x P = {}) = {expected}), debit total {total} (P = {p})",
        row.lambda,
        row.fins,
        row.passages,
        row.lambda * p
    );
    assert!(
        (fins - expected).abs() <= 1.0,
        "fins {fins} contre {expected}"
    );
    assert!(
        (total - p).abs() <= 1.0,
        "debit total {total} contre P = {p}"
    );
    // Sans lambda (plafond brut applique aux seules fins), le debit total depasserait P.
    let mut raw = ExitCapsFile::new(f.caps.clone(), &w.roles.exit).unwrap();
    for v in raw.caps.values_mut() {
        *v /= row.lambda;
    }
    let r2 = border_run(
        &w,
        &no_obs(),
        Some(&raw),
        cfg(3.0, 0.0),
        1,
        false,
        |_, _| {},
    );
    let total2 = f64::from(r2.out.stats[1][sx].exits);
    eprintln!("[E2 lambda] sans correction lambda : debit total {total2} (contre P = {p})");
    assert!(total2 > p + 100.0);
}

// ------------------------------------------------------------- grille : identite, fils

fn grid_world(n_trips: usize, hours: f64) -> World {
    let net = Network::grid(7, 7, 200.0, 1, 50.0, "secondary", true).unwrap();
    let params = params();
    let signals = SignalTable::reconstruct(&net, &params).unwrap();
    let inside = |(x, y): (f64, f64)| (400.0..=800.0).contains(&x) && (400.0..=800.0).contains(&y);
    let keep: Vec<bool> = net
        .edges
        .iter()
        .map(|e| inside(net.node_xy[e.from]) || inside(net.node_xy[e.to]))
        .collect();
    let trips = synthetic_trips(&net, n_trips, H0 - LOOKBACK_S, H0 + hours * 3600.0, &[], 11);
    World::new(net, keep, trips, Some(signals))
}

/// Plafonds de toutes les sorties, heures 8 a 11 : `frac` x capacite.
fn grid_caps(w: &World, frac: f64) -> ExitCapsFile {
    let consts = EdgeConsts::new(&w.net, &w.params);
    let mut m = BTreeMap::new();
    for e in (0..w.net.edges.len()).filter(|&e| w.roles.exit[e]) {
        for h in 8..12 {
            m.insert((e, h), frac * consts.cap_vps[e] * 3600.0);
        }
    }
    ExitCapsFile::new(m, &w.roles.exit).unwrap()
}

#[test]
fn e2_plafond_tres_grand_identique_a_la_bordure_sans_option() {
    let w = grid_world(5000, 2.0);
    let big = grid_caps(&w, 1e6);
    for seed in [1u64, 2] {
        let a = border_run(&w, &no_obs(), None, cfg(2.0, 2.0), seed, false, |_, _| {});
        let b = border_run(
            &w,
            &no_obs(),
            Some(&big),
            cfg(2.0, 2.0),
            seed,
            false,
            |_, _| {},
        );
        assert_eq!(a.bytes, b.bytes, "graine {seed} : empreinte differente");
        assert_eq!(b.out.exit_cap_waits, 0);
    }
}

#[test]
fn e2_conservation_et_invariance_au_nombre_de_fils_option_active() {
    let w = grid_world(6000, 2.0);
    let caps = grid_caps(&w, 0.2);
    // Cas lambda < 1 present sur la grille ? (sorties traversees) : bilan seulement.
    let r = border_run(
        &w,
        &no_obs(),
        Some(&caps),
        cfg(2.0, 2.0),
        1,
        true,
        |_, _| {},
    );
    let below = r.rows.iter().filter(|x| x.lambda < 1.0).count();
    eprintln!(
        "[E2 grille] {} arete-heures plafonnees, {below} a lambda < 1, attentes {}",
        r.rows.len(),
        r.out.exit_cap_waits
    );
    assert!(r.out.exit_cap_waits > 0);
    let chain = || -> Vec<Vec<u8>> {
        [1u64, 2, 3, 4]
            .par_iter()
            .map(|&s| {
                border_run(
                    &w,
                    &no_obs(),
                    Some(&caps),
                    cfg(2.0, 2.0),
                    s,
                    false,
                    |_, _| {},
                )
                .bytes
            })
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
    assert_eq!(a, b, "sorties differentes a 1 et 20 fils, plafonds actifs");
    let none = border_run(&w, &no_obs(), None, cfg(2.0, 2.0), 1, false, |_, _| {});
    assert_ne!(a[0], none.bytes, "l'option doit changer les sorties");
}

// ------------------------------------------------------------- fichier et heures couvertes

#[test]
fn e2_fichier_refuse_si_invalide_et_heures_couvertes() {
    let w = corridor([3, 3, 3, 1, 3], [300.0; 5], 600.0, 1.0);
    let d = tmpdir("bad");
    let p = d.join("c.parquet");
    let read = |rows: &[(i32, i64, f64)]| {
        write_caps(&p, rows);
        ExitCapsFile::read(&p, &w.net, &w.roles.exit)
    };
    assert!(read(&[(2, 8, 100.0)]).is_err(), "arete interieure");
    assert!(read(&[(1, 8, 100.0)]).is_err(), "arete d'entree");
    assert!(read(&[(99, 8, 100.0)]).is_err(), "arete inconnue");
    assert!(read(&[(3, 8, 1.0), (3, 8, 2.0)]).is_err(), "doublon");
    assert!(read(&[(3, 24, 1.0)]).is_err(), "heure 24");
    assert!(read(&[(3, 8, -1.0)]).is_err(), "negatif");
    assert!(read(&[(3, 8, f64::NAN)]).is_err(), "NaN");
    assert!(read(&[]).is_err(), "vide");
    std::fs::remove_dir_all(&d).unwrap();
    let (sub, emap, _) = w.net.subnetwork(&w.keep).unwrap();
    let lam = vec![Default::default(); sub.edges.len()];
    let f = |rows: &[(i32, i64, f64)]| caps_file(&w.net, &w.roles.exit, rows);
    // Heure de la fenetre absente : erreur.
    let c = cfg(2.0, 1.0);
    assert!(build(
        &f(&[(3, 8, 1.0)]),
        &w.net,
        &emap,
        &lam,
        c.start_s,
        c.end_s,
        c.max_drain_s
    )
    .is_err());
    // Fenetre couverte, vidange absente : plafond sur 8-9 h seulement.
    let (caps, rows) = build(
        &f(&[(3, 8, 1.0), (3, 9, 2.0)]),
        &w.net,
        &emap,
        &lam,
        c.start_s,
        c.end_s,
        c.max_drain_s,
    )
    .unwrap();
    assert_eq!(caps.first_hour, 8);
    assert_eq!(caps.rate_vph[emap[3].unwrap()], Some(vec![1.0, 2.0]));
    assert_eq!(rows.len(), 2);
    // Vidange couverte : 10 h prise, 11 h hors vidange ignoree.
    let (caps, _) = build(
        &f(&[(3, 8, 1.0), (3, 9, 2.0), (3, 10, 3.0), (3, 11, 4.0)]),
        &w.net,
        &emap,
        &lam,
        c.start_s,
        c.end_s,
        c.max_drain_s,
    )
    .unwrap();
    assert_eq!(caps.rate_vph[emap[3].unwrap()], Some(vec![1.0, 2.0, 3.0]));
    // Arete sans passage : lambda = 1.
    assert!(rows.iter().all(|r| r.lambda == 1.0 && r.passages == 0));
}
