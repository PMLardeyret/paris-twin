//! Criteres P1 (decision PM G1, DEC-log 2026-11-20) calcules sur une simulation :
//!
//! - (a) anneaux fermes : releves (toutes les `RING_SAMPLE_S`) ou un cycle de files pleines
//!   existe, par heure, heures de vidange comprises (cible : 0) ;
//! - (b) vehicules coinces cumules / vehicules injectes cumules (cible : < 1 %), a la fin de
//!   chaque heure et du run ; un vehicule compte une fois, des sa premiere application de la
//!   regle du coince (passage force ou rotation). **Sans objet sous T2** (`no_block_box`) : le
//!   passage force n'existe plus, seules les rotations seraient comptees (ratio `None`,
//!   `coinces_sans_objet = true`) ;
//! - (b') vehicules encore en route (injectes non arrives) / injectes, en fin d'heure et de run
//!   (temoin du blocage comparable entre modes) ;
//! - (c) vitesse d'Edie en pointe : vehicule-km sortis / vehicule-heures presents, sommes sur
//!   les heures de pointe simulees (meme definition que `pipeline/calib_report.py::edie_speed`),
//!   publiee deux fois : toutes heures de pointe simulees, et heures de pointe HORS vidange
//!   (heures commencant avant la fin de la fenetre de departs) ;
//! - (d) le relative gap est calcule a chaque iteration de la reaffectation (`assign`).

use crate::network::Network;
use crate::sim::SimOutput;

/// Heures de pointe (definition de `calib_report` : 8-10 h et 17-20 h).
pub const PEAK_HOURS: [u32; 5] = [8, 9, 17, 18, 19];

/// Criteres d'une heure simulee.
#[derive(Debug, Clone, Copy, PartialEq, serde::Serialize)]
pub struct HourCriteria {
    /// Heure d'horloge (24 et plus = vidange apres minuit).
    pub hour: u32,
    /// Heure de vidange (commence a ou apres la fin de la fenetre de departs).
    pub vidange: bool,
    pub releves: u32,
    pub releves_anneau: u32,
    pub releves_grand_anneau: u32,
    pub anneau_max: u32,
    pub coinces_cumules: u64,
    pub injectes_cumules: u64,
    /// coinces_cumules / injectes_cumules (None si aucun injecte, ou sous T2 : sans objet).
    pub part_coinces_cumules: Option<f64>,
    /// Injectes non arrives a la fin de l'heure.
    pub en_cours_fin: u64,
    /// en_cours_fin / injectes_cumules (None si aucun injecte).
    pub part_en_cours_fin: Option<f64>,
    pub veh_km: f64,
    pub veh_h: f64,
    /// veh_km / veh_h (None si aucun vehicule present).
    pub edie_kmh: Option<f64>,
}

/// Criteres P1 d'une simulation.
#[derive(Debug, Clone, PartialEq, serde::Serialize)]
pub struct P1Criteria {
    pub heures: Vec<HourCriteria>,
    /// (a) Somme des releves avec anneau, vidange comprise.
    pub releves_anneau_total: u64,
    /// (a) Heures avec au moins un releve d'anneau.
    pub heures_avec_anneau: u32,
    /// (b) Fin du run. Sous T2 : `coinces_sans_objet = true` et ratio None.
    pub coinces_sans_objet: bool,
    pub coinces_cumules: u64,
    pub injectes_cumules: u64,
    pub part_coinces_cumules: Option<f64>,
    /// (b') Fin du run : injectes non arrives / injectes.
    pub en_cours_fin: u64,
    pub part_en_cours_fin: Option<f64>,
    /// T2 : passages forces refuses (0 hors T2).
    pub t2_refus: u64,
    /// (c) Heures de pointe effectivement simulees (vidange comprise).
    pub heures_pointe: Vec<u32>,
    pub veh_km_pointe: f64,
    pub veh_h_pointe: f64,
    pub edie_pointe_kmh: Option<f64>,
    /// (c) Heures de pointe simulees hors vidange.
    pub heures_pointe_hors_vidange: Vec<u32>,
    pub veh_km_pointe_hors_vidange: f64,
    pub veh_h_pointe_hors_vidange: f64,
    pub edie_pointe_hors_vidange_kmh: Option<f64>,
}

