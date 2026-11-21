"""Tests de pipeline.voies_bdtopo sur un échantillon synthétique."""

import json

import polars as pl

from pipeline import voies_bdtopo as v


def bd(rows):
    return pl.DataFrame(
        [
            {"cleabs": c, "xy": json.dumps(xy), "nombre_de_voies": n, "sens_de_circulation": s,
             "position_par_rapport_au_sol": "0"}
            for c, xy, n, s in rows
        ]
    )  # fmt: skip


def edge(i, xy, tunnel=False):
    return {"edge_id": i, "tunnel": tunnel, "bridge": False, "geom_xy": json.dumps(xy)}


def test_apparier_et_enrichir():
    b = bd(
        [
            ("A", [[0, 0], [100, 0]], 2, "Double sens"),  # -> 1 voie par sens
            ("B", [[0, 50], [100, 50]], 3, "Sens direct"),  # un sens, 3 voies
            ("C", [[0, 200], [100, 200]], 2, "Sens direct"),
            (
                "D",
                [[0, 200], [100, 200]],
                4,
                "Sens direct",
            ),  # contradictoire avec C : ambigu
        ]
    )
    e = pl.DataFrame(
        [
            edge(0, [[0, 2], [100, 2]]),
            edge(1, [[0, 52], [100, 52]]),  # même sens que B : ok
            edge(2, [[100, 52], [0, 52]]),  # sens opposé à B : refusé, aucun
            edge(3, [[0, 201], [100, 201]]),  # ambigu
            edge(4, [[0, 900], [100, 900]]),  # rien
        ]
    )
    m = v.apparier(e, b).sort("edge_id")
    assert m["bdtopo_statut"].to_list() == ["ok", "ok", "aucun", "ambigu", "aucun"]
    assert m["bdtopo_voies"].to_list() == [1, 3, None, None, None]
    net = e.select("edge_id").with_columns(
        lanes=pl.lit(1, pl.Int64),
        lanes_source=pl.lit("default"),
        length_m=pl.lit(100.0),
    )
    out = v.enrichir(net, m).sort("edge_id")
    assert out["source_voies"].to_list() == [
        "bdtopo",
        "bdtopo",
        "defaut",
        "defaut",
        "defaut",
    ]
    assert out["lanes"].to_list() == [1, 3, 1, 1, 1]
    assert out["lanes_avant_v12c"].to_list() == [1] * 5


def test_primitives():
    assert v.niveau(None) == 0 and v.niveau("-1") == -1 and v.niveau("2") == 1
    assert v.voies_par_sens(None, "Double sens") is None and v.voies_par_sens(0, None) is None
    assert v.voies_par_sens(3, "Sens inverse") == 3
    assert v.voies_par_sens(1, "Double sens") == 1 and v.voies_par_sens(4, None) == 2
    from shapely.geometry import LineString

    assert v.azimut(LineString([(0, 0), (0, 0)])) is None
    assert v.azimut(LineString([(0, 0), (10, 0)])) == 0.0
    assert v.azimut(LineString([(0, 0), (0, 10)])) == 90.0
    assert v.ecart_cap(10, 350, True) == 20.0
    assert v.ecart_cap(0, 180, False) == 0.0 and v.ecart_cap(0, 180, True) == 180.0


def test_enrichir_conserve_osm_et_load_bdtopo(tmp_path):
    net = pl.DataFrame(
        {"edge_id": [0, 1], "lanes": [2, 1], "lanes_source": ["osm", "default"],
         "length_m": [75.0, 75.0]}
    )  # fmt: skip
    m = pl.DataFrame(
        {"edge_id": [0, 1], "bdtopo_statut": ["ok", "aucun"], "bdtopo_voies": [5, None]}
    )
    out = v.enrichir(net, m)
    assert out["source_voies"].to_list() == ["osm", "defaut"]
    assert out["lanes"].to_list() == [2, 1]  # OSM jamais écrasé par la BD TOPO
    assert out["storage_veh"].to_list() == [20.0, 10.0]
    feats = [
        {"properties": {"nature": n, "etat_de_l_objet": e, "fictif": f, "nombre_de_voies": 2},
         "geometry": {"coordinates": [[0, 0, 1], [1, 1, 1]]}}
        for n, e, f in [("Route à 1 chaussée", "En service", False), ("Sentier", "En service", False),
                        ("Route à 1 chaussée", "En projet", False), ("Bretelle", "En service", True)]
    ]  # fmt: skip
    p = tmp_path / "bd.geojson"
    p.write_text(json.dumps({"features": feats}), encoding="utf-8")
    assert v.load_bdtopo(p).height == 1


