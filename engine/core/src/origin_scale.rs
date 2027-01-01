//! E5 (protocole v3, S10_protocole_go_v3_v3 § 5.2 et § 9.1 ; ADR-013 p.6, D1) : mise a l'echelle
//! par heure des troncons NES dans le secteur, en mode frontiere figee a bordure observee
//! (`--border-flows`), par `border::prepare_scaled`.
//!
//! Fichier Parquet : `hour` (heure d'horloge 0-23), `facteur` (fini, >= 0) ; les autres colonnes
//! sont ignorees. Doublon, heure hors 0-23, valeur nulle, fichier vide : erreur. Toutes les heures
//! de departs de la fenetre doivent figurer dans le fichier (`check_window`).
//!
//! Troncon ne dans le secteur = troncon a l'origine du trajet, depart dans la fenetre (y compris
//! quand l'origine est une entree ; meme population que la source « interne » d'E6). Pour chaque
//! heure de depart h, avec n_h troncons et le facteur f_h :
//! - cible T_h = arrondi(f_h x n_h) (f64, demi loin de zero) : exactement T_h departs ;
//! - composition conservee par strate (arete d'origine, classe) : quota de la strate s par la
//!   methode des plus forts restes sur T_h x n_s / n_h, en arithmetique entiere (total exact,
//!   chaque strate a la partie entiere inferieure ou superieure) ; egalites de reste departagees
//!   par un tirage de la graine, puis par l'ordre des strates ;
//! - dans la strate (m troncons, quota Q) : chaque troncon Q div m fois, puis Q mod m troncons
//!   tires sans remise (meme regle que la reserve des entrees, `border`).
//!
//! Une copie garde l'itineraire et l'instant de depart de l'original. Facteur 1 : chaque troncon
//! une fois, aucun tirage, demande identique au bit pres a l'absence d'option. Tirages : un flux
//! ChaCha8 par (graine, heure), distinct des flux des entrees.

use crate::error::{invalid, Result};
use crate::io::{col_f64, col_i64, read_parquet};
use rand::{RngExt, SeedableRng};
use rand_chacha::ChaCha8Rng;
use std::collections::BTreeMap;
use std::path::Path;

/// Sel du flux de tirage d'E5 (distingue ses flux de ceux des entrees de la bordure).
const STREAM_SALT: u64 = 0x4535_5F4F_5249_4749;

/// Facteurs lus : heure d'horloge (0-23) -> facteur.
#[derive(Debug, Clone, PartialEq)]
pub struct OriginScale {
    pub factor: BTreeMap<i64, f64>,
}

impl OriginScale {
    /// Controle les valeurs (heure 0-23, facteur fini >= 0, au moins une heure).
    pub fn new(factor: BTreeMap<i64, f64>) -> Result<Self> {
        if factor.is_empty() {
            return invalid("facteurs d'origine : fichier vide");
        }
        for (&h, &f) in &factor {
            if !(0..24).contains(&h) {
                return invalid(format!("facteurs d'origine : heure {h} hors 0-23"));
            }
            if !(f.is_finite() && f >= 0.0) {
                return invalid(format!(
                    "facteurs d'origine : facteur {f} invalide a l'heure {h} (fini et >= 0 exige)"
                ));
            }
        }
        Ok(Self { factor })
    }

    /// Parquet (hour, facteur).
    pub fn read(path: &Path) -> Result<Self> {
        let b = read_parquet(path)?;
        let hour = col_i64(&b, "hour")?;
        let fac = col_f64(&b, "facteur")?;
        let mut factor = BTreeMap::new();
        for i in 0..hour.len() {
            let (Some(h), Some(f)) = (hour[i], fac[i]) else {
                return invalid(format!("facteurs d'origine ligne {i} : valeur nulle"));
            };
            if factor.insert(h, f).is_some() {
                return invalid(format!("facteurs d'origine : doublon (heure {h})"));
            }
        }
        Self::new(factor)
    }

    /// Facteur de l'heure absolue `hour` (heure d'horloge = hour mod 24).
    pub fn at(&self, hour: i64) -> Option<f64> {
        self.factor.get(&hour.rem_euclid(24)).copied()
    }

