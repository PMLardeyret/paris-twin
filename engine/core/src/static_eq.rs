//! S5 (ADR-010 p.22c) : affectation STATIQUE a l'equilibre (Wardrop, utilisateur) sur Paris
//! entier, a la place du plus court chemin a vide, pour les itineraires a priori dont la
//! frontiere figee tire ses flux d'entree.
//!
//! Probleme, par heure de depart h (independant d'une heure a l'autre) : demande d(o, d) = nombre
//! de trajets partis dans [h, h + 1) entre l'arete d'origine o et l'arete de destination d
//! (vehicules / heure). Tout le trajet charge l'heure de son depart (statique : pas de
//! propagation entre heures, limite declaree). Cout d'une arete (formule BPR, Bureau of Public
//! Roads 1964, *Traffic Assignment Manual*) :
//!
//! `t_e(x) = t0_e * (1 + alpha * (x / c_e)^beta)`
//!
//! - t0_e = cout de routage du moteur (temps a vide + retard de feu uniforme r^2 / 2C,
//!   `routing::routing_costs`) ;
//! - c_e = capacite d'ecoulement (debit de saturation x voies x facteur, `EdgeConsts::cap_vps`,
//!   params.toml), multipliee par la part de vert effectif g / C si l'arete est reglee par un feu
//!   (capacite d'un groupe de voies a feu, HCM) ;
//! - alpha, beta : passes par l'appelant (aucune valeur codee ici).
//!
//! Methode : Frank-Wolfe avec recherche lineaire exacte (bissection sur la derivee de l'objectif
//! de Beckmann), flux par itineraire conserves (chaque tout-ou-rien ajoute ou renforce un
//! itineraire de son couple OD ; la decomposition par itineraire est exacte). Iteration 0 = tout
//! ou rien sur t0 (= plus court chemin a vide, routage V1). Plus courts chemins par aretes avec la
//! regle des demi-tours du reseau (`Network::turn_allowed`), arret des que toutes les
//! destinations de l'origine sont fixees ; departage deterministe (cout, arete).
//!
//! Convergence : ecart relatif RG = (sum_e x_e t_e(x) - sum_od d * SP_od(t(x))) / sum_e x_e t_e(x),
//! arret si RG < `rel_gap` ou apres `max_iterations` pas (non converge, rapporte).
//!
//! Discretisation : les flux par itineraire d'un couple OD a n trajets sont convertis en n
//! itineraires par tirage systematique (trajet j -> itineraire couvrant la position j + u du
//! cumul des flux, u uniforme par (graine, heure, o, d)) : sans biais, n exact. L'ecart des flux
//! discrets aux flux d'equilibre est mesure et rapporte.
//!
//! Determinisme : sommes sequentielles dans un ordre fixe (heures, origines, OD tries) ; rayon
//! ne parallelise que des calculs independants dont les resultats sont rassembles dans l'ordre.

use crate::demand::Trip;
use crate::error::{invalid, Result};
use crate::network::{EdgeConsts, Network};
use crate::routing::Routes;
use crate::signals::SignalTable;
use rayon::prelude::*;
use std::cmp::Reverse;
use std::collections::{BTreeMap, BinaryHeap, HashMap};
use std::time::Instant;

const NONE: u32 = u32::MAX;
/// Pas de bissection de la recherche lineaire (largeur finale 2^-50).
const LINE_SEARCH_STEPS: u32 = 50;

/// Reglage de l'affectation statique.
#[derive(Debug, Clone, Copy, PartialEq, serde::Serialize)]
pub struct StaticConfig {
    /// Coefficient BPR.
    pub bpr_alpha: f64,
    /// Exposant BPR.
    pub bpr_beta: f64,
    /// Arret quand l'ecart relatif passe sous cette valeur.
    pub rel_gap: f64,
    /// Nombre maximal de pas de Frank-Wolfe par heure.
    pub max_iterations: u32,
}

impl StaticConfig {
    pub fn validate(&self) -> Result<()> {
        if !(self.bpr_alpha.is_finite() && self.bpr_alpha >= 0.0) {
            return invalid("affectation statique : bpr_alpha fini et >= 0");
        }
        if !(self.bpr_beta.is_finite() && self.bpr_beta >= 1.0) {
            return invalid("affectation statique : bpr_beta fini et >= 1");
        }
        if !(self.rel_gap.is_finite() && self.rel_gap > 0.0) {
            return invalid("affectation statique : rel_gap > 0");
        }
        Ok(())
    }

