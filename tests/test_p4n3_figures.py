"""P4-nuit-3 : figures SVG de l'AG (tools/p4n3_figures.py), sur des sorties fabriquées."""

import importlib.util
import json
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("p4n3_figures", ROOT / "tools" / "p4n3_figures.py")
fg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fg)


def test_figures_portent_leur_etiquette(tmp_path):
    d = tmp_path / "w"
    d.mkdir()
    rows = [
        (c, s / 100, (c - 57) ** 2 + s, (c - 80) ** 2 + s) for c in (50, 60, 70) for s in (40, 50)
    ]
    pl.DataFrame(
        rows, schema=["cycle_s", "share0", "mean_delay_0_s", "mean_delay_1_s"], orient="row"
    ).write_csv(d / "balayage.csv")
    nodes = [
        {"y_total": 0.65, "c0_s": 57.1, "ga_cycle_s": 56.0, "ga_mean_delay_s": 41.0},
        {"y_total": 0.75, "c0_s": 80.0, "ga_cycle_s": 70.0, "ga_mean_delay_s": 140.0},
    ]
    (d / "verdict.json").write_text(json.dumps({"nodes": nodes}))
    pl.DataFrame(
        {"generation": [0, 1, 2], "best": [3.0, 2.0, 1.0], "median": [5.0, 4.0, 2.0]}
    ).write_parquet(d / "run_1.parquet")
    out = tmp_path / "out"
    assert (
        fg.main(
            ["--webster", str(d), "--journal", str(d / "run_1.parquet"), "ETIQ", "--out", str(out)]
        )
        == 0
    )
    w = (out / "webster_retard_cycle.svg").read_text()
    c = (out / "convergence_w.svg").read_text()
    assert w.startswith("<svg") and "carrefours isolés synthétiques" in w and "C0 = 57.1" in w
    assert "ETIQ" in c and c.count("<polyline") == 2
