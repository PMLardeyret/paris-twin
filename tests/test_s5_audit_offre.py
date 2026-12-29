"""Audit de l'offre S5 (tools/s5_audit_offre.py) : états, ligne d'arrêt de contrôle, g/C, v/c."""

import importlib.util
from pathlib import Path

import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "s5_audit_offre", ROOT / "tools" / "s5_audit_offre.py"
)
s5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s5)


def test_parts_etats_bornes_claude():
    r = s5.parts_etats([0.0, 0.149, 0.15, 0.299, 0.30, 0.50, 0.51, float("nan")])
    assert r["n"] == 7
    assert r["fluide"] == pytest.approx(2 / 7)
    assert r["pre_sature"] == pytest.approx(2 / 7)
    assert r["sature"] == pytest.approx(2 / 7)  # 0,50 inclus dans « saturé »
    assert r["bloque"] == pytest.approx(1 / 7)
    assert s5.parts_etats([])["fluide"] is None


# Réseau jouet : 1 -e10-> 2 -e11-> 3 (feu, approche e11) ; 2 -e12-> 1 (demi-tour de e10) ;
# 3 -e13-> 4, 3 -e14-> 5 (bifurcation) ; 4 -e15-> 6 (impasse)
UV = {10: (1, 2), 11: (2, 3), 12: (2, 1), 13: (3, 4), 14: (3, 5), 15: (4, 6)}
SUCC = {}
for _e, (_u, _v) in UV.items():
    SUCC.setdefault(_u, []).append(_e)


def test_approche_elle_meme_et_aval_sans_demi_tour():
    assert s5.approche_de_controle(11, SUCC, UV, {11}) == (11, 0, "approche")
    # e10 : successeurs de 2 = e11, e12 ; e12 revient à 1 (demi-tour) donc exclu
    assert s5.approche_de_controle(10, SUCC, UV, {11}) == (11, 1, "approche")


def test_bifurcation_impasse_trop_loin():
    assert s5.approche_de_controle(11, SUCC, UV, set()) == (None, 0, "bifurcation")
    assert s5.approche_de_controle(13, SUCC, UV, set()) == (None, 1, "impasse")
    assert s5.approche_de_controle(10, SUCC, UV, {11}, k=0) == (None, 0, "trop_loin")


def test_table_gc_plan_du_run_prioritaire_et_somme_des_phases():
    plan = pl.DataFrame(
        {
            "node_id": [3, 3, 3],
            "phase": [0, 1, 2],
            "edge_id": [11, 11, None],  # phase piétonne sans approche
            "green_s": [20.0, 25.0, 10.0],
            "cycle_s": [90.0, 90.0, 90.0],
        }
    )
    phases = pl.DataFrame(
        {
            "node_id": [3, 7],
            "edge_id": [11, 99],
            "green_share": [0.9, 0.4],
        }
    )
    g = s5.table_gc(plan, phases).sort("edge_id")
    assert g["edge_id"].to_list() == [11, 99]
    assert g["gc"].to_list() == pytest.approx([45 / 90, 0.4])
    assert g["source"].to_list() == ["plan_run", "reconstruit"]


def test_vc_corrige_capacite_de_l_approche():
    net = pl.DataFrame(
        {
            "edge_id": list(UV),
            "u": [u for u, _ in UV.values()],
            "v": [v for _, v in UV.values()],
            "lanes": [3, 2, 1, 1, 1, 1],
        }
    )
    gc = pl.DataFrame({"edge_id": [11], "gc": [0.5], "source": ["plan_run"]})
    r = s5.vc_corrige([10, 13], net, gc, 1800.0).sort("edge_id")
    assert r["approche"].to_list() == [11, None]
    assert r["cap"].to_list() == pytest.approx([1800 * 2 * 0.5, 1800 * 1 * 1.0])
    assert r["source_gc"].to_list() == ["plan_run", "aucun_feu"]


def test_resume():
    r = s5.resume(pl.Series([0.1, 0.5, 1.0, None]))
    assert r["n"] == 3 and r["max"] == 1.0 and r["part_sup_0_9"] == pytest.approx(1 / 3)
    assert s5.resume(pl.Series([], dtype=pl.Float64))["mediane"] is None


def test_main_refuse_sans_split(tmp_path):
    """Le garde-fou (conftest : split absent) fait refuser l'audit : jamais de jours non filtrés."""
    ph = tmp_path / "phases.csv"
    ph.write_text("node_id,edge_id,green_share\n", encoding="utf-8")
    # data/processed n'est pas versionne : le test fournit son propre fichier de parametres
    pa = tmp_path / "p.json"
    pa.write_text('{"supply": {"saturation_flow_vphgpl": 1800.0}}', encoding="utf-8")
    with pytest.raises(SystemExit, match="split"):
        s5.main(
            [
                "--run",
                str(tmp_path / "r.parquet"),
                "--phases",
                str(ph),
                "--params",
                str(pa),
                "--out",
                str(tmp_path / "o"),
            ]
        )
