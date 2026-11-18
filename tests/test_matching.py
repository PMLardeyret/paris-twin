"""Tests de pipeline.matching sur un mini-réseau synthétique (L93) et un bout en bout minimal."""

import datetime as dt
import json
import re

import polars as pl
import pytest
import shapely
from pyproj import Transformer
from shapely.geometry import LineString

from pipeline import matching as m

X0, Y0 = 650000.0, 6860000.0


def edges_df(specs):
    """specs : (edge_id, u, v, name, way, [(dx, dy), ...]) -> DataFrame du réseau."""
    rows = []
    for eid, u, v, name, way, pts in specs:
        xy = [[X0 + dx, Y0 + dy] for dx, dy in pts]
        rows.append(
            {
                "edge_id": eid, "u": u, "v": v, "name": name, "osm_way_id": way,
                "length_m": LineString(xy).length, "geom_xy": json.dumps(xy),
            }
        )  # fmt: skip
    return pl.DataFrame(rows, schema_overrides={"edge_id": pl.Int32})


def arc(pts, libelle="Rue Test", amont=None, aval=None):
    return {
        "geom": LineString([(X0 + x, Y0 + y) for x, y in pts]),
        "libelle": libelle, "libelle_nd_amont": amont, "libelle_nd_aval": aval,
    }  # fmt: skip


EAST = [(0, 0), (200, 0)]
NET = m.Network(edges_df([(0, 1, 2, "Rue Test", 10, EAST)]))


def test_tokens_handles_accents_aliases_and_generic_words():
    assert m.tokens("Bd_de_l'Hôpital") == {"hopital"}
    assert m.tokens("Pl_de_la_Nation-Face_7") == {"nation"}
    assert m.tokens("CF0245_310 rue de Vaugirard") == {"vaugirard"}
    assert m.tokens(None) == set()


def test_straight_arc_is_matched():
    r = m.match_arc(arc([(20, 3), (180, 3)]), NET)
    assert r["status"] == "matched" and r["edges"] == [0]
    assert r["coverage"] >= 0.8 and r["hausdorff_m"] <= 20


def test_opposite_direction_is_not_matched_and_reverse_is_reported():
    r = m.match_arc(arc([(180, 3), (20, 3)]), NET)
    assert r["status"] == "unmatched" and r["edges"] == []
    assert r["reverse_coverage"] > 0.9


def test_no_candidate_beyond_buffer():
    r = m.match_arc(arc([(20, 40), (180, 40)]), NET)
    assert r["status"] == "unmatched" and "aucun_candidat" in r["reasons"][0]


def test_parallel_rival_makes_it_ambiguous_not_forced():
    net = m.Network(
        edges_df([(0, 1, 2, "Rue Test", 10, EAST), (1, 3, 4, "Rue Test", 11, [(0, 4), (200, 4)])])
    )
    r = m.match_arc(arc([(20, 1), (180, 1)]), net)
    assert r["n_rivals"] == 1 and r["status"] == "ambiguous"
    assert any(x.startswith("rival_") for x in r["reasons"])


def test_hausdorff_above_20_m_is_ambiguous():
    # l'arête s'arrête à 105 m, l'arc continue jusqu'à 130 m : couverture 0,8 mais écart > 20 m
    net = m.Network(edges_df([(0, 1, 2, "Rue Test", 10, [(0, 0), (105, 0)])]))
    r = m.match_arc(arc([(0, 1), (130, 1)]), net)
    assert r["hausdorff_m"] > 20
    assert r["status"] == "ambiguous"
    assert any(x.startswith("hausdorff_") for x in r["reasons"])


def test_name_discordance_is_ambiguous_but_node_name_rescues():
    r = m.match_arc(arc([(20, 3), (180, 3)], libelle="Avenue Autre"), NET)
    assert r["status"] == "ambiguous" and "nom_discordant" in r["reasons"]
    net = m.Network(
        edges_df(
            [
                (0, 1, 2, "Rue Test", 10, EAST),
                (1, 2, 5, "Rue Autre Part", 12, [(200, 0), (200, 90)]),
            ]
        )
    )
    r = m.match_arc(arc([(20, 3), (180, 3)], libelle="Avenue Autre", aval="Rue_Autre"), net)
    assert "nom_discordant" not in r["reasons"]


