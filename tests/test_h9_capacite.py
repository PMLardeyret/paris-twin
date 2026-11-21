"""Audit H9 (tools/h9_capacite.py) : capacite moteur reproduite, couloir, doublons, garde split."""

import datetime as dt
import importlib.util
import math
from pathlib import Path

import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("h9_capacite", ROOT / "tools" / "h9_capacite.py")
h9 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(h9)

SIG = {
    "yellow_s": 3.0,
    "all_red_s": 2.0,
    "lost_time_per_phase_s": 4.0,
    "min_green_s": 7.0,
    "cycle_min_s": 50.0,
    "cycle_max_s": 90.0,
    "design_flow_ratio": {"primary": 0.35, "secondary": 0.30, "default": 0.15},
}


def _cross(hw_ew="primary", hw_ns="secondary", with_ns=True):
    # noeud 0 au centre ; 1 ouest, 2 est, 3 sud ; aretes entrantes vers 0
    nodes = pl.DataFrame(
        {"node_id": [0, 1, 2, 3], "x": [0.0, -100.0, 100.0, 0.0], "y": [0.0, 0.0, 0.0, -100.0]}
    )
    u, v, hw, lanes, name = [1, 2], [0, 0], [hw_ew, hw_ew], [2, 2], ["A", "A"]
    if with_ns:
        u, v, hw, lanes, name = u + [3], v + [0], hw + [hw_ns], lanes + [1], name + ["B"]
    net = pl.DataFrame(
        {
            "edge_id": list(range(len(u))),
            "u": u,
            "v": v,
            "highway": hw,
            "lanes": lanes,
            "name": name,
            "length_m": [100.0] * len(u),
        }
    )
    return net, nodes, pl.DataFrame({"node_id": [0]})


def test_webster_deux_phases_valeurs_a_la_main():
    net, nodes, inter = _cross()
    gr = h9.green_ratios(net, nodes, inter, SIG)
    # Y = 0,65 ; C0 = (1,5 x 8 + 5) / 0,35 = 48,6 -> borne 50 s ; vert effectif total 42 s
    g_ew = 42 * 0.35 / 0.65
    g_ns = 42 * 0.30 / 0.65
    assert math.isclose(gr["gc"][0], g_ew / 50.0, rel_tol=1e-12)
    assert math.isclose(gr["gc"][1], g_ew / 50.0, rel_tol=1e-12)
    assert math.isclose(gr["gc"][2], g_ns / 50.0, rel_tol=1e-12)
    assert math.isclose(gr["plan"][0][1], 50.0)


def test_phase_pietonne_vert_minimal():
    net, nodes, inter = _cross(hw_ew="secondary", with_ns=False)
    gr = h9.green_ratios(net, nodes, inter, SIG)
    # phase vide : 7 s de vert ; phase servie : 50 - 10 - 7 = 33 s affiches, 34 s effectifs
    assert math.isclose(gr["gc"][0], 34.0 / 50.0, rel_tol=1e-12)


def test_link_ramene_a_la_classe_mere_et_defaut():
    d = SIG["design_flow_ratio"]
    assert h9.design_y(d, "primary_link") == 0.35
    assert h9.design_y(d, "residential") == 0.15


def test_couloir_premier_feu_aval_meme_nom():
    # 5 -> 6 -> 7 (feu en 7) sur la rue A ; 6 -> 8 rue B
    nodes = pl.DataFrame(
        {"node_id": [5, 6, 7, 8], "x": [0.0, 100.0, 200.0, 100.0], "y": [0.0, 0.0, 0.0, 100.0]}
    )
    net = pl.DataFrame(
        {
            "u": [5, 6, 6],
            "v": [6, 7, 8],
            "name": ["A", "A", "B"],
            "length_m": [100.0, 100.0, 100.0],
        }
    )
    first = h9.corridor_caps(net, nodes, [1800.0, 756.0, 900.0], [False, True, False])
    assert first(0) == (1, 100.0)
    assert first(1) == (1, 0.0)
    assert first(2)[0] is None


