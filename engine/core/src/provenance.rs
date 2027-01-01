//! Provenance d'un run du CLI (`provenance_demande.json`, a cote du Parquet de sortie).
//!
//! Ecrit au lancement (`statut = "en_cours"`, `out_sha256 = null`), puis reecrit apres
//! l'ecriture du Parquet (`statut = "termine"`, `out_sha256` = SHA-256 du Parquet). Un fichier
//! par dossier de sortie : `out_sha256` lie la provenance au Parquet (un run plus recent dans le
//! meme dossier se detecte par un hash different). Lu par `pipeline/calib_report.py`.

use serde::Serialize;

/// Version du schema (cles ci-dessous).
pub const SCHEMA: &str = "provenance_run_v2";

/// Un fichier d'entree : nom (sans dossier) et SHA-256 (64 hex minuscules).
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct InputFile {
    pub name: String,
    pub sha256: String,
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct RunProvenance {
    pub schema: &'static str,
    pub engine_version: &'static str,
    /// "en_cours" au lancement, "termine" apres l'ecriture du Parquet.
    pub statut: &'static str,
    /// Nom du Parquet de sortie et son SHA-256 (None tant que le run n'est pas termine).
    pub out: String,
    pub out_sha256: Option<String>,
    /// "trips" (liste figee), "trips_redraw" (B3), "od", "synthetic".
    pub demand_kind: &'static str,
    /// Compatibilite avec calib_report v1 : nom et SHA-256 de `--trips` (None sinon).
    pub trips: Option<String>,
    pub trips_sha256: Option<String>,
    pub od: Option<InputFile>,
    pub zones: Option<InputFile>,
    pub synthetic_trips: Option<usize>,
    /// JSON de parametres reellement lu (`--params`).
    pub params: InputFile,
    /// K1 : `--params` est la fixture de test `params_v1.json` (ou une copie derivee), admise
    /// seulement avec `--params-fixture-test` ; le run porte l'etiquette `params_etiquette`.
    pub params_fixture: bool,
    /// K1 : "parametres de fixture" si `params_fixture`, None sinon.
    pub params_etiquette: Option<&'static str>,
    pub network: InputFile,
    pub nodes: InputFile,
    pub intersections: Option<InputFile>,
    pub sector_edges: Option<InputFile>,
    /// S2 : flux de bordure observes (`--border-flows`) et regle de bordure (None hors S2).
    pub border_flows: Option<InputFile>,
    pub border_rule: Option<&'static str>,
    /// S2 : borne k de sensibilite (`--border-k`), None pour la regle principale.
    pub border_k: Option<f64>,
    /// PROGRAMME 2.1 : plans de feux externes (`--signal-plans`) et leur etiquette
    /// (« reference_synthetique_A »), None sans fichier (plans `reconstructed` seuls).
    pub signal_plans: Option<InputFile>,
    pub signal_plans_label: Option<String>,
    /// Nombre de plans par etiquette sur le reseau simule (sous-reseau en mode secteur), rempli
    /// a la preparation.
    pub signal_plan_labels: Vec<(String, usize)>,
    pub assign: bool,
    /// Valeurs effectives de la reaffectation (None sans `--assign`).
    pub p_guided: Option<f64>,
    pub max_iterations: Option<u32>,
    pub reassign_frac: Option<f64>,
    pub flow_convergence: Option<f64>,
    pub tt_bin_s: Option<f64>,
    pub no_block_box: bool,
    /// H1 : stockage minimal effectif (`--min-storage`, qui remplace le fichier de parametres ; None = reference, 1).
    pub min_storage_veh: Option<u32>,
    /// N1 : duree de blocage de toutes les tetes d'un anneau plein avant rotation (valeur
    /// effective : fichier de parametres ou defaut DECISION PM N1, 30 s).
    pub cycle_stuck_time_s: f64,
    /// H8 : regle des demi-tours ("osm" par defaut du CLI depuis la decision PM J1, "interdits"
    /// avec `--uturns-interdits` = borne, "permis_tous" avec `--uturns-legacy` = reference
    /// anterieure a H8).
    pub uturn_mode: &'static str,
    /// Liste des demi-tours permis par OSM (table du mode "osm"), None sinon.
    pub uturns: Option<InputFile>,
    /// H8 v4 : edge_id des aretes isolees par la regle des demi-tours (hors de la composante
    /// principale du graphe des enchainements permis, alors qu'elles sont dans celle du graphe
    /// sans interdiction), recomptees par le moteur ; vide si aucune.
    pub uturns_isolated_edges: Vec<i32>,
    /// Trajets non routables par graine (simulation finale), dans l'ordre de `seeds` ; ils ne
    /// sont pas injectes. None tant que le run n'est pas termine.
    pub non_routables: Option<Vec<u64>>,
    pub redraw: bool,
    pub demand_seed: Option<u64>,
    pub seeds: Vec<u64>,
    pub start_h: u32,
    pub hours: u32,
    pub drain_h: f64,
    /// Information seulement : les sorties ne dependent pas du nombre de fils.
    pub rayon_threads: usize,
    /// S5 (ADR-010 p.22c) : affectation statique a l'equilibre des itineraires de Paris entier
    /// (`--static-assign`) ; None = plus court chemin a vide (routage V1).
    pub static_assign: Option<StaticAssignProv>,
    /// E6 (protocole v3 § 9) : `incidence.parquet` ecrit par `--border-only` (nom et SHA-256),
    /// et origine de la classe (« colonne classe de --trips » ou « sans_classe »). Absent du
    /// JSON sans `--border-only` (schema des runs anterieurs inchange).
    #[serde(skip_serializing_if = "Option::is_none")]
    pub incidence: Option<IncidenceProv>,
    /// E1 (protocole v3 § 9) : `--sim-overrides` (nom, SHA-256, nombre d'aretes surchargees,
    /// portee). Absent du JSON sans l'option.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub sim_overrides: Option<SimOverridesProv>,
    /// E3 (protocole v3 § 9) : `--virtual-loops` (fichier, series, modele de file, sorties avec
    /// SHA-256). Absent du JSON sans l'option.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub virtual_loops: Option<VirtualLoopsProv>,
    /// E2 (protocole v3 § 4 et § 9) : `--exit-caps` (fichier et SHA-256, aretes plafonnees,
    /// regle lambda, bilans par graine). Absent du JSON sans l'option.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub exit_caps: Option<ExitCapsProv>,
    /// E5 (protocole v3 § 5.2 et § 9.1) : `--origin-scale` (fichier et SHA-256, heures, regle,
    /// classe lue, bilans par graine). Absent du JSON sans l'option.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub origin_scale: Option<OriginScaleProv>,
}

/// E5 : fichier des facteurs d'origine, regle appliquee et bilans ecrits.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct OriginScaleProv {
    pub file: InputFile,
    /// Lignes (heures) du fichier.
    pub heures: usize,
    pub regle: &'static str,
    /// Origine de la classe des strates (colonne `classe` de --trips, ou « sans_classe »).
    pub classe: &'static str,
    /// Bilans `origines_s<graine>.csv` (nom des fichiers, dossier de sortie).
    pub bilans: Vec<String>,
}

