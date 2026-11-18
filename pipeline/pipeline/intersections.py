"""Carrefours à feux (V1.2) : inventaire de la Ville regroupé, rattaché au graphe.

Usage : uv run python -m pipeline.intersections

1. inventaire `data/raw/feux/signalisation-tricolore.csv` : lignes « Feux Tricolores » et « de Façade »
   (une ligne = une lampe, dont des répétiteurs piétons : non séparables, comptés tels quels) ;
2. un point par ouvrage (X/Y Lambert 93) ;
3. DBSCAN 30 m (min_samples=1, chaînage possible : étendue max rapportée) ;
4. nœud du graphe le plus proche du centre du groupe, parmi les nœuds à >= 3 voisins distincts ou à feu OSM
   (repli : tout nœud intérieur) ; groupes tombant sur le même nœud fusionnés en un carrefour ;
5. feux éteints en zone 30 : « non fait » (une seule version d'inventaire disponible).
Sortie : data/processed/intersections.parquet. Attribut `secteur` VIDE.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[2]
FEUX = ROOT / "data" / "raw" / "feux" / "signalisation-tricolore.csv"
OUT_DIR = ROOT / "data" / "processed"

EPS_M = 30.0  # imposé par le brief V1.2
CATEGORIES = ("Feux Tricolores", "Feux Tricolores de Façade")
FAR_M = 50.0  # choix de travail : au-delà, rattachement marqué `loin`
# colonnes par position (l'en-tête est accentué ; l'encodage varie selon les exports)
COL_OUVRAGE, COL_LAMPE, COL_CATEGORIE, COL_X, COL_Y = 0, 1, 3, 5, 6


def load_ouvrages(path: Path = FEUX) -> tuple[pl.DataFrame, int]:
    """Un point par ouvrage de feux tricolores. Retourne (ouvrages, nb de lampes retenues)."""
    raw = pl.read_csv(path, separator=";", infer_schema_length=0, encoding="utf8-lossy")
    c = raw.columns
    d = raw.select(
        pl.col(c[COL_OUVRAGE]).alias("ouvrage"),
        pl.col(c[COL_LAMPE]).alias("lampe"),
        pl.col(c[COL_CATEGORIE]).alias("categorie"),
        pl.col(c[COL_X]).cast(pl.Float64, strict=False).alias("x"),
        pl.col(c[COL_Y]).cast(pl.Float64, strict=False).alias("y"),
    ).filter(
        pl.col("categorie").is_in(CATEGORIES)
        & pl.col("x").is_not_null()
        & pl.col("y").is_not_null()
    )
    n_lampes = d["lampe"].n_unique()
    o = d.group_by("ouvrage").agg(
        pl.col("x").mean(), pl.col("y").mean(), pl.col("lampe").n_unique().alias("n_lampes")
    )
    return o.sort("ouvrage"), n_lampes


def cluster(ouvrages: pl.DataFrame, eps: float = EPS_M) -> pl.DataFrame:
    from sklearn.cluster import DBSCAN

    pts = ouvrages.select("x", "y").to_numpy()
    lab = DBSCAN(eps=eps, min_samples=1).fit(pts).labels_
    return ouvrages.with_columns(pl.Series("groupe", lab, dtype=pl.Int32))


def attach(groupes: pl.DataFrame, nodes: pl.DataFrame, edges: pl.DataFrame) -> pl.DataFrame:
    """Rattache chaque groupe au nœud le plus proche ; fusionne les groupes d'un même nœud."""
    from scipy.spatial import cKDTree

    und = pl.concat(
        [edges.select("u", "v"), edges.select(pl.col("v").alias("u"), pl.col("u").alias("v"))]
    )
    deg = (
        und.filter(pl.col("u") != pl.col("v"))
        .unique()
        .group_by("u")
        .len()
        .rename({"u": "node_id", "len": "deg"})
    )  # voisins distincts (non orienté)
    nd = nodes.join(deg, on="node_id", how="left").with_columns(pl.col("deg").fill_null(0))
    inner = nd.filter(~pl.col("bordure"))
    cand = inner.filter((pl.col("deg") >= 3) | pl.col("signal_osm"))
    if cand.height == 0:
        cand = inner
    tree = cKDTree(cand.select("x", "y").to_numpy())
    cen = (
        groupes.group_by("groupe")
        .agg(
            pl.col("x").mean(),
            pl.col("y").mean(),
            pl.len().alias("n_ouvrages"),
            pl.col("n_lampes").sum(),
            pl.col("ouvrage").alias("ouvrages"),
        )
        .sort("groupe")
    )
    dist, idx = tree.query(cen.select("x", "y").to_numpy())
    node_ids = cand["node_id"].to_numpy()[idx]
    # étendue de chaque groupe (chaînage DBSCAN)
    ext = []
    for g in cen["groupe"]:
        p = groupes.filter(pl.col("groupe") == g).select("x", "y").to_numpy()
        ext.append(float(np.hypot(*(p - p.mean(axis=0)).T).max()) * 2 if len(p) > 1 else 0.0)
    cen = cen.with_columns(
        pl.Series("node_id", node_ids, dtype=pl.Int32),
        pl.Series("dist_noeud_m", dist),
        pl.Series("etendue_m", ext),
    )
    inter = (
        cen.group_by("node_id")
        .agg(
            pl.col("x").mean(),
            pl.col("y").mean(),
            pl.col("n_ouvrages").sum(),
            pl.col("n_lampes").sum(),
            pl.len().alias("n_groupes"),
            pl.col("dist_noeud_m").max(),
            pl.col("etendue_m").max(),
        )
        .sort("node_id")
    )
    inter = inter.join(nodes.select("node_id", "osm_id", pl.col("signal_osm")), on="node_id")
    inter = inter.with_columns(
        pl.int_range(pl.len(), dtype=pl.Int32).alias("intersection_id"),
        (pl.col("dist_noeud_m") > FAR_M).alias("loin"),
        pl.lit("non fait").alias("eteint_zone30"),
        pl.lit(None, dtype=pl.Utf8).alias("secteur"),
    )
    return inter


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--feux", type=Path, default=FEUX)
    ap.add_argument("--network-dir", type=Path, default=OUT_DIR)
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    a = ap.parse_args(argv)
    nodes = pl.read_parquet(a.network_dir / "network_nodes.parquet")
    edges = pl.read_parquet(a.network_dir / "network_paris.parquet")
    ouvrages, n_lampes = load_ouvrages(a.feux)
    groupes = cluster(ouvrages)
    inter = attach(groupes, nodes, edges)
    a.out_dir.mkdir(parents=True, exist_ok=True)
    inter.drop("ouvrages", strict=False).write_parquet(a.out_dir / "intersections.parquet")
    stats = {
        "lampes": n_lampes,
        "ouvrages": ouvrages.height,
        "groupes_dbscan30": groupes["groupe"].n_unique(),
        "carrefours": inter.height,
        "avec_feu_osm": int(inter["signal_osm"].sum()),
        "loin_plus_50m": int(inter["loin"].sum()),
        "etendue_max_m": float(inter["etendue_m"].max()),
        "etendue_p99_m": float(inter["etendue_m"].quantile(0.99)),
        "dist_noeud_mediane_m": float(inter["dist_noeud_m"].median()),
        "dist_noeud_p95_m": float(inter["dist_noeud_m"].quantile(0.95)),
        "noeuds_osm_signal_total": int(nodes["signal_osm"].sum()),
    }
    (a.out_dir / "intersections_stats.json").write_text(json.dumps(stats, indent=1))
    print(json.dumps(stats, indent=1))


if __name__ == "__main__":
    main()
