//! E3 (protocole v3, S10_protocole_go_v3_v2 § 3.4 et § 9) : boucles virtuelles
//! (`--virtual-loops`). Mesure seule : la sonde lit l'etat des files a chaque pas, sans tirage ni
//! modification ; la dynamique et `edges_hourly` sont identiques au bit pres avec ou sans elle.
//!
//! Modele de file de S8_declaration_v2, inchange :
//! - un vehicule est a l'arret s'il est dans la file de l'arete avec `earliest_exit_s` <= t
//!   (t = debut du pas, etat lu apres les mouvements du pas, comme l'occupation) ;
//! - l'arriere de la file est mesure depuis la ligne d'arret du noeud aval de la chaine (rang 0) :
//!   sur l'arete de rang j, il vaut n_arret_j x `jam_spacing_m` / voies_j (plafonne a L_j) ; il
//!   n'est prolonge sur l'arete de rang j + 1 que si l'arete de rang j est PLEINE (file >=
//!   stockage, definition du moteur), auquel cas l'arete j compte pour toute sa longueur L_j ;
//! - Q(d) = part des secondes simulees de l'heure ou l'arriere de la file est >= d (d > 0).
//!
//! Choix techniques (DEC-log, a relire par le validator) : voies_j = voies de l'arete du reseau
//! SIMULE (surcharges E1 comprises), coherentes avec le stockage floor(L x voies / 7,5) qui
//! definit « pleine » ; la colonne `voies` du fichier (voies de la serie) ne sert qu'a k_b
//! ([`loop_occupancy_kb`]). d plus grand que la chaine : ramene a la longueur de la chaine
//! (`d_ramene`). Arete qui porte la boucle : celle de rang j avec cumul_j < d_eff <= cumul_j + L_j.
//!
//! Fichier d'entree (Parquet) : une ligne par (serie, arete de la chaine) ; colonnes `serie`
//! (texte ou entier), `rang` (0 = aval, contigu), `edge_id`, `voies` (reel > 0, meme valeur sur
//! toute la serie), `d_m` (texte, distances en m separees par « ; », meme valeur sur toute la
//! serie). La chaine doit etre contigue dans le reseau simule (noeud aval de l'arete de rang j + 1
//! = noeud amont de l'arete de rang j).

use crate::error::{invalid, Result};
use crate::io::{col_f64, col_i64, col_str, read_parquet, req};
use crate::network::{EdgeConsts, Network};
use crate::sim::SimOutput;
use arrow::array::{ArrayRef, BooleanArray, Float64Array, Int32Array, StringArray, UInt64Array};
use arrow::datatypes::{DataType, Field, Schema};
use arrow::record_batch::RecordBatch;
use std::collections::{BTreeMap, HashMap};
use std::path::Path;
use std::sync::Arc;

/// Serie telle que lue dans le fichier (identifiants d'aretes du reseau).
#[derive(Debug, Clone, PartialEq)]
pub struct LoopFileSeries {
    pub serie: String,
    /// edge_id de la chaine, de l'aval (rang 0) vers l'amont.
    pub chain_ids: Vec<i32>,
    /// Voies de la serie (pour k_b seulement).
    pub voies: f64,
    /// Distances demandees (m), dans l'ordre du fichier.
    pub d_m: Vec<f64>,
}

