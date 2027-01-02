//! CLI du moteur : lit le reseau et la demande, simule par graine (rayon), ecrit le Parquet
//! par (arete, heure, graine) et un resume par graine sur la sortie standard.

use anyhow::{bail, Context};
use clap::Parser;
use std::fs::File;
use std::io::BufWriter;
use std::path::{Path, PathBuf};
use std::time::Instant;
use twin_core::assign::{
    adaptive_assignment_observed, summaries_json, AssignConfig, RunSummary, SimSummary,
};
use twin_core::border;
use twin_core::criteria::p1_criteria;
use twin_core::demand::{
    poisson_redraw, read_od_hourly, read_trip_table, read_trips, synthetic_trips, Trip, TripTable,
};
use twin_core::io::{col_i64, col_str, read_parquet};
use twin_core::loops::LoopSpec;
use twin_core::network::{EdgeConsts, Network, UturnMode};
use twin_core::output::{to_record_batch, write_parquet};
use twin_core::params::{fixture_reason, Params};
use twin_core::provenance::{InputFile, RunProvenance};
use twin_core::routing::{cut_to_sector, routing_costs, shortest_routes};
use twin_core::signals::{Plan, SignalTable};
use twin_core::sim::{par_replications, worker_threads, Scenario, Sim, SimConfig, SimOutput};
use twin_core::static_eq::{bpr_capacity_vph, static_equilibrium, StaticConfig, StaticEq};

mod frozen;
mod progress;
mod sha256;

use progress::Progress;

/// E3 : active les boucles virtuelles si demandees (sans elles, simulation inchangee).
fn with_loops<'a>(sim: Sim<'a>, specs: Option<&[LoopSpec]>) -> twin_core::error::Result<Sim<'a>> {
    match specs {
        Some(s) => sim.with_virtual_loops(s.to_vec()),
        None => Ok(sim),
    }
}

/// Fichier de provenance du run (twin_core::provenance), a cote du Parquet de sortie.
const PROV_DEMANDE: &str = "provenance_demande.json";
/// E1 : portee des surcharges, inscrite dans la provenance.
const SIM_OVERRIDES_SCOPE: &str = "E1 (protocole v3 § 9) : sous-reseau simule (voies, facteur de \
     capacite) et borne Q des entrees observees ; pas l'affectation statique ni le routage";
/// E6 : incidence a priori ecrite par `--border-only` (dossier de sortie).
const INCIDENCE: &str = "incidence.parquet";
/// E3 : sorties des boucles virtuelles (dossier de sortie).
const LOOPS_OUT: &str = "virtual_loops.parquet";
const LOOPS_EDGES_OUT: &str = "virtual_loops_edges.parquet";
/// E3 : modele de file, inscrit dans la provenance.
const LOOPS_MODEL: &str = "E3 (protocole v3 § 3.4, S8_declaration_v2) : a l'arret = en file \
     avec earliest_exit_s <= t ; arriere = n_arret x jam_spacing_m / voies de l'arete simulee \
     depuis la ligne d'arret du rang 0, prolonge au rang suivant seulement si l'arete est pleine \
     (file >= stockage) ; Q(d) = part des secondes de l'heure avec arriere >= d ; mesure seule";

/// S2 : regle de bordure inscrite dans la provenance (twin_core::border).
const BORDER_RULE: &str = "S2 v2 : entrees observees min(M, capacite physique), autres a priori ; \
     sorties au credit d'ecoulement, sans plafond exterieur ; roles topologiques";
/// E2 : regle des plafonds de sortie, inscrite dans la provenance.
const EXIT_CAPS_RULE: &str = "E2 (protocole v3 § 4.3 et § 9) : fin d'itineraire sur une sortie \
     plafonnee = credit d'ecoulement (feu aval, capacite) ET credit de frontiere au taux \
     lambda_e x plafond (lambda_e = fins / passages des troncons injectes, fenetre entiere, par \
     graine ; 1 sans passage) ; 1 vehicule = 1 uvp (E4 absent) ; heures de la fenetre exigees, \
     vidange tant que le fichier la couvre, puis credit d'ecoulement seul";
/// E5 : regle de mise a l'echelle des troncons nes dans le secteur, inscrite dans la provenance.
const ORIGIN_SCALE_RULE: &str = "E5 (protocole v3 § 5.2 et § 9.1) : troncons nes dans le secteur \
     (origine du trajet, depart dans la fenetre), par heure de depart : arrondi(facteur x n) \
     departs ; strates (arete d'origine, classe) aux plus forts restes, egalites tirees par la \
     graine ; dans la strate, chaque troncon q div m fois puis q mod m sans remise ; copie = meme \
     itineraire, meme instant ; entrees observees : N = arrondi(cible) - departs a l'origine mis \
     a l'echelle ; heures de la fenetre exigees";
/// S2 : etiquette d'un run de sensibilite a la borne k.
const BORDER_RULE_K: &str = "S2 v2, SENSIBILITE : entrees observees min(M, capacite) puis \
     clamp(P/k, P*k), autres a priori ; sorties au credit d'ecoulement ; roles topologiques";

/// K1 : etiquette des runs lances avec la fixture de test (provenance `params_etiquette`).
const ETIQUETTE_FIXTURE: &str = "parametres de fixture";

/// K1 (decision PM) : lit `--params` et refuse la fixture de test `params_v1.json` (ou une copie
/// derivee) sauf `--params-fixture-test`. Renvoie le texte lu et `true` si c'est la fixture.
fn read_params_text(path: &Path, allow_fixture: bool) -> anyhow::Result<(String, bool)> {
    let text = std::fs::read_to_string(path)
        .with_context(|| format!("lecture des parametres {path:?}"))?;
    let Some(why) = fixture_reason(&file_name(path), &text) else {
        return Ok((text, false));
    };
    if !allow_fixture {
        bail!(
            "parametres refuses : {path:?} est la fixture de test ({why}). Ses valeurs [supply] et \
             [signals] ne sont pas validees par PM (decision K1). Passer l'export de \
             data/params.toml (python -m pipeline.params_json), ou, pour un test ou un diagnostic \
             explicitement etiquete, --params-fixture-test."
        );
    }
    eprintln!("ATTENTION : {ETIQUETTE_FIXTURE} ({why}) ; run etiquete dans la provenance");
    Ok((text, true))
}

/// Nom (sans dossier, caracteres de controle retires) et SHA-256 d'un fichier d'entree.
fn input_file(p: &std::path::Path) -> anyhow::Result<InputFile> {
    let sha256 = sha256::file_hex(p).with_context(|| format!("hash de {p:?}"))?;
    Ok(InputFile {
        name: file_name(p),
        sha256,
    })
}

fn file_name(p: &std::path::Path) -> String {
    p.file_name()
        .map(|n| n.to_string_lossy().into_owned())
        .unwrap_or_default()
        .chars()
        .filter(|c| !c.is_control())
        .collect()
}

/// Dossier du Parquet de sortie (`.` si le chemin n'en a pas).
fn out_dir(out: &std::path::Path) -> &std::path::Path {
    out.parent()
        .filter(|d| !d.as_os_str().is_empty())
        .unwrap_or(std::path::Path::new("."))
}

/// Chemin de `provenance_demande.json` : dossier du Parquet de sortie.
fn provenance_path(out: &std::path::Path) -> PathBuf {
    out_dir(out).join(PROV_DEMANDE)
}

/// Provenance au lancement (statut "en_cours", hash de sortie absent).
/// `params` : parametres effectifs (apres les options CLI qui les remplacent).
fn run_provenance(
    args: &Args,
    params: &Params,
    params_fixture: bool,
    assign: Option<&AssignConfig>,
) -> anyhow::Result<RunProvenance> {
    let trips = args.trips.as_deref().map(input_file).transpose()?;
    let demand_kind = match (&args.trips, args.redraw, &args.od) {
        (Some(_), true, _) => "trips_redraw",
        (Some(_), false, _) => "trips",
        (None, _, Some(_)) => "od",
        _ => "synthetic",
    };
    Ok(RunProvenance {
        schema: twin_core::provenance::SCHEMA,
        engine_version: twin_core::version(),
        statut: "en_cours",
        out: file_name(&args.out),
        out_sha256: None,
        demand_kind,
        trips: trips.as_ref().map(|t| t.name.clone()),
        trips_sha256: trips.map(|t| t.sha256),
        od: args.od.as_deref().map(input_file).transpose()?,
        zones: args.zones.as_deref().map(input_file).transpose()?,
        synthetic_trips: args.synthetic_trips,
        params: input_file(&args.params)?,
        params_fixture,
        params_etiquette: params_fixture.then_some(ETIQUETTE_FIXTURE),
        network: input_file(&args.network)?,
        nodes: input_file(&args.nodes)?,
        intersections: args.intersections.as_deref().map(input_file).transpose()?,
        sector_edges: args.sector_edges.as_deref().map(input_file).transpose()?,
        border_flows: args.border_flows.as_deref().map(input_file).transpose()?,
        border_rule: args.border_flows.as_ref().map(|_| {
            if args.border_k.is_some() {
                BORDER_RULE_K
            } else {
                BORDER_RULE
            }
        }),
        border_k: args.border_k,
        signal_plans: args.signal_plans.as_deref().map(input_file).transpose()?,
        signal_plans_label: None,
        signal_plan_labels: Vec::new(),
        assign: args.assign,
        p_guided: assign.map(|a| a.p_guided),
        max_iterations: assign.map(|a| a.max_iterations),
        reassign_frac: assign.map(|a| a.reassign_frac),
        flow_convergence: assign.map(|a| a.flow_convergence),
        tt_bin_s: assign.map(|a| a.tt_bin_s),
        no_block_box: args.no_block_box,
        // Valeur effective (fichier de parametres ou --min-storage), pas seulement l'option.
        min_storage_veh: params.engine.min_storage_veh,
        cycle_stuck_time_s: params.engine.cycle_stuck_time_s(),
        uturn_mode: uturn_mode(args).label(),
        uturns: match uturn_mode(args) {
            UturnMode::Osm => Some(input_file(&uturns_path(args))?),
            UturnMode::Interdits | UturnMode::PermisTous => None,
        },
        uturns_isolated_edges: Vec::new(),
        non_routables: None,
        redraw: args.redraw,
        demand_seed: args.demand_seed,
        seeds: args.seeds.clone(),
        start_h: args.start_h,
        hours: args.hours,
        drain_h: args.drain_h,
        rayon_threads: worker_threads(),
        static_assign: static_cfg(args)?.map(|cfg| twin_core::provenance::StaticAssignProv {
            cfg,
            bpr_source: args
                .bpr_source
                .clone()
                .unwrap_or_else(|| BPR_SOURCE_DEFAULT.to_string()),
        }),
        incidence: None,
        sim_overrides: None,
        virtual_loops: None,
        exit_caps: None,
        origin_scale: None,
    })
}

