//! Lecture Parquet generique (colonnes converties au type voulu).

use crate::error::{invalid, Result};
use arrow::array::{Array, ArrayRef, BooleanArray, Float64Array, Int64Array, StringArray};
use arrow::datatypes::DataType;
use arrow::record_batch::RecordBatch;
use parquet::arrow::arrow_reader::ParquetRecordBatchReaderBuilder;
use std::fs::File;
use std::path::Path;

/// Lit tous les lots d'un fichier Parquet.
pub fn read_parquet(path: &Path) -> Result<Vec<RecordBatch>> {
    let f = File::open(path)?;
    let reader = ParquetRecordBatchReaderBuilder::try_new(f)?.build()?;
    let mut out = Vec::new();
    for b in reader {
        out.push(b?);
    }
    Ok(out)
}

fn column(batch: &RecordBatch, name: &str, ty: &DataType) -> Result<ArrayRef> {
    match batch.column_by_name(name) {
        Some(c) => Ok(arrow::compute::cast(c, ty)?),
        None => invalid(format!("colonne absente : {name}")),
    }
}

/// Colonne entiere (convertie en i64).
pub fn col_i64(batches: &[RecordBatch], name: &str) -> Result<Vec<Option<i64>>> {
    let mut out = Vec::new();
    for b in batches {
        let a = column(b, name, &DataType::Int64)?;
        match a.as_any().downcast_ref::<Int64Array>() {
            Some(x) => out.extend(x.iter()),
            None => return invalid(format!("colonne {name} : conversion i64")),
        }
    }
    Ok(out)
}

/// Colonne reelle (convertie en f64).
pub fn col_f64(batches: &[RecordBatch], name: &str) -> Result<Vec<Option<f64>>> {
    let mut out = Vec::new();
    for b in batches {
        let a = column(b, name, &DataType::Float64)?;
        match a.as_any().downcast_ref::<Float64Array>() {
            Some(x) => out.extend(x.iter()),
            None => return invalid(format!("colonne {name} : conversion f64")),
        }
    }
    Ok(out)
}

/// Colonne texte (convertie en Utf8 ; un entier devient sa representation decimale).
pub fn col_str(batches: &[RecordBatch], name: &str) -> Result<Vec<Option<String>>> {
    let mut out = Vec::new();
    for b in batches {
        let a = column(b, name, &DataType::Utf8)?;
        match a.as_any().downcast_ref::<StringArray>() {
            Some(x) => out.extend(x.iter().map(|s| s.map(str::to_string))),
            None => return invalid(format!("colonne {name} : conversion texte")),
        }
    }
    Ok(out)
}

/// Colonne booleenne.
pub fn col_bool(batches: &[RecordBatch], name: &str) -> Result<Vec<Option<bool>>> {
    let mut out = Vec::new();
    for b in batches {
        let a = column(b, name, &DataType::Boolean)?;
        match a.as_any().downcast_ref::<BooleanArray>() {
            Some(x) => out.extend(x.iter()),
            None => return invalid(format!("colonne {name} : conversion booleen")),
        }
    }
    Ok(out)
}

/// Exige une valeur non nulle.
pub fn req<T>(v: Option<T>, name: &str, row: usize) -> Result<T> {
    match v {
        Some(x) => Ok(x),
        None => invalid(format!("valeur nulle : {name}, ligne {row}")),
    }
}
