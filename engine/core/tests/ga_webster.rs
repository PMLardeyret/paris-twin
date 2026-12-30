//! AG niveau 1 (EXP-023) : test de verite de Webster sur carrefours isoles.
//!
//! - tests rapides : coherence du temps perdu, determinisme du journal selon le nombre de fils,
//!   contraintes ;
//! - test complet (`#[ignore]`, a lancer en `--release -- --ignored`) : regle de decision
//!   W1-W3 d'EXP-023, tolerances de `twin_core::ga_truth`, fixees avant le run.

use twin_core::ga::{self, journal_batch, lost_time, GaConfig};
use twin_core::ga_truth::{self as gt, TruthWorld};
use twin_core::params::Params;
use twin_core::signals::SignalTable;
use twin_core::sim::{run_one, Scenario};

fn params() -> Params {
    Params::from_json_str(include_str!("data/params_v1.json")).unwrap()
}

#[test]
fn c0_des_deux_cas_dans_les_bornes() {
    let w = TruthWorld::new(params(), &[1]).unwrap();
    let c0 = [w.c0(0), w.c0(1)];
    assert!((c0[0] - 20.0 / 0.35).abs() < 1e-9 && (c0[1] - 80.0).abs() < 1e-9);
    for c in c0 {
        assert!((50.0..=90.0).contains(&c));
    }
    // Plan de Webster : part de vert effectif = y0 / Y.
    for j in 0..2 {
        assert!((gt::share0(&w.webster(j).unwrap()) - gt::SPLIT[0]).abs() < 1e-9);
    }
}

#[test]
fn temps_perdu_coherent_avec_le_retard_par_carrefour() {
    let w = TruthWorld::new(params(), &[3]).unwrap();
    let plans = vec![w.webster(0).unwrap(), w.webster(1).unwrap()];
    let d = w.delays(&plans).unwrap();
    let (trips, routes, _) = &w.cases[0];
    let sig = SignalTable::from_plans(w.net.edges.len(), plans).unwrap();
    let sc = Scenario {
        net: &w.net,
        params: &w.params,
        signals: &sig,
        trips,
        routes,
    };
    let out = run_one(sc, TruthWorld::sim_cfg(), 3).unwrap();
    let lt = lost_time(&w.net, &w.consts, trips, routes, &out, gt::WARM_S, 0.5).unwrap();
    assert_eq!(lt.trips, d[0].n + d[1].n);
    assert_eq!(lt.unarrived, 0);
    assert!((lt.lost_veh_s - d[0].sum_s - d[1].sum_s).abs() < 1e-6 * lt.lost_veh_s);
    assert!(d[0].mean_s() > 0.0 && d[1].mean_s() > d[0].mean_s());
}

fn small_run(threads: usize) -> (Vec<u8>, Vec<ga::GenLog>) {
    let w = TruthWorld::new(params(), &[1, 2]).unwrap();
    let cfg = GaConfig {
        population: 6,
        generations: 2,
        elite: 1,
        ..GaConfig::brief(5)
    };
    let pool = rayon::ThreadPoolBuilder::new()
        .num_threads(threads)
        .build()
        .unwrap();
    let (_, out) = pool.install(|| gt::run_ga(&w, &cfg)).unwrap();
    let mut buf = Vec::new();
    twin_core::output::write_parquet(&mut buf, &journal_batch(&out.log, 5).unwrap()).unwrap();
    (buf, out.log)
}

#[test]
fn journal_identique_a_1_et_3_fils() {
    let (a, la) = small_run(1);
    let (b, lb) = small_run(3);
    assert_eq!(la, lb);
    assert_eq!(a, b, "Parquet du journal different selon le nombre de fils");
    assert_eq!(la.len(), 3);
}

/// Regle de decision d'EXP-023 (partie A). Complet : population 50, 100 generations, 30
/// graines, balayage 41 x 51. `cargo test --release --test ga_webster -- --ignored`.
#[test]
#[ignore]
fn exp023_ag_retrouve_webster() {
    let w = TruthWorld::new(params(), &gt::seeds()).unwrap();
    let cfg = GaConfig::brief(1);
    let (pb, out) = gt::run_ga(&w, &cfg).unwrap();
    let curve = gt::sweep(&w).unwrap();
    let r = gt::verdict(&w, &pb, &cfg, &out, &curve).unwrap();
    eprintln!("[exp023] {}", serde_json::to_string(&r).unwrap());
    assert!(r.w_all, "EXP-023 : W1-W3 non tenus : {:?}", r.nodes);
}
