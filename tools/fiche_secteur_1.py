"""Fiche secteur ADR-003 (lecture seule). Lancer depuis la racine : uv run python tools/fiche_secteur_1.py."""

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
from pipeline import splits_guard

P = ROOT / "data" / "processed"
X0, Y0, W = 652500.0, 6862750.0, 1500.0


def inwin(x, y):
    return (x >= X0) & (x < X0 + W) & (y >= Y0) & (y < Y0 + W)


net = pl.read_parquet(P / "network_paris_v12c_v3.parquet")
g = [np.asarray(json.loads(s), dtype=float) for s in net["geom_xy"].to_list()]
mx = np.array([a[:, 0].mean() for a in g])
my = np.array([a[:, 1].mean() for a in g])
ux = np.array([a[0, 0] for a in g])
uy = np.array([a[0, 1] for a in g])
vx = np.array([a[-1, 0] for a in g])
vy = np.array([a[-1, 1] for a in g])
net = net.with_columns(
    pl.Series("mx", mx),
    pl.Series("my", my),
    pl.Series("u_in", inwin(ux, uy)),
    pl.Series("v_in", inwin(vx, vy)),
    pl.Series("m_in", inwin(mx, my)),
)
print(
    "aretes milieu dans fenetre",
    net["m_in"].sum(),
    "km",
    net.filter("m_in")["length_m"].sum() / 1000,
)

se_all = pl.read_parquet(P / "sensor_edges_v2.parquet")
se = se_all.filter(
    pl.col("usable") & (pl.col("kind") == "permanent") & pl.col("edge_id").is_not_null()
)
pts = (
    se.join(net.select("edge_id", "mx", "my"), on="edge_id")
    .group_by("station")
    .agg(
        pl.col("mx").mean().alias("x"),
        pl.col("my").mean().alias("y"),
        pl.col("iu_ac").first(),
        pl.col("edge_id"),
        pl.col("observe").all().alias("obs_all"),
        pl.col("observe").any().alias("obs_any"),
        pl.col("k3_exclu").any().alias("k3x"),
        pl.col("libelle").first(),
    )
)
print("stations usable permanentes Paris", pts.height)
w = pts.filter(inwin(pts["x"].to_numpy(), pts["y"].to_numpy()))
print("(a) stations dans fenetre", w.height, "iu_ac uniques", w["iu_ac"].n_unique())
print(
    "    observe all/any",
    w["obs_all"].sum(),
    w["obs_any"].sum(),
    "k3_exclu",
    w["k3x"].sum(),
)
ids = [int(i) for i in w["iu_ac"].to_list()]
# usable v1 (base des plis make_splits)
v1 = pl.read_parquet(P / "sensor_edges.parquet")
v1u = set(
    v1.filter(pl.col("usable") & (pl.col("kind") == "permanent"))["iu_ac"].cast(pl.Int64).to_list()
)
print("    dont usable v1 (base des plis)", sum(i in v1u for i in ids))
# debit
cnt = (
    pl.scan_parquet(P / "counts.parquet")
    .filter(pl.col("iu_ac").is_in(ids) & pl.col("usable") & pl.col("q").is_not_null())
    .group_by("iu_ac")
    .agg(pl.len().alias("n"))
    .collect()
)
print("    avec debit usable (toutes dates)", cnt.height)
cal = set(splits_guard.restrict_stations(ids))
print("(c) calage", len(cal), "hors calage", len(ids) - len(cal))

# (b) K3 : paires de series identiques (jours de calage), toutes stations
pr = pl.read_parquet(P / "doublons_k3_paires.parquet")
sid = set(ids)
inner = pr.filter(pl.col("a").is_in(ids) & pl.col("b").is_in(ids))
cross = pr.filter(pl.col("a").is_in(ids) ^ pl.col("b").is_in(ids))
print(
    "(b) paires K3 internes",
    inner.height,
    "paires vers hors fenetre",
    cross.height,
    "stations fenetre concernees par une paire externe",
    len(sid & (set(cross["a"].to_list()) | set(cross["b"].to_list()))),
)
n = len(ids)
ix = {s: i for i, s in enumerate(ids)}
r, c = [], []
for a, b in inner.select("a", "b").iter_rows():
    r.append(ix[a])
    c.append(ix[b])
