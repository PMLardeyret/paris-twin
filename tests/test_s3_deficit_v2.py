"""tools/s3_deficit_v2.py : fonctions pures (B3, Shapley, compositions) sur données synthétiques."""

import importlib.util
import math
from pathlib import Path

import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("s3d2", ROOT / "tools" / "s3_deficit_v2.py")
s3d2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s3d2)

# 10 : 1->2, 11 : 2->3, 12 : 2->4, 13 : 4->3, 14 : 3->5
ARETES = [(10, 1, 2), (11, 2, 3), (12, 2, 4), (13, 4, 3), (14, 3, 5)]


def test_chemin_aval_plus_court_en_aretes():
    assert s3d2.chemin_aval(ARETES, [10], {14}) == [10, 11, 14]
    assert s3d2.chemin_aval(ARETES, [10], {13}) == [10, 12, 13]
    assert s3d2.chemin_aval(ARETES, [10], {10}) == [10]


def test_chemin_aval_absent():
    assert s3d2.chemin_aval(ARETES, [14], {10}) is None
    assert s3d2.chemin_aval(ARETES, [99], {10}) is None


def test_bilan_noeud():
    b = s3d2.bilan_noeud({10: 100.0, 11: 60.0, 12: 30.0}, [10], [11, 12])
    assert (b["entrant"], b["sortant"]) == (100.0, 90.0)
    assert b["ecart"] == pytest.approx(-0.1)
    assert s3d2.bilan_noeud({}, [10], [11])["ecart"] is None


def test_part_vp_par_site():
    df = pl.DataFrame(
        {
            "site": ["A", "A", "A", "B", "B"],
            "categorie": ["Véhicules Particuliers", "Taxis", "Vélos Personnels"]
            + [
                "Véhicules Particuliers",
                "Deux roues-motorisés",
            ],
            "n": [60.0, 40.0, 500.0, 30.0, 70.0],
        }
    )
    out = s3d2.part_vp(df)
    assert out.filter(pl.col("site") == "A")["part_vp"][0] == pytest.approx(0.6)  # vélos exclus
    assert out.filter(pl.col("site") == "B")["part_vp"][0] == pytest.approx(0.3)


def test_shapley2_additif_et_interaction():
    g = math.log(0.6)
    # effets indépendants en log : b comble 1/3, c comble 2/3, ensemble tout
    lb, lc = g * 2 / 3, g / 3
    sh = s3d2.shapley2(g, lb, lc, 0.0)
    assert sh["b"] == pytest.approx(1 / 3)
    assert sh["c"] == pytest.approx(2 / 3)
    assert sh["residu"] == pytest.approx(0.0, abs=1e-12)
    # recouvrement : ensemble ne comble que 80 %
    sh2 = s3d2.shapley2(g, lb, lc, 0.2 * g)
    assert sh2["b"] + sh2["c"] + sh2["residu"] == pytest.approx(1.0)
    assert sh2["residu"] == pytest.approx(0.2)


def test_poids_echange_conserve_le_total():
    we, wi = s3d2.poids_echange(0.8, 0.73)
    assert 0.8 * we + 0.2 * wi == pytest.approx(1.0)
    assert 0.8 * we / (0.8 * we + 0.2 * wi) == pytest.approx(0.73)


def test_haversine():
    # 1° de latitude ≈ 111,2 km
    assert s3d2.haversine_km(48.0, 2.0, 49.0, 2.0) == pytest.approx(111.19, abs=0.1)
