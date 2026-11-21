"""Tests V1.2c de pipeline.intersections.attach sur un mini-graphe synthétique (L93)."""

import polars as pl

from pipeline import intersections as ix


def nodes_edges():
    # carrefour 1 (deg 3) à (0,0) ; noeud 2 (deg 2, à mi-tronçon) à (200,0) ; noeud 3 à (400,0) ;
    # noeud 4 (deg 3) à (0,300) ; noeuds de bout 5 à 9 (4 a 3 voisins).
    xy = {
        1: (0, 0),
        2: (200, 0),
        3: (400, 0),
        4: (0, 300),
        5: (-100, 0),
        6: (0, -100),
        7: (500, 0),
        8: (100, 300),
        9: (-100, 300),
    }
    nodes = pl.DataFrame(
        {
            "node_id": list(xy), "osm_id": list(xy),
            "x": [float(v[0]) for v in xy.values()], "y": [float(v[1]) for v in xy.values()],
            "signal_osm": [False] * 9, "bordure": [False] * 9,
        }
    )  # fmt: skip
    ed = [(1, 2), (2, 3), (3, 7), (1, 5), (1, 6), (1, 4), (4, 1), (4, 8), (4, 9)]
    edges = pl.DataFrame({"u": [a for a, _ in ed], "v": [b for _, b in ed]})
    return nodes, edges


def groupes(rows):
    return pl.DataFrame(
        [
            {"ouvrage": f"{g}-{i}", "x": x, "y": y, "n_lampes": 1, "groupe": g}
            for g, pts in rows.items()
            for i, (x, y) in enumerate(pts)
        ],
        schema_overrides={"groupe": pl.Int32},
    )


def test_corrections_et_marquage():
    nodes, edges = nodes_edges()
    g = groupes(
        {
            0: [
                (3, 2),
                (-3, 2),
            ],  # centre à 3,6 m du noeud 1 : rattachement par le centroïde
            # centre (0,220) à 80 m du noeud 4 (loin) mais deux ouvrages à <= 30 m du noeud 4
            1: [(0, 290), (0, 270), (0, 100)],
            2: [(200, 4)],  # feu de traversée à mi-tronçon : seul le noeud interne 2 est proche
        }
    )
    inter = ix.attach(g, nodes, edges).sort("node_id")
    by = {r["node_id"]: r for r in inter.iter_rows(named=True)}
    assert by[1]["rattachement"] == "centroide" and not by[1]["loin"]
    assert by[4]["rattachement"] == "ouvrage" and not by[4]["loin"] and by[4]["loin_avant_v12c"]
    assert by[4]["dist_noeud_m"] <= 30 and by[4]["dist_centroide_avant_m"] > 50
    r2 = by[2]
    assert r2["rattachement"] == "noeud_interne" and not r2["loin"] and r2["dist_noeud_m"] <= 50
    assert inter.height == 3 and not inter["loin"].any()
    # hors graphe : jamais rattaché de force, marqué `loin`
    far = ix.attach(groupes({3: [(1000, 1000)]}), nodes, edges)
    assert far["rattachement"].to_list() == ["loin_non_corrige"] and far["loin"][0]
    assert far["dist_noeud_m"][0] > 1000


def test_load_cluster_rapproche_et_main(tmp_path):
    csv = tmp_path / "feux.csv"
    lines = ["ouvrage;lampe;c2;categorie;c4;x;y"]
    for o, lampe, cat, x, y in [
        ("A", "a1", "Feux Tricolores", 2, 2),
        ("A", "a2", "Feux Tricolores", -2, 2),
        ("B", "b1", "Feux Tricolores de Façade", 200, 4),
        ("C", "c1", "Autre", 5, 5),  # catégorie exclue
        ("D", "d1", "Feux Tricolores", "", 5),  # sans coordonnée
    ]:
        lines.append(f"{o};{lampe};x;{cat};x;{x};{y}")
    csv.write_text("\n".join(lines), encoding="utf-8")
    ouv, n = ix.load_ouvrages(csv)
    assert ouv["ouvrage"].to_list() == ["A", "B"] and n == 3
    assert ouv.filter(pl.col("ouvrage") == "A")["n_lampes"][0] == 2
    grp = ix.cluster(ouv)
    assert grp["groupe"].n_unique() == 2
    nodes, edges = nodes_edges()
    nodes = nodes.with_columns(signal_osm=pl.col("node_id") == 1)
    inter = ix.attach(grp, nodes, edges)
    rap = ix.rapproche_osm(ouv, nodes, inter)
    assert rap.height == 1 and rap["ouvrage_a_moins_de_50m"][0] and rap["sur_carrefour_ville"][0]
    d = tmp_path / "net"
    d.mkdir()
    nodes.write_parquet(d / "network_nodes.parquet")
    edges.write_parquet(d / "network_paris.parquet")
    ix.main(["--feux", str(csv), "--network-dir", str(d), "--out-dir", str(d / "out")])
    assert (d / "out" / "intersections_v12c.parquet").exists()
    assert (d / "out" / "feux_osm_evesa_v12c.parquet").exists()
    assert not (d / "out" / "intersections.parquet").exists()  # l'original n'est jamais écrit
    assert (d / "out" / "intersections_stats_v12c.json").exists()
