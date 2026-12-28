"""PROGRAMME 2.1 : référence synthétique A (pipeline.feux_reference)."""

import datetime as dt
import itertools
import json

import polars as pl
import pytest

from pipeline import feux_reference as fr
from pipeline import splits_guard as sg

# Paramètres de feux de data/params.toml (valeurs actuelles), recopiés pour le test.
SIG = {
    "yellow_s": 3.0,
    "all_red_s": 2.0,
    "lost_time_per_phase_s": 5.0,
    "min_green_s": 7.0,
    "cycle_min_s": 50.0,
    "cycle_max_s": 90.0,
}


def test_verts_egalent_webster_du_moteur():
    # Même cas que le test Rust `charges_t5_converties_a_tl_5s` : C = 50 s, y = 0,3 / 0,3
    # -> vert effectif 20 s chacun (vert affiché = effectif avec tL = Y + AR = 5 s).
    g, inf = fr.verts(50.0, [0.3, 0.3], [0.0, 0.0], SIG)
    assert g == pytest.approx([20.0, 20.0]) and not inf
    g, inf = fr.verts(90.0, [0.3, 0.1], [0.0, 0.0], SIG)
    assert sum(g) + 2 * 5.0 == pytest.approx(90.0)
    assert g[0] / g[1] == pytest.approx(3.0) and not inf


def test_verts_vert_minimal_et_cycle_exact():
    # Phase sans débit (piétonne) : vert minimal, le reste à l'autre phase, cycle exact.
    g, inf = fr.verts(90.0, [0.2, 0.0], [0.0, 0.0], SIG)
    assert g == pytest.approx([73.0, 7.0]) and not inf
    # Phase à très faible y : relevée au vert minimal, l'autre reprend le reste.
    g, _ = fr.verts(90.0, [0.4, 0.01], [0.0, 0.0], SIG)
    assert g[1] == pytest.approx(7.0) and sum(g) == pytest.approx(80.0)


def test_verts_plancher_de_capacite_et_infaisable():
    # y = 0,5 / 0,05 ; plancher g/C >= 0,5 sur la phase 1 (observée, saturée) : 45 s effectifs.
    g, inf = fr.verts(90.0, [0.5, 0.05], [0.0, 0.5], SIG)
    assert g[1] == pytest.approx(45.0) and g[0] == pytest.approx(35.0) and not inf
    # Planchers 0,6 + 0,6 > (C - temps perdus) / C : signalé, partage proportionnel gardé.
    g, inf = fr.verts(90.0, [0.6, 0.6], [0.6, 0.6], SIG)
    assert inf and g == pytest.approx([40.0, 40.0])


def test_wave_offset_meme_convention_que_le_moteur():
    # Valeurs du test Rust `wave_offset_convention`.
    assert fr.wave_offset(15.0, 5.0, 90.0) == pytest.approx(10.0)
    assert fr.wave_offset(0.0, 5.0, 90.0) == pytest.approx(85.0)
    assert fr.wave_offset(185.0, 5.0, 90.0) == pytest.approx(0.0, abs=1e-9)
    assert fr.wave_offset(-15.0, 5.0, 90.0) == pytest.approx(70.0)
    # Début du vert effectif de la phase 1 : vert 0 + intervert + temps perdu.
    assert fr.eff_start([45.0, 35.0], 1, SIG) == pytest.approx(55.0)
    assert fr.eff_start([45.0, 35.0], 0, SIG) == pytest.approx(5.0)


def test_marches_axe_sans_demi_tour_et_tout_droit():
    # Axe à double sens 0-1-2-3 sur x, plus une branche 1 -> 4 (oblique) portant le même nom.
    xy = {0: (0, 0), 1: (100, 0), 2: (200, 0), 3: (300, 0), 4: (150, 80)}
    e = [(10, 0, 1), (11, 1, 0), (12, 1, 2), (13, 2, 1), (14, 2, 3), (15, 3, 2), (16, 1, 4)]
    axe = pl.DataFrame(e, schema=["edge_id", "u", "v"], orient="row")
    m = fr.marches_axe(axe, xy)
    assert [10, 12, 14] in m  # tout droit à la fourche du nœud 1, pas la branche 16
    assert [15, 13, 11] in m
    assert all(len(set(x)) == len(x) for x in m)
    uv = {r[0]: (r[1], r[2]) for r in e}
    for x in m:  # jamais de demi-tour
        for a, b in itertools.pairwise(x):
            assert uv[b][1] != uv[a][0]


