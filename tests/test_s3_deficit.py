"""tools/s3_deficit.py : fonctions pures de la décomposition du déficit (données synthétiques)."""

import importlib.util
import math
from pathlib import Path

import numpy as np
import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("s3d", ROOT / "tools" / "s3_deficit.py")
s3d = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s3d)


def test_ratio_somme_jointure_et_valeur():
    m = pl.DataFrame({"iu_ac": [1, 1, 2], "hour": [8, 9, 8], "m": [50.0, 30.0, 20.0]})
    c = pl.DataFrame({"iu_ac": [1, 1, 3], "hour": [8, 9, 8], "c": [100.0, 60.0, 999.0]})
    r = s3d.ratio_somme(m, c)
    assert r["ratio"] == pytest.approx(0.5)
    assert (r["n"], r["series"]) == (2, 1)


def test_ratio_somme_vide():
    m = pl.DataFrame({"iu_ac": [1], "hour": [8], "m": [1.0]})
    c = pl.DataFrame({"iu_ac": [2], "hour": [8], "c": [1.0]})
    assert s3d.ratio_somme(m, c)["ratio"] is None


def test_mediane_mc():
    m = pl.DataFrame({"iu_ac": [1, 2, 3], "hour": [8, 8, 8], "m": [10.0, 20.0, 90.0]})
    c = pl.DataFrame({"iu_ac": [1, 2, 3], "hour": [8, 8, 8], "c": [100.0, 40.0, 100.0]})
    assert s3d.mediane_mc(m, c) == pytest.approx(0.5)


def test_classe_trajet():
    o = np.array([True, True, False, False])
    d = np.array([True, False, True, False])
    assert s3d.classe_trajet(o, d).tolist() == [0, 1, 1, 2]


def test_decomposition_log_somme_un_et_signe():
    p = s3d.decomposition_log({"a": 0.5, "b": 0.8, "c": 1.1})
    assert sum(p.values()) == pytest.approx(1.0)
    assert p["c"] < 0 < p["b"] < p["a"]
    tot = math.log(0.5 * 0.8 * 1.1)
    assert p["a"] == pytest.approx(math.log(0.5) / tot)


def test_decomposition_log_neutre():
    assert s3d.decomposition_log({"a": 1.0, "b": 1.0}) == {"a": 0.0, "b": 0.0}


def test_melange_contrefactuel_conserve_le_total():
    # 80 % des trajets touchent une porte ; cible 60 % : porte × 0,75, interne × 2
    assert s3d.melange_contrefactuel(80.0, 20.0, 0.8, 0.6) == pytest.approx(100.0)
    assert s3d.melange_contrefactuel(80.0, 0.0, 0.8, 0.6) == pytest.approx(60.0)
    assert s3d.melange_contrefactuel(10.0, 5.0, 0.7, 0.7) == pytest.approx(15.0)


def test_series_m_moyenne_des_aretes():
    ld = pl.DataFrame({"edge_id": [1, 2, 1], "hour": [8, 8, 9], "load": [10.0, 30.0, 4.0]})
    ser = pl.DataFrame({"iu_ac": [7, 7], "edge_id": [1, 2]})
    out = s3d.series_m(ld, ser)
    assert out.filter(pl.col("hour") == 8)["m"][0] == pytest.approx(20.0)
    assert out.filter(pl.col("hour") == 9)["m"][0] == pytest.approx(4.0)


def _reseau():
    # 1 -> 2 -> 3 (rapide) et 1 -> 3 direct (lent mais court) ; arêtes 0, 1, 2
    return pl.DataFrame(
        {
            "edge_id": [0, 1, 2],
            "u": [1, 2, 1],
            "v": [2, 3, 3],
            "length_m": [100.0, 100.0, 150.0],
            "maxspeed_kmh": [50.0, 50.0, 10.0],
            "statut_connexite": ["scc"] * 3,
        }
    )


def _trajets():
    return pl.DataFrame(
        {
            "origin": [1, 1, 2],
            "destination": [3, 3, 3],
            "origin_edge": [9, 9, 0],
            "destination_edge": [1, 1, 1],
            "depart_s": [8 * 3600, 8 * 3600 + 10, 17 * 3600],
            "origin_zone": ["P01", "A10", "A10"],
            "dest_zone": ["A10", "A10", "A10"],
        }
    )


def test_aon_classes_portes_et_itineraire():
    ld = s3d.aon(_trajets(), _reseau(), sect={0, 1})
    tot = ld.group_by("edge_id", "hour").agg(pl.col("load").sum()).sort("edge_id", "hour")
    # au temps à vide, 1 -> 3 passe par 2 (arêtes 0 et 1) ; l'arête 2 n'est pas chargée
    assert 2 not in tot["edge_id"].to_list()
    assert tot.filter((pl.col("edge_id") == 1) & (pl.col("hour") == 8))["load"][0] == 2.0
    # trajet de 17 h : origine (arête 0) et destination (arête 1) dans le secteur -> interne
    h17 = ld.filter(pl.col("hour") == 17)
    assert set(h17["classe"].to_list()) == {"interne"}
    assert ld.filter(pl.col("porte"))["load"].sum() == pytest.approx(2.0)  # 1 trajet, 2 arêtes
    # au plus court en longueur, 1 -> 3 prend l'arête directe 2
    ll = s3d.aon(_trajets(), _reseau().with_columns(maxspeed_kmh=pl.lit(30.0)), sect={0, 1})
    assert ll.filter(pl.col("edge_id") == 2)["load"].sum() == pytest.approx(2.0)
