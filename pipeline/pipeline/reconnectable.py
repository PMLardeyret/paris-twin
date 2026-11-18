"""Arêtes exclues reconnectables par l'extérieur du tampon (V1.2 correctif, diagnostic, rien n'est modifié).

Graphe OSM NON coupé (tous les ways de interim/osm_ways.pkl, sens `oneway` comme network._oneway) ;
une arête exclue est « reconnectable » si ses deux nœuds (osm_id) sont dans la SCC du périphérique.
Usage : uv run python -m pipeline.reconnectable   (écrit data/processed/reconnectable.json)
"""

import collections
import itertools
import json
import pickle

import numpy as np
import polars as pl
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

from pipeline.connectivity import PROC
from pipeline.network import _oneway


def reconnectable(ways, nodes: pl.DataFrame, edges: pl.DataFrame) -> pl.DataFrame:
    ids: dict[int, int] = {}
    a, b = [], []

    def gid(x):
        return ids.setdefault(x, len(ids))

    for w in ways:
        ow, nd = _oneway(w["tags"]), w["nodes"]
        for p, q in itertools.pairwise(nd):
            if ow >= 0:
                a.append(gid(p)), b.append(gid(q))
            if ow <= 0:
                a.append(gid(q)), b.append(gid(p))
    m = len(ids)
    _k, lab = connected_components(
        csr_matrix((np.ones(len(a)), (a, b)), shape=(m, m)), directed=True, connection="strong"
    )
    osm = nodes["osm_id"].to_numpy()
    per = edges.filter(pl.col("peripherique"))
    ref = collections.Counter(
        lab[ids[osm[x]]] for x in per["u"].to_list() if osm[x] in ids
    ).most_common(1)[0][0]
    ex = edges.filter(pl.col("statut_connexite") == "exclue")
    ok = [
        osm[x] in ids and osm[y] in ids and lab[ids[osm[x]]] == ref and lab[ids[osm[y]]] == ref
        for x, y in zip(ex["u"].to_list(), ex["v"].to_list(), strict=True)
    ]
    return ex.filter(pl.Series(ok, dtype=pl.Boolean))


def main():
    ways, _s, _p = pickle.loads((PROC / "interim" / "osm_ways.pkl").read_bytes())
    nodes = pl.read_parquet(PROC / "network_nodes.parquet")
    edges = pl.read_parquet(PROC / "network_paris.parquet")
    r = reconnectable(ways, nodes, edges)
    d = {
        "exclues": int((edges["statut_connexite"] == "exclue").sum()),
        "reconnectables_par_l_exterieur": r.height,
        "par_cause": dict(collections.Counter(r["cause_connexite"])),
    }
    (PROC / "reconnectable.json").write_text(json.dumps(d, indent=1))
    print(json.dumps(d, indent=1))


if __name__ == "__main__":
    main()