/// H8 v4 (reserve a) : table OSM par defaut, resolue depuis la racine du depot (repertoire de
/// la crate a la compilation, `engine/cli/../..`), independamment du dossier de lancement.
fn default_uturns_path() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("..")
        .join("..")
        .join("data")
        .join("processed")
        .join("uturns_osm.parquet")
}

/// Table des demi-tours effective : `--uturns`, sinon la table par defaut.
fn uturns_path(args: &Args) -> PathBuf {
    args.uturns.clone().unwrap_or_else(default_uturns_path)
}

/// H8 : regle des demi-tours demandee (defaut : OSM, decision PM J1).
fn uturn_mode(args: &Args) -> UturnMode {
    if args.uturns_legacy {
        UturnMode::PermisTous
    } else if args.uturns_interdits {
        UturnMode::Interdits
    } else {
        UturnMode::Osm
    }
}

fn write_provenance(prov: &RunProvenance, out: &std::path::Path) -> anyhow::Result<()> {
    let f = provenance_path(out);
    std::fs::write(&f, prov.to_json().context("provenance")?)
        .with_context(|| format!("ecriture de {f:?}"))
}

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
    /// PROGRAMME 2.1 : plans de feux externes etiquetes (Parquet de `python -m
    /// pipeline.feux_reference`, format `twin_core::signals::read_plans`), qui remplacent les
    /// plans reconstruits de leurs noeuds ; les autres noeuds restent `reconstructed`.
    #[arg(long, requires = "intersections")]
    signal_plans: Option<PathBuf>,
    /// Parametres (JSON, meme structure que data/params.toml). La fixture de test
    /// `params_v1.json` (ou une copie derivee) est refusee sauf --params-fixture-test (K1).
    #[arg(long)]
    params: PathBuf,
    /// K1, test ou diagnostic seulement : admet la fixture de test comme --params. Le run est
    /// etiquete « parametres de fixture » (provenance `params_fixture`, `params_etiquette`).
    #[arg(long)]
    params_fixture_test: bool,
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
    /// demand/provisional.parquet. Sans --redraw : demande identique pour toutes les graines.
    #[arg(long, conflicts_with = "od")]
    trips: Option<PathBuf>,
    /// B3 : retirage de la demande par graine a partir de --trips (colonnes origin_zone,
    /// dest_zone en plus) : N ~ Poisson(n) par cellule (zone O, zone D, heure), aretes tirees dans
    /// la distribution empirique de la zone (twin_core::demand::poisson_redraw). Graine de
    /// demande = graine de simulation, ou --demand-seed.
    #[arg(long, requires = "trips")]
    redraw: bool,
    /// P1 : routage adaptatif sensible a la capacite (reaffectation iterative, section
    /// `adaptation` des parametres ; twin_core::assign). Incompatible avec --sector-edges.
    #[arg(long, conflicts_with = "sector_edges")]
    assign: bool,
    /// Part des conducteurs guides (seuls eligibles a la reaffectation). Defaut 0,5 = run
    /// principal (decision PM G2) ; 1 = reference d'equilibre, a passer explicitement.
    #[arg(long, default_value_t = 0.5, requires = "assign")]
    p_guided: f64,
    /// Nombre maximal de reaffectations (remplace `adaptation.max_iterations` des parametres ;
    /// tests rapides G3).
    #[arg(long, requires = "assign")]
    max_iterations: Option<u32>,
    /// T2 / P4 (desactive par defaut) : regle de non-blocage de carrefour, aucun engagement sur
    /// une arete de sortie pleine (passage force S+1 de la regle du coince supprime ; rotation
    /// des interblocages circulaires conservee). Voir twin_core::sim::SimConfig.
    #[arg(long)]
    no_block_box: bool,
    /// H1 (test, desactive par defaut) : stockage minimal par arete en vehicules, applique a toutes
    /// les aretes (remplace `engine.min_storage_veh` des parametres). Valeur PM H1 : 3.
    #[arg(long)]
    min_storage: Option<u32>,
    /// H8, mode par defaut (decision PM J1) : demi-tours permis par la table OSM
    /// (pipeline.uturns), tous les autres interdits. Table absente : erreur (aucun repli).
    /// Defaut : data/processed/uturns_osm.parquet de la racine du depot (pas du dossier courant).
    #[arg(long)]
    uturns: Option<PathBuf>,
    /// H8, reference : ancien routage, demi-tours non controles (resultats identiques aux runs
    /// anterieurs a H8).
    #[arg(long, conflicts_with_all = ["uturns", "uturns_interdits"])]
    uturns_legacy: bool,
    /// H8, borne (option explicite) : tous les demi-tours interdits sauf la seule sortie d'un
    /// noeud, sans table OSM.
    #[arg(long, conflicts_with = "uturns")]
    uturns_interdits: bool,
    /// H10 : CSV d'audit des phases de feux, une ligne par branche entrante de chaque noeud a
    /// feux (twin_core::signals::SignalTable::audit). Sans demande : ecrit l'audit et s'arrete.
    #[arg(long)]
    signals_audit: Option<PathBuf>,
    /// Diagnostic H1 : CSV des anneaux de files pleines releves toutes les 60 s (seed,
    /// iteration, t_s, ring, size, edge_id), simulation finale et iteration 0 si elle est gardee.
    #[arg(long)]
    ring_log: Option<PathBuf>,
    /// Parquet des sorties de l'iteration 0 (routage V1, avant reaffectation).
    #[arg(long, requires = "assign")]
    out_iter0: Option<PathBuf>,
    /// Resume JSON par graine (diagnostics horaires, anneaux, coinces, iterations).
    #[arg(long)]
    summary: Option<PathBuf>,
    /// Mode secteur seul, frontiere figee approchee : aretes du secteur (Parquet, colonne
    /// edge_id). Itineraires calcules sur Paris entier, decoupes au secteur (entree a l'heure du
    /// parcours a vide), puis simulation du seul sous-reseau (plans de feux de Paris conserves).
    #[arg(long)]
    sector_edges: Option<PathBuf>,
    /// S2 (PROGRAMME 2.2) : frontiere figee a flux de bordure observes, avec --sector-edges.
    /// Parquet (edge_id, hour, q_obs_vph) produit par `python -m pipeline.bordure` : entrees
    /// observees au flux observe, borne par la seule capacite physique de l'arete ; autres
    /// entrees a priori ; sorties au credit d'ecoulement (twin_core::border). Les roles sont
    /// topologiques ; une colonne `role` du fichier des aretes doit les reproduire.
    #[arg(long, requires_all = ["sector_edges", "trips"], conflicts_with_all = ["assign", "frozen_zone"])]
    border_flows: Option<PathBuf>,
    /// S2, SENSIBILITE seulement (defaut : aucune) : borne en plus la cible observee a
    /// [P / k, P x k], P = a priori de l'entree pour l'heure. Le run est etiquete dans la
    /// provenance (`border_k`, `border_rule`).
    #[arg(long, requires = "border_flows")]
    border_k: Option<f64>,
    /// P4 (diagnostic) : sous-reseau a frontiere figee sur le disque Lambert-93 « X,Y,R » (m).
    /// Aretes interieures, d'entree et de sortie du disque ; demande = trajets de --trips decoupes
    /// sur leurs itineraires a vide de Paris entier ; injection aux aretes d'entree et plafonds
    /// des aretes de sortie tires des sorties horaires du run de reference (--frozen-from). Voir
    /// frozen.rs. Paris entier inchange.
    #[arg(long, value_delimiter = ',', num_args = 1, requires_all = ["frozen_from", "trips"],
          conflicts_with_all = ["assign", "sector_edges", "redraw"])]
    frozen_zone: Option<Vec<f64>>,
    /// P4 : Parquet par (arete, heure, graine) du run Paris entier de reference.
    #[arg(long, requires = "frozen_zone")]
    frozen_from: Option<PathBuf>,
    /// P4 : graine du run de reference a lire dans --frozen-from (defaut 1).
    #[arg(long, requires = "frozen_zone")]
    frozen_seed: Option<u64>,
    /// S5 (ADR-010 p.22c) : itineraires de Paris entier par affectation STATIQUE a l'equilibre
    /// (Frank-Wolfe, cout BPR sur la capacite des aretes, heure de depart par heure de depart ;
    /// twin_core::static_eq) au lieu du plus court chemin a vide. Exige --bpr-alpha et
    /// --bpr-beta, sans valeur par defaut (absents de params.toml). Ecrit
    /// affectation_statique.json et affectation_statique_flux.parquet dans le dossier de sortie.
    #[arg(long, requires_all = ["trips", "bpr_alpha", "bpr_beta"],
          conflicts_with_all = ["assign", "frozen_zone"])]
    static_assign: bool,
    /// S5 : coefficient BPR alpha.
    #[arg(long, requires = "static_assign")]
    bpr_alpha: Option<f64>,
    /// S5 : exposant BPR beta.
    #[arg(long, requires = "static_assign")]
    bpr_beta: Option<f64>,
    /// S5 : origine des valeurs BPR, inscrite dans la provenance (defaut : proposees, non signees).
    #[arg(long, requires = "static_assign")]
    bpr_source: Option<String>,
    /// S5 : arret quand l'ecart relatif passe sous cette valeur (defaut 1e-3, DEC-log S5).
    #[arg(long, requires = "static_assign")]
    sa_rel_gap: Option<f64>,
    /// S5 : nombre maximal de pas de Frank-Wolfe par heure (defaut 100, DEC-log S5).
    #[arg(long, requires = "static_assign")]
    sa_max_iter: Option<u32>,
    /// Ecrit les flux de bordure (bordure_s<graine>.csv, provenance `bordure_seule`) puis
    /// s'arrete AVANT toute simulation : aucune sortie horaire.
    #[arg(long, requires_all = ["static_assign", "border_flows", "sector_edges"],
          conflicts_with = "redraw")]
    border_only: bool,
    /// E1 (protocole v3, S10_protocole_go_v3_v2 § 3.2 et § 9) : surcharges par arete (Parquet :
    /// edge_id, lanes, capacity_factor ; nul = inchange ; le facteur REMPLACE celui de l'arete)
    /// appliquees au seul sous-reseau SIMULE (stockage, ecoulement) et a la borne Q des entrees
    /// observees de la bordure ; jamais a l'affectation statique ni au routage de Paris entier.
    #[arg(long, requires = "sector_edges")]
    sim_overrides: Option<PathBuf>,
    /// E3 (protocole v3, S10_protocole_go_v3_v2 § 3.4 et § 9) : boucles virtuelles (Parquet :
    /// serie, rang (0 = aval), edge_id, voies, d_m « d1;d2;... ») sur le reseau simule. Mesure
    /// seule : ecrit `virtual_loops.parquet` (serie, d, heure, graine) et
    /// `virtual_loops_edges.parquet` (serie, arete, heure, graine) ; `edges_hourly` inchange.
    #[arg(long, conflicts_with_all = ["assign", "border_only"])]
    virtual_loops: Option<PathBuf>,
    /// E2 (protocole v3, S10_protocole_go_v3_v2 § 4 et § 9) : plafonds horaires des sorties du
    /// secteur (Parquet : edge_id, hour, plafond_uvp_h ; aretes de role `sortie` ou
    /// `entree_sortie`) en mode --border-flows, par `Sim::with_exit_caps`, multiplies par
    /// lambda_e (part des passages injectes sur e qui se terminent sur e). Ecrit
    /// `plafonds_sortie_s<graine>.csv` ; sans l'option, dynamique inchangee (twin_core::exit_caps).
    #[arg(long, requires = "border_flows", conflicts_with = "border_only")]
    exit_caps: Option<PathBuf>,
    /// E5 (protocole v3, S10_protocole_go_v3_v3 § 5.2 et § 9.1) : facteurs horaires (Parquet :
    /// hour 0-23, facteur) des troncons NES dans le secteur, en mode --border-flows : arrondi(f x n)
    /// departs par heure, composition par (arete d'origine, classe) conservee, tirage par graine ;
    /// N des entrees observees = arrondi(cible) - departs a l'origine mis a l'echelle. Ecrit
    /// `origines_s<graine>.csv`. Incompatible avec --border-only (a priori non mis a l'echelle),
    /// --redraw (classes non alignees), --assign et --frozen-zone (twin_core::origin_scale).
    #[arg(long, requires = "border_flows",
          conflicts_with_all = ["border_only", "redraw", "assign", "frozen_zone"])]
    origin_scale: Option<PathBuf>,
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