nk, labk = connected_components(coo_matrix((np.ones(len(r)), (r, c)), shape=(n, n)), directed=False)
print(
    "    stations independantes apres K3 (groupes K3)",
    nk,
    "taille groupes>1",
    sorted([int(x) for x in np.bincount(labk) if x > 1], reverse=True),
)

# regle 200 m + meme arete + aretes inverses (make_splits), sur le reseau v12c_v3
emap = dict(zip(net["edge_id"].to_list(), zip(mx, my)))
uv = dict(zip(net["edge_id"].to_list(), zip(net["u"].to_list(), net["v"].to_list())))
st_edges = {int(i): [e for e in es] for i, es in zip(w["iu_ac"].to_list(), w["edge_id"].to_list())}
R = list(r)
C = list(c)
P_xy, P_st = [], []
for s, es in st_edges.items():
    for e in es:
        P_xy.append(emap[e])
        P_st.append(ix[s])
tree = cKDTree(np.array(P_xy))
for i, j in tree.query_pairs(200.0):
    R.append(P_st[i])
    C.append(P_st[j])
pair_key = {}
for s, es in st_edges.items():
    for e in es:
        pair_key.setdefault(uv[e], []).append(ix[s])
for (u, v), lst in pair_key.items():
    for t in lst + pair_key.get((v, u), []):
        R.append(lst[0])
        C.append(t)
ng, labg = connected_components(coo_matrix((np.ones(len(R)), (R, C)), shape=(n, n)), directed=False)
sizes = np.bincount(labg)
print(
    "    groupes 200 m + K3 + arete",
    ng,
    "tailles",
    sorted(sizes.tolist(), reverse=True),
)
gcal = [sum(ids[k] in cal for k in range(n) if labg[k] == gidx) for gidx in range(ng)]
pure = sum(1 for gi in range(ng) if gcal[gi] in (0, sizes[gi]))
print(
    "    groupes purs (tout calage ou tout hors calage)",
    pure,
    "/",
    ng,
    "groupes contenant du calage",
    sum(1 for x in gcal if x > 0),
)

# (d) bordure
entry = net.filter(~pl.col("u_in") & pl.col("v_in"))
exitd = net.filter(pl.col("u_in") & ~pl.col("v_in"))
sensed_edges = set(
    se_all.filter(
        pl.col("usable") & (pl.col("kind") == "permanent") & pl.col("edge_id").is_not_null()
    )["edge_id"].to_list()
)
obs_edges = set(
    se_all.filter(pl.col("usable") & (pl.col("kind") == "permanent") & pl.col("observe"))[
        "edge_id"
    ].to_list()
)
for nm, d in (("entree", entry), ("sortie", exitd)):
    d = d.with_columns(pl.col("edge_id").is_in(list(sensed_edges)).alias("st"))
    print(
        f"(d) {nm}: {d.height} aretes, {d['length_m'].sum():.0f} m ;",
        "avec station",
        d["st"].sum(),
        f"{d.filter('st')['length_m'].sum():.0f} m ;",
        "sans",
        (~d["st"]).sum(),
        f"{d.filter(~pl.col('st'))['length_m'].sum():.0f} m",
    )
    print(
        "    par highway",
        d.group_by("highway")
        .agg(pl.len(), pl.col("st").sum().alias("st"))
        .sort("len", descending=True)
        .to_dicts(),
    )
    if nm == "entree":
        print(
            "    axes avec station",
            d.filter("st").group_by("name").agg(pl.len()).sort("len", descending=True).to_dicts(),
        )
        # entrees principales sans station
        big = d.filter(
            ~pl.col("st")
            & pl.col("highway").is_in(
                ["primary", "secondary", "trunk", "primary_link", "secondary_link"]
            )
        )
        print(
            "    entrees primary/secondary sans station",
            big.height,
            big["name"].unique().to_list(),
        )
