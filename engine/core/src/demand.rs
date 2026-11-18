//! Demande : trajets individuels (arete d'origine, arete de destination, heure de depart).
//!
//! # Format d'entree OD/horaire (interface avec V1.6)
//! Deux fichiers Parquet :
//! - **OD** : `origin_zone` (texte ou entier), `dest_zone` (texte ou entier), `hour` (entier,
//!   heure locale 0-23, debut de tranche), `trips` (reel >= 0, vehicules dans la tranche).
//! - **Zones** : `zone_id` (texte ou entier), `edge_id` (entier, `edge_id` de
//!   network_paris.parquet), `weight` (reel > 0, poids de tirage de l'arete dans la zone).
//!
//! Expansion (graine) : lignes triees par (hour, origin_zone, dest_zone) ; n = partie entiere de
//! `trips` + 1 avec probabilite egale a la partie fractionnaire ; depart uniforme dans l'heure ;
//! aretes d'origine et de destination tirees selon `weight`.

use crate::error::{invalid, Result};
use crate::io::{col_f64, col_i64, col_str, read_parquet, req};
use crate::network::Network;
use rand::{RngExt, SeedableRng};
use rand_chacha::ChaCha8Rng;
use std::collections::BTreeMap;
use std::path::Path;

/// Un trajet (indices d'aretes denses, depart en secondes depuis minuit).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Trip {
    pub origin: usize,
    pub dest: usize,
    pub depart_s: f64,
}

/// Instants d'arrivee d'un processus de Poisson de taux `rate_per_s` sur [t0, t1).
pub fn poisson_arrivals(rate_per_s: f64, t0: f64, t1: f64, rng: &mut ChaCha8Rng) -> Vec<f64> {
    let mut out = Vec::new();
    if rate_per_s <= 0.0 {
        return out;
    }
    let mut t = t0;
    loop {
        let u: f64 = rng.random();
        t += -(1.0 - u).ln() / rate_per_s;
        if t >= t1 {
            return out;
        }
        out.push(t);
    }
}

/// Demande synthetique : `n` trajets, origine et destination tirees uniformement parmi
/// `candidates` (toutes les aretes si vide), departs uniformes sur [t0, t1). Tests et mesures
/// de performance seulement.
pub fn synthetic_trips(
    net: &Network,
    n: usize,
    t0: f64,
    t1: f64,
    candidates: &[usize],
    seed: u64,
) -> Vec<Trip> {
    let mut rng = ChaCha8Rng::seed_from_u64(seed);
    let all: Vec<usize>;
    let cand = if candidates.is_empty() {
        all = (0..net.edges.len()).collect();
        &all
    } else {
        candidates
    };
    let mut trips: Vec<Trip> = (0..n)
        .map(|_| Trip {
            origin: cand[rng.random_range(0..cand.len())],
            dest: cand[rng.random_range(0..cand.len())],
            depart_s: t0 + rng.random::<f64>() * (t1 - t0),
        })
        .collect();
    trips.sort_by(|a, b| a.depart_s.total_cmp(&b.depart_s));
    trips
}

struct Zone {
    edges: Vec<usize>,
    cum: Vec<f64>,
}

impl Zone {
    fn draw(&self, rng: &mut ChaCha8Rng) -> usize {
        let total = self.cum.last().copied().unwrap_or(0.0);
        let x = rng.random::<f64>() * total;
        let k = self.cum.partition_point(|c| *c <= x);
        self.edges[k.min(self.edges.len() - 1)]
    }
}

