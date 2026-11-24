//! P2 (garde-fou) : journal de progression `progress.jsonl`, dans le dossier du Parquet de
//! sortie. Une ligne JSON par evenement (debut, heure simulee terminee, iteration terminee,
//! fin ou erreur), ecrite puis synchronisee sur disque (`sync_data`) immediatement : apres une
//! coupure, le fichier contient tout ce qui a ete atteint. Un fichier sans ligne `fin` ni
//! `erreur` signale un run interrompu ; l'ecart d'heure murale entre deux lignes signale une
//! suspension (veille). Le journal n'est qu'observateur : il ne touche pas a la simulation.

use std::fs::File;
use std::io::Write;
use std::path::{Path, PathBuf};
use std::sync::Mutex;
use std::time::{Instant, SystemTime, UNIX_EPOCH};
use twin_core::assign::{AssignEvent, IterLog};
use twin_core::sim::HourTick;

/// Nom du journal de progression.
pub const PROGRESS_FILE: &str = "progress.jsonl";

/// Journal de progression (partage entre graines : ecritures serialisees par un verrou).
pub struct Progress {
    path: PathBuf,
    file: Mutex<Option<File>>,
    t0: Instant,
}

impl Progress {
    /// Cree (ou tronque) `progress.jsonl` dans `dir`. Un echec de creation n'arrete pas le run :
    /// il est signale sur la sortie d'erreur, et l'absence du journal se voit.
    pub fn create(dir: &Path) -> Self {
        let path = dir.join(PROGRESS_FILE);
        let file = match File::create(&path) {
            Ok(f) => Some(f),
            Err(e) => {
                eprintln!("ATTENTION : journal de progression {path:?} non cree : {e}");
                None
            }
        };
        Self {
            path,
            file: Mutex::new(file),
            t0: Instant::now(),
        }
    }

    pub fn path(&self) -> &Path {
        &self.path
    }

    /// Ecrit une ligne (champs JSON deja formes, sans accolades), suivie des heures murales,
    /// puis synchronise. Un echec d'ecriture est signale une fois et ferme le journal.
    fn line(&self, event: &str, fields: &str) {
        let Ok(mut guard) = self.file.lock() else {
            return;
        };
        let Some(f) = guard.as_mut() else {
            return;
        };
        let sep = if fields.is_empty() { "" } else { "," };
        let s = format!(
            "{{\"event\":\"{event}\"{sep}{fields},\"wall_utc\":\"{}\",\"wall_s\":{:.3}}}\n",
            utc_now(),
            self.t0.elapsed().as_secs_f64()
        );
        if let Err(e) = f.write_all(s.as_bytes()).and_then(|()| f.sync_data()) {
            eprintln!(
                "ATTENTION : ecriture du journal {:?} impossible : {e}",
                self.path
            );
            *guard = None;
        }
    }

    /// Ligne de debut : identifiant du processus et fenetre demandee.
    pub fn start(&self, description: &str) {
        self.line(
            "debut",
            &format!(
                "\"pid\":{},\"run\":{}",
                std::process::id(),
                json_str(description)
            ),
        );
    }

    /// Fin d'une heure simulee ; `iteration` absente hors reaffectation.
    pub fn hour(&self, iteration: Option<u32>, t: &HourTick) {
        self.line(
            "heure",
            &format!(
                "\"seed\":{},\"iteration\":{},\"heure_simulee\":{},\"t_s\":{},\"vidange\":{},\
                 \"injectes\":{},\"arrives\":{},\"en_cours\":{},\"coinces\":{}",
                t.seed,
                iteration.map_or("null".into(), |k| k.to_string()),
                t.hour,
                num(t.t_s),
                t.vidange,
                t.departed,
                t.arrived,
                t.departed.saturating_sub(t.arrived),
                t.stuck_total
            ),
        );
    }

    /// Iteration de reaffectation terminee.
    pub fn iteration(&self, seed: u64, l: &IterLog) {
        self.line(
            "iteration",
            &format!(
                "\"seed\":{seed},\"iteration\":{},\"variation_flux\":{},\"relative_gap\":{},\
                 \"en_cours\":{},\"coinces\":{},\"recalcules\":{},\"changes\":{},\
                 \"mur_sim_s\":{},\"mur_gap_s\":{},\"mur_routage_s\":{}",
                l.iteration,
                l.flow_change.map_or("null".into(), num),
                num(l.relative_gap),
                l.en_cours,
                l.stuck_total,
                l.reassigned,
                l.changed,
                num(l.sim_wall_s),
                num(l.gap_wall_s),
                num(l.route_wall_s)
            ),
        );
    }

