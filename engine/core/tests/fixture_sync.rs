//! PORTE1-R1 : la fixture de test `tests/data/params_v1.json` doit porter les memes valeurs que
//! `data/params.toml` (verrouille, versionne : comparaison directe, tourne aussi en CI) et que son
//! export `data/processed/params.json` (ignore par git : comparaison sautee, message, s'il est
//! absent) sur toutes les cles lues par le moteur.

use serde_json::Value;
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use twin_core::params::Params;

fn racine() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("..").join("..")
}

/// Lecteur TOML minimal, sans dependance : `[section.sous]` puis `cle = nombre` (commentaire `#`
/// en fin de ligne retire). Les valeurs non numeriques (chaines, tableaux) sont ignorees : aucune
/// cle de CLES_MOTEUR n'en porte. Chemins au format pointeur JSON (`/signals/yellow_s`).
fn toml_nombres(texte: &str) -> BTreeMap<String, f64> {
    let mut section = String::new();
    let mut out = BTreeMap::new();
    for ligne in texte.lines() {
        let l = ligne.split('#').next().unwrap_or("").trim();
        if l.starts_with('[') && l.ends_with(']') && !l.starts_with("[[") {
            section = l
                .trim_matches(|c| c == '[' || c == ']')
                .trim()
                .replace('.', "/");
        } else if let Some((k, v)) = l.split_once('=') {
            if let Ok(x) = v.trim().parse::<f64>() {
                out.insert(format!("/{section}/{}", k.trim()), x);
            }
        }
    }
    out
}

#[test]
fn fixture_alignee_sur_params_toml() {
    let chemin = racine().join("data").join("params.toml");
    let texte = std::fs::read_to_string(&chemin)
        .unwrap_or_else(|e| panic!("{} illisible : {e}", chemin.display()));
    let toml = toml_nombres(&texte);
    let fixture: Value = serde_json::from_str(include_str!("data/params_v1.json")).unwrap();
    let mut ecarts: Vec<String> = Vec::new();
    let compare = |ecarts: &mut Vec<String>, c: &str, f: Option<f64>| {
        let t = toml.get(c).copied();
        if f != t {
            ecarts.push(format!("{c} : fixture = {f:?}, data/params.toml = {t:?}"));
        }
    };
    for c in CLES_MOTEUR {
        match fixture.pointer(c) {
            Some(Value::Object(m)) => {
                // Table (design_flow_ratio) : memes cles des deux cotes, memes valeurs.
                let prefixe = format!("{c}/");
                let n_toml = toml.keys().filter(|k| k.starts_with(&prefixe)).count();
                let n_fix = m.keys().filter(|k| !k.starts_with('_')).count();
                if n_toml != n_fix {
                    ecarts.push(format!(
                        "{c} : {n_fix} cles (fixture) contre {n_toml} (toml)"
                    ));
                }
                for (k, v) in m.iter().filter(|(k, _)| !k.starts_with('_')) {
                    compare(&mut ecarts, &format!("{prefixe}{k}"), v.as_f64());
                }
            }
            v => compare(&mut ecarts, c, v.and_then(Value::as_f64)),
        }
    }
    assert!(
        ecarts.is_empty(),
        "fixture params_v1.json divergente de data/params.toml :\n{}",
        ecarts.join("\n")
    );
    // Valeur au coeur de PORTE1-R1, verifiee explicitement.
    assert_eq!(toml.get("/signals/lost_time_per_phase_s"), Some(&5.0));
}

#[test]
fn lecteur_toml_minimal() {
    let t = "a = 1\n[s]\nx = 2.5 # commentaire\nn = \"#3\"\nl = [1, 2]\n[s.t]\ny = 4\n";
    let m = toml_nombres(t);
    assert_eq!(m.len(), 3);
    assert_eq!(m.get("//a"), Some(&1.0));
    assert_eq!(m.get("/s/x"), Some(&2.5));
    assert_eq!(m.get("/s/t/y"), Some(&4.0));
}

/// Cles lues par le moteur (`Params` et ses sous-structures). Les cles optionnelles
/// (`engine.min_storage_veh`, `engine.cycle_stuck_time_s`) sont comparees aussi : absentes des
/// deux cotes = egales.
const CLES_MOTEUR: &[&str] = &[
    "/vehicle/jam_spacing_m",
    "/vehicle/occupancy_eff_length_m",
    "/supply/saturation_flow_vphgpl",
    "/supply/critical_occupancy_min",
    "/supply/critical_occupancy_max",
    "/signals/cycle_min_s",
    "/signals/cycle_max_s",
    "/signals/cycle_max_tram_s",
    "/signals/yellow_s",
    "/signals/min_green_s",
    "/signals/all_red_s",
    "/signals/lost_time_per_phase_s",
    "/signals/design_flow_ratio",
    "/engine/dt_s",
    "/engine/stuck_time_s",
    "/engine/min_storage_veh",
    "/engine/cycle_stuck_time_s",
    "/adaptation/reassign_frac",
    "/adaptation/flow_convergence",
    "/adaptation/max_iterations",
    "/adaptation/tt_bin_s",
];

/// Egalite numerique (1.0 == 1) ou structurelle pour les objets.
fn egal(a: Option<&Value>, b: Option<&Value>) -> bool {
    match (a, b) {
        (None, None) => true,
        (Some(Value::Number(x)), Some(Value::Number(y))) => x.as_f64() == y.as_f64(),
        (Some(Value::Object(x)), Some(Value::Object(y))) => {
            x.len() == y.len() && x.iter().all(|(k, v)| egal(Some(v), y.get(k)))
        }
        (Some(x), Some(y)) => x == y,
        _ => false,
    }
}

#[test]
fn fixture_alignee_sur_params_exportes() {
    let export = racine().join("data").join("processed").join("params.json");
    let Ok(texte) = std::fs::read_to_string(&export) else {
        eprintln!(
            "IGNORE : {} absent (CI ?), comparaison fixture / export non faite",
            export.display()
        );
        return;
    };
    let fixture_txt = include_str!("data/params_v1.json");
    let fixture: Value = serde_json::from_str(fixture_txt).unwrap();
    let exporte: Value = serde_json::from_str(&texte).unwrap();

    let ecarts: Vec<String> = CLES_MOTEUR
        .iter()
        .filter(|c| !egal(fixture.pointer(c), exporte.pointer(c)))
        .map(|c| {
            format!(
                "{c} : fixture = {:?}, data/processed/params.json = {:?}",
                fixture.pointer(c),
                exporte.pointer(c)
            )
        })
        .collect();
    assert!(
        ecarts.is_empty(),
        "fixture params_v1.json divergente de data/processed/params.json :\n{}",
        ecarts.join("\n")
    );

    // Filet : toute cle ajoutee a `Params` sans etre listee ci-dessus se verrait ici.
    let pf = Params::from_json_str(fixture_txt).unwrap();
    let pe = Params::from_json_str(&texte).unwrap();
    assert_eq!(
        format!("{pf:?}"),
        format!("{pe:?}"),
        "Params lus differents (cle moteur absente de CLES_MOTEUR ?)"
    );
}
