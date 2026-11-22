//! Parametres du moteur, lus en JSON (export de `data/params.toml`, DEC-log 2026-11-18 :
//! pas de crate `toml`). Aucune constante physique n'est codee en dur dans le moteur.

use crate::error::{invalid, Result};
use serde::Deserialize;
use std::collections::BTreeMap;
use std::path::Path;

/// Jeu complet de parametres. Les sections inconnues du fichier sont ignorees.
#[derive(Debug, Clone, Deserialize)]
pub struct Params {
    pub vehicle: Vehicle,
    pub supply: Supply,
    pub signals: Signals,
    pub engine: EngineParams,
    /// Section `[adaptation]` (routage adaptatif) ; absente = routage fige seulement.
    #[serde(default)]
    pub adaptation: Option<Adaptation>,
}

/// Section `[adaptation]` : reaffectation iterative (ROADMAP 4a, brief : `reassign_frac`,
/// arret quand les flux par arete varient de moins de `flow_convergence`). Parametres de methode.
#[derive(Debug, Clone, Deserialize)]
pub struct Adaptation {
    /// Fraction des conducteurs guides qui recalcule son itineraire a chaque iteration.
    pub reassign_frac: f64,
    /// Arret quand sum |flux_k - flux_k-1| / sum flux_k-1 (arete, heure) < cette valeur.
    pub flow_convergence: f64,
    /// Nombre maximal d'iterations de reaffectation (au-dela : non converge, rapporte).
    pub max_iterations: u32,
    /// Pas des temps de parcours par arete servant au routage (s).
    pub tt_bin_s: f64,
}

/// Section `[vehicle]`.
#[derive(Debug, Clone, Deserialize)]
pub struct Vehicle {
    /// Espacement en file a l'arret (m) : stockage = longueur x voies / cette valeur.
    pub jam_spacing_m: f64,
    /// Longueur effective vue par une boucle (vehicule + boucle, m) : conversion densite ->
    /// occupation de boucle virtuelle, occupation = densite par voie x cette valeur.
    pub occupancy_eff_length_m: f64,
}

/// Section `[supply]`.
#[derive(Debug, Clone, Deserialize)]
pub struct Supply {
    /// Debit de saturation (vehicules / heure de vert / voie).
    pub saturation_flow_vphgpl: f64,
    pub critical_occupancy_min: f64,
    pub critical_occupancy_max: f64,
}

/// Section `[signals]`.
#[derive(Debug, Clone, Deserialize)]
pub struct Signals {
    pub cycle_min_s: f64,
    pub cycle_max_s: f64,
    pub cycle_max_tram_s: f64,
    pub yellow_s: f64,
    pub min_green_s: f64,
    /// Rouge integral (intervert) par phase.
    pub all_red_s: f64,
    /// Temps perdu par phase (demarrage + degagement), Webster L = somme sur les phases.
    pub lost_time_per_phase_s: f64,
    /// Rapport de debit de conception y = q/s par classe OSM (cle `default` obligatoire),
    /// sert a reconstruire les plans Webster hors secteur (`reconstructed`).
    pub design_flow_ratio: BTreeMap<String, f64>,
}

/// Section `[engine]` : parametres de methode (non physiques).
#[derive(Debug, Clone, Deserialize)]
pub struct EngineParams {
    /// Pas de temps (s).
    pub dt_s: f64,
    /// Regle du vehicule coince : apres ce temps bloque en tete de file, il avance.
    pub stuck_time_s: f64,
    /// H1 (test, desactive par defaut) : stockage minimal par arete (vehicules), applique apres
    /// floor(longueur x voies / espacement). Absent = 1 (comportement de reference). Valeur de
    /// test fixee par la decision PM H1 (3), non sourcee : docs/params_proposal.toml.
    #[serde(default)]
    pub min_storage_veh: Option<u32>,
    /// N1 (DECISION PM, DEC-log N1-N8) : interblocage circulaire. Quand la tete d'une arete
    /// appartient a un anneau ferme d'aretes pleines dont toutes les tetes sont bloquees depuis
    /// au moins cette duree, l'anneau tourne d'un vehicule par arete sans attendre
    /// `stuck_time_s`. Absent = [`CYCLE_STUCK_TIME_S_DEFAUT`] (plafonne a
    /// `stuck_time_s`) ; proposition dans
    /// docs/params_proposal.toml [engine.cycle_stuck_time_s]. Doit etre <= `stuck_time_s`.
    #[serde(default)]
    pub cycle_stuck_time_s: Option<f64>,
}