def _split(tmp_path):
    f = tmp_path / "splits.json"
    f.write_text(
        json.dumps(
            {
                "jours": {"calage": ["2025-03-04", "2025-03-05"], "validation": ["2025-03-11"]},
                "stations": {
                    "plis": {"a": [1, 2, 4], "t": [3], "b": [5]},
                    "plis_tenus_a_l_ecart": ["t"],
                    "plis_bordure": ["b"],
                },
            }
        ),
        encoding="utf-8",
    )
    paires = tmp_path / "paires.parquet"
    # 4 est la jumelle K3 de la tenue 3 : sort du calage (ADR-010 p.15).
    pl.DataFrame({"a": [3], "b": [4]}).write_parquet(paires)
    return f, paires


def test_stations_admises_sans_tenue_ni_jumelle(tmp_path, monkeypatch):
    f, paires = _split(tmp_path)
    monkeypatch.setattr(sg, "SPLITS", f)
    days, lots = fr.stations_admises(paires)
    assert lots == {1: "calage", 2: "calage", 5: "bordure"}
    assert days == [dt.date(2025, 3, 4), dt.date(2025, 3, 5)]


def test_stations_admises_refus_sans_split(tmp_path):
    with pytest.raises(SystemExit):
        fr.stations_admises(tmp_path / "absent.parquet")


def test_debit_conception_jours_de_calage_et_pointe_seuls(tmp_path, monkeypatch):
    f, paires = _split(tmp_path)
    monkeypatch.setattr(sg, "SPLITS", f)
    days, lots = fr.stations_admises(paires)

    def ligne(st, jour, h, q):
        return {
            "iu_ac": st,
            "t_start_local": dt.datetime.fromisoformat(f"{jour}T{h:02d}:00:00"),
            "q": q,
            "usable": True,
        }

    rows = [
        ligne(1, "2025-03-04", 8, 400),
        ligne(1, "2025-03-05", 8, 600),  # moyenne 500 à 8 h
        ligne(1, "2025-03-04", 17, 450),
        ligne(1, "2025-03-04", 12, 9000),  # hors pointe : ignorée
        ligne(1, "2025-03-11", 8, 9000),  # jour de validation : ignoré
        ligne(3, "2025-03-04", 8, 9000),  # tenue : jamais demandée
    ]
    c = pl.DataFrame(rows).lazy()
    q = fr.debit_conception(c, sorted(lots), days)
    assert q["iu_ac"].to_list() == [1]
    assert q["q_vph"].to_list() == [500.0]
    assert q["n_jours_min"].to_list() == [1]


def test_arcs_observes_representant_seul():
    se = pl.DataFrame(
        {
            "kind": ["permanent"] * 4,
            "iu_ac": [1, 2, 3, 5],
            "edge_id": [10, 11, 12, 13],
            "usable": [True, False, True, False],
            "k3_role": [None, "doublon_calage", "representant", None],
        }
    )
    a = fr.arcs_observes(se, {1, 2, 3, 5})
    assert a.rows() == [(10, 1), (12, 3)]


# ------------------------------------------------------------ construction de bout en bout

AXE = fr.AXE