def test_multi_edge_chain_much_longer_than_arc_is_ambiguous():
    pts1, pts2 = [(0, 0), (200, 0)], [(200, 0), (400, 0)]
    net = m.Network(edges_df([(0, 1, 2, "Rue Test", 10, pts1), (1, 2, 3, "Rue Test", 10, pts2)]))
    r = m.match_arc(arc([(150, 2), (250, 2)]), net)
    assert len(r["edges"]) == 2 and r["chaine_longue"]
    assert r["status"] == "ambiguous"


def test_single_edge_longer_than_arc_is_ambiguous_but_relaxed_matched():
    r = m.match_arc(arc([(90, 2), (130, 2)]), NET)  # arc 40 m sur une arête de 200 m
    assert r["status"] == "ambiguous" and r["chaine_longue"] is True
    assert r["reasons"][0].startswith("chaine_trop_longue")
    assert r["matched_assoupli"] is True  # sensibilité seulement


# ------------------------------------------------------------------ points multimodaux
def test_decode_point_and_imputation_by_prefix(tmp_path):
    p = shapely.to_wkb(shapely.Point(2.35, 48.85))
    df = pl.DataFrame(
        {
            "id_site": ["100", "100_0", "200", "3002025-12-23 00:00"],
            "label": ["12 rue Test", None, None, None],
            "coordonnees_geo": [p, None, None, None],
        }
    )
    f = tmp_path / "mm.parquet"
    df.write_parquet(f)
    s = m.load_multimodal_sites(f).sort("id_site")
    assert s["id_site"].to_list() == ["100", "100_0", "200"]  # id corrompu exclu
    r = s.filter(pl.col("id_site") == "100_0").row(0, named=True)
    assert r["coord_imputee"] is True and r["lon"] == pytest.approx(2.35)
    assert r["label"] == "12 rue Test"
    assert s.filter(pl.col("id_site") == "200")["lon"][0] is None  # non imputable
    assert m.decode_point(b"") is None and m.decode_point(None) is None


def test_imputed_point_is_never_plainly_matched():
    ok = m.match_point({"x": X0 + 50, "y": Y0 + 3, "label": "5 rue Test"}, NET)
    assert ok["status"] == "matched" and ok["edges"] == [0]
    imp = m.match_point(
        {"x": X0 + 50, "y": Y0 + 3, "label": "5 rue Test", "coord_imputee": True}, NET
    )
    assert imp["status"] == "ambiguous"
    assert "coordonnees_imputees_a_controler" in imp["reasons"]
    none = m.match_point({"x": None, "y": None}, NET)
    assert none["status"] == "unmatched" and none["reasons"] == ["exclu_sans_coordonnees"]


# ------------------------------------------------------------------ doublons / représentants
def counts_df(series):
    rows = []
    t0 = dt.datetime(2025, 3, 4, 0, tzinfo=dt.UTC)
    for iu, qs in series.items():
        for h, q in enumerate(qs):
            rows.append({"iu_ac": iu, "t_start_utc": t0 + dt.timedelta(hours=h), "q": q,
                         "usable": True})  # fmt: skip
    return pl.DataFrame(rows, schema={"iu_ac": pl.Int32, "t_start_utc": pl.Datetime("us", "UTC"),
                                      "q": pl.Float32, "usable": pl.Boolean})  # fmt: skip


def test_q_groups_identical_series_only():
    g = m.q_groups(counts_df({1: [10.0, 20.0], 2: [10.0, 20.0], 3: [10.0, 21.0], 4: [None, None]}))
    d = dict(zip(g["iu_ac"], g["q_group"]))
    assert d[1] == d[2] == 1 and d[3] == 3 and 4 not in d


def test_representative_is_matched_member_first_others_observe_false():
    st = pl.DataFrame(
        {
            "iu_ac": [1, 2, 3, 4, 5, 6],
            "status": ["ambiguous", "matched", "matched", "unmatched", "ambiguous", "matched"],
            "q_group": [1, 1, 1, 4, 5, None],
        },
        schema={"iu_ac": pl.Int64, "status": pl.String, "q_group": pl.Int32},
    )
    r = {x["iu_ac"]: x for x in m.choose_representatives(st).iter_rows(named=True)}
    assert r[2]["observe"] is True and r[1]["observe"] is False and r[3]["observe"] is False
    assert r[4]["observe"] is True and r[5]["observe"] is True  # groupes d'un seul membre
    assert r[6]["observe"] is None  # pas de série q
    # un seul représentant par groupe
    groups = [x for x in r.values() if x["q_group"] == 1 and x["observe"]]
    assert len(groups) == 1


