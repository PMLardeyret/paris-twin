"""Suite de la fiche secteur : distances K3, groupes 200 m du pool intérieur. Charge fiche_secteur_1.py."""

import runpy
from pathlib import Path

import numpy as np
import polars as pl
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

g = runpy.run_path(str(Path(__file__).with_name("fiche_secteur_1.py")))
pts, cross, se, net, ids, cal, inner, st_edges, emap, uv, pr = (
    g[k]
    for k in (
        "pts",
        "cross",
        "se",
        "net",
        "ids",
        "cal",
        "inner",
        "st_edges",
        "emap",
        "uv",
        "pr",
    )
)
# cross K3 pairs distances
pxy = dict(
    zip(
        pts["iu_ac"].cast(pl.Int64).to_list(),
        zip(pts["x"].to_list(), pts["y"].to_list()),
    )
)
dd = []
for a, b in cross.select("a", "b").iter_rows():
    if a in pxy and b in pxy:
        dd.append(np.hypot(pxy[a][0] - pxy[b][0], pxy[a][1] - pxy[b][1]))
dd = np.array(dd)
print(
    "K3 cross pairs dist (m) n",
    len(dd),
    "min/med/max",
    dd.min().round(),
    np.median(dd).round(),
    dd.max().round(),
    "<=200m",
    (dd <= 200).sum(),
    "<=500",
    (dd <= 500).sum(),
)
ent = set(
    se.filter(
        pl.col("edge_id").is_in(
            list(set(net.filter(~pl.col("u_in") & pl.col("v_in"))["edge_id"].to_list()))
        )
    )["iu_ac"]
    .cast(pl.Int64)
    .to_list()
)
pool = [s for s in ids if s not in ent]
print("pool interieur (44 - entrees)", len(pool), "dont calage", len(set(pool) & cal))
pix = {s: i for i, s in enumerate(pool)}
m = len(pool)


def groups(dmax):
    R, C = [], []
    for a, b in inner.select("a", "b").iter_rows():
        if a in pix and b in pix:
            R.append(pix[a])
            C.append(pix[b])
    xy, st = [], []
    for s in pool:
        for e in st_edges[s]:
            xy.append(emap[e])
            st.append(pix[s])
    if dmax > 0:
        for i, j in cKDTree(np.array(xy)).query_pairs(dmax):
            R.append(st[i])
            C.append(st[j])
    pk = {}
    for s in pool:
        for e in st_edges[s]:
            pk.setdefault(uv[e], []).append(pix[s])
    for k, l in pk.items():
        for t in l + pk.get((k[1], k[0]), []):
            R.append(l[0])
            C.append(t)
    ng, lab = connected_components(
        coo_matrix((np.ones(len(R)), (R, C)), shape=(m, m)), directed=False
    )
    return ng, sorted(np.bincount(lab).tolist(), reverse=True)


for d in (0, 50, 100, 150, 200):
    print("dist", d, groups(d))
# groupes 200 m du pool : distance mini aux aretes des stations d'entree ; K3 avec entree
ng, lab = None, None
R, C = [], []
for a, b in inner.select("a", "b").iter_rows():
    if a in pix and b in pix:
        R.append(pix[a])
        C.append(pix[b])
xy, st = [], []
for s in pool:
    for e in st_edges[s]:
        xy.append(emap[e])
        st.append(pix[s])
for i, j in cKDTree(np.array(xy)).query_pairs(200.0):
    R.append(st[i])
    C.append(st[j])
ng, lab = connected_components(coo_matrix((np.ones(len(R)), (R, C)), shape=(m, m)), directed=False)
ent_edges = se.filter(pl.col("iu_ac").cast(pl.Int64).is_in(list(ent)))["edge_id"].to_list()
et = cKDTree(np.array([emap[e] for e in ent_edges]))
for gi in range(ng):
    mem = [pool[k] for k in range(m) if lab[k] == gi]
    d = min(et.query(emap[e])[0] for s in mem for e in st_edges[s])
    print(
        "groupe taille",
        len(mem),
        "dist mini a une arete d'entree observee (m)",
        round(d),
    )
k3e = pr.filter(
    (pl.col("a").is_in(list(ent)) & pl.col("b").is_in(pool))
    | (pl.col("b").is_in(list(ent)) & pl.col("a").is_in(pool))
)
print("paires K3 entree-pool", k3e.height)
