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
