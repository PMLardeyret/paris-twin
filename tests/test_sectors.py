"""Tests de pipeline.sectors sur des points synthetiques (grille de 250 m, fenetre de 1 500 m)."""

import numpy as np

from pipeline import sectors


def make(st, ix, loin=None, default=None):
    st = np.asarray(st, float).reshape(-1, 2)
    ix = np.asarray(ix, float).reshape(-1, 2)
    ed = np.array([[100.0, 100.0], [4000.0, 4000.0]])
    return sectors.compute_windows(
        (st[:, 0], st[:, 1]),
        (ix[:, 0], ix[:, 1]),
        (ed[:, 0], ed[:, 1]),
        np.array([1000.0, 2000.0]),
        np.array([True, False]) if default is None else np.asarray(default),
        np.zeros(len(ix), bool) if loin is None else np.asarray(loin),
        origin=(0.0, 0.0),
    )


def test_window_sum_matches_bruteforce():
    rng = np.random.default_rng(1)
    g = rng.integers(0, 5, (20, 20)).astype(float)
    s = sectors._window_sum(g, 6)
    assert s.shape == (15, 15)
    assert s[3, 4] == g[3:9, 4:10].sum()


def test_threshold_boundaries():
    # 30 stations / 20 carrefours dans la meme fenetre : valide ; 29 / 20 ou 30 / 19 : non
    pts = lambda n: [(500.0 + k, 500.0) for k in range(n)]
    assert make(pts(30), pts(20))["valide"][0, 0]
    assert not make(pts(29), pts(20))["valide"].any()
    assert not make(pts(30), pts(19))["valide"].any()


def test_window_edge_is_half_open():
    # un point a x = 1 500 exactement est hors de la fenetre [0, 1500[
    w = make([(1500.0, 10.0)] * 1, [(10.0, 10.0)])
    assert w["stations"][0, 0] == 0
    assert w["stations"][0, 1] == 1


def test_score_and_shares():
    w = make([(500.0, 500.0)] * 10, [(500.0, 500.0)] * 4, loin=[True, False, False, False])
    assert w["part_loin"][0, 0] == 0.25
    assert w["part_defaut"][0, 0] == 1.0  # seule l'arete a 100 m est dans la fenetre, par defaut
    assert w["score"][0, 0] == 0.0
    assert w["km"][0, 0] == 1.0


def test_zones_distinct_ranked_and_capped():
    pts = [(500.0 + k, 500.0) for k in range(40)]
    far = [(9000.0 + k, 9000.0) for k in range(40)]
    far2 = [(500.0 + k, 20000.0) for k in range(40)]
    allp = pts + far + far2
    w = make(allp, allp, default=[False, False])
    z = sectors.pick_zones(w)
    assert len(z) == 3
    sc = [w["score"][a["j"], a["i"]] for a in z]
    assert sc == sorted(sc, reverse=True)
    cells = [(a["j"], a["i"]) for a in z]
    for a in range(3):
        for b in range(a + 1, 3):
            d = max(abs(cells[a][0] - cells[b][0]), abs(cells[a][1] - cells[b][1]))
            assert d > 9  # > 2 250 m
    assert len(sectors.pick_zones(w, max_zones=2)) == 2


def test_no_valid_window_no_zone():
    assert sectors.pick_zones(make([(10.0, 10.0)], [(10.0, 10.0)])) == []


def test_defauts_m2_v2_sans_ecraser_v14():
    # M2 : capteurs v2 (K3) par défaut ; la version V1.4 (capteurs v1) n'est jamais écrasée
    assert sectors.SENSORS.name == "sensor_edges_v2.parquet"
    assert sectors.NETWORK.name == "network_paris_v12c_v3.parquet"
    assert sectors.OUT.name == "secteurs_candidats_v3.parquet"
    assert sectors.HTML_OUT.name == "secteurs_candidats_v3.html"


def test_voies_defaut_v3_puis_v12():
    import polars as pl

    v3 = pl.DataFrame(
        {"source_voies": ["defaut", "osm", "regle_1_voie"], "lanes_source": ["osm"] * 3}
    )
    assert sectors.voies_defaut(v3).tolist() == [True, False, False]
    v12 = pl.DataFrame({"lanes_source": ["default", "osm"]})
    assert sectors.voies_defaut(v12).tolist() == [True, False]
