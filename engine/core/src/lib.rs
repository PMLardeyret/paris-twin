//! Moteur de simulation (squelette V1.0).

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