fn ratio(a: f64, b: f64) -> Option<f64> {
    (b > 0.0).then(|| a / b)
}

/// Calcule les criteres P1 d'une simulation sur son reseau.
pub fn p1_criteria(net: &Network, o: &SimOutput) -> P1Criteria {
    let sans_objet = o.no_block_box;
    let heures: Vec<HourCriteria> = o
        .hours
        .iter()
        .zip(&o.stats)
        .enumerate()
        .map(|(i, (d, st))| {
            let mut vkm = 0.0;
            let mut vs = 0.0;
            for (s, e) in st.iter().zip(&net.edges) {
                vkm += f64::from(s.exits) * e.length_m / 1000.0;
                vs += s.veh_time_s;
            }
            let veh_h = vs / 3600.0;
            let hour = o.first_hour + i as u32;
            HourCriteria {
                hour,
                vidange: f64::from(hour) * 3600.0 >= o.window_end_s - 1e-6,
                releves: d.releves,
                releves_anneau: d.releves_anneau,
                releves_grand_anneau: d.releves_grand_anneau,
                anneau_max: d.anneau_max,
                coinces_cumules: d.coinces_cumules,
                injectes_cumules: d.injectes_cumules,
                part_coinces_cumules: if sans_objet {
                    None
                } else {
                    ratio(d.coinces_cumules as f64, d.injectes_cumules as f64)
                },
                en_cours_fin: d.en_cours_fin,
                part_en_cours_fin: ratio(d.en_cours_fin as f64, d.injectes_cumules as f64),
                veh_km: vkm,
                veh_h,
                edie_kmh: ratio(vkm, veh_h),
            }
        })
        .collect();
    let peak: Vec<&HourCriteria> = heures
        .iter()
        .filter(|h| PEAK_HOURS.contains(&h.hour))
        .collect();
    let peak_hv: Vec<&&HourCriteria> = peak.iter().filter(|h| !h.vidange).collect();
    let veh_km_pointe = peak.iter().map(|h| h.veh_km).sum();
    let veh_h_pointe = peak.iter().map(|h| h.veh_h).sum();
    let veh_km_hv = peak_hv.iter().map(|h| h.veh_km).sum();
    let veh_h_hv = peak_hv.iter().map(|h| h.veh_h).sum();
    P1Criteria {
        releves_anneau_total: heures.iter().map(|h| u64::from(h.releves_anneau)).sum(),
        heures_avec_anneau: heures.iter().filter(|h| h.releves_anneau > 0).count() as u32,
        coinces_sans_objet: sans_objet,
        coinces_cumules: o.stuck_vehicles,
        injectes_cumules: o.departed,
        part_coinces_cumules: if sans_objet {
            None
        } else {
            ratio(o.stuck_vehicles as f64, o.departed as f64)
        },
        en_cours_fin: o.en_cours,
        part_en_cours_fin: ratio(o.en_cours as f64, o.departed as f64),
        t2_refus: o.t2_refus,
        heures_pointe: peak.iter().map(|h| h.hour).collect(),
        veh_km_pointe,
        veh_h_pointe,
        edie_pointe_kmh: ratio(veh_km_pointe, veh_h_pointe),
        heures_pointe_hors_vidange: peak_hv.iter().map(|h| h.hour).collect(),
        veh_km_pointe_hors_vidange: veh_km_hv,
        veh_h_pointe_hors_vidange: veh_h_hv,
        edie_pointe_hors_vidange_kmh: ratio(veh_km_hv, veh_h_hv),
        heures,
    }
}