/// Lit le fichier des boucles virtuelles (voir l'en-tete du module).
pub fn read_loops(path: &Path) -> Result<Vec<LoopFileSeries>> {
    let b = read_parquet(path)?;
    let serie = col_str(&b, "serie")?;
    let rang = col_i64(&b, "rang")?;
    let id = col_i64(&b, "edge_id")?;
    let voies = col_f64(&b, "voies")?;
    let d = col_str(&b, "d_m")?;
    // serie -> (ordre d'apparition, rang -> edge_id, voies, d texte)
    type Acc = (usize, BTreeMap<i64, i32>, f64, String);
    let mut by: HashMap<String, Acc> = HashMap::new();
    for i in 0..serie.len() {
        let s = req(serie[i].clone(), "serie", i)?;
        let r = req(rang[i], "rang", i)?;
        let e = req(id[i], "edge_id", i)?;
        let Ok(e) = i32::try_from(e) else {
            return invalid(format!("boucles ligne {i} : edge_id {e} hors bornes"));
        };
        let v = req(voies[i], "voies", i)?;
        let dt = req(d[i].clone(), "d_m", i)?;
        if !(v.is_finite() && v > 0.0) {
            return invalid(format!("boucles, serie {s} : voies {v} invalides"));
        }
        let n = by.len();
        let a = by
            .entry(s.clone())
            .or_insert_with(|| (n, BTreeMap::new(), v, dt.clone()));
        if a.2.to_bits() != v.to_bits() || a.3 != dt {
            return invalid(format!(
                "boucles, serie {s} : voies ou d_m differents selon les lignes"
            ));
        }
        if a.1.insert(r, e).is_some() {
            return invalid(format!("boucles, serie {s} : rang {r} en double"));
        }
    }
    let mut out: Vec<(usize, LoopFileSeries)> = Vec::with_capacity(by.len());
    for (s, (ord, chain, v, dt)) in by {
        if chain.keys().copied().ne(0..chain.len() as i64) {
            return invalid(format!("boucles, serie {s} : rangs non contigus depuis 0"));
        }
        let mut d_m = Vec::new();
        for x in dt.split(';') {
            let Ok(x) = x.trim().parse::<f64>() else {
                return invalid(format!("boucles, serie {s} : d_m illisible ({dt})"));
            };
            if !(x.is_finite() && x > 0.0) {
                return invalid(format!("boucles, serie {s} : d = {x} invalide (> 0 exige)"));
            }
            d_m.push(x);
        }
        out.push((
            ord,
            LoopFileSeries {
                serie: s,
                chain_ids: chain.into_values().collect(),
                voies: v,
                d_m,
            },
        ));
    }
    if out.is_empty() {
        return invalid("boucles : fichier vide");
    }
    out.sort_by_key(|x| x.0);
    Ok(out.into_iter().map(|x| x.1).collect())
}

/// Serie resolue sur le reseau simule.
#[derive(Debug, Clone, PartialEq)]
pub struct LoopSpec {
    pub serie: String,
    /// Indices denses du reseau simule, de l'aval (rang 0) vers l'amont.
    pub chain: Vec<usize>,
    pub voies: f64,
    pub d_m: Vec<f64>,
}

/// Resout les edge_id sur le reseau simule et verifie la contiguite des chaines.
pub fn resolve(series: &[LoopFileSeries], net: &Network) -> Result<Vec<LoopSpec>> {
    let idx: HashMap<i32, usize> = net
        .edges
        .iter()
        .enumerate()
        .map(|(i, e)| (e.id, i))
        .collect();
    let mut out = Vec::with_capacity(series.len());
    for s in series {
        let mut chain = Vec::with_capacity(s.chain_ids.len());
        for id in &s.chain_ids {
            match idx.get(id) {
                Some(&e) => chain.push(e),
                None => {
                    return invalid(format!(
                        "boucles, serie {} : arete {id} absente du reseau simule",
                        s.serie
                    ))
                }
            }
        }
        for w in chain.windows(2) {
            if net.edges[w[1]].to != net.edges[w[0]].from {
                return invalid(format!(
                    "boucles, serie {} : chaine non contigue entre les aretes {} et {}",
                    s.serie, net.edges[w[0]].id, net.edges[w[1]].id
                ));
            }
        }
        out.push(LoopSpec {
            serie: s.serie.clone(),
            chain,
            voies: s.voies,
            d_m: s.d_m.clone(),
        });
    }
    Ok(out)
}

