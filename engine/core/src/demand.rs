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

/// Classes de vehicule d'une liste de trajets (E6, protocole v3 § 9) : noms distincts (ordre
/// lexicographique) et indice de classe de chaque trajet, **dans l'ordre de [`read_trips`]**
/// (tri stable par depart, meme cle). Colonne `classe` absente : `None` (la dynamique ne lit
/// jamais la classe ; seul le comptage d'incidence de `--border-only` l'utilise).
pub fn read_trip_classes(path: &Path) -> Result<Option<(Vec<String>, Vec<u16>)>> {
    let b = read_parquet(path)?;
    if b.first()
        .is_none_or(|x| x.schema().column_with_name("classe").is_none())
    {
        return Ok(None);
    }
    let c = col_str(&b, "classe")?;
    let t = col_f64(&b, "depart_s")?;
    let mut depart = Vec::with_capacity(t.len());
    for (i, v) in t.iter().enumerate() {
        depart.push(req(*v, "depart_s", i)?);
    }
    let mut labels = Vec::with_capacity(c.len());
    for (i, v) in c.into_iter().enumerate() {
        labels.push(req(v, "classe", i)?);
    }
    let names: Vec<String> = {
        let mut s: Vec<String> = labels.clone();
        s.sort_unstable();
        s.dedup();
        s
    };
    if names.len() > usize::from(u16::MAX) {
        return invalid("trajets : trop de classes distinctes");
    }
    let idx: BTreeMap<&str, u16> = names
        .iter()
        .enumerate()
        .map(|(i, n)| (n.as_str(), i as u16))
        .collect();
    // Meme permutation que `read_trips` : tri stable des indices par depart.
    let mut order: Vec<usize> = (0..labels.len()).collect();
    order.sort_by(|&a, &b| depart[a].total_cmp(&depart[b]));
    let mut cls = Vec::with_capacity(order.len());
    for i in order {
        match idx.get(labels[i].as_str()) {
            Some(&k) => cls.push(k),
            None => return invalid("trajets : classe introuvable"),
        }
    }
    Ok(Some((names, cls)))
}

/// Liste de trajets avec leurs zones (demande V1.6 : colonnes `origin_zone`, `dest_zone`), base
/// du retirage par graine ([`poisson_redraw`]).
#[derive(Debug, Clone)]
pub struct TripTable {
    /// Trajets du fichier, tries par depart (ordre stable).
    pub trips: Vec<Trip>,
    /// Indice de zone d'origine / de destination de chaque trajet (dans `zones`).
    pub origin_zone: Vec<u32>,
    pub dest_zone: Vec<u32>,
    /// Noms des zones, ordre lexicographique.
    pub zones: Vec<String>,
}

/// Lit une liste de trajets avec zones (`origin_edge`, `destination_edge`, `depart_s`,
/// `origin_zone`, `dest_zone`), triee par depart (ordre stable).
pub fn read_trip_table(path: &Path, net: &Network) -> Result<TripTable> {
    let eidx = net.edge_index();
    let b = read_parquet(path)?;
    let o = col_i64(&b, "origin_edge")?;
    let d = col_i64(&b, "destination_edge")?;
    let t = col_f64(&b, "depart_s")?;
    let oz = col_str(&b, "origin_zone")?;
    let dz = col_str(&b, "dest_zone")?;
    let edge = |v: i64, i: usize| -> Result<usize> {
        match i32::try_from(v).ok().and_then(|x| eidx.get(&x)) {
            Some(&e) => Ok(e),
            None => invalid(format!("trajets ligne {i} : edge_id inconnu {v}")),
        }
    };
    let mut names: BTreeMap<String, u32> = BTreeMap::new();
    let mut rows = Vec::with_capacity(o.len());
    for i in 0..o.len() {
        let depart_s = req(t[i], "depart_s", i)?;
        if !(depart_s.is_finite() && (0.0..86_400.0).contains(&depart_s)) {
            return invalid(format!("trajets ligne {i} : depart invalide"));
        }
        let a = req(oz[i].clone(), "origin_zone", i)?;
        let z = req(dz[i].clone(), "dest_zone", i)?;
        names.entry(a.clone()).or_insert(0);
        names.entry(z.clone()).or_insert(0);
        rows.push((
            Trip {
                origin: edge(req(o[i], "origin_edge", i)?, i)?,
                dest: edge(req(d[i], "destination_edge", i)?, i)?,
                depart_s,
            },
            a,
            z,
        ));
    }
    for (k, v) in names.values_mut().enumerate() {
        *v = k as u32;
    }
    rows.sort_by(|a, b| a.0.depart_s.total_cmp(&b.0.depart_s));
    let mut out = TripTable {
        trips: Vec::with_capacity(rows.len()),
        origin_zone: Vec::with_capacity(rows.len()),
        dest_zone: Vec::with_capacity(rows.len()),
        zones: names.keys().cloned().collect(),
    };
    for (tr, a, z) in rows {
        out.trips.push(tr);
        out.origin_zone.push(names[&a]);
        out.dest_zone.push(names[&z]);
    }
    Ok(out)
}

