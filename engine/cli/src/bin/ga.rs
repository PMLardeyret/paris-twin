//! Pilote de l'AG niveau 1 (EXP-023, ADR-011 etape 3).
//!
//! - `ga webster` : test de verite (partie A) sur deux carrefours isoles, regle de decision
//!   W1-W3 de `twin_core::ga_truth` ; ecrit journal, balayage, meilleur plan et verdict.
//! - `ga secteur` : AG sur les carrefours du secteur a frontiere figee (partie B, fumee,
//!   `twin_core::ga_sector`), itineraires et bordure figes pendant l'AG.

#[path = "../sha256.rs"]
mod sha256;

use anyhow::{bail, Context};
use clap::{Parser, Subcommand};
use std::path::{Path, PathBuf};
use std::time::Instant;
use twin_core::ga::{journal_batch, plans_batch, write_batch, GaConfig};
use twin_core::ga_sector::{self as gs, SectorInputs};
use twin_core::ga_truth::{self as gt, TruthWorld};
use twin_core::io::{col_f64, col_i64, read_parquet};
use twin_core::params::Params;
use twin_core::signals::{Plan, PlanSource};
use twin_core::sim::worker_threads;

#[derive(Parser, Debug)]
#[command(about = "AG niveau 1 (squelette, EXP-023)")]
struct Cli {
    #[command(subcommand)]
    cmd: Cmd,
}

#[derive(Subcommand, Debug)]
enum Cmd {
    /// Test de verite de Webster (EXP-023 partie A).
    Webster {
        /// Parametres (fixture de test du moteur).
        #[arg(long, default_value = "core/tests/data/params_v1.json")]
        params: PathBuf,
        #[arg(long, default_value_t = 1)]
        ga_seed: u64,
        /// Dossier de sortie (cree s'il n'existe pas ; fichiers existants refuses).
        #[arg(long)]
        out: PathBuf,
    },
    /// Diagnostic sans verdict d'un run `webster` : plan de l'AG, plan de l'AG a decalage nul,
    /// minimum du balayage et Webster, reevalues sur les graines 31-60 (hors echantillon).
    WebsterHorsEchantillon {
        #[arg(long, default_value = "core/tests/data/params_v1.json")]
        params: PathBuf,
        #[arg(long, default_value_t = 1)]
        ga_seed: u64,
        /// Dossier d'un run `webster`.
        #[arg(long)]
        run: PathBuf,
    },
    /// AG sur le secteur a frontiere figee (fumee, NON INTERPRETABLE tant que la demande est
    /// provisoire).
    Secteur(Box<SecteurArgs>),
}

#[derive(clap::Args, Debug)]
struct SecteurArgs {
    #[arg(long)]
    network: PathBuf,
    #[arg(long)]
    nodes: PathBuf,
    #[arg(long)]
    intersections: PathBuf,
    /// Table des demi-tours OSM (obligatoire, comme le CLI).
    #[arg(long)]
    uturns: PathBuf,
    /// Plans de reference du secteur (format `signals::read_plans`) : leurs noeuds sont les
    /// carrefours optimises.
    #[arg(long)]
    signal_plans: PathBuf,
    #[arg(long)]
    params: PathBuf,
    #[arg(long)]
    trips: PathBuf,
    #[arg(long)]
    sector_edges: PathBuf,
    #[arg(long)]
    border_flows: PathBuf,
    /// Planchers pietons par (node_id, phase), colonne `plancher_s` (nul = pas de plancher),
    /// produits par `tools/p4n3_planchers.py`.
    #[arg(long)]
    planchers: PathBuf,
    #[arg(long, default_value_t = 7)]
    start_h: u32,
    #[arg(long, default_value_t = 3)]
    hours: u32,
    #[arg(long, default_value_t = 1.0)]
    drain_h: f64,
    /// Graines de simulation (une evaluation = moyenne sur ces graines).
    #[arg(long, value_delimiter = ',', default_value = "1,2,3")]
    seeds: Vec<u64>,
    #[arg(long, default_value_t = 50)]
    population: usize,
    #[arg(long, default_value_t = 100)]
    generations: usize,
    #[arg(long, default_value_t = 1)]
    ga_seed: u64,
    /// Penalite par arete-heure « bloquee » (vehicule-secondes), sans valeur par defaut (choix
    /// de travail, docs/params_proposal.toml [ga_niveau1]).
    #[arg(long)]
    penalite_bloque_veh_s: f64,
    /// Seuil d'occupation « bloque » (critere d'etat de trafic : > 50 %).
    #[arg(long, default_value_t = 0.5)]
    seuil_bloque: f64,
    #[arg(long)]
    out: PathBuf,
}

