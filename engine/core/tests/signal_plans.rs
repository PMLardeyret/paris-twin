//! PROGRAMME 2.1 : plans de feux externes etiquetes (reference synthetique) et onde verte.
//!
//! - T1 de la recette (`docs/reports/FEUX_reference_tuteur_v1.md`, § 4) : verite « onde verte »
//!   sur un couloir de 6 feux (signe et convention des decalages) ;
//! - chargeur `read_plans` + `with_external_plans` : aller-retour Parquet et refus explicites ;
//! - avec des plans externes : conservation a chaque pas, determinisme bit a bit, pas de
//!   blocage a demande nominale (memes criteres que les tests de verite 1, 4 et 5).

use arrow::array::{ArrayRef, Float64Array, Int64Array, StringArray};
use arrow::datatypes::{DataType, Field, Schema};
use arrow::record_batch::RecordBatch;
use parquet::arrow::ArrowWriter;
use rand::SeedableRng;
use rand_chacha::ChaCha8Rng;
use rayon::prelude::*;
use std::path::PathBuf;
use std::sync::Arc;
use twin_core::demand::{poisson_arrivals, synthetic_trips, Trip};
use twin_core::network::{EdgeConsts, Network};
use twin_core::output::parquet_bytes;
use twin_core::params::Params;
use twin_core::routing::{routing_costs, shortest_routes, Routes};
use twin_core::signals::{
    read_plans, split_two_phases, wave_offset, Plan, PlanSource, SignalTable,
};
use twin_core::sim::{run_one, run_seeds, Scenario, Sim, SimConfig, SimOutput};

fn params() -> Params {
    Params::from_json_str(include_str!("data/params_v1.json")).unwrap()
}

const PEAK: SimConfig = SimConfig {
    start_s: 8.0 * 3600.0,
    end_s: 9.0 * 3600.0,
    max_drain_s: 3600.0,
    no_block_box: false,
    node_rules: twin_core::sim::NodeRules::OFF,
};

// ------------------------------------------------------------------ T1 : onde verte

const SPACING_M: f64 = 125.0;
const SPEED_KMH: f64 = 30.0;
const N_SIG: usize = 6;

