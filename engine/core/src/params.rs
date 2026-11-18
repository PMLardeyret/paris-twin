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
