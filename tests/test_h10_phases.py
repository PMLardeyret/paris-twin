"""Audit H10 (tools/h10_phases.py) : branches mal servies, carrefours >= 5 branches, aval d'anneau."""

import importlib.util
import json
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("h10_phases", ROOT / "tools" / "h10_phases.py")
h10 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(h10)

COLS = [
    "node_id",
    "edge_id",
    "highway",
    "lanes",
    "length_m",
    "axis_deg",
    "from_signalized",
    "n_branches",
    "n_phases",
    "n_phases_servies",
    "cycle_s",
    "phase",
    "green_s",
    "eff_green_s",
    "green_share",
]


def _phases():
    # noeud 100 : 5 branches (0..4), la 4 a 8 % de vert ; noeud 200 : 2 branches (5, 6), 6 sans phase.
    rows = [
        (100, 0, 0, 0.45),
        (100, 1, 0, 0.45),
        (100, 2, 1, 0.30),
        (100, 3, 1, 0.30),
        (100, 4, 1, 0.08),
        (200, 5, 0, 0.60),
        (200, 6, None, None),
    ]
    return pl.DataFrame(
        {
            "node_id": [r[0] for r in rows],
            "edge_id": [r[1] for r in rows],
            "highway": ["primary"] * len(rows),
            "lanes": [1] * len(rows),
            "length_m": [50.0] * len(rows),
            "axis_deg": [0.0] * len(rows),
            "from_signalized": [False] * len(rows),
            "n_branches": [5] * 5 + [2] * 2,
            "n_phases": [2] * len(rows),
            "n_phases_servies": [2] * 5 + [1] * 2,
            "cycle_s": [60.0] * len(rows),
            "phase": [r[2] for r in rows],
            "green_s": [None if r[3] is None else 10.0 for r in rows],
            "eff_green_s": [None if r[3] is None else r[3] * 60 for r in rows],
            "green_share": [r[3] for r in rows],
        },
        schema_overrides={"phase": pl.Int64, "green_share": pl.Float64},
    ).select(COLS)


def _net():
    # aretes 10, 11 sortent du noeud 100 ; 12 sort du noeud 200 ; 13 sort du noeud 300 (sans feu)
    return pl.DataFrame(
        {
            "edge_id": [0, 1, 2, 3, 4, 5, 6, 10, 11, 12, 13],
            "u": [1, 2, 3, 4, 5, 6, 7, 100, 100, 200, 300],
            "v": [100, 100, 100, 100, 100, 200, 200, 8, 9, 10, 11],
            "name": ["n"] * 11,
        }
    )


def test_listes_et_part_en_aval():
    rings = [
        {"seed": 1, "t_s": 8 * 3600.0, "edge_id": 10},
        {"seed": 1, "t_s": 8 * 3600.0, "edge_id": 13},
        {"seed": 2, "t_s": 8 * 3600.0, "edge_id": 12},
        {"seed": 2, "t_s": 8 * 3600.0, "edge_id": 4},
    ]
    rows, s = h10.audit(_phases(), rings, _net())
    assert s["branches_sans_phase"] == 1 and s["branches_vert_faible"] == 1
    assert s["branches_mal_servies"] == 2 and s["carrefours_ge5"] == 1
    # anneau = {10, 13, 12, 4} ; en aval d'un noeud mal servi (100 ou 200) : 10, 12 -> 2/4
    assert s["aval_mal_servie_union"] == {"aretes_anneau": 4, "aretes_en_aval": 2, "part": 0.5}
    assert s["aval_mal_servie_par_graine"]["1"]["part"] == 0.5
    assert s["correction_requise"] is True
    assert s["anneau_qui_sont_des_branches"] == 1
    assert s["anneau_qui_sont_des_branches_mal_servies"] == 1
    assert s["aval_carrefour_ge5_union"]["aretes_en_aval"] == 1
    assert rows.filter(pl.col("edge_id") == 4)["releves_anneau_pointe"].item() == 1
    assert rows.filter(pl.col("mal_servie"))["edge_id"].to_list() == [4, 6]


def test_aucune_branche_mal_servie_donne_zero():
    ph = _phases().with_columns(
        green_share=pl.lit(0.3), phase=pl.lit(0, dtype=pl.Int64), n_branches=pl.lit(3)
    )
    _, s = h10.audit(ph, [{"seed": 1, "t_s": 8 * 3600.0, "edge_id": 10}], _net())
    assert s["branches_mal_servies"] == 0 and s["aval_mal_servie_union"]["part"] == 0.0
    assert s["correction_requise"] is False and s["carrefours_ge5"] == 0


def test_main_fenetre_et_iteration_finale(tmp_path):
    ph = tmp_path / "phases.csv"
    _phases().write_csv(ph)
    rings = tmp_path / "rings.csv"
    rings.write_text(
        "seed,iteration,t_s,ring,size,edge_id\n"
        "1,final,25200,0,2,10\n"  # 7 h : dans la fenetre
        "1,final,36000,0,2,12\n"  # 10 h : hors fenetre
        "1,0,28800,0,2,12\n",  # iteration 0 : ignoree
        encoding="utf-8",
    )
    net = tmp_path / "net.parquet"
    _net().write_parquet(net)
    oc, oj = tmp_path / "o.csv", tmp_path / "o.json"
    h10.main(
        [
            "--phases",
            str(ph),
            "--rings",
            str(rings),
            "--network",
            str(net),
            "--out-csv",
            str(oc),
            "--out-json",
            str(oj),
        ]
    )
    s = json.loads(oj.read_text(encoding="utf-8"))
    assert s["aval_mal_servie_union"] == {"aretes_anneau": 1, "aretes_en_aval": 1, "part": 1.0}
    assert s["fenetre_pointe_h"] == [7.0, 10.0]
    assert pl.read_csv(oc).height == 7
