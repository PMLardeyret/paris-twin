"""S7 piste capacité (tools/s7_capacite.py) : voies réservées OSM, variantes, parts, signature (d)."""

import importlib.util
from pathlib import Path

import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("s7_capacite", ROOT / "tools" / "s7_capacite.py")
s7 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s7)


def test_suffixes_sens():
    assert s7.suffixes("fwd", True) == ("", ":forward")
    assert s7.suffixes("fwd", False) == (":forward",)
    assert s7.suffixes("bwd", False) == (":backward",)


def test_liste_designated_union_et_nombre():
    # Sébastopol : voie bus + vélo en position 3, listée deux fois -> une seule voie
    t = {
        "lanes": "3",
        "psv:lanes": "yes|yes|designated",
        "bicycle:lanes": "yes|yes|designated",
        "busway:right": "lane",
    }
    assert s7.voies_reservees(t, "fwd", True) == (1, 1)
    # nombre explicite plus grand que la liste
    assert s7.voies_reservees({"lanes:psv": "2", "psv:lanes": "designated|yes"}, "fwd", True) == (
        2,
        0,
    )


def test_double_sens_cote_et_contresens():
    t = {"busway:right": "lane", "psv:lanes:backward": "designated|yes"}
    assert s7.voies_reservees(t, "fwd", False) == (0, 1)
    assert s7.voies_reservees(t, "bwd", False) == (1, 0)
    # contresens bus sur sens unique : ne sert pas le sens de l'arête
    assert s7.voies_reservees({"busway:left": "opposite_lane"}, "fwd", True) == (0, 0)
    assert s7.voies_reservees({"busway:both": "lane"}, "bwd", False) == (0, 1)


def test_voies_corrigees_jamais_sous_une():
    assert s7.voies_corrigees(3, 1) == 2
    assert s7.voies_corrigees(1, 1) == 1  # voie unique : réservée non comptée
    assert s7.voies_corrigees(2, 0) == 2
    assert s7.voies_corrigees(2, 3) == 2


def test_table_et_reseau_variante():
    net = pl.DataFrame(
        {
            "edge_id": [1, 2, 3],
            "osm_way_id": [10, 20, 30],
            "lanes": [3, 2, 1],
            "direction": ["fwd", "fwd", "fwd"],
            "oneway": [True, True, True],
            "lanes_avant_v12c": [3, 1, 1],
            "source_voies": ["osm", "bdtopo", "osm"],
            "length_m": [75.0, 15.0, 30.0],
            "storage_veh": [30.0, 4.0, 4.0],
        }
    )
    tags = {10: {"psv:lanes": "yes|yes|designated"}, 20: {"busway:right": "lane"}}
    tv = s7.table_voies(net, [1, 2, 3], tags)
    r = {row["edge_id"]: row for row in tv.iter_rows(named=True)}
    assert (r[1]["a_bas"], r[1]["a_haut"], r[1]["a_osm"]) == (2, 2, 2)
    assert (r[2]["a_bas"], r[2]["a_haut"], r[2]["a_osm"]) == (2, 1, 1)
    assert (r[3]["a_bas"], r[3]["a_haut"]) == (1, 1)
    v = s7.reseau_variante(net, tv.filter(pl.col("edge_id") != 3), "a_haut")
    assert v["lanes"].to_list() == [2, 1, 1]
    assert v["storage_veh"].to_list() == pytest.approx([20.0, 2.0, 4.0])
    assert v["lanes"].dtype == net["lanes"].dtype


def test_part_ecart():
    assert s7.part_ecart(0.04, 0.04, 0.24) == 0.0
    assert s7.part_ecart(0.14, 0.04, 0.24) == pytest.approx(0.5)
    assert s7.part_ecart(0.02, 0.04, 0.24) == pytest.approx(-0.1)


def test_signature_nuit_plancher():
    p = pl.DataFrame(
        {
            "iu_ac": [1, 2, 3],
            "nf_pointe": [1.0, 0.5, 0.2],
            "n_pointe": [100, 100, 200],
            "nf_nuit": [0.3, 0.8, None],
        }
    )
    # (100 × 0,3 + 100 × 0,5) / 200 ; la série sans nuit est écartée
    assert s7.signature_nuit(p) == pytest.approx(0.4)


def test_localisation_et_arrondi():
    okp = pl.DataFrame({"iu_ac": [1, 1, 2, 2], "hour": [8, 8, 8, 9], "k": [0.2, 0.1, 0.3, 0.05]})
    sim = pl.DataFrame({"iu_ac": [1, 2, 2], "hour": [8, 8, 9], "nf_sim": [True, False, True]})
    r = s7.localisation(okp, sim)
    assert r["rappel_nf"] == pytest.approx(0.5)  # (1, 8) touché, (2, 8) manqué
    assert r["fausse_alarme_nf"] == pytest.approx(1.0)  # (1, 8) jour fluide et (2, 9)
    assert s7.arrondi({"a": [0.1234567891234, 2]}, 3) == {"a": [0.123, 2]}
