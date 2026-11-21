"""Carrefours à feux (V1.2) : inventaire de la Ville regroupé, rattaché au graphe.

Usage : uv run python -m pipeline.intersections

1. inventaire `data/raw/feux/signalisation-tricolore.csv` : lignes « Feux Tricolores » et « de Façade »
   (une ligne = une lampe, dont des répétiteurs piétons : non séparables, comptés tels quels) ;
2. un point par ouvrage (X/Y Lambert 93) ;
3. DBSCAN 30 m (min_samples=1, chaînage possible : étendue max rapportée) ;
4. nœud du graphe le plus proche du centre du groupe, parmi les nœuds à >= 3 voisins distincts ou à feu OSM
   (repli : tout nœud intérieur) ; groupes tombant sur le même nœud fusionnés en un carrefour ;
5. V1.2c : un groupe dont le centre est à plus de 50 m du nœud retenu est rattaché de nouveau d'après
   ses ouvrages (nœud candidat couvrant le plus d'ouvrages à <= 50 m, puis nœud à feu OSM, puis le
   plus proche ; 2e niveau `noeud_interne` : tout nœud intérieur, ex. feu de traversée à mi-tronçon) ;
   sinon il reste `loin`, marqué `rattachement = loin_non_corrige` (jamais forcé) ;
6. rapprochement avec les nœuds `traffic_signals` d'OSM (`rapproche_osm`) ;
7. feux éteints en zone 30 : « non fait » (deux versions de l'inventaire comparées, identiques :
   aucune information sur les feux éteints, voir docs/reports/V1_2c_v1.md).
Sortie : data/processed/intersections_v12c.parquet (V1.2c ; l'original intersections.parquet n'est jamais écrasé). Attribut `secteur` VIDE.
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


def reattach_far(groupes, cen_groupe, cand_tiers, node_ids, dist, far_m=FAR_M):
    """V1.2c : nouveau rattachement des groupes dont le centre est à plus de `far_m` du nœud.

    `cand_tiers` : liste ordonnée de (nom, ids, xy, feu, arbre). Pour chaque groupe lointain, on
    prend le premier niveau où un nœud est à <= far_m d'au moins un ouvrage ; dans ce niveau, le
    nœud est choisi par (nombre d'ouvrages à <= far_m, feu OSM, distance moyenne, id). Aucun
    niveau : inchangé, `loin_non_corrige` (jamais forcé). La distance devient celle du plus proche
    ouvrage pour les groupes corrigés. Retourne (node_ids, dist, rattachement).
    """
    node_ids, dist = node_ids.copy(), dist.copy()
    pts_by = {
        g: p.select("x", "y").to_numpy()
        for (g,), p in groupes.partition_by("groupe", as_dict=True).items()
    }
    how = np.full(len(cen_groupe), "centroide", dtype=object)
    for i, g in enumerate(cen_groupe):
        if dist[i] <= far_m:
            continue
        pts = pts_by[g]
        how[i] = "loin_non_corrige"
        for nom, ids, xy, feu, tree in cand_tiers:
            cand = sorted({c for lst in tree.query_ball_point(pts, far_m) for c in lst})
            if not cand:
                continue
            best, key = None, None
            for c in cand:
                d = np.hypot(*(pts - xy[c]).T)
                k = (-int((d <= far_m).sum()), 0 if feu[c] else 1, float(d.mean()), int(ids[c]))
                if key is None or k < key:
                    best, key = c, k
            node_ids[i] = ids[best]
            dist[i] = float(np.hypot(*(pts - xy[best]).T).min())
            how[i] = nom
            break
    return node_ids, dist, how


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
    dist_centre = dist.copy()
    node_ids = cand["node_id"].to_numpy()[idx]
    tiers = [
        ("ouvrage", cand["node_id"].to_numpy(), cand.select("x", "y").to_numpy(),
         cand["signal_osm"].to_numpy(), tree),
        ("noeud_interne", inner["node_id"].to_numpy(), inner.select("x", "y").to_numpy(),
         inner["signal_osm"].to_numpy(), cKDTree(inner.select("x", "y").to_numpy())),
    ]  # fmt: skip
    node_ids, dist, how = reattach_far(groupes, cen["groupe"].to_list(), tiers, node_ids, dist)
    # étendue de chaque groupe (chaînage DBSCAN)
    ext = []
    for g in cen["groupe"]:
        p = groupes.filter(pl.col("groupe") == g).select("x", "y").to_numpy()
        ext.append(float(np.hypot(*(p - p.mean(axis=0)).T).max()) * 2 if len(p) > 1 else 0.0)
    cen = cen.with_columns(
        pl.Series("node_id", node_ids, dtype=pl.Int32),
        pl.Series("dist_noeud_m", dist),
        pl.Series("dist_centroide_avant_m", dist_centre),
        pl.Series("rattachement", how, dtype=pl.Utf8),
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
            pl.col("dist_centroide_avant_m").max(),
            pl.when(pl.col("rattachement") == "loin_non_corrige")
            .then(pl.lit(3))
            .when(pl.col("rattachement") == "noeud_interne")
            .then(pl.lit(2))
            .when(pl.col("rattachement") == "ouvrage")
            .then(pl.lit(1))
            .otherwise(pl.lit(0))
            .max()
            .alias("_r"),
            pl.col("etendue_m").max(),
        )
        .sort("node_id")
    )
    inter = inter.join(nodes.select("node_id", "osm_id", pl.col("signal_osm")), on="node_id")
    inter = inter.with_columns(
        pl.int_range(pl.len(), dtype=pl.Int32).alias("intersection_id"),
        (pl.col("dist_noeud_m") > FAR_M).alias("loin"),
        (pl.col("dist_centroide_avant_m") > FAR_M).alias("loin_avant_v12c"),
        pl.col("_r")
        .replace_strict({0: "centroide", 1: "ouvrage", 2: "noeud_interne", 3: "loin_non_corrige"})
        .alias("rattachement"),
        pl.lit("non fait").alias("eteint_zone30"),
        pl.lit(None, dtype=pl.Utf8).alias("secteur"),
    ).drop("_r")
    return inter


def rapproche_osm(ouvrages: pl.DataFrame, nodes: pl.DataFrame, inter: pl.DataFrame, r_m=FAR_M):
    """Nœuds OSM `traffic_signals` face à l'inventaire de la Ville : pour chacun, distance au
    plus proche ouvrage et carrefour de l'inventaire correspondant (nœud identique, sinon
    carrefour du plus proche ouvrage non calculé : None). Retourne le tableau par nœud OSM."""
    from scipy.spatial import cKDTree

    sig = nodes.filter(pl.col("signal_osm"))
    d, _ = cKDTree(ouvrages.select("x", "y").to_numpy()).query(sig.select("x", "y").to_numpy())
    on_inter = sig["node_id"].is_in(inter["node_id"].to_list())
    return sig.select("node_id", "osm_id", "x", "y", "bordure").with_columns(
        pl.Series("dist_ouvrage_m", d),
        pl.Series("sur_carrefour_ville", on_inter),
        pl.Series("ouvrage_a_moins_de_50m", d <= r_m),
    )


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
    inter.drop("ouvrages", strict=False).write_parquet(a.out_dir / "intersections_v12c.parquet")
    rap = rapproche_osm(ouvrages, nodes, inter)
    rap.write_parquet(a.out_dir / "feux_osm_evesa_v12c.parquet")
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
        "loin_avant_v12c": int(inter["loin_avant_v12c"].sum()),
        "rattachement": {k: int(v) for k, v in inter["rattachement"].value_counts().iter_rows()},
        "osm_signal_ouvrage_50m": int(rap["ouvrage_a_moins_de_50m"].sum()),
        "osm_signal_sans_ouvrage_50m": int((~rap["ouvrage_a_moins_de_50m"]).sum()),
        "osm_signal_sur_carrefour_ville": int(rap["sur_carrefour_ville"].sum()),
        "carrefours_sans_signal_osm": int((~inter["signal_osm"]).sum()),
    }
    (a.out_dir / "intersections_stats_v12c.json").write_text(json.dumps(stats, indent=1))
    print(json.dumps(stats, indent=1))


if __name__ == "__main__":
    main()
