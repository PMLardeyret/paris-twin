"""Hausdorff symétrique arc <-> chaîne entière (contrôle de V1.3, plus sévère que l'orienté).

Usage : uv run python -m pipeline.hausdorff_sym
L'appariement n'exige que arc -> chaîne <= 20 m ; ici on exige aussi chaîne -> arc, ce qui
pénalise les chaînes qui dépassent l'arc. Pas d'échantillonnage : 1 m.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

import numpy as np
import polars as pl
import shapely
from shapely.geometry import LineString

from pipeline.matching import HAUSDORFF_MAX_M, PROC, RAW, load_referentiel

STEP_M = 1.0


def _sample(g) -> np.ndarray:
    pts = []
    for part in g.geoms if hasattr(g, "geoms") else [g]:
        n = max(2, int(np.ceil(part.length / STEP_M)) + 1)
        pts += list(shapely.line_interpolate_point(part, np.linspace(0, part.length, n)))
    return shapely.get_coordinates(np.array(pts))


def symmetric_hausdorff(a, c) -> float:
    """max(arc -> chaîne, chaîne -> arc), en mètres, sur échantillonnage à 1 m."""
    h1 = shapely.distance(c, shapely.points(_sample(a))).max()
    h2 = shapely.distance(a, shapely.points(_sample(c))).max()
    return float(max(h1, h2))


def run(edges: Path | None = None, network: Path | None = None, referentiel: Path | None = None):
    se = pl.read_parquet(edges or PROC / "sensor_edges.parquet").filter(
        (pl.col("kind") == "permanent") & pl.col("usable")
    )
    net = pl.read_parquet(network or PROC / "network_paris.parquet", columns=["edge_id", "geom_xy"])
    eg = {e: LineString(json.loads(g)) for e, g in net.iter_rows()}
    ref = load_referentiel(
        referentiel or RAW / "referentiel" / "referentiel-comptages-routiers.csv"
    )
    arcs = dict(zip(ref["iu_ac"].to_list(), ref["geom"].to_list(), strict=True))
    chains = se.group_by("station").agg(pl.col("edge_id").drop_nulls())
    hs = []
    for st, edges_ in chains.iter_rows():
        g = arcs.get(int(st))
        if g is None or not edges_:
            continue
        hs.append(symmetric_hausdorff(g, shapely.union_all([eg[e] for e in edges_])))
    n_ok = sum(h <= HAUSDORFF_MAX_M for h in hs)
    return {"n": len(hs), "ok": n_ok, "part": n_ok / len(hs), "mediane_m": statistics.median(hs)}


if __name__ == "__main__":
    print(json.dumps(run(), indent=1))
