"""Tests de pipeline.network et pipeline.intersections sur de petits graphes synthétiques."""

import polars as pl
import pytest

from pipeline import intersections, network

INSIDE = lambda x, y: -1000 <= x <= 1000 and -1000 <= y <= 1000


def way(wid, nodes, xs, ys, **tags):
    tags.setdefault("highway", "residential")
    return {"id": wid, "tags": tags, "nodes": nodes, "x": xs, "y": ys}


def build(ways, signals=frozenset(), **kw):
    return network.build_graph(ways, set(signals), INSIDE, **kw)


def test_parse_maxspeed():
    assert network.parse_maxspeed("30") == 30
    assert network.parse_maxspeed("50 km/h") == 50
    assert network.parse_maxspeed("FR:zone30") == 30
    assert network.parse_maxspeed("signals") is None
    assert network.parse_maxspeed(None) is None


def test_default_lanes_and_speed_marked():
    _nodes, edges, _ = build([way(1, [1, 2], [0, 100], [0, 0], highway="primary")])
    assert edges.height == 2  # double sens
    r = edges.row(0, named=True)
    assert r["lanes"] == 2 and r["lanes_source"] == "default"
    assert r["maxspeed_kmh"] == 50 and r["speed_source"] == "default"
    assert r["secteur"] is None  # secteur vide


def test_osm_lanes_per_direction_and_oneway():
    _, e, _ = build([way(1, [1, 2], [0, 100], [0, 0], lanes="4")])
    assert set(e["lanes"]) == {2} and set(e["lanes_source"]) == {"osm"}
    _, e, _ = build([way(1, [1, 2], [0, 100], [0, 0], lanes="3", oneway="yes")])
    assert e.height == 1 and e["lanes"][0] == 3


def test_oneway_minus_one_is_reversed():
    nodes, e, _ = build([way(1, [1, 2], [0, 100], [0, 0], oneway="-1")])
    assert e.height == 1
    r = e.row(0, named=True)
    x = dict(zip(nodes["node_id"], nodes["x"]))
    assert x[r["u"]] == 100 and x[r["v"]] == 0


def test_motorway_and_roundabout_oneway_by_default():
    _, e, _ = build([way(1, [1, 2], [0, 100], [0, 0], highway="motorway")])
    assert e.height == 1
    _, e, _ = build([way(1, [1, 2], [0, 100], [0, 0], junction="roundabout")])
    assert e.height == 1


def test_degree2_merge_same_attributes_only():
    w = [way(1, [1, 2], [0, 100], [0, 0], name="A"), way(2, [2, 3], [100, 200], [0, 0], name="A")]
    _, e, _st = build(w)
    assert e.height == 2 and e["length_m"][0] == pytest.approx(200)
    w[1]["tags"]["name"] = "B"
    _, e, _ = build(w)
    assert e.height == 4  # attributs différents : pas de fusion


def test_signal_node_blocks_merge():
    w = [way(1, [1, 2], [0, 100], [0, 0]), way(2, [2, 3], [100, 200], [0, 0])]
    _, e, _ = build(w, signals={2})
    assert e.height == 4


def test_short_edge_contracted_and_length_conserved_elsewhere():
    # croix : deux rues se coupant en 2 nœuds distants de 8 m
    w = [
        way(1, [1, 2, 3], [-100, 0, 100], [0, 0, 0], name="E"),
        way(2, [4, 5], [0, 0], [-100, -8], name="M"),
        way(3, [5, 2], [0, 0], [-8, 0], name="N"),
        way(4, [2, 6], [0, 0], [0, 100], name="N"),
    ]
    nodes, e, st = build(w)
    assert st["noeuds_contractes"] == 1
    assert (e["length_m"] >= 8).all()
    assert not (e["u"] == e["v"]).any()
    assert nodes.height == 5  # 6 nœuds - 1 contracté


def test_contraction_radius_bounds_chain():
    # chaîne de 6 arêtes de 10 m : le rayon 30 m interdit de tout fusionner
    xs = [i * 10.0 for i in range(7)]
    ways = [way(10, [1, 2, 3, 4, 5, 6, 7], xs, [0] * 7, name="X")]
    for k, n in enumerate([1, 2, 3, 4, 5, 6, 7]):  # croisements pour empêcher la fusion deg-2
        ways.append(way(20 + k, [n, 100 + k], [xs[k], xs[k]], [0, 50 + k], name=f"c{k}"))
    nodes, _e, st = build(ways, short_m=15)
    assert st["noeuds_contractes"] >= 1
    assert nodes.height >= 7  # au moins 2 nœuds subsistent pour la chaîne (7 + 7 - contractés)


def test_trim_keeps_one_outside_node_and_flags_border():
    w = [way(1, [1, 2, 3, 4], [0, 900, 1500, 2500], [0, 0, 0, 0], highway="primary")]
    nodes, _e, _ = build(w)
    assert nodes.height == 2  # nœud 4 coupé ; nœud 2 intérieur fusionné (degré 2)
    assert nodes.filter(pl.col("bordure")).height == 1