/// Tirage de Poisson de moyenne entiere `n` : somme de `n` tirages de Poisson(1) (Knuth),
/// exact par additivite ; cout proportionnel a `n`.
fn poisson_int_mean(n: u32, rng: &mut ChaCha8Rng) -> u32 {
    let l = (-1.0f64).exp();
    let mut k = 0u32;
    for _ in 0..n {
        let mut p: f64 = rng.random();
        while p > l {
            k += 1;
            p *= rng.random::<f64>();
        }
    }
    k
}

/// Retirage de la demande par graine (B3) a partir d'une liste de trajets avec zones.
///
/// Modele : chaque cellule (zone d'origine, zone de destination, heure de depart) de la liste
/// compte n trajets ; une replication en tire N ~ Poisson(n) (variabilite jour a jour, hypothese
/// d'OD poissonniennes) ; chaque trajet tire son arete d'origine (resp. de destination) dans la
/// distribution empirique des aretes d'origine (resp. de destination) de sa zone sur toute la
/// liste (le generateur V1.6 tire les aretes selon des poids par zone independants de l'heure et
/// de la zone partenaire), en retirant au plus 32 fois si destination = origine, et son depart
/// en seconde entiere uniforme dans l'heure (comme V1.6). Esperance par cellule = liste.
/// Deterministe : cellules en ordre (heure, zone O, zone D), un seul flux ChaCha8 par graine.
pub fn poisson_redraw(table: &TripTable, seed: u64) -> Vec<Trip> {
    let nz = table.zones.len();
    let mut pool_o: Vec<Vec<usize>> = vec![Vec::new(); nz];
    let mut pool_d: Vec<Vec<usize>> = vec![Vec::new(); nz];
    let mut cells: BTreeMap<(u32, u32, u32), u32> = BTreeMap::new();
    for (i, tr) in table.trips.iter().enumerate() {
        let (a, z) = (table.origin_zone[i], table.dest_zone[i]);
        pool_o[a as usize].push(tr.origin);
        pool_d[z as usize].push(tr.dest);
        let h = (tr.depart_s / 3600.0).floor() as u32;
        *cells.entry((h, a, z)).or_insert(0) += 1;
    }
    let mut rng = ChaCha8Rng::seed_from_u64(seed);
    let mut out = Vec::with_capacity(table.trips.len());
    for ((h, a, z), n) in cells {
        let po = &pool_o[a as usize];
        let pd = &pool_d[z as usize];
        let k = poisson_int_mean(n, &mut rng);
        for _ in 0..k {
            let origin = po[rng.random_range(0..po.len())];
            let mut dest = pd[rng.random_range(0..pd.len())];
            let mut tries = 0;
            while dest == origin && tries < 32 {
                dest = pd[rng.random_range(0..pd.len())];
                tries += 1;
            }
            out.push(Trip {
                origin,
                dest,
                depart_s: f64::from(h) * 3600.0 + f64::from(rng.random_range(0..3600u32)),
            });
        }
    }
    out.sort_by(|a, b| a.depart_s.total_cmp(&b.depart_s));
    out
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