fn main() -> anyhow::Result<()> {
    match Cli::parse().cmd {
        Cmd::Webster {
            params,
            ga_seed,
            out,
        } => webster(&params, ga_seed, &out),
        Cmd::WebsterHorsEchantillon {
            params,
            ga_seed,
            run,
        } => hors_echantillon(&params, ga_seed, &run),
        Cmd::Secteur(a) => secteur(*a),
    }
}

fn new_file(dir: &Path, name: &str) -> anyhow::Result<PathBuf> {
    let p = dir.join(name);
    if p.exists() {
        bail!("refus : {p:?} existe deja (rien n'est ecrase)");
    }
    Ok(p)
}

fn sha(p: &Path) -> anyhow::Result<String> {
    sha256::file_hex(p).with_context(|| format!("hash de {p:?}"))
}

fn webster(params: &Path, seed: u64, out: &Path) -> anyhow::Result<()> {
    std::fs::create_dir_all(out)?;
    let journal = new_file(out, &format!("run_{seed}.parquet"))?;
    let t0 = Instant::now();
    let p = Params::from_json_file(params).context("parametres")?;
    let w = TruthWorld::new(p, &gt::seeds())?;
    let cfg = GaConfig::brief(seed);
    let (pb, res) = gt::run_ga(&w, &cfg)?;
    let t_ga = t0.elapsed().as_secs_f64();
    let curve = gt::sweep(&w)?;
    let t_sweep = t0.elapsed().as_secs_f64() - t_ga;
    let r = gt::verdict(&w, &pb, &cfg, &res, &curve)?;
    write_batch(&journal, &journal_batch(&res.log, seed)?)?;
    let best = pb.decode(&res.best)?;
    write_batch(
        &new_file(out, &format!("meilleur_plan_{seed}.parquet"))?,
        &plans_batch(&pb, &best, "candidat_ag_test_webster")?,
    )?;
    let mut csv = String::from("cycle_s,share0,mean_delay_0_s,mean_delay_1_s\n");
    for c in &curve {
        csv.push_str(&format!(
            "{},{},{:.6},{:.6}\n",
            c.cycle_s, c.share0, c.mean_delay_s[0], c.mean_delay_s[1]
        ));
    }
    std::fs::write(new_file(out, "balayage.csv")?, csv)?;
    std::fs::write(new_file(out, "verdict.json")?, gs::to_json(&r)?)?;
    std::fs::write(
        new_file(out, "mesure.json")?,
        format!(
            "{{\n  \"params\": {:?},\n  \"params_sha256\": \"{}\",\n  \"mur_ag_s\": {t_ga:.3},\n  \
             \"mur_balayage_s\": {t_sweep:.3},\n  \"fils_rayon\": {},\n  \"journal_sha256\": \
             \"{}\"\n}}\n",
            params.display().to_string(),
            sha(params)?,
            worker_threads(),
            sha(&journal)?
        ),
    )?;
    for (j, n) in r.nodes.iter().enumerate() {
        println!(
            "carrefour {j} : Y={} C0={:.2} s ; AG C={:.2} s part={:.3} retard={:.3} s ; balayage \
             min {:.3} s a C={} part={:.2} ; Webster(C0) {:.3} s ; W1 {:.4} {} ; W2 {:.4} {} ; \
             W3 {:.4} {}",
            n.y_total,
            n.c0_s,
            n.ga_cycle_s,
            n.ga_share0,
            n.ga_mean_delay_s,
            n.sweep_min_delay_s,
            n.sweep_argmin_cycle_s,
            n.sweep_argmin_share0,
            n.webster_c0_mean_delay_s,
            n.w1_ratio,
            n.w1,
            n.w2_rel_gap,
            n.w2,
            n.w3_abs_gap,
            n.w3
        );
    }
    println!(
        "EXP-023 A : {} ; AG {t_ga:.1} s, balayage {t_sweep:.1} s, {} fils ; journal sha256 {}",
        if r.w_all { "TENU" } else { "ECHEC" },
        worker_threads(),
        sha(&journal)?
    );
    Ok(())
}

/// Plans de l'AG du test (deux carrefours) relus depuis `meilleur_plan_<graine>.parquet`.
fn read_truth_plans(p: &Path, params: &Params) -> anyhow::Result<Vec<Plan>> {
    let b = read_parquet(p)?;
    let node = col_i64(&b, "node_id")?;
    let green = col_f64(&b, "green_s")?;
    let off = col_f64(&b, "offset_s")?;
    let mut plans = Vec::new();
    for j in 0..2 {
        let c = gt::center(j) as i64;
        let rows: Vec<usize> = (0..node.len()).filter(|&i| node[i] == Some(c)).collect();
        if rows.len() != 2 {
            bail!(
                "plan de l'AG : noeud {c}, {} lignes au lieu de 2",
                rows.len()
            );
        }
        let g: Vec<f64> = rows.iter().filter_map(|&i| green[i]).collect();
        let Some(o) = off[rows[0]] else {
            bail!("plan de l'AG : decalage nul");
        };
        let ap = gt::approaches(j);
        plans.push(Plan::from_greens(
            gt::center(j),
            vec![vec![ap[0]], vec![ap[1]]],
            &g,
            o,
            &params.signals,
            PlanSource::GaCandidate,
        )?);
    }
    Ok(plans)
}

