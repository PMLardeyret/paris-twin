//! Diagnostic de la reserve E1-R1 (docs/reports/E1_webster_capacite_reduite_v1.md) : retard
//! simule au carrefour isole du test t2 / E1, a phi in {0,15 ; 0,30 ; 1}, contre (i) la formule
//! complete de Webster (1958), (ii) une file de reference a evenements, independante du moteur
//! (convention H0 : depart au plus tot a max(arrivee, depart precedent + 1/s), dans le vert
//! effectif seulement), (iii) le moteur a dt = 1 s et dt = 0,2 s. Diagnostic seulement
//! (`--ignored`), aucune assertion sur la tolerance du test E1.

use rand::SeedableRng;
use rand_chacha::ChaCha8Rng;
use rayon::prelude::*;
use twin_core::demand::{poisson_arrivals, Trip};
use twin_core::network::{Edge, EdgeConsts, Network};
use twin_core::params::Params;
use twin_core::routing::{free_flow_costs, shortest_routes};
use twin_core::signals::{webster_cycle, webster_plan, Plan, PlanSource, SignalTable};
use twin_core::sim::{run_one, Scenario, SimConfig};

const W_WARM: f64 = 600.0;
const W_END: f64 = 600.0 + 3600.0;

fn params(dt: f64) -> Params {
    let mut p = Params::from_json_str(include_str!("data/params_v1.json")).unwrap();
    p.engine.dt_s = dt;
    p
}

fn net(phi: f64) -> Network {
    let mk = |id, from, to, len: f64, cf: f64| Edge {
        id,
        from,
        to,
        length_m: len,
        lanes: 1,
        free_speed_mps: 50.0 / 3.6,
        highway: "test".into(),
        capacity_factor: cf,
    };
    let xy = vec![
        (-1000.0, 0.0),
        (0.0, -1000.0),
        (0.0, 0.0),
        (100.0, 0.0),
        (0.0, 100.0),
    ];
    let edges = vec![
        mk(0, 0, 2, 1000.0, phi),
        mk(1, 1, 2, 1000.0, phi),
        mk(2, 2, 3, 100.0, 1.0),
        mk(3, 2, 4, 100.0, 1.0),
    ];
    Network::new((0..5).collect(), xy, vec![false; 5], edges).unwrap()
}

fn trips(y: [f64; 2], s: f64, seed: u64) -> Vec<Trip> {
    let mut rng = ChaCha8Rng::seed_from_u64(seed);
    let mut t = Vec::new();
    for (k, yk) in y.iter().enumerate() {
        for d in poisson_arrivals(yk * s, 0.0, W_END, &mut rng) {
            t.push(Trip {
                origin: k,
                dest: k + 2,
                depart_s: d,
            });
        }
    }
    t.sort_by(|a, b| a.depart_s.total_cmp(&b.depart_s));
    t
}

fn plan(p: &Params, y: [f64; 2], c: f64) -> Plan {
    webster_plan(
        2,
        vec![vec![0], vec![1]],
        &y,
        Some(c),
        &p.signals,
        PlanSource::Test,
    )
    .unwrap()
}

/// Moteur : (somme des retards, n).
fn engine(phi: f64, dt: f64, y: [f64; 2], c: f64, seed: u64) -> (f64, u64) {
    let p = params(dt);
    let n = net(phi);
    let s = phi * p.sat_flow_vps_per_lane();
    let tr = trips(y, s, seed);
    let consts = EdgeConsts::new(&n, &p);
    let routes = shortest_routes(&n, &tr, &free_flow_costs(&n, &consts));
    let signals = SignalTable::from_plans(4, vec![plan(&p, y, c)]).unwrap();
    let sc = Scenario {
        net: &n,
        params: &p,
        signals: &signals,
        trips: &tr,
        routes: &routes,
    };
    let cfg = SimConfig {
        start_s: 0.0,
        end_s: W_END,
        max_drain_s: 4.0 * 3600.0,
        no_block_box: false,
    };
    let out = run_one(sc, cfg, seed).unwrap();
    let ftt = [
        consts.free_tt[0] + consts.free_tt[2],
        consts.free_tt[1] + consts.free_tt[3],
    ];
    let (mut sum, mut k) = (0.0, 0);
    for (i, t) in tr.iter().enumerate() {
        if t.depart_s >= W_WARM {
            sum += out.trip_arrival_s[i] - t.depart_s - ftt[t.origin];
            k += 1;
        }
    }
    (sum, k)
}

