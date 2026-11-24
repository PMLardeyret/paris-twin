from pathlib import Path

import polars as pl

P = str(Path(__file__).resolve().parents[1] / "data" / "processed") + "/"
X0, Y0, W = 652500.0, 6862750.0, 1500.0
net = pl.read_parquet(P + "network_paris_v12c_v3.parquet")
t = pl.read_parquet(P + "intersections_v12c.parquet")
inw = lambda x, y: (x >= X0) & (x < X0 + W) & (y >= Y0) & (y < Y0 + W)
tw = t.filter(inw(t["x"].to_numpy(), t["y"].to_numpy()))
print(
    "v12c in window nodes",
    tw.height,
    "intersection_id uniques",
    tw["intersection_id"].n_unique(),
)


def nodes(name, src):
    s = net.filter(pl.col("name") == name)
    return (set(s["u"].to_list()) | set(s["v"].to_list())) & set(src["node_id"].to_list())


M = nodes("Boulevard de Magenta", tw)
F = nodes("Rue du Faubourg Saint-Martin", tw)
S = nodes("Boulevard de Strasbourg", tw)
Pm = nodes("Avenue Parmentier", tw)
print(
    "Magenta",
    len(M),
    "FbgStM",
    len(F),
    "union",
    len(M | F),
    "Magenta+Strasbourg",
    len(M | S),
    "Magenta+Parmentier",
    len(M | Pm),
)
Mall = nodes("Boulevard de Magenta", t)
print("Magenta Paris entier", len(Mall))
print("M|F|S", len(M | F | S))

s = net.filter(pl.col("name") == "Boulevard de Magenta")
print(
    "Magenta longueur totale (m, somme aretes)",
    round(s["length_m"].sum()),
    "aretes",
    s.height,
    s["oneway"].value_counts().to_dicts(),
)