fn hors_echantillon(params: &Path, seed: u64, run: &Path) -> anyhow::Result<()> {
    let p = Params::from_json_file(params).context("parametres")?;
    let plans = read_truth_plans(&run.join(format!("meilleur_plan_{seed}.parquet")), &p)?;
    // Minimum du balayage par carrefour (premier minimum dans l'ordre du fichier).
    let text = std::fs::read_to_string(run.join("balayage.csv"))?;
    let mut best = [(f64::INFINITY, 0.0, 0.0); 2];
    for line in text.lines().skip(1) {
        let v: Vec<f64> = line
            .split(',')
            .map(str::parse)
            .collect::<Result<_, _>>()
            .context("balayage.csv")?;
        for j in 0..2 {
            if v[2 + j] < best[j].0 {
                best[j] = (v[2 + j], v[0], v[1]);
            }
        }
    }
    let seeds: Vec<u64> = (gt::N_SEEDS + 1..=2 * gt::N_SEEDS).collect();
    let h = gt::holdout(
        p,
        &plans,
        [(best[0].1, best[0].2), (best[1].1, best[1].2)],
        &seeds,
    )?;
    std::fs::write(new_file(run, "hors_echantillon.json")?, gs::to_json(&h)?)?;
    println!("{}", gs::to_json(&h)?);
    Ok(())
}

fn secteur(a: SecteurArgs) -> anyhow::Result<()> {
    std::fs::create_dir_all(&a.out)?;
    let journal = new_file(&a.out, &format!("run_{}.parquet", a.ga_seed))?;
    let plan_out = new_file(&a.out, &format!("meilleur_plan_{}.parquet", a.ga_seed))?;
    let resume = new_file(&a.out, &format!("resume_{}.json", a.ga_seed))?;
    let inp = SectorInputs {
        network: a.network,
        nodes: a.nodes,
        intersections: a.intersections,
        uturns: a.uturns,
        signal_plans: a.signal_plans,
        params: a.params,
        trips: a.trips,
        sector_edges: a.sector_edges,
        border_flows: a.border_flows,
        planchers: a.planchers,
        start_h: a.start_h,
        hours: a.hours,
        drain_h: a.drain_h,
        seeds: a.seeds,
        population: a.population,
        generations: a.generations,
        ga_seed: a.ga_seed,
        penalty_veh_s: a.penalite_bloque_veh_s,
        blocked_occupancy: a.seuil_bloque,
    };
    let mut run = gs::run(&inp, |l, w| {
        eprintln!(
            "generation {} : meilleur {:.0} mediane {:.0} diversite {:.4} evaluations {} ({w:.1} s)",
            l.generation, l.best, l.median, l.diversity, l.evaluations
        );
    })?;
    for p in [
        &inp.network,
        &inp.nodes,
        &inp.intersections,
        &inp.uturns,
        &inp.signal_plans,
        &inp.params,
        &inp.trips,
        &inp.sector_edges,
        &inp.border_flows,
        &inp.planchers,
    ] {
        run.report
            .entrees_sha256
            .insert(p.display().to_string(), sha(p)?);
    }
    write_batch(&journal, &journal_batch(&run.outcome.log, inp.ga_seed)?)?;
    write_batch(
        &plan_out,
        &plans_batch(&run.problem, &run.best, "candidat_ag_NON_INTERPRETABLE")?,
    )?;
    std::fs::write(&resume, gs::to_json(&run.report)?)?;
    let r = &run.report;
    println!(
        "{} : {} carrefours optimises ({} exclus), {} evaluations ; reference {:.0}, reference \
         projetee {:.0}, meilleur {:.0} ; preparation {:.1} s, AG {:.1} s ; journal sha256 {}",
        gs::NON_INTERPRETABLE,
        r.carrefours_optimises,
        r.carrefours_exclus_infaisables.len(),
        r.evaluations_controlees,
        r.reference.score_moyen,
        r.reference_projetee.score_moyen,
        r.meilleur.score_moyen,
        r.mur_preparation_s,
        r.mur_ag_s,
        sha(&journal)?
    );
    Ok(())
}