    /// Cout BPR d'une arete.
    #[inline]
    pub fn bpr(&self, t0: f64, x: f64, c: f64) -> f64 {
        t0 * (1.0 + self.bpr_alpha * (x / c).powf(self.bpr_beta))
    }
}

/// Capacite BPR par arete (veh/h) : `cap_vps` x 3600, x g/C si l'arete est reglee par un feu.
/// Renvoie aussi le nombre d'aretes a feu sans vert effectif (capacite nominale gardee, compte
/// rapporte, jamais silencieux).
pub fn bpr_capacity_vph(
    net: &Network,
    consts: &EdgeConsts,
    signals: &SignalTable,
) -> (Vec<f64>, usize) {
    let mut fallback = 0usize;
    let cap = (0..net.edges.len())
        .map(|e| {
            let base = consts.cap_vps[e] * 3600.0;
            match signals.edge_signal.get(e).copied().flatten() {
                None => base,
                Some((pi, k)) => {
                    let pl = &signals.plans[pi as usize];
                    let share = pl.effective_green(k as usize) / pl.cycle_s;
                    if share.is_finite() && share > 0.0 {
                        base * share.min(1.0)
                    } else {
                        fallback += 1;
                        base
                    }
                }
            }
        })
        .collect();
    (cap, fallback)
}

/// Journal d'une heure.
#[derive(Debug, Clone, serde::Serialize)]
pub struct HourLog {
    pub hour: i64,
    pub trips: u64,
    pub ods: u64,
    /// Trajets dont la destination est inatteignable (non affectes).
    pub unroutable_trips: u64,
    /// Pas de Frank-Wolfe effectues.
    pub iterations: u32,
    pub converged: bool,
    /// Ecart relatif de la solution rendue.
    pub rel_gap: f64,
    /// Ecart relatif avant chaque pas (indice 0 : solution tout ou rien a vide).
    pub gaps: Vec<f64>,
    /// Pas de la recherche lineaire.
    pub lambdas: Vec<f64>,
    /// Itineraires distincts a flux > 0.
    pub n_paths: u64,
    /// Vehicule-heures sum x t(x) / 3600 a l'equilibre et sum x t0 / 3600.
    pub vht_h: f64,
    pub vht_free_h: f64,
    /// Max de x / c et nombre d'aretes a x / c > 1.
    pub max_vc: f64,
    pub edges_vc_gt1: u64,
    /// Part des vehicule-km (flux x longueur) deplacee par rapport au tout ou rien a vide :
    /// sum |x - x0| / (2 sum x0).
    pub shift_vs_free: f64,
    pub secs: f64,
}

/// Solution d'une heure.
#[derive(Debug, Clone)]
pub struct HourSolution {
    pub hour: i64,
    /// Couples OD tries (origine, destination) et demande (trajets).
    ods: Vec<(usize, usize)>,
    demand: Vec<f64>,
    pool: Vec<Vec<u32>>,
    /// Itineraires du couple (indice dans `pool`, flux) ; vide : inatteignable.
    od_paths: Vec<Vec<(u32, f64)>>,
    /// Flux d'equilibre par arete (veh/h).
    pub flow: Vec<f64>,
    pub log: HourLog,
}

/// Affectation de toutes les heures.
#[derive(Debug, Clone)]
pub struct StaticEq {
    pub hours: Vec<HourSolution>,
    pub cfg: StaticConfig,
}

/// Dijkstra par aretes depuis `o`, arret des que les cibles sont fixees.
struct Scratch {
    lab: Vec<f64>,
    pred: Vec<u32>,
    stamp: Vec<u32>,
    cur: u32,
    touched: Vec<u32>,
    heap: BinaryHeap<Reverse<(u64, u32)>>,
}

impl Scratch {
    fn new(m: usize) -> Self {
        Self {
            lab: vec![f64::INFINITY; m],
            pred: vec![NONE; m],
            stamp: vec![0; m],
            cur: 0,
            touched: Vec::new(),
            heap: BinaryHeap::new(),
        }
    }

