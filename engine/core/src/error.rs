//! Erreurs du moteur.

use thiserror::Error;

/// Erreur du moteur.
#[derive(Debug, Error)]
pub enum EngineError {
    #[error("E/S : {0}")]
    Io(#[from] std::io::Error),
    #[error("Parquet : {0}")]
    Parquet(#[from] parquet::errors::ParquetError),
    #[error("Arrow : {0}")]
    Arrow(#[from] arrow::error::ArrowError),
    #[error("JSON : {0}")]
    Json(#[from] serde_json::Error),
    #[error("donnees invalides : {0}")]
    Invalid(String),
}

/// Resultat du moteur.
pub type Result<T> = std::result::Result<T, EngineError>;

/// Raccourci pour une erreur de donnees.
pub fn invalid<T>(msg: impl Into<String>) -> Result<T> {
    Err(EngineError::Invalid(msg.into()))
}