/// Couloir a sens unique : arete 0 (origine) -> feu 1 -> arete 1 -> ... -> feu 6 -> arete 6
/// (destination). Cycle 90 s : phase 0 = l'axe, vert affiche 45 s ; phase 1 = pietonne, 35 s
/// (45 + 35 + 2 x (jaune + rouge integral) = 90 s avec les parametres de la fixture).
/// `sign` : +1 onde de la recette, 0 decalages nuls, -1 signe inverse.
fn corridor_delays(sign: f64, seed: u64) -> (Vec<f64>, u64) {
    let p = params();
    let sig = &p.signals;
    let net = Network::corridor(&[(SPACING_M, 1, SPEED_KMH, 1.0); N_SIG + 1]).unwrap();
    let tt = SPACING_M / (SPEED_KMH / 3.6);
    let mut plans = Vec::new();
    for k in 1..=N_SIG {
        let mut pl = Plan::from_greens(
            k,
            vec![vec![k - 1], vec![]],
            &[45.0, 35.0],
            0.0,
            sig,
            PlanSource::ReferenceA,
        )
        .unwrap();
        assert!((pl.cycle_s - 90.0).abs() < 1e-9);
        // Debut de vert effectif de la phase de l'axe au feu k = ancre (feu 1) + parcours.
        let t_green = sign * (k - 1) as f64 * tt;
        pl.offset_s = wave_offset(t_green, pl.phases[0].eff_start_s, pl.cycle_s);
        plans.push(pl);
    }
    let signals = SignalTable::from_plans(net.edges.len(), plans).unwrap();
    let mut rng = ChaCha8Rng::seed_from_u64(seed);
    // 400 veh/h, sous la capacite au feu (1 800 x 45 / 90 = 900 veh/h).
    let trips: Vec<Trip> = poisson_arrivals(400.0 / 3600.0, 0.0, 3600.0, &mut rng)
        .into_iter()
        .map(|t| Trip {
            origin: 0,
            dest: N_SIG,
            depart_s: t,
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
        end_s: 3600.0,
        max_drain_s: 1800.0,
        no_block_box: false,
        node_rules: twin_core::sim::NodeRules::OFF,
    };
    let out = run_one(sc, cfg, seed).unwrap();
    assert_eq!(out.arrived, out.departed);
    // Retard moyen par vehicule a l'approche de chaque feu (aretes 0..5 = feux 1..6).
    let delays = (0..N_SIG)
        .map(|e| {
            let (lost, n) = out.stats.iter().fold((0.0, 0u64), |(l, n), h| {
                (l + h[e].lost_s, n + u64::from(h[e].exits))
            });
            lost / n as f64
        })
        .collect();
    (delays, out.departed)
}

#[test]
fn t1_onde_verte_convention_des_decalages() {
    let p = params();
    let dt = p.engine.dt_s;
    let (wave, n) = corridor_delays(1.0, 3);
    let (zero, _) = corridor_delays(0.0, 3);
    let (inv, _) = corridor_delays(-1.0, 3);
    eprintln!("[onde] {n} vehicules ; retard moyen par feu (s)\n  onde    {wave:.2?}\n  nuls    {zero:.2?}\n  inverse {inv:.2?}");
    // Feu 1 : arrivees de Poisson, retard positif quel que soit le decalage (meme feu, meme
    // demande, meme graine : identique dans les trois cas).
    assert!(wave[0] > 5.0);
    assert!((wave[0] - zero[0]).abs() < 1e-9 && (wave[0] - inv[0]).abs() < 1e-9);
    // Feux 2 a 6 : avec la recette, retard nul a un pas de temps pres.
    for (k, d) in wave.iter().enumerate().skip(1) {
        assert!(
            d.abs() <= dt,
            "onde : feu {} retard {d:.3} s > un pas",
            k + 1
        );
    }
    // Calcul a la main, decalages nuls : le peloton sort du feu 1 sur [5 ; 50[ s du cycle
    // (vert effectif) et arrive au feu 2 sur [20 ; 65[ ; la queue [50 ; 65[ (1/3 du vert)
    // attend le vert suivant (95 s). Le retard moyen au feu 2 est donc nettement positif ;
    // signe inverse : de meme. Seuil : 5 pas de temps.
    for (nom, d) in [("nuls", &zero), ("inverse", &inv)] {
        let tot: f64 = d[1..].iter().sum();
        assert!(
            tot > 5.0 * dt,
            "{nom} : retard cumule aux feux 2-6 = {tot:.2} s, l'onde ne serait pas testee"
        );
        assert!(d[1] > 5.0 * dt, "{nom} : retard au feu 2 = {:.2} s", d[1]);
    }
}

#[test]
fn wave_offset_convention() {
    // Phase 0 a vert effectif a partir de 5 s du cycle ; on veut ce vert a t = 15 s.
    let o = wave_offset(15.0, 5.0, 90.0);
    assert!((o - 10.0).abs() < 1e-12);
    // Ancre : vert a t = 0 -> decalage = cycle - debut de vert effectif.
    assert!((wave_offset(0.0, 5.0, 90.0) - 85.0).abs() < 1e-12);
    // Modulo le cycle, toujours dans [0, cycle).
    assert!((wave_offset(185.0, 5.0, 90.0) - 0.0).abs() < 1e-9);
    assert!((wave_offset(-15.0, 5.0, 90.0) - 70.0).abs() < 1e-12);
    let p = params();
    let mut pl = Plan::from_greens(
        0,
        vec![vec![0], vec![]],
        &[45.0, 35.0],
        0.0,
        &p.signals,
        PlanSource::ReferenceA,
    )
    .unwrap();
    pl.offset_s = wave_offset(15.0, pl.phases[0].eff_start_s, pl.cycle_s);
    assert!(!pl.is_green(0, 14.5) && pl.is_green(0, 15.0) && pl.is_green(0, 15.0 + 44.9));
    assert!(!pl.is_green(0, 15.0 + 45.0));
}

// ------------------------------------------------------------------ chargeur Parquet

/// Ligne du fichier de plans (`read_plans`).
#[derive(Clone)]
struct Row {
    node: i64,
    phase: i64,
    edge: Option<i64>,
    green: f64,
    offset: f64,
    cycle: f64,
    source: String,
}

fn write_rows(name: &str, rows: &[Row]) -> PathBuf {
    let dir = PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("signal_plans");
    std::fs::create_dir_all(&dir).unwrap();
    let path = dir.join(format!("{name}.parquet"));
    let schema = Arc::new(Schema::new(vec![
        Field::new("node_id", DataType::Int64, false),
        Field::new("phase", DataType::Int64, false),
        Field::new("edge_id", DataType::Int64, true),
        Field::new("green_s", DataType::Float64, false),
        Field::new("offset_s", DataType::Float64, false),
        Field::new("cycle_s", DataType::Float64, false),
        Field::new("source", DataType::Utf8, false),
    ]));
    let cols: Vec<ArrayRef> = vec![
        Arc::new(Int64Array::from_iter_values(rows.iter().map(|r| r.node))),
        Arc::new(Int64Array::from_iter_values(rows.iter().map(|r| r.phase))),
        Arc::new(rows.iter().map(|r| r.edge).collect::<Int64Array>()),
        Arc::new(Float64Array::from_iter_values(rows.iter().map(|r| r.green))),
        Arc::new(Float64Array::from_iter_values(
            rows.iter().map(|r| r.offset),
        )),
        Arc::new(Float64Array::from_iter_values(rows.iter().map(|r| r.cycle))),
        Arc::new(StringArray::from_iter_values(
            rows.iter().map(|r| r.source.as_str()),
        )),
    ];
    let batch = RecordBatch::try_new(schema.clone(), cols).unwrap();
    let f = std::fs::File::create(&path).unwrap();
    let mut w = ArrowWriter::try_new(f, schema, None).unwrap();
    w.write(&batch).unwrap();
    w.close().unwrap();
    path
}

/// Plans « reference A » synthetiques pour tous les noeuds a feux d'une grille : phases de
/// `split_two_phases`, cycle 90 s (40 + 40 s affiches), onde verte d'ouest en est sur chaque
/// ligne a la vitesse libre (convention `wave_offset`).
fn grid_rows(net: &Network, p: &Params) -> Vec<Row> {
    let inter = p.signals.yellow_s + p.signals.all_red_s;
    let greens = [40.0, 40.0];
    let cycle = greens.iter().sum::<f64>() + 2.0 * inter;
    let eff0 = p.signals.lost_time_per_phase_s;
    let mut rows = Vec::new();
    for node in 0..net.node_ids.len() {
        if !net.signalized[node] || net.in_edges[node].is_empty() {
            continue;
        }
        let groups = split_two_phases(net, node);
        let v = net.edges[net.in_edges[node][0]].free_speed_mps;
        let offset = wave_offset(net.node_xy[node].0 / v, eff0, cycle);
        for (k, g) in groups.iter().enumerate() {
            let mk = |edge| Row {
                node: net.node_ids[node],
                phase: k as i64,
                edge,
                green: greens[k],
                offset,
                cycle,
                source: "reference_synthetique_A".into(),
            };
            if g.is_empty() {
                rows.push(mk(None));
            }
            for &e in g {
                rows.push(mk(Some(i64::from(net.edges[e].id))));
            }
        }
    }
    rows
}

fn grid() -> Network {
    Network::grid(8, 8, 200.0, 1, 50.0, "secondary", true).unwrap()
}

fn load(net: &Network, p: &Params, rows: &[Row], name: &str) -> twin_core::Result<SignalTable> {
    let path = write_rows(name, rows);
    let plans = read_plans(&path, net, &p.signals)?;
    SignalTable::reconstruct(net, p)?.with_external_plans(net, plans)
}

#[test]
fn chargeur_aller_retour_et_etiquettes() {
    let p = params();
    let net = grid();
    let rows = grid_rows(&net, &p);
    let base = SignalTable::reconstruct(&net, &p).unwrap();
    let sig = load(&net, &p, &rows, "ok").unwrap();
    assert_eq!(sig.plans.len(), base.plans.len());
    assert_eq!(
        sig.label_counts(),
        vec![("reference_synthetique_A", base.plans.len())]
    );
    for pl in &sig.plans {
        assert!((pl.cycle_s - 90.0).abs() < 1e-9);
        assert!((pl.effective_green(0) - 40.0).abs() < 1e-9);
        assert!((0.0..90.0).contains(&pl.offset_s));
    }
    // Rattachement arete -> phase identique a celui des plans reconstruits.
    assert_eq!(
        sig.edge_signal
            .iter()
            .map(Option::is_some)
            .collect::<Vec<_>>(),
        base.edge_signal
            .iter()
            .map(Option::is_some)
            .collect::<Vec<_>>()
    );
    // Remplacement partiel : un seul noeud externe, les autres restent `reconstructed`.
    let n0 = rows[0].node;
    let one: Vec<Row> = rows.iter().filter(|r| r.node == n0).cloned().collect();
    let part = load(&net, &p, &one, "un").unwrap();
    let mut lc = part.label_counts();
    lc.sort_unstable();
    assert_eq!(
        lc,
        vec![
            ("reconstructed", base.plans.len() - 1),
            ("reference_synthetique_A", 1)
        ]
    );
}

#[test]
fn chargeur_refus_explicites() {
    let p = params();
    let net = grid();
    let rows = grid_rows(&net, &p);
    let n0 = rows[0].node;
    let first: Vec<Row> = rows.iter().filter(|r| r.node == n0).cloned().collect();
    let err = |name: &str, rs: Vec<Row>| {
        let e = load(&net, &p, &rs, name);
        assert!(e.is_err(), "{name} : erreur attendue");
        format!("{}", e.err().unwrap())
    };
    // Cycle declare different du cycle des verts.
    let mut r = first.clone();
    r.iter_mut().for_each(|x| x.cycle = 91.0);
    assert!(err("cycle", r).contains("cycle"));
    // Une arete entrante non servie.
    let r: Vec<Row> = first.iter().skip(1).cloned().collect();
    err("arete_manquante", r);
    // Vert sous le vert minimal (le cycle reste coherent).
    let mut r = first.clone();
    r.iter_mut().for_each(|x| {
        x.green = if x.phase == 0 { 3.0 } else { 77.0 };
    });
    assert!(err("vert_min", r).contains("vert minimal"));
    // Decalage hors de [0, cycle).
    let mut r = first.clone();
    r.iter_mut().for_each(|x| x.offset = 90.0);
    assert!(err("decalage", r).contains("decalage"));
    // Etiquette inconnue (un plan reconstruit ne se charge pas par fichier).
    let mut r = first.clone();
    r.iter_mut().for_each(|x| x.source = "reconstructed".into());
    assert!(err("etiquette", r).contains("etiquette"));
    // Cycle hors des bornes (verts coherents, 50 + 50 + 10 = 110 s > 90 s).
    let mut r = first.clone();
    r.iter_mut().for_each(|x| {
        x.green = 50.0;
        x.cycle = 110.0;
    });
    assert!(err("bornes", r).contains("bornes"));
    // Noeud sans feu.
    let plain = (0..net.node_ids.len())
        .find(|&n| !net.signalized[n])
        .unwrap();
    let mut r = first.clone();
    let e_in = net.in_edges[plain][0];
    r.truncate(1);
    r[0].node = net.node_ids[plain];
    r[0].edge = Some(i64::from(net.edges[e_in].id));
    r[0].green = 80.0 + 5.0;
    r[0].cycle = 90.0;
    err("sans_feu", r);
    // Decalage different selon les lignes d'un meme noeud.
    let mut r = first;
    r[0].offset = (r[0].offset + 1.0) % 90.0;
    err("lignes_incoherentes", r);
}

// ------------------------------------------------- tests de verite avec plans externes

struct World {
    net: Network,
    params: Params,
    signals: SignalTable,
    trips: Vec<Trip>,
    routes: Routes,
}

impl World {
    fn sc(&self) -> Scenario<'_> {
        Scenario {
            net: &self.net,
            params: &self.params,
            signals: &self.signals,
            trips: &self.trips,
            routes: &self.routes,
        }
    }
}