# stations sur bordure (aretes d'entree ou de sortie), et stations interieures
bedges = set(entry["edge_id"].to_list()) | set(exitd["edge_id"].to_list())
ent_e = set(entry["edge_id"].to_list())
# toutes les stations usable portant une arete de bordure (meme si leur point est hors fenetre)
bst = set(se.filter(pl.col("edge_id").is_in(list(bedges)))["iu_ac"].cast(pl.Int64).to_list())
bst_ent = set(se.filter(pl.col("edge_id").is_in(list(ent_e)))["iu_ac"].cast(pl.Int64).to_list())
print(
    "    stations usable portant une arete de bordure",
    len(bst),
    "dont dans les 44",
    len(bst & sid),
    "| portant une entree",
    len(bst_ent),
    "dont dans les 44",
    len(bst_ent & sid),
)
# distance du point station au bord
dist = np.minimum.reduce(
    [
        w["x"].to_numpy() - X0,
        X0 + W - w["x"].to_numpy(),
        w["y"].to_numpy() - Y0,
        Y0 + W - w["y"].to_numpy(),
    ]
)
for d0 in (100, 150, 200, 250):
    sel = [ids[k] for k in range(n) if dist[k] < d0]
    print(
        f"    stations a < {d0} m du bord",
        len(sel),
        "dont calage",
        sum(s in cal for s in sel),
    )
bs = bst & sid
print(
    "    bordure(arete) dans 44: calage",
    len(bs & cal),
    "hors",
    len(bs - cal),
    "| interieures: calage",
    len((sid - bs) & cal),
    "hors",
    len((sid - bs) - cal),
)
# groupes interieurs
inter = [k for k in range(n) if ids[k] not in bs]
gi_int = {labg[k] for k in inter}
print(
    "    groupes (200 m) contenant au moins une interieure",
    len(gi_int),
    "groupes entierement interieurs",
    sum(1 for gg in gi_int if all(ids[k] not in bs for k in range(n) if labg[k] == gg)),
)

# (e) feux
for f in ("intersections", "intersections_v12c"):
    t = pl.read_parquet(P / f"{f}.parquet")
    tt = t.filter(inwin(t["x"].to_numpy(), t["y"].to_numpy()))
    print(
        f"(e) {f}: {tt.height} carrefours a feux dans fenetre, loin {tt['loin'].sum()}, signal_osm {tt['signal_osm'].sum()}"
    )
t = pl.read_parquet(P / "intersections_v12c.parquet")
tt = t.filter(inwin(t["x"].to_numpy(), t["y"].to_numpy()))
nodes = set(tt["node_id"].to_list())
ne = net.filter(pl.col("name").is_not_null()).select(
    "name", "u", "v", "length_m", "m_in", "highway"
)
rows = []
for name, sub in ne.group_by("name"):
    nn = set(sub["u"].to_list()) | set(sub["v"].to_list())
    k = len(nn & nodes)
    if k >= 4:
        rows.append(
            (
                name[0],
                k,
                sub.filter("m_in")["length_m"].sum() / 2,
                sub["highway"].mode()[0],
            )
        )
for rr in sorted(rows, key=lambda r: -r[1]):
    print("    axe", rr)
# stations sur axes
for ax in (
    "Boulevard de Magenta",
    "Rue du Faubourg Saint-Martin",
    "Avenue Parmentier",
    "Boulevard de Strasbourg",
    "Rue La Fayette",
    "Rue du Faubourg Saint-Denis",
):
    es = set(net.filter(pl.col("name") == ax)["edge_id"].to_list())
    s_ax = set(
        w.explode("edge_id")
        .filter(pl.col("edge_id").is_in(list(es)))["iu_ac"]
        .cast(pl.Int64)
        .to_list()
    )
    print("    stations sur", ax, len(s_ax))