/// Arriere de la file (m depuis la ligne d'arret de l'arete de rang 0), modele de S8 : voir
/// l'en-tete du module. `len_m`, `lanes`, `stopped`, `full` : par rang de la chaine.
pub fn queue_tail_m(
    len_m: &[f64],
    lanes: &[u32],
    stopped: &[usize],
    full: &[bool],
    jam: f64,
) -> f64 {
    let mut x = 0.0;
    for j in 0..len_m.len() {
        if full[j] {
            x += len_m[j];
            continue;
        }
        x += (stopped[j] as f64 * jam / f64::from(lanes[j].max(1))).min(len_m[j]);
        break;
    }
    x
}

/// Occupation de boucle virtuelle (S10 § 3.4) : k_b = Q x l_eff / jam + (1 - Q) x
/// (q / voies / 3 600) x tau, plafonnee a l_eff / jam. `q_vph` : debit de l'heure de l'arete qui
/// porte la boucle ; `voies` : voies de la serie ; `tau_s` : occupation par vehicule (tau_g).
pub fn loop_occupancy_kb(
    q_share: f64,
    q_vph: f64,
    voies: f64,
    tau_s: f64,
    l_eff: f64,
    jam: f64,
) -> f64 {
    let cap = l_eff / jam;
    (q_share * cap + (1.0 - q_share) * q_vph / voies / 3600.0 * tau_s).min(cap)
}

/// Accumulateurs d'une heure.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct LoopHour {
    /// [serie][d] : secondes ou l'arriere de la file >= d_eff.
    pub above_s: Vec<Vec<f64>>,
    /// [serie] : integrale (m.s) et maximum de l'arriere de la file.
    pub tail_sum_ms: Vec<f64>,
    pub tail_max_m: Vec<f64>,
    /// [serie][rang] : integrale (veh.s) et maximum de n_arret / voies ; secondes ou l'arete est
    /// pleine.
    pub stop_sum_vs: Vec<Vec<f64>>,
    pub stop_max: Vec<Vec<f64>>,
    pub full_s: Vec<Vec<f64>>,
}

/// Sonde des boucles virtuelles (etat de mesure porte par `Sim`, rendu dans `SimOutput`).
#[derive(Debug, Clone, PartialEq)]
pub struct LoopProbe {
    pub specs: Vec<LoopSpec>,
    /// [serie][rang] : longueur (m), voies, stockage du reseau simule.
    pub len_m: Vec<Vec<f64>>,
    pub lanes: Vec<Vec<u32>>,
    pub storage: Vec<Vec<usize>>,
    /// [serie][d] : distance effective (ramenee a la chaine) et rang de l'arete qui la porte.
    pub d_eff_m: Vec<Vec<f64>>,
    pub d_rang: Vec<Vec<usize>>,
    pub jam_m: f64,
    pub hours: Vec<LoopHour>,
    /// Aretes sondees (indices denses, sans doublon) ; position dans ce tableau par (serie, rang).
    pub edges: Vec<usize>,
    slot: Vec<Vec<usize>>,
}

