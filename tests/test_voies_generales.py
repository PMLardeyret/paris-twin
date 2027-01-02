"""P1 (A0) : pipeline.voies_generales sur réseau et OSM SYNTHÉTIQUES (aucune donnée réelle)."""

import hashlib

import polars as pl

from pipeline import voies_generales as vg

OSM = """<?xml version='1.0'?><osm version="0.6">
<node id="1" lat="0" lon="0"/>
<way id="10"><tag k="lanes" v="3"/><tag k="psv:lanes" v="yes|yes|designated"/></way>
<way id="11"><tag k="lanes" v="4"/><tag k="bus:lanes:backward" v="yes|designated"/></way>
<way id="12"><tag k="lanes" v="3"/><tag k="bicycle:lanes" v="yes|yes|designated"/></way>
<way id="13"><tag k="lanes" v="3"/><tag k="lanes:psv" v="1"/></way>
<way id="14"><tag k="lanes" v="3"/><tag k="lanes:bus" v="2"/><tag k="psv:lanes" v="yes|yes|designated"/></way>
<way id="15"><tag k="lanes" v="1"/><tag k="bus:lanes" v="designated"/></way>
<way id="16"><tag k="lanes" v="3"/><tag k="busway:left" v="lane"/></way>
<way id="17"><tag k="lanes" v="3"/></way>
<way id="18"><tag k="lanes" v="2"/><tag k="psv:lanes" v="designated|designated"/></way>
</osm>"""


def _net():
    # (edge_id, way, lanes, direction, oneway)
    rows = [
        (1, 10, 3, "fwd", True),
        (2, 11, 2, "fwd", False),
        (3, 11, 2, "bwd", False),
        (4, 12, 3, "fwd", True),
        (5, 13, 3, "fwd", True),
        (6, 14, 3, "fwd", True),
        (7, 15, 1, "fwd", True),
        (8, 16, 3, "fwd", True),
        (9, 17, 3, "fwd", True),
        (10, 18, 2, "fwd", True),
        (11, 99, 2, "fwd", True),
    ]
    return pl.DataFrame(
        rows, schema=["edge_id", "osm_way_id", "lanes", "direction", "oneway"], orient="row"
    )


def _run(tmp_path):
    osm = tmp_path / "p.osm"
    osm.write_text(OSM)
    net = tmp_path / "n.parquet"
    _net().write_parquet(net)
    out, st = tmp_path / "o.parquet", tmp_path / "s.json"
    stats = vg.run(net, osm, out, st)
    return pl.read_parquet(out), stats, out


def test_cas_s7(tmp_path):
    t, stats, _ = _run(tmp_path)
    g = dict(zip(t["edge_id"].to_list(), t["voies_gen"].to_list(), strict=True))
    assert g[1] == 2  # psv:lanes, sens unique
    assert g[2] == 2  # :backward ne touche pas le sens fwd (double sens)
    assert g[3] == 1  # bus:lanes:backward sur l'arête bwd
    assert g[4] == 2  # bicycle:lanes
    assert g[5] == 2  # lanes:psv
    assert g[6] == 1  # lanes:bus=2 plus grand que 1 position designated
    assert g[7] == 1  # jamais sous 1, lanes <= réservées : inchangé
    assert g[8] == 3  # busway:left=lane : latéral, ignoré en a_bas
    assert g[9] == 3  # aucune étiquette de voie réservée
    assert g[10] == 2  # lanes <= réservées : inchangé (jamais sous 1)
    assert g[11] == 2  # way absent d'OSM : inchangé
    assert (t["voies_gen"] >= 1).all()
    assert (t["voies_gen"] <= t["lanes"]).all()
    lat = t.filter(pl.col("edge_id") == 8)["laterales"][0]
    assert lat == 1
    assert stats["aretes_voies_gen_inferieur_lanes"] == 5
    assert sum(stats["effectifs_par_regle"].values()) == 11
    assert stats["effectifs_par_regle"]["etiquette_absente"] == 1


def test_deterministe(tmp_path):
    _, s1, out = _run(tmp_path)
    h1 = hashlib.sha256(out.read_bytes()).hexdigest()
    _, s2, out = _run(tmp_path)
    assert hashlib.sha256(out.read_bytes()).hexdigest() == h1
    assert s1["sha256_sortie"] == s2["sha256_sortie"] == h1
    assert s1["echantillon"] == s2["echantillon"]


def test_suffixes():
    assert vg.suffixes("bwd", True) == ("", ":forward")
    assert vg.suffixes("bwd", False) == (":backward",)
    assert vg.suffixes("fwd", False) == (":forward",)