/// Une replication : sortie finale et informations de mesure.
struct Rep {
    out: SimOutput,
    n_trips: usize,
    n_paths: usize,
    prep: f64,
    sim_s: f64,
    demand: String,
    converged: Option<bool>,
    iterations: Vec<twin_core::assign::IterLog>,
    iter0: Option<SimOutput>,
}

impl Rep {
    fn plain(
        out: SimOutput,
        n_trips: usize,
        n_paths: usize,
        prep: f64,
        sim_s: f64,
        demand: String,
    ) -> Self {
        Self {
            out,
            n_trips,
            n_paths,
            prep,
            sim_s,
            demand,
            converged: None,
            iterations: Vec::new(),
            iter0: None,
        }
    }
}

/// « etiquette n, ... » pour la console.
fn fmt_labels(c: &[(&str, usize)]) -> String {
    c.iter()
        .map(|(l, n)| format!("{l} {n}"))
        .collect::<Vec<_>>()
        .join(", ")
}

/// H10 : CSV de l'audit des phases (une ligne par branche entrante d'un noeud a feux).
fn signals_audit_csv(net: &Network, sig: &SignalTable) -> String {
    let opt = |x: Option<f64>| x.map_or(String::new(), |v| format!("{v:.6}"));
    let mut csv = String::from(
        "node_id,edge_id,highway,lanes,length_m,axis_deg,from_signalized,n_branches,n_phases,\
         n_phases_servies,cycle_s,phase,green_s,eff_green_s,green_share\n",
    );
    for r in sig.audit(net) {
        let e = &net.edges[r.edge];
        csv.push_str(&format!(
            "{},{},{},{},{:.3},{:.3},{},{},{},{},{},{},{},{},{}\n",
            net.node_ids[r.node],
            e.id,
            e.highway.replace(',', ";"),
            e.lanes,
            e.length_m,
            net.axis_deg(r.edge),
            net.signalized[e.from],
            r.n_branches,
            r.n_phases,
            r.n_phases_servies,
            opt(r.cycle_s),
            r.phase.map_or(String::new(), |k| k.to_string()),
            opt(r.green_s),
            opt(r.eff_green_s),
            opt(r.green_share()),
        ));
    }
    csv
}

/// PROGRAMME 2.1 : lit `--signal-plans` (une seule etiquette de source exigee) ; renvoie les
/// plans et leur etiquette.
fn read_external_plans(
    p: &Path,
    net: &Network,
    params: &Params,
) -> anyhow::Result<(Vec<Plan>, String)> {
    let ext = twin_core::signals::read_plans(p, net, &params.signals)
        .with_context(|| format!("plans de feux externes {p:?}"))?;
    let mut labels: Vec<&str> = ext.iter().map(|x| x.source.label()).collect();
    labels.dedup();
    if labels.len() != 1 {
        bail!("plans de feux externes {p:?} : une seule etiquette attendue, lu {labels:?}");
    }
    let label = labels[0].to_string();
    Ok((ext, label))
}

/// Plans du run : plans reconstruits (Webster par classe), puis plans externes sur leurs
/// noeuds s'il y en a. L'audit `--signals-audit` et la simulation lisent cette meme table
/// (P2-v3-moteur-audit : l'audit porte les plans du run, pas les seuls plans reconstruits).
fn run_signals(
    net: &Network,
    params: &Params,
    external: Option<Vec<Plan>>,
) -> anyhow::Result<SignalTable> {
    let signals = SignalTable::reconstruct(net, params).context("feux")?;
    match external {
        None => Ok(signals),
        Some(ext) => signals
            .with_external_plans(net, ext)
            .context("plans de feux externes"),
    }
}

/// S5 : origine des valeurs BPR par defaut (provenance).
const BPR_SOURCE_DEFAULT: &str = "BPR (Bureau of Public Roads 1964) ; valeurs proposees dans \
     docs/params_proposal.toml [s5_affectation], NON signees par PM (absentes de params.toml)";

/// S5 : reglage de l'affectation statique (None sans --static-assign).
fn static_cfg(args: &Args) -> anyhow::Result<Option<StaticConfig>> {
    if !args.static_assign {
        return Ok(None);
    }
    let (Some(a), Some(b)) = (args.bpr_alpha, args.bpr_beta) else {
        bail!("--static-assign exige --bpr-alpha et --bpr-beta");
    };
    let c = StaticConfig {
        bpr_alpha: a,
        bpr_beta: b,
        rel_gap: args.sa_rel_gap.unwrap_or(1e-3),
        max_iterations: args.sa_max_iter.unwrap_or(100),
    };
    c.validate().context("affectation statique")?;
    Ok(Some(c))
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
        no_block_box: args.no_block_box,
    })
}

fn main() -> anyhow::Result<()> {
    let args = Args::parse();
    // P2 (garde-fou) : journal de progression dans le dossier de sortie, ligne `fin` seulement
    // si toutes les sorties sont ecrites.
    let prog = Progress::create(out_dir(&args.out));
    prog.start(&std::env::args().collect::<Vec<_>>().join(" "));
    println!("progression : {:?}", prog.path());
    match run(&args, &prog) {
        Ok(sha) => {
            prog.end(sha.as_deref());
            Ok(())
        }
        Err(e) => {
            prog.error(&format!("{e:#}"));
            Err(e)
        }
    }
}