    /// Itineraires o -> chaque cible (aretes incluses) ; None si inatteignable.
    fn run(
        &mut self,
        net: &Network,
        o: usize,
        cost: &[f64],
        targets: &[usize],
    ) -> Vec<Option<Vec<u32>>> {
        for &e in &self.touched {
            self.lab[e as usize] = f64::INFINITY;
            self.pred[e as usize] = NONE;
        }
        self.touched.clear();
        self.heap.clear();
        self.cur = self.cur.wrapping_add(1);
        if self.cur == 0 {
            self.stamp.iter_mut().for_each(|s| *s = 0);
            self.cur = 1;
        }
        let mut remaining = 0usize;
        for &d in targets {
            if self.stamp[d] != self.cur {
                self.stamp[d] = self.cur;
                remaining += 1;
            }
        }
        self.lab[o] = 0.0;
        self.touched.push(o as u32);
        self.heap.push(Reverse((0f64.to_bits(), o as u32)));
        while let Some(Reverse((dbits, e))) = self.heap.pop() {
            let e = e as usize;
            let d = f64::from_bits(dbits);
            if d > self.lab[e] {
                continue;
            }
            if self.stamp[e] == self.cur {
                // Cible fixee (une seule fois : les doublons du tas ont un cout plus grand).
                self.stamp[e] = self.cur.wrapping_sub(1);
                remaining -= 1;
                if remaining == 0 {
                    break;
                }
            }
            for &f in &net.out_edges[net.edges[e].to] {
                if !net.turn_allowed(e, f) {
                    continue;
                }
                let nd = d + cost[f];
                if nd < self.lab[f] {
                    if self.lab[f].is_infinite() {
                        self.touched.push(f as u32);
                    }
                    self.lab[f] = nd;
                    self.pred[f] = e as u32;
                    self.heap.push(Reverse((nd.to_bits(), f as u32)));
                }
            }
        }
        targets
            .iter()
            .map(|&d| {
                if !self.lab[d].is_finite() {
                    return None;
                }
                let mut path = vec![d as u32];
                let mut e = d;
                while e != o {
                    let p = self.pred[e];
                    if p == NONE {
                        return None;
                    }
                    path.push(p);
                    e = p as usize;
                }
                path.reverse();
                Some(path)
            })
            .collect()
    }
}

/// Tout ou rien : itineraire le plus court de chaque OD (ordre des OD).
fn all_or_nothing(
    net: &Network,
    groups: &[(usize, Vec<usize>)],
    ods: &[(usize, usize)],
    cost: &[f64],
) -> Vec<Option<Vec<u32>>> {
    let solved: Vec<Vec<(usize, Option<Vec<u32>>)>> = groups
        .par_iter()
        .map_init(
            || Scratch::new(net.edges.len()),
            |s, (o, idx)| {
                let targets: Vec<usize> = idx.iter().map(|&k| ods[k].1).collect();
                idx.iter()
                    .copied()
                    .zip(s.run(net, *o, cost, &targets))
                    .collect()
            },
        )
        .collect();
    let mut out = vec![None; ods.len()];
    for g in solved {
        for (k, p) in g {
            out[k] = p;
        }
    }
    out
}

fn path_cost(p: &[u32], cost: &[f64]) -> f64 {
    p.iter().map(|&e| cost[e as usize]).sum()
}

/// Recherche lineaire exacte de Frank-Wolfe : racine de sum (y - x) t(x + l (y - x)) sur [0, 1].
fn line_search(x: &[f64], y: &[f64], t0: &[f64], cap: &[f64], cfg: &StaticConfig) -> f64 {
    let changed: Vec<usize> = (0..x.len()).filter(|&e| x[e] != y[e]).collect();
    let g = |l: f64| -> f64 {
        changed
            .iter()
            .map(|&e| {
                let dx = y[e] - x[e];
                dx * cfg.bpr(t0[e], x[e] + l * dx, cap[e])
            })
            .sum()
    };
    if changed.is_empty() || g(1.0) <= 0.0 {
        return 1.0;
    }
    let (mut lo, mut hi) = (0.0f64, 1.0f64);
    for _ in 0..LINE_SEARCH_STEPS {
        let mid = 0.5 * (lo + hi);
        if g(mid) <= 0.0 {
            lo = mid;
        } else {
            hi = mid;
        }
    }
    0.5 * (lo + hi)
}

