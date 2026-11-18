"""Tests de pipeline/web_export.py (données synthétiques, aucun fichier du dépôt requis)."""

import base64
import datetime as dt
import json

import numpy as np
import polars as pl

from pipeline import calib_report as cr
from pipeline import web_export as we


def _net():
    return pl.DataFrame(
        {
            "edge_id": [1, 0],
            "highway": ["primary_link", None],
            "lanes": [2, None],
            "peripherique": [False, True],
            "geom_xy": [
                json.dumps([[100.04, 200.0], [110.0, 205.5]]),
                json.dumps([[100.0, 200.0], [101.0, 201.0]]),
            ],
        }
    )


def test_hw_class():
    assert we.hw_class("motorway_link") == 0
    assert we.hw_class("residential") == 5
    assert we.hw_class(None) == 5


def test_edges_payload_sorted_decimetres():
    p, ids = we.edges_payload(_net())
    assert ids == [0, 1]
    assert p["origin"] == [100.0, 200.0]
    assert p["edges"][0] == [0, 1, [0, 0, 10, 10]]  # périphérique -> classe 0, lanes None -> 1
    assert p["edges"][1][0] == 2 and p["edges"][1][2][:2] == [0, 0]


def _sim():
    rows = []
    for seed, o in ((1, 0.2), (2, 0.4)):
        for e in (0, 1):
            for h in (0, 1, 2):
                rows.append(
                    (
                        e,
                        h,
                        seed,
                        10 * (e + 1),
                        o if e == 0 else 3.0,
                    )
                )
    return pl.DataFrame(
        rows, schema=["edge_id", "hour", "seed", "flow_veh", "occupancy"], orient="row"
    )


def test_state_bytes_layout_and_nodata():
    sim = _sim().filter(~((pl.col("edge_id") == 1) & (pl.col("hour") == 2)))
    b = np.frombuffer(we.state_bytes(sim, [0, 1], [1, 2]), dtype=np.uint8).reshape(2, 2)
    assert b[0, 0] == round(0.3 * we.QMAX)  # moyenne des graines
    assert b[0, 1] == we.QMAX  # occupation > 1 écrêtée
    assert b[1, 1] == we.NODATA  # absent
    assert len(we.state_bytes(sim, [0, 1, 7], [1])) == 3  # arête sans donnée


def test_sectors_and_junctions():
    s = pl.DataFrame(
        {
            "rang": [1],
            "x_min": [1.0],
            "y_min": [2.0],
            "stations": [3],
            "carrefours": [4],
            "voies_principales": ["A"],
        }
    )
    assert we.sectors_payload(s)[0]["w"] == 1500.0
    ix = pl.DataFrame({"x": [1.234], "y": [5.0], "signal_osm": [True]})
    assert we.junctions_payload(ix) == [[1.2, 5.0, 1]]


def test_write_js(tmp_path):
    n = we.write_js(tmp_path / "a.js", "X", {"a": "é"})
    assert (tmp_path / "a.js").read_text(encoding="utf-8").startswith('window.X={"a":"é"}')
    assert n > 0


def test_export_end_to_end(tmp_path, monkeypatch):
    proc = tmp_path / "proc"
    proc.mkdir()
    net = _net().sort("edge_id")
    net.write_parquet(proc / "network.parquet")
    sensors = pl.DataFrame(
        {
            "iu_ac": [10, 10, None],
            "edge_id": [0, 1, 0],
            "usable": [True, True, True],
            "lat": [48.85, 48.85, 48.85],
            "lon": [2.35, 2.35, 2.35],
            "libelle": ["St A", "St A", "multi"],
        }
    )
    sensors.write_parquet(proc / "sensors.parquet")
    pl.DataFrame(
        {
            "rang": [1],
            "x_min": [1.0],
            "y_min": [2.0],
            "stations": [3],
            "carrefours": [4],
            "voies_principales": ["A"],
        }
    ).write_parquet(proc / "secteurs_candidats.parquet")
    pl.DataFrame({"x": [1.0], "y": [2.0], "signal_osm": [False]}).write_parquet(
        proc / "intersections.parquet"
    )
    day = dt.date(2025, 3, 4)
    counts = pl.DataFrame(
        {
            "iu_ac": pl.Series([10, 10], dtype=pl.Int32),
            "t_start_local": [dt.datetime(2025, 3, 4, 1), dt.datetime(2025, 3, 4, 2)],
            "q": pl.Series([100.0, 50.0], dtype=pl.Float32),
            "k": pl.Series([5.0, 5.0], dtype=pl.Float32),
            "usable": [True, True],
        }
    )
    counts.write_parquet(proc / "counts.parquet")
    run = tmp_path / "run.parquet"
    _sim().write_parquet(run)
    monkeypatch.setattr(cr, "NETWORK", proc / "network.parquet")
    monkeypatch.setattr(cr, "SENSORS", proc / "sensors.parquet")
    monkeypatch.setattr(we, "PROC", proc)
    monkeypatch.setattr(we, "jours_retenus", lambda y: [day])
    out = tmp_path / "web" / "data"
    r = we.export(run, out, proc / "counts.parquet")
    assert r["hours"] == [1, 2] and r["n_sensors"] == 1 and r["n_edges"] == 2
    meta = json.loads((out / "meta.js").read_text(encoding="utf-8")[len("window.TWIN_META=") : -2])
    assert (
        meta["label"].startswith("demande PROVISOIRE")
        and meta["junctions_label"] == "reconstructed"
    )
    sens = json.loads(
        (out / "sensors.js").read_text(encoding="utf-8")[len("window.TWIN_SENSORS=") : -2]
    )
    assert sens[0]["c"] == [100.0, 50.0] and sens[0]["m"][0] == 15.0
    js = (out / "state.js").read_text()
    assert base64.b64decode(js[len('window.TWIN_STATE="') : -3]) == (out / "state.bin").read_bytes()
    assert (out / "state.bin").stat().st_size == 2 * 2


def test_main(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(we, "export", lambda run, out: {"ok": True})
    we.main(["--run", str(tmp_path / "r.parquet"), "--out", str(tmp_path)])
    assert '"ok": true' in capsys.readouterr().out