def test_doublons_series_identiques():
    t = [dt.datetime(2025, 1, 7, 0) + dt.timedelta(hours=i) for i in range(600)]
    q = [100.0 + i for i in range(600)]
    obs = pl.LazyFrame(
        {
            "iu_ac": [1] * 600 + [2] * 600 + [3] * 600,
            "t": t * 3,
            "q": q + q + [v + 1 for v in q],
        }
    )
    assert h9.duplicate_groups(obs) == {1: 1, 2: 1}


def test_refus_sans_split():
    # conftest : fichier de split absent -> l'audit refuse (sinon tout serait vu)
    with pytest.raises(SystemExit):
        h9.scope()


def test_bout_en_bout_sans_fuite(tmp_path, monkeypatch):
    """main() sur un jeu jouet : seuls jours et stations de calage entrent (valeurs piegees)."""
    import json

    from pipeline import splits_guard as sg

    split = tmp_path / "split.json"
    split.write_text(
        json.dumps(
            {
                "jours": {"calage": ["2025-01-07", "2025-01-08"], "validation": ["2025-01-09"]},
                "stations": {"plis": {"a": [1], "b": [2]}, "plis_tenus_a_l_ecart": ["b"]},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(sg, "SPLITS", split)
    net, nodes, inter = _cross()
    geom = ["[[-100, 0], [0, 0]]", "[[100, 0], [0, 0]]", "[[0, -100], [0, 0]]"]
    net = net.with_columns(
        edge_id=pl.col("edge_id").cast(pl.Int32),
        geom_xy=pl.Series(geom),
        lanes_source=pl.Series(["osm", "osm", "default"]),
        oneway=pl.Series([True, True, True]),
        secteur=pl.Series([None, None, None], dtype=pl.String),
    )
    p = {k: tmp_path / f"{k}.parquet" for k in ("net", "nodes", "inter", "sens", "counts")}
    net.write_parquet(p["net"])
    nodes.write_parquet(p["nodes"])
    inter.write_parquet(p["inter"])
    pl.DataFrame(
        {
            "iu_ac": [1, 2],
            "edge_id": pl.Series([2, 0], dtype=pl.Int32),
            "usable": [True, True],
            "observe": [True, True],
            "libelle": ["B_cal", "A_tenue"],
        }
    ).write_parquet(p["sens"])
    rows = []
    for d in (7, 8, 9):
        for h in range(24):
            t = dt.datetime(2025, 1, d, h)
            # station 1 : 100 veh/h les jours de calage, 99 999 le jour de validation (piege)
            rows.append((1, t, 100.0 if d < 9 else 99999.0))
            rows.append((2, t, 99999.0))  # station tenue a l'ecart (piege)
    pl.DataFrame(
        {
            "iu_ac": pl.Series([r[0] for r in rows], dtype=pl.Int32),
            "t_start_local": [r[1] for r in rows],
            "q": pl.Series([r[2] for r in rows], dtype=pl.Float32),
            "usable": [True] * len(rows),
        }
    ).write_parquet(p["counts"])
    par = tmp_path / "params.json"
    par.write_text(
        json.dumps({"supply": {"saturation_flow_vphgpl": 1800.0}, "signals": SIG}),
        encoding="utf-8",
    )
    out = tmp_path / "out"
    monkeypatch.setattr(h9, "ROOT", tmp_path)
    h9.main(
        [
            "--network", str(p["net"]), "--nodes", str(p["nodes"]),
            "--intersections", str(p["inter"]), "--sensors", str(p["sens"]),
            "--counts", str(p["counts"]), "--params", str(par),
            "--out-csv", str(out / "a.csv"), "--out-json", str(out / "a.json"),
            "--out-svg", str(out / "a.svg"),
        ]
    )  # fmt: skip
    tab = pl.read_csv(out / "a.csv")
    assert tab["edge_id"].to_list() == [2]
    assert tab["q_p99"].to_list() == [100.0]
    res = json.loads((out / "a.json").read_text(encoding="utf-8"))
    assert res["perimetre"]["jours_calage"] == 2
    assert res["part_depasse"]["n_depasse_p99"] == 0
    cap = 1800.0 * 1 * (42 * 0.30 / 0.65) / 50.0
    assert math.isclose(tab["cap_vph"][0], cap, rel_tol=1e-9)
    assert (out / "a.svg").read_text(encoding="utf-8").startswith("<svg")
