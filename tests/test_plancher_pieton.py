"""Plancher piéton réglementaire (ADR-010 p.19) : pipeline.plancher_pieton + feux_reference v3."""

import json
from pathlib import Path

import polars as pl
import pytest

from pipeline import feux_reference as fr
from pipeline import plancher_pieton as pp

ROOT = Path(__file__).resolve().parents[1]
CAS = ROOT / "engine" / "core" / "tests" / "data" / "plancher_pieton_cas.json"
SIG = {
    "yellow_s": 3.0,
    "all_red_s": 2.0,
    "lost_time_per_phase_s": 5.0,
    "min_green_s": 7.0,
    "cycle_min_s": 50.0,
    "cycle_max_s": 90.0,
}


def test_cas_partages_avec_le_moteur():
    cas = json.loads(CAS.read_text(encoding="utf-8"))
    r = cas["regle"]
    regle = pp.Regle(r["vert_pieton_min_s"], r["degagement_mps"])
    for c in cas["planchers"]:
        assert pp.plancher_vert_s(c["largeur_m"], regle, r["intervert_s"]) == pytest.approx(
            c["plancher_s"], abs=1e-9
        )
    for c in cas["plans"]:
        v = pp.violations(c["greens_s"], c["planchers_s"])
        assert [x["phase"] for x in v] == c["phases_en_violation"]


def test_regle_lue_dans_la_proposition(tmp_path):
    r = pp.charger_regle()
    assert (r.vert_pieton_min_s, r.degagement_mps) == (6.0, 1.0)
    assert len(r.sha256) == 64
    bad = tmp_path / "p.toml"
    bad.write_text("[signals_reference.pieton_vert_s]\nvalue = 6.0\n", encoding="utf-8")
    with pytest.raises(ValueError):
        pp.charger_regle(bad)
    bad.write_text(
        "[signals_reference.pieton_vert_s]\nvalue = 6.0\n"
        "[signals_reference.pieton_degagement_mps]\nvalue = 0.0\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        pp.charger_regle(bad)


def test_refus_entrees_invalides():
    regle = pp.Regle(6.0, 1.0)
    with pytest.raises(ValueError):
        pp.plancher_vert_s(-1.0, regle, 5.0)
    with pytest.raises(ValueError):
        pp.plancher_vert_s(float("nan"), regle, 5.0)
    with pytest.raises(ValueError):
        pp.violations([10.0], [])


def test_planchers_phases_largeur_des_autres_phases():
    regle = pp.Regle(6.0, 1.0)
    larg = {1: 12.0, 2: 20.0, 3: 8.0}
    # Phase 0 sert 1 ; phase 1 sert 2 et 3 ; arête 4 sans largeur.
    out = pp.planchers_phases([[1, 4], [2, 3]], larg, regle, 5.0)
    assert out[0] == (21.0, 20.0, 0)  # pendant la phase 0, on traverse 2 ou 3 : L = 20 m
    assert out[1] == (13.0, 12.0, 1)  # pendant la phase 1, on traverse 1 (4 sans largeur)
    assert pp.planchers_phases([[1], [9]], larg, regle, 5.0)[0] == (None, None, 1)


def test_largeurs_aretes(tmp_path):
    geo = {
        "type": "FeatureCollection",
        "features": [
            {"properties": {"cleabs": "A", "largeur_de_chaussee": 12}},
            {"properties": {"cleabs": "B", "largeur_de_chaussee": 7.5}},
            {"properties": {"cleabs": "C", "largeur_de_chaussee": None}},
        ],
    }
    bd = tmp_path / "bd.geojson"
    bd.write_text(json.dumps(geo), encoding="utf-8")
    net = tmp_path / "n.parquet"
    pl.DataFrame({"edge_id": [1, 2, 3], "bdtopo_cleabs": ["A;B", "C", None]}).write_parquet(net)
    assert pp.largeurs_aretes(net, bd) == {1: 12.0}


def test_verts_avec_pieton_trois_statuts():
    # Plancher piéton tenu avec la capacité : conforme ; la phase 1 passe de 7 s à 21 s.
    g, st = fr.verts_avec_pieton(90.0, [0.2, 0.0], [0.0, 0.0], [None, 21.0], SIG)
    assert st == "conforme" and g == pytest.approx([59.0, 21.0])
    # Capacité g/C >= 0,7 sur la phase 0 + piéton 21 s sur la 1 : incompatibles -> capacité relâchée.
    g, st = fr.verts_avec_pieton(90.0, [0.7, 0.05], [0.7, 0.0], [None, 21.0], SIG)
    assert st == "capacite_relachee" and g[1] == pytest.approx(21.0) and sum(g) == 80.0
    # Planchers piétons 45 + 45 > 80 s de vert : non conforme, signalé, vert minimal seul.
    g, st = fr.verts_avec_pieton(90.0, [0.3, 0.3], [0.0, 0.0], [45.0, 45.0], SIG)
    assert st == "pieton_infaisable" and g == pytest.approx([40.0, 40.0])
    assert len(pp.violations(g, [45.0, 45.0])) == 2
    # Sans plancher piéton : identique à `verts`.
    assert fr.verts_avec_pieton(90.0, [0.3, 0.1], [0.0, 0.0], [None, None], SIG)[
        0
    ] == pytest.approx(fr.verts(90.0, [0.3, 0.1], [0.0, 0.0], SIG)[0])