# --- v2 : voies à contresens des ways à sens unique (A0-B1, DEC-log du 2 janv. 2027) ---
OSM2 = """<?xml version='1.0'?><osm version="0.6">
<node id="1" lat="0" lon="0"/>
<way id="20"><tag k="lanes" v="2"/><tag k="lanes:forward" v="1"/><tag k="lanes:backward" v="1"/>
<tag k="psv:lanes:backward" v="designated"/><tag k="oneway" v="yes"/></way>
<way id="21"><tag k="lanes" v="3"/><tag k="lanes:backward" v="1"/><tag k="oneway" v="yes"/></way>
<way id="22"><tag k="lanes" v="3"/><tag k="lanes:backward" v="1"/><tag k="oneway" v="yes"/></way>
<way id="23"><tag k="lanes" v="4"/><tag k="lanes:forward" v="2"/><tag k="lanes:backward" v="2"/></way>
<way id="24"><tag k="lanes" v="2"/><tag k="lanes:forward" v="1"/><tag k="psv:lanes" v="designated"/>
<tag k="oneway" v="yes"/></way>
<way id="25"><tag k="lanes" v="3"/><tag k="lanes:backward" v="1"/><tag k="oneway" v="-1"/></way>
<way id="26"><tag k="lanes" v="2"/><tag k="oneway" v="yes"/></way>
<way id="27"><tag k="lanes" v="4"/><tag k="lanes:forward" v="3"/><tag k="psv:lanes:forward" v="yes|yes|designated"/>
<tag k="oneway" v="yes"/></way>
<way id="537428565"><tag k="lanes" v="4"/><tag k="bicycle:lanes:backward" v="yes|designated"/>
<tag k="psv:lanes:backward" v="yes|designated"/></way>
</osm>"""


def _net2():
    rows = [
        (11886, 20, 2, "fwd", True),  # lanes:forward=1 -> 1
        (2, 21, 3, "fwd", True),  # lanes 3, backward 1, sans forward -> 2
        (3, 22, 2, "fwd", True),  # lanes du réseau (2) != total du way (3) : inchangé, à part
        (4, 23, 2, "fwd", False),  # double sens : comme en v1
        (5, 23, 2, "bwd", False),
        (6, 24, 2, "fwd", True),  # forward 1, une voie réservée : jamais sous 1
        (7, 25, 3, "fwd", True),  # oneway=-1 : sens lus dans le sens de circulation
        (8, 26, 2, "fwd", True),  # sans étiquette de sens : inchangé, pas à part
        (9, 27, 4, "fwd", True),  # forward 3, 1 réservée forward -> 2
        (17482, 537428565, 2, "fwd", False),
        (17483, 537428565, 2, "bwd", False),
    ]
    return pl.DataFrame(
        rows, schema=["edge_id", "osm_way_id", "lanes", "direction", "oneway"], orient="row"
    )


def _run2(tmp_path, v2=True):
    osm = tmp_path / "p2.osm"
    osm.write_text(OSM2)
    net = tmp_path / "n2.parquet"
    _net2().write_parquet(net)
    out, st = tmp_path / "o2.parquet", tmp_path / "s2.json"
    stats = vg.run(net, osm, out, st, v2=v2)
    return pl.read_parquet(out), stats, out


def test_v2_cas(tmp_path):
    t, stats, _ = _run2(tmp_path)
    g = dict(zip(t["edge_id"].to_list(), t["voies_gen"].to_list(), strict=True))
    assert g[11886] == 1
    assert g[2] == 2
    assert g[3] == 2  # inchangé
    assert g[4] == 2 and g[5] == 2
    assert g[6] == 1
    assert g[7] == 1  # oneway=-1 : lanes:backward (1) OSM = sens de circulation
    assert g[8] == 2
    assert g[9] == 2
    assert g[17482] == 2 and g[17483] == 1  # way 537428565 : inchangé par rapport au v1
    assert (t["voies_gen"] >= 1).all()
    assert stats["aretes_a_part_lanes_reseau_differe_du_total"] == 1
    a_part = t.filter(pl.col("a_part"))["edge_id"].to_list()
    assert a_part == [3]


def test_v2_double_sens_et_hors_clause_egaux_v1(tmp_path):
    t2, _, _ = _run2(tmp_path, v2=True)
    t1, _, _ = _run2(tmp_path, v2=False)
    j = t1.join(t2, on="edge_id", suffix="_2")
    touchees = set(t2.filter(pl.col("voies_depart") < pl.col("lanes"))["edge_id"].to_list())
    assert touchees == {11886, 2, 6, 7, 9}
    diff = j.filter(pl.col("voies_gen") != pl.col("voies_gen_2"))["edge_id"].to_list()
    assert set(diff) <= touchees
    assert stats_ecart(t1, t2) == sorted(diff)


def stats_ecart(t1, t2):
    j = t1.join(t2, on="edge_id", suffix="_2")
    return sorted(j.filter(pl.col("voies_gen") != pl.col("voies_gen_2"))["edge_id"].to_list())


def test_v2_deterministe(tmp_path):
    _, _s1, out = _run2(tmp_path)
    h1 = hashlib.sha256(out.read_bytes()).hexdigest()
    _, s2, out = _run2(tmp_path)
    assert hashlib.sha256(out.read_bytes()).hexdigest() == h1 == s2["sha256_sortie"]