impl LoopProbe {
    pub fn new(
        specs: Vec<LoopSpec>,
        net: &Network,
        consts: &EdgeConsts,
        jam_m: f64,
    ) -> Result<Self> {
        if !(jam_m.is_finite() && jam_m > 0.0) {
            return invalid("boucles : jam_spacing_m invalide");
        }
        let mut edges = Vec::new();
        let mut pos: HashMap<usize, usize> = HashMap::new();
        let (mut len_m, mut lanes, mut storage) = (Vec::new(), Vec::new(), Vec::new());
        let (mut d_eff_m, mut d_rang, mut slot) = (Vec::new(), Vec::new(), Vec::new());
        for s in &specs {
            if s.chain.is_empty() || s.d_m.is_empty() {
                return invalid(format!("boucles, serie {} : chaine ou d vide", s.serie));
            }
            if s.chain.iter().any(|&e| e >= net.edges.len()) {
                return invalid(format!("boucles, serie {} : arete hors reseau", s.serie));
            }
            let l: Vec<f64> = s.chain.iter().map(|&e| net.edges[e].length_m).collect();
            let total: f64 = l.iter().sum();
            let mut de = Vec::new();
            let mut dr = Vec::new();
            for &d in &s.d_m {
                let x = d.min(total);
                let mut cum = 0.0;
                let mut r = l.len() - 1;
                for (j, lj) in l.iter().enumerate() {
                    if x <= cum + lj {
                        r = j;
                        break;
                    }
                    cum += lj;
                }
                de.push(x);
                dr.push(r);
            }
            slot.push(
                s.chain
                    .iter()
                    .map(|&e| {
                        *pos.entry(e).or_insert_with(|| {
                            edges.push(e);
                            edges.len() - 1
                        })
                    })
                    .collect(),
            );
            lanes.push(s.chain.iter().map(|&e| net.edges[e].lanes).collect());
            storage.push(s.chain.iter().map(|&e| consts.storage[e]).collect());
            len_m.push(l);
            d_eff_m.push(de);
            d_rang.push(dr);
        }
        Ok(Self {
            specs,
            len_m,
            lanes,
            storage,
            d_eff_m,
            d_rang,
            jam_m,
            hours: Vec::new(),
            edges,
            slot,
        })
    }

    /// Enregistre un pas de `dt` secondes dans l'heure `h` ; `stopped[k]`, `queue_len[k]` :
    /// vehicules a l'arret et en file de l'arete `self.edges[k]`.
    pub(crate) fn record(&mut self, h: usize, dt: f64, stopped: &[usize], queue_len: &[usize]) {
        while self.hours.len() <= h {
            self.hours.push(LoopHour {
                above_s: self.specs.iter().map(|s| vec![0.0; s.d_m.len()]).collect(),
                tail_sum_ms: vec![0.0; self.specs.len()],
                tail_max_m: vec![0.0; self.specs.len()],
                stop_sum_vs: self
                    .specs
                    .iter()
                    .map(|s| vec![0.0; s.chain.len()])
                    .collect(),
                stop_max: self
                    .specs
                    .iter()
                    .map(|s| vec![0.0; s.chain.len()])
                    .collect(),
                full_s: self
                    .specs
                    .iter()
                    .map(|s| vec![0.0; s.chain.len()])
                    .collect(),
            });
        }
        let hr = &mut self.hours[h];
        let mut st = Vec::new();
        let mut full = Vec::new();
        for (i, slots) in self.slot.iter().enumerate() {
            st.clear();
            full.clear();
            for (j, &k) in slots.iter().enumerate() {
                let n = stopped[k];
                let f = queue_len[k] >= self.storage[i][j];
                st.push(n);
                full.push(f);
                let per_lane = n as f64 / f64::from(self.lanes[i][j].max(1));
                hr.stop_sum_vs[i][j] += per_lane * dt;
                hr.stop_max[i][j] = hr.stop_max[i][j].max(per_lane);
                if f {
                    hr.full_s[i][j] += dt;
                }
            }
            let x = queue_tail_m(&self.len_m[i], &self.lanes[i], &st, &full, self.jam_m);
            hr.tail_sum_ms[i] += x * dt;
            hr.tail_max_m[i] = hr.tail_max_m[i].max(x);
            for (a, &d) in hr.above_s[i].iter_mut().zip(&self.d_eff_m[i]) {
                if x >= d {
                    *a += dt;
                }
            }
        }
    }
}