fn solve_hour(
    net: &Network,
    t0: &[f64],
    cap: &[f64],
    hour: i64,
    trips: &[&Trip],
    cfg: &StaticConfig,
) -> HourSolution {
    let clock = Instant::now();
    let m = net.edges.len();
    let mut od_count: BTreeMap<(usize, usize), u64> = BTreeMap::new();
    for t in trips {
        *od_count.entry((t.origin, t.dest)).or_insert(0) += 1;
    }
    let ods: Vec<(usize, usize)> = od_count.keys().copied().collect();
    let demand: Vec<f64> = od_count.values().map(|&n| n as f64).collect();
    let mut by_o: BTreeMap<usize, Vec<usize>> = BTreeMap::new();
    for (k, &(o, _)) in ods.iter().enumerate() {
        by_o.entry(o).or_default().push(k);
    }
    let groups: Vec<(usize, Vec<usize>)> = by_o.into_iter().collect();
    let mut pool: Vec<Vec<u32>> = Vec::new();
    let mut od_paths: Vec<Vec<(u32, f64)>> = vec![Vec::new(); ods.len()];
    let mut x = vec![0.0f64; m];
    // Iteration 0 : tout ou rien a vide.
    let aon0 = all_or_nothing(net, &groups, &ods, t0);
    let mut unroutable = 0u64;
    for (k, p) in aon0.into_iter().enumerate() {
        match p {
            Some(p) => {
                for &e in &p {
                    x[e as usize] += demand[k];
                }
                od_paths[k].push((pool.len() as u32, demand[k]));
                pool.push(p);
            }
            None => unroutable += demand[k] as u64,
        }
    }
    let x_free = x.clone();
    let mut gaps = Vec::new();
    let mut lambdas = Vec::new();
    let mut converged = false;
    let mut iterations = 0u32;
    let mut cost: Vec<f64> = (0..m).map(|e| cfg.bpr(t0[e], x[e], cap[e])).collect();
    let mut rel_gap;
    loop {
        let aon = all_or_nothing(net, &groups, &ods, &cost);
        let total: f64 = (0..m).map(|e| x[e] * cost[e]).sum();
        let mut sp = 0.0f64;
        let mut y = vec![0.0f64; m];
        for (k, p) in aon.iter().enumerate() {
            if let (Some(p), false) = (p, od_paths[k].is_empty()) {
                sp += demand[k] * path_cost(p, &cost);
                for &e in p {
                    y[e as usize] += demand[k];
                }
            }
        }
        rel_gap = if total > 0.0 {
            ((total - sp) / total).max(0.0)
        } else {
            0.0
        };
        gaps.push(rel_gap);
        if rel_gap < cfg.rel_gap {
            converged = true;
            break;
        }
        if iterations >= cfg.max_iterations {
            break;
        }
        let lambda = line_search(&x, &y, t0, cap, cfg);
        lambdas.push(lambda);
        iterations += 1;
        for e in 0..m {
            x[e] += lambda * (y[e] - x[e]);
        }
        for (k, p) in aon.into_iter().enumerate() {
            let Some(p) = p else { continue };
            if od_paths[k].is_empty() {
                continue;
            }
            let mut found = false;
            for (id, f) in od_paths[k].iter_mut() {
                *f *= 1.0 - lambda;
                if pool[*id as usize] == p {
                    *f += lambda * demand[k];
                    found = true;
                }
            }
            if !found {
                od_paths[k].push((pool.len() as u32, lambda * demand[k]));
                pool.push(p);
            }
        }
        for e in 0..m {
            cost[e] = cfg.bpr(t0[e], x[e], cap[e]);
        }
    }
    let vht: f64 = (0..m).map(|e| x[e] * cost[e]).sum::<f64>() / 3600.0;
    let vht_free: f64 = (0..m).map(|e| x[e] * t0[e]).sum::<f64>() / 3600.0;
    let vc: Vec<f64> = (0..m).map(|e| x[e] / cap[e]).collect();
    let len = |e: usize| net.edges[e].length_m;
    let vkm0: f64 = (0..m).map(|e| x_free[e] * len(e)).sum();
    let dvkm: f64 = (0..m).map(|e| (x[e] - x_free[e]).abs() * len(e)).sum();
    let n_paths = od_paths
        .iter()
        .map(|v| v.iter().filter(|(_, f)| *f > 0.0).count() as u64)
        .sum();
    let log = HourLog {
        hour,
        trips: trips.len() as u64,
        ods: ods.len() as u64,
        unroutable_trips: unroutable,
        iterations,
        converged,
        rel_gap,
        gaps,
        lambdas,
        n_paths,
        vht_h: vht,
        vht_free_h: vht_free,
        max_vc: vc.iter().copied().fold(0.0, f64::max),
        edges_vc_gt1: vc.iter().filter(|v| **v > 1.0).count() as u64,
        shift_vs_free: if vkm0 > 0.0 { dvkm / (2.0 * vkm0) } else { 0.0 },
        secs: clock.elapsed().as_secs_f64(),
    };
    HourSolution {
        hour,
        ods,
        demand,
        pool,
        od_paths,
        flow: x,
        log,
    }
}

