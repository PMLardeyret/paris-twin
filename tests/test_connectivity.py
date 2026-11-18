"""Connexité du réseau : graphe synthétique et sorties réelles (V1.2 correctif)."""

import numpy as np
import polars as pl
import pytest
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

from pipeline import connectivity

PROC = connectivity.PROC


def graph():
    # SCC : 0 <-> 1 <-> 2 ; 3 = source de bordure -> 0 ; 1 -> 4 = puits de bordure ;
    # 5 <-> 6 poche intérieure ; 7 -> 0 source intérieure ; 1 -> 8 puits intérieur ;
    # 9 <-> 10 poche touchant la bordure (10 bordure).
    pairs = [(0, 1), (1, 0), (1, 2), (2, 1), (3, 0), (1, 4), (5, 6), (6, 5), (7, 0), (1, 8)]
    pairs += [(9, 10), (10, 9)]
    nodes = pl.DataFrame(
        {"node_id": list(range(11)), "bordure": [i in (3, 4, 10) for i in range(11)]}
    )
    edges = pl.DataFrame(
        {
            "u": [p[0] for p in pairs],
            "v": [p[1] for p in pairs],
            "highway": ["residential"] * len(pairs),
            "peripherique": [False] * len(pairs),
        }
    )
    portes = pl.DataFrame({"porte_id": [0, 1], "node_ids": [[3, 4], [10]]})
    return nodes, edges, portes


def test_statuts_et_causes_synthetiques():
    nodes, edges, portes = graph()
    n2, e2, p2 = connectivity.annotate_connectivity(nodes, edges, portes)
    st = dict(zip(zip(e2["u"], e2["v"], strict=True), e2["statut_connexite"], strict=True))
    ca = dict(zip(zip(e2["u"], e2["v"], strict=True), e2["cause_connexite"], strict=True))
    assert st[(0, 1)] == st[(2, 1)] == "scc"
    assert st[(3, 0)] == "acces_porte_entrant"
    assert st[(1, 4)] == "acces_porte_sortant"
    assert ca[(7, 0)] == "impasse_amont" and st[(7, 0)] == "exclue"
    assert ca[(1, 8)] == "impasse_aval"
    assert ca[(5, 6)] == ca[(6, 5)] == "poche_interieure"
    assert ca[(9, 10)] == ca[(10, 9)] == "poche_bordure"
    assert e2.height == edges.height  # aucune arête retirée
    assert n2.filter(pl.col("composante_principale")).height == 3
    assert p2["entree_ok"].to_list() == [True, False]
    assert p2["sortie_ok"].to_list() == [True, False]


def test_composante_principale_fortement_connexe_synthetique():
    nodes, edges, _ = graph()
    _n, e2, _p = connectivity.annotate_connectivity(nodes, edges)
    s = e2.filter(pl.col("composante_principale"))
    m = csr_matrix((np.ones(s.height), (s["u"], s["v"])), shape=(11, 11))
    sub = sorted(set(s["u"]) | set(s["v"]))
    k, _ = connected_components(m[sub][:, sub], directed=True, connection="strong")
    assert k == 1


# ---- sorties réelles (sautés si data/processed absent)

REAL = (PROC / "network_paris.parquet").exists()
needs_data = pytest.mark.skipif(not REAL, reason="data/processed absent")


@needs_data
def test_reel_composante_fortement_connexe_et_rien_d_exclu_en_silence():
    e = pl.read_parquet(PROC / "network_paris.parquet")
    n = pl.read_parquet(PROC / "network_nodes.parquet")
    assert e["edge_id"].n_unique() == e.height
    assert set(e["statut_connexite"]) <= {
        "scc",
        "acces_porte_entrant",
        "acces_porte_sortant",
        "exclue",
    }
    ex = e.filter(pl.col("statut_connexite") == "exclue")
    assert ex["cause_connexite"].null_count() == 0  # chaque exclusion a une cause
    assert e.filter(pl.col("statut_connexite") != "exclue")["cause_connexite"].null_count() == (
        e.height - ex.height
    )
    assert (
        e.filter(pl.col("composante_principale")).height == (e["statut_connexite"] == "scc").sum()
    )
    s = e.filter(pl.col("composante_principale"))
    N = n.height
    m = csr_matrix((np.ones(s.height), (s["u"], s["v"])), shape=(N, N))
    sub = sorted(set(s["u"]) | set(s["v"]))
    k, _ = connected_components(m[sub][:, sub], directed=True, connection="strong")
    assert k == 1
    # la plus grande SCC du graphe complet est bien celle-là
    full = csr_matrix((np.ones(e.height), (e["u"], e["v"])), shape=(N, N))
    _k, lab = connected_components(full, directed=True, connection="strong")
    assert int(np.bincount(lab).max()) == len(sub)


@needs_data
def test_reel_peripherique_dans_la_composante_et_portes():
    e = pl.read_parquet(PROC / "network_paris.parquet")
    p = pl.read_parquet(PROC / "portes.parquet")
    per = e.filter(pl.col("peripherique"))
    assert per.height > 0
    assert per["composante_principale"].all()
    assert p.height == 39
    # toute porte hors composante est signalée par un drapeau, jamais ignorée
    assert {"entree_ok", "sortie_ok"} <= set(p.columns)
    assert (p["entree_ok"] & p["sortie_ok"]).sum() >= 34