/// Lit une liste de trajets deja tires (demande V1.6, `demand/provisional.parquet`) :
/// colonnes `origin_edge` et `destination_edge` (`edge_id` de network_paris.parquet ; les colonnes
/// `origin` / `destination` portent des node_id et ne sont pas lues), `depart_s`
/// (secondes depuis minuit). Trajets tries par depart (ordre stable).
pub fn read_trips(path: &Path, net: &Network) -> Result<Vec<Trip>> {
    let eidx = net.edge_index();
    let b = read_parquet(path)?;
    let o = col_i64(&b, "origin_edge")?;
    let d = col_i64(&b, "destination_edge")?;
    let t = col_f64(&b, "depart_s")?;
    let edge = |v: i64, i: usize| -> Result<usize> {
        match i32::try_from(v).ok().and_then(|x| eidx.get(&x)) {
            Some(&e) => Ok(e),
            None => invalid(format!("trajets ligne {i} : edge_id inconnu {v}")),
        }
    };
    let mut out = Vec::with_capacity(o.len());
    for i in 0..o.len() {
        let depart_s = req(t[i], "depart_s", i)?;
        if !(depart_s.is_finite() && depart_s >= 0.0) {
            return invalid(format!("trajets ligne {i} : depart invalide"));
        }
        out.push(Trip {
            origin: edge(req(o[i], "origin_edge", i)?, i)?,
            dest: edge(req(d[i], "destination_edge", i)?, i)?,
            depart_s,
        });
    }
    out.sort_by(|a, b| a.depart_s.total_cmp(&b.depart_s));
    Ok(out)
}

/// Lit une demande OD/horaire et l'etend en trajets (voir le format en tete de module).
pub fn read_od_hourly(
    od_path: &Path,
    zones_path: &Path,
    net: &Network,
    seed: u64,
) -> Result<Vec<Trip>> {
    let eidx = net.edge_index();
    let zb = read_parquet(zones_path)?;
    let zid = col_str(&zb, "zone_id")?;
    let zedge = col_i64(&zb, "edge_id")?;
    let zw = col_f64(&zb, "weight")?;
    let mut zones: BTreeMap<String, Zone> = BTreeMap::new();
    for i in 0..zid.len() {
        let z = req(zid[i].clone(), "zone_id", i)?;
        let eid = req(zedge[i], "edge_id", i)?;
        let w = req(zw[i], "weight", i)?;
        if !(w > 0.0 && w.is_finite()) {
            return invalid(format!("zones ligne {i} : poids invalide"));
        }
        let Some(&e) = i32::try_from(eid).ok().and_then(|x| eidx.get(&x)) else {
            return invalid(format!("zones ligne {i} : edge_id inconnu {eid}"));
        };
        let zone = zones.entry(z).or_insert(Zone {
            edges: Vec::new(),
            cum: Vec::new(),
        });
        let c = zone.cum.last().copied().unwrap_or(0.0) + w;
        zone.edges.push(e);
        zone.cum.push(c);
    }
    let ob = read_parquet(od_path)?;
    let o = col_str(&ob, "origin_zone")?;
    let d = col_str(&ob, "dest_zone")?;
    let h = col_i64(&ob, "hour")?;
    let n = col_f64(&ob, "trips")?;
    let mut rows = Vec::with_capacity(o.len());
    for i in 0..o.len() {
        let hour = req(h[i], "hour", i)?;
        let trips = req(n[i], "trips", i)?;
        if !((0..=23).contains(&hour) && trips >= 0.0 && trips.is_finite()) {
            return invalid(format!("OD ligne {i} : heure ou volume invalide"));
        }
        rows.push((
            hour,
            req(o[i].clone(), "origin_zone", i)?,
            req(d[i].clone(), "dest_zone", i)?,
            trips,
        ));
    }
    rows.sort_by(|a, b| (a.0, &a.1, &a.2).cmp(&(b.0, &b.1, &b.2)));
    let mut rng = ChaCha8Rng::seed_from_u64(seed);
    let mut out = Vec::new();
    for (hour, oz, dz, trips) in rows {
        let (Some(zo), Some(zd)) = (zones.get(&oz), zones.get(&dz)) else {
            return invalid(format!("OD : zone inconnue ({oz} ou {dz})"));
        };
        let frac = trips - trips.floor();
        let k = trips.floor() as usize + usize::from(rng.random::<f64>() < frac);
        for _ in 0..k {
            out.push(Trip {
                origin: zo.draw(&mut rng),
                dest: zd.draw(&mut rng),
                depart_s: hour as f64 * 3600.0 + rng.random::<f64>() * 3600.0,
            });
        }
    }
    out.sort_by(|a, b| a.depart_s.total_cmp(&b.depart_s));
    Ok(out)
}
