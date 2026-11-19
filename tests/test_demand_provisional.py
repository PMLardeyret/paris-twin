"""Demande provisoire V1.6 : conservation, composante, déterminisme, graine, étiquette."""

import datetime as dt
import json

import numpy as np
import polars as pl
import pyarrow.parquet as pq
import pytest

from pipeline import demand_provisional as dp

PROC = dp.PROC


def test_ipf_conserve_les_marges():
    rng = np.random.default_rng(1)
    seed = rng.random((6, 5)) + 0.1
    o = np.array([10.0, 20, 0, 5, 15, 30])
    d = np.array([25.0, 15, 10, 20, 10])
    t = dp.ipf(seed, o, d)
    assert np.allclose(t.sum(1), o, atol=1e-6)
    assert np.allclose(t.sum(0), d, atol=1e-6)
    assert t[2].sum() == 0


def test_arrondi_stochastique_determinisme_et_esperance():
    x = np.full(20000, 0.3)
    a = dp.stochastic_round(x, np.random.default_rng(5))
    b = dp.stochastic_round(x, np.random.default_rng(5))
    assert np.array_equal(a, b)
    assert abs(a.mean() - 0.3) < 0.02


def test_jours_retenus():
    j = dp.jours_retenus(2025)
    assert all(d.weekday() in (1, 2, 3) for d in j)
    assert dt.date(2025, 5, 1) not in j  # férié (jeudi)
    assert dt.date(2025, 5, 29) not in j  # Ascension
    assert dt.date(2025, 7, 15) not in j  # vacances d'été
    assert dt.date(2025, 3, 11) in j
    assert 90 < len(j) < 120


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    if not (PROC / "network_nodes.parquet").exists():
        pytest.skip("data/processed absent")  # même règle que test_connectivity (CI sans données)
    d = tmp_path_factory.mktemp("dem")
    a, _ = dp.build(seed=7, out=d / "a.parquet", log=lambda *_: None)
    b, _ = dp.build(seed=7, out=d / "b.parquet", log=lambda *_: None)
    c, stats = dp.build(seed=8, out=d / "c.parquet", log=lambda *_: None)
    return a, b, c, stats, d


def test_determinisme_et_graine(runs):
    a, b, c, _, _ = runs
    assert a.equals(b)
    assert not a.equals(c)


def test_marges_conservees(runs):
    stats = runs[3]
    assert stats["marge_max_ecart_origine"] < 1e-3
    assert stats["marge_max_ecart_destination"] < 1e-3
    assert stats["marge_total_origine"] == pytest.approx(stats["marge_total_destination"])


def test_aucune_od_hors_composante(runs):
    a = runs[0]
    e = pl.read_parquet(PROC / "network_paris.parquet")
    n = pl.read_parquet(PROC / "network_nodes.parquet")
    scc_nodes = set(n.filter(pl.col("composante_principale"))["node_id"].to_list())
    ok_o = set(
        e.filter(pl.col("statut_connexite").is_in(["scc", "acces_porte_entrant"]))["u"].to_list()
    )
    ok_d = set(
        e.filter(pl.col("statut_connexite").is_in(["scc", "acces_porte_sortant"]))["v"].to_list()
    )
    assert set(a["origin"].to_list()) <= ok_o
    assert set(a["destination"].to_list()) <= ok_d
    arr = a.filter(pl.col("origin_zone").str.starts_with("A"))
    assert set(arr["origin"].to_list()) <= scc_nodes
    arr = a.filter(pl.col("dest_zone").str.starts_with("A"))
    assert set(arr["destination"].to_list()) <= scc_nodes


def test_portes_par_sens(runs):
    a = runs[0]
    p = pl.read_parquet(PROC / "portes.parquet")
    bad_in = p.filter(~pl.col("entree_ok"))["porte_id"].to_list()
    bad_out = p.filter(~pl.col("sortie_ok"))["porte_id"].to_list()
    assert not set(a["origin_zone"]) & {f"P{i:02d}" for i in bad_in}
    assert not set(a["dest_zone"]) & {f"P{i:02d}" for i in bad_out}


def test_etiquette_provisoire(runs):
    a, _, _, _, d = runs
    assert set(a["statut"].unique()) == {"provisoire"}
    assert pq.read_metadata(d / "a.parquet").metadata[b"statut"] == b"provisoire"
    assert a["depart_s"].min() >= 0 and a["depart_s"].max() < 86400
    assert set(a["classe"].unique()) == {"car"}


def test_stats_json_present(runs):
    assert json.loads(dp.STATS.read_text(encoding="utf-8"))["statut"] == "provisoire"


def test_toutes_od_routables_et_aretes_coherentes(runs):
    """Tous les trajets de la journée ont un chemin orienté (arêtes scc / accès) ; colonnes arête."""
    a = runs[0]
    e = pl.read_parquet(PROC / "network_paris.parquet").sort("edge_id")
    assert dp.count_unroutable(a, e) == {"jour": 0, "8_9h": 0}
    u, v = e["u"].to_numpy(), e["v"].to_numpy()
    assert np.array_equal(u[a["origin_edge"].to_numpy()], a["origin"].to_numpy())
    assert np.array_equal(v[a["destination_edge"].to_numpy()], a["destination"].to_numpy())


def test_count_unroutable_detecte_les_non_routables():
    # 0->1->2 (scc) ; arête 3 : 2->3 exclue ; arête 4 : 5->0 scc mais 5 non atteignable
    e = pl.DataFrame(
        {
            "edge_id": [0, 1, 2, 3, 4],
            "u": [0, 1, 2, 2, 5],
            "v": [1, 2, 0, 3, 0],
            "statut_connexite": ["scc", "scc", "scc", "exclue", "scc"],
        }
    )

    def trips(o, d):
        return pl.DataFrame({"origin_edge": o, "destination_edge": d, "depart_s": [28800] * len(o)})

    assert dp.count_unroutable(trips([0], [1]), e)["jour"] == 0
    assert dp.count_unroutable(trips([0], [3]), e)["jour"] == 1  # destination exclue
    assert dp.count_unroutable(trips([3], [0]), e)["jour"] == 1  # origine exclue
    assert (
        dp.count_unroutable(trips([0], [4]), e)["jour"] == 1
    )  # amont de la destination inatteignable
