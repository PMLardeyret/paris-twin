//! CLI du moteur : lit le reseau et la demande, simule par graine (rayon), ecrit le Parquet
//! par (arete, heure, graine) et un resume par graine sur la sortie standard.

use anyhow::{bail, Context};
use clap::Parser;
use std::fs::File;
use std::io::BufWriter;
use std::path::PathBuf;
use std::time::Instant;
use twin_core::demand::{read_od_hourly, read_trips, synthetic_trips, Trip};
use twin_core::io::{col_i64, read_parquet};
use twin_core::network::{EdgeConsts, Network};
use twin_core::output::{to_record_batch, write_parquet};
use twin_core::params::Params;
use twin_core::routing::{cut_to_sector, routing_costs, shortest_routes};
use twin_core::signals::SignalTable;
use twin_core::sim::{par_replications, run_one, worker_threads, Scenario, SimConfig, SimOutput};

/// Moteur paris-twin V1 (files d'attente par arete, feux Webster `reconstructed`).
#[derive(Parser, Debug)]
#[command(version, about)]
struct Args {
    /// Aretes (network_paris.parquet).
    #[arg(long)]
    network: PathBuf,
    /// Noeuds (network_nodes.parquet).
    #[arg(long)]
    nodes: PathBuf,
    /// Carrefours a feux (intersections.parquet) ; absent = aucun feu.
    #[arg(long)]
    intersections: Option<PathBuf>,
    /// Parametres (JSON, meme structure que data/params.toml).
    #[arg(long)]
    params: PathBuf,
    /// Demande OD/horaire (Parquet, format documente dans twin_core::demand).
    #[arg(long, requires = "zones")]
    od: Option<PathBuf>,
    /// Zones -> aretes (Parquet).
    #[arg(long)]
    zones: Option<PathBuf>,
    /// Demande synthetique : nombre de trajets sur la fenetre (tests et mesures seulement).
    #[arg(long, conflicts_with_all = ["od", "trips"])]
    synthetic_trips: Option<usize>,
    /// Liste de trajets deja tires (Parquet : origin_edge, destination_edge = edge_id, depart_s), ex.
    /// demand/provisional.parquet. Demande identique pour toutes les graines.
    #[arg(long, conflicts_with = "od")]
    trips: Option<PathBuf>,
    /// Mode secteur seul, frontiere figee approchee : aretes du secteur (Parquet, colonne
    /// edge_id). Itineraires calcules sur Paris entier, decoupes au secteur (entree a l'heure du
    /// parcours a vide), puis simulation du seul sous-reseau (plans de feux de Paris conserves).
    #[arg(long)]
    sector_edges: Option<PathBuf>,
    /// Heure de debut (0-23).
    #[arg(long, default_value_t = 8)]
    start_h: u32,
    /// Nombre d'heures de departs.
    #[arg(long, default_value_t = 1)]
    hours: u32,
    /// Vidange maximale apres la fenetre (h).
    #[arg(long, default_value_t = 1.0)]
    drain_h: f64,
    /// Graines (liste separee par des virgules).
    #[arg(long, value_delimiter = ',', default_value = "0")]
    seeds: Vec<u64>,
    /// Graine de la demande (tirage des trajets). Absente : chaque replication tire sa demande
    /// avec sa graine de simulation (IC sur demande + simulation). Presente : demande figee.
    #[arg(long)]
    demand_seed: Option<u64>,
    /// Fichier Parquet de sortie.
    #[arg(long)]
    out: PathBuf,
}

fn window(args: &Args) -> anyhow::Result<SimConfig> {
    if args.hours == 0
        || args.start_h + args.hours > 24
        || !args.drain_h.is_finite()
        || args.drain_h < 0.0
    {
        bail!("fenetre invalide : start_h + hours <= 24, hours >= 1, drain_h >= 0");
    }
    Ok(SimConfig {
        start_s: f64::from(args.start_h) * 3600.0,
        end_s: f64::from(args.start_h + args.hours) * 3600.0,
        max_drain_s: args.drain_h * 3600.0,
    })
}

