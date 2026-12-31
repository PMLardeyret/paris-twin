"""P4-nuit-3 : planchers piétons des plans de référence pour l'AG (tools/p4n3_planchers.py)."""

import importlib.util
import json
from pathlib import Path

import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "p4n3_planchers", ROOT / "tools" / "p4n3_planchers.py"
)
p4 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(p4)


def _entrees(tmp_path):
    """Deux nœuds : 10 (deux phases, largeurs connues) et 20 (une phase piétonne sans arête)."""
    plans = pl.DataFrame(
        {
            "node_id": [10, 10, 10, 20, 20],
            "phase": [0, 0, 1, 0, 1],
            "edge_id": [1, 2, 3, 4, None],
            "green_s": [30.0, 30.0, 40.0, 70.0, 10.0],
            "offset_s": [0.0] * 5,
            "cycle_s": [80.0, 80.0, 80.0, 90.0, 90.0],
            "source": ["reference_synthetique_A"] * 5,
        }
    )
    plans.write_parquet(tmp_path / "plans.parquet")
    pl.DataFrame({"edge_id": [1, 2, 3, 4], "bdtopo_cleabs": ["A", "B;C", None, "D"]}).write_parquet(
        tmp_path / "net.parquet"
    )
    feats = [
        {"properties": {"cleabs": "A", "largeur_de_chaussee": 9.0}},
        {"properties": {"cleabs": "B", "largeur_de_chaussee": 6.0}},
        {"properties": {"cleabs": "C", "largeur_de_chaussee": 12.5}},
        {"properties": {"cleabs": "D", "largeur_de_chaussee": 20.0}},
    ]
    (tmp_path / "bd.geojson").write_text(json.dumps({"features": feats}))
    (tmp_path / "params.json").write_text(
        json.dumps({"signals": {"yellow_s": 3.0, "all_red_s": 2.0}})
    )
    parent = tmp_path / "parent"
    (parent / ".usine").mkdir(parents=True)
    (parent / ".usine" / "nuit_gelees.txt").write_text("data/gele.parquet\n")
    return parent


def _args(tmp_path, parent, out):
    return [
        "--parent",
        str(parent),
        "--plans",
        str(tmp_path / "plans.parquet"),
        "--network",
        str(tmp_path / "net.parquet"),
        "--bdtopo",
        str(tmp_path / "bd.geojson"),
        "--params-json",
        str(tmp_path / "params.json"),
        "--out",
        str(out),
    ]


def test_planchers_par_phase(tmp_path):
    parent = _entrees(tmp_path)
    out = tmp_path / "o" / "planchers.parquet"
    assert p4.main(_args(tmp_path, parent, out)) == 0
    df = pl.read_parquet(out).sort("node_id", "phase")
    r = {(n, k): (f, lk, s) for n, k, f, lk, s in df.iter_rows()}
    # Nœud 10 : phase 0 traverse l'arête 3 (sans largeur) -> pas de plancher, 1 arête comptée ;
    # phase 1 traverse 1 (9 m) et 2 (max 6 ; 12,5 = 12,5 m) -> 6 + 12,5 / 1 - 5 = 13,5 s.
    assert r[(10, 0)] == (None, None, 1)
    assert r[(10, 1)][0] == pytest.approx(13.5) and r[(10, 1)][1] == pytest.approx(12.5)
    # Nœud 20 : phase 0 ne traverse rien (phase 1 sans arête) ; phase 1 (piétonne) traverse 4.
    assert r[(20, 0)] == (None, None, 0)
    assert r[(20, 1)][0] == pytest.approx(6.0 + 20.0 - 5.0)
    st = json.loads(out.with_suffix(".json").read_text())
    assert st["phases"] == 4 and st["phases_avec_plancher"] == 2
    assert st["regle"]["vert_pieton_min_s"] == 6.0 and len(st["sortie_sha256"]) == 64
    # Rien n'est écrasé.
    with pytest.raises(SystemExit):
        p4.main(_args(tmp_path, parent, out))


def test_refus_entree_gelee(tmp_path):
    parent = _entrees(tmp_path)
    gele = parent / "data" / "gele.parquet"
    args = _args(tmp_path, parent, tmp_path / "x.parquet")
    args[args.index("--plans") + 1] = str(gele)
    with pytest.raises(SystemExit, match="gelée"):
        p4.main(args)


def test_phases_non_contigues_refusees():
    df = pl.DataFrame({"node_id": [1, 1], "phase": [0, 2], "edge_id": [5, 6]})
    with pytest.raises(ValueError):
        p4.phases_par_noeud(df)