/// Fenetres de vert effectif de la phase k dans un cycle [0, C) (echantillonnage a 1 ms).
fn windows(pl: &Plan, k: usize) -> Vec<(f64, f64)> {
    let c = pl.cycle_s;
    let h = 1e-3;
    let n = (c / h).round() as usize;
    let mut w = Vec::new();
    let mut start = None;
    for i in 0..=n {
        let t = i as f64 * h;
        let g = i < n && pl.green_fraction(k, t, h) > 0.5;
        match (g, start) {
            (true, None) => start = Some(t),
            (false, Some(s0)) => {
                w.push((s0, t));
                start = None;
            }
            _ => {}
        }
    }
    w
}

/// Plus petit instant >= t dans le vert effectif, et fin de cette fenetre.
fn next_green(w: &[(f64, f64)], c: f64, t: f64) -> (f64, f64) {
    let base = (t / c).floor() * c;
    for cyc in 0..3 {
        let b = base + cyc as f64 * c;
        for &(a, e) in w {
            if t < b + e {
                return ((b + a).max(t), b + e);
            }
        }
    }
    unreachable!()
}

/// Reference a evenements H0 (independante du moteur), meme demande et meme plan.
fn reference(phi: f64, y: [f64; 2], c: f64, seed: u64) -> (f64, u64) {
    let p = params(1.0);
    let s = phi * p.sat_flow_vps_per_lane();
    let tr = trips(y, s, seed);
    let pl = plan(&p, y, c);
    let approach_tt = 1000.0 / (50.0 / 3.6);
    let (mut sum, mut n) = (0.0, 0);
    for k in 0..2 {
        let w = windows(&pl, k);
        let mut last = f64::NEG_INFINITY;
        for t in tr.iter().filter(|t| t.origin == k) {
            let mut cand = (t.depart_s + approach_tt).max(last + 1.0 / s);
            loop {
                let (g, end) = next_green(&w, pl.cycle_s, cand);
                if g <= end {
                    cand = g;
                    break;
                }
                cand = end;
            }
            last = cand;
            if t.depart_s >= W_WARM {
                sum += cand - t.depart_s - approach_tt;
                n += 1;
            }
        }
    }
    (sum, n)
}

/// Formule complete de Webster (1958), moyenne ponderee par le debit des deux approches.
fn formula(phi: f64, y: [f64; 2], c: f64) -> f64 {
    let p = params(1.0);
    let s = phi * p.sat_flow_vps_per_lane();
    let pl = plan(&p, y, c);
    let (mut tot, mut qs) = (0.0, 0.0);
    for (k, yk) in y.iter().enumerate() {
        let q = yk * s;
        let lam = pl.effective_green(k) / c;
        let x = yk / lam;
        if x >= 1.0 {
            return f64::INFINITY; // hors du domaine de la formule (sursaturation)
        }
        let d = c * (1.0 - lam).powi(2) / (2.0 * (1.0 - lam * x)) + x * x / (2.0 * q * (1.0 - x))
            - 0.65 * (c / (q * q)).powf(1.0 / 3.0) * x.powf(2.0 + 5.0 * lam);
        tot += d * q;
        qs += q;
    }
    tot / qs
}

fn mean(f: impl Fn(u64) -> (f64, u64) + Sync) -> f64 {
    let (s, n) = (1..=30u64)
        .into_par_iter()
        .map(&f)
        .reduce(|| (0.0, 0), |a, b| (a.0 + b.0, a.1 + b.1));
    s / n as f64
}