/// E2 : fichier des plafonds de sortie, regle appliquee et bilans ecrits.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct ExitCapsProv {
    pub file: InputFile,
    /// Aretes de sortie plafonnees (au moins une heure).
    pub aretes: usize,
    /// Lignes (arete, heure) du fichier.
    pub lignes: usize,
    pub regle: &'static str,
    /// Bilans `plafonds_sortie_s<graine>.csv` (nom des fichiers, dossier de sortie).
    pub bilans: Vec<String>,
}

/// E3 : fichier des boucles virtuelles, modele de file et sorties.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct VirtualLoopsProv {
    pub file: InputFile,
    pub series: usize,
    pub modele: &'static str,
    /// `virtual_loops.parquet` puis `virtual_loops_edges.parquet` (None tant que non ecrites).
    pub sorties: Option<Vec<InputFile>>,
}

/// E1 : fichier de surcharges et portee.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct SimOverridesProv {
    pub file: InputFile,
    pub aretes: usize,
    pub portee: &'static str,
}

/// E6 : fichier d'incidence et lecture de la classe.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct IncidenceProv {
    pub file: InputFile,
    pub classe: &'static str,
    pub classes: Vec<String>,
    pub lignes: usize,
}

/// S5 : reglage effectif de l'affectation statique et origine des valeurs BPR.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct StaticAssignProv {
    pub cfg: crate::static_eq::StaticConfig,
    /// Origine de alpha et beta (ex. « proposes, docs/params_proposal.toml [s5_affectation],
    /// non signes »).
    pub bpr_source: String,
}

