//! Tests de verite du moteur (fiche sim-engineer) : conservation, Webster, diagramme
//! fondamental, determinisme, absence de blocage generalise.

use rand::SeedableRng;
use rand_chacha::ChaCha8Rng;
use rayon::prelude::*;
use twin_core::demand::{poisson_arrivals, synthetic_trips, Trip};
use twin_core::network::{Edge, EdgeConsts, Network};
use twin_core::output::{loop_occupancy, parquet_bytes};
use twin_core::params::Params;
use twin_core::routing::{free_flow_costs, routing_costs, shortest_routes, Routes};
use twin_core::signals::{webster_cycle, webster_plan, Plan, PlanSource, SignalTable};
use twin_core::sim::{run_one, run_seeds, Scenario, Sim, SimConfig, SimOutput};

fn params() -> Params {
    Params::from_json_str(include_str!("data/params_v1.json")).unwrap()
}

struct World {
    net: Network,
    params: Params,
    signals: SignalTable,
    trips: Vec<Trip>,
    routes: Routes,
}

impl World {
    fn new(net: Network, params: Params, signals: SignalTable, trips: Vec<Trip>) -> Self {
        let consts = EdgeConsts::new(&net, &params);
        let routes = shortest_routes(&net, &trips, &routing_costs(&net, &consts, &signals));
        Self {
            net,
            params,
            signals,
            trips,
            routes,
        }
    }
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

/// Grille 8 x 8 a feux reconstruits (Webster par classe), demande aleatoire sur 1 h.
fn grid_world(n_trips: usize, trip_seed: u64) -> World {
    grid_world_mode(n_trips, trip_seed, Regle::Interdits)
}

/// Regle de demi-tour appliquee au routage de la grille (H8).
#[derive(Clone, Copy, Debug, PartialEq)]
enum Regle {
    /// Ancien routage par noeuds (`--uturns-legacy`), demi-tours non controles : reference.
    Permis,
    /// Borne (`--uturns-interdits` ; regle de `Network::new` dans la bibliotheque, pas le defaut
    /// du CLI, qui est OSM depuis la decision PM J1) : tout demi-tour interdit sauf seule sortie.
    Interdits,
    /// Chemin de production (`--uturns`, Dijkstra par aretes) : liste OSM simulee ou les
    /// lignes 2 et 5 de la grille sont des boulevards a chaussees separees (demi-tour interdit
    /// entre deux aretes horizontales de ces lignes, comme `chaussee_separee` dans
    /// `pipeline/uturns.py`) ; ailleurs demi-tour permis (voie a double sens sans restriction).
    OsmBoulevards,
    /// Chemin de production, liste OSM qui permet tous les demi-tours.
    OsmTous,
}

impl Regle {
    fn label(self) -> &'static str {
        match self {
            Regle::Permis => "permis (reference)",
            Regle::Interdits => "interdits (borne)",
            Regle::OsmBoulevards => "osm (boulevards 2 et 5 interdits)",
            Regle::OsmTous => "osm (tous permis)",
        }
    }
}

/// Applique la regle `r` a une grille 8 x 8 (`Network::grid`). Retourne le nombre de
/// demi-tours interdits.
fn apply_regle(net: &mut Network, r: Regle) -> usize {
    let pairs = net.uturn_pairs();
    match r {
        Regle::Permis => net.allow_all_uturns(),
        Regle::Interdits => {}
        Regle::OsmTous => net.set_osm_uturns(&pairs).unwrap(),
        Regle::OsmBoulevards => {
            let boulevard = |e: usize| {
                let (a, b) = (net.edges[e].from, net.edges[e].to);
                a / 8 == b / 8 && (a / 8 == 2 || a / 8 == 5)
            };
            let allowed: Vec<(usize, usize)> = pairs
                .iter()
                .copied()
                .filter(|&(e, f)| !(boulevard(e) && boulevard(f)))
                .collect();
            net.set_osm_uturns(&allowed).unwrap();
        }
    }
    pairs
        .iter()
        .filter(|&&(e, f)| !net.turn_allowed(e, f))
        .count()
}

fn grid_world_mode(n_trips: usize, trip_seed: u64, regle: Regle) -> World {
    let p = params();
    let mut net = Network::grid(8, 8, 200.0, 1, 50.0, "secondary", true).unwrap();
    apply_regle(&mut net, regle);
    let signals = SignalTable::reconstruct(&net, &p).unwrap();
    assert!(signals
        .plans
        .iter()
        .all(|pl| pl.source == PlanSource::Reconstructed
            && pl.cycle_s >= p.signals.cycle_min_s - 1e-9
            && pl.cycle_s <= p.signals.cycle_max_s + 1e-9));
    let trips = synthetic_trips(&net, n_trips, 8.0 * 3600.0, 9.0 * 3600.0, &[], trip_seed);
    World::new(net, p, signals, trips)
}

const PEAK: SimConfig = SimConfig {
    start_s: 8.0 * 3600.0,
    end_s: 9.0 * 3600.0,
    max_drain_s: 3600.0,
    no_block_box: false,
    node_rules: twin_core::sim::NodeRules::OFF,
};

// ---------------------------------------------------------------- 1. Conservation

#[test]
fn t1_conservation_a_chaque_pas() {
    // Surcharge (V/C a priori ~1,2 sur l'arete critique) : files d'origine, remontees de file,
    // regle du vehicule coince et rotation des interblocages effectivement sollicitees
    // (assertion ci-dessous). On verifie aussi a chaque pas que le stockage n'est jamais
    // depasse de plus d'un vehicule.
    let w = grid_world(14_000, 7);
    let cfg = SimConfig {
        max_drain_s: 3.0 * 3600.0,
        no_block_box: false,
        node_rules: twin_core::sim::NodeRules::OFF,
        ..PEAK
    };
    let mut sim = Sim::new(w.sc(), cfg, 1).unwrap();
    let mut steps = 0u64;
    let mut max_en_cours = 0u64;
    let mut max_over = 0usize;
    while sim.time() < cfg.end_s + cfg.max_drain_s {
        sim.step();
        steps += 1;
        let en_cours = sim.count_waiting() + sim.count_on_edges();
        assert_eq!(
            sim.departed(),
            sim.arrived() + en_cours,
            "conservation violee au pas {steps}"
        );
        max_en_cours = max_en_cours.max(en_cours);
        // Invariants : arete = itineraire[pos], unicite, depassement du stockage.
        match sim.check_invariants() {
            Ok(over) => max_over = max_over.max(over),
            Err(m) => panic!("invariant viole au pas {steps} : {m}"),
        }
    }
    let out = sim.finish();
    assert_eq!(out.departed + out.unroutable, 14_000);
    eprintln!(
        "[conservation] pas={steps} injectes={} arrives={} en_cours_fin={} max_en_cours={max_en_cours} coinces={} rotations_au_rouge={} depassement_max={max_over} veh",
        out.departed, out.arrived, out.en_cours, out.stuck_total, out.rotations_au_rouge
    );
    assert!(
        out.stuck_total > 0,
        "regle du vehicule coince non sollicitee"
    );
    assert!(max_over <= 1, "stockage depasse de {max_over} vehicules");
}