fn world(n_trips: usize, trip_seed: u64) -> World {
    let p = params();
    let net = grid();
    let signals = load(
        &net,
        &p,
        &grid_rows(&net, &p),
        &format!("w{n_trips}_{trip_seed}"),
    )
    .unwrap();
    let trips = synthetic_trips(&net, n_trips, PEAK.start_s, PEAK.end_s, &[], trip_seed);
    let consts = EdgeConsts::new(&net, &p);
    let routes = shortest_routes(&net, &trips, &routing_costs(&net, &consts, &signals));
    World {
        net,
        params: p,
        signals,
        trips,
        routes,
    }
}

/// V/C a priori de l'arete critique (itineraires a vide, part de vert du plan externe).
fn vc_a_priori(w: &World) -> f64 {
    let consts = EdgeConsts::new(&w.net, &w.params);
    let mut load = vec![0.0; w.net.edges.len()];
    for r in w.routes.trip_route.iter().flatten() {
        for &e in &w.routes.paths[*r as usize] {
            load[e as usize] += 1.0;
        }
    }
    load.iter()
        .enumerate()
        .map(|(e, l)| {
            let gc = w.signals.edge_signal[e].map_or(1.0, |(pi, k)| {
                let pl = &w.signals.plans[pi as usize];
                pl.effective_green(k as usize) / pl.cycle_s
            });
            l / (consts.cap_vps[e] * 3600.0 * gc)
        })
        .fold(0.0, f64::max)
}