# ------------------------------------------------------------------ bout en bout
def test_run_end_to_end_no_sum_per_edge_and_one_observed_per_group(tmp_path):
    tr = Transformer.from_crs(2154, 4326, always_xy=True)

    def wgs(pts):
        return [list(tr.transform(X0 + x, Y0 + y)) for x, y in pts]

    ref_rows = []
    for iu, pts in {
        1: [(20, 3), (180, 3)],
        2: [(30, 3), (170, 3)],
        3: [(20, 40), (180, 40)],
    }.items():
        c = wgs(pts)
        ref_rows.append(
            [str(iu), "1996-01-01T00:00:00+00:00", "2023-01-01T00:00:00+00:00", "Rue_Test",
             "2", "n2", "1", "n1", f"{c[0][1]:f}, {c[0][0]:f}",
             json.dumps({"coordinates": c, "type": "LineString"})]
        )  # fmt: skip
    ref = tmp_path / "ref.csv"
    head = "iu_ac;date_debut;date_fin;libelle;iu_nd_aval;libelle_nd_aval;iu_nd_amont;"
    head += "libelle_nd_amont;geo_point_2d;geo_shape\n"
    ref.write_text(
        head
        + "\n".join(
            ";".join(r[:-1]) + ";" + '"' + r[-1].replace('"', '""') + '"' for r in ref_rows
        ),
        encoding="utf-8",
    )
    # stations 1 et 2 = même série (doublon) ; station 3 : série distincte, hors tampon
    counts = counts_df({1: [5.0, 6.0], 2: [5.0, 6.0], 3: [1.0, 2.0]})
    cpath = tmp_path / "counts.parquet"
    counts.write_parquet(cpath)
    lon, lat = tr.transform(X0 + 50, Y0 + 3)
    mm = tmp_path / "mm.parquet"
    pl.DataFrame(
        {"id_site": ["7"], "label": ["1 rue Test"],
         "coordonnees_geo": [shapely.to_wkb(shapely.Point(lon, lat))]}
    ).write_parquet(mm)  # fmt: skip
    net = tmp_path / "net.parquet"
    edges_df([(0, 1, 2, "Rue Test", 10, EAST)]).write_parquet(net)
    out = tmp_path / "out"
    stats = m.run(2025, ref, mm, cpath, net, out)
    df = pl.read_parquet(out / "sensor_edges.parquet")
    perm = df.filter(pl.col("kind") == "permanent")
    assert stats["independantes"] == 2 and stats["observe_false"] == 1
    # le représentant du doublon est le plus petit iu_ac apparié ; l'autre observe=False
    assert perm.filter(pl.col("iu_ac") == 1)["observe"][0] is True
    assert perm.filter(pl.col("iu_ac") == 2)["observe"][0] is False
    assert perm.filter(pl.col("iu_ac") == 3)["status"][0] == "unmatched"
    assert perm.filter(pl.col("iu_ac") == 3)["edge_id"][0] is None
    # aucune mesure ni somme dans la table ; une ligne par (station, arête)
    assert not {"q", "q_sum", "debit", "flow"} & set(df.columns)
    assert df.select(["kind", "station", "edge_id"]).is_unique().all()
    # un seul observe=True par groupe q
    assert (
        perm.filter(pl.col("observe")).unique("station").group_by("q_group").len()["len"].max() == 1
    )
    assert (out / "matching_report.md").read_text(encoding="utf-8").startswith("# Rapport")
    mmr = df.filter(pl.col("kind") == "multimodal")
    assert mmr["status"][0] == "matched" and mmr["coord_imputee"][0] is False
    # usable = matched strict ET observe ; usable_sensibilite = assoupli ; matched => assoupli
    assert (df["usable"] == ((df["status"] == "matched") & df["observe"].fill_null(False))).all()
    assert df.filter(pl.col("usable"))["matched_assoupli"].all()
    assert df.filter(pl.col("usable"))["usable_sensibilite"].all()
    assert mmr["usable"][0] is True and mmr["usable_sensibilite"][0] is True