def _monde(tmp_path, monkeypatch):
    """Axe à double sens 0-1-2-3-4 (feux en 1, 2, 3), rue transversale entrante 1x -> x."""
    f, _ = _split(tmp_path)
    monkeypatch.setattr(sg, "SPLITS", f)
    proc = tmp_path / "proc"
    proc.mkdir()
    pl.DataFrame({"a": [3], "b": [4]}).write_parquet(proc / fr.PAIRES_K3.name)
    nodes = {k: (652600.0 + 100 * k, 6863000.0) for k in range(5)}
    nodes |= {10 + k: (652600.0 + 100 * k, 6863100.0) for k in (1, 2, 3)}
    pl.DataFrame(
        {
            "node_id": list(nodes),
            "x": [v[0] for v in nodes.values()],
            "y": [v[1] for v in nodes.values()],
        }
    ).write_parquet(proc / "network_nodes.parquet")
    edges = []
    eid = 100
    for k in range(4):
        for u, v in ((k, k + 1), (k + 1, k)):
            edges.append((eid, u, v, 2, "primary", AXE, 30.0, 100.0, f"C{eid}"))
            eid += 1
    for k in (1, 2, 3):
        edges.append((eid, 10 + k, k, 1, "residential", "Rue X", 30.0, 100.0, None))
        eid += 1
    net = pl.DataFrame(
        edges,
        schema=[
            "edge_id",
            "u",
            "v",
            "lanes",
            "highway",
            "name",
            "maxspeed_kmh",
            "length_m",
            "bdtopo_cleabs",
        ],
        orient="row",
    )
    net.write_parquet(proc / fr.NETWORK.name)
    pl.DataFrame(
        {"node_id": [1, 2, 3], "x": [nodes[k][0] for k in (1, 2, 3)], "y": [nodes[1][1]] * 3}
    ).write_parquet(proc / fr.INTERSECTIONS.name)
    pl.DataFrame({"edge_id": net["edge_id"]}).write_parquet(proc / fr.SECTEUR.name)
    pl.DataFrame({"edge_id": net["edge_id"]}).write_parquet(proc / fr.SCORE.name)
    # 100 = 0->1, 102 = 1->2 (est) ; 105 = 3->2 (ouest) ; 108 = 11->1 (transversale)
    pl.DataFrame(
        {
            "kind": ["permanent"] * 4,
            "iu_ac": [1, 1, 5, 3],
            "edge_id": [100, 102, 105, 108],
            "usable": [True] * 4,
            "k3_role": [None] * 4,
        }
    ).write_parquet(proc / fr.SENSORS.name)
    rows = []
    for st, q in ((1, 1200), (5, 300), (3, 9000)):
        for jour in ("2025-03-04", "2025-03-05", "2025-03-11"):
            for h in (8, 17):
                rows.append(
                    {
                        "iu_ac": st,
                        "t_start_local": dt.datetime.fromisoformat(f"{jour}T{h:02d}:00:00"),
                        "q": q,
                        "usable": True,
                    }
                )
    pl.DataFrame(rows).write_parquet(proc / fr.COUNTS.name)
    (proc / fr.PARAMS.name).write_text(
        json.dumps(
            {
                "signals": SIG | {"design_flow_ratio": {"default": 0.15, "primary": 0.35}},
                "supply": {"saturation_flow_vphgpl": 1800.0},
            }
        ),
        encoding="utf-8",
    )
    audit_rows = []
    for k in (1, 2, 3):
        ins = net.filter(pl.col("v") == k)
        for e, name in ins.select("edge_id", "name").iter_rows():
            audit_rows.append(
                {"node_id": k, "edge_id": e, "n_phases": 2, "phase": 0 if name == AXE else 1}
            )
    audit = tmp_path / "audit.csv"
    pl.DataFrame(audit_rows).write_csv(audit)
    run = tmp_path / "run"
    run.mkdir()
    eh = pl.DataFrame(
        {
            "edge_id": net["edge_id"].to_list() * 2,
            "hour": [8] * net.height + [17] * net.height,
            "seed": [101] * (2 * net.height),
            "flow_veh": [180] * (2 * net.height),
        }
    )
    eh_path = run / "edges_hourly.parquet"
    eh.write_parquet(eh_path)
    geo = {
        "type": "FeatureCollection",
        "features": [
            {"properties": {"cleabs": f"C{e}", "largeur_de_chaussee": 12}} for e in range(100, 108)
        ],
    }
    bd = tmp_path / "bdtopo.geojson"
    bd.write_text(json.dumps(geo), encoding="utf-8")
    monkeypatch.setattr(fr, "BDTOPO", bd)
    return proc, audit, eh_path, run


def _prov(run, eh_path, **kw):
    p = {
        "statut": "termine",
        "signal_plans": None,
        "out_sha256": fr._sha256(eh_path),
        "seeds": [101],
    }
    (run / "provenance_demande.json").write_text(json.dumps(p | kw), encoding="utf-8")


