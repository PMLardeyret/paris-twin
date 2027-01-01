//! Moteur de simulation paris-twin (V1.5) : files d'attente par arete, feux a temps fixe,
//! plus court chemin en temps, sorties Parquet par (arete, heure, graine).

pub mod assign;
pub mod border;
pub mod criteria;
pub mod demand;
pub mod error;
pub mod exit_caps;
pub mod ga;
pub mod ga_sector;
pub mod ga_truth;
pub mod io;
pub mod loops;
pub mod network;
pub mod origin_scale;
pub mod output;
pub mod params;
pub mod provenance;
pub mod routing;
pub mod signals;
pub mod sim;
pub mod static_eq;

pub use error::{EngineError, Result};

/// Version du moteur.
pub fn version() -> &'static str {
    env!("CARGO_PKG_VERSION")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn version_non_vide() {
        assert_eq!(version(), "0.1.0");
    }
}