impl RunProvenance {
    pub fn to_json(&self) -> crate::Result<String> {
        Ok(serde_json::to_string_pretty(self)? + "\n")
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cles_de_provenance_stables() {
        let f = |n: &str| InputFile {
            name: n.into(),
            sha256: "0".repeat(64),
        };
        let p = RunProvenance {
            schema: SCHEMA,
            engine_version: crate::version(),
            statut: "termine",
            out: "edges_hourly.parquet".into(),
            out_sha256: Some("a".repeat(64)),
            demand_kind: "trips",
            trips: Some("d.parquet".into()),
            trips_sha256: Some("b".repeat(64)),
            od: None,
            zones: None,
            synthetic_trips: None,
            params: f("params.json"),
            params_fixture: true,
            params_etiquette: Some("parametres de fixture"),
            network: f("n.parquet"),
            nodes: f("m.parquet"),
            intersections: None,
            sector_edges: None,
            border_flows: Some(f("bordure.parquet")),
            border_rule: Some("regle"),
            border_k: None,
            signal_plans: Some(f("feux.parquet")),
            signal_plans_label: Some("reference_synthetique_A".into()),
            signal_plan_labels: vec![("reference_synthetique_A".into(), 93)],
            assign: true,
            p_guided: Some(0.5),
            max_iterations: Some(5),
            reassign_frac: Some(0.1),
            flow_convergence: Some(0.02),
            tt_bin_s: Some(900.0),
            no_block_box: true,
            min_storage_veh: Some(3),
            cycle_stuck_time_s: 30.0,
            uturn_mode: "osm",
            uturns: Some(f("uturns_osm.parquet")),
            uturns_isolated_edges: vec![9583, 9584],
            non_routables: Some(vec![0, 2, 1]),
            redraw: false,
            demand_seed: None,
            seeds: vec![1, 2, 3],
            start_h: 7,
            hours: 2,
            drain_h: 1.0,
            rayon_threads: 1,
            static_assign: None,
            incidence: None,
            sim_overrides: None,
            virtual_loops: None,
            exit_caps: None,
            origin_scale: None,
        };
        let v: serde_json::Value = serde_json::from_str(&p.to_json().unwrap()).unwrap();
        let keys: Vec<&str> = v.as_object().unwrap().keys().map(String::as_str).collect();
        for k in [
            "schema",
            "statut",
            "out",
            "out_sha256",
            "demand_kind",
            "trips",
            "trips_sha256",
            "params",
            "params_fixture",
            "params_etiquette",
            "assign",
            "p_guided",
            "max_iterations",
            "no_block_box",
            "min_storage_veh",
            "cycle_stuck_time_s",
            "uturn_mode",
            "uturns",
            "uturns_isolated_edges",
            "non_routables",
            "redraw",
            "demand_seed",
            "seeds",
            "start_h",
            "hours",
            "drain_h",
            "border_flows",
            "border_rule",
            "border_k",
            "signal_plans",
            "signal_plans_label",
            "signal_plan_labels",
        ] {
            assert!(keys.contains(&k), "cle {k} absente");
        }
        assert_eq!(v["params"]["sha256"].as_str().unwrap().len(), 64);
        assert!(v["demand_seed"].is_null());
        assert_eq!(v["p_guided"], 0.5);
        assert_eq!(v["uturn_mode"], "osm");
        assert_eq!(v["params_fixture"], true);
        assert_eq!(v["params_etiquette"], "parametres de fixture");
        assert_eq!(v["non_routables"][1], 2);
        assert_eq!(v["uturns_isolated_edges"][1], 9584);
        // Options v3 absentes : cles absentes du JSON (schema des runs anterieurs inchange).
        for k in ["incidence", "sim_overrides", "virtual_loops", "exit_caps"] {
            assert!(!keys.contains(&k), "cle {k} presente sans l'option");
        }
    }
}