// ---------------------------------------------------------------- 2. Webster

struct Isolated {
    net: Network,
    params: Params,
    free_tt: [f64; 2],
}

fn isolated() -> Isolated {
    let p = params();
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
    // 0 = ouest, 1 = sud, 2 = centre, 3 = est, 4 = nord.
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
    let net = Network::new((0..5).collect(), xy, vec![false; 5], edges).unwrap();
    let c = EdgeConsts::new(&net, &p);
    let free_tt = [c.free_tt[0] + c.free_tt[2], c.free_tt[1] + c.free_tt[3]];
    Isolated {
        net,
        params: p,
        free_tt,
    }
}

const W_WARM: f64 = 600.0;
const W_END: f64 = 600.0 + 3600.0;

fn webster_trips(y: [f64; 2], s: f64, seed: u64) -> Vec<Trip> {
    let mut rng = ChaCha8Rng::seed_from_u64(seed);
    let mut trips = Vec::new();
    for (k, yk) in y.iter().enumerate() {
        for t in poisson_arrivals(yk * s, 0.0, W_END, &mut rng) {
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

/// (somme des retards, nombre de vehicules mesures) pour un cycle et une graine.
fn webster_delay(iso: &Isolated, y: [f64; 2], cycle: f64, seed: u64) -> (f64, u64) {
    let s = iso.params.sat_flow_vps_per_lane();
    let trips = webster_trips(y, s, seed);
    let consts = EdgeConsts::new(&iso.net, &iso.params);
    let routes = shortest_routes(&iso.net, &trips, &free_flow_costs(&iso.net, &consts));
    let plan = webster_plan(
        2,
        vec![vec![0], vec![1]],
        &y,
        Some(cycle),
        &iso.params.signals,
        PlanSource::Test,
    )
    .unwrap();
    // Plan conforme : cycle demande, intervert = jaune + rouge integral par phase, verts
    // effectifs = C - L (L = temps perdu par phase x phases).
    let sig = &iso.params.signals;
    assert!(
        (plan.cycle_s - cycle).abs() < 1e-9,
        "cycle {} != {cycle}",
        plan.cycle_s
    );
    let shown: f64 = plan.phases.iter().map(|p| p.green_s).sum();
    assert!((shown + 2.0 * (sig.yellow_s + sig.all_red_s) - cycle).abs() < 1e-9);
    let g_eff = plan.effective_green(0) + plan.effective_green(1);
    assert!((g_eff - (cycle - 2.0 * sig.lost_time_per_phase_s)).abs() < 1e-9);
    let signals = SignalTable::from_plans(4, vec![plan]).unwrap();
    let sc = Scenario {
        net: &iso.net,
        params: &iso.params,
        signals: &signals,
        trips: &trips,
        routes: &routes,
    };
    let cfg = SimConfig {
        start_s: 0.0,
        end_s: W_END,
        max_drain_s: 4.0 * 3600.0,
        no_block_box: false,
        node_rules: twin_core::sim::NodeRules::OFF,
    };
    let out = run_one(sc, cfg, seed).unwrap();
    let mut sum = 0.0;
    let mut n = 0;
    for (i, tr) in trips.iter().enumerate() {
        if tr.depart_s >= W_WARM {
            let a = out.trip_arrival_s[i];
            assert!(a.is_finite(), "vehicule non arrive (cycle {cycle})");
            sum += a - tr.depart_s - iso.free_tt[tr.origin];
            n += 1;
        }
    }
    (sum, n)
}

fn mean_delay(iso: &Isolated, y: [f64; 2], cycle: f64, seeds: &[u64]) -> f64 {
    let (s, n) = seeds
        .par_iter()
        .map(|&sd| webster_delay(iso, y, cycle, sd))
        .reduce(|| (0.0, 0), |a, b| (a.0 + b.0, a.1 + b.1));
    s / n as f64
}

#[test]
fn t2_webster_c0_proche_du_minimum_simule() {
    let iso = isolated();
    let l_total = 2.0 * iso.params.signals.lost_time_per_phase_s;
    let seeds: Vec<u64> = (1..=30).collect(); // >= 20 graines par cycle
    for big_y in [0.5, 0.6, 0.7] {
        let y = [0.55 * big_y, 0.45 * big_y];
        let c0 = webster_cycle(l_total, big_y);
        let grid: Vec<f64> = (15..=60).map(|k| 2.0 * k as f64).collect(); // 30..120 s, pas 2 s
        let curve: Vec<(f64, f64)> = grid
            .iter()
            .map(|&c| (c, mean_delay(&iso, y, c, &seeds)))
            .collect();
        let (c_min, d_min) = curve
            .iter()
            .copied()
            .min_by(|a, b| a.1.total_cmp(&b.1))
            .unwrap();
        let d_c0 = mean_delay(&iso, y, c0, &seeds);
        let ratio = d_c0 / d_min;
        eprintln!(
            "[webster] Y={big_y} C0={c0:.1} s retard(C0)={d_c0:.2} s ; minimum {d_min:.2} s a C={c_min} s ; rapport {ratio:.4}"
        );
        let pts: Vec<String> = curve.iter().map(|(c, d)| format!("{c}:{d:.1}")).collect();
        eprintln!("[webster] Y={big_y} courbe (C:retard) {}", pts.join(" "));
        assert!(
            ratio <= 1.05,
            "Y={big_y} : retard a C0 = {d_c0:.2} > 1,05 x minimum {d_min:.2}"
        );
    }
}

// ---------------------------------------------------------------- 3. Diagramme fondamental

/// (occupation, debit veh/h) de l'arete mesuree (500 m) en 2e heure.
fn fd_point(speed_kmh: f64, demand_frac: f64, bottleneck: f64, seed: u64) -> (f64, f64) {
    let p = params();
    let net = Network::corridor(&[
        (3000.0, 1, speed_kmh, 1.0),
        (500.0, 1, speed_kmh, 1.0),
        (200.0, 1, speed_kmh, bottleneck),
        (3000.0, 1, speed_kmh, 1.0),
    ])
    .unwrap();
    let s = p.sat_flow_vps_per_lane();
    let mut rng = ChaCha8Rng::seed_from_u64(seed);
    let trips: Vec<Trip> = poisson_arrivals(demand_frac * s, 0.0, 7200.0, &mut rng)
        .into_iter()
        .map(|t| Trip {
            origin: 0,
            dest: 3,
            depart_s: t,
        })
        .collect();
    let w = World::new(net, p, SignalTable::none(4), trips);
    let cfg = SimConfig {
        start_s: 0.0,
        end_s: 7200.0,
        max_drain_s: 0.0,
        no_block_box: false,
        node_rules: twin_core::sim::NodeRules::OFF,
    };
    let out = run_one(w.sc(), cfg, seed).unwrap();
    let consts = EdgeConsts::new(&w.net, &w.params);
    let st = out.stats[1][1];
    // Occupation de boucle virtuelle (celle comparee aux capteurs), pas le remplissage du stock.
    (
        loop_occupancy(&w.net, &consts, 1, &st, out.hour_seconds[1]),
        f64::from(st.exits),
    )
}

#[test]
fn t3_diagramme_fondamental() {
    let p = params();
    let cap = p.supply.saturation_flow_vphgpl;
    let free_fracs = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.3];
    let bottlenecks = [0.8, 0.6, 0.4, 0.2];
    for speed in [70.0, 50.0, 30.0] {
        let free: Vec<(f64, f64)> = free_fracs
            .iter()
            .map(|&f| fd_point(speed, f, 1.0, 11))
            .collect();
        let cong: Vec<(f64, f64)> = bottlenecks
            .iter()
            .map(|&b| fd_point(speed, 1.3, b, 11))
            .collect();
        let q_max = free.iter().chain(&cong).map(|x| x.1).fold(0.0, f64::max);
        let occ_c = free
            .iter()
            .filter(|x| x.1 >= 0.97 * q_max)
            .map(|x| x.0)
            .fold(f64::INFINITY, f64::min);
        let analytic = cap / 3600.0 * p.vehicle.occupancy_eff_length_m / (speed / 3.6);
        let fmt = |v: &[(f64, f64)]| {
            v.iter()
                .map(|(o, q)| format!("({o:.3},{q:.0})"))
                .collect::<Vec<_>>()
                .join(" ")
        };
        eprintln!(
            "[FD] v={speed} km/h q_max={q_max:.0} occ_critique={occ_c:.4} (analytique {analytic:.4})\n  fluide {}\n  congestion {}",
            fmt(&free),
            fmt(&cong)
        );
        // Branche montante : debit et occupation croissent avec la demande (fluide).
        for k in 1..9 {
            assert!(free[k].1 > free[k - 1].1 && free[k].0 > free[k - 1].0);
        }
        // Plafond : capacite d'ecoulement a 3 % pres.
        assert!(
            (q_max - cap).abs() <= 0.03 * cap,
            "plafond {q_max} vs {cap}"
        );
        // Occupation critique conforme au modele (s x longueur effective / vitesse libre).
        assert!((occ_c - analytic).abs() <= 0.10 * analytic);
        // Branche descendante : occupation superieure, debit inferieur, debit decroissant.
        for (k, &(o, q)) in cong.iter().enumerate() {
            assert!(o > 2.0 * occ_c && q < 0.9 * q_max, "point congestionne {k}");
            if k > 0 {
                assert!(q < cong[k - 1].1);
            }
        }
        if speed == 70.0 {
            assert!(
                occ_c >= p.supply.critical_occupancy_min
                    && occ_c <= p.supply.critical_occupancy_max,
                "occupation critique {occ_c} hors bande"
            );
        }
    }
}

// ---------------------------------------------------------------- 4. Determinisme

#[test]
fn t4_determinisme_bit_a_bit() {
    let w = grid_world(3000, 42);
    let consts = EdgeConsts::new(&w.net, &w.params);
    let a = run_one(w.sc(), PEAK, 42).unwrap();
    let b = run_one(w.sc(), PEAK, 42).unwrap();
    let ba = parquet_bytes(&w.net, &consts, std::slice::from_ref(&a)).unwrap();
    let bb = parquet_bytes(&w.net, &consts, std::slice::from_ref(&b)).unwrap();
    assert_eq!(ba, bb, "meme graine, octets differents");
    // Parallele (rayon) = sequentiel, quel que soit l'ordonnancement.
    let par = run_seeds(w.sc(), PEAK, &[42, 43, 44]).unwrap();
    let seq: Vec<SimOutput> = [42, 43, 44]
        .iter()
        .map(|&s| run_one(w.sc(), PEAK, s).unwrap())
        .collect();
    assert_eq!(
        parquet_bytes(&w.net, &consts, &par).unwrap(),
        parquet_bytes(&w.net, &consts, &seq).unwrap()
    );
    assert_eq!(parquet_bytes(&w.net, &consts, &par[..1]).unwrap(), ba);
    // Une autre demande (autre graine) donne d'autres sorties.
    let w2 = grid_world(3000, 43);
    let c = run_one(w2.sc(), PEAK, 42).unwrap();
    assert_ne!(parquet_bytes(&w2.net, &consts, &[c]).unwrap(), ba);
    eprintln!("[determinisme] {} octets identiques", ba.len());
}

/// P2 (garde-fou) : l'observateur de progression (`run_with`) ne change pas les sorties au
/// bit pres, et recoit une heure terminee par heure d'horloge franchie, dans l'ordre.
#[test]
fn p2_observateur_de_progression_sans_effet() {
    let w = grid_world(3000, 42);
    let consts = EdgeConsts::new(&w.net, &w.params);
    let a = run_one(w.sc(), PEAK, 42).unwrap();
    let mut ticks = Vec::new();
    let b = Sim::new(w.sc(), PEAK, 42)
        .unwrap()
        .run_with(|t| ticks.push(t));
    assert_eq!(
        parquet_bytes(&w.net, &consts, std::slice::from_ref(&a)).unwrap(),
        parquet_bytes(&w.net, &consts, std::slice::from_ref(&b)).unwrap()
    );
    let full_hours = ((b.end_time_s / 3600.0).floor() - 8.0) as usize;
    assert_eq!(ticks.len(), full_hours);
    for (i, t) in ticks.iter().enumerate() {
        assert_eq!(t.hour, 8 + i as u32);
        assert_eq!(t.t_s, f64::from(t.hour + 1) * 3600.0);
        assert_eq!(t.vidange, t.hour >= 9);
        assert!(t.arrived <= t.departed && t.departed <= b.departed);
    }
}

// ---------------------------------------------------------------- 5. Pas de blocage

/// V/C a priori de l'arete la plus chargee, defini par la demande injectee (et non par le
/// debit simule) : trajets de la fenetre empruntant l'arete / capacite signalisee horaire
/// (s x voies x g/C x 3600).
fn vc_a_priori(w: &World) -> f64 {
    let consts = EdgeConsts::new(&w.net, &w.params);
    let mut load = vec![0.0; w.net.edges.len()];
    for (tr, r) in w.trips.iter().zip(&w.routes.trip_route) {
        if let (Some(r), true) = (r, tr.depart_s >= PEAK.start_s && tr.depart_s < PEAK.end_s) {
            for &e in &w.routes.paths[*r as usize] {
                load[e as usize] += 1.0;
            }
        }
    }
    let hours = (PEAK.end_s - PEAK.start_s) / 3600.0;
    load.iter()
        .enumerate()
        .map(|(e, l)| {
            let gc = match w.signals.edge_signal[e] {
                Some((pi, k)) => {
                    let pl = &w.signals.plans[pi as usize];
                    pl.effective_green(k as usize) / pl.cycle_s
                }
                None => 1.0,
            };
            l / hours / (consts.cap_vps[e] * 3600.0 * gc)
        })
        .fold(0.0, f64::max)
}

/// (V/C a priori, sortie) pour une demande et une graine (demande et simulation).
fn grid_run_mode(n: usize, seed: u64, drain_h: f64, regle: Regle) -> (f64, SimOutput) {
    let w = grid_world_mode(n, seed, regle);
    let cfg = SimConfig {
        max_drain_s: drain_h * 3600.0,
        no_block_box: false,
        node_rules: twin_core::sim::NodeRules::OFF,
        ..PEAK
    };
    (vc_a_priori(&w), run_one(w.sc(), cfg, seed).unwrap())
}

/// Memes runs pour toutes les graines (en parallele, par graine).
fn grid_runs(n: usize, seeds: &[u64], drain_h: f64, regle: Regle) -> Vec<(f64, SimOutput)> {
    seeds
        .par_iter()
        .map(|&s| grid_run_mode(n, s, drain_h, regle))
        .collect()
}

/// Occurrences de la regle du coince et rotations au rouge : somme par arete-heure = total.
fn assert_compteurs(out: &SimOutput) {
    let per_edge: u64 = out.stats.iter().flatten().map(|x| u64::from(x.stuck)).sum();
    assert_eq!(per_edge, out.stuck_total, "occurrences mal comptees");
    let rot: u64 = out
        .stats
        .iter()
        .flatten()
        .map(|x| u64::from(x.rotations_au_rouge))
        .sum();
    assert_eq!(
        rot, out.rotations_au_rouge,
        "rotations au rouge mal comptees"
    );
    let cyc: u64 = out
        .stats
        .iter()
        .flatten()
        .map(|x| u64::from(x.rotations_cycle))
        .sum();
    assert_eq!(cyc, out.rotations_cycle, "rotations de cycle mal comptees");
    assert!(out.rotations_cycle_au_rouge <= out.rotations_cycle.min(out.rotations_au_rouge));
}

/// Point de surcharge asserte : V/C a priori dans le domaine declare [1,0 ; 1,09] et vidange
/// complete en <= 3 h pour chaque graine.
fn assert_surcharge_vidangee(n: usize, regle: Regle, runs: &[(f64, SimOutput)], seeds: &[u64]) {
    for (s, (vc, out)) in seeds.iter().zip(runs) {
        eprintln!(
            "[gridlock] surcharge {} n={n} graine={s} V/C a priori={vc:.3} injectes={} arrives={} coinces={} rotations_au_rouge={} fin={:.0} s",
            regle.label(), out.departed, out.arrived, out.stuck_total, out.rotations_au_rouge, out.end_time_s
        );
        assert!(
            (1.0..=1.09).contains(vc),
            "{} : hors du domaine de surcharge declare : V/C {vc}",
            regle.label()
        );
        assert_eq!(
            out.arrived,
            out.departed,
            "{} graine {s} : surcharge n={n} non vidangee en 3 h",
            regle.label()
        );
        assert_compteurs(out);
    }
}

/// PORTE1-R1 : charge a tL = 5 s (data/params.toml) qui donne le meme V/C a priori que la charge
/// `n_4s` declaree a tL = 4 s (DEC-log 2026-11-18, H8). Grille : 2 phases, y = 0,30 (secondary),
/// C = 50 s dans les deux cas ; vert effectif par phase g = (C - 2 (Y + AR) + 2 (Y + AR - tL)) / 2
/// = 21 s (4 s) ou 20 s (5 s) ; capacite x 20/21, donc V/C a charge egale x 21/20 (mesure :
/// 1,049-1,051 sur 120 paires, docs/reports/PORTE1R1_calcul_t5_v1.md). Les bornes de V/C ne
/// changent pas ; seule la charge est convertie, arrondie a l'entier le plus proche.
fn charge_5s(n_4s: usize) -> usize {
    (n_4s as f64 * 20.0 / 21.0).round() as usize
}

#[test]
fn charges_t5_converties_a_tl_5s() {
    // Garde-fou : la conversion n'a de sens qu'avec tL = 5 s et ce plan de grille.
    let p = params();
    assert_eq!(p.signals.lost_time_per_phase_s, 5.0);
    let pl = webster_plan(
        0,
        vec![vec![0], vec![1]],
        &[0.30, 0.30],
        None,
        &p.signals,
        PlanSource::Test,
    )
    .unwrap();
    assert!((pl.cycle_s - 50.0).abs() < 1e-9 && (pl.effective_green(0) - 20.0).abs() < 1e-9);
    assert_eq!(charge_5s(12_500), 11_905);
    assert_eq!(charge_5s(11_800), 11_238);
}

/// t5, TEST SYNTHETIQUE (decision PM J1) : grille 8 x 8 et demande synthetique ; il verifie le
/// moteur (pas de blocage a demande nominale, vidange en surcharge moderee), il ne dit rien du
/// trafic de Paris.
#[test]
fn t5_pas_de_blocage_a_demande_nominale() {
    let seeds: Vec<u64> = (1..=10).collect();
    let regles = [
        Regle::Permis,
        Regle::Interdits,
        Regle::OsmBoulevards,
        Regle::OsmTous,
    ];
    // La liste OSM simulee interdit une partie seulement des demi-tours (chemin de production
    // avec restrictions effectives).
    let mut g = Network::grid(8, 8, 200.0, 1, 50.0, "secondary", true).unwrap();
    let total = g.uturn_pairs().len();
    let interdits = apply_regle(&mut g, Regle::OsmBoulevards);
    eprintln!("[gridlock] osm boulevards : {interdits} demi-tours interdits sur {total}");
    assert!(interdits > 0 && interdits < total);
    // Nominale : V/C a priori de l'arete critique dans [0,7 ; 0,9) pour chaque graine.
    // Critere : aucun vehicule coince, aucune rotation au rouge, tout le monde arrive dans
    // l'heure qui suit. Verifie pour chaque regle de demi-tour (H8). PORTE1-R1 : 9 000 trajets
    // gardes, la demande nominale etant definie par la bande de V/C et non par un nombre de
    // trajets ; a tL = 5 s, V/C 0,77-0,88 (0,73-0,84 a 4 s), toujours dans la bande.
    for regle in regles {
        for (s, (vc, out)) in seeds.iter().zip(grid_runs(9000, &seeds, 1.0, regle)) {
            eprintln!(
                "[gridlock] nominale {} graine={s} V/C a priori={vc:.2} injectes={} arrives={} coinces={} fin={:.0} s",
                regle.label(), out.departed, out.arrived, out.stuck_total, out.end_time_s
            );
            assert!((0.7..0.9).contains(&vc), "demande non nominale : V/C {vc}");
            assert_eq!(
                out.stuck_total,
                0,
                "{} graine {s} : regle du vehicule coince sollicitee",
                regle.label()
            );
            assert_eq!(
                out.rotations_au_rouge,
                0,
                "{} graine {s} : rotation au rouge a demande nominale",
                regle.label()
            );
            assert_eq!(
                out.rotations_cycle,
                0,
                "{} graine {s} : rotation d'anneau plein (N1) a demande nominale",
                regle.label()
            );
            assert_eq!(
                out.arrived,
                out.departed,
                "{} graine {s} : vehicules non arrives",
                regle.label()
            );
        }
    }
    // Surcharge moderee (jam_spacing 7,5 m, decision PM) : point d'essai declare a 12 500 trajets
    // avec tL = 4 s (V/C a priori 1,03-1,09), converti a tL = 5 s par charge_5s : 11 905 trajets
    // (V/C 1,032-1,082 mesure), ancien routage. Critere : vidange complete en <= 3 h pour
    // chaque graine. Ce N'EST PAS un domaine garanti : le V/C a priori ne separe pas les graines
    // tenues des bloquees ; rupture des ~1,07 selon la graine (a 5 s : graine 8 non vidangee a
    // 12 105 trajets, V/C 1,068), 0/10 a forte surcharge (constat, docs/PERF.md). Assertions et
    // bornes inchangees.
    let n_ref = charge_5s(12_500);
    let ref_n = grid_runs(n_ref, &seeds, 3.0, Regle::Permis);
    assert_surcharge_vidangee(n_ref, Regle::Permis, &ref_n, &seeds);
    // Chemin de production (Dijkstra par aretes) avec une liste OSM qui permet tout : sorties
    // identiques octet a octet a la reference au meme point de surcharge.
    let osm_tous = grid_runs(n_ref, &seeds, 3.0, Regle::OsmTous);
    assert_surcharge_vidangee(n_ref, Regle::OsmTous, &osm_tous, &seeds);
    let consts = EdgeConsts::new(&g, &params());
    for (a, b) in ref_n.iter().zip(&osm_tous) {
        assert_eq!(
            parquet_bytes(&g, &consts, std::slice::from_ref(&a.1)).unwrap(),
            parquet_bytes(&g, &consts, std::slice::from_ref(&b.1)).unwrap(),
            "osm (tous permis) differe de la reference"
        );
    }
    // Regles qui interdisent des demi-tours (H8) : domaine REELLEMENT TENU, declare par la meme
    // prescription que la reference (DEC-log 2026-11-18 : plus grand point du balayage au pas de
    // 200 trajets ou les 10 graines vidangent, un pas sous la premiere rupture ; reference :
    // 12 500, rupture 12 700). Balayage H8 (docs/reports/H8_demitours_v2.md) : interdits 10/10 a
    // 11 800 (V/C 1,019-1,082), 8/10 a 12 000 ; osm boulevards 10/10 a 11 800 (V/C 1,008-1,060),
    // 9/10 a 12 000. Le domaine est donc plus etroit avec restrictions : 11 800 trajets, ratifie
    // par PM (DEC-log J1), test synthetique ; converti a tL = 5 s par charge_5s : 11 238 trajets
    // (V/C mesure : interdits 1,022-1,083 ; osm boulevards 1,004-1,061 ; 10/10).
    let n_restr = charge_5s(11_800);
    for regle in [Regle::Interdits, Regle::OsmBoulevards] {
        let runs = grid_runs(n_restr, &seeds, 3.0, regle);
        assert_surcharge_vidangee(n_restr, regle, &runs, &seeds);
    }
    // Au point de la reference (n_ref), CONSTAT imprime, non critere : rupture (a 5 s :
    // interdits 7/10, osm boulevards 10/10 avec coinces). Compteurs verifies.
    for regle in [Regle::Interdits, Regle::OsmBoulevards] {
        let runs = grid_runs(n_ref, &seeds, 3.0, regle);
        for (s, (vc, out)) in seeds.iter().zip(&runs) {
            eprintln!(
                "[gridlock] surcharge {n_ref} {} (constat) graine={s} V/C a priori={vc:.3} arrives={}/{} coinces={} rotations_au_rouge={} fin={:.0} s",
                regle.label(), out.arrived, out.departed, out.stuck_total, out.rotations_au_rouge, out.end_time_s
            );
            assert_compteurs(out);
        }
        let vides = runs.iter().filter(|r| r.1.arrived == r.1.departed).count();
        eprintln!(
            "[gridlock] surcharge {n_ref} {} (constat) vidangees={vides}/10",
            regle.label()
        );
    }
    // Rupture (CONSTAT imprime, non critere), ancien routage : charges de docs/PERF.md (12 900,
    // 14 000 a tL = 4 s) converties par charge_5s, pour des V/C comparables.
    for n in [charge_5s(12_900), charge_5s(14_000)] {
        let runs = grid_runs(n, &seeds, 3.0, Regle::Permis);
        let vc_min = runs.iter().map(|r| r.0).fold(f64::INFINITY, f64::min);
        let vc_max = runs.iter().map(|r| r.0).fold(0.0, f64::max);
        let vides = runs.iter().filter(|r| r.1.arrived == r.1.departed).count();
        eprintln!(
            "[gridlock] rupture (constat) n={n} V/C a priori={vc_min:.2}-{vc_max:.2} vidangees={vides}/10"
        );
    }
    // Forte surcharge (V/C a priori ~1,5) : CONSTAT, non critere. Itineraires figes + stockage
    // borne => interblocage durable ; chiffres rapportes dans docs/PERF.md.
    let (vc, out) = grid_run_mode(charge_5s(18_000), 1, 4.0, Regle::Permis);
    eprintln!(
        "[gridlock] forte surcharge (constat) V/C a priori={vc:.2} injectes={} arrives={} coinces={} fin={:.0} s",
        out.departed, out.arrived, out.stuck_total, out.end_time_s
    );
}

#[test]
fn t5b_regle_du_vehicule_coince_debloque_un_anneau() {
    // Anneau de 4 aretes a sens unique, stockage 1 chacune, une voiture par arete voulant
    // faire 3 aretes : interblocage strict. Avant N1, seule la regle des 300 s le resolvait ;
    // depuis N1 (decision PM), l'anneau plein tourne apres cycle_stuck_time (30 s) : trois
    // rotations, chacune comptee dans `rotations_cycle`, le tout avant stuck_time.
    let p = params();
    let len = p.vehicle.jam_spacing_m; // stockage = 1
    let xy = vec![(0.0, 0.0), (len, 0.0), (len, len), (0.0, len)];
    let edges = (0..4)
        .map(|i| Edge {
            id: i as i32,
            from: i,
            to: (i + 1) % 4,
            length_m: len,
            lanes: 1,
            free_speed_mps: 50.0 / 3.6,
            highway: "test".into(),
            capacity_factor: 1.0,
        })
        .collect();
    let net = Network::new((0..4).collect(), xy, vec![false; 4], edges).unwrap();
    let trips: Vec<Trip> = (0..4)
        .map(|i| Trip {
            origin: i,
            dest: (i + 3) % 4,
            depart_s: 0.0,
        })
        .collect();
    let w = World::new(net, p.clone(), SignalTable::none(4), trips);
    let cfg = SimConfig {
        start_s: 0.0,
        end_s: 1.0,
        max_drain_s: 3600.0,
        no_block_box: false,
        node_rules: twin_core::sim::NodeRules::OFF,
    };
    let out = run_one(w.sc(), cfg, 1).unwrap();
    eprintln!(
        "[coince] anneau : arrives={} coinces={} fin={:.0} s",
        out.arrived, out.stuck_total, out.end_time_s
    );
    assert_eq!(out.arrived, 4);
    assert!(out.stuck_total >= 1);
    assert!(out.end_time_s >= p.engine.cycle_stuck_time_s());
    assert!(out.end_time_s < p.engine.stuck_time_s);
    assert_eq!(out.rotations_cycle, 3, "trois rotations de l'anneau plein");
    assert_eq!(out.stuck_total, 12, "trois rotations de quatre vehicules");
    assert_compteurs(&out);
}

#[test]
fn t5c_anneau_plein_tourne_a_cycle_stuck_time() {
    // Meme anneau, pas a pas : premier declenchement (rotation N1) entre cycle_stuck_time et
    // cycle_stuck_time + 2 dt apres le debut du blocage (jamais avant). Le declenchement a
    // stuck_time d'un vehicule hors anneau est verifie par t5d.
    let p = params();
    let len = p.vehicle.jam_spacing_m;
    let xy = vec![(0.0, 0.0), (len, 0.0), (len, len), (0.0, len)];
    let edges = (0..4)
        .map(|i| Edge {
            id: i as i32,
            from: i,
            to: (i + 1) % 4,
            length_m: len,
            lanes: 1,
            free_speed_mps: 50.0 / 3.6,
            highway: "test".into(),
            capacity_factor: 1.0,
        })
        .collect();
    let net = Network::new((0..4).collect(), xy, vec![false; 4], edges).unwrap();
    let trips: Vec<Trip> = (0..4)
        .map(|i| Trip {
            origin: i,
            dest: (i + 3) % 4,
            depart_s: 0.0,
        })
        .collect();
    let w = World::new(net, p.clone(), SignalTable::none(4), trips);
    let cfg = SimConfig {
        start_s: 0.0,
        end_s: 1.0,
        max_drain_s: 3600.0,
        no_block_box: false,
        node_rules: twin_core::sim::NodeRules::OFF,
    };
    let mut sim = Sim::new(w.sc(), cfg, 1).unwrap();
    let mut first_block = None;
    let mut first_stuck = None;
    while sim.time() < 1200.0 && first_stuck.is_none() {
        let t = sim.time();
        sim.step();
        if first_block.is_none() {
            first_block = sim
                .edge_states()
                .iter()
                .filter_map(|s| s.blocked_since)
                .reduce(f64::min);
        }
        if sim.stuck_total() > 0 {
            first_stuck = Some(t);
        }
    }
    let (b, s) = (first_block.unwrap(), first_stuck.unwrap());
    let dt = p.engine.dt_s;
    let ct = p.engine.cycle_stuck_time_s();
    eprintln!("[coince] anneau : blocage a {b} s, premiere rotation au pas {s} s");
    assert!(
        s - b >= ct - 1e-9 && s - b <= ct + 2.0 * dt,
        "rotation apres {} s de blocage (attendu ~{ct} s)",
        s - b
    );
}

#[test]
fn t5d_vehicule_isole_coince_declenche_a_stuck_time() {
    // Chaine sans anneau : e0 -> e1 -> e2 (stockage 1 chacune), e2 tres lente (sortie a vide
    // 750 s). B (e1 -> e2) et A (e0 -> e1) sont bloques par une arete pleine dont la tete n'est
    // pas prete : aucun anneau, la regle N1 ne s'applique pas. Premier declenchement entre
    // stuck_time et stuck_time + 2 dt apres le debut du blocage (passage force S+1), aucune
    // rotation de cycle.
    let p = params();
    let len = p.vehicle.jam_spacing_m;
    let xy = vec![(0.0, 0.0), (len, 0.0), (2.0 * len, 0.0), (3.0 * len, 0.0)];
    let edges = (0..3)
        .map(|i| Edge {
            id: i as i32,
            from: i,
            to: i + 1,
            length_m: len,
            lanes: 1,
            free_speed_mps: if i == 2 { len / 750.0 } else { 50.0 / 3.6 },
            highway: "test".into(),
            capacity_factor: 1.0,
        })
        .collect();
    let net = Network::new((0..4).collect(), xy, vec![false; 4], edges).unwrap();
    let trips = vec![
        Trip {
            origin: 2,
            dest: 2,
            depart_s: 0.0,
        },
        Trip {
            origin: 1,
            dest: 2,
            depart_s: 0.0,
        },
        Trip {
            origin: 0,
            dest: 1,
            depart_s: 0.0,
        },
    ];
    let w = World::new(net, p.clone(), SignalTable::none(3), trips);
    let cfg = SimConfig {
        start_s: 0.0,
        end_s: 1.0,
        max_drain_s: 3600.0,
        no_block_box: false,
        node_rules: twin_core::sim::NodeRules::OFF,
    };
    let mut sim = Sim::new(w.sc(), cfg, 1).unwrap();
    let mut first_block = None;
    let mut first_stuck = None;
    while sim.time() < 1200.0 && first_stuck.is_none() {
        let t = sim.time();
        sim.step();
        if first_block.is_none() {
            first_block = sim
                .edge_states()
                .iter()
                .filter_map(|s| s.blocked_since)
                .reduce(f64::min);
        }
        if sim.stuck_total() > 0 {
            first_stuck = Some(t);
        }
    }
    let (b, s) = (first_block.unwrap(), first_stuck.unwrap());
    let dt = p.engine.dt_s;
    eprintln!("[coince] isole : blocage a {b} s, premier declenchement au pas {s} s");
    assert!(
        s - b >= p.engine.stuck_time_s - 1e-9 && s - b <= p.engine.stuck_time_s + 2.0 * dt,
        "declenchement apres {} s de blocage",
        s - b
    );
    let out = sim.run();
    assert_eq!(out.arrived, 3);
    assert_eq!(out.rotations_cycle, 0);
    assert_eq!(out.rotations_au_rouge, 0);
    assert_compteurs(&out);
}

// ---------------------------------------------------------------- Capacite au feu

/// Vehicules sortis en 2e heure d'une approche saturee, plan a bornes de vert fractionnaires.
fn signal_throughput(dt: f64) -> (f64, f64) {
    let mut iso = isolated();
    iso.params.engine.dt_s = dt;
    let p = &iso.params;
    let s = p.sat_flow_vps_per_lane();
    // Demande 2 s sur l'approche 0 seule : file permanente.
    let mut rng = ChaCha8Rng::seed_from_u64(3);
    let trips: Vec<Trip> = poisson_arrivals(2.0 * s, 0.0, 7200.0, &mut rng)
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
    let expected = s * plan.effective_green(0) / plan.cycle_s * 3600.0;
    let signals = SignalTable::from_plans(4, vec![plan]).unwrap();
    let consts = EdgeConsts::new(&iso.net, p);
    let routes = shortest_routes(&iso.net, &trips, &free_flow_costs(&iso.net, &consts));
    let sc = Scenario {
        net: &iso.net,
        params: p,
        signals: &signals,
        trips: &trips,
        routes: &routes,
    };
    let cfg = SimConfig {
        start_s: 0.0,
        end_s: 7200.0,
        max_drain_s: 0.0,
        no_block_box: false,
        node_rules: twin_core::sim::NodeRules::OFF,
    };
    let out = run_one(sc, cfg, 1).unwrap();
    (f64::from(out.stats[1][0].exits), expected)
}

#[test]
fn capacite_au_feu_egale_s_g_sur_c() {
    for dt in [1.0, 5.0] {
        let (q, expected) = signal_throughput(dt);
        eprintln!("[feu] dt={dt} s : debit {q} veh/h, s.g/C = {expected:.1} veh/h");
        assert!(
            (q - expected).abs() <= 0.01 * expected,
            "dt={dt} : debit {q} != s.g/C {expected:.1}"
        );
    }
}

// ---------------------------------------------------------------- Graine de simulation

#[test]
fn graine_de_simulation_influe_a_demande_fixe() {
    // Meme demande congestionnee, deux graines de simulation : sorties differentes. La graine
    // de simulation ne tire que l'ordre de service des aretes entrantes ; l'IC du memoire doit
    // aussi faire varier la graine de demande (voir docs/PERF.md).
    let w = grid_world(12_000, 7);
    let a = run_one(w.sc(), PEAK, 1).unwrap();
    let b = run_one(w.sc(), PEAK, 2).unwrap();
    assert_ne!(a.stats, b.stats, "graine de simulation sans effet");
    let lost = |o: &SimOutput| o.stats.iter().flatten().map(|s| s.lost_s).sum::<f64>();
    eprintln!(
        "[graine] temps perdu total : graine 1 = {:.0} s, graine 2 = {:.0} s",
        lost(&a),
        lost(&b)
    );
}

// ---------------------------------------------------------------- Unitaires

#[test]
fn webster_formule_et_plan() {
    let p = params();
    // Formule seule (L explicite) : (1,5 x 8 + 5) / (1 - 0,6) = 42,5 s.
    assert!((webster_cycle(8.0, 0.6) - 42.5).abs() < 1e-12);
    // PORTE1-R1 : L = n x tL lu dans les parametres (5 s par phase dans data/params.toml, synchro
    // verifiee par tests/fixture_sync.rs), jamais code en dur.
    let tl = p.signals.lost_time_per_phase_s;
    let l = 2.0 * tl;
    let c0 = webster_cycle(l, 0.6);
    let c = c0.clamp(p.signals.cycle_min_s, p.signals.cycle_max_s);
    let pl = webster_plan(
        0,
        vec![vec![0], vec![1]],
        &[0.3, 0.3],
        None,
        &p.signals,
        PlanSource::Test,
    )
    .unwrap();
    // C = C0 borne a [cycle_min, cycle_max] (tL = 5 s : C0 = (15 + 5) / 0,4 = 50 s ; tL = 4 s :
    // 42,5 s borne a 50 s) ; verts effectifs egaux ; somme = C - L.
    assert!((pl.cycle_s - c).abs() < 1e-9);
    let g0 = pl.effective_green(0);
    assert!((g0 - pl.effective_green(1)).abs() < 1e-9);
    assert!((2.0 * g0 - (c - l)).abs() < 1e-9);
    // Vert effectif de la phase 0 = [tL, tL + g0) : tout le temps perdu au debut du vert
    // (Plan::from_greens) ; t = 30 s tombe dans la phase 1 (debut a g0 + 2 tL >= 30 s pour
    // tL >= 4 s, C = 50 s).
    assert!(!pl.is_green(0, 0.0) && !pl.is_green(0, tl - 0.5));
    assert!(pl.is_green(0, tl) && pl.is_green(0, tl + g0 - 0.5));
    assert!(!pl.is_green(0, tl + g0) && !pl.is_green(0, 30.0));
}

#[test]
fn routage_plus_court_en_temps() {
    let p = params();
    let net = Network::grid(3, 3, 100.0, 1, 50.0, "residential", false).unwrap();
    let consts = EdgeConsts::new(&net, &p);
    let o = net.out_edges[0][0];
    let d = net.in_edges[8][0];
    let trips = [Trip {
        origin: o,
        dest: d,
        depart_s: 0.0,
    }];
    let r = shortest_routes(&net, &trips, &free_flow_costs(&net, &consts));
    let path = &r.paths[r.trip_route[0].unwrap() as usize];
    assert_eq!(path.len(), 4); // 4 aretes de 100 m de 0 a 8
    for w in path.windows(2) {
        assert_eq!(net.edges[w[0] as usize].to, net.edges[w[1] as usize].from);
    }
}

/// Balayage de demande sur la grille (diagnostic, ignore) : PT_N (liste de trajets, virgules),
/// PT_JAM (espacement en file, m ; defaut : fixture), PT_TL (temps perdu par phase, s ; defaut :
/// fixture), 10 graines, vidange 3 h. Sert a declarer
/// le domaine de surcharge de t5 (docs/PERF.md).
#[test]
#[ignore]
fn balayage_surcharge_grille() {
    let ns: Vec<usize> = std::env::var("PT_N")
        .unwrap_or_else(|_| "13000".into())
        .split(',')
        .map(|x| x.trim().parse().unwrap())
        .collect();
    let mut p = params();
    if let Ok(j) = std::env::var("PT_JAM") {
        p.vehicle.jam_spacing_m = j.parse().unwrap();
    }
    // PT_TL : temps perdu par phase (s ; defaut : fixture). Diagnostic PORTE1-R1 : comparer les
    // charges declarees avec 4 s (DEC-log 2026-11-18) a celles avec 5 s (data/params.toml).
    if let Ok(t) = std::env::var("PT_TL") {
        p.signals.lost_time_per_phase_s = t.parse().unwrap();
    }
    // Regle de demi-tour (H8) : PT_REGLE = permis (defaut, ancien routage, comparable aux
    // balayages de docs/PERF.md) | interdits | osm_boulevards | osm_tous.
    let regle = match std::env::var("PT_REGLE").as_deref() {
        Ok("interdits") => Regle::Interdits,
        Ok("osm_boulevards") => Regle::OsmBoulevards,
        Ok("osm_tous") => Regle::OsmTous,
        Ok("permis") | Err(_) => Regle::Permis,
        Ok(x) => panic!("PT_REGLE inconnue : {x}"),
    };
    let seeds: Vec<u64> = (1..=10).collect();
    for n in ns {
        let rows: Vec<(u64, f64, SimOutput)> = seeds
            .par_iter()
            .map(|&s| {
                let mut net = Network::grid(8, 8, 200.0, 1, 50.0, "secondary", true).unwrap();
                apply_regle(&mut net, regle);
                let signals = SignalTable::reconstruct(&net, &p).unwrap();
                let trips = synthetic_trips(&net, n, 8.0 * 3600.0, 9.0 * 3600.0, &[], s);
                let w = World::new(net, p.clone(), signals, trips);
                let cfg = SimConfig {
                    max_drain_s: 3.0 * 3600.0,
                    no_block_box: false,
                    node_rules: twin_core::sim::NodeRules::OFF,
                    ..PEAK
                };
                (s, vc_a_priori(&w), run_one(w.sc(), cfg, s).unwrap())
            })
            .collect();
        for (s, vc, o) in rows {
            eprintln!(
                "[balayage] regle={} jam={} n={n} graine={s} vc={vc:.3} vide={} arrives={} coinces={} rotations_au_rouge={}",
                regle.label(),
                p.vehicle.jam_spacing_m,
                o.arrived == o.departed,
                o.arrived,
                o.stuck_total,
                o.rotations_au_rouge
            );
        }
    }
}

// ------------------------------------------- P4-nuit-4 : regles de noeud proposees (option)

/// P4-nuit-4 : les tests 1 (conservation a chaque pas), 4 (determinisme) et 5 (pas de blocage
/// a demande nominale) tiennent avec les deux regles de noeud proposees actives
/// (`origin_yield` + `merge_priority`), desactivees par defaut.
#[test]
fn p4n4_regles_de_noeud_conservation_determinisme_t5() {
    use twin_core::sim::NodeRules;
    let rules = NodeRules {
        origin_yield: true,
        merge_priority: true,
    };
    // 1. Conservation a chaque pas, en surcharge.
    let w = grid_world(14_000, 7);
    let cfg = SimConfig {
        max_drain_s: 3.0 * 3600.0,
        node_rules: rules,
        ..PEAK
    };
    let mut sim = Sim::new(w.sc(), cfg, 1).unwrap();
    let mut max_over = 0usize;
    while sim.time() < cfg.end_s + cfg.max_drain_s {
        sim.step();
        let en_cours = sim.count_waiting() + sim.count_on_edges();
        assert_eq!(sim.departed(), sim.arrived() + en_cours, "conservation");
        match sim.check_invariants() {
            Ok(over) => max_over = max_over.max(over),
            Err(m) => panic!("invariant viole : {m}"),
        }
    }
    let out = sim.finish();
    assert_eq!(out.departed + out.unroutable, 14_000);
    assert!(max_over <= 1, "stockage depasse de {max_over} vehicules");
    // 4. Determinisme bit a bit (sequentiel et parallele).
    let w = grid_world(3000, 42);
    let consts = EdgeConsts::new(&w.net, &w.params);
    let c = SimConfig {
        node_rules: rules,
        ..PEAK
    };
    let a = run_one(w.sc(), c, 42).unwrap();
    let b = run_one(w.sc(), c, 42).unwrap();
    let ba = parquet_bytes(&w.net, &consts, std::slice::from_ref(&a)).unwrap();
    assert_eq!(ba, parquet_bytes(&w.net, &consts, &[b]).unwrap());
    let par = run_seeds(w.sc(), c, &[42, 43]).unwrap();
    assert_eq!(parquet_bytes(&w.net, &consts, &par[..1]).unwrap(), ba);
    // 5. Demande nominale (9 000 trajets, V/C 0,7-0,9) : aucun coince, tout le monde arrive.
    let seeds: Vec<u64> = (1..=10).collect();
    let runs: Vec<(f64, SimOutput)> = seeds
        .par_iter()
        .map(|&s| {
            let w = grid_world_mode(9000, s, Regle::OsmTous);
            let cfg = SimConfig {
                node_rules: rules,
                ..PEAK
            };
            (vc_a_priori(&w), run_one(w.sc(), cfg, s).unwrap())
        })
        .collect();
    for (s, (vc, out)) in seeds.iter().zip(runs) {
        eprintln!(
            "[p4n4] nominale graine={s} V/C={vc:.2} injectes={} arrives={} coinces={}",
            out.departed, out.arrived, out.stuck_total
        );
        assert!((0.7..0.9).contains(&vc));
        assert_eq!(out.stuck_total, 0, "graine {s} : coince");
        assert_eq!(out.rotations_au_rouge, 0);
        assert_eq!(out.arrived, out.departed, "graine {s} : non vidange");
    }
}
