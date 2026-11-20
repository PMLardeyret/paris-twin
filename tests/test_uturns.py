"""Tests de pipeline.uturns (H8) sur un petit graphe synthétique et un extrait OSM XML minimal."""

import polars as pl
import pytest

from pipeline import network, uturns

INSIDE = lambda x, y: -1000 <= x <= 1000 and -1000 <= y <= 1000


def way(wid, nodes, xs, ys, **tags):
    tags.setdefault("highway", "residential")
    return {"id": wid, "tags": tags, "nodes": nodes, "x": xs, "y": ys}


# Carrefour 10 : A (vers 11), B (vers 12), C (vers 13) à double sens et en impasse ; D/E chaussées
# séparées à sens unique entre 10 et 14 ; F à double sens de 14 vers 15 (impasse).
WAYS = [
    way(1, [10, 11], [0, 100], [0, 0]),
    way(2, [10, 12], [0, -100], [0, 0]),
    way(3, [10, 13], [0, 0], [0, 100]),
    way(4, [10, 20, 14], [0, 5, 0], [0, -50, -100], oneway="yes"),
    way(5, [14, 21, 10], [0, -5, 0], [-100, -50, 0], oneway="yes"),
    way(6, [14, 15], [0, 0], [-100, -200]),
]


def table(restr):
    nodes, edges, _ = network.build_graph(WAYS, set(), INSIDE)
    rows, piece_ways, members = uturns.rebuild_edges(WAYS, set(), INSIDE)
    uturns.check_same_network(rows, edges, nodes)
    tab = uturns.uturn_table(rows, piece_ways, members, edges, nodes, restr)
    osm = dict(zip(nodes["node_id"].to_list(), nodes["osm_id"].to_list()))
    e = edges.sort("edge_id")
    ends = {
        i: (osm[u], osm[v], w) for i, u, v, w in zip(e["edge_id"], e["u"], e["v"], e["osm_way_id"])
    }
    out = {}
    for r in tab.iter_rows(named=True):
        _fu, fv, fw = ends[r["from_edge_id"]]
        out[(fw, fv, ends[r["to_edge_id"]][2])] = r
    return out, tab


def test_motifs():
    restr = [
        {"id": 900, "val": "no_u_turn", "from": {1}, "via": 10, "to": {1}},
        {"id": 901, "val": "only_straight_on", "from": {2}, "via": 10, "to": {1}},
    ]
    t, tab = table(restr)
    # Demi-tours du graphe : 1 par sens et par extrémité de A, B, C, F (impasse ou carrefour),
    # plus D -> E en 14 et E -> D en 10.
    assert tab.height == 10
    a10 = t[(1, 10, 1)]
    assert not a10["autorise"] and a10["motif"] == "no_u_turn" and a10["relation_no_u_turn"] == 900
    b10 = t[(2, 10, 2)]
    assert not b10["autorise"] and b10["motif"] == "only_autre_mouvement"
    c10 = t[(3, 10, 3)]
    assert c10["autorise"] and c10["motif"] == "permis_osm" and c10["meme_troncon_double_sens"]
    # Chaussées séparées : interdit en 10 (E -> D) comme en 14 (D -> E).
    assert t[(5, 10, 4)]["motif"] == "chaussee_separee" and not t[(5, 10, 4)]["autorise"]
    assert t[(4, 14, 5)]["motif"] == "chaussee_separee"
    # Impasses (seule sortie) : toujours permises.
    for k in [(1, 11, 1), (2, 12, 2), (3, 13, 3), (6, 15, 6)]:
        assert t[k]["seule_sortie"] and t[k]["autorise"] and t[k]["motif"] == "seule_sortie"
    # F en 14 : deux sorties (E et F), même tronçon à double sens.
    assert t[(6, 14, 6)]["motif"] == "permis_osm"


def test_impasse_permise_malgre_motif():
    restr = [{"id": 902, "val": "no_u_turn", "from": {1}, "via": 11, "to": {1}}]
    t, _ = table(restr)
    r = t[(1, 11, 1)]
    assert r["autorise"] and r["motif"] == "seule_sortie;no_u_turn"


def test_only_vers_le_meme_way_ne_bloque_pas():
    restr = [{"id": 903, "val": "only_u_turn", "from": {3}, "via": 10, "to": {3}}]
    t, _ = table(restr)
    assert t[(3, 10, 3)]["autorise"]


def test_check_same_network_detecte_un_ecart():
    nodes, edges, _ = network.build_graph(WAYS, set(), INSIDE)
    rows, _, _ = uturns.rebuild_edges(WAYS, set(), INSIDE)
    with pytest.raises(ValueError):
        uturns.check_same_network(rows[:-1], edges, nodes)
    bad = edges.with_columns(
        pl.when(pl.col("edge_id") == 0)
        .then(pl.col("length_m") + 1)
        .otherwise(pl.col("length_m"))
        .alias("length_m")
    )
    with pytest.raises(ValueError):
        uturns.check_same_network(rows, bad, nodes)