    /// Toutes les heures de departs [h0, h1) de la fenetre doivent etre couvertes.
    pub fn check_window(&self, start_s: f64, end_s: f64) -> Result<()> {
        if !(start_s.is_finite() && end_s > start_s) {
            return invalid("facteurs d'origine : fenetre invalide");
        }
        let h0 = (start_s / 3600.0).floor() as i64;
        let h1 = (end_s / 3600.0).ceil() as i64;
        let missing: Vec<i64> = (h0..h1).filter(|&h| self.at(h).is_none()).collect();
        if !missing.is_empty() {
            return invalid(format!(
                "facteurs d'origine : heure(s) de la fenetre absente(s) du fichier : {missing:?}"
            ));
        }
        Ok(())
    }
}

/// Bilan d'une heure de depart.
#[derive(Debug, Clone, PartialEq)]
pub struct OriginHour {
    pub hour: i64,
    pub facteur: f64,
    /// Troncons nes dans le secteur, partis dans l'heure (a priori).
    pub n: u64,
    /// arrondi(facteur x n).
    pub cible: u64,
    /// Strates (arete d'origine, classe) non vides.
    pub strates: usize,
    /// Departs produits (= cible).
    pub injectes: u64,
}

/// Un troncon ne dans le secteur : indice d'heure dans la fenetre, arete d'origine (parent),
/// classe du trajet.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct OriginItem {
    pub hidx: usize,
    pub origin: usize,
    pub classe: u16,
}

/// Graine du flux (graine, heure) : finaliseur splitmix64.
fn stream_seed(seed: u64, hour: i64) -> u64 {
    let mut z = (seed ^ STREAM_SALT) ^ (hour as u64).wrapping_mul(0xD1B5_4A32_D192_ED03);
    z = z.wrapping_add(0x9E37_79B9_7F4A_7C15);
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    z ^ (z >> 31)
}

/// Nombre de copies de chaque troncon (`items`, ordre de la decoupe) et bilan par heure.
/// `h0` : premiere heure absolue de la fenetre ; `n_h` : nombre d'heures.
pub fn scale(
    items: &[OriginItem],
    h0: i64,
    n_h: usize,
    sc: &OriginScale,
    seed: u64,
) -> Result<(Vec<u64>, Vec<OriginHour>)> {
    let mut counts = vec![0u64; items.len()];
    // Heure -> strate (origine, classe) -> membres (ordre de la decoupe).
    let mut by_hour: Vec<BTreeMap<(usize, u16), Vec<usize>>> = vec![BTreeMap::new(); n_h];
    for (i, it) in items.iter().enumerate() {
        let Some(h) = by_hour.get_mut(it.hidx) else {
            return invalid("facteurs d'origine : troncon hors de la fenetre");
        };
        h.entry((it.origin, it.classe)).or_default().push(i);
    }
    let mut rows = Vec::with_capacity(n_h);
    for (hi, strata) in by_hour.iter().enumerate() {
        let hour = h0 + hi as i64;
        let Some(f) = sc.at(hour) else {
            return invalid(format!(
                "facteurs d'origine : heure {hour} absente du fichier"
            ));
        };
        let n: u64 = strata.values().map(|v| v.len() as u64).sum();
        let t_f = (f * n as f64).round();
        if !(t_f.is_finite() && t_f >= 0.0 && t_f < u64::MAX as f64) {
            return invalid(format!(
                "facteurs d'origine : cible {t_f} invalide a l'heure {hour}"
            ));
        }
        let t = t_f as u64;
        let mut injectes = 0u64;
        if n > 0 {
            // Plus forts restes sur t x n_s / n, en entiers.
            let (tt, nn) = (u128::from(t), u128::from(n));
            let mut quota: Vec<u64> = Vec::with_capacity(strata.len());
            let mut rem: Vec<u128> = Vec::with_capacity(strata.len());
            for v in strata.values() {
                let p = tt * v.len() as u128;
                quota.push(u64::try_from(p / nn).unwrap_or(u64::MAX));
                rem.push(p % nn);
            }
            let given: u64 = quota.iter().sum();
            let r = t.saturating_sub(given) as usize;
            let mut rng = ChaCha8Rng::seed_from_u64(stream_seed(seed, hour));
            if r > 0 {
                let keys: Vec<u64> = (0..strata.len()).map(|_| rng.random::<u64>()).collect();
                let mut order: Vec<usize> = (0..strata.len()).collect();
                order.sort_by(|&a, &b| {
                    rem[b]
                        .cmp(&rem[a])
                        .then(keys[b].cmp(&keys[a]))
                        .then(a.cmp(&b))
                });
                for &s in order.iter().take(r) {
                    quota[s] += 1;
                }
            }
            for (v, &q) in strata.values().zip(&quota) {
                for j in draw(q, v.len(), &mut rng) {
                    counts[v[j]] += 1;
                }
                injectes += q;
            }
        }
        if injectes != t {
            return invalid(format!(
                "facteurs d'origine : {injectes} departs pour une cible de {t} (heure {hour})"
            ));
        }
        rows.push(OriginHour {
            hour,
            facteur: f,
            n,
            cible: t,
            strates: strata.len(),
            injectes,
        });
    }
    Ok((counts, rows))
}

