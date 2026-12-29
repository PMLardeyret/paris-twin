"""Rapport simulé vs observé (V1.8) : GEH, bandes TAG, états, jointure, Edie ; cas jouets."""

import datetime as dt
import json
import math
import re

import numpy as np
import polars as pl
import pytest

from pipeline import calib_report as cr


def test_geh_valeurs_connues():
    # M=150, C=100 : sqrt(2*50^2/250) = sqrt(20)
    assert cr.geh(150, 100) == pytest.approx(math.sqrt(20))
    # symétrique, nul si égal, nul si M=C=0 (pas de NaN)
    assert cr.geh(100, 150) == pytest.approx(math.sqrt(20))
    assert cr.geh(80, 80) == 0.0
    assert cr.geh(0, 0) == 0.0
    # M=0, C=50 : sqrt(2*2500/50) = 10
    assert cr.geh(0, 50) == pytest.approx(10.0)
    # seuil : GEH = 5 exactement pour M=C+d avec 2d^2/(2C+d)=25 ; C=1000 -> d≈ 113,1
    d = (25 + math.sqrt(25**2 + 4 * 2 * 25 * 2000)) / 4
    assert cr.geh(1000 + d, 1000) == pytest.approx(5.0)


def test_bandes_tag_bornes():
    c = np.array([699, 699, 700, 700, 2700, 2700, 2701, 2701, 0])
    m = np.array([799, 800, 805, 806, 3105, 3106, 3101, 3102, 100])
    ok = cr.tag_ok(m, c)
    # < 700 : ±100 ; 700-2700 : ±15 % ; > 2700 : ±400
    assert ok.tolist() == [True, False, True, False, True, False, True, False, True]
    assert cr.tag_bande([699, 700, 2700, 2701]).tolist() == [
        "< 700",
        "700-2 700",
        "700-2 700",
        "> 2 700",
    ]


def test_etats_bornes():
    o = [0.0, 0.1499, 0.15, 0.2999, 0.30, 0.50, 0.5001, 0.73, 1.0]
    assert cr.etat(o).tolist() == [0, 0, 1, 1, 2, 2, 3, 3, 3]


def test_matrice_de_confusion():
    obs = [0, 0, 1, 2, 3, 3]
    sim = [0, 1, 1, 2, 2, 3]
    mat, acc = cr.confusion(obs, sim)
    assert mat.sum() == 6
    assert mat[0, 0] == 1 and mat[0, 1] == 1 and mat[3, 2] == 1 and mat[3, 3] == 1
    assert acc == pytest.approx(4 / 6)
    _, acc0 = cr.confusion([], [])
    assert math.isnan(acc0)


def test_tranches():
    assert cr.tranche_of(8) == cr.tranche_of(9) == "pointe matin (8-10 h)"
    assert cr.tranche_of(10) == cr.tranche_of(15) == "creux (10-16 h)"
    assert cr.tranche_of(17) == cr.tranche_of(19) == "pointe soir (17-20 h)"
    assert cr.tranche_of(20) == cr.tranche_of(0) == cr.tranche_of(6) == "nuit (20-7 h)"
    assert cr.tranche_of(7) == cr.tranche_of(16) == "hors tranche (7 h, 16 h)"
    assert sorted(h for hs in cr.TRANCHES.values() for h in hs) == list(range(24))


def test_ic95():
    m, h = cr.ic95([1.0, 2.0, 3.0])
    assert m == 2.0
    assert h == pytest.approx(4.302653 * 1.0 / math.sqrt(3), rel=1e-5)


@pytest.fixture
def toy():
    sensors = pl.DataFrame(
        {
            "kind": ["permanent"] * 5 + ["multimodal"],
            "iu_ac": [1, 1, 2, 3, 3, None],
            "edge_id": [10, 11, 20, 30, 31, 40],
            "usable": [True, True, True, True, False, True],
            # colonnes leurres : ne doivent jouer aucun rôle
            "representant": [False, False, False, True, True, True],
        },
        schema_overrides={"iu_ac": pl.Int64, "edge_id": pl.Int32},
    )
    sim = pl.DataFrame(
        {
            "edge_id": [10, 11, 20, 30, 31, 40] * 2,
            "hour": [8] * 12,
            "seed": [1] * 6 + [2] * 6,
            "flow_veh": [100, 300, 50, 500, 9999, 7, 200, 400, 50, 700, 9999, 7],
            "occupancy": [0.1, 0.3, 0.05, 0.6, 0.9, 0.0, 0.1, 0.3, 0.05, 0.6, 0.9, 0.0],
        },
        schema_overrides={
            "edge_id": pl.Int32,
            "hour": pl.Int32,
            "seed": pl.UInt64,
            "flow_veh": pl.UInt32,
        },
    )
    return sensors, sim


def test_jointure_usable_et_moyenne_des_aretes(toy):
    sensors, sim = toy
    se = cr.station_edges(sensors)
    # usable seul : arête 31 exclue ; multimodale sans iu_ac exclue
    assert sorted(se["edge_id"].to_list()) == [10, 11, 20, 30]
    ss = cr.station_sim(sim, se).sort("iu_ac", "seed")
    s1 = ss.filter(pl.col("iu_ac") == 1)
    assert s1["m"].to_list() == [200.0, 300.0]  # moyenne (100+300)/2 et (200+400)/2
    assert s1["occ_sim"].to_list() == pytest.approx([0.2, 0.2])
    assert ss.filter(pl.col("iu_ac") == 3)["m"].to_list() == [500.0, 700.0]  # pas de 9999
    obs = pl.DataFrame(
        {
            "iu_ac": [1, 2],
            "hour": [8, 8],
            "c": [250.0, 50.0],
            "c_sd": [10.0, 5.0],
            "occ_obs": [0.2, 0.6],
            "n_days": [3, 3],
        },
        schema_overrides={"iu_ac": pl.Int64, "hour": pl.Int32},
    )
    j = cr.join_sim_obs(ss, obs)
    assert j.height == 4  # stations 1 et 2, 2 graines ; station 3 sans observé
    mean = cr.per_seed_and_mean(j).sort("iu_ac")
    assert mean["m"].to_list() == [250.0, 50.0]
    assert mean["geh"].to_list() == [0.0, 0.0]
    hs = cr.hourly_sums(j)
    assert hs["c"][0] == 300.0 and hs["m"][0] == 300.0
    assert hs["m_min"][0] == 250.0 and hs["m_max"][0] == 350.0
    mat, acc, n = cr.states(mean)
    assert n == 2 and acc == pytest.approx(0.5)  # station 2 : obs bloqué, sim fluide
    assert mat[1, 1] == 1 and mat[3, 0] == 1
    fh = cr.fhwa_info(mean)
    assert fh["p_1sigma"] == 1.0


def test_vitesse_edie():
    # une arête de 1 km, 1 voie, 1 h : 100 véhicules sortis ; véh-h présents = occ*L*voies/l_eff
    # occ = 5,5 * 10 véh-h * 3600 / (1000 * 1 * 3600) = 0,055 -> 10 véh-h ; v = 100 km / 10 h
    sim = pl.DataFrame(
        {
            "edge_id": [0, 0],
            "hour": [8, 22],
            "seed": [1, 1],
            "flow_veh": [100, 5],
            "occupancy": [0.055, 0.5],
        },
        schema_overrides={"edge_id": pl.Int32, "hour": pl.Int32},
    )
    net = pl.DataFrame(
        {"edge_id": [0], "length_m": [1000.0], "lanes": [1]}, schema_overrides={"edge_id": pl.Int32}
    )
    v = cr.edie_speed(sim, net, 5.5, range(7, 21))
    assert v["v_kmh"][0] == pytest.approx(10.0)


def test_observe_jours_et_usable(tmp_path):
    p = tmp_path / "c.parquet"
    pl.DataFrame(
        {
            "iu_ac": [1, 1, 1, 1, 2],
            "t_start_local": [
                dt.datetime(2025, 3, 11, 8),  # mardi retenu
                dt.datetime(2025, 3, 12, 8),  # mercredi retenu
                dt.datetime(2025, 3, 15, 8),  # samedi : hors jours
                dt.datetime(2025, 3, 13, 8),  # jeudi mais non usable
                dt.datetime(2025, 3, 11, 8),  # station hors liste
            ],
            "q": [100.0, 200.0, 9999.0, 9999.0, 5.0],
            "k": [10.0, 20.0, 99.0, 99.0, 1.0],
            "usable": [True, True, True, False, True],
        },
        schema_overrides={"iu_ac": pl.Int32, "q": pl.Float32, "k": pl.Float32},
    ).write_parquet(p)
    days = [dt.date(2025, 3, 11), dt.date(2025, 3, 12), dt.date(2025, 3, 13)]
    o = cr.observed(p, [1], days)
    assert o.height == 1
    r = o.row(0, named=True)
    assert r["c"] == 150.0 and r["occ_obs"] == pytest.approx(0.15) and r["n_days"] == 2


def test_rapport_jamais_ecrase(tmp_path):
    rep = tmp_path / "r.md"
    rep.write_text("x", encoding="utf-8")
    with pytest.raises(FileExistsError):
        cr.build(tmp_path / "absent.parquet", rep)


def test_plages_horaires():
    assert cr._hours_txt([0, 1, 2, 5, 7, 8]) == "0-2 h, 5 h, 7-8 h (heures de début)"
    assert cr._pct(0.5) == "50,0 %"


def test_assemblage_des_fenetres(tmp_path):
    for h, hours in ((0, [0]), (1, [0, 1]), (2, [1, 2])):
        w = tmp_path / f"h{h:02d}"
        w.mkdir()
        pl.DataFrame(
            {"edge_id": [5] * len(hours), "hour": hours, "flow_veh": [10 * h + x for x in hours]},
            schema_overrides={"edge_id": pl.Int32, "hour": pl.Int32},
        ).write_parquet(w / "edges_hourly.parquet")
        (w / "cli.log").write_text(f"exit=0 {h}", encoding="utf-8")
    out = pl.read_parquet(cr.assemble_windows(tmp_path)).sort("hour")
    # heure NN prise dans la fenêtre hNN seulement (chauffe écartée)
    assert out["hour"].to_list() == [0, 1, 2]
    assert out["flow_veh"].to_list() == [0, 11, 22]
    assert "[h02] exit=0 2" in (tmp_path / "cli.log").read_text(encoding="utf-8")