def test_construction_bout_en_bout(tmp_path, monkeypatch):
    proc, audit, eh, run = _monde(tmp_path, monkeypatch)
    _prov(run, eh)
    out = tmp_path / "out"
    st = fr.build(
        audit,
        eh,
        proc=proc,
        out_plans=out / "p.parquet",
        out_stats=out / "s.json",
        out_csv=out / "d.csv",
        verif=True,
        log=lambda *_: None,
    )
    assert st["verif"]["conforme"]
    assert st["plans"] == 3 and st["etiquette"] == fr.LABEL
    # Station tenue (3) et jours hors calage jamais utilisés ; bordure (5) et calage (1) oui.
    assert st["stations_utilisees_ids"] == [1, 5]
    p = pl.read_parquet(out / "p.parquet")
    assert set(p["source"]) == {fr.LABEL} and set(p["cycle_s"]) == {90.0}
    for node in (1, 2, 3):
        g = p.filter(pl.col("node_id") == node).group_by("phase").agg(pl.col("green_s").first())
        assert g["green_s"].sum() + 2 * 5.0 == pytest.approx(90.0)
    # Onde : sens est (station 1 à 1 200 véh/h > station 5 à 300) ; décalages = parcours à vide.
    assert st["onde"]["sens_servi"] in (1, -1)
    feux = st["onde"]["feux"]
    assert [f["node_id"] for f in feux] == [1, 2, 3]
    assert [f["t_s"] for f in feux] == pytest.approx([0.0, 12.0, 24.0])
    d = pl.read_csv(out / "d.csv")
    assert d.filter(pl.col("phase_onde")).height == 3
    o = d.filter(pl.col("phase_onde")).sort("node_id")["offset_s"].to_list()
    assert [(o[i] - o[0]) % 90.0 for i in range(3)] == pytest.approx([0.0, 12.0, 24.0])
    # y observé : 1 200 / (2 x 1 800) sur l'approche est du feu 1.
    y1 = d.filter((pl.col("node_id") == 1) & (pl.col("phase") == 0))["y_phase"][0]
    assert y1 == pytest.approx(1200 / 3600, abs=1e-6)
    # Plancher piéton APPLIQUÉ (v3) : traversée de l'axe (12 m) pendant la phase transversale
    # -> 6 + 12 / 1 - 5 = 13 s ; aucun vert sous son plancher, aucun nœud infaisable.
    assert d.filter(pl.col("phase") == 1)["plancher_pieton_s"].to_list() == pytest.approx(
        [13.0] * 3
    )
    assert d.filter(pl.col("phase") == 1)["traversee_m"].to_list() == pytest.approx([12.0] * 3)
    assert (d["green_s"] >= d["plancher_pieton_s"] - 1e-6).all()
    assert not d["sous_plancher_pieton"].any()
    pp_st = st["plancher_pieton"]
    assert pp_st["noeuds_pieton_infaisable"] == [] and pp_st["phases_sous_plancher"] == 0
    assert (pp_st["vert_pieton_min_s"], pp_st["degagement_mps"]) == (6.0, 1.0)
    assert len(pp_st["bdtopo_sha256"]) == 64
    # Refus d'écraser.
    with pytest.raises(SystemExit):
        fr.build(
            audit,
            eh,
            proc=proc,
            out_plans=out / "p.parquet",
            out_stats=out / "s.json",
            out_csv=out / "d.csv",
        )


def test_refus_run_a_priori_non_reference_c(tmp_path, monkeypatch):
    proc, audit, eh, run = _monde(tmp_path, monkeypatch)
    _prov(run, eh, signal_plans={"name": "x", "sha256": "0"})
    with pytest.raises(ValueError, match="reference C"):
        fr.build(
            audit,
            eh,
            proc=proc,
            out_plans=tmp_path / "a",
            out_stats=tmp_path / "b",
            out_csv=tmp_path / "c",
        )
    _prov(run, eh, out_sha256="0" * 64)
    with pytest.raises(ValueError, match="empreinte"):
        fr.build(
            audit,
            eh,
            proc=proc,
            out_plans=tmp_path / "a",
            out_stats=tmp_path / "b",
            out_csv=tmp_path / "c",
        )


def test_main_cli(tmp_path, monkeypatch):
    proc, audit, eh, run = _monde(tmp_path, monkeypatch)
    _prov(run, eh)
    monkeypatch.setattr(fr, "PROC", proc)
    calls = {}
    monkeypatch.setattr(fr, "build", lambda *a, **k: calls.update(a=a, k=k))
    assert fr.main(["--audit", str(audit), "--apriori", str(eh), "--verif"]) == 0
    assert calls["k"]["verif"] is True
