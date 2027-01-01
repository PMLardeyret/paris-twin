//! E2 (protocole v3, S10_protocole_go_v3_v2 § 4 et § 9) : plafond horaire des sorties du secteur
//! en mode frontiere figee a bordure observee (`--border-flows`), par `Sim::with_exit_caps`.
//!
//! Fichier Parquet : `edge_id`, `hour` (heure d'horloge 0-23), `plafond_uvp_h` (plafond en uvp/h,
//! = u x plafond du § 4.3) ; les autres colonnes (source, p, q, C_e, serie) sont ignorees. Chaque
//! arete listee doit etre une sortie du sous-reseau (role `sortie` ou `entree_sortie`) ; doublon
//! (arete, heure), heure hors 0-23, plafond non fini ou negatif, fichier vide : erreur.
//!
//! `ExitCaps` ne plafonne que les vehicules dont l'itineraire se termine sur l'arete (`sim.rs`,
//! `move_edge`) ; le plafond observe porte sur tout le debit de l'arete. Le moteur applique donc
//! lambda_e x plafond, lambda_e = part des passages injectes sur e qui se terminent sur e
//! (fins / passages, comptes sur les troncons injectes de toute la fenetre, une graine). En
//! frontiere figee, lambda_e = 1 sauf sur une arete `entree_sortie` (des troncons la traversent
//! et continuent dans le secteur). Arete sans passage : lambda_e = 1 (sans effet, aucun vehicule).
//!
//! Tant que E4 (lecture de la classe) n'existe pas, un vehicule vaut 1 uvp : le debit impose est
//! lambda_e x plafond en veh/h. La sortie exige en plus le credit d'ecoulement de l'arete (feu du
//! noeud aval, capacite), comme sans l'option : sorties de l'heure = min(capacite, lambda x
//! plafond).
//!
//! Heures couvertes : pour chaque arete listee, toutes les heures de departs [h0, h1) de la
//! fenetre sont exigees ; les heures de vidange suivantes sont prises tant qu'elles figurent dans
//! le fichier (consecutives) ; au-dela, credit d'ecoulement seul (regle S2 sans l'option).

use crate::error::{invalid, Result};
use crate::io::{col_f64, col_i64, read_parquet};
use crate::network::Network;
use crate::routing::Routes;
use crate::sim::ExitCaps;
use std::collections::BTreeMap;
use std::path::Path;

/// Plafonds lus : (arete parent, heure d'horloge) -> plafond (uvp/h).
#[derive(Debug, Clone, PartialEq)]
pub struct ExitCapsFile {
    pub caps: BTreeMap<(usize, i64), f64>,
}

impl ExitCapsFile {
    /// Controle les valeurs et les roles (`exit[e]` : arete de sortie du sous-reseau).
    pub fn new(caps: BTreeMap<(usize, i64), f64>, exit: &[bool]) -> Result<Self> {
        if caps.is_empty() {
            return invalid("plafonds de sortie : fichier vide");
        }
        for (&(e, h), &c) in &caps {
            if !(0..24).contains(&h) {
                return invalid(format!("plafonds de sortie : heure {h} hors 0-23"));
            }
            if !(c.is_finite() && c >= 0.0) {
                return invalid(format!(
                    "plafonds de sortie : plafond {c} invalide (arete {e}, heure {h})"
                ));
            }
            if !exit.get(e).copied().unwrap_or(false) {
                return invalid(format!(
                    "plafonds de sortie : l'arete d'indice {e} n'est pas une sortie du sous-reseau"
                ));
            }
        }
        Ok(Self { caps })
    }

    /// Parquet (edge_id, hour, plafond_uvp_h) ; `exit` : roles de sortie (indices parent).
    pub fn read(path: &Path, net: &Network, exit: &[bool]) -> Result<Self> {
        let b = read_parquet(path)?;
        let id = col_i64(&b, "edge_id")?;
        let hour = col_i64(&b, "hour")?;
        let cap = col_f64(&b, "plafond_uvp_h")?;
        let eidx = net.edge_index();
        let mut caps = BTreeMap::new();
        for i in 0..id.len() {
            let (Some(e), Some(h), Some(c)) = (id[i], hour[i], cap[i]) else {
                return invalid(format!("plafonds de sortie ligne {i} : valeur nulle"));
            };
            let Some(&ei) = i32::try_from(e).ok().and_then(|x| eidx.get(&x)) else {
                return invalid(format!(
                    "plafonds de sortie ligne {i} : edge_id {e} inconnu"
                ));
            };
            if !exit.get(ei).copied().unwrap_or(false) {
                return invalid(format!(
                    "plafonds de sortie : l'arete {e} n'est pas une sortie du sous-reseau"
                ));
            }
            if caps.insert((ei, h), c).is_some() {
                return invalid(format!(
                    "plafonds de sortie : doublon (arete {e}, heure {h})"
                ));
            }
        }
        Self::new(caps, exit)
    }