def test_enrichir_l1_classes_et_regle():
    hw = [
        "primary",
        "primary",
        "residential",
        "living_street",
        "unclassified",
        "tertiary",
        "primary_link",
        "secondary",
    ]
    src = ["osm", "default", "default", "default", "default", "default", "default", "osm"]
    net = pl.DataFrame(
        {"edge_id": list(range(8)), "highway": hw, "lanes_source": src,
         "lanes": [2, 2, 1, 1, 1, 1, 2, 1], "length_m": [75.0] * 8}
    )  # fmt: skip
    m = pl.DataFrame(
        {"edge_id": list(range(8)), "bdtopo_statut": ["ok"] * 7 + ["ok"],
         "bdtopo_voies": [5, 3, 4, 4, 3, 2, 3, 4]}
    )  # fmt: skip
    out = v.enrichir_l1(net, m)
    assert out["source_voies"].to_list() == [
        "osm", "bdtopo", "regle_1_voie", "regle_1_voie", "defaut", "bdtopo", "defaut", "osm"
    ]  # fmt: skip
    assert out["lanes"].to_list() == [2, 3, 1, 1, 1, 2, 2, 1]
    a = v.accord_osm(net, m).sort("highway")
    assert a["highway"].to_list() == ["primary", "secondary"]
    assert a["bd_sup_plus1"].to_list() == [1, 1] and a["accord"].to_list() == [0, 0]


def test_main_l1_et_refus_d_ecraser_v1(tmp_path, monkeypatch):
    import pytest

    net = pl.DataFrame(
        {"edge_id": [0, 1], "highway": ["primary", "residential"],
         "lanes_source": ["default", "default"], "lanes": [2, 1], "length_m": [75.0, 75.0]}
    )  # fmt: skip
    m = pl.DataFrame(
        {"edge_id": [0, 1], "bdtopo_statut": ["ok", "ok"], "bdtopo_voies": [3, 4]}
    )  # fmt: skip
    net.write_parquet(tmp_path / "network_paris.parquet")
    m.write_parquet(tmp_path / "bdtopo_appariement_v12c.parquet")
    monkeypatch.setattr(v, "PROC", tmp_path)
    with pytest.raises(SystemExit):
        v.main(
            ["--date", "x", "--regle", "l1", "--out", str(tmp_path / "network_paris_v12c.parquet")]
        )
    out = tmp_path / "v2.parquet"
    v.main(["--date", "x", "--regle", "l1", "--out", str(out)])
    r = pl.read_parquet(out).sort("edge_id")
    assert r["source_voies"].to_list() == ["bdtopo", "regle_1_voie"]
    assert r["lanes"].to_list() == [3, 1]


def test_enrichir_v3_corrige_osm_plafonne_a_plus_un():
    hw = [
        "primary",
        "primary",
        "primary",
        "trunk_link",
        "trunk_link",
        "residential",
        "unclassified",
        "secondary",
        "tertiary",
    ]
    src = ["osm", "osm", "osm", "default", "osm", "default", "default", "default", "default"]
    net = pl.DataFrame(
        {"edge_id": list(range(9)), "highway": hw, "lanes_source": src,
         "lanes": [2, 2, 2, 2, 1, 1, 1, 1, 1], "length_m": [75.0] * 9}
    )  # fmt: skip
    m = pl.DataFrame(
        {"edge_id": list(range(9)), "bdtopo_statut": ["ok"] * 8 + ["aucun"],
         "bdtopo_voies": [3, 5, 1, 3, 4, 4, 4, 3, None]}
    )  # fmt: skip
    out = v.enrichir_v3(net, m)
    assert out["source_voies"].to_list() == [
        "osm_bdtopo", "osm_bdtopo", "osm", "bdtopo", "osm", "regle_1_voie", "defaut", "bdtopo",
        "defaut",
    ]  # fmt: skip
    # +1 plafonné (5 -> 3), jamais sous OSM (1 -> 2), trunk_link sans OSM : règle trunk
    assert out["lanes"].to_list() == [3, 3, 2, 3, 1, 1, 1, 3, 1]