#[allow(clippy::type_complexity)]
#[test]
#[ignore = "diagnostic E1-R1 (note docs/reports/E1_webster_capacite_reduite_v1.md)"]
fn e1r1_diagnostic_webster_phi() {
    let p = params(1.0);
    let l_total = 2.0 * p.signals.lost_time_per_phase_s;
    let grid: Vec<f64> = (15..=60).map(|k| 2.0 * k as f64).collect();
    println!("phi;Y;modele;C0;d(C0);C_min;d_min;rapport;ecart_formule_C0");
    for phi in [0.15, 0.3, 1.0] {
        for big_y in [0.5, 0.6, 0.7] {
            let y = [0.55 * big_y, 0.45 * big_y];
            let c0 = webster_cycle(l_total, big_y);
            let f0 = formula(phi, y, c0);
            let models: [(&str, Box<dyn Fn(f64) -> f64>); 4] = [
                ("formule", Box::new(|c| formula(phi, y, c))),
                (
                    "reference_H0",
                    Box::new(|c| mean(|sd| reference(phi, y, c, sd))),
                ),
                (
                    "moteur_dt1",
                    Box::new(|c| mean(|sd| engine(phi, 1.0, y, c, sd))),
                ),
                (
                    "moteur_dt0.2",
                    Box::new(|c| mean(|sd| engine(phi, 0.2, y, c, sd))),
                ),
            ];
            for (name, m) in &models {
                let curve: Vec<(f64, f64)> = grid.iter().map(|&c| (c, m(c))).collect();
                let (cm, dm) = curve
                    .iter()
                    .copied()
                    .min_by(|a, b| a.1.total_cmp(&b.1))
                    .unwrap();
                let d0 = m(c0);
                println!(
                    "{phi};{big_y};{name};{c0:.1};{d0:.2};{cm};{dm:.2};{:.4};{:+.2}",
                    d0 / dm,
                    d0 - f0
                );
            }
        }
    }
}

/// Tableau de limite Webster (E1_webster_capacite_reduite_v3 ; V3_moteur_validation_v2 § 5,
/// point 5) : moteur (dt = 1 s, regle corrigee MOTEUR-R1) contre formule complete, UNE seule
/// definition de la moyenne : ponderee par les vehicules (somme des retards / nombre de vehicules,
/// toutes graines confondues, comme t2), 30 graines. Diagnostic sans seuil (`--ignored`).
#[test]
#[ignore = "tableau E1_webster_capacite_reduite_v3 (diagnostic sans seuil)"]
fn e1r1_tableau_limite_v3() {
    let p = params(1.0);
    let l_total = 2.0 * p.signals.lost_time_per_phase_s;
    let grid: Vec<f64> = (15..=60).map(|k| 2.0 * k as f64).collect();
    println!(
        "phi;Y;C0;d_mot(C0);d_f(C0);ecart_C0;Cf_num;d_f(Cf_num);Cf_grille;d_mot(Cf_grille);\
         ecart_Cf;Cmot_min;d_mot_min;ecart_minima;decalage_grille"
    );
    for phi in [0.15, 0.3, 1.0] {
        for big_y in [0.5, 0.6, 0.7] {
            let y = [0.55 * big_y, 0.45 * big_y];
            let c0 = webster_cycle(l_total, big_y);
            let eng = |c: f64| mean(|sd| engine(phi, 1.0, y, c, sd));
            let curve: Vec<(f64, f64, f64)> = grid
                .iter()
                .map(|&c| (c, eng(c), formula(phi, y, c)))
                .collect();
            let me = curve.iter().min_by(|a, b| a.1.total_cmp(&b.1)).unwrap();
            let mf = curve.iter().min_by(|a, b| a.2.total_cmp(&b.2)).unwrap();
            let (cfn, dfn) = (300..=1200)
                .map(|k| f64::from(k) / 10.0)
                .map(|c| (c, formula(phi, y, c)))
                .min_by(|a, b| a.1.total_cmp(&b.1))
                .unwrap();
            let (d0, f0) = (eng(c0), formula(phi, y, c0));
            println!(
                "{phi};{big_y};{c0:.2};{d0:.2};{f0:.2};{:+.2};{cfn:.1};{dfn:.2};{};{:.2};{:+.2};{};\
                 {:.2};{:+.2};{:+}",
                d0 - f0,
                mf.0,
                mf.1,
                mf.1 - mf.2,
                me.0,
                me.1,
                me.1 - mf.2,
                me.0 - mf.0
            );
        }
    }
}