/// Run complet ; renvoie le SHA-256 du Parquet de sortie (absent : audit des feux seul).
fn run(args: &Args, prog: &Progress) -> anyhow::Result<Option<String>> {
    let cfg = window(args)?;
    let t0 = Instant::now();
    let (params_text, params_fixture) = read_params_text(&args.params, args.params_fixture_test)?;
    let mut params = Params::from_json_str(&params_text).context("parametres")?;
    if let Some(m) = args.min_storage {
        if m == 0 {
            bail!("--min-storage doit etre >= 1");
        }
        params.engine.min_storage_veh = Some(m);
    }
    let mut net = Network::from_parquet(&args.network, &args.nodes, args.intersections.as_deref())
        .context("reseau")?;
    match uturn_mode(args) {
        UturnMode::PermisTous => {
            net.allow_all_uturns();
            eprintln!("demi-tours : permis (reference, ancien routage)");
        }
        UturnMode::Osm => {
            let p = uturns_path(args);
            let p = p.as_path();
            if !p.is_file() {
                bail!(
                    "table des demi-tours OSM absente : {p:?} (mode par defaut, decision PM J1 ; \
                     produite par `python -m pipeline.uturns`). Donner --uturns FICHIER, ou \
                     choisir explicitement --uturns-interdits (borne) ou --uturns-legacy \
                     (reference)."
                );
            }
            let l = net.load_osm_uturns(p).context("demi-tours OSM")?;
            eprintln!(
                "demi-tours : osm, {} permis sur {} ({p:?}) ; impasses interdites par une \
                 restriction explicite : {}",
                l.allowed, l.total, l.dead_end_forbidden
            );
        }
        UturnMode::Interdits => {
            eprintln!(
                "demi-tours : tous interdits sauf impasses (borne, {} permis sur {})",
                net.uturns.allowed.len(),
                net.uturn_pairs().len()
            );
        }
    }
    // H8 v4 (reserve b) : aretes isolees par la regle, recomptees ici et inscrites dans la
    // provenance (jamais silencieux).
    let isolated: Vec<i32> = net
        .turn_isolated_edges()
        .into_iter()
        .map(|e| net.edges[e].id)
        .collect();
    eprintln!(
        "demi-tours : {} arete(s) isolee(s) par la regle (provenance uturns_isolated_edges){}",
        isolated.len(),
        if isolated.is_empty() {
            String::new()
        } else {
            format!(" : {isolated:?}")
        }
    );
    let no_demand = args.synthetic_trips.is_none()
        && args.trips.is_none()
        && (args.od.is_none() || args.zones.is_none());
    // Plans du run (reconstruits, puis `--signal-plans` sur leurs noeuds), construits avant
    // l'audit pour que celui-ci porte les plans effectivement simules.
    let (external, ext_label) = match &args.signal_plans {
        Some(p) => {
            let (ext, label) = read_external_plans(p, &net, &params)?;
            (Some(ext), Some(label))
        }
        None => (None, None),
    };
    let n_ext = external.as_ref().map(Vec::len);
    let signals = run_signals(&net, &params, external)?;
    if let (Some(p), Some(n), Some(l)) = (&args.signal_plans, n_ext, &ext_label) {
        println!(
            "plans de feux externes : {n} plan(s) {l} remplacent les plans reconstruits ({p:?})"
        );
    }
    if let Some(p) = &args.signals_audit {
        std::fs::write(p, signals_audit_csv(&net, &signals))
            .with_context(|| format!("ecriture de {p:?}"))?;
        println!(
            "audit des phases de feux : {p:?} ({} plans)",
            signals.plans.len()
        );
        if no_demand {
            return Ok(None);
        }
    }
    if no_demand {
        bail!("demande : --od et --zones, --trips, ou --synthetic-trips");
    }
    let (listed, table): (Option<Vec<Trip>>, Option<TripTable>) = match &args.trips {
        Some(p) if args.redraw => (None, Some(read_trip_table(p, &net).context("trajets")?)),
        Some(p) => (Some(read_trips(p, &net).context("trajets")?), None),
        None => (None, None),
    };
    let assign_cfg = if args.assign {
        let mut a = AssignConfig::from_params(&params, args.p_guided).context("reaffectation")?;
        if let Some(m) = args.max_iterations {
            a.max_iterations = m;
        }
        Some(a)
    } else {
        None
    };
    let mut prov = run_provenance(args, &params, params_fixture, assign_cfg.as_ref())?;
    prov.uturns_isolated_edges = isolated;
    prov.signal_plans_label = ext_label;
    write_provenance(&prov, &args.out)?;
    println!(
        "provenance : {:?} (trips_sha256={}, params_sha256={})",
        provenance_path(&args.out),
        prov.trips_sha256.as_deref().unwrap_or("-"),
        prov.params.sha256
    );
    let consts = EdgeConsts::new(&net, &params);
    let cost = routing_costs(&net, &consts, &signals);
    // S2 : capacite physique de chaque arete (veh/h) = debit de saturation x voies x facteur.
    let cap_vph: Vec<f64> = consts.cap_vps.iter().map(|c| c * 3600.0).collect();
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
        "engine {} : {} aretes ({} hors grande composante fortement connexe, dont {} motorway), {} noeuds, {} plans de feux ({}) ; preparation {:.1} s",
        twin_core::version(),
        net.edges.len(),
        outside.len(),
        outside_mw,
        net.node_ids.len(),
        signals.plans.len(),
        fmt_labels(&signals.label_counts()),
        t0.elapsed().as_secs_f64()
    );
    // Une replication = (demande tiree, itineraires, simulation) ; graine de demande = graine de
    // simulation sauf si --demand-seed fixe la demande.
    // Mode secteur seul : sous-reseau, plans de Paris restreints, couts du sous-reseau.
    // P4 : roles des aretes du disque et sorties horaires du run de reference.
    let frozen = match (&args.frozen_zone, &args.frozen_from) {
        (Some(z), Some(a)) => {
            let zone = frozen::Zone::from_args(z)?;
            let roles = zone.roles(&net);
            let seed_a = args.frozen_seed.unwrap_or(1);
            let flows = frozen::RefFlows::read(a, seed_a)?;
            let a_sha = sha256::file_hex(a).with_context(|| format!("hash de {a:?}"))?;
            let n = |r: frozen::Role| roles.iter().filter(|x| **x == Some(r)).count();
            println!(
                "P4 sous-reseau a frontiere figee : disque ({:.2}, {:.2}) rayon {:.1} m ; aretes interieures {}, d'entree {}, de sortie {} ; reference {a:?} graine {seed_a} (sha256={a_sha})",
                zone.cx,
                zone.cy,
                zone.r,
                n(frozen::Role::Interieur),
                n(frozen::Role::Entree),
                n(frozen::Role::Sortie)
            );
            let p = out_dir(&args.out).join("zone_edges.csv");
            std::fs::write(&p, frozen::zone_csv(&net, &roles))
                .with_context(|| format!("ecriture de {p:?}"))?;
            Some((roles, flows, a_sha))
        }
        _ => None,
    };
    let mut sector_roles_file: Option<Vec<(usize, Option<String>)>> = None;
    let sector_keep: Option<Vec<bool>> = match (&args.sector_edges, &frozen) {
        (_, Some((roles, ..))) => Some(roles.iter().map(Option::is_some).collect()),
        (None, None) => None,
        (Some(p), None) => {
            let eidx = net.edge_index();
            let mut keep = vec![false; net.edges.len()];
            let batches = read_parquet(p)?;
            let roles_file = if batches
                .first()
                .is_some_and(|b| b.schema().column_with_name("role").is_some())
            {
                Some(col_str(&batches, "role")?)
            } else {
                None
            };
            let mut listed = Vec::new();
            for (i, v) in col_i64(&batches, "edge_id")?.into_iter().enumerate() {
                let Some(&e) = v
                    .and_then(|x| i32::try_from(x).ok())
                    .and_then(|x| eidx.get(&x))
                else {
                    bail!("aretes du secteur ligne {i} : edge_id absent ou inconnu");
                };
                keep[e] = true;
                listed.push(e);
            }
            sector_roles_file = roles_file.map(|r| listed.into_iter().zip(r).collect());
            Some(keep)
        }
    };
    // S2 : roles topologiques du sous-reseau, controles contre la colonne `role` du fichier.
    let border = match (&args.border_flows, &sector_keep) {
        (Some(p), Some(keep)) => {
            let roles = border::Roles::topological(&net, keep).context("roles de bordure")?;
            if let Some(file) = &sector_roles_file {
                let diff: Vec<i32> = file
                    .iter()
                    .filter(|(e, r)| r.as_deref() != Some(roles.label(*e)))
                    .map(|(e, _)| net.edges[*e].id)
                    .collect();
                if !diff.is_empty() {
                    bail!(
                        "roles du fichier des aretes differents des roles topologiques pour {} \
                         arete(s) : {diff:?}",
                        diff.len()
                    );
                }
            }
            let flows = border::BorderFlows::read(p, &net, &roles, args.border_k)
                .context("flux de bordure")?;
            let n = |f: &dyn Fn(usize) -> bool| (0..net.edges.len()).filter(|&e| f(e)).count();
            println!(
                "S2 frontiere figee a bordure observee : entrees {} (observees {}), sorties {}, \
                 borne : capacite physique{} ; roles {}",
                n(&|e| roles.entry[e]),
                flows.edges().len(),
                n(&|e| roles.exit[e]),
                flows
                    .k
                    .map_or(String::new(), |k| format!(" puis SENSIBILITE k = {k}")),
                if sector_roles_file.is_some() {
                    "identiques a la colonne `role` du fichier"
                } else {
                    "calcules (pas de colonne `role`)"
                }
            );
            Some((roles, flows))
        }
        _ => None,
    };
    // E2 : plafonds des sorties (roles topologiques de la bordure).
    let exit_caps_file = match (&args.exit_caps, &border) {
        (Some(p), Some((roles, _))) => {
            let f = twin_core::exit_caps::ExitCapsFile::read(p, &net, &roles.exit)
                .with_context(|| format!("plafonds de sortie {p:?}"))?;
            let n_edges = f.edges().len();
            let n_es = f
                .edges()
                .iter()
                .filter(|&&e| roles.entry[e] && roles.exit[e])
                .count();
            println!(
                "E2 plafonds de sortie : {n_edges} arete(s) de sortie (dont {n_es} \
                 `entree_sortie`), {} ligne(s) ({p:?}) ; taux = lambda_e x plafond",
                f.caps.len()
            );
            prov.exit_caps = Some(twin_core::provenance::ExitCapsProv {
                file: input_file(p)?,
                aretes: n_edges,
                lignes: f.caps.len(),
                regle: EXIT_CAPS_RULE,
                bilans: args
                    .seeds
                    .iter()
                    .map(|s| format!("plafonds_sortie_s{s}.csv"))
                    .collect(),
            });
            Some(f)
        }
        _ => None,
    };
    // E5 : facteurs d'origine et classe de chaque trajet de la demande figee (meme filtre de
    // fenetre que la replication : departs dans [debut - LOOKBACK_S, fin)).
    let origin_in: Option<(twin_core::origin_scale::OriginScale, Vec<u16>)> =
        match (&args.origin_scale, &border) {
            (Some(p), Some(_)) => {
                let sc = twin_core::origin_scale::OriginScale::read(p)
                    .with_context(|| format!("facteurs d'origine {p:?}"))?;
                sc.check_window(cfg.start_s, cfg.end_s)
                    .with_context(|| format!("facteurs d'origine {p:?}"))?;
                let Some(l) = &listed else {
                    bail!("--origin-scale : demande figee (--trips sans --redraw) exigee");
                };
                let t_lo = cfg.start_s - border::LOOKBACK_S;
                let in_window = |x: &Trip| x.depart_s >= t_lo && x.depart_s < cfg.end_s;
                let (label, classes) = match args
                    .trips
                    .as_deref()
                    .map(twin_core::demand::read_trip_classes)
                    .transpose()
                    .context("classes des trajets")?
                    .flatten()
                {
                    Some((_, all)) => {
                        if all.len() != l.len() {
                            bail!(
                                "classes des trajets : {} pour {} trajets",
                                all.len(),
                                l.len()
                            );
                        }
                        let c: Vec<u16> = l
                            .iter()
                            .zip(all)
                            .filter(|(x, _)| in_window(x))
                            .map(|(_, c)| c)
                            .collect();
                        ("colonne classe de --trips", c)
                    }
                    None => {
                        eprintln!(
                            "E5 : colonne `classe` absente de --trips, classe « sans_classe »"
                        );
                        (
                            "sans_classe",
                            vec![0; l.iter().filter(|x| in_window(x)).count()],
                        )
                    }
                };
                println!(
                    "E5 facteurs d'origine : {} heure(s) ({p:?}), facteurs de {} a {} ; strates \
                     (arete d'origine, classe : {label})",
                    sc.factor.len(),
                    sc.factor.values().copied().fold(f64::INFINITY, f64::min),
                    sc.factor
                        .values()
                        .copied()
                        .fold(f64::NEG_INFINITY, f64::max)
                );
                prov.origin_scale = Some(twin_core::provenance::OriginScaleProv {
                    file: input_file(p)?,
                    heures: sc.factor.len(),
                    regle: ORIGIN_SCALE_RULE,
                    classe: label,
                    bilans: args
                        .seeds
                        .iter()
                        .map(|s| format!("origines_s{s}.csv"))
                        .collect(),
                });
                Some((sc, classes))
            }
            _ => None,
        };
    let mut sim_changed: Vec<usize> = Vec::new();
    let sector = match sector_keep {
        None => None,
        Some(keep) => {
            let (mut sub, edge_map, node_map) = net.subnetwork(&keep).context("sous-reseau")?;
            if let Some(p) = &args.sim_overrides {
                let ov = twin_core::network::read_overrides(p)
                    .with_context(|| format!("surcharges {p:?}"))?;
                sim_changed = sub.apply_overrides(&ov).context("surcharges")?;
                prov.sim_overrides = Some(twin_core::provenance::SimOverridesProv {
                    file: input_file(p)?,
                    aretes: sim_changed.len(),
                    portee: SIM_OVERRIDES_SCOPE,
                });
                println!(
                    "E1 surcharges : {} arete(s) du sous-reseau simule ({p:?}) ; borne Q de la \
                     bordure surchargee, affectation statique inchangee",
                    sim_changed.len()
                );
            }
            let sig = signals
                .restrict(&edge_map, &node_map, sub.edges.len())
                .context("feux du secteur")?;
            let sub_consts = EdgeConsts::new(&sub, &params);
            let sub_cost = routing_costs(&sub, &sub_consts, &sig);
            println!(
                "secteur (sous-reseau) : {} aretes, {} noeuds, {} plans de feux ({})",
                sub.edges.len(),
                sub.node_ids.len(),
                sig.plans.len(),
                fmt_labels(&sig.label_counts())
            );
            Some((sub, sig, sub_consts, sub_cost, keep, edge_map))
        }
    };
    // E1 : borne Q de la bordure sur les capacites surchargees (copie exacte sans surcharge).
    let cap_border: Vec<f64> = match &sector {
        Some((_, _, sub_consts, _, _, edge_map)) if !sim_changed.is_empty() => {
            border::override_capacity(&cap_vph, edge_map, &sim_changed, &sub_consts.cap_vps)?
        }
        _ => cap_vph.clone(),
    };
    // PROGRAMME 2.1 : etiquettes des plans du reseau effectivement simule, dans la provenance.
    let simulated = sector.as_ref().map_or(&signals, |s| &s.1);
    prov.signal_plan_labels = simulated
        .label_counts()
        .into_iter()
        .map(|(l, n)| (l.to_string(), n))
        .collect();
    // E3 : chaines des boucles virtuelles resolues sur le reseau simule.
    let loop_specs: Option<Vec<LoopSpec>> = match &args.virtual_loops {
        None => None,
        Some(p) => {
            let raw = twin_core::loops::read_loops(p).with_context(|| format!("boucles {p:?}"))?;
            let net_sim = sector.as_ref().map_or(&net, |s| &s.0);
            let specs = twin_core::loops::resolve(&raw, net_sim).context("boucles")?;
            println!(
                "E3 boucles virtuelles : {} serie(s), {} distance(s) ({p:?}) ; mesure seule",
                specs.len(),
                specs.iter().map(|s| s.d_m.len()).sum::<usize>()
            );
            prov.virtual_loops = Some(twin_core::provenance::VirtualLoopsProv {
                file: input_file(p)?,
                series: specs.len(),
                modele: LOOPS_MODEL,
                sorties: None,
            });
            Some(specs)
        }
    };
    write_provenance(&prov, &args.out)?;
    // S5 : affectation statique a l'equilibre sur Paris entier (une fois si la demande est figee).
    let sa_cfg = static_cfg(args)?;
    let (sa_cap, sa_fallback) = bpr_capacity_vph(&net, &consts, &signals);
    let sa_t_lo = cfg.start_s
        - if args.border_flows.is_some() {
            border::LOOKBACK_S
        } else {
            0.0
        };
    let sa_run = |trips: &[Trip], tag: &str| -> twin_core::error::Result<Option<StaticEq>> {
        let Some(c) = &sa_cfg else { return Ok(None) };
        let ts = Instant::now();
        let eq = static_equilibrium(&net, &cost, &sa_cap, trips, c)?;
        let secs = ts.elapsed().as_secs_f64();
        let dir = out_dir(&args.out);
        let js = eq.log_json(sa_fallback, secs)?;
        std::fs::write(dir.join(format!("affectation_statique{tag}.json")), js)?;
        eq.write_flows_parquet(
            &net,
            &cost,
            &sa_cap,
            &dir.join(format!("affectation_statique_flux{tag}.parquet")),
        )?;
        let worst = eq.logs().iter().map(|l| l.rel_gap).fold(0.0, f64::max);
        println!(
            "S5 affectation statique{tag} : {} heure(s), ecart relatif max {worst:.2e}, \
             convergees {}/{}, {secs:.1} s",
            eq.hours.len(),
            eq.logs().iter().filter(|l| l.converged).count(),
            eq.hours.len()
        );
        Ok(Some(eq))
    };
    let sa_shared: Option<StaticEq> = match (&listed, &sa_cfg) {
        (Some(l), Some(_)) => {
            let w: Vec<Trip> = l
                .iter()
                .filter(|x| x.depart_s >= sa_t_lo && x.depart_s < cfg.end_s)
                .copied()
                .collect();
            sa_run(&w, "")?
        }
        _ => None,
    };
    if args.border_only {
        let (Some((roles, flows)), Some((sub, _, _, _, _, edge_map)), Some(l), Some(eq)) =
            (&border, &sector, &listed, &sa_shared)
        else {
            bail!("--border-only : bordure, secteur et demande figee exiges");
        };
        let trips: Vec<Trip> = l
            .iter()
            .filter(|x| x.depart_s >= sa_t_lo && x.depart_s < cfg.end_s)
            .copied()
            .collect();
        // E6 : classe de chaque trajet, pour le seul comptage d'incidence (jamais la dynamique).
        let (class_names, class_label, classes) = match args
            .trips
            .as_deref()
            .map(twin_core::demand::read_trip_classes)
            .transpose()
            .context("classes des trajets")?
            .flatten()
        {
            Some((names, all)) => {
                if all.len() != l.len() {
                    bail!(
                        "classes des trajets : {} pour {} trajets",
                        all.len(),
                        l.len()
                    );
                }
                let c: Vec<u16> = l
                    .iter()
                    .zip(all)
                    .filter(|(x, _)| x.depart_s >= sa_t_lo && x.depart_s < cfg.end_s)
                    .map(|(_, c)| c)
                    .collect();
                (names, "colonne classe de --trips", c)
            }
            None => {
                eprintln!(
                    "incidence : colonne `classe` absente de --trips, classe « sans_classe »"
                );
                (
                    vec!["sans_classe".to_string()],
                    "sans_classe",
                    vec![0; trips.len()],
                )
            }
        };
        let mut per_seed = Vec::with_capacity(args.seeds.len());
        for &seed in &args.seeds {
            let (routes, err) = eq.routes(&trips, seed)?;
            std::fs::write(
                out_dir(&args.out).join(format!("affectation_statique_discret_s{seed}.json")),
                twin_core::static_eq::discretisation_json(&err)?,
            )?;
            let pr = border::prepare(
                &net,
                &trips,
                &routes,
                &cost,
                roles,
                edge_map,
                sub.edges.len(),
                flows,
                &cap_border,
                cfg.start_s,
                cfg.end_s,
                seed,
            )?;
            let p = out_dir(&args.out).join(format!("bordure_s{seed}.csv"));
            std::fs::write(&p, border::rows_csv(&pr.rows))
                .with_context(|| format!("ecriture de {p:?}"))?;
            let inc = border::incidence(
                &net,
                &trips,
                &classes,
                &routes,
                &cost,
                roles,
                edge_map,
                cfg.start_s,
                cfg.end_s,
            )?;
            per_seed.push((seed, inc));
        }
        let batch = border::incidence_batch(&per_seed, &class_names).context("incidence")?;
        let p = out_dir(&args.out).join(INCIDENCE);
        let f = File::create(&p).with_context(|| format!("creation de {p:?}"))?;
        write_parquet(BufWriter::new(f), &batch).context("ecriture de l'incidence")?;
        prov.incidence = Some(twin_core::provenance::IncidenceProv {
            file: input_file(&p)?,
            classe: class_label,
            classes: class_names,
            lignes: batch.num_rows(),
        });
        prov.statut = "bordure_seule";
        write_provenance(&prov, &args.out)?;
        println!(
            "bordure seule : {} graine(s), aucune simulation ; incidence {:?} ({} lignes)",
            args.seeds.len(),
            p,
            batch.num_rows()
        );
        return Ok(None);
    }
    let replicate = |seed: u64| -> twin_core::error::Result<Rep> {
        let tp = Instant::now();
        let ds = args.demand_seed.unwrap_or(seed);
        let mut demand = if let Some(p) = &args.trips {
            if args.redraw {
                format!("retirage de Poisson de {p:?}, graine {ds}")
            } else {
                format!("liste figee {p:?} (identique pour toutes les graines)")
            }
        } else if args.od.is_some() {
            format!("OD/horaire, graine {ds}")
        } else {
            format!("synthetique, graine {ds}")
        };
        if let (Some((.., sha)), Some(a)) = (&frozen, &args.frozen_from) {
            demand.push_str(&format!(
                " ; P4 frontiere figee, reference {a:?} (sha256={sha})"
            ));
        }
        // S2 : trajets partis jusqu'a LOOKBACK_S avant la fenetre (reserve des entrees).
        let t_lo = cfg.start_s
            - if border.is_some() {
                border::LOOKBACK_S
            } else {
                0.0
            };
        let trips: Vec<Trip> = match (&args.od, &args.zones, args.synthetic_trips) {
            _ if table.is_some() => table
                .iter()
                .flat_map(|t| poisson_redraw(t, ds))
                .filter(|x| x.depart_s >= t_lo && x.depart_s < cfg.end_s)
                .collect(),
            _ if listed.is_some() => listed
                .iter()
                .flatten()
                .filter(|x| x.depart_s >= t_lo && x.depart_s < cfg.end_s)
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
        if let Some(ac) = &assign_cfg {
            let prep = tp.elapsed().as_secs_f64();
            let ts = Instant::now();
            let keep_first = args.out_iter0.is_some() || args.summary.is_some();
            let r = adaptive_assignment_observed(
                &net,
                &params,
                &signals,
                &trips,
                cfg,
                seed,
                ac,
                keep_first,
                prog.assign_observer(seed),
            )?;
            return Ok(Rep {
                n_trips: trips.len(),
                n_paths: r.routes.paths.len(),
                prep,
                sim_s: ts.elapsed().as_secs_f64(),
                demand,
                converged: Some(r.converged),
                iterations: r.log,
                iter0: r.first,
                out: r.last,
            });
        }
        let routes = if sa_cfg.is_some() {
            let own;
            let eq = match &sa_shared {
                Some(e) => e,
                None => {
                    own = sa_run(&trips, &format!("_s{seed}"))?;
                    match &own {
                        Some(e) => e,
                        None => {
                            return Err(twin_core::error::EngineError::Invalid(
                                "S5 : affectation absente".into(),
                            ))
                        }
                    }
                }
            };
            let (r, err) = eq.routes(&trips, seed)?;
            let worst = err.iter().map(|x| x.1).fold(0.0, f64::max);
            demand.push_str(&format!(
                " ; S5 itineraires d'equilibre statique (tirage systematique, ecart discret max \
                 {worst:.3})"
            ));
            std::fs::write(
                out_dir(&args.out).join(format!("affectation_statique_discret_s{seed}.json")),
                twin_core::static_eq::discretisation_json(&err)?,
            )?;
            r
        } else {
            shortest_routes(&net, &trips, &cost)
        };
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
            let o = with_loops(Sim::new(sc, cfg, seed)?, loop_specs.as_deref())?
                .run_with(|t| prog.hour(None, &t));
            return Ok(Rep::plain(
                o,
                trips.len(),
                routes.paths.len(),
                prep,
                ts.elapsed().as_secs_f64(),
                demand,
            ));
        };
        if let Some((roles, flows)) = &border {
            let origin = match &origin_in {
                None => None,
                Some((sc, classes)) => {
                    if classes.len() != trips.len() {
                        return Err(twin_core::error::EngineError::Invalid(format!(
                            "E5 : {} classes pour {} trajets",
                            classes.len(),
                            trips.len()
                        )));
                    }
                    Some(border::OriginScaleInput { scale: sc, classes })
                }
            };
            let pr = border::prepare_scaled(
                &net,
                &trips,
                &routes,
                &cost,
                roles,
                edge_map,
                sub.edges.len(),
                flows,
                &cap_border,
                cfg.start_s,
                cfg.end_s,
                seed,
                origin,
            )?;
            let p = out_dir(&args.out).join(format!("bordure_s{seed}.csv"));
            std::fs::write(&p, border::rows_csv(&pr.rows))
                .map_err(twin_core::error::EngineError::from)?;
            if origin_in.is_some() {
                let po = out_dir(&args.out).join(format!("origines_s{seed}.csv"));
                std::fs::write(&po, twin_core::origin_scale::rows_csv(&pr.origines))
                    .map_err(twin_core::error::EngineError::from)?;
                demand.push_str(&format!(
                    " ; E5 origines mises a l'echelle : {} troncons nes dans le secteur -> {} \
                     departs ; bilan {po:?}",
                    pr.origines.iter().map(|r| r.n).sum::<u64>(),
                    pr.origine_secteur
                ));
            }
            let sum = |src: border::Source, f: &dyn Fn(&border::EntryHour) -> u64| -> u64 {
                pr.rows.iter().filter(|r| r.source == src).map(f).sum()
            };
            let obs = border::Source::Observe;
            let apr = border::Source::APriori;
            demand.push_str(&format!(
                " ; S2 bordure observee : injectes observes {} (reutilises {}, deficit {}, \
                 entree-heures bornees {}), a priori {}, origine secteur {} ; bilan {p:?}",
                sum(obs, &|r| r.injectes),
                sum(obs, &|r| r.reutilises),
                sum(obs, &|r| r.deficit),
                pr.rows.iter().filter(|r| r.borne != 0).count(),
                sum(apr, &|r| r.injectes),
                pr.origine_secteur
            ));
            let prep = tp.elapsed().as_secs_f64();
            let ts = Instant::now();
            let sc = Scenario {
                net: sub,
                params: &params,
                signals: sig,
                trips: &pr.trips,
                routes: &pr.routes,
            };
            let sim = with_loops(Sim::new(sc, cfg, seed)?, loop_specs.as_deref())?
                .with_exit_signal(pr.exit_mask.clone())?;
            // E2 : plafonds des sorties x lambda_e (sans l'option : simulation inchangee).
            let sim = match &exit_caps_file {
                None => sim,
                Some(f) => {
                    let lam = twin_core::exit_caps::passages(&pr.routes, sub.edges.len())?;
                    let (caps, rows) = twin_core::exit_caps::build(
                        f,
                        &net,
                        edge_map,
                        &lam,
                        cfg.start_s,
                        cfg.end_s,
                        cfg.max_drain_s,
                    )?;
                    let p = out_dir(&args.out).join(format!("plafonds_sortie_s{seed}.csv"));
                    std::fs::write(&p, twin_core::exit_caps::rows_csv(&rows))
                        .map_err(twin_core::error::EngineError::from)?;
                    let below = rows.iter().filter(|r| r.lambda < 1.0).count();
                    demand.push_str(&format!(
                        " ; E2 plafonds de sortie : {} arete-heure(s), dont {below} a lambda < 1 ; \
                         bilan {p:?}",
                        rows.len()
                    ));
                    sim.with_exit_caps(caps)?
                }
            };
            let o = sim.run_with(|t| prog.hour(None, &t));
            if exit_caps_file.is_some() {
                println!(
                    "E2 attentes au plafond de sortie (pas x tete prete), graine {seed} : {}",
                    o.exit_cap_waits
                );
            }
            return Ok(Rep::plain(
                o,
                pr.trips.len(),
                pr.routes.paths.len(),
                prep,
                ts.elapsed().as_secs_f64(),
                demand,
            ));
        }
        if let Some((roles, flows, _)) = &frozen {
            let pr = frozen::prepare(
                &net,
                &trips,
                &routes,
                &cost,
                roles,
                edge_map,
                sub.edges.len(),
                flows,
                cfg.start_s,
                cfg.end_s,
            )
            .map_err(|e| twin_core::error::EngineError::Invalid(format!("P4 : {e:#}")))?;
            let csv = frozen::injection_csv(&pr);
            print!(
                "P4 injection, graine {seed} :
{csv}"
            );
            println!(
                "P4 reserve de troncons venant de l'exterieur : {} ; non injectes : {}",
                pr.reserve, pr.reserve_non_injectee
            );
            let p = out_dir(&args.out).join(format!("injection_s{seed}.csv"));
            std::fs::write(&p, csv).map_err(twin_core::error::EngineError::from)?;
            let prep = tp.elapsed().as_secs_f64();
            let ts = Instant::now();
            let sc = Scenario {
                net: sub,
                params: &params,
                signals: sig,
                trips: &pr.trips,
                routes: &pr.routes,
            };
            let o = with_loops(Sim::new(sc, cfg, seed)?, loop_specs.as_deref())?
                .with_exit_caps(pr.caps.clone())?
                .run_with(|t| prog.hour(None, &t));
            println!(
                "P4 attentes au plafond de frontiere (pas x tete prete), graine {seed} : {}",
                o.exit_cap_waits
            );
            return Ok(Rep::plain(
                o,
                pr.trips.len(),
                pr.routes.paths.len(),
                prep,
                ts.elapsed().as_secs_f64(),
                demand,
            ));
        }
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
        let o = with_loops(Sim::new(sc, scfg, seed)?, loop_specs.as_deref())?
            .run_with(|t| prog.hour(None, &t));
        Ok(Rep::plain(
            o,
            sub_trips.len(),
            sub_routes.paths.len(),
            prep,
            ts.elapsed().as_secs_f64(),
            demand,
        ))
    };
    let t1 = Instant::now();
    let reps = par_replications(&args.seeds, replicate).context("simulation")?;
    let wall = t1.elapsed().as_secs_f64();
    let mut outs = Vec::with_capacity(reps.len());
    let mut firsts = Vec::new();
    let mut summaries = Vec::with_capacity(reps.len());
    for rep in reps {
        let o = rep.out;
        let simulated_h = (o.end_time_s - cfg.start_s) / 3600.0;
        println!(
            "graine {} (demande : {}) : trajets={} itineraires={} injectes={} arrives={} en_cours={} non_routables={} coinces={} rotations_au_rouge={} rotations_cycle={} fin={:.0} s ({:.2} h simulees) ; mur : demande+routage {:.2} s, simulation {:.2} s",
            o.seed,
            rep.demand,
            rep.n_trips,
            rep.n_paths,
            o.departed, o.arrived, o.en_cours, o.unroutable, o.stuck_total, o.rotations_au_rouge, o.rotations_cycle, o.end_time_s, simulated_h,
            rep.prep,
            rep.sim_s
        );
        let net_out = match &sector {
            Some((sub, ..)) => sub,
            None => &net,
        };
        let crit = p1_criteria(net_out, &o);
        let pct = |x: Option<f64>| x.map_or("-".into(), |x| format!("{:.3} %", 100.0 * x));
        let kmh = |x: Option<f64>| x.map_or("-".into(), |x| format!("{x:.2}"));
        println!(
            "  criteres P1 (G1) : (a) releves avec anneau (vidange comprise) {} sur {} heure(s) ; (b) coinces cumules / injectes {}/{} = {} ; (b') en route fin / injectes {}/{} = {} ; T2 refus {} ; (c) Edie pointe {:?} = {} km/h, hors vidange {:?} = {} km/h",
            crit.releves_anneau_total,
            crit.heures_avec_anneau,
            crit.coinces_cumules,
            crit.injectes_cumules,
            if crit.coinces_sans_objet {
                "sans objet (T2)".into()
            } else {
                pct(crit.part_coinces_cumules)
            },
            crit.en_cours_fin,
            crit.injectes_cumules,
            pct(crit.part_en_cours_fin),
            crit.t2_refus,
            crit.heures_pointe,
            kmh(crit.edie_pointe_kmh),
            crit.heures_pointe_hors_vidange,
            kmh(crit.edie_pointe_hors_vidange_kmh)
        );
        for h in &crit.heures {
            println!(
                "    heure {}{} : anneaux {}/{} (max {}) ; coinces {} ; en route fin {} ({}) ; Edie {} km/h",
                h.hour,
                if h.vidange { " (vidange)" } else { "" },
                h.releves_anneau,
                h.releves,
                h.anneau_max,
                pct(h.part_coinces_cumules),
                h.en_cours_fin,
                pct(h.part_en_cours_fin),
                kmh(h.edie_kmh)
            );
        }
        for l in &rep.iterations {
            println!(
                "  iteration {} : relative gap (rapport, couts de Little) tous {:.4} / guides {:.4} (non FIFO {}) ; anneaux {} ; coinces {} ; rotations_cycle {} ; en route fin {} ; Edie pointe {} km/h (hors vidange {}) ; variation des flux {} ; recalcules {} changes {} ; mur sim {:.1} s gap {:.1} s routage {:.1} s",
                l.iteration,
                l.relative_gap,
                l.relative_gap_guided,
                l.gap_non_fifo,
                l.releves_anneau,
                pct(l.part_coinces_cumules),
                l.rotations_cycle,
                pct(l.part_en_cours_fin),
                kmh(l.edie_pointe_kmh),
                kmh(l.edie_pointe_hors_vidange_kmh),
                l.flow_change.map_or("-".into(), |x| format!("{:.2} %", 100.0 * x)),
                l.reassigned,
                l.changed,
                l.sim_wall_s,
                l.gap_wall_s,
                l.route_wall_s
            );
        }
        if let Some(c) = rep.converged {
            let it = rep.iterations.len().saturating_sub(1);
            println!(
                "  reaffectation : {it} reaffectation(s), {} ; variation finale des flux {:?}",
                if c {
                    "convergee"
                } else {
                    "NON convergee (plafond d'iterations)"
                },
                rep.iterations.last().and_then(|l| l.flow_change)
            );
        }
        summaries.push(RunSummary {
            no_block_box: args.no_block_box,
            criteria: crit,
            criteria_iter0: rep.iter0.as_ref().map(|f| p1_criteria(net_out, f)),
            seed: o.seed,
            demand: rep.demand,
            trips: rep.n_trips,
            prep_wall_s: rep.prep,
            sim_wall_s: rep.sim_s,
            result: SimSummary::of(&o),
            iter0: rep.iter0.as_ref().map(SimSummary::of),
            assign: assign_cfg,
            converged: rep.converged,
            iterations: rep.iterations,
        });
        if let Some(f) = rep.iter0 {
            firsts.push(f);
        }
        outs.push(o);
    }
    if let Some(p) = &args.summary {
        std::fs::write(p, summaries_json(&summaries).context("resume")?)
            .with_context(|| format!("ecriture de {p:?}"))?;
    }
    if let Some(p) = &args.ring_log {
        let nets = match &sector {
            Some((sub, ..)) => sub,
            None => &net,
        };
        let mut csv = String::from(
            "seed,iteration,t_s,ring,size,edge_id
",
        );
        let tagged = outs
            .iter()
            .map(|o| (o, "final"))
            .chain(firsts.iter().map(|o| (o, "0")));
        for (o, it) in tagged {
            for s in &o.ring_log {
                for (k, r) in s.rings.iter().enumerate() {
                    for &e in r {
                        csv.push_str(&format!(
                            "{},{},{},{},{},{}
",
                            o.seed,
                            it,
                            s.t_s,
                            k,
                            r.len(),
                            nets.edges[e as usize].id
                        ));
                    }
                }
            }
        }
        std::fs::write(p, csv).with_context(|| format!("ecriture de {p:?}"))?;
    }
    if let Some(p) = &args.out_iter0 {
        let b = to_record_batch(&net, &consts, &firsts).context("sorties iteration 0")?;
        let f = File::create(p).with_context(|| format!("creation de {p:?}"))?;
        write_parquet(BufWriter::new(f), &b).context("ecriture Parquet iteration 0")?;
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
    if let Some(vl) = prov.virtual_loops.as_mut() {
        let net_sim = sector.as_ref().map_or(&net, |s| &s.0);
        let (a, b) = twin_core::loops::loops_batches(net_sim, &outs).context("boucles")?;
        let mut files = Vec::new();
        for (name, batch) in [(LOOPS_OUT, &a), (LOOPS_EDGES_OUT, &b)] {
            let p = out_dir(&args.out).join(name);
            let f = File::create(&p).with_context(|| format!("creation de {p:?}"))?;
            write_parquet(BufWriter::new(f), batch).context("ecriture des boucles")?;
            println!("{} lignes ecrites dans {p:?}", batch.num_rows());
            files.push(input_file(&p)?);
        }
        vl.sorties = Some(files);
    }
    prov.statut = "termine";
    prov.non_routables = Some(outs.iter().map(|o| o.unroutable).collect());
    let sha = sha256::file_hex(&args.out).context("hash de la sortie")?;
    prov.out_sha256 = Some(sha.clone());
    write_provenance(&prov, &args.out)?;
    Ok(Some(sha))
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

    #[test]
    fn options_b3_p1() {
        let base = [
            "cli",
            "--network",
            "n",
            "--nodes",
            "m",
            "--params",
            "p",
            "--out",
            "o",
        ];
        let with = |extra: &[&str]| {
            let mut v: Vec<&str> = base.to_vec();
            v.extend_from_slice(extra);
            Args::try_parse_from(v)
        };
        // --redraw exige --trips ; --assign refuse le mode secteur ; --p-guided exige --assign.
        assert!(with(&["--redraw"]).is_err());
        assert!(with(&["--trips", "t", "--redraw"]).unwrap().redraw);
        assert!(with(&["--trips", "t", "--assign", "--sector-edges", "s"]).is_err());
        assert!(with(&["--trips", "t", "--p-guided", "0.5"]).is_err());
        let a = with(&["--trips", "t", "--assign", "--p-guided", "1"]).unwrap();
        assert!(a.assign && (a.p_guided - 1.0).abs() < 1e-12);
        // G2 : 0,5 par defaut ; G3 : --max-iterations exige --assign ; T2 desactive par defaut.
        let a = with(&["--trips", "t", "--assign", "--max-iterations", "5"]).unwrap();
        assert!((a.p_guided - 0.5).abs() < 1e-12 && a.max_iterations == Some(5));
        assert!(!a.no_block_box);
        assert!(with(&["--trips", "t", "--max-iterations", "5"]).is_err());
        assert!(
            with(&["--trips", "t", "--no-block-box"])
                .unwrap()
                .no_block_box
        );
        let c = window(&with(&["--trips", "t", "--no-block-box"]).unwrap()).unwrap();
        assert!(c.no_block_box);
        // H8 / J1 : mode OSM par defaut (table par defaut) ; --uturns-interdits (borne) et
        // --uturns-legacy (reference) explicites et exclusifs.
        let m = |extra: &[&str]| uturn_mode(&with(extra).unwrap());
        assert_eq!(m(&["--trips", "t"]), UturnMode::Osm);
        // H8 v4 (reserve a) : table par defaut resolue depuis la racine du depot, pas depuis le
        // dossier courant (cargo test tourne dans engine/cli, ou un chemin relatif echouerait).
        let d = uturns_path(&with(&["--trips", "t"]).unwrap());
        assert_eq!(d, default_uturns_path());
        assert!(d.is_absolute());
        assert!(d.ends_with("data/processed/uturns_osm.parquet"));
        let root = d.ancestors().nth(3).unwrap();
        assert!(root.join("engine").join("cli").join("Cargo.toml").is_file());
        assert!(root
            .join("pipeline")
            .join("pipeline")
            .join("uturns.py")
            .is_file());
        assert_ne!(
            std::env::current_dir().unwrap().canonicalize().unwrap(),
            root.canonicalize().unwrap()
        );
        assert_eq!(
            uturns_path(&with(&["--trips", "t", "--uturns", "u"]).unwrap()),
            PathBuf::from("u")
        );
        assert_eq!(m(&["--trips", "t", "--uturns", "u"]), UturnMode::Osm);
        assert_eq!(
            m(&["--trips", "t", "--uturns-legacy"]),
            UturnMode::PermisTous
        );
        assert_eq!(
            m(&["--trips", "t", "--uturns-interdits"]),
            UturnMode::Interdits
        );
        assert!(with(&["--trips", "t", "--uturns", "u", "--uturns-legacy"]).is_err());
        assert!(with(&["--trips", "t", "--uturns", "u", "--uturns-interdits"]).is_err());
        assert!(with(&["--trips", "t", "--uturns-interdits", "--uturns-legacy"]).is_err());
        // P4 : --frozen-zone exige --frozen-from et --trips, exclut --assign et --sector-edges.
        let z = [
            "--trips",
            "t",
            "--frozen-zone",
            "1,2,3",
            "--frozen-from",
            "a",
        ];
        let a = with(&z).unwrap();
        assert_eq!(a.frozen_zone, Some(vec![1.0, 2.0, 3.0]));
        assert!(a.frozen_seed.is_none());
        assert!(with(&["--trips", "t", "--frozen-zone", "1,2,3"]).is_err());
        assert!(with(&["--frozen-zone", "1,2,3", "--frozen-from", "a"]).is_err());
        assert!(with(&[&z[..], &["--assign"]].concat()).is_err());
        assert!(with(&[&z[..], &["--sector-edges", "s"]].concat()).is_err());
        assert!(with(&["--trips", "t", "--frozen-from", "a"]).is_err());
        // S2 : --border-flows exige --sector-edges et --trips, exclut --assign et --frozen-zone.
        let b = ["--trips", "t", "--sector-edges", "s", "--border-flows", "b"];
        assert!(with(&b).unwrap().border_flows.is_some());
        assert!(with(&b).unwrap().border_k.is_none());
        assert_eq!(
            with(&[&b[..], &["--border-k", "2"]].concat())
                .unwrap()
                .border_k,
            Some(2.0)
        );
        assert!(with(&["--trips", "t", "--sector-edges", "s", "--border-k", "2"]).is_err());
        assert!(with(&["--trips", "t", "--border-flows", "b"]).is_err());
        assert!(with(&["--sector-edges", "s", "--border-flows", "b"]).is_err());
        assert!(with(&[&b[..], &["--assign"]].concat()).is_err());
        assert!(
            with(&[&b[..], &["--frozen-zone", "1,2,3", "--frozen-from", "a"]].concat()).is_err()
        );
        // E1 : --sim-overrides exige --sector-edges (sous-reseau simule) ; absent par defaut.
        assert!(with(&b).unwrap().sim_overrides.is_none());
        assert!(with(&["--trips", "t", "--sim-overrides", "o"]).is_err());
        assert_eq!(
            with(&[&b[..], &["--sim-overrides", "o"]].concat())
                .unwrap()
                .sim_overrides,
            Some(PathBuf::from("o"))
        );
        // E3 : --virtual-loops absent par defaut ; incompatible avec --assign et --border-only.
        assert!(with(&b).unwrap().virtual_loops.is_none());
        assert_eq!(
            with(&[&b[..], &["--virtual-loops", "v"]].concat())
                .unwrap()
                .virtual_loops,
            Some(PathBuf::from("v"))
        );
        assert!(with(&[&b[..], &["--virtual-loops", "v", "--assign"]].concat()).is_err());
        // E5 : --origin-scale absent par defaut ; exige --border-flows ; incompatible avec
        // --border-only, --redraw, --assign et --frozen-zone, message explicite.
        assert!(with(&b).unwrap().origin_scale.is_none());
        assert_eq!(
            with(&[&b[..], &["--origin-scale", "f"]].concat())
                .unwrap()
                .origin_scale,
            Some(PathBuf::from("f"))
        );
        let e = with(&["--trips", "t", "--sector-edges", "s", "--origin-scale", "f"])
            .unwrap_err()
            .to_string();
        assert!(e.contains("--border-flows"), "{e}");
        let bo = [
            "--static-assign",
            "--bpr-alpha",
            "0.15",
            "--bpr-beta",
            "4",
            "--border-only",
        ];
        assert!(with(&[&b[..], &bo[..]].concat()).is_ok());
        for extra in [&bo[..], &["--redraw"][..], &["--assign"][..]] {
            let e = with(&[&b[..], &["--origin-scale", "f"], extra].concat())
                .unwrap_err()
                .to_string();
            assert!(
                e.contains("--origin-scale") && e.contains("cannot be used with"),
                "{extra:?} : {e}"
            );
        }
        assert!(with(&[
            "--trips",
            "t",
            "--frozen-zone",
            "1,2,3",
            "--frozen-from",
            "a",
            "--origin-scale",
            "f"
        ])
        .is_err());
        assert!(frozen::Zone::from_args(&[1.0, 2.0]).is_err());
        assert!(frozen::Zone::from_args(&[1.0, 2.0, 0.0]).is_err());
    }

    /// K1 : tout run hors tests qui passe la fixture de test (ou une copie derivee) echoue ;
    /// seule l'option explicite --params-fixture-test l'admet, et le run est etiquete.
    #[test]
    fn fixture_de_parametres_refusee_hors_option_de_test() {
        let fixture = Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("..")
            .join("core")
            .join("tests")
            .join("data")
            .join("params_v1.json");
        let e = read_params_text(&fixture, false).unwrap_err().to_string();
        assert!(e.contains("fixture de test") && e.contains("--params-fixture-test"));
        let (t, fx) = read_params_text(&fixture, true).unwrap();
        assert!(fx && Params::from_json_str(&t).is_ok());
        // Copie renommee, puis copie derivee (valeur changee, marqueur conserve) : refusees.
        let dir = std::env::temp_dir().join(format!("pt_k1_{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let txt = std::fs::read_to_string(&fixture).unwrap();
        let copie = dir.join("params.json");
        std::fs::write(&copie, &txt).unwrap();
        assert!(read_params_text(&copie, false).is_err());
        let derivee = dir.join("params_stuck10.json");
        std::fs::write(&derivee, txt.replacen("300.0", "10.0", 1)).unwrap();
        assert!(read_params_text(&derivee, false).is_err());
        // Export sans marqueur ni nom de fixture : admis, non etiquete.
        let export = dir.join("export.json");
        std::fs::write(&export, txt.replacen("\"_avertissement\"", "\"_note\"", 1)).unwrap();
        let (_, fx) = read_params_text(&export, false).unwrap();
        assert!(!fx);
        std::fs::remove_dir_all(&dir).unwrap();
        // L'option est explicite (desactivee par defaut).
        let a = Args::parse_from([
            "cli",
            "--network",
            "n",
            "--nodes",
            "m",
            "--params",
            "p",
            "--out",
            "o",
        ]);
        assert!(!a.params_fixture_test);
    }

    /// P2-v3-moteur-audit (test de verite) : l'audit `--signals-audit` porte les plans du run.
    /// Grille 3 x 2 : deux carrefours a feux (noeuds 1 et 4, trois branches chacun). Plan
    /// externe sur le noeud 1 seulement : ses lignes portent le cycle et les verts du plan
    /// externe, celles du noeud 4 restent celles du plan reconstruit ; sans plan externe,
    /// l'audit est celui des plans reconstruits (ancien comportement).
    #[test]
    fn audit_des_feux_avec_les_plans_du_run() {
        use twin_core::signals::PlanSource;
        let p =
            Params::from_json_str(include_str!("../../core/tests/data/params_v1.json")).unwrap();
        let net = Network::grid(3, 2, 150.0, 1, 50.0, "secondary", true).unwrap();
        let feux: Vec<usize> = (0..net.node_ids.len())
            .filter(|&n| net.signalized[n])
            .collect();
        assert_eq!(feux, vec![1, 4]);
        let recon = SignalTable::reconstruct(&net, &p).unwrap();
        let csv_recon = signals_audit_csv(&net, &recon);
        // Sans plan externe : identique a l'audit des seuls plans reconstruits.
        assert_eq!(
            signals_audit_csv(&net, &run_signals(&net, &p, None).unwrap()),
            csv_recon
        );
        // Plan externe sur le noeud 1 : memes phases (aretes), verts et cycle differents.
        let base = recon.plans.iter().find(|x| x.node == 1).unwrap();
        let phase_edges: Vec<Vec<usize>> = base.phases.iter().map(|ph| ph.edges.clone()).collect();
        let greens: Vec<f64> = (0..phase_edges.len())
            .map(|k| 17.0 + 4.0 * k as f64)
            .collect();
        let ext = Plan::from_greens(
            1,
            phase_edges,
            &greens,
            7.0,
            &p.signals,
            PlanSource::ReferenceA,
        )
        .unwrap();
        assert!(
            (ext.cycle_s - base.cycle_s).abs() > 1.0,
            "cycles a distinguer"
        );
        let (ext_cycle, ext_eff): (f64, Vec<f64>) = (
            ext.cycle_s,
            (0..greens.len()).map(|k| ext.effective_green(k)).collect(),
        );
        let run = run_signals(&net, &p, Some(vec![ext])).unwrap();
        let csv_run = signals_audit_csv(&net, &run);
        let rows = |s: &str| -> Vec<Vec<String>> {
            s.lines()
                .skip(1)
                .map(|l| l.split(',').map(str::to_string).collect())
                .collect()
        };
        let (r0, r1) = (rows(&csv_recon), rows(&csv_run));
        assert_eq!(csv_run.lines().next(), csv_recon.lines().next());
        assert_eq!(r0.len(), r1.len());
        assert_eq!(r1.len(), net.in_edges[1].len() + net.in_edges[4].len());
        let f = |x: f64| format!("{x:.6}");
        let (mut n1, mut n4) = (0, 0);
        for (a, b) in r0.iter().zip(&r1) {
            assert_eq!(a[..10], b[..10], "identite de la branche");
            match b[0].as_str() {
                "1" => {
                    n1 += 1;
                    let k: usize = b[11].parse().unwrap();
                    assert_eq!(b[10], f(ext_cycle));
                    assert_eq!(b[12], f(greens[k]));
                    assert_eq!(b[13], f(ext_eff[k]));
                    assert_eq!(b[14], f(ext_eff[k] / ext_cycle));
                    assert_ne!(a[10], b[10]);
                }
                "4" => {
                    n4 += 1;
                    assert_eq!(a, b);
                }
                n => panic!("noeud inattendu {n}"),
            }
        }
        assert_eq!((n1, n4), (3, 3));
    }
}