#[test]
fn plans_externes_conservation_a_chaque_pas() {
    // Surcharge : files d'origine et regle du coince sollicitees, comme le test de verite 1.
    let w = world(14_000, 7);
    let cfg = SimConfig {
        max_drain_s: 3.0 * 3600.0,
        ..PEAK
    };
    let mut sim = Sim::new(w.sc(), cfg, 1).unwrap();
    let mut steps = 0u64;
    while sim.time() < cfg.end_s + cfg.max_drain_s {
        sim.step();
        steps += 1;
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
    let out = sim.finish();
    assert_eq!(out.departed + out.unroutable, 14_000);
    eprintln!(
        "[plans externes, conservation] pas={steps} injectes={} arrives={} en_cours={} coinces={}",
        out.departed, out.arrived, out.en_cours, out.stuck_total
    );
}

#[test]
fn plans_externes_determinisme_bit_a_bit() {
    let w = world(3000, 42);
    let consts = EdgeConsts::new(&w.net, &w.params);
    let a = run_one(w.sc(), PEAK, 42).unwrap();
    let b = run_one(w.sc(), PEAK, 42).unwrap();
    let ba = parquet_bytes(&w.net, &consts, std::slice::from_ref(&a)).unwrap();
    assert_eq!(
        ba,
        parquet_bytes(&w.net, &consts, std::slice::from_ref(&b)).unwrap()
    );
    let par = run_seeds(w.sc(), PEAK, &[42, 43, 44]).unwrap();
    let seq: Vec<SimOutput> = [42, 43, 44]
        .iter()
        .map(|&s| run_one(w.sc(), PEAK, s).unwrap())
        .collect();
    assert_eq!(
        parquet_bytes(&w.net, &consts, &par).unwrap(),
        parquet_bytes(&w.net, &consts, &seq).unwrap()
    );
    // Les decalages agissent : decalages nuls = autres sorties.
    let mut zero = w.signals.clone();
    zero.plans.iter_mut().for_each(|pl| pl.offset_s = 0.0);
    let wz = World {
        signals: zero,
        ..world(3000, 42)
    };
    let z = run_one(wz.sc(), PEAK, 42).unwrap();
    assert_ne!(parquet_bytes(&w.net, &consts, &[z]).unwrap(), ba);
}

#[test]
fn plans_externes_pas_de_blocage_a_demande_nominale() {
    // Demande nominale = V/C a priori de l'arete critique dans [0,7 ; 0,9) (definition du test
    // de verite 5) ; 9 500 trajets avec la part de vert 40/90 des plans externes.
    let seeds: Vec<u64> = (1..=10).collect();
    let runs: Vec<(f64, SimOutput)> = seeds
        .par_iter()
        .map(|&s| {
            let w = world(9500, s);
            (vc_a_priori(&w), run_one(w.sc(), PEAK, s).unwrap())
        })
        .collect();
    for (s, (vc, out)) in seeds.iter().zip(&runs) {
        eprintln!(
            "[plans externes, blocage] graine={s} V/C={vc:.2} injectes={} arrives={} coinces={} rotations_au_rouge={} rotations_cycle={}",
            out.departed, out.arrived, out.stuck_total, out.rotations_au_rouge, out.rotations_cycle
        );
        assert!((0.7..0.9).contains(vc), "demande non nominale : V/C {vc}");
        assert_eq!(out.stuck_total, 0, "graine {s} : vehicule coince");
        assert_eq!(out.rotations_au_rouge, 0);
        assert_eq!(out.rotations_cycle, 0);
        assert_eq!(out.arrived, out.departed, "graine {s} : non arrives");
    }
}

/// Plancher pieton (ADR-010 p.19) : cas partages avec pytest (`plancher_pieton_cas.json`).
#[test]
fn plancher_pieton_cas_partages() {
    use twin_core::signals::{pedestrian_floor_s, pedestrian_violations, PedestrianRule};
    let cas: serde_json::Value =
        serde_json::from_str(include_str!("data/plancher_pieton_cas.json")).unwrap();
    let r = &cas["regle"];
    let rule = PedestrianRule {
        min_walk_s: r["vert_pieton_min_s"].as_f64().unwrap(),
        clearance_speed_mps: r["degagement_mps"].as_f64().unwrap(),
    };
    let inter = r["intervert_s"].as_f64().unwrap();
    for c in cas["planchers"].as_array().unwrap() {
        let p = pedestrian_floor_s(c["largeur_m"].as_f64().unwrap(), &rule, inter).unwrap();
        assert!((p - c["plancher_s"].as_f64().unwrap()).abs() < 1e-9, "{c}");
    }
    for c in cas["plans"].as_array().unwrap() {
        let g: Vec<f64> = c["greens_s"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| v.as_f64().unwrap())
            .collect();
        let f: Vec<Option<f64>> = c["planchers_s"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| v.as_f64())
            .collect();
        let want: Vec<usize> = c["phases_en_violation"]
            .as_array()
            .unwrap()
            .iter()
            .map(|v| v.as_u64().unwrap() as usize)
            .collect();
        assert_eq!(pedestrian_violations(&g, &f).unwrap(), want, "{c}");
    }
    // Refus explicites.
    assert!(pedestrian_floor_s(-1.0, &rule, inter).is_err());
    assert!(pedestrian_floor_s(f64::NAN, &rule, inter).is_err());
    let bad = PedestrianRule {
        min_walk_s: 6.0,
        clearance_speed_mps: 0.0,
    };
    assert!(pedestrian_floor_s(10.0, &bad, inter).is_err());
    assert!(pedestrian_violations(&[10.0], &[]).is_err());
}