/// N1 : valeur par defaut de `engine.cycle_stuck_time_s` (s). DECISION PM N1 (« rotation au bout
/// de ~30 s »), parametre de methode sans source publiee.
pub const CYCLE_STUCK_TIME_S_DEFAUT: f64 = 30.0;

impl EngineParams {
    /// Duree de blocage de toutes les tetes d'un anneau plein avant rotation (N1). Le defaut est
    /// ramene a `stuck_time_s` s'il le depasse (au-dela, la regle du coince agit la premiere).
    pub fn cycle_stuck_time_s(&self) -> f64 {
        self.cycle_stuck_time_s
            .unwrap_or(CYCLE_STUCK_TIME_S_DEFAUT.min(self.stuck_time_s))
    }
}

/// K1 (decision PM) : fixture de test V1.5, embarquee pour etre reconnue quel que soit son nom
/// ou son dossier. Ses valeurs [supply] / [signals] ne sont pas validees par PM : un run hors
/// tests ne doit pas l'utiliser (refus du CLI sauf option de test explicite).
pub const FIXTURE_JSON: &str = include_str!("../tests/data/params_v1.json");
/// Nom de fichier de la fixture.
pub const FIXTURE_FILE_NAME: &str = "params_v1.json";
/// Debut du champ `_avertissement` de la fixture, repris par ses copies modifiees
/// (ex. `results/diag/V1_diag_blocage/params_stuck10.json`).
pub const FIXTURE_MARKER: &str = "Fixture de test";

/// K1 : motif pour lequel un fichier de parametres est la fixture de test (ou une copie
/// derivee), None sinon. Trois criteres, dans l'ordre : contenu identique (fins de ligne
/// normalisees), nom `params_v1.json`, champ `_avertissement` commencant par `FIXTURE_MARKER`.
pub fn fixture_reason(file_name: &str, text: &str) -> Option<&'static str> {
    let norm = |s: &str| s.replace("\r\n", "\n").trim_end().to_owned();
    if norm(text) == norm(FIXTURE_JSON) {
        return Some("contenu identique a la fixture de test params_v1.json");
    }
    if file_name == FIXTURE_FILE_NAME {
        return Some("nom de fichier de la fixture de test (params_v1.json)");
    }
    let marked = serde_json::from_str::<serde_json::Value>(text)
        .ok()
        .and_then(|v| {
            v.get("_avertissement")
                .and_then(|a| a.as_str())
                .map(|a| a.starts_with(FIXTURE_MARKER))
        })
        .unwrap_or(false);
    if marked {
        return Some("champ _avertissement de la fixture de test (copie derivee)");
    }
    None
}

impl Params {
    /// Lit et valide un fichier JSON.
    pub fn from_json_file(path: &Path) -> Result<Self> {
        let text = std::fs::read_to_string(path)?;
        Self::from_json_str(&text)
    }

    /// Lit et valide une chaine JSON.
    pub fn from_json_str(text: &str) -> Result<Self> {
        let p: Params = serde_json::from_str(text)?;
        p.validate()?;
        Ok(p)
    }