    /// Observateur d'une graine pour la reaffectation.
    pub fn assign_observer(&self, seed: u64) -> impl FnMut(AssignEvent<'_>) + '_ {
        move |ev| match ev {
            AssignEvent::Hour { iteration, tick } => self.hour(Some(iteration), &tick),
            AssignEvent::Iteration(l) => self.iteration(seed, l),
        }
    }

    /// Ligne de fin (run termine, sorties ecrites ; SHA absent pour l'audit des feux seul).
    pub fn end(&self, out_sha256: Option<&str>) {
        self.line(
            "fin",
            &format!(
                "\"out_sha256\":{}",
                out_sha256.map_or("null".into(), json_str)
            ),
        );
    }

    /// Ligne d'erreur (run arrete par une erreur, pas par une coupure).
    pub fn error(&self, message: &str) {
        self.line("erreur", &format!("\"message\":{}", json_str(message)));
    }
}

/// Nombre JSON (non fini -> null).
fn num(x: f64) -> String {
    if x.is_finite() {
        format!("{x}")
    } else {
        "null".into()
    }
}

/// Chaine JSON echappee.
fn json_str(s: &str) -> String {
    let mut o = String::with_capacity(s.len() + 2);
    o.push('"');
    for c in s.chars() {
        match c {
            '"' => o.push_str("\\\""),
            '\\' => o.push_str("\\\\"),
            '\n' => o.push_str("\\n"),
            '\r' => o.push_str("\\r"),
            '\t' => o.push_str("\\t"),
            c if (c as u32) < 0x20 => o.push_str(&format!("\\u{:04x}", c as u32)),
            c => o.push(c),
        }
    }
    o.push('"');
    o
}

/// Heure murale UTC, ISO 8601 a la seconde (sans dependance).
fn utc_now() -> String {
    let secs = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |d| d.as_secs());
    utc_iso(secs)
}

/// Secondes Unix -> `AAAA-MM-JJTHH:MM:SSZ` (algorithme « civil from days » de H. Hinnant).
fn utc_iso(secs: u64) -> String {
    let days = (secs / 86_400) as i64;
    let sod = secs % 86_400;
    let z = days + 719_468;
    let era = z.div_euclid(146_097);
    let doe = z - era * 146_097;
    let yoe = (doe - doe / 1_460 + doe / 36_524 - doe / 146_096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    let y = yoe + era * 400 + i64::from(m <= 2);
    format!(
        "{y:04}-{m:02}-{d:02}T{:02}:{:02}:{:02}Z",
        sod / 3600,
        (sod % 3600) / 60,
        sod % 60
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn date_utc() {
        assert_eq!(utc_iso(0), "1970-01-01T00:00:00Z");
        assert_eq!(utc_iso(951_782_400), "2000-02-29T00:00:00Z");
        assert_eq!(utc_iso(1_795_437_296), "2026-11-23T12:34:56Z");
    }

    #[test]
    fn echappement() {
        assert_eq!(json_str("a\"b\\c\nd"), "\"a\\\"b\\\\c\\nd\"");
        assert_eq!(num(f64::NAN), "null");
        assert_eq!(num(1.5), "1.5");
    }

    #[test]
    fn journal_ligne_par_evenement_et_fin() {
        let dir = std::env::temp_dir().join(format!("pt_p2_{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let p = Progress::create(&dir);
        p.start("essai");
        let t = HourTick {
            seed: 1,
            hour: 5,
            t_s: 21_600.0,
            vidange: false,
            departed: 10,
            arrived: 4,
            stuck_total: 0,
        };
        p.hour(Some(0), &t);
        // Interruption simulee : pas de ligne fin.
        let txt = std::fs::read_to_string(p.path()).unwrap();
        assert_eq!(txt.lines().count(), 2);
        assert!(!txt.contains("\"event\":\"fin\""));
        assert!(txt.contains("\"heure_simulee\":5") && txt.contains("\"en_cours\":6"));
        p.end(Some("abc"));
        let txt = std::fs::read_to_string(p.path()).unwrap();
        assert!(txt
            .lines()
            .last()
            .unwrap()
            .starts_with("{\"event\":\"fin\""));
        std::fs::remove_dir_all(&dir).unwrap();
    }
}