/// Indices attribues a q copies dans une strate de taille m > 0 : chacun q div m fois, puis
/// q mod m tires sans remise (meme regle que `border::draw_routes`).
fn draw(q: u64, m: usize, rng: &mut ChaCha8Rng) -> Vec<usize> {
    let base = (q / m as u64) as usize;
    let r = (q % m as u64) as usize;
    let mut out: Vec<usize> = (0..m).flat_map(|i| std::iter::repeat_n(i, base)).collect();
    let mut idx: Vec<usize> = (0..m).collect();
    for j in 0..r {
        let k = rng.random_range(j..m);
        idx.swap(j, k);
        out.push(idx[j]);
    }
    out
}

/// CSV du bilan (une ligne par heure de depart).
pub fn rows_csv(rows: &[OriginHour]) -> String {
    let mut s = String::from("hour,facteur,n,cible,strates,injectes\n");
    for r in rows {
        s.push_str(&format!(
            "{},{},{},{},{},{}\n",
            r.hour, r.facteur, r.n, r.cible, r.strates, r.injectes
        ));
    }
    s
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sc(f: &[(i64, f64)]) -> OriginScale {
        OriginScale::new(f.iter().copied().collect()).unwrap()
    }

    #[test]
    fn facteur_un_sans_tirage_et_total_exact() {
        let items: Vec<OriginItem> = (0..17)
            .map(|i| OriginItem {
                hidx: i % 2,
                origin: i % 5,
                classe: (i % 3) as u16,
            })
            .collect();
        let (c, rows) = scale(&items, 8, 2, &sc(&[(8, 1.0), (9, 1.0)]), 7).unwrap();
        assert!(c.iter().all(|&x| x == 1));
        assert_eq!(rows.iter().map(|r| r.cible).sum::<u64>(), 17);
        for f in [0.0, 0.3, 0.5, 1.7, 2.0, 3.25] {
            let (c, rows) = scale(&items, 8, 2, &sc(&[(8, f), (9, f)]), 7).unwrap();
            for r in &rows {
                assert_eq!(r.cible, (f * r.n as f64).round() as u64);
            }
            assert_eq!(
                c.iter().sum::<u64>(),
                rows.iter().map(|r| r.cible).sum::<u64>()
            );
        }
    }

    #[test]
    fn fichier_invalide_refuse() {
        assert!(OriginScale::new(BTreeMap::new()).is_err());
        assert!(OriginScale::new(BTreeMap::from([(24, 1.0)])).is_err());
        assert!(OriginScale::new(BTreeMap::from([(-1, 1.0)])).is_err());
        assert!(OriginScale::new(BTreeMap::from([(8, -0.1)])).is_err());
        assert!(OriginScale::new(BTreeMap::from([(8, f64::INFINITY)])).is_err());
        let s = sc(&[(8, 1.0)]);
        assert!(s.check_window(8.0 * 3600.0, 9.0 * 3600.0).is_ok());
        assert!(s.check_window(8.0 * 3600.0, 10.0 * 3600.0).is_err());
        // Heure absolue 32 = heure d'horloge 8.
        assert_eq!(s.at(32), Some(1.0));
    }
}