OSM_XML = """<?xml version='1.0' encoding='UTF-8'?>
<osm version="0.6" generator="test">
 <relation id="1" version="1"><member type="way" ref="1" role="from"/>
  <member type="node" ref="10" role="via"/><member type="way" ref="1" role="to"/>
  <tag k="type" v="restriction"/><tag k="restriction" v="no_u_turn"/></relation>
 <relation id="2" version="1"><member type="way" ref="2" role="from"/>
  <member type="node" ref="10" role="via"/><member type="way" ref="1" role="to"/>
  <tag k="type" v="restriction"/><tag k="restriction:motorcar" v="only_straight_on"/></relation>
 <relation id="3" version="1"><member type="way" ref="1" role="from"/>
  <member type="way" ref="3" role="via"/><member type="way" ref="1" role="to"/>
  <tag k="type" v="restriction"/><tag k="restriction" v="no_u_turn"/></relation>
 <relation id="4" version="1"><member type="way" ref="3" role="from"/>
  <member type="node" ref="10" role="via"/><member type="way" ref="3" role="to"/>
  <tag k="type" v="restriction"/><tag k="restriction" v="no_u_turn"/>
  <tag k="except" v="bicycle;motorcar"/></relation>
 <relation id="5" version="1"><member type="way" ref="3" role="from"/>
  <member type="node" ref="10" role="via"/><member type="way" ref="3" role="to"/>
  <tag k="type" v="restriction"/><tag k="restriction:hgv" v="no_u_turn"/></relation>
</osm>
"""


def test_read_restrictions(tmp_path):
    p = tmp_path / "r.osm"
    p.write_text(OSM_XML, encoding="utf-8")
    restr, stats = uturns.read_restrictions(p)
    assert [(r["id"], r["val"], r["via"]) for r in restr] == [
        (1, "no_u_turn", 10),
        (2, "only_straight_on", 10),
    ]
    assert restr[0]["from"] == {1} and restr[1]["to"] == {1}
    assert stats == {
        "non_appliquees_via_way_no_u_turn": 1,
        "ignorees_except_motorcar": 1,
        "ignorees_autre_cle": 1,
    }


def test_main_bout_en_bout(tmp_path):
    import json
    import pickle

    import shapely

    nodes, edges, _ = network.build_graph(WAYS, set(), INSIDE)
    poly = shapely.box(-1000, -1000, 1000, 1000)
    cache = tmp_path / "ways.pkl"
    cache.write_bytes(pickle.dumps((WAYS, set(), poly)))
    net, nod, pbf = tmp_path / "e.parquet", tmp_path / "n.parquet", tmp_path / "r.osm"
    edges.write_parquet(net)
    nodes.write_parquet(nod)
    pbf.write_text(OSM_XML, encoding="utf-8")
    out, stats = tmp_path / "u.parquet", tmp_path / "s.json"
    uturns.main(
        [
            *("--pbf", str(pbf), "--cache", str(cache), "--network", str(net)),
            *("--nodes", str(nod), "--out", str(out), "--stats", str(stats)),
        ]
    )
    tab = pl.read_parquet(out)
    s = json.loads(stats.read_text(encoding="utf-8"))
    assert s["demi_tours"] == tab.height == 10
    assert s["autorises"] == int(tab["autorise"].sum())
    assert s["relations_via_noeud_lues_idf"] == 2
    assert s["relations_via_noeud_appliquees_paris"] == 2
    assert s["par_motif"]["no_u_turn"] == 1 and s["par_motif"]["only_autre_mouvement"] == 1
    assert len(s["sortie_sha256"]) == 64


def test_reconnexion_rend_les_aretes_isolees():
    # e1 -> e0 (demi-tour en 0) est le seul accès à e0 : l'interdire isole e0.
    edges = pl.DataFrame(
        {"edge_id": [0, 1, 2, 3, 4, 5], "u": [0, 1, 1, 2, 0, 3], "v": [1, 0, 2, 1, 3, 1]}
    )
    tab = pl.DataFrame(
        {
            "from_edge_id": [0, 1, 2, 3],
            "to_edge_id": [1, 0, 3, 2],
            "autorise": [True, False, True, True],
            "motif": ["permis_osm", "chaussee_separee", "permis_osm", "permis_osm"],
        }
    )
    out, passes = uturns.reconnect(tab, edges)
    assert passes == 1
    assert out["autorise"].to_list() == [True] * 4
    assert out["reconnexion"].to_list() == [False, True, False, False]
    assert out["motif"][1] == "reconnexion;chaussee_separee"
    # Rien à reconnecter : table inchangée, 0 passe.
    t2 = tab.with_columns(pl.lit(True).alias("autorise"))
    out2, p2 = uturns.reconnect(t2, edges)
    assert p2 == 0 and not out2["reconnexion"].any()