def test_figures_svg_bien_formees(tmp_path):
    import xml.dom.minidom

    st = pl.DataFrame({"lat": [48.85, 48.87], "lon": [2.30, 2.40], "geh_pointe": [3.0, 25.0]})
    cr.fig_map(st, tmp_path / "a.svg")
    mean = pl.DataFrame(
        {"c": [100.0, 900.0], "m": [120.0, 300.0], "occ_obs": [0.05, 0.6], "occ_sim": [0.1, 0.7]}
    )
    cr.fig_scatter(mean, tmp_path / "b.svg")
    hs = pl.DataFrame(
        {
            "hour": [0, 1],
            "c": [10.0, 20.0],
            "m": [12.0, 18.0],
            "m_min": [11.0, 17.0],
            "m_max": [13.0, 19.0],
        }
    )
    cr.fig_profile(hs, tmp_path / "c.svg")
    for f in ("a", "b", "c"):
        xml.dom.minidom.parse(str(tmp_path / f"{f}.svg"))


def test_vitesse_edie_compte_les_voies():
    # 2 voies : véh-h = occ * L * voies / l_eff = 0,0275 * 1000 * 2 / 5,5 = 10 -> 10 km/h
    sim = pl.DataFrame(
        {"edge_id": [0], "hour": [8], "seed": [1], "flow_veh": [100], "occupancy": [0.0275]},
        schema_overrides={"edge_id": pl.Int32, "hour": pl.Int32},
    )
    net = pl.DataFrame(
        {"edge_id": [0], "length_m": [1000.0], "lanes": [2]}, schema_overrides={"edge_id": pl.Int32}
    )
    assert cr.edie_speed(sim, net, 5.5, [8])["v_kmh"][0] == pytest.approx(10.0)


def test_vitesse_harmonique_moteur():
    # 2 arêtes de 1 km : 100 véh à 10 km/h, 100 véh à 40 km/h ; NaN et 22 h écartés
    sim = pl.DataFrame(
        {
            "edge_id": [0, 1, 2, 3],
            "hour": [8, 8, 8, 22],
            "seed": [1, 1, 1, 1],
            "flow_veh": [100, 100, 50, 999],
            "speed_kmh": [10.0, 40.0, float("nan"), 1.0],
        },
        schema_overrides={"edge_id": pl.Int32, "hour": pl.Int32},
    )
    net = pl.DataFrame(
        {"edge_id": [0, 1, 2, 3], "length_m": [1000.0] * 4}, schema_overrides={"edge_id": pl.Int32}
    )
    # 200 véh-km / (10 h + 2,5 h) = 16 km/h
    assert cr.speed_harmonic(sim, net, range(7, 21))["v_kmh"][0] == pytest.approx(16.0)


FW24 = {"depart": list(range(24)), "pointe": cr.POINTE}


def test_kappa_non_fluides_et_reference_naive():
    mat = np.array([[8, 2, 0, 0], [1, 1, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]])
    # po = 9/12 ; pe = (10*9 + 2*3)/144 = 2/3 ; kappa = (0,75 - 2/3) / (1/3) = 0,25
    assert cr.kappa(mat) == pytest.approx(0.25)
    assert cr.non_fluide_ok(mat) == (1, 2)
    assert cr.naive_majoritaire(mat) == pytest.approx(10 / 12)
    mat2 = np.array([[5, 0, 0, 0], [0, 3, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]])
    assert cr.kappa(mat2) == pytest.approx(1.0)
    assert cr.non_fluide_ok(mat2) == (5, 5)
    e = {"exactitude_24h": 0.78, "naive_24h": 0.84, "exactitude_pointe": 0.7, "naive_pointe": 0.6}
    assert "NON INFORMATIF" in cr.etat_verdict({**e, "kappa_24h": 0.09}, FW24)
    e.update(naive_24h=0.5, kappa_24h=0.5)
    assert cr.etat_verdict(e, FW24) == "atteint"
    assert cr.etat_verdict({**e, "exactitude_24h": 0.6}, FW24) == "manqué"


def test_tableau_geh_pointe_exacte():
    # une station, 24 h, une graine : M = 2 C aux heures de pointe seulement
    pointe = {8, 9, 17, 18, 19}
    hours = list(range(24))
    m = [200.0 if h in pointe else 100.0 for h in hours]
    j = pl.DataFrame(
        {
            "iu_ac": [1] * 24,
            "hour": hours,
            "seed": [1] * 24,
            "m": m,
            "c": [100.0] * 24,
            "occ_sim": [0.1] * 24,
            "c_sd": [1.0] * 24,
            "occ_obs": [0.1] * 24,
            "n_days": [1] * 24,
        }
    ).with_columns(
        geh=pl.Series(cr.geh(m, [100.0] * 24)),
        tag=pl.lit(True),
        tranche=pl.col("hour").map_elements(cr.tranche_of, return_dtype=pl.String),
    )
    mean = cr.per_seed_and_mean(j)
    g = {r["tranche"]: r for r in cr.geh_table(j, mean)}
    p = g["pointe (8-10 h + 17-20 h)"]
    assert p["n_station_heures"] == 5 and p["m_sur_c"] == pytest.approx(2.0)
    assert p["p_geh5_moy_graines"] == 0.0  # GEH(200, 100) = 8,2
    assert g["pointe matin (8-10 h)"]["n_station_heures"] == 2
    assert g["pointe soir (17-20 h)"]["n_station_heures"] == 3
    assert g["24 h"]["n_station_heures"] == 24
    assert g["24 h"]["p_geh5_moy_graines"] == pytest.approx(19 / 24)


def test_journal_des_fenetres():
    txt = (
        "[h07] engine 0.1.0 : x\n"
        "graine 1 (demande 1) : trajets=9 en_cours=500 non_routables=0 coinces=40 fin=1 ; "
        "mur : demande+routage 4.10 s, simulation 2 s\n"
        "graine 2 (demande 2) : trajets=9 en_cours=600 non_routables=0 coinces=50 fin=1 ; "
        "mur : demande+routage 4.20 s, simulation 2 s\n"
        "simulation : 3 s mur pour 2 graine(s)\nexit=0 mur=5 s\n"
        "[h10] graine 1 (demande 1) : en_cours=7 non_routables=0 coinces=0 fin=1 ; "
        "mur : demande+routage 4580.18 s, simulation 2 s\n"
    )
    w = cr.window_log_stats(txt).sort("hour", "seed")
    assert w["hour"].to_list() == [7, 7, 10]
    assert w["en_cours"].to_list() == [500, 600, 7]
    assert w["coinces"].to_list() == [40, 50, 0]
    assert w["routage_s"].to_list() == pytest.approx([4.1, 4.2, 4580.18])


POINTE_TEST = {8, 9, 17, 18, 19}
# valeurs jouet, DIFFÉRENTES de 2,388 / 0,18 : un libellé qui les écrit en dur est détecté
STATS_JOUET = {"scale_factor": 3.141, "scale_corr_stations": 0.427, "scale_stations": 321}


def _fig(root, suffixe):
    """Figure du rapport : nom versionné par le rapport (`<stem>_<suffixe>.svg`), unique ici."""
    (f,) = (root / "fig").glob(f"*_{suffixe}.svg")
    return f


def _metrics(root):
    (f,) = (root / "out").glob("metrics_*.json")
    return f


@pytest.fixture
def mini_projet(tmp_path, monkeypatch):
    return _mini(tmp_path, monkeypatch)


