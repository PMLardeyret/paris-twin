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
    """B1 : les runs de test n'écrasent pas les stats ; le parquet livré correspond aux stats."""
    if not (dp.OUT.exists() and dp.STATS.exists()):
        pytest.skip("demande livrée absente")
    st = json.loads(dp.STATS.read_text(encoding="utf-8"))
    assert st["statut"] == "provisoire"
    meta = pq.read_metadata(dp.OUT)
    assert meta.num_rows == st["trips_day_final"]
    assert meta.metadata[b"seed"] == str(st["seed"]).encode()
    assert st["seed"] == dp.SEED, (
        "stats écrasées par un run de test (graine différente de la livrée)"
    )


def test_build_chemin_de_test_n_ecrit_pas_les_stats(runs):
    d = runs[4]
    assert (d / "a.parquet").exists()
    if dp.STATS.exists():
        # un run de test (graine 7 ou 8) ne doit jamais se retrouver dans le fichier livré
        assert json.loads(dp.STATS.read_text(encoding="utf-8"))["seed"] not in (7, 8)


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


def test_garde_fou_splits(tmp_path):
    """B2 : fichier absent = pas de restriction ; présent = jours et stations de calage seulement."""
    from pipeline import splits_guard as sg

    days = [dt.date(2025, 1, 8), dt.date(2025, 1, 9), dt.date(2025, 1, 14)]
    absent = tmp_path / "absent.json"
    assert sg.calage_scope(absent) is None
    assert sg.restrict_days(days, absent) == days
    assert sg.restrict_stations([1, 2, 3], absent) == [1, 2, 3]
    f = tmp_path / "s.json"
    f.write_text(
        json.dumps(
            {
                "jours": {"calage": ["2025-01-08", "2025-01-14"], "validation": ["2025-01-09"]},
                "stations": {"plis": {"0": ["1", "2"], "1": ["3"]}, "plis_tenus_a_l_ecart": ["1"]},
            }
        ),
        encoding="utf-8",
    )
    assert sg.restrict_days(days, f) == [days[0], days[2]]
    assert sg.restrict_stations([1, 2, 3], f) == [1, 2]
    f.write_text(
        json.dumps(
            {
                "jours": {"calage": ["2025-01-08"]},
                "stations": {"plis": {}, "plis_tenus_a_l_ecart": "choix PM"},
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(TypeError):
        sg.calage_scope(f)


def _split_file(tmp_path, **over):
    d = {
        "jours": {
            "calage": ["2025-01-08", "2025-01-14"],
            "validation": ["2025-01-09"],
            "reserve": [],
        },
        "stations": {"plis": {"0": ["1", "2"], "1": ["3"]}, "plis_tenus_a_l_ecart": ["1"]},
    }
    d.update(over)
    f = tmp_path / "s.json"
    f.write_text(json.dumps(d), encoding="utf-8")
    return f


def test_garde_fou_erreurs_explicites(tmp_path):
    from pipeline import splits_guard as sg

    bad_stations = {"plis": {"0": ["1"], "1": ["2"]}}
    with pytest.raises(ValueError, match="vide"):
        sg.calage_scope(
            _split_file(tmp_path, stations={**bad_stations, "plis_tenus_a_l_ecart": []})
        )
    with pytest.raises(ValueError, match="inconnu"):
        sg.calage_scope(
            _split_file(tmp_path, stations={**bad_stations, "plis_tenus_a_l_ecart": ["9"]})
        )
    with pytest.raises(ValueError, match="jours"):
        sg.calage_scope(
            _split_file(tmp_path, jours={"calage": ["2025-01-08"], "validation": ["2025-01-08"]})
        )
    with pytest.raises(ValueError, match="plis"):
        sg.calage_scope(
            _split_file(
                tmp_path,
                stations={"plis": {"0": ["1"], "1": ["1"]}, "plis_tenus_a_l_ecart": ["1"]},
            )
        )


def test_hash_et_refus_d_artefact_contamine(tmp_path):
    from pipeline import splits_guard as sg

    absent = tmp_path / "absent.json"
    assert sg.provenance(absent)["splits_sha256"] is None
    assert "contaminé" in sg.provenance(absent)["etiquette_splits"]
    sg.check_artifact({"splits_sha256": None}, absent)  # pas de split : rien à refuser
    f = _split_file(tmp_path)
    h = sg.splits_hash(f)
    assert sg.provenance(f)["splits_sha256"] == h
    sg.check_artifact({"splits_sha256": h}, f)
    with pytest.raises(ValueError):
        sg.check_artifact({"splits_sha256": None}, f)  # construit sans split
    with pytest.raises(ValueError):
        sg.check_artifact({"splits_sha256": "0" * 64}, f)  # autre split
    st = tmp_path / "stats.json"
    with pytest.raises(ValueError, match="absentes"):
        sg.check_demand_artifact(st, f)
    st.write_text(json.dumps({"splits_sha256": h}), encoding="utf-8")
    sg.check_demand_artifact(st, f)


def test_build_passe_par_le_garde_fou(runs, tmp_path, monkeypatch):
    """La construction n'utilise que les jours/stations de calage quand un split existe."""
    from pipeline import splits_guard as sg

    se = pl.read_parquet(PROC / "sensor_edges.parquet")
    ids = sorted(
        se.filter(
            pl.col("usable") & pl.col("iu_ac").is_not_null() & (pl.col("kind") != "multimodal")
        )["iu_ac"]
        .unique()
        .cast(pl.Int64)
        .to_list()
    )
    jours = [d.isoformat() for d in dp.jours_retenus()]
    half = len(ids) // 2
    f = _split_file(
        tmp_path,
        jours={"calage": jours[:30], "validation": jours[30:50], "reserve": jours[50:]},
        stations={
            "plis": {"0": [str(i) for i in ids[:half]], "1": [str(i) for i in ids[half:]]},
            "plis_tenus_a_l_ecart": ["1"],
        },
    )
    monkeypatch.setattr(sg, "SPLITS", f)
    # rôles K3 datés d'un autre split : refus
    with pytest.raises(ValueError, match="autre split"):
        dp.build(seed=9, out=tmp_path / "g.parquet", log=lambda *_: None)
    monkeypatch.setattr(dp, "check_artifact", lambda *_: None)  # split synthétique
    _, st = dp.build(seed=9, out=tmp_path / "g.parquet", log=lambda *_: None)
    assert st["jours_retenus"] == 30
    assert st["stations_profil"] <= half
    assert st["splits_sha256"] == sg.splits_hash(f)
    assert st["splits_json_present"] is True


def test_stats_livrees_portent_l_etiquette():
    if not dp.STATS.exists():
        pytest.skip("stats livrées absentes")
    st = json.loads(dp.STATS.read_text(encoding="utf-8"))
    assert "splits_sha256" in st and "etiquette_splits" in st


def test_stations_demande_sans_jumelles_ni_tenues(tmp_path):
    """ADR-010 point 15 : ni tenue, ni jumelle K3 d'une tenue, ni ligne non `usable` (doublon)."""
    f = tmp_path / "s.json"
    f.write_text(
        json.dumps(
            {
                "jours": {"calage": ["2025-01-08"]},
                "stations": {"plis": {"0": [1, 2, 4], "1": [3]}, "plis_tenus_a_l_ecart": [1]},
            }
        ),
        encoding="utf-8",
    )
    paires = tmp_path / "p.parquet"
    pl.DataFrame({"a": [2], "b": [3]}).write_parquet(paires)
    se = pl.DataFrame(
        {
            "iu_ac": [1, 2, 3, 4],
            "edge_id": [10, 20, 30, 40],
            "kind": ["permanent"] * 4,
            "usable": [True, True, True, False],
        }
    )
    use, stations, n = dp.stations_demande(se, paires, f)
    assert stations == [1] and n == 1 and use["edge_id"].to_list() == [10]


def test_stats_portent_le_hash_des_trajets(runs):
    *_, stats, d = runs
    assert stats["trips_sha256"] == dp._sha256(d / "c.parquet")
    assert stats["capteurs"] == "sensor_edges_v4.parquet"