def test_fiche_draws_are_seeded_and_stratified():
    from pipeline import fiche

    st = [str(i) for i in range(100)]
    assert fiche.draw_matched(st, 10, 1) == fiche.draw_matched(list(reversed(st)), 10, 1)
    assert len(set(fiche.draw_matched(st, 10, 1))) == 10
    items = [(str(i), "a" if i < 50 else "b") for i in range(100)]
    pick = fiche.draw_by_reason(items, 6, 3)
    assert sorted(int(p) < 50 for p in pick) == [False] * 3 + [True] * 3
    assert pick == fiche.draw_by_reason(items, 6, 3)


# ------------------------------------------------------------------ frontières (mutants)
def _tail_case(edge_end):
    """Arc de 200 m ; l'arête s'arrête à `edge_end` : le dernier point d'arc en est à ~200-edge_end."""
    net = m.Network(edges_df([(0, 1, 2, "Rue Test", 10, [(0, 0), (edge_end, 0)])]))
    return m.match_arc(arc([(0, 1), (200, 1)]), net)


def test_hausdorff_frontier_19_m_matched_21_m_ambiguous():
    ok = _tail_case(181)  # écart ~19,03 m, couverture 0,90
    assert 18.5 < ok["hausdorff_m"] < 19.5 and ok["status"] == "matched"
    ko = _tail_case(179)  # écart ~21,02 m, couverture 0,88
    assert 20.5 < ko["hausdorff_m"] < 21.5 and ko["status"] == "ambiguous"
    assert any(x.startswith("hausdorff_") for x in ko["reasons"])


def test_coverage_between_half_and_eight_tenths_is_ambiguous():
    net = m.Network(edges_df([(0, 1, 2, "Rue Test", 10, [(0, 0), (27, 0)])]))
    r = m.match_arc(arc([(0, 1), (45, 1)]), net)  # couverture 0,6, écart ~18 m
    assert r["coverage"] == pytest.approx(0.6) and r["hausdorff_m"] < 20
    assert r["status"] == "ambiguous" and "couverture_partielle_0.60" in r["reasons"]


def test_coverage_below_half_is_unmatched_not_ambiguous():
    net = m.Network(edges_df([(0, 1, 2, "Rue Test", 10, [(0, 0), (30, 0)])]))
    r = m.match_arc(arc([(0, 1), (100, 1)]), net)  # couverture ~0,33
    assert 0 < r["coverage"] < 0.5
    assert r["status"] == "unmatched" and r["reasons"][0].startswith("couverture_")


def _two_edges(l1, l2):
    return m.Network(
        edges_df(
            [
                (0, 1, 2, "Rue Test", 10, [(0, 0), (l1, 0)]),
                (1, 2, 3, "Rue Test", 10, [(l1, 0), (l1 + l2, 0)]),
            ]
        )
    )


def test_chain_ratio_frontier_150_matched_151_ambiguous():
    # arc de 100 m (x 10 -> 110) ; chaîne de 150 m (limite incluse) puis 151 m
    ok = m.match_arc(arc([(10, 2), (110, 2)]), _two_edges(75, 75))
    assert ok["chain_len_m"] == pytest.approx(150) and ok["arc_len_m"] == pytest.approx(100)
    assert ok["chaine_longue"] is False and ok["status"] == "matched"
    ko = m.match_arc(arc([(10, 2), (110, 2)]), _two_edges(76, 75))
    assert ko["chain_len_m"] == pytest.approx(151)
    assert ko["chaine_longue"] is True and ko["status"] == "ambiguous"


def test_relaxed_slack_30_m_only_in_sensitivity_column():
    # chaîne 160 m : > 150 (strict : ambiguë) mais <= 180 (assouplie : matched)
    r = m.match_arc(arc([(10, 2), (110, 2)]), _two_edges(80, 80))
    assert r["status"] == "ambiguous" and r["matched_assoupli"] is True
    # chaîne 190 m > 180 : ambiguë aussi sous la règle assouplie
    r2 = m.match_arc(arc([(10, 2), (110, 2)]), _two_edges(95, 95))
    assert r2["status"] == "ambiguous" and r2["matched_assoupli"] is False


def test_symmetric_hausdorff_penalises_chain_longer_than_arc():
    from pipeline import hausdorff_sym as h

    a = LineString([(0, 0), (100, 0)])
    assert h.symmetric_hausdorff(a, LineString([(0, 3), (100, 3)])) == pytest.approx(3, abs=0.01)
    # l'orientée arc -> chaîne vaut 0 ; la symétrique voit les 100 m en trop
    assert h.symmetric_hausdorff(a, LineString([(0, 0), (200, 0)])) == pytest.approx(100, abs=1.1)