def test_portes_clustering():
    w = [
        way(1, [1, 2], [0, 990], [0, 0], highway="primary", name="Porte A"),
        way(2, [2, 3], [990, 1100], [0, 0], highway="primary", name="Porte A"),
        way(3, [2, 4], [990, 1100], [50, 120], highway="primary", name="Porte A"),
        way(4, [1, 5], [0, -990], [0, 0], highway="primary", name="Porte B"),
        way(5, [5, 6], [-990, -1100], [0, 0], highway="primary", name="Porte B"),
        way(6, [1, 7], [0, 0], [0, 500], highway="residential"),
    ]
    nodes, e, _ = build(w)
    portes, nodes = network.find_portes(nodes, e)
    assert portes.height == 2  # 3 et 4 (même côté, < 300 m) regroupés ; B séparée
    assert set(portes["nom_voie"]) == {"Porte A", "Porte B"}


def test_read_ways_from_small_osm_xml(tmp_path):
    pytest.importorskip("osmium")
    from shapely.geometry import box

    xml = tmp_path / "t.osm"
    xml.write_text(
        '<?xml version="1.0"?><osm version="0.6">'
        '<node id="1" lat="48.85" lon="2.35"/><node id="2" lat="48.851" lon="2.35"/>'
        '<node id="3" lat="48.851" lon="2.351"><tag k="highway" v="traffic_signals"/></node>'
        '<node id="9" lat="49.5" lon="3.5"/><node id="10" lat="49.5" lon="3.501"/>'
        '<way id="100"><nd ref="1"/><nd ref="2"/><nd ref="3"/><tag k="highway" v="primary"/>'
        '<tag k="lanes" v="2"/><tag k="surface" v="asphalt"/></way>'
        '<way id="101"><nd ref="9"/><nd ref="10"/><tag k="highway" v="primary"/></way>'
        '<way id="102"><nd ref="1"/><nd ref="2"/><tag k="highway" v="footway"/></way>'
        '<way id="103"><nd ref="1"/><nd ref="3"/><tag k="highway" v="service"/></way>'
        "</osm>"
    )
    ways, signals, _ = network.read_ways(xml, box(2.3, 48.8, 2.4, 48.9), buffer_m=100)
    assert [w["id"] for w in ways] == [100]  # hors contour, footway et service écartés
    assert signals == {3}
    assert "surface" not in ways[0]["tags"]


def _ferme(tmp_path, rows):
    p = tmp_path / "feux.csv"
    head = [
        "Identifiant de l'ouvrage",
        "Identifiant unique de la lampe",
        "Libellé du domaine",
        "Catégorie de l'ouvrage",
        "Observation",
        "X",
        "Y",
    ]
    p.write_text(
        "\n".join([";".join(head)] + [";".join(map(str, r)) for r in rows]) + "\n", encoding="utf-8"
    )
    return p


def test_intersections_dbscan_and_nearest_node(tmp_path):
    rows = [
        ("S1", "S1-1", "ST", "Feux Tricolores", "", 10.0, 10.0),
        ("S1", "S1-2", "ST", "Feux Tricolores", "", 10.0, 10.0),
        ("S2", "S2-1", "ST", "Feux Tricolores", "", 30.0, 10.0),  # 20 m de S1 : même groupe
        ("S3", "S3-1", "ST", "Feux Tricolores", "", 500.0, 500.0),
        ("S4", "S4-1", "ST", "Potelet Carré", "", 700.0, 700.0),  # pas un feu
        ("S5", "S5-1", "ST", "Feux Tricolores", "", 100.0, 100.0),  # 90 m de S1 : groupe à part
    ]
    ouv, nl = intersections.load_ouvrages(_ferme(tmp_path, rows))
    assert ouv.height == 4 and nl == 5
    g = intersections.cluster(ouv)
    assert g["groupe"].n_unique() == 3
    # graphe : croix en (0,0) et (500,500) avec 6 arêtes orientées (deg 6), autre nœud sans feu
    nodes = pl.DataFrame(
        {
            "node_id": [0, 1, 2, 3, 4, 5],
            "osm_id": [10, 11, 12, 13, 14, 15],
            "x": [0.0, 100.0, 500.0, 900.0, 0.0, 400.0],
            "y": [0.0, 100.0, 500.0, 900.0, 100.0, 600.0],
            "signal_osm": [False, True, False, False, False, False],
            "bordure": [False, False, False, False, False, False],
        }
    )
    ed = [
        (0, 4),
        (4, 0),
        (0, 1),
        (1, 0),
        (0, 2),
        (2, 0),
        (2, 5),
        (5, 2),
        (2, 3),
        (3, 2),
        (1, 2),
        (2, 1),
    ]
    edges = pl.DataFrame({"u": [a for a, _ in ed], "v": [b for _, b in ed]})
    inter = intersections.attach(g, nodes, edges)
    assert inter.height == 3
    assert set(inter["node_id"]) == {0, 1, 2}
    assert (inter["eteint_zone30"] == "non fait").all() and inter["secteur"].null_count() == 3
    assert inter["n_ouvrages"].sum() == 4