def _mini(tmp_path, monkeypatch, n=2):
    """Projet jouet complet : n stations (la 2 sans occupation), 1 arête de périphérique."""
    root = tmp_path
    e_per, e_nul = (30, 40) if n == 2 else (9000, 9001)  # n = 2 : ids historiques
    st_edges = [10 * i for i in range(1, n + 1)]
    (root / ".git" / "refs" / "heads").mkdir(parents=True)
    (root / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (root / ".git" / "refs" / "heads" / "main").write_text("abcdef1234\n", encoding="utf-8")
    proc = root / "proc"
    proc.mkdir()
    pl.DataFrame(
        {
            "iu_ac": [*range(1, n + 1), None],
            "edge_id": [*st_edges, e_nul],
            "usable": [True] * (n + 1),
            "lat": [48.85 + 0.01 * i for i in range(n + 1)],
            "lon": [2.30 + 0.05 * i for i in range(n + 1)],
        },
        schema_overrides={"iu_ac": pl.Int64, "edge_id": pl.Int32},
    ).write_parquet(proc / "sensor_edges.parquet")
    # B3 : paires K3 jouet (aucune), lues par check_k3 quand un split existe
    pl.DataFrame({"a": [], "b": []}, schema={"a": pl.Int64, "b": pl.Int64}).write_parquet(
        proc / "paires_k3.parquet"
    )
    pl.DataFrame(
        {
            "edge_id": [10, 20, e_per, e_nul] if n == 2 else [*st_edges, e_per, e_nul],
            "length_m": [1000.0, 500.0, 2000.0, 100.0] if n == 2 else [500.0] * n + [2000.0, 100.0],
            "lanes": [2, 1, 3, 1] if n == 2 else [1] * n + [3, 1],
            "peripherique": [False, False, True, False] if n == 2 else [False] * n + [True, False],
        },
        schema_overrides={"edge_id": pl.Int32},
    ).write_parquet(proc / "network_paris.parquet")
    rows = []
    for h in range(24):
        t = dt.datetime(2025, 3, 11, h)
        pt = h in POINTE_TEST
        rows.append((1, t, 300.0 if pt else 100.0, 40.0 if pt else 10.0, True))
        rows.append((2, t, 200.0, None, True))
        for i in range(3, n + 1):  # stations supplémentaires, débits et occupations variés
            rows.append((i, t, 100.0 + 15.0 * i + (50.0 if pt else 0.0), 5.0 + i, True))
        rows.append((1, dt.datetime(2025, 3, 15, h), 9999.0, 99.0, True))  # samedi : hors jours
    pl.DataFrame(
        rows,
        schema={
            "iu_ac": pl.Int32,
            "t_start_local": pl.Datetime,
            "q": pl.Float32,
            "k": pl.Float32,
            "usable": pl.Boolean,
        },
        orient="row",
    ).write_parquet(proc / "counts.parquet")
    params = root / "params_v1.json"
    params.write_text(
        json.dumps({"vehicle": {"occupancy_eff_length_m": 5.5, "jam_spacing_m": 7.5}}),
        encoding="utf-8",
    )
    run_dir = root / "run"
    (run_dir / "h00").mkdir(parents=True)
    sim_rows = []
    for s in (1, 2):
        for h in range(24):
            sim_rows += [
                (10, h, s, 150 if h in POINTE_TEST else 100, 0.05, 20.0, 0.0),
                (20, h, s, 200, 0.05, 20.0, 0.0),
                (e_per, h, s, 50, 0.8 if h == 8 else 0.01, 60.0, 5.0 if h == 8 else 0.0),
                (e_nul, h, s, 5, 0.0, float("nan"), 0.0),
            ]
            sim_rows += [
                (10 * i, h, s, 90 + 10 * i + 7 * s, 0.06, 25.0, 0.0) for i in range(3, n + 1)
            ]
    pl.DataFrame(
        sim_rows,
        schema={
            "edge_id": pl.Int32,
            "hour": pl.Int32,
            "seed": pl.UInt64,
            "flow_veh": pl.UInt32,
            "occupancy": pl.Float64,
            "speed_kmh": pl.Float64,
            "overflow_veh_s": pl.Float64,
        },
        orient="row",
    ).write_parquet(run_dir / "edges_hourly.parquet")
    (run_dir / "cli.log").write_text(
        "[h08] graine 1 (demande 1) : en_cours=500 non_routables=0 coinces=40 ; "
        "mur : demande+routage 3.10 s, simulation 2 s\n"
        "[h10] graine 1 (demande 1) : en_cours=600 non_routables=0 coinces=50 ; "
        "mur : demande+routage 4580.00 s, simulation 2 s\n",
        encoding="utf-8",
    )
    (run_dir / "cmd.txt").write_text("cli.exe --seeds 1,2", encoding="utf-8")
    sens = root / "sens.parquet"
    pl.read_parquet(run_dir / "edges_hourly.parquet").write_parquet(sens)
    for name, val in {
        "ROOT": root,
        "COUNTS": proc / "counts.parquet",
        "SENSORS": proc / "sensor_edges.parquet",
        "K3_PAIRES": proc / "paires_k3.parquet",
        "NETWORK": proc / "network_paris.parquet",
        "ENGINE_PARAMS": params,
        "TRIPS": root / "absent.parquet",
        "OUT_DIR": root / "out",
        "FIG_DIR": root / "fig",
    }.items():
        monkeypatch.setattr(cr, name, val)
    monkeypatch.setattr(cr, "jours_retenus", lambda year: [dt.date(2025, 3, 11)])
    from pipeline import splits_guard as sg

    dstats = root / "demand_stats_jouet.json"
    dstats.write_text(json.dumps(STATS_JOUET), encoding="utf-8")
    monkeypatch.setattr(sg, "DEMAND_STATS", dstats)
    return root, run_dir, sens


def test_rapport_de_bout_en_bout(mini_projet):
    root, run_dir, sens = mini_projet
    rep = root / "docs" / "X_v2.md"
    run = str(run_dir / "edges_hourly.parquet")
    cr.main(["--run", run, "--report", str(rep), "--sens", "copie", str(sens)])
    mt = json.loads(_metrics(root).read_text(encoding="utf-8"))
    # pointe = 5 heures : station 1 (C 300, M 150) + station 2 (C 200, M 200) par heure
    assert mt["sommes_pointe"] == {"m": 1750.0, "c": 2500.0}
    assert mt["station_heures"] == 48 and mt["stations_jointes"] == 2
    e = mt["etats"]
    assert e["n_24h"] == 24  # station 2 sans k : exclue des états seulement
    assert e["sans_occupation_observee"] == {"station_heures": 24, "stations": 1}
    assert e["naive_24h"] == pytest.approx(19 / 24)
    assert e["exactitude_24h"] == pytest.approx(19 / 24)
    assert e["non_fluide_ok_pointe"] == [0, 5]
    assert e["au_dessus_plafond"]["aretes"] == 1
    assert e["au_dessus_plafond"]["aretes_capteurs"] == 0
    v = mt["vitesse_7_21"]
    assert v["aretes_instrumentees_hors_peripherique"] == 2
    # arêtes 10 (1 km, 2 voies) et 20 (0,5 km, 1 voie), heures 7-20
    vkm = sum((150 if h in POINTE_TEST else 100) * 1.0 + 200 * 0.5 for h in range(7, 21))
    vh = 14 * (0.05 * 1000 * 2 / 5.5 + 0.05 * 500 * 1 / 5.5)
    assert v["critere_instrumente_hors_peripherique"][0] == pytest.approx(vkm / vh)
    assert v["moteur_speed_kmh_harmonique"][0] > 20.0  # 20 et 60 km/h, NaN écarté
    assert mt["fenetres"] is True and mt["version"] == "v2"
    assert mt["fenetres_journal"]["en_cours_pointe"] == [500, 500]
    assert mt["fenetres_journal"]["routage_anomalies"] == [[10, 4580.0]]
    assert [r["run"] for r in mt["sensibilite_etat_initial_7_9h"]] == ["run principal", "copie"]
    md = rep.read_text(encoding="utf-8")
    assert md.startswith("# Comparaison simulé vs observé (v2)")
    assert "Pointe agrégée (5 heure(s) : 8-9 h, 17-19 h) : Σ observé 2 500, Σ simulé 1 750" in md
    assert "**NON INFORMATIF**" in md
    assert "commit `abcdef1`" in md
    assert "est la PLUS favorable des 2 essayées" in md  # copie : Σ M / Σ C égaux
    assert "h10 : 4 580 s" in md
    assert md.count("\n9. **Fenêtres horaires**") == 1
    assert md.index("\n8. **Pas") < md.index("\n9. **Fen")
    for f in ("geh_stations", "debit_occupation", "profil_horaire"):
        assert _fig(root, f).exists()
    with pytest.raises(FileExistsError):
        cr.build(run_dir / "edges_hourly.parquet", rep)


def test_assemblage_puis_rapport(mini_projet):
    root, run_dir, _ = mini_projet
    w = root / "fen"
    full = pl.read_parquet(run_dir / "edges_hourly.parquet")
    for h in range(24):
        (w / f"h{h:02d}").mkdir(parents=True)
        full.filter(pl.col("hour").is_in([h - 1, h])).write_parquet(
            w / f"h{h:02d}" / "edges_hourly.parquet"
        )
    rep = root / "r_v1.md"
    cr.main(["--assemble-windows", str(w), "--report", str(rep)])
    mt = json.loads(_metrics(root).read_text(encoding="utf-8"))
    assert mt["sommes_pointe"] == {"m": 1750.0, "c": 2500.0}
    assert mt["fenetres_journal"] is None


def _garde_env(tmp_path, monkeypatch, stats_hash="ok", split=None):
    """Environnement synthétique : aucun fichier de data/processed requis."""
    from pipeline import splits_guard as sg

    f = tmp_path / "s.json"
    split = split or {
        "jours": {"calage": ["2025-01-08"], "validation": ["2025-01-09"]},
        "stations": {"plis": {"0": ["1", "2"], "1": ["3"]}, "plis_tenus_a_l_ecart": ["1"]},
    }
    f.write_text(json.dumps(split), encoding="utf-8")
    st = tmp_path / "stats.json"
    h = sg.splits_hash(f) if stats_hash == "ok" else "0" * 64
    st.write_text(json.dumps({"splits_sha256": h}), encoding="utf-8")
    ep = tmp_path / "ep.json"
    ep.write_text(
        json.dumps({"vehicle": {"occupancy_eff_length_m": 5, "jam_spacing_m": 7.5}}),
        encoding="utf-8",
    )
    sensors = pl.DataFrame({"iu_ac": [1, 2, 3], "edge_id": [10, 20, 30], "usable": [True] * 3})
    net = pl.DataFrame({"edge_id": [10], "length_m": [1.0], "lanes": [1], "peripherique": [False]})
    sim = pl.DataFrame(
        {
            "edge_id": [10],
            "hour": [8],
            "seed": [1],
            "flow_veh": [100],
            "occupancy": [0.1],
            "speed_kmh": [20.0],
            "overflow_veh_s": [0.0],
        }
    )

    paires = tmp_path / "paires_vides.parquet"
    pl.DataFrame(schema={"a": pl.Int64, "b": pl.Int64}).write_parquet(paires)
    faux = {"sim": sim, "net": net, "sens": sensors, paires.name: pl.read_parquet(paires)}

    def fake_read(path, *a, **k):
        return faux[getattr(path, "name", str(path))]

    monkeypatch.setattr(cr, "K3_PAIRES", paires)

    monkeypatch.setattr(sg, "SPLITS", f)
    monkeypatch.setattr(sg, "DEMAND_STATS", st)
    monkeypatch.setattr(cr, "ENGINE_PARAMS", ep)
    monkeypatch.setattr(cr, "NETWORK", "net")
    monkeypatch.setattr(cr, "SENSORS", "sens")
    monkeypatch.setattr(cr.pl, "read_parquet", fake_read)
    # garde K3 (B3) testée à part (test_check_k3_*) : neutre ici, ces tests visent le split
    monkeypatch.setattr(cr, "check_k3", lambda *a, **k: {"verifie": False})
    monkeypatch.setattr(cr, "jours_retenus", lambda *_: [dt.date(2025, 1, 8), dt.date(2025, 1, 9)])
    return tmp_path / "rapport.md"


def test_build_garde_fou_jours_et_stations(tmp_path, monkeypatch):
    """build() ne transmet à `observed` que les jours et stations de calage."""
    report = _garde_env(tmp_path, monkeypatch)
    seen = {}

    class Stop(Exception):
        pass

    def spy(counts, stations, days):
        seen["stations"], seen["days"] = sorted(stations), list(days)
        raise Stop

    monkeypatch.setattr(cr, "observed", spy)
    with pytest.raises(Stop):
        cr.build(tmp_path / "sim", report, log=lambda *_: None)
    assert seen == {"stations": [1, 2], "days": [dt.date(2025, 1, 8)]}


LIBELLES_ADR008 = {  # format de tools/make_splits_adr008.py (provenance_adr008.plis_secteur)
    "11": "secteur : calage (cibles), dont les tenues de la règle A déjà vues",
    "12": "secteur : bordure, entrées imposées, jamais cibles (non tenu)",
    "13": "secteur : tenue à l'écart, notée ; 1 tenue propre",
    "14": "hors secteur : anciennes tenues retirées du score (option a)",
}


def _split_adr008(**stations):
    """Split synthétique au format ADR-008 : pli 1 large visible, 4 large tenu, 11 calage du
    secteur, 12 bordure, 13 tenue du secteur, 14 hors score."""
    st = {
        "plis": {"1": [1, 2], "4": [3], "11": [4, 5], "12": [6, 7], "13": [8], "14": [9]},
        "plis_tenus_a_l_ecart": [4, 13, 14],
        "plis_hors_score": [14],
    }
    st.update(stations)
    return {
        "jours": {"calage": ["2025-01-08"], "validation": ["2025-01-09"]},
        "stations": st,
        "provenance_adr008": {"plis_secteur": LIBELLES_ADR008},
    }


def _ecrire_split(tmp_path, monkeypatch, split):
    from pipeline import splits_guard as sg

    f = tmp_path / "split_adr008.json"
    f.write_text(json.dumps(split), encoding="utf-8")
    monkeypatch.setattr(sg, "SPLITS", f)
    return f


def test_score_exclut_bordure_et_hors_score(tmp_path, monkeypatch):
    """R-045 / R-048 (R8) : la bordure (pli 12) et `plis_hors_score` (pli 14) ne sont jamais
    notées, ni au calage ni parmi les tenues ; la bordure reste visible (entrées imposées)."""
    from pipeline import splits_guard as sg

    _ecrire_split(tmp_path, monkeypatch, _split_adr008())
    assert sg.calage_scope()[1] == {1, 2, 4, 5, 6, 7}  # visibles : bordure comprise
    sc = sg.score_scope()
    assert sc == {"calage": {1, 2, 4, 5}, "tenues": {3, 8}, "bordure": {6, 7}, "hors_score": {9}}
    ids = list(range(1, 10))
    assert sg.score_stations(ids) == [1, 2, 4, 5]
    assert sg.score_stations(ids, "tenues") == [3, 8]
    sensors = pl.DataFrame({"iu_ac": ids, "edge_id": [10 * i for i in ids], "usable": [True] * 9})
    assert sorted(cr.station_edges(sensors)["iu_ac"].to_list()) == [1, 2, 4, 5]
    assert cr.exclusions_score(sensors) == {"bordure": 2, "hors_score": 1}
    with pytest.raises(ValueError, match="lot inconnu"):
        sg.score_stations(ids, "validation")


def test_score_sans_split_et_ancien_format(tmp_path, monkeypatch):
    from pipeline import splits_guard as sg

    # sans fichier : tout est « calage » (contaminé), aucune tenue notée, pas d'exclusion
    assert sg.score_scope() is None
    assert sg.score_stations([1, 2]) == [1, 2] and sg.score_stations([1, 2], "tenues") == []
    assert cr.exclusions_score(pl.DataFrame({"iu_ac": [1], "usable": [True]})) is None
    # ancien format (sans provenance_adr008 ni plis_hors_score) : aucune bordure
    old = _split_adr008()
    del old["provenance_adr008"], old["stations"]["plis_hors_score"]
    old["stations"]["plis_tenus_a_l_ecart"] = [4]
    _ecrire_split(tmp_path, monkeypatch, old)
    sc = sg.score_scope()
    assert sc["bordure"] == set() and sc["hors_score"] == set() and sc["tenues"] == {3}


def test_score_cle_explicite_plis_bordure(tmp_path, monkeypatch):
    from pipeline import splits_guard as sg

    _ecrire_split(tmp_path, monkeypatch, _split_adr008(plis_bordure=[12, 11]))
    assert sg.score_scope()["calage"] == {1, 2}


@pytest.mark.parametrize(
    ("modif", "motif"),
    [
        ({"plis_hors_score": [1]}, "hors score non tenu"),
        ({"plis_hors_score": [99]}, "inconnu"),
        ({"plis_hors_score": 14}, "pas une liste"),
        ({"plis_bordure": [4]}, "bordure tenu"),
        ({"plis_bordure": [99]}, "inconnu"),
        ({"plis_bordure": [14]}, "bordure tenu"),
    ],
)
def test_score_split_incoherent_refuse(tmp_path, monkeypatch, modif, motif):
    from pipeline import splits_guard as sg

    _ecrire_split(tmp_path, monkeypatch, _split_adr008(**modif))
    with pytest.raises((ValueError, TypeError), match=motif):
        sg.score_scope()


def test_score_provenance_adr008_sans_bordure_lisible_refuse(tmp_path, monkeypatch):
    from pipeline import splits_guard as sg

    s = _split_adr008()
    s["provenance_adr008"] = {"decision": "ADR-008"}
    _ecrire_split(tmp_path, monkeypatch, s)
    with pytest.raises(TypeError, match="bordure illisible"):
        sg.score_scope()
    s["provenance_adr008"] = {"plis_secteur": {"11": "secteur : calage"}}
    _ecrire_split(tmp_path, monkeypatch, s)
    with pytest.raises(ValueError, match="aucun pli de bordure"):
        sg.score_scope()


def test_build_exclut_bordure_et_hors_score(tmp_path, monkeypatch):
    """build() ne transmet à `observed` ni la bordure ni les stations hors score ; le rapport
    publie leur nombre."""
    split = {
        "jours": {"calage": ["2025-01-08"], "validation": ["2025-01-09"]},
        "stations": {
            "plis": {"11": [1], "12": [2], "13": [4], "14": [3]},
            "plis_tenus_a_l_ecart": [13, 14],
            "plis_hors_score": [14],
        },
        "provenance_adr008": {"plis_secteur": LIBELLES_ADR008},
    }
    report = _garde_env(tmp_path, monkeypatch, split=split)
    seen = {}

    class Stop(Exception):
        pass

    def spy(counts, stations, days):
        seen["stations"] = sorted(stations)
        raise Stop

    monkeypatch.setattr(cr, "observed", spy)
    with pytest.raises(Stop):
        cr.build(tmp_path / "sim", report, log=lambda *_: None)
    assert seen == {"stations": [1]}


def test_rapport_publie_les_exclusions(mini_projet, monkeypatch, tmp_path):
    txt = _rapport(mini_projet, monkeypatch, tmp_path, avec_split=False)
    assert "Exclues du score" not in txt  # sans split : rien à exclure, rien d'affirmé
    txt = _rapport(mini_projet, monkeypatch, tmp_path, avec_split=True)
    assert "Exclues du score (fichier de splits) : 0 stations de bordure" in txt


def test_build_refuse_une_demande_au_hash_different(tmp_path, monkeypatch):
    report = _garde_env(tmp_path, monkeypatch, stats_hash="autre")

    class Stop(Exception):
        pass

    def atteint(*_a, **_k):
        raise Stop

    monkeypatch.setattr(cr, "observed", atteint)  # si le garde-fou est neutralisé, on arrive ici
    try:
        cr.build(tmp_path / "sim", report, log=lambda *_: None)
    except ValueError as e:
        assert "autre split" in str(e)
    except Stop:
        pytest.fail("check_demand_artifact n'a pas refusé la demande au hash différent")
    else:
        pytest.fail("aucune erreur levée")


def test_etat_split_dans_les_libelles():
    assert cr.etat_split({"splits_sha256": None}) == "contaminé (pas de split)"
    assert "avec split" in cr.etat_split({"splits_sha256": "a" * 64})


PHRASES_SANS_SPLIT = ("contaminé (pas de split)", "non séparé", "mêlé", "toutes stations")
PHRASES_FAUSSES_AVEC_SPLIT = (
    "pas de split",
    "sans split",
    "contaminé",
    "mêlé",
    "non séparé",
    "toutes stations",
    "tous les jours de référence",
    "n'existe pas",
)


def _rapport(mini_projet, monkeypatch, tmp_path, avec_split, stats=None):
    from pipeline import splits_guard as sg

    root, run_dir, sens = mini_projet
    (root / "docs" / "S_v1.md").unlink(missing_ok=True)  # rapports jamais écrasés
    f = tmp_path / "splits_tmp.json"
    if avec_split:
        n_st = int(pl.read_parquet(root / "proc" / "sensor_edges.parquet")["iu_ac"].n_unique())
        stations = [str(i) for i in range(1, n_st + 1)]
        f.write_text(
            json.dumps(
                {
                    "jours": {"calage": ["2025-03-11"], "validation": ["2025-03-12"]},
                    "stations": {
                        "plis": {"0": stations[::2], "1": stations[1::2]},
                        "plis_tenus_a_l_ecart": ["1"],
                    },
                }
            ),
            encoding="utf-8",
        )
        st = tmp_path / "stats_tmp.json"
        # facteur et r recalculés sur le calage : valeurs distinctes de la demande sans split
        st.write_text(
            json.dumps(
                {
                    **(stats or {"scale_factor": 2.9, "scale_corr_stations": 0.31}),
                    "scale_stations": 77,
                    "splits_sha256": sg.splits_hash(f),
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setattr(sg, "DEMAND_STATS", st)
        # B3 : capteurs dont les rôles K3 sont datés du split courant
        (root / "proc" / "sensor_edges_stats.json").write_text(
            json.dumps({"splits_sha256": sg.splits_hash(f)}), encoding="utf-8"
        )
    monkeypatch.setattr(sg, "SPLITS", f)  # absent si avec_split est faux
    rep = root / "docs" / "S_v1.md"
    run = str(run_dir / "edges_hourly.parquet")
    cr.main(["--run", run, "--report", str(rep), "--sens", "copie", str(sens)])
    return rep.read_text(encoding="utf-8")


def test_rapport_sans_split_est_etiquete_contamine(mini_projet, monkeypatch, tmp_path):
    txt = _rapport(mini_projet, monkeypatch, tmp_path, avec_split=False)
    for phrase in PHRASES_SANS_SPLIT:
        assert phrase in txt, phrase


def test_rapport_avec_split_sans_libelle_faux(mini_projet, monkeypatch, tmp_path):
    txt = _rapport(mini_projet, monkeypatch, tmp_path, avec_split=True).lower()
    for phrase in PHRASES_FAUSSES_AVEC_SPLIT:
        assert phrase not in txt, phrase
    assert "split présent" in txt and "stations de calage" in txt


CHAINES_EN_DUR = ("2,388", "0,18", "r=0,18", "r = 0,18", "19 stations")


def test_facteur_et_r_lus_dans_les_stats_sans_split(mini_projet, monkeypatch, tmp_path):
    txt = _rapport(mini_projet, monkeypatch, tmp_path, avec_split=False)
    assert "facteur 3,141" in txt and "r=0,43" in txt  # LABEL lu dans les stats
    assert "r = 0,43 entre charges" in txt and "321 stations" in txt  # cause 1
    assert "× 3,141" in txt  # cause 5
    for c in CHAINES_EN_DUR:
        assert c not in txt, c


def test_facteur_et_r_avec_split_sont_ceux_du_split(mini_projet, monkeypatch, tmp_path):
    root = mini_projet[0]
    txt = _rapport(mini_projet, monkeypatch, tmp_path, avec_split=True)
    assert "facteur 2,900" in txt and "r=0,31" in txt and "× 2,900" in txt
    assert "77 stations" in txt
    for c in CHAINES_EN_DUR + ("3,141", "0,43"):
        assert c not in txt, c
    # B3 : jours de calage = sous-ensemble des jours de référence
    assert "jours de CALAGE, sous-ensemble des 1 jours de référence" in txt
    assert "mardis-jeudis 2025 hors fériés et vacances zone C)" in txt
    assert "POSTÉRIEUR à V1.8 et P1" in txt and "ne veut pas dire « vierge »" in txt
    # figures : état réel du split dans le sous-titre
    for f in ("geh_stations", "debit_occupation", "profil_horaire"):
        svg = _fig(root, f).read_text(encoding="utf-8")
        assert "avec split, jours et stations de calage" in svg and "facteur 2,900" in svg


def test_figures_sans_split_etiquetees_contaminees(mini_projet, monkeypatch, tmp_path):
    root = mini_projet[0]
    _rapport(mini_projet, monkeypatch, tmp_path, avec_split=False)
    for f in ("geh_stations", "debit_occupation", "profil_horaire"):
        svg = _fig(root, f).read_text(encoding="utf-8")
        assert "contaminé (pas de split)" in svg and "facteur 3,141" in svg


def test_stats_de_la_demande_absentes_pas_de_chiffre_invente(mini_projet, monkeypatch, tmp_path):
    from pipeline import splits_guard as sg

    monkeypatch.setattr(sg, "DEMAND_STATS", tmp_path / "absent.json")
    txt = _rapport(mini_projet, monkeypatch, tmp_path, avec_split=False)
    assert "n/d (stats de la demande absentes)" in txt
    for c in CHAINES_EN_DUR:
        assert c not in txt, c


def test_rapport_avec_split_sur_25_stations(tmp_path, monkeypatch):
    """Carte et figures valides (pas de NaN) avec un split et >= 20 stations."""
    import xml.dom.minidom

    mp = _mini(tmp_path, monkeypatch, n=25)
    txt = _rapport(mp, monkeypatch, tmp_path, avec_split=True)
    root = mp[0]
    assert not re.search(r"[^a-z]nan[^a-z]", txt.lower())
    for f in ("geh_stations", "debit_occupation", "profil_horaire"):
        svg = _fig(root, f).read_text(encoding="utf-8")
        assert "nan" not in svg.lower()
        xml.dom.minidom.parseString(svg.encode("utf-8"))
    mt = json.loads(_metrics(root).read_text(encoding="utf-8"))
    assert mt["stations_jointes"] == 13  # plis de calage seulement (13 sur 25)


def test_carte_une_seule_station_sans_nan(tmp_path):
    import xml.dom.minidom

    st = pl.DataFrame({"lat": [48.85], "lon": [2.30], "geh_pointe": [3.0]})
    cr.fig_map(st, tmp_path / "m.svg")
    svg = (tmp_path / "m.svg").read_text(encoding="utf-8")
    assert "nan" not in svg.lower()
    xml.dom.minidom.parseString(svg.encode("utf-8"))


def _prov(run_dir, **over):
    """Écrit un provenance_demande.json schéma provenance_run_v2 décrivant le Parquet du run."""
    d = {
        "schema": "provenance_run_v2",
        "engine_version": "0.9-test",
        "statut": "termine",
        "out": "edges_hourly.parquet",
        "out_sha256": cr._sha256(run_dir / "edges_hourly.parquet", None),
        "demand_kind": "synthetic",
        "trips": None,
        "trips_sha256": None,
        "params": {"name": "params.json", "sha256": "cd" * 32},
        "assign": False,
        "p_guided": 1.0,
        "max_iterations": 1,
        "reassign_frac": 0.1,
        "no_block_box": False,
        "redraw": False,
        "demand_seed": 7,
        "seeds": [1, 2],
    }
    d.update(over)
    (run_dir / cr.PROV_DEMANDE).write_text(json.dumps(d), encoding="utf-8")
    return d


def _trips(tmp_path, monkeypatch, contenu=b"demande A"):
    t = tmp_path / "trips.parquet"
    t.write_bytes(contenu)
    monkeypatch.setattr(cr, "TRIPS", t)
    return cr._sha256(t, None)


def test_provenance_absente_ou_ancienne_non_verifiable(tmp_path):
    run = tmp_path / "run" / "edges_hourly.parquet"
    run.parent.mkdir()
    run.write_bytes(b"x")
    p = cr.run_demand_provenance(run, tmp_path / "absent.parquet")
    assert p["statut"] == "non_verifiable" and p["mode"] is None and "absent" in p["motif"]
    # schéma v1 (trips + trips_sha256 seulement) : toujours non vérifiable, aucun mode affirmé
    (run.parent / cr.PROV_DEMANDE).write_text(json.dumps({"trips_sha256": "ab" * 32}))
    p = cr.run_demand_provenance(run, tmp_path / "absent.parquet")
    assert p["statut"] == "non_verifiable" and p["mode"] is None and "schéma" in p["motif"]


def test_regle_des_demi_tours_affichee(tmp_path, monkeypatch):
    """H8 : uturn_mode et non_routables lus dans la provenance et affichés ; run antérieur à H8
    (clés absentes) signalé comme non consigné, jamais supposé."""
    sha = _trips(tmp_path, monkeypatch)
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    run = run_dir / "edges_hourly.parquet"
    run.write_bytes(b"sortie")
    _prov(run_dir, demand_kind="trips", trips_sha256=sha)
    mt = {"provenance_demande": cr.run_demand_provenance(run)}
    assert "non consignée (run antérieur à H8)" in cr.moteur_txt(mt)
    assert "non routables non consignés" in cr.moteur_txt(mt)
    assert "demi-tours non consignés" in cr.moteur_court(mt)
    _prov(
        run_dir,
        demand_kind="trips",
        trips_sha256=sha,
        assign=True,
        uturn_mode="interdits",
        non_routables=[411, 411],
    )
    mt = {"provenance_demande": cr.run_demand_provenance(run)}
    t = cr.moteur_txt(mt)
    assert "tous interdits sauf seule sortie" in t and "par graine : 411 / 411" in t
    assert cr.moteur_court(mt).endswith(", interdits")
    _prov(run_dir, demand_kind="trips", trips_sha256=sha, uturn_mode="osm", non_routables=[0])
    mt = {"provenance_demande": cr.run_demand_provenance(run)}
    assert "si la table OSM ne les interdit pas" in cr.moteur_txt(mt)
    assert "table : SHA non consigné" in cr.moteur_txt(mt)
    assert "arêtes isolées" not in cr.moteur_txt(mt)
    # H8 v4 (réserve c) : deux tables différentes donnent deux libellés différents.
    txt = {}
    for v, h in (("v2", "07efedfe" * 8), ("v3", "b6d1c312" * 8)):
        _prov(
            run_dir,
            demand_kind="trips",
            trips_sha256=sha,
            uturn_mode="osm",
            uturns={"name": "uturns_osm.parquet", "sha256": h},
            uturns_isolated_edges=[9583, 9584],
            non_routables=[0],
        )
        txt[v] = cr.moteur_txt({"provenance_demande": cr.run_demand_provenance(run)})
    assert "table SHA-256 07efedfe07efedfe…" in txt["v2"]
    assert "table SHA-256 b6d1c312b6d1c312…" in txt["v3"]
    assert "arêtes isolées par la règle : 2" in txt["v3"]
    assert cr.demi_tours_txt({"uturn_mode": "x", "non_routables": None}).startswith(
        "règle des demi-tours « x » inconnue"
    )


def test_provenance_v2_verifiee_et_refus(tmp_path, monkeypatch):
    sha = _trips(tmp_path, monkeypatch)
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    run = run_dir / "edges_hourly.parquet"
    run.write_bytes(b"sortie")
    _prov(run_dir, demand_kind="trips", trips_sha256=sha)
    p = cr.run_demand_provenance(run)
    assert p["statut"] == "verifiee" and p["trips_run_sha256_16"] == sha[:16]
    assert p["params_run_sha256_16"] == "cd" * 8 and p["mode"]["assign"] is False
    # statut en_cours : refusé
    _prov(run_dir, statut="en_cours", demand_kind="trips", trips_sha256=sha)
    with pytest.raises(ValueError, match="non terminé"):
        cr.run_demand_provenance(run)
    # Parquet remplacé par un autre run dans le même dossier : refusé
    _prov(run_dir, out_sha256="00" * 32, demand_kind="trips", trips_sha256=sha)
    with pytest.raises(ValueError, match="ne décrit pas"):
        cr.run_demand_provenance(run)
    # demande reconstruite après le run : refusé
    _prov(run_dir, demand_kind="trips", trips_sha256=sha)
    (tmp_path / "trips.parquet").write_bytes(b"demande B")
    with pytest.raises(ValueError, match="autre demande"):
        cr.run_demand_provenance(run)
    # demande od / synthetic : pas de fichier de trajets à comparer
    _prov(run_dir, demand_kind="od")
    assert cr.run_demand_provenance(run)["statut"] == "verifiee"


def test_rapport_provenance_non_verifiable_affichee(mini_projet, monkeypatch, tmp_path):
    txt = _rapport(mini_projet, monkeypatch, tmp_path, avec_split=False)
    assert "NON VÉRIFIABLE" in txt and "n'est PAS prouvé être celui du run" in txt


def test_build_refuse_run_en_cours_et_autre_demande(mini_projet, monkeypatch, tmp_path):
    root, run_dir, _ = mini_projet
    sha = _trips(tmp_path, monkeypatch)
    _prov(run_dir, statut="en_cours", demand_kind="trips", trips_sha256=sha)
    with pytest.raises(ValueError, match="non terminé"):
        cr.build(run_dir / "edges_hourly.parquet", root / "r.md", log=lambda *_: None)
    _prov(run_dir, demand_kind="trips", trips_sha256="ab" * 32)
    with pytest.raises(ValueError, match="autre demande"):
        cr.build(run_dir / "edges_hourly.parquet", root / "r.md", log=lambda *_: None)


def test_split_modifie_pendant_le_calcul_refuse(mini_projet, monkeypatch, tmp_path):
    root, run_dir, _ = mini_projet
    seq = iter(["a" * 64, "b" * 64])
    monkeypatch.setattr(cr, "splits_hash", lambda *_: next(seq))
    monkeypatch.setattr(cr, "check_demand_artifact", lambda *_: None)
    monkeypatch.setattr(
        cr, "provenance", lambda *_: {"splits_sha256": "b" * 64, "etiquette_splits": "x"}
    )
    monkeypatch.setattr(cr, "restrict_days", lambda d: d)
    monkeypatch.setattr(cr, "score_stations", lambda s: s)
    with pytest.raises(ValueError, match="a changé pendant le calcul"):
        cr.build(run_dir / "edges_hourly.parquet", root / "r2.md", log=lambda *_: None)


def test_stations_multimodales_calculees(mini_projet, monkeypatch, tmp_path):
    root = mini_projet[0]
    se = pl.read_parquet(root / "proc" / "sensor_edges.parquet").with_columns(
        kind=pl.lit("permanent"), station=pl.lit("p")
    )
    mm = pl.DataFrame(
        {
            "iu_ac": [None, None, None],
            "edge_id": [11, 12, 13],
            "usable": [True, True, False],
            "kind": ["multimodal"] * 3,
            "station": ["m1", "m1", "m2"],
            "lat": [48.9] * 3,
            "lon": [2.3] * 3,
        },
        schema_overrides={"iu_ac": pl.Int64, "edge_id": pl.Int32},
    )
    pl.concat([se, mm], how="diagonal_relaxed").write_parquet(
        root / "proc" / "sensor_edges.parquet"
    )
    txt = _rapport(mini_projet, monkeypatch, tmp_path, avec_split=False)
    assert "Les 1 stations multimodales usable" in txt  # m1 usable (2 lignes), m2 non


def _txt(mini_projet, monkeypatch, tmp_path, **prov):
    _prov(mini_projet[1], **prov)
    return _rapport(mini_projet, monkeypatch, tmp_path, avec_split=False)


def test_libelle_routage_fige_seulement_si_assign_faux(mini_projet, monkeypatch, tmp_path):
    txt = _txt(mini_projet, monkeypatch, tmp_path, assign=False)
    assert "routage figé, blocage partiel : ~2 % des arêtes" in txt
    assert "Routage figé et blocage partiel" in txt
    assert "affectation itérative" not in txt.lower()


def test_libelle_assign_vrai_mentionne_p1_pguided_t2(mini_projet, monkeypatch, tmp_path):
    txt = _txt(
        mini_projet,
        monkeypatch,
        tmp_path,
        assign=True,
        p_guided=0.5,
        max_iterations=4,
        reassign_frac=0.25,
        no_block_box=True,
    )
    assert "affectation itérative P1 : part guidée p_guided = 0.5, 4 itérations" in txt
    assert "T2, no_block_box" in txt
    assert "routage figé, blocage partiel" not in txt
    assert "Routage figé et blocage partiel" not in txt
    assert "Effet attendu sous routage figé" not in txt


def test_libelle_redraw_faux_meme_liste_vrai_retire(mini_projet, monkeypatch, tmp_path):
    sha = _trips(tmp_path, monkeypatch)
    txt = _txt(mini_projet, monkeypatch, tmp_path, demand_kind="trips", trips_sha256=sha)
    assert "même liste de trajets pour toutes les graines" in txt
    txt = _txt(
        mini_projet,
        monkeypatch,
        tmp_path,
        demand_kind="trips_redraw",
        trips_sha256=sha,
        redraw=True,
        demand_seed=99,
    )
    assert "même liste de trajets" not in txt
    assert "retirés à chaque graine (redraw, graine de demande 99)" in txt


def test_libelle_non_verifiable_sans_affirmation_de_mode(mini_projet, monkeypatch, tmp_path):
    txt = _rapport(mini_projet, monkeypatch, tmp_path, avec_split=False)  # aucun fichier v2
    assert "NON VÉRIFIABLE" in txt and "mode NON VÉRIFIABLE" in txt
    assert "routage figé, blocage partiel" not in txt
    assert "même liste de trajets" not in txt and "Routage figé et blocage" not in txt
    root = mini_projet[0]
    svg = _fig(root, "geh_stations").read_text(encoding="utf-8")
    assert "mode du moteur NON VÉRIFIABLE" in svg


def test_hash_des_parametres_est_celui_du_run(mini_projet, monkeypatch, tmp_path):
    txt = _txt(mini_projet, monkeypatch, tmp_path)
    assert "sha256/16 du run `" + "cd" * 8 + "`" in txt
    assert "DIFFÉRENT du fichier actuel" in txt  # le fichier jouet n'a pas ce hash
    (mini_projet[1] / cr.PROV_DEMANDE).unlink()
    txt = _rapport(mini_projet, monkeypatch, tmp_path, avec_split=False)  # sans provenance
    assert "hash des paramètres du run NON VÉRIFIABLE" in txt


def test_plafond_et_part_porte_lus_des_parametres_et_stats(mini_projet, monkeypatch, tmp_path):
    root = mini_projet[0]
    ep = tmp_path / "params_6_8.json"
    ep.write_text(
        json.dumps({"vehicle": {"occupancy_eff_length_m": 6.0, "jam_spacing_m": 8.0}}),
        encoding="utf-8",
    )
    monkeypatch.setattr(cr, "ENGINE_PARAMS", ep)
    (root / "demand_stats_jouet.json").write_text(
        json.dumps({**STATS_JOUET, "part_trajets_porte_8_9h": 0.412}), encoding="utf-8"
    )
    txt = _txt(mini_projet, monkeypatch, tmp_path)
    assert "6,0 / 8,0" in txt and "Plafond 0,75" in txt and "0,75" in txt
    assert "41,2 % des trajets de 8-9 h touchent une porte" in txt
    for c in ("86,6", "5,5 / 7,5", "0,73", "0,733"):
        assert c not in txt, c
    svg = _fig(root, "debit_occupation").read_text(encoding="utf-8")
    assert "6,0/8,0 = 0,75" in svg and "0,73" not in svg
    # clé absente des stats : « n/d », jamais un chiffre
    (root / "demand_stats_jouet.json").write_text(json.dumps(STATS_JOUET), encoding="utf-8")
    txt = _txt(mini_projet, monkeypatch, tmp_path)
    assert "touchant une porte : n/d (absente des stats)" in txt and "86,6" not in txt


def test_stats_liees_au_run_seulement_si_hash_egal(mini_projet, monkeypatch, tmp_path):
    root = mini_projet[0]
    sha = _trips(tmp_path, monkeypatch)
    txt = _txt(mini_projet, monkeypatch, tmp_path, demand_kind="trips", trips_sha256=sha)
    assert "stats de la demande actuelle, non liées au run" in txt  # stats sans hash de demande
    (root / "demand_stats_jouet.json").write_text(
        json.dumps({**STATS_JOUET, "trips_sha256": "00" * 32}), encoding="utf-8"
    )
    txt = _txt(mini_projet, monkeypatch, tmp_path, demand_kind="trips", trips_sha256=sha)
    assert "non liées au run" in txt  # hash différent
    (root / "demand_stats_jouet.json").write_text(
        json.dumps({**STATS_JOUET, "trips_sha256": sha}), encoding="utf-8"
    )
    txt = _txt(mini_projet, monkeypatch, tmp_path, demand_kind="trips", trips_sha256=sha)
    assert "non liées au run" not in txt and "facteur 3,141" in txt


# ----------------------------------------------------------------------------- P1-H H6 : fenêtre du run


def _run_fenetre(mini, monkeypatch, tmp_path, heures, start_h, hours, drain_h=1.0, cmd=None):
    """Restreint le Parquet du jouet à `heures`, écrit une provenance v2 avec la fenêtre, lance
    le rapport (sans split) et renvoie (texte, métriques)."""
    root, run_dir, _ = mini
    f = run_dir / "edges_hourly.parquet"
    pl.read_parquet(f).filter(pl.col("hour").is_in(heures)).write_parquet(f)
    if cmd is not None:
        (run_dir / "cmd.txt").write_text(cmd, encoding="utf-8")
    _prov(run_dir, start_h=start_h, hours=hours, drain_h=drain_h)
    txt = _rapport(mini, monkeypatch, tmp_path, avec_split=False)
    return txt, json.loads(_metrics(root).read_text(encoding="utf-8"))


def test_fenetre_courte_vitesse_non_evaluable_et_vidange_exclue(mini_projet, monkeypatch, tmp_path):
    # départs 7 h et 8 h, vidange 9 h : la pointe n'est que 8 h, l'heure 9 n'est pas comparée
    txt, mt = _run_fenetre(mini_projet, monkeypatch, tmp_path, [7, 8, 9], 7, 2)
    assert mt["fenetre"]["depart"] == [7, 8] and mt["fenetre"]["vidange"] == [9]
    assert mt["fenetre"]["pointe"] == [8] and mt["hours"] == [7, 8, 9]
    assert mt["station_heures"] == 4  # 2 stations x 2 heures de départ (9 h exclue)
    assert mt["sommes_pointe"] == {"m": 350.0, "c": 500.0}  # 8 h seulement
    assert [r["hour"] for r in mt["sommes_horaires"]] == [7, 8]
    v = mt["vitesse_7_21"]
    assert v["heures"] == [7, 8] and v["evaluable"] is False
    ligne = next(x for x in txt.splitlines() if x.startswith("| Vitesse moyenne intra-muros"))
    assert "non évaluable sur cette fenêtre (heures 7-8 h au lieu de 7-21 h)" in ligne
    assert "atteint" not in ligne and "manqué" not in ligne
    assert "calculée sur les heures 7-8 h" in ligne
    assert "Critère non évaluable sur cette fenêtre" in txt
    assert "critère 7-21 h non évaluable" in txt  # cause 2
    assert "heure(s) de vidange 9 h exclue(s)" in txt


def test_fenetre_courte_heures_reelles_dans_les_libelles(mini_projet, monkeypatch, tmp_path):
    txt, _ = _run_fenetre(mini_projet, monkeypatch, tmp_path, [7, 8, 9], 7, 2)
    assert "Pointe agrégée (1 heure(s) : 8 h)" in txt
    assert "/2 |" in txt and "/24" not in txt  # « x/N » : nombre réel d'heures
    assert "(24 h)" not in txt and "24 h," not in txt
    assert "(2 h)" in txt  # exactitude, kappa, référence naïve
    assert "Bandes TAG M3.1, 2 h," in txt
    assert "pointe (8 h)" in txt  # ligne du tableau GEH
    assert "heures 7-8 h, mêmes stations" in txt  # sensibilité : 7-9 h réduit à la fenêtre
    assert "3 runs indépendants assemblés" in txt  # 3 heures présentes, vidange comprise


def test_paragraphe_9_et_24_fenetres_seulement_pour_des_fenetres_24h(
    mini_projet, monkeypatch, tmp_path
):
    txt, _ = _run_fenetre(mini_projet, monkeypatch, tmp_path, [7, 8, 9], 7, 2)
    assert "9. **Fenêtres horaires**" not in txt
    assert "chaque heure part d'un réseau vide" not in txt
    assert "24 fenêtres à 3 graines" not in txt
    assert "2 graines, fenêtre de départs 7-8 h" in txt


def test_paragraphe_9_present_pour_24_fenetres(mini_projet, monkeypatch, tmp_path):
    txt = _rapport(mini_projet, monkeypatch, tmp_path, avec_split=False)  # 24 h, dossier h00
    assert "9. **Fenêtres horaires**" in txt
    assert "24 fenêtres à 2 graines" in txt


def test_vitesse_evaluable_si_toute_la_fenetre_7_21(mini_projet, monkeypatch, tmp_path):
    # départs 7-20 h (14 h) + vidange 21 h : le critère est évaluable et reçoit un verdict
    txt, mt = _run_fenetre(mini_projet, monkeypatch, tmp_path, list(range(7, 22)), 7, 14)
    assert mt["vitesse_7_21"]["evaluable"] is True and mt["fenetre"]["vidange"] == [21]
    assert mt["vitesse_7_21"]["heures"] == list(range(7, 21))
    ligne = next(x for x in txt.splitlines() if x.startswith("| Vitesse moyenne intra-muros"))
    assert "non évaluable" not in ligne
    assert ligne.rstrip().endswith(("manqué |", "atteint (sans calage : non interprétable) |"))


def test_fenetre_hors_7_21_aucune_vitesse_ni_plantage(mini_projet, monkeypatch, tmp_path):
    txt, mt = _run_fenetre(mini_projet, monkeypatch, tmp_path, [3, 4], 3, 1)
    assert mt["vitesse_7_21"]["heures"] == [] and mt["vitesse_7_21"]["evaluable"] is False
    assert mt["fenetre"]["pointe"] == []
    assert "n/d" in next(x for x in txt.splitlines() if x.startswith("| Vitesse moyenne"))


def test_moteur_cite_est_le_binaire_du_run(mini_projet, monkeypatch, tmp_path):
    cmd = "C:\\x\\scratch\\g\\cli_v4.exe --network n.parquet --seeds 1,2"
    txt, mt = _run_fenetre(mini_projet, monkeypatch, tmp_path, [7, 8, 9], 7, 2, cmd=cmd)
    assert mt["fenetre"]["binaire"] == "cli_v4.exe"
    assert "- Moteur : `cli_v4.exe` (version 0.9-test), d'après `cmd.txt` du run" in txt
    assert "engine/target/release/cli.exe" not in txt


def test_moteur_binaire_prefixe_fenetre_et_absent(mini_projet, tmp_path):
    _root, run_dir, _ = mini_projet
    (run_dir / "cmd.txt").write_text("[h08] /a/b/cli.exe --seeds 1\n[h09] /a/b/cli.exe", "utf-8")
    assert cr.bin_moteur(run_dir / "edges_hourly.parquet") == "cli.exe"
    (run_dir / "cmd.txt").unlink()
    assert cr.bin_moteur(run_dir / "edges_hourly.parquet") is None


def test_figures_versionnees_par_rapport_et_jamais_ecrasees(mini_projet, monkeypatch, tmp_path):
    root, run_dir, _ = mini_projet
    run = run_dir / "edges_hourly.parquet"
    cr.main(["--run", str(run), "--report", str(root / "docs" / "P1H_a_v1.md")])
    fig = root / "fig"
    assert sorted(x.name for x in fig.iterdir()) == [
        "P1H_a_v1_debit_occupation.svg",
        "P1H_a_v1_geh_stations.svg",
        "P1H_a_v1_profil_horaire.svg",
    ]
    assert not list(fig.glob("V1.8_*"))
    avant = {x.name: x.read_bytes() for x in fig.iterdir()}
    mavant = (root / "out" / "metrics_P1H_a_v1.json").read_bytes()
    # autre rapport : autres noms ; même rapport relancé (--force) : suffixe, aucun écrasement
    cr.main(["--run", str(run), "--report", str(root / "docs" / "P1H_b_v1.md")])
    cr.main(["--run", str(run), "--report", str(root / "docs" / "P1H_a_v1.md"), "--force"])
    assert len(list(fig.iterdir())) == 9
    assert (fig / "P1H_a_v1_geh_stations_2.svg").exists()
    assert all((fig / n).read_bytes() == b for n, b in avant.items())
    assert (root / "out" / "metrics_P1H_a_v1.json").read_bytes() == mavant
    assert (root / "out" / "metrics_P1H_a_v1_2.json").exists()


def test_prefixe_des_figures_rapport_generique_prend_le_dossier_du_run(tmp_path):
    run = tmp_path / "froid_ref" / "edges_hourly.parquet"
    assert cr.fig_prefix(tmp_path / "report.md", run) == "froid_ref"
    assert cr.fig_prefix(tmp_path / "P1H_x_v2.md", run) == "P1H_x_v2"


# ----------------------------------------------------------------------------- H6 : verdicts, NaN


def _ligne(txt, debut):
    return next(x for x in txt.splitlines() if x.startswith(debut))


def test_pointe_vide_aucun_verdict_ni_nan(mini_projet, monkeypatch, tmp_path):
    txt, _ = _run_fenetre(mini_projet, monkeypatch, tmp_path, [3, 4], 3, 1)
    nv = "non évaluable sur cette fenêtre (heures jugées : 3 h)"
    geh = _ligne(txt, "| GEH < 5, heures-capteurs de pointe")
    assert geh.rstrip().endswith(nv + " |")
    assert "atteint" not in geh and "manqué" not in geh
    etat = _ligne(txt, "| État de trafic")
    assert etat.rstrip().endswith(nv + " |")
    assert "pointe : n/a (aucune heure de pointe)" in txt
    m = re.search(r"[^a-z]nan[^a-z]", txt.lower())
    assert not m, txt[m.start() - 150 : m.end() + 50]
    assert "± nan" not in txt and "n/a ±" not in txt
    assert "pointe matin (8-10 h) (aucune heure dans la fenêtre) | 0 | 0 | — |" in txt


def test_pointe_partielle_aucun_verdict_valeurs_etiquetees(mini_projet, monkeypatch, tmp_path):
    txt, _ = _run_fenetre(mini_projet, monkeypatch, tmp_path, [7, 8, 9], 7, 2)
    nv = "non évaluable sur cette fenêtre (heures jugées : 7-8 h)"
    geh = _ligne(txt, "| GEH < 5, heures-capteurs de pointe")
    assert nv in geh and "atteint" not in geh and "manqué" not in geh
    assert "sur 8 h" in geh  # la valeur calculée est donnée, étiquetée par ses heures
    assert _ligne(txt, "| État de trafic").rstrip().endswith(nv + " |")
    assert "pointe matin (8-10 h) (heures du run : 8 h)" in txt
    svg = _fig(mini_projet[0], "geh_stations").read_text("utf-8")
    assert "heures de pointe 8 h" in svg


def test_pointe_complete_donne_un_verdict(mini_projet, monkeypatch, tmp_path):
    txt = _rapport(mini_projet, monkeypatch, tmp_path, avec_split=False)  # 24 h
    geh = _ligne(txt, "| GEH < 5, heures-capteurs de pointe")
    assert "non évaluable" not in geh and ("manqué" in geh or "atteint" in geh)
    assert "non évaluable sur cette fenêtre" not in _ligne(txt, "| État de trafic")


def test_etat_verdict_refuse_nan_et_pointe_partielle():
    nan = float("nan")
    fw = {"depart": list(range(24)), "pointe": cr.POINTE}
    e = {
        "exactitude_24h": 0.9,
        "naive_24h": 0.5,
        "exactitude_pointe": 0.9,
        "naive_pointe": 0.5,
        "kappa_24h": 0.4,
    }
    assert cr.etat_verdict(e, fw) == "atteint"
    for k in ("exactitude_24h", "naive_24h", "exactitude_pointe", "naive_pointe"):
        assert "non évaluable" in cr.etat_verdict({**e, k: nan}, fw), k
    assert "non évaluable" in cr.etat_verdict(e, {**fw, "pointe": [8]})


def test_reseau_aretes_derive_des_donnees(mini_projet, monkeypatch, tmp_path):
    txt, mt = _run_fenetre(mini_projet, monkeypatch, tmp_path, [7, 8, 9], 7, 2)
    assert mt["n_aretes_reseau"] == 4 and "(4 arêtes) :" in txt
    assert "22 594" not in txt


def test_binaire_sha256_si_fichier_sinon_non_verifiable(mini_projet, monkeypatch, tmp_path):
    exe = tmp_path / "cli_x.exe"
    exe.write_bytes(b"binaire factice")
    sha = cr._sha256(exe, None)
    txt, mt = _run_fenetre(mini_projet, monkeypatch, tmp_path, [7, 8, 9], 7, 2, cmd=f"{exe} --a")
    assert mt["fenetre"]["binaire_sha256"] == sha
    assert f"sha256/16 `{sha[:16]}`" in txt
    _, run_dir, _ = mini_projet
    (run_dir / "cmd.txt").write_text("absent_nulle_part.exe --a", encoding="utf-8")
    assert cr.bin_sha256(run_dir / "edges_hourly.parquet") is None


def test_binaire_hash_non_verifiable(mini_projet, monkeypatch, tmp_path):
    txt, _ = _run_fenetre(
        mini_projet, monkeypatch, tmp_path, [7, 8, 9], 7, 2, cmd="introuvable.exe --a"
    )
    assert "(version 0.9-test), d'après `cmd.txt` du run, hash non vérifiable" in txt


def test_binaire_non_consigne(mini_projet, monkeypatch, tmp_path):
    _, run_dir, _ = mini_projet
    (run_dir / "cmd.txt").unlink()
    txt = _rapport(mini_projet, monkeypatch, tmp_path, avec_split=False)
    assert "binaire NON CONSIGNÉ (`cmd.txt` absent du dossier du run)" in txt


def test_version_omise_si_provenance_sans_version(mini_projet, monkeypatch, tmp_path):
    _, run_dir, _ = mini_projet
    (run_dir / "cmd.txt").write_text("z.exe --a", encoding="utf-8")
    _prov(run_dir, engine_version=None)
    txt = _rapport(mini_projet, monkeypatch, tmp_path, avec_split=False)
    assert "- Moteur : `z.exe`, d'après `cmd.txt`" in txt and "(version" not in txt


def test_provenance_sans_fenetre_et_vidange_non_declaree(mini_projet, monkeypatch, tmp_path):
    txt = _rapport(mini_projet, monkeypatch, tmp_path, avec_split=False)
    assert "(heures présentes dans la sortie (provenance sans fenêtre))" in txt
    assert "aucune heure de vidange déclarée" in txt
    assert "heure(s) de vidange" not in txt


def test_carte_sans_pointe_titre_explicite(mini_projet, monkeypatch, tmp_path):
    _run_fenetre(mini_projet, monkeypatch, tmp_path, [3, 4], 3, 1)
    svg = _fig(mini_projet[0], "geh_stations").read_text("utf-8")
    assert "aucune heure de pointe dans la fenêtre" in svg


def test_en_route_en_fin_de_fenetre_heures_reelles(mini_projet, monkeypatch, tmp_path):
    _, run_dir, _ = mini_projet
    ligne = (
        "[h0{h}] graine 1 (demande 1) : en_cours={n} non_routables=0 coinces=1 ; "
        "mur : demande+routage 3.00 s, simulation 2 s\n"
    )
    (run_dir / "cli.log").write_text(
        ligne.format(h=7, n=100) + ligne.format(h=8, n=200), encoding="utf-8"
    )
    txt, _ = _run_fenetre(mini_projet, monkeypatch, tmp_path, [7, 8, 9], 7, 2)
    assert "100-200 véhicules en route en fin de fenêtre, heures 7-8 h)" in txt
    assert "en fin de fenêtre de pointe, 200-200 véhicules encore en route" in txt


def _sens_vidange(mini_projet, monkeypatch, tmp_path, hours_sens):
    from pipeline import splits_guard as sg

    root, run_dir, _ = mini_projet
    f = run_dir / "edges_hourly.parquet"
    pl.read_parquet(f).filter(pl.col("hour").is_in([7, 8, 9])).write_parquet(f)
    _prov(run_dir, start_h=7, hours=3, drain_h=1.0)  # sensibilité 7-9 h
    monkeypatch.setattr(sg, "SPLITS", tmp_path / "absent.json")
    sd = root / "sens2"
    sd.mkdir()
    pl.read_parquet(f).write_parquet(sd / "edges_hourly.parquet")
    _prov(sd, start_h=7, hours=hours_sens, drain_h=1.0)
    rep = root / "docs" / "SE_v1.md"
    cr.main(
        ["--run", str(f), "--report", str(rep), "--sens", "copie", str(sd / "edges_hourly.parquet")]
    )
    mt = json.loads(_metrics(root).read_text(encoding="utf-8"))
    return [r["run"] for r in mt["sensibilite_etat_initial_7_9h"]]


def test_vidange_du_run_de_sensibilite_exclue(mini_projet, monkeypatch, tmp_path):
    # le run de sensibilité déclare 9 h comme vidange : il ne couvre plus 7-9 h, il est écarté
    assert _sens_vidange(mini_projet, monkeypatch, tmp_path, 2) == ["run principal"]


def test_run_de_sensibilite_sans_vidange_est_garde(mini_projet, monkeypatch, tmp_path):
    assert _sens_vidange(mini_projet, monkeypatch, tmp_path, 3) == ["run principal", "copie"]


def test_etiquette_parametres_de_fixture_k1(tmp_path):
    """K1 : un run avec la fixture est étiqueté « paramètres de fixture » (champ du CLI, ou nom
    / SHA pour les runs antérieurs à K1) ; sans indice, l'étiquette est « non consignée »."""
    fx = tmp_path / "fixture.json"
    fx.write_bytes(b"fixture")
    sha = cr._sha256(fx, None)
    et = cr.params_etiquette
    assert et({"params_fixture": True, "params": {"name": "x.json"}}, fx) == cr.ETIQUETTE_FIXTURE
    assert et({"params_fixture": False, "params": {"name": "p.json"}}, fx).startswith(
        "hors fixture"
    )
    ancien = et({"params": {"name": "params_v1.json", "sha256": "00" * 32}}, fx)
    assert ancien.startswith(cr.ETIQUETTE_FIXTURE) and "antérieur à K1" in ancien
    assert et({"params": {"name": "copie.json", "sha256": sha}}, fx).startswith(
        cr.ETIQUETTE_FIXTURE
    )
    assert "non consignée" in et({"params": {"name": "copie.json", "sha256": "00" * 32}}, fx)


def test_etiquette_parametres_dans_la_provenance(tmp_path, monkeypatch):
    sha = _trips(tmp_path, monkeypatch)
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    run = run_dir / "edges_hourly.parquet"
    run.write_bytes(b"sortie")
    _prov(run_dir, demand_kind="trips", trips_sha256=sha, params_fixture=True)
    assert cr.run_demand_provenance(run)["params_etiquette"] == cr.ETIQUETTE_FIXTURE


def test_jumelles_des_tenues_sortent_du_calage(tmp_path, monkeypatch):
    """ADR-010 point 15 : une station de calage liée (même par chaîne K3) à une tenue notée sort ;
    la jumelle d'une station hors score seulement reste."""
    from pipeline import splits_guard as sg

    _ecrire_split(tmp_path, monkeypatch, _split_adr008())
    paires = tmp_path / "paires.parquet"
    # 1-3 (3 tenue) ; 2-10 et 10-8 (8 tenue, chaîne) ; 4-9 (9 hors score)
    pl.DataFrame({"a": [1, 2, 8, 4], "b": [3, 10, 10, 9]}).write_parquet(paires)
    assert sg.jumelles_tenues(paires) == {1, 2}
    se = pl.DataFrame({"iu_ac": [1, 2, 4, 5], "edge_id": [10, 20, 40, 50]})
    out, n = cr.sans_jumelles(se, paires)
    assert sorted(out["iu_ac"].to_list()) == [4, 5] and n == 2
    with pytest.raises(ValueError, match="paires K3 absentes"):
        sg.jumelles_tenues(tmp_path / "rien.parquet")


def test_jumelles_sans_split(tmp_path):
    from pipeline import splits_guard as sg

    assert sg.jumelles_tenues(tmp_path / "rien.parquet") == set()


def test_libelle_demande_lu_des_stats():
    d = {"n_stations": 505, "jours": 62, "lie_au_run": True}
    txt = cr.demande_txt({"demande": d})
    assert "505 stations et 62 jours" in txt and "869" not in txt
    assert cr.NON_LIE in cr.demande_txt({"demande": {**d, "lie_au_run": False}})


def test_demande_faits_stats_explicites(tmp_path):
    """GO v2 : une demande autre que la provisoire est liée au run par ses propres stats."""
    st = tmp_path / "stats.json"
    st.write_text(json.dumps({"trips_sha256": "a" * 64, "scale_factor": 1.5}), encoding="utf-8")
    f = cr.demande_faits("a" * 64, st)
    assert f["lie_au_run"] and f["facteur"] == 1.5 and f["source"] == "stats.json"
    assert not cr.demande_faits("b" * 64, st)["lie_au_run"]
    with pytest.raises(ValueError, match="ensemble"):
        cr.build(tmp_path / "e.parquet", tmp_path / "r.md", demande=tmp_path / "t.parquet")
