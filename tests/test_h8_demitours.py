"""Analyse H8 (tools/h8_demitours.py) : lecture du resume CLI et du journal des anneaux."""

import importlib.util
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("h8_demitours", ROOT / "tools" / "h8_demitours.py")
h8 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(h8)


def _network(path: Path) -> Path:
    # 0: a->b, 1: b->a (inverse de 0), 2: b->c, 3: c->a (pas d'inverse)
    pq.write_table(
        pa.table({"edge_id": [0, 1, 2, 3], "u": [10, 11, 11, 12], "v": [11, 10, 12, 10]}), path
    )
    return path


def _heure(h, releves, amax, edie, en_cours):
    return {
        "hour": h,
        "releves_anneau": releves,
        "anneau_max": amax,
        "edie_kmh": edie,
        "en_cours_fin": en_cours,
    }


def _run(seed, edie8):
    return {
        "seed": seed,
        "criteria": {
            "injectes_cumules": 1000,
            "en_cours_fin": 40 + seed,
            "coinces_cumules": 10 * seed,
            "heures": [
                _heure(6, 99, 99, 1.0, 1),
                _heure(7, 1, 3, 10.0, 200 + seed),
                _heure(8, 2, 5, edie8, 300),
                _heure(9, 3, 4, 7.0, 100),
            ],
        },
    }


def test_reverse_pairs(tmp_path):
    rev = h8.reverse_pairs(_network(tmp_path / "n.parquet"))
    assert rev == {(0, 1), (1, 0)}


def test_bout_en_bout(tmp_path):
    net = _network(tmp_path / "n.parquet")
    d = tmp_path / "run"
    d.mkdir()
    (d / "summary.json").write_text(json.dumps([_run(1, 8.0), _run(2, 9.0)]), encoding="utf-8")
    rows = ["seed,iteration,t_s,ring,size,edge_id"]
    # graine 1, simulation finale, 8 h : anneau {0,1} (demi-tour) et anneau {2,3}
    rows += [
        "1,final,28800,0,2,0",
        "1,final,28800,0,2,1",
        "1,final,28800,1,2,2",
        "1,final,28800,1,2,3",
    ]
    # hors fenetre ou hors simulation finale : ignores
    rows += ["1,final,21600,0,2,0", "1,final,21600,0,2,1", "1,3,28800,0,2,0", "1,3,28800,0,2,1"]
    # graine 2 : un anneau sans demi-tour en 9 h
    rows += ["2,final,33000,0,2,2", "2,final,33000,0,2,3"]
    (d / "rings.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    out = tmp_path / "o.json"
    res = h8.main(["--network", str(net), "--out", str(out), "--run", f"x={d}"])
    assert json.loads(out.read_text(encoding="utf-8")) == res
    g1, g2 = res["x"]["par_graine"]
    assert g1["releves_anneau_h8"] == 2 and g1["anneau_max_h7_9"] == 5
    assert g1["en_route_8h"] == 201 and g1["en_route_fin"] == 41
    assert g1["coinces_pct"] == 1.0
    assert (g1["anneaux_h7_9"], g1["anneaux_avec_demi_tour_h7_9"]) == (2, 1)
    assert (g2["anneaux_h7_9"], g2["anneaux_avec_demi_tour_h7_9"]) == (1, 0)
    e = res["x"]["resume"]["edie_h8_kmh"]
    assert (e["moyenne"], e["min"], e["max"], e["n"]) == (8.5, 8.0, 9.0, 2)


def test_sans_journal_anneaux(tmp_path):
    net = _network(tmp_path / "n.parquet")
    d = tmp_path / "run"
    d.mkdir()
    (d / "summary.json").write_text(json.dumps([_run(1, 8.0)]), encoding="utf-8")
    res = h8.main(["--network", str(net), "--out", str(tmp_path / "o.json"), "--run", f"x={d}"])
    assert "anneaux_h7_9" not in res["x"]["par_graine"][0]
