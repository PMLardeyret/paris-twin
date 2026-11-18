//! CLI du moteur : lit le reseau et la demande, simule par graine (rayon), ecrit le Parquet
//! par (arete, heure, graine) et un resume par graine sur la sortie standard.

use anyhow::{bail, Context};
use clap::Parser;
use std::fs::File;
use std::io::BufWriter;
use std::path::PathBuf;
use std::time::Instant;
use twin_core::demand::{read_od_hourly, synthetic_trips, Trip};
use twin_core::network::{EdgeConsts, Network};
use twin_core::output::{to_record_batch, write_parquet};
use twin_core::params::Params;
use twin_core::routing::{routing_costs, shortest_routes};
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
    #[arg(long, conflicts_with = "od")]
    synthetic_trips: Option<usize>,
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
    if args.synthetic_trips.is_none() && (args.od.is_none() || args.zones.is_none()) {
        bail!("demande : --od et --zones, ou --synthetic-trips");
    }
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
    let replicate = |seed: u64| -> twin_core::error::Result<(SimOutput, usize, usize)> {
        let ds = args.demand_seed.unwrap_or(seed);
        let trips: Vec<Trip> = match (&args.od, &args.zones, args.synthetic_trips) {
            (Some(od), Some(z), None) => {
                let mut t = read_od_hourly(od, z, &net, ds)?;
                t.retain(|x| x.depart_s >= cfg.start_s && x.depart_s < cfg.end_s);
                t
            }
            (_, _, Some(n)) => synthetic_trips(&net, n, cfg.start_s, cfg.end_s, &main_cc, ds),
            _ => Vec::new(),
        };
        let routes = shortest_routes(&net, &trips, &cost);
        let sc = Scenario {
            net: &net,
            params: &params,
            signals: &signals,
            trips: &trips,
            routes: &routes,
        };
        Ok((run_one(sc, cfg, seed)?, trips.len(), routes.paths.len()))
    };
    let t1 = Instant::now();
    let reps = par_replications(&args.seeds, replicate).context("simulation")?;
    let wall = t1.elapsed().as_secs_f64();
    let mut outs = Vec::with_capacity(reps.len());
    for (o, n_trips, n_paths) in reps {
        let simulated_h = (o.end_time_s - cfg.start_s) / 3600.0;
        println!(
            "graine {} (demande {}) : trajets={n_trips} itineraires={n_paths} injectes={} arrives={} en_cours={} non_routables={} coinces={} rotations_au_rouge={} fin={:.0} s ({:.2} h simulees)",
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
    let batch = to_record_batch(&net, &consts, &outs).context("sorties")?;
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
