//! Sorties Parquet : une ligne par (arete, heure, graine).
//!
//! Colonnes : `edge_id` (i32), `hour` (i32, heure locale), `seed` (u64), `flow_veh` (u32,
//! vehicules sortis dans l'heure), `occupancy` (f64, occupation de boucle virtuelle, comparable
//! aux capteurs : voir [`loop_occupancy`]), `storage_fill` (f64, remplissage du stock :
//! vehicule-secondes dans la limite du stockage / (stockage x secondes simulees de l'heure),
//! dans [0, 1]), `overflow_veh_s` (f64,
//! vehicule-secondes au-dela du stockage, regle du vehicule coince, au plus un vehicule par
//! arete), `speed_kmh` (f64, vitesse moyenne d'espace des vehicules sortis, nulle
//! si aucun), `lost_time_s` (f64, somme des temps perdus), `stuck` (u32, regle du vehicule coince),
//! `rotations_au_rouge` (u32, rotations d'interblocage au rouge declenchees depuis l'arete ; la somme
//! par graine est le compteur du run). N1 : `rotations_cycle` (regle du cycle bloque) n'est PAS une
//! colonne (schema inchange) ; il est publie par arete-heure dans `SimOutput::stats`, par run et
//! par heure dans le resume JSON (`SimSummary`) et dans la sortie console du CLI.

use crate::error::Result;
use crate::network::{EdgeConsts, Network};
use crate::sim::{EdgeHour, SimOutput};
use arrow::array::{ArrayRef, Float64Array, Int32Array, UInt32Array, UInt64Array};
use arrow::datatypes::{DataType, Field, Schema};
use arrow::record_batch::RecordBatch;
use parquet::arrow::ArrowWriter;
use parquet::basic::Compression;
use parquet::file::properties::WriterProperties;
use std::io::Write;
use std::sync::Arc;

/// Occupation de boucle virtuelle de l'arete `e` sur une heure de `secs` secondes simulees :
/// debit par voie x longueur effective de boucle / vitesse moyenne d'espace, definitions
/// generalisees d'Edie (q = distance parcourue / (L x T), v = distance / temps), soit
/// longueur effective x vehicule-secondes / (longueur x voies x T). Nulle si l'arete est vide.
pub fn loop_occupancy(
    net: &Network,
    consts: &EdgeConsts,
    e: usize,
    s: &EdgeHour,
    secs: f64,
) -> f64 {
    let edge = &net.edges[e];
    consts.occupancy_eff_length_m * s.veh_time_s / (edge.length_m * f64::from(edge.lanes) * secs)
}

/// Remplissage du stock de l'arete `e` (vehicule-secondes dans la limite du stockage).
pub fn storage_fill(consts: &EdgeConsts, e: usize, s: &EdgeHour, secs: f64) -> f64 {
    (s.veh_time_s - s.overflow_veh_s) / (consts.storage[e] as f64 * secs)
}

/// Table des sorties pour une ou plusieurs graines (ordre : graine, heure, arete).
pub fn to_record_batch(
    net: &Network,
    consts: &EdgeConsts,
    outs: &[SimOutput],
) -> Result<RecordBatch> {
    let mut edge_id = Vec::new();
    let mut hour = Vec::new();
    let mut seed = Vec::new();
    let mut flow = Vec::new();
    let mut occ = Vec::new();
    let mut fill = Vec::new();
    let mut over = Vec::new();
    let mut speed = Vec::new();
    let mut lost = Vec::new();
    let mut stuck = Vec::new();
    let mut rot = Vec::new();
    for o in outs {
        for (h, row) in o.stats.iter().enumerate() {
            let secs = o.hour_seconds[h];
            for (e, s) in row.iter().enumerate() {
                edge_id.push(net.edges[e].id);
                hour.push((o.first_hour as usize + h) as i32);
                seed.push(o.seed);
                flow.push(s.exits);
                occ.push(loop_occupancy(net, consts, e, s, secs));
                fill.push(storage_fill(consts, e, s, secs));
                over.push(s.overflow_veh_s);
                speed.push(if s.exits > 0 && s.time_on_edge_s > 0.0 {
                    Some(net.edges[e].length_m * f64::from(s.exits) / s.time_on_edge_s * 3.6)
                } else {
                    None
                });
                lost.push(s.lost_s);
                stuck.push(s.stuck);
                rot.push(s.rotations_au_rouge);
            }
        }
    }
    let schema = Arc::new(Schema::new(vec![
        Field::new("edge_id", DataType::Int32, false),
        Field::new("hour", DataType::Int32, false),
        Field::new("seed", DataType::UInt64, false),
        Field::new("flow_veh", DataType::UInt32, false),
        Field::new("occupancy", DataType::Float64, false),
        Field::new("storage_fill", DataType::Float64, false),
        Field::new("overflow_veh_s", DataType::Float64, false),
        Field::new("speed_kmh", DataType::Float64, true),
        Field::new("lost_time_s", DataType::Float64, false),
        Field::new("stuck", DataType::UInt32, false),
        Field::new("rotations_au_rouge", DataType::UInt32, false),
    ]));
    let cols: Vec<ArrayRef> = vec![
        Arc::new(Int32Array::from(edge_id)),
        Arc::new(Int32Array::from(hour)),
        Arc::new(UInt64Array::from(seed)),
        Arc::new(UInt32Array::from(flow)),
        Arc::new(Float64Array::from(occ)),
        Arc::new(Float64Array::from(fill)),
        Arc::new(Float64Array::from(over)),
        Arc::new(Float64Array::from(speed)),
        Arc::new(Float64Array::from(lost)),
        Arc::new(UInt32Array::from(stuck)),
        Arc::new(UInt32Array::from(rot)),
    ];
    Ok(RecordBatch::try_new(schema, cols)?)
}

/// Ecrit une table en Parquet (Snappy) dans un flux.
pub fn write_parquet<W: Write + Send>(w: W, batch: &RecordBatch) -> Result<()> {
    let props = WriterProperties::builder()
        .set_compression(Compression::SNAPPY)
        .build();
    let mut writer = ArrowWriter::try_new(w, batch.schema(), Some(props))?;
    writer.write(batch)?;
    writer.close()?;
    Ok(())
}

/// Octets Parquet des sorties (test de determinisme).
pub fn parquet_bytes(net: &Network, consts: &EdgeConsts, outs: &[SimOutput]) -> Result<Vec<u8>> {
    let batch = to_record_batch(net, consts, outs)?;
    let mut buf = Vec::new();
    write_parquet(&mut buf, &batch)?;
    Ok(buf)
}