/// Affectation statique a l'equilibre, heure de depart par heure de depart. `t0` : couts a vide
/// (s) ; `cap_vph` : capacites BPR (veh/h, > 0).
pub fn static_equilibrium(
    net: &Network,
    t0: &[f64],
    cap_vph: &[f64],
    trips: &[Trip],
    cfg: &StaticConfig,
) -> Result<StaticEq> {
    cfg.validate()?;
    let m = net.edges.len();
    if t0.len() != m || t0.iter().any(|c| !(c.is_finite() && *c >= 0.0)) {
        return invalid("affectation statique : couts a vide absents ou invalides");
    }
    if cap_vph.len() != m || cap_vph.iter().any(|c| !(c.is_finite() && *c > 0.0)) {
        return invalid("affectation statique : capacites absentes ou non positives");
    }
    let mut by_hour: BTreeMap<i64, Vec<&Trip>> = BTreeMap::new();
    for t in trips {
        if !t.depart_s.is_finite() || t.origin >= m || t.dest >= m {
            return invalid("affectation statique : trajet invalide");
        }
        by_hour
            .entry((t.depart_s / 3600.0).floor() as i64)
            .or_default()
            .push(t);
    }
    let hours: Vec<(i64, Vec<&Trip>)> = by_hour.into_iter().collect();
    let hours = hours
        .par_iter()
        .map(|(h, ts)| solve_hour(net, t0, cap_vph, *h, ts, cfg))
        .collect();
    Ok(StaticEq { hours, cfg: *cfg })
}

/// JSON de l'ecart de discretisation par heure ([heure, ecart]).
pub fn discretisation_json(err: &[(i64, f64)]) -> Result<String> {
    Ok(serde_json::to_string_pretty(err)? + "\n")
}

/// Graine uniforme [0, 1) du tirage systematique d'un couple OD (splitmix64).
fn od_uniform(seed: u64, hour: i64, o: usize, d: usize) -> f64 {
    let mut z = seed
        ^ (hour as u64).wrapping_mul(0x9E37_79B9_7F4A_7C15)
        ^ (o as u64).wrapping_mul(0xC2B2_AE3D_27D4_EB4F)
        ^ (d as u64)
            .wrapping_mul(0x1656_67B1_9E37_79F9)
            .rotate_left(17);
    z = z.wrapping_add(0x9E37_79B9_7F4A_7C15);
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    z ^= z >> 31;
    (z >> 11) as f64 / (1u64 << 53) as f64
}

impl StaticEq {
    /// Itineraires des trajets (les memes que ceux de l'affectation, dans n'importe quel ordre)
    /// par tirage systematique, et ecart des flux discrets aux flux d'equilibre par heure :
    /// sum_e |x_discret - x| / sum_e x.
    pub fn routes(&self, trips: &[Trip], seed: u64) -> Result<(Routes, Vec<(i64, f64)>)> {
        let mut next: Vec<Vec<u32>> = self.hours.iter().map(|h| vec![0; h.ods.len()]).collect();
        let mut global: HashMap<(usize, u32), u32> = HashMap::new();
        let mut paths: Vec<Vec<u32>> = Vec::new();
        let mut disc: Vec<Vec<f64>> = self.hours.iter().map(|h| vec![0.0; h.flow.len()]).collect();
        let mut trip_route = Vec::with_capacity(trips.len());
        for t in trips {
            let hour = (t.depart_s / 3600.0).floor() as i64;
            let Ok(hi) = self.hours.binary_search_by_key(&hour, |h| h.hour) else {
                return invalid("affectation statique : heure de trajet absente de l'affectation");
            };
            let h = &self.hours[hi];
            let Ok(k) = h.ods.binary_search(&(t.origin, t.dest)) else {
                return invalid("affectation statique : couple OD absent de l'affectation");
            };
            let j = next[hi][k];
            if f64::from(j) >= h.demand[k] {
                return invalid("affectation statique : plus de trajets que la demande affectee");
            }
            next[hi][k] += 1;
            let ps = &h.od_paths[k];
            if ps.is_empty() {
                trip_route.push(None);
                continue;
            }
            let pos = f64::from(j) + od_uniform(seed, hour, t.origin, t.dest);
            let mut cum = 0.0;
            let mut pick = ps[ps.len() - 1].0;
            for &(id, f) in ps {
                cum += f;
                if pos < cum {
                    pick = id;
                    break;
                }
            }
            for &e in &h.pool[pick as usize] {
                disc[hi][e as usize] += 1.0;
            }
            let g = *global.entry((hi, pick)).or_insert_with(|| {
                paths.push(h.pool[pick as usize].clone());
                (paths.len() - 1) as u32
            });
            trip_route.push(Some(g));
        }
        let err = self
            .hours
            .iter()
            .zip(&disc)
            .map(|(h, xd)| {
                let tot: f64 = h.flow.iter().sum();
                let d: f64 = h.flow.iter().zip(xd).map(|(a, b)| (a - b).abs()).sum();
                (h.hour, if tot > 0.0 { d / tot } else { 0.0 })
            })
            .collect();
        Ok((Routes { paths, trip_route }, err))
    }

