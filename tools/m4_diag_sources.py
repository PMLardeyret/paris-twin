"""Diagnostic M4 v2 : charge statique par source (aller, retour, interne) et par heure sur les stations
de calage proches / eloignees des portes ; lit demand/provisional_v1.7_v2.parquet. Jours et stations de
calage seulement (splits_guard). Usage : uv run --project pipeline python tools/m4_diag_sources.py"""

import importlib.util
import sys
from pathlib import Path

import polars as pl

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "pipeline"))
spec = importlib.util.spec_from_file_location("m4", R / "tools/m4_demande_v17.py")
m4 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m4)
dp, sg = m4.dp, m4.splits_guard
P = R / "data/processed"
edges = pl.read_parquet(P / m4.NETWORK)
nodes = pl.read_parquet(P / "network_nodes.parquet")
portes = pl.read_parquet(P / "portes.parquet")
g = dp.Graph(edges)
ne = int(edges["edge_id"].max()) + 1
days = sg.restrict_days(dp.jours_retenus())
se = pl.read_parquet(P / "sensor_edges_v2.parquet")
perm = se.filter((pl.col("kind") == "permanent") & pl.col("usable") & pl.col("iu_ac").is_not_null())
st = sg.restrict_stations(perm["iu_ac"].unique().to_list())
obs = m4.observe_horaire(P / "counts.parquet", st, days)
far = m4.stations_eloignees(se, edges, nodes, portes, st)
far = far.filter(pl.col("iu_ac").is_in(obs["iu_ac"].to_list()))
al = (
    perm.select(pl.col("iu_ac").cast(pl.Int64), "edge_id")
    .unique()
    .filter(pl.col("iu_ac").is_in(st) & pl.col("iu_ac").is_in(obs["iu_ac"].to_list()))
)
near = al.filter(~pl.col("iu_ac").is_in(far["iu_ac"].to_list()))
t = pl.read_parquet(R / "demand/provisional_v1.7_v2.parquet")
print("near", near["iu_ac"].n_unique(), "far", far["iu_ac"].n_unique())
for src in (m4.SOURCE_ALLER, m4.SOURCE_RETOUR, m4.SOURCE_INT):
    l = m4.load_horaire(g, t.filter(pl.col("source") == src), ne)
    for nm, s in (("near", near), ("far", far)):
        sub = s.filter(
            pl.col("iu_ac").is_in(sorted(set(s["iu_ac"].to_list()) & set(obs["iu_ac"].to_list())))
        )
        v = [m4.pred_stations(l[h], sub)["pred"].sum() for h in range(24)]
        print(src[-12:], nm, [round(x / 1000) for x in v])
o = [
    obs.filter((pl.col("h") == h) & pl.col("iu_ac").is_in(near["iu_ac"].to_list()))["q"].sum()
    for h in range(24)
]
print("obs near", [round(x / 1000) for x in o])