    fn validate(&self) -> Result<()> {
        let pos = [
            ("vehicle.jam_spacing_m", self.vehicle.jam_spacing_m),
            (
                "vehicle.occupancy_eff_length_m",
                self.vehicle.occupancy_eff_length_m,
            ),
            (
                "supply.saturation_flow_vphgpl",
                self.supply.saturation_flow_vphgpl,
            ),
            ("signals.cycle_min_s", self.signals.cycle_min_s),
            (
                "signals.lost_time_per_phase_s",
                self.signals.lost_time_per_phase_s,
            ),
            ("engine.dt_s", self.engine.dt_s),
            ("engine.stuck_time_s", self.engine.stuck_time_s),
        ];
        for (name, v) in pos {
            if !(v.is_finite() && v > 0.0) {
                return invalid(format!("{name} doit etre > 0 (lu {v})"));
            }
        }
        let s = &self.signals;
        if s.cycle_min_s > s.cycle_max_s || s.cycle_max_s > s.cycle_max_tram_s {
            return invalid("bornes de cycle incoherentes");
        }
        if s.yellow_s < 0.0 || s.all_red_s < 0.0 || s.min_green_s < 0.0 {
            return invalid("jaune, rouge integral et vert minimal doivent etre >= 0");
        }
        if let Some(ct) = self.engine.cycle_stuck_time_s {
            if !(ct.is_finite() && ct > 0.0 && ct <= self.engine.stuck_time_s) {
                return invalid(format!(
                    "engine.cycle_stuck_time_s dans ]0, stuck_time_s] (lu {ct})"
                ));
            }
        }
        if self.engine.min_storage_veh == Some(0) {
            return invalid("engine.min_storage_veh doit etre >= 1");
        }
        if let Some(a) = &self.adaptation {
            if !(a.reassign_frac > 0.0 && a.reassign_frac <= 1.0) {
                return invalid("adaptation.reassign_frac dans ]0, 1]");
            }
            if !(a.flow_convergence > 0.0 && a.flow_convergence.is_finite()) {
                return invalid("adaptation.flow_convergence doit etre > 0");
            }
            if !(a.tt_bin_s.is_finite() && a.tt_bin_s >= 60.0) {
                return invalid("adaptation.tt_bin_s doit etre >= 60 s");
            }
        }
        if !s.design_flow_ratio.contains_key("default") {
            return invalid("signals.design_flow_ratio doit contenir la cle `default`");
        }
        if s.design_flow_ratio
            .values()
            .any(|y| !(*y > 0.0 && *y < 1.0))
        {
            return invalid("signals.design_flow_ratio : valeurs dans ]0, 1[");
        }
        Ok(())
    }

    /// Debit de saturation par voie, en vehicules par seconde.
    pub fn sat_flow_vps_per_lane(&self) -> f64 {
        self.supply.saturation_flow_vphgpl / 3600.0
    }

    /// Rapport y de conception pour une classe OSM (`_link` ramene a la classe mere).
    pub fn design_y(&self, highway: &str) -> f64 {
        let base = highway.trim_end_matches("_link");
        let m = &self.signals.design_flow_ratio;
        m.get(base)
            .or_else(|| m.get("default"))
            .copied()
            .unwrap_or(0.0)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn fixture_reconnue_par_contenu_nom_et_marqueur() {
        // Contenu identique, sous un autre nom et avec des fins de ligne Windows.
        let crlf = FIXTURE_JSON.replace("\r\n", "\n").replace('\n', "\r\n");
        assert!(fixture_reason("params.json", &crlf)
            .unwrap()
            .starts_with("contenu identique"));
        // Nom de la fixture, contenu modifie.
        assert!(fixture_reason("params_v1.json", "{}")
            .unwrap()
            .starts_with("nom de fichier"));
        // Copie derivee (ex. params_stuck10.json) : marqueur conserve, valeur changee.
        let derivee = FIXTURE_JSON.replacen("\"stuck_time_s\": 300.0", "\"stuck_time_s\": 10.0", 1);
        assert_ne!(derivee, FIXTURE_JSON);
        assert!(fixture_reason("params_stuck10.json", &derivee)
            .unwrap()
            .starts_with("champ _avertissement"));
        // Fichier exporte de data/params.toml (sans marqueur) : pas une fixture.
        let exporte = FIXTURE_JSON.replacen("\"_avertissement\"", "\"_note\"", 1);
        assert_eq!(fixture_reason("params.json", &exporte), None);
        assert!(Params::from_json_str(&exporte).is_ok());
    }
}