fn main() -> anyhow::Result<()> {
    let args = Args::parse();
    let cfg = window(&args)?;
    let t0 = Instant::now();
    let params = Params::from_json_file(&args.params).context("parametres")?;
    let net = Network::from_parquet(&args.network, &args.nodes, args.intersections.as_deref())
        .context("reseau")?;
    if args.synthetic_trips.is_none()
        && args.trips.is_none()
        && (args.od.is_none() || args.zones.is_none())
    {
        bail!("demande : --od et --zones, --trips, ou --synthetic-trips");
    }
    let listed: Option<Vec<Trip>> = match &args.trips {
        Some(p) => Some(read_trips(p, &net).context("trajets")?),
        None => None,
    };
    let signals = SignalTable::reconstruct(&net, &params).context("feux")?;
    let consts = EdgeConsts::new(&net, &params);
    let cost = routing_costs(&net, &consts, &signals);
    // Origines/destinations synthetiques limitees a la grande composante fortement connexe.
    let main_cc = net.main_component_edges();
    let outside: Vec<usize> = {
        let mut inside = vec![false; net.edges.len()];
        for &e in &main_cc {
            inside[e] = true;
        }
        (0..net.edges.len()).filter(|&e| !inside[e]).collect()
    };
    let outside_mw = outside
        .iter()
        .filter(|&&e| net.edges[e].highway.starts_with("motorway"))
        .count();
    println!(
        "engine {} : {} aretes ({} hors grande composante fortement connexe, dont {} motorway), {} noeuds, {} plans de feux (reconstructed) ; preparation {:.1} s",
        twin_core::version(),
        net.edges.len(),
        outside.len(),
        outside_mw,
        net.node_ids.len(),
        signals.plans.len(),
        t0.elapsed().as_secs_f64()
    );
    // Une replication = (demande tiree, itineraires, simulation) ; graine de demande = graine de
    // simulation sauf si --demand-seed fixe la demande.
    // Mode secteur seul : sous-reseau, plans de Paris restreints, couts du sous-reseau.
    let sector = match &args.sector_edges {
        None => None,
        Some(p) => {
            let eidx = net.edge_index();
            let mut keep = vec![false; net.edges.len()];
            for (i, v) in col_i64(&read_parquet(p)?, "edge_id")?
                .into_iter()
                .enumerate()
            {
                let Some(&e) = v
                    .and_then(|x| i32::try_from(x).ok())
                    .and_then(|x| eidx.get(&x))
                else {
                    bail!("aretes du secteur ligne {i} : edge_id absent ou inconnu");
                };
                keep[e] = true;
            }
            let (sub, edge_map, node_map) = net.subnetwork(&keep).context("sous-reseau")?;
            let sig = signals
                .restrict(&edge_map, &node_map, sub.edges.len())
                .context("feux du secteur")?;
            let sub_consts = EdgeConsts::new(&sub, &params);
            let sub_cost = routing_costs(&sub, &sub_consts, &sig);
            println!(
                "secteur (frontiere figee approchee) : {} aretes, {} noeuds, {} plans de feux",
                sub.edges.len(),
                sub.node_ids.len(),
                sig.plans.len()
            );
            Some((sub, sig, sub_consts, sub_cost, keep, edge_map))
        }
    };
    let replicate = |seed: u64| -> twin_core::error::Result<(SimOutput, usize, usize, f64, f64)> {
        let tp = Instant::now();
        let ds = args.demand_seed.unwrap_or(seed);
        let trips: Vec<Trip> = match (&args.od, &args.zones, args.synthetic_trips) {
            _ if listed.is_some() => listed
                .iter()
                .flatten()
                .filter(|x| x.depart_s >= cfg.start_s && x.depart_s < cfg.end_s)
                .copied()
                .collect(),
            (Some(od), Some(z), None) => {
                let mut t = read_od_hourly(od, z, &net, ds)?;
                t.retain(|x| x.depart_s >= cfg.start_s && x.depart_s < cfg.end_s);
                t
            }
            (_, _, Some(n)) => synthetic_trips(&net, n, cfg.start_s, cfg.end_s, &main_cc, ds),
            _ => Vec::new(),
        };
        let routes = shortest_routes(&net, &trips, &cost);
        let Some((sub, sig, _, sub_cost, keep, edge_map)) = &sector else {
            let prep = tp.elapsed().as_secs_f64();
            let ts = Instant::now();
            let sc = Scenario {
                net: &net,
                params: &params,
                signals: &signals,
                trips: &trips,
                routes: &routes,
            };
            let o = run_one(sc, cfg, seed)?;
            return Ok((
                o,
                trips.len(),
                routes.paths.len(),
                prep,
                ts.elapsed().as_secs_f64(),
            ));
        };
        // Troncons dans le secteur ; la fenetre de liberation s'etend jusqu'a la derniere entree.
        let sub_trips: Vec<Trip> = cut_to_sector(&trips, &routes, &cost, keep)
            .into_iter()
            .filter_map(|t| {
                Some(Trip {
                    origin: edge_map[t.origin]?,
                    dest: edge_map[t.dest]?,
                    depart_s: t.depart_s,
                })
            })
            .collect();
        let last = sub_trips
            .iter()
            .map(|t| t.depart_s)
            .fold(cfg.end_s, f64::max);
        let scfg = SimConfig {
            end_s: if last >= cfg.end_s {
                last.floor() + 1.0
            } else {
                cfg.end_s
            },
            ..cfg
        };
        let sub_routes = shortest_routes(sub, &sub_trips, sub_cost);
        let prep = tp.elapsed().as_secs_f64();
        let ts = Instant::now();
        let sc = Scenario {
            net: sub,
            params: &params,
            signals: sig,
            trips: &sub_trips,
            routes: &sub_routes,
        };
        let o = run_one(sc, scfg, seed)?;
        Ok((
            o,
            sub_trips.len(),
            sub_routes.paths.len(),
            prep,
            ts.elapsed().as_secs_f64(),
        ))
    };
    let t1 = Instant::now();
    let reps = par_replications(&args.seeds, replicate).context("simulation")?;
    let wall = t1.elapsed().as_secs_f64();
    let mut outs = Vec::with_capacity(reps.len());
    for (o, n_trips, n_paths, prep, sim_s) in reps {
        let simulated_h = (o.end_time_s - cfg.start_s) / 3600.0;
        println!(
            "graine {} (demande {}) : trajets={n_trips} itineraires={n_paths} injectes={} arrives={} en_cours={} non_routables={} coinces={} rotations_au_rouge={} fin={:.0} s ({:.2} h simulees) ; mur : demande+routage {prep:.2} s, simulation {sim_s:.2} s",
            o.seed,
            args.demand_seed.unwrap_or(o.seed),
            o.departed, o.arrived, o.en_cours, o.unroutable, o.stuck_total, o.rotations_au_rouge, o.end_time_s, simulated_h
        );
        outs.push(o);
    }
    let total_h: f64 = outs
        .iter()
        .map(|o| (o.end_time_s - cfg.start_s) / 3600.0)
        .sum();
    println!(
        "simulation : {:.2} s mur pour {} graine(s), {:.2} h simulees ; {:.2} s mur par heure simulee (graines en parallele, {} fils rayon)",
        wall,
        outs.len(),
        total_h,
        if total_h > 0.0 { wall / total_h } else { f64::NAN },
        worker_threads()
    );
    let batch = match &sector {
        Some((sub, _, sub_consts, ..)) => to_record_batch(sub, sub_consts, &outs),
        None => to_record_batch(&net, &consts, &outs),
    }
    .context("sorties")?;
    let f = File::create(&args.out).with_context(|| format!("creation de {:?}", args.out))?;
    write_parquet(BufWriter::new(f), &batch).context("ecriture Parquet")?;
    println!("{} lignes ecrites dans {:?}", batch.num_rows(), args.out);
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn fenetre_bornee() {
        let mut a = Args::parse_from([
            "cli",
            "--network",
            "n",
            "--nodes",
            "m",
            "--params",
            "p",
            "--out",
            "o",
            "--synthetic-trips",
            "10",
            "--seeds",
            "1,2",
        ]);
        assert_eq!(a.seeds, vec![1, 2]);
        let c = window(&a).unwrap();
        assert_eq!(
            (c.start_s, c.end_s, c.max_drain_s),
            (28800.0, 32400.0, 3600.0)
        );
        a.start_h = 23;
        a.hours = 2;
        assert!(window(&a).is_err());
    }
}