    /// Flux par itineraire d'un couple OD (tests et diagnostics).
    pub fn od_path_flows(&self, hour: i64, o: usize, d: usize) -> Option<Vec<(Vec<u32>, f64)>> {
        let h = self.hours.iter().find(|h| h.hour == hour)?;
        let k = h.ods.binary_search(&(o, d)).ok()?;
        Some(
            h.od_paths[k]
                .iter()
                .map(|&(id, f)| (h.pool[id as usize].clone(), f))
                .collect(),
        )
    }

    /// Demande affectee d'un couple OD (tests).
    pub fn od_demand(&self, hour: i64, o: usize, d: usize) -> Option<f64> {
        let h = self.hours.iter().find(|h| h.hour == hour)?;
        let k = h.ods.binary_search(&(o, d)).ok()?;
        Some(h.demand[k])
    }

    pub fn logs(&self) -> Vec<&HourLog> {
        self.hours.iter().map(|h| &h.log).collect()
    }

    /// Journal JSON (reglage, aretes a feu sans vert, mur, journaux par heure).
    pub fn log_json(&self, cap_fallback: usize, secs: f64) -> Result<String> {
        let v = serde_json::json!({
            "methode": "Frank-Wolfe, recherche lineaire exacte, BPR, heure de depart par heure",
            "cfg": self.cfg,
            "aretes_feu_sans_vert_capacite_nominale": cap_fallback,
            "mur_s": secs,
            "heures": self.logs(),
        });
        Ok(serde_json::to_string_pretty(&v)? + "\n")
    }

    /// Parquet (edge_id, hour, flow_vph, cap_vph, vc, t0_s, t_s) des flux d'equilibre.
    pub fn write_flows_parquet(
        &self,
        net: &Network,
        t0: &[f64],
        cap_vph: &[f64],
        path: &std::path::Path,
    ) -> Result<()> {
        use arrow::array::{ArrayRef, Float64Array, Int32Array, Int64Array};
        use arrow::datatypes::{DataType, Field, Schema};
        use arrow::record_batch::RecordBatch;
        use std::sync::Arc;
        let (mut eid, mut hr, mut fl, mut cp, mut vc, mut a0, mut tt) =
            (vec![], vec![], vec![], vec![], vec![], vec![], vec![]);
        for h in &self.hours {
            for (e, &x) in h.flow.iter().enumerate() {
                eid.push(net.edges[e].id);
                hr.push(h.hour);
                fl.push(x);
                cp.push(cap_vph[e]);
                vc.push(x / cap_vph[e]);
                a0.push(t0[e]);
                tt.push(self.cfg.bpr(t0[e], x, cap_vph[e]));
            }
        }
        let f = |n: &str, t: DataType| Field::new(n, t, false);
        let schema = Arc::new(Schema::new(vec![
            f("edge_id", DataType::Int32),
            f("hour", DataType::Int64),
            f("flow_vph", DataType::Float64),
            f("cap_vph", DataType::Float64),
            f("vc", DataType::Float64),
            f("t0_s", DataType::Float64),
            f("t_s", DataType::Float64),
        ]));
        let cols: Vec<ArrayRef> = vec![
            Arc::new(Int32Array::from(eid)),
            Arc::new(Int64Array::from(hr)),
            Arc::new(Float64Array::from(fl)),
            Arc::new(Float64Array::from(cp)),
            Arc::new(Float64Array::from(vc)),
            Arc::new(Float64Array::from(a0)),
            Arc::new(Float64Array::from(tt)),
        ];
        let batch = RecordBatch::try_new(schema, cols)?;
        let file = std::fs::File::create(path)?;
        crate::output::write_parquet(file, &batch)
    }
}