/// Tables de sortie : (1) une ligne par (graine, serie, d, heure) ; (2) une ligne par (graine,
/// serie, rang, heure). Ordre : graine (ordre de `outs`), heure, serie (ordre du fichier), d ou
/// rang. Sorties sans sonde ignorees.
pub fn loops_batches(net: &Network, outs: &[SimOutput]) -> Result<(RecordBatch, RecordBatch)> {
    let mut a_seed = Vec::new();
    let mut a_serie: Vec<String> = Vec::new();
    let mut a_d = Vec::new();
    let mut a_de = Vec::new();
    let mut a_ram = Vec::new();
    let mut a_hour = Vec::new();
    let mut a_edge = Vec::new();
    let mut a_rang = Vec::new();
    let mut a_flow = Vec::new();
    let mut a_secs = Vec::new();
    let mut a_q = Vec::new();
    let mut a_tm = Vec::new();
    let mut a_tx = Vec::new();
    let mut b_seed = Vec::new();
    let mut b_serie: Vec<String> = Vec::new();
    let mut b_rang = Vec::new();
    let mut b_edge = Vec::new();
    let mut b_hour = Vec::new();
    let mut b_lanes = Vec::new();
    let mut b_stor = Vec::new();
    let mut b_mean = Vec::new();
    let mut b_max = Vec::new();
    let mut b_full = Vec::new();
    for o in outs {
        let Some(p) = &o.loops else { continue };
        for (h, hr) in p.hours.iter().enumerate() {
            let secs = o.hour_seconds.get(h).copied().unwrap_or(0.0);
            let hour = (o.first_hour as usize + h) as i32;
            let frac = |x: f64| if secs > 0.0 { x / secs } else { 0.0 };
            for (i, s) in p.specs.iter().enumerate() {
                for (k, &d) in s.d_m.iter().enumerate() {
                    let r = p.d_rang[i][k];
                    let e = s.chain[r];
                    a_seed.push(o.seed);
                    a_serie.push(s.serie.clone());
                    a_d.push(d);
                    a_de.push(p.d_eff_m[i][k]);
                    a_ram.push(p.d_eff_m[i][k] < d);
                    a_hour.push(hour);
                    a_edge.push(net.edges[e].id);
                    a_rang.push(r as i32);
                    let flow = o
                        .stats
                        .get(h)
                        .and_then(|row| row.get(e))
                        .map_or(0, |x| x.exits);
                    a_flow.push(u64::from(flow));
                    a_secs.push(secs);
                    a_q.push(frac(hr.above_s[i][k]));
                    a_tm.push(frac(hr.tail_sum_ms[i]));
                    a_tx.push(hr.tail_max_m[i]);
                }
                for (j, &e) in s.chain.iter().enumerate() {
                    b_seed.push(o.seed);
                    b_serie.push(s.serie.clone());
                    b_rang.push(j as i32);
                    b_edge.push(net.edges[e].id);
                    b_hour.push(hour);
                    b_lanes.push(p.lanes[i][j] as i32);
                    b_stor.push(p.storage[i][j] as u64);
                    b_mean.push(frac(hr.stop_sum_vs[i][j]));
                    b_max.push(hr.stop_max[i][j]);
                    b_full.push(frac(hr.full_s[i][j]));
                }
            }
        }
    }
    let sa = Arc::new(Schema::new(vec![
        Field::new("seed", DataType::UInt64, false),
        Field::new("serie", DataType::Utf8, false),
        Field::new("d_m", DataType::Float64, false),
        Field::new("d_eff_m", DataType::Float64, false),
        Field::new("d_ramene", DataType::Boolean, false),
        Field::new("hour", DataType::Int32, false),
        Field::new("edge_id_boucle", DataType::Int32, false),
        Field::new("rang_boucle", DataType::Int32, false),
        Field::new("flow_veh", DataType::UInt64, false),
        Field::new("secondes", DataType::Float64, false),
        Field::new("q_file", DataType::Float64, false),
        Field::new("arriere_moy_m", DataType::Float64, false),
        Field::new("arriere_max_m", DataType::Float64, false),
    ]));
    let ca: Vec<ArrayRef> = vec![
        Arc::new(UInt64Array::from(a_seed)),
        Arc::new(StringArray::from(a_serie)),
        Arc::new(Float64Array::from(a_d)),
        Arc::new(Float64Array::from(a_de)),
        Arc::new(BooleanArray::from(a_ram)),
        Arc::new(Int32Array::from(a_hour)),
        Arc::new(Int32Array::from(a_edge)),
        Arc::new(Int32Array::from(a_rang)),
        Arc::new(UInt64Array::from(a_flow)),
        Arc::new(Float64Array::from(a_secs)),
        Arc::new(Float64Array::from(a_q)),
        Arc::new(Float64Array::from(a_tm)),
        Arc::new(Float64Array::from(a_tx)),
    ];
    let sb = Arc::new(Schema::new(vec![
        Field::new("seed", DataType::UInt64, false),
        Field::new("serie", DataType::Utf8, false),
        Field::new("rang", DataType::Int32, false),
        Field::new("edge_id", DataType::Int32, false),
        Field::new("hour", DataType::Int32, false),
        Field::new("lanes", DataType::Int32, false),
        Field::new("storage", DataType::UInt64, false),
        Field::new("n_arret_moy_voie", DataType::Float64, false),
        Field::new("n_arret_max_voie", DataType::Float64, false),
        Field::new("part_pleine", DataType::Float64, false),
    ]));
    let cb: Vec<ArrayRef> = vec![
        Arc::new(UInt64Array::from(b_seed)),
        Arc::new(StringArray::from(b_serie)),
        Arc::new(Int32Array::from(b_rang)),
        Arc::new(Int32Array::from(b_edge)),
        Arc::new(Int32Array::from(b_hour)),
        Arc::new(Int32Array::from(b_lanes)),
        Arc::new(UInt64Array::from(b_stor)),
        Arc::new(Float64Array::from(b_mean)),
        Arc::new(Float64Array::from(b_max)),
        Arc::new(Float64Array::from(b_full)),
    ];
    Ok((RecordBatch::try_new(sa, ca)?, RecordBatch::try_new(sb, cb)?))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn arriere_de_file_prolonge_seulement_si_aval_plein() {
        let l = [100.0, 60.0, 200.0];
        let v = [1, 2, 1];
        // Aval non plein : la file amont (5 a l'arret sur le rang 1) n'est pas comptee.
        assert_eq!(
            queue_tail_m(&l, &v, &[4, 5, 9], &[false, false, false], 7.5),
            30.0
        );
        // Aval plein : rang 0 compte pour L_0, puis 5 x 7,5 / 2 sur le rang 1.
        assert_eq!(
            queue_tail_m(&l, &v, &[13, 5, 9], &[true, false, false], 7.5),
            118.75
        );
        // Deux aretes pleines : L_0 + L_1 + 9 x 7,5.
        assert_eq!(
            queue_tail_m(&l, &v, &[13, 16, 9], &[true, true, false], 7.5),
            227.5
        );
        // Toute la chaine pleine : longueur de la chaine.
        assert_eq!(
            queue_tail_m(&l, &v, &[13, 16, 26], &[true, true, true], 7.5),
            360.0
        );
        // Plafond a L_j sur l'arete non pleine (vehicule coince en surnombre exclu ici).
        assert_eq!(
            queue_tail_m(&l, &v, &[20, 0, 0], &[false, false, false], 7.5),
            100.0
        );
        assert_eq!(
            queue_tail_m(&l, &v, &[0, 9, 9], &[false, false, false], 7.5),
            0.0
        );
    }

    #[test]
    fn kb_fluide_et_plafond() {
        let jam = 7.5;
        let le = 5.5;
        assert!((loop_occupancy_kb(0.0, 360.0, 2.0, 0.66, le, jam) - 0.05 * 0.66).abs() < 1e-15);
        assert_eq!(loop_occupancy_kb(1.0, 360.0, 2.0, 0.66, le, jam), le / jam);
        // Plafond atteint par le terme fluide.
        assert_eq!(loop_occupancy_kb(0.0, 1.0e6, 1.0, 10.0, le, jam), le / jam);
    }
}
