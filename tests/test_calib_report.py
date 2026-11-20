"""Rapport simulé vs observé (V1.8) : GEH, bandes TAG, états, jointure, Edie ; cas jouets."""

import datetime as dt
import json
import math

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
    assert "NON INFORMATIF" in cr.etat_verdict({**e, "kappa_24h": 0.09})
    e.update(naive_24h=0.5, kappa_24h=0.5)
    assert cr.etat_verdict(e) == "atteint"
    assert cr.etat_verdict({**e, "exactitude_24h": 0.6}) == "manqué"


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


@pytest.fixture
def mini_projet(tmp_path, monkeypatch):
    """Projet jouet complet : 2 stations (la 2 sans occupation), 1 arête de périphérique."""
    root = tmp_path
    (root / ".git" / "refs" / "heads").mkdir(parents=True)
    (root / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (root / ".git" / "refs" / "heads" / "main").write_text("abcdef1234\n", encoding="utf-8")
    proc = root / "proc"
    proc.mkdir()
    pl.DataFrame(
        {
            "iu_ac": [1, 2, None],
            "edge_id": [10, 20, 40],
            "usable": [True, True, True],
            "lat": [48.85, 48.86, 48.87],
            "lon": [2.30, 2.35, 2.40],
        },
        schema_overrides={"iu_ac": pl.Int64, "edge_id": pl.Int32},
    ).write_parquet(proc / "sensor_edges.parquet")
    pl.DataFrame(
        {
            "edge_id": [10, 20, 30, 40],
            "length_m": [1000.0, 500.0, 2000.0, 100.0],
            "lanes": [2, 1, 3, 1],
            "peripherique": [False, False, True, False],
        },
        schema_overrides={"edge_id": pl.Int32},
    ).write_parquet(proc / "network_paris.parquet")
    rows = []
    for h in range(24):
        t = dt.datetime(2025, 3, 11, h)
        pt = h in POINTE_TEST
        rows.append((1, t, 300.0 if pt else 100.0, 40.0 if pt else 10.0, True))
        rows.append((2, t, 200.0, None, True))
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
                (30, h, s, 50, 0.8 if h == 8 else 0.01, 60.0, 5.0 if h == 8 else 0.0),
                (40, h, s, 5, 0.0, float("nan"), 0.0),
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
        "NETWORK": proc / "network_paris.parquet",
        "ENGINE_PARAMS": params,
        "TRIPS": root / "absent.parquet",
        "OUT_DIR": root / "out",
        "FIG_DIR": root / "fig",
    }.items():
        monkeypatch.setattr(cr, name, val)
    monkeypatch.setattr(cr, "jours_retenus", lambda year: [dt.date(2025, 3, 11)])
    return root, run_dir, sens


def test_rapport_de_bout_en_bout(mini_projet):
    root, run_dir, sens = mini_projet
    rep = root / "docs" / "X_v2.md"
    run = str(run_dir / "edges_hourly.parquet")
    cr.main(["--run", run, "--report", str(rep), "--sens", "copie", str(sens)])
    mt = json.loads((root / "out" / "metrics.json").read_text(encoding="utf-8"))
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
    assert md.startswith("# V1.8 Comparaison simulé vs observé (v2)")
    assert "Pointe agrégée (5 heures : 8-10 h + 17-20 h) : Σ observé 2 500, Σ simulé 1 750" in md
    assert "**NON INFORMATIF**" in md
    assert "commit `abcdef1`" in md
    assert "est la PLUS favorable des 2 essayées" in md  # copie : Σ M / Σ C égaux
    assert "h10 : 4 580 s" in md
    assert md.count("\n9. **Fenêtres horaires**") == 1
    assert md.index("\n8. **Pas") < md.index("\n9. **Fen")
    for f in ("V1.8_geh_stations", "V1.8_debit_occupation", "V1.8_profil_horaire"):
        assert (root / "fig" / f"{f}.svg").exists()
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
    mt = json.loads((root / "out" / "metrics.json").read_text(encoding="utf-8"))
    assert mt["sommes_pointe"] == {"m": 1750.0, "c": 2500.0}
    assert mt["fenetres_journal"] is None


def _garde_env(tmp_path, monkeypatch, stats_hash="ok"):
    """Environnement synthétique : aucun fichier de data/processed requis."""
    from pipeline import splits_guard as sg

    f = tmp_path / "s.json"
    f.write_text(
        json.dumps(
            {
                "jours": {"calage": ["2025-01-08"], "validation": ["2025-01-09"]},
                "stations": {"plis": {"0": ["1", "2"], "1": ["3"]}, "plis_tenus_a_l_ecart": ["1"]},
            }
        ),
        encoding="utf-8",
    )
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

    def fake_read(path, *a, **k):
        return {"sim": sim, "net": net, "sens": sensors}[getattr(path, "name", str(path))]

    monkeypatch.setattr(sg, "SPLITS", f)
    monkeypatch.setattr(sg, "DEMAND_STATS", st)
    monkeypatch.setattr(cr, "ENGINE_PARAMS", ep)
    monkeypatch.setattr(cr, "NETWORK", "net")
    monkeypatch.setattr(cr, "SENSORS", "sens")
    monkeypatch.setattr(cr.pl, "read_parquet", fake_read)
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


def _rapport(mini_projet, monkeypatch, tmp_path, avec_split):
    from pipeline import splits_guard as sg

    root, run_dir, sens = mini_projet
    f = tmp_path / "splits_tmp.json"
    if avec_split:
        f.write_text(
            json.dumps(
                {
                    "jours": {"calage": ["2025-03-11"], "validation": ["2025-03-12"]},
                    "stations": {"plis": {"0": ["1"], "1": ["2"]}, "plis_tenus_a_l_ecart": ["1"]},
                }
            ),
            encoding="utf-8",
        )
        st = tmp_path / "stats_tmp.json"
        st.write_text(json.dumps({"splits_sha256": sg.splits_hash(f)}), encoding="utf-8")
        monkeypatch.setattr(sg, "DEMAND_STATS", st)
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