    /// Aretes parent plafonnees (ordre croissant).
    pub fn edges(&self) -> Vec<usize> {
        let mut v: Vec<usize> = self.caps.keys().map(|&(e, _)| e).collect();
        v.dedup();
        v
    }
}

/// Passages et fins d'itineraire par arete du reseau simule, sur les troncons injectes.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct EdgeLambda {
    /// Occurrences de l'arete dans les itineraires des troncons injectes.
    pub passages: u64,
    /// Troncons dont l'itineraire se termine sur l'arete.
    pub fins: u64,
}

impl EdgeLambda {
    /// lambda_e = fins / passages (1 sans passage).
    pub fn lambda(&self) -> f64 {
        if self.passages == 0 {
            1.0
        } else {
            self.fins as f64 / self.passages as f64
        }
    }
}

/// Passages et fins par arete (indices du reseau de `routes`, taille `n`).
pub fn passages(routes: &Routes, n: usize) -> Result<Vec<EdgeLambda>> {
    let mut out = vec![EdgeLambda::default(); n];
    for r in routes.trip_route.iter().flatten() {
        let Some(p) = routes.paths.get(*r as usize) else {
            return invalid("plafonds de sortie : itineraire inconnu");
        };
        for &e in p {
            match out.get_mut(e as usize) {
                Some(x) => x.passages += 1,
                None => return invalid("plafonds de sortie : arete hors reseau simule"),
            }
        }
        if let Some(&last) = p.last() {
            out[last as usize].fins += 1;
        }
    }
    Ok(out)
}

/// Ligne du bilan (une par arete plafonnee et heure couverte).
#[derive(Debug, Clone, PartialEq)]
pub struct CapRow {
    pub edge_id: i32,
    pub hour: i64,
    pub plafond_uvp_h: f64,
    pub passages: u64,
    pub fins: u64,
    pub lambda: f64,
    /// Debit impose aux fins d'itineraire : lambda x plafond (veh/h, 1 uvp par vehicule).
    pub taux_vph: f64,
}

/// Plafonds du moteur (indices du sous-reseau) et bilan. `edge_map` : parent -> sous-reseau ;
/// `lam` : passages par arete du sous-reseau ; fenetre de departs [start_s, end_s), vidange
/// jusqu'a `end_s + drain_s`.
pub fn build(
    file: &ExitCapsFile,
    net: &Network,
    edge_map: &[Option<usize>],
    lam: &[EdgeLambda],
    start_s: f64,
    end_s: f64,
    drain_s: f64,
) -> Result<(ExitCaps, Vec<CapRow>)> {
    if !(start_s.is_finite() && start_s >= 0.0 && end_s > start_s && drain_s >= 0.0) {
        return invalid("plafonds de sortie : fenetre invalide");
    }
    let h0 = (start_s / 3600.0).floor() as i64;
    let h1 = (end_s / 3600.0).ceil() as i64;
    let h_max = ((end_s + drain_s) / 3600.0).ceil() as i64;
    let mut rate_vph: Vec<Option<Vec<f64>>> = vec![None; lam.len()];
    let mut rows = Vec::new();
    for e in file.edges() {
        let Some(s) = edge_map.get(e).copied().flatten() else {
            return invalid(format!(
                "plafonds de sortie : arete {} hors sous-reseau",
                net.edges[e].id
            ));
        };
        let Some(l) = lam.get(s).copied() else {
            return invalid("plafonds de sortie : indice de sous-reseau invalide");
        };
        let lambda = l.lambda();
        let mut v = Vec::new();
        for h in h0..h_max {
            let Some(&c) = file.caps.get(&(e, h.rem_euclid(24))) else {
                if h < h1 {
                    return invalid(format!(
                        "plafonds de sortie : arete {}, heure {} de la fenetre absente",
                        net.edges[e].id,
                        h.rem_euclid(24)
                    ));
                }
                break;
            };
            let taux = lambda * c;
            v.push(taux);
            rows.push(CapRow {
                edge_id: net.edges[e].id,
                hour: h,
                plafond_uvp_h: c,
                passages: l.passages,
                fins: l.fins,
                lambda,
                taux_vph: taux,
            });
        }
        rate_vph[s] = Some(v);
    }
    let first_hour = u32::try_from(h0).map_err(|_| {
        crate::error::EngineError::Invalid("plafonds de sortie : heure de debut".into())
    })?;
    Ok((
        ExitCaps {
            first_hour,
            rate_vph,
            carry: true,
        },
        rows,
    ))
}

/// CSV du bilan des plafonds (une ligne par arete plafonnee et heure couverte).
pub fn rows_csv(rows: &[CapRow]) -> String {
    let mut s = String::from("edge_id,hour,plafond_uvp_h,passages,fins,lambda,taux_vph\n");
    for r in rows {
        s.push_str(&format!(
            "{},{},{},{},{},{},{}\n",
            r.edge_id, r.hour, r.plafond_uvp_h, r.passages, r.fins, r.lambda, r.taux_vph
        ));
    }
    s
}