def test_representative_prefers_ambiguous_over_unmatched():
    st = pl.DataFrame(
        {"iu_ac": [7, 8], "status": ["unmatched", "ambiguous"], "q_group": [7, 7]},
        schema={"iu_ac": pl.Int64, "status": pl.String, "q_group": pl.Int32},
    )
    r = {x["iu_ac"]: x["observe"] for x in m.choose_representatives(st).iter_rows(named=True)}
    assert r == {7: False, 8: True}


def test_q_groups_same_values_at_different_hours_are_distinct():
    t0 = dt.datetime(2025, 3, 4, 0, tzinfo=dt.UTC)
    rows = [
        {"iu_ac": iu, "t_start_utc": t0 + dt.timedelta(hours=h0 + k), "q": q, "usable": True}
        for iu, h0 in ((1, 0), (2, 5))
        for k, q in enumerate([10.0, 20.0])
    ]
    schema = {"iu_ac": pl.Int32, "t_start_utc": pl.Datetime("us", "UTC"), "q": pl.Float32,
              "usable": pl.Boolean}  # fmt: skip
    g = m.q_groups(pl.DataFrame(rows, schema=schema))
    assert g["q_group"].n_unique() == 2


def test_multimodal_matched_implies_matched_assoupli():
    net = m.Network(edges_df([(0, 1, 2, "Rue Test", 10, EAST)]))
    ok = m.match_point(
        {"x": X0 + 100, "y": Y0 + 3, "label": "Rue Test", "coord_imputee": False}, net
    )
    assert ok["status"] == "matched" and ok["matched_assoupli"] is True
    imp = m.match_point(
        {"x": X0 + 100, "y": Y0 + 3, "label": "Rue Test", "coord_imputee": True}, net
    )
    assert imp["status"] == "ambiguous" and imp["matched_assoupli"] is False


def test_q_hash_distinguishes_values_above_127():
    t0 = dt.datetime(2025, 3, 4, 0, tzinfo=dt.UTC)
    schema = {"iu_ac": pl.Int32, "t_start_utc": pl.Datetime("us", "UTC"), "q": pl.Float32,
              "usable": pl.Boolean}  # fmt: skip
    rows = [
        {"iu_ac": iu, "t_start_utc": t0 + dt.timedelta(hours=k), "q": q, "usable": True}
        for iu, qs in ((1, [200.0, 300.0]), (2, [200.0 + 256, 300.0 + 256]))
        for k, q in enumerate(qs)
    ]
    g = m.q_groups(pl.DataFrame(rows, schema=schema))
    assert g["q_group"].n_unique() == 2


_GUARD = re.compile(
    r"""(?:col\(\s*["'](?:observe|status)["']\s*\)"""  # pl.col( "observe")
    r"""|\[\s*["'](?:observe|status)["']\s*\]"""  # df["status"]
    r"""|\.(?:observe|status)\b)"""  # df.status
)


def _guard_violations(root):
    return sorted(
        f.relative_to(root).as_posix()
        for f in root.rglob("*.py")
        if f.name != "matching.py" and _GUARD.search(f.read_text(encoding="utf-8"))
    )


def test_garde_fou_no_module_filters_on_observe_or_status_outside_matching():
    # garde-fou seulement : la vraie protection est la colonne `usable`
    from pathlib import Path

    root = Path(m.__file__).parent
    assert not _guard_violations(root), "filtrer sur usable, pas sur observe/status"


def test_garde_fou_detects_bypasses_in_a_fake_module(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "a.py").write_text('x = df.filter(pl.col( "observe"))\n', encoding="utf-8")
    (tmp_path / "b.py").write_text('y = df["status"] == "matched"\n', encoding="utf-8")
    (tmp_path / "c.py").write_text("z = df.status\n", encoding="utf-8")
    (tmp_path / "ok.py").write_text('w = df.filter(pl.col("usable"))\n', encoding="utf-8")
    (tmp_path / "matching.py").write_text('v = pl.col("status")\n', encoding="utf-8")
    assert _guard_violations(tmp_path) == ["b.py", "c.py", "sub/a.py"]
