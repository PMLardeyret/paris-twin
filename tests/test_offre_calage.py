"""PROGRAMME 2.6 : calage rapide de l'offre (pipeline.offre_calage), sur données synthétiques."""

import datetime as dt
import json

import numpy as np
import polars as pl
import pytest

from pipeline import offre_calage as oc


def _triangle(iu, qmax, kc, n_per=12, kmax=40.0):
    """Nuage triangulaire : q monte jusqu'à qmax à kc, puis redescend (branche congestionnée)."""
    rows = []
    for k in np.arange(0.5, kmax, 0.5):
        q = qmax * k / kc if k <= kc else qmax * (kmax - k) / (kmax - kc)
        rows += [{"iu_ac": iu, "q": float(q), "k": float(k)}] * n_per
    return rows


def test_enveloppe_retrouve_capacite_et_occupation_critique():
    obs = pl.DataFrame(_triangle(1, 900.0, 16.0) + _triangle(2, 600.0, 12.0))
    env = oc.enveloppe(obs, {1: 1, 2: 2})
    r1 = env.filter(pl.col("iu_ac") == 1).row(0, named=True)
    r2 = env.filter(pl.col("iu_ac") == 2).row(0, named=True)
    assert r1["q_cap_voie"] == pytest.approx(900.0, rel=0.07)
    assert abs(r1["k_crit_pct"] - 16.0) <= oc.BIN_K
    assert r1["interieur"]
    # deux voies : débit par voie divisé par 2
    assert r2["q_cap_voie"] == pytest.approx(300.0, rel=0.07)
    assert abs(r2["k_crit_pct"] - 12.0) <= oc.BIN_K


def test_enveloppe_branche_montante_seule_non_interieure():
    obs = pl.DataFrame(_triangle(3, 500.0, 30.0, kmax=60.0)).filter(pl.col("k") < 20)
    r = oc.enveloppe(obs, {3: 1}).row(0, named=True)
    assert not r["interieur"]  # capacité jamais atteinte : borne basse


def test_enveloppe_ecarte_series_trop_courtes():
    obs = pl.DataFrame(_triangle(4, 500.0, 10.0, n_per=1))  # 79 heures < MIN_H
    assert oc.enveloppe(obs, {4: 1}).height == 0


def test_estimer_occupation_modele_et_vitesse_implicite():
    obs = pl.DataFrame(_triangle(1, 900.0, 16.0))
    ser = pl.DataFrame(
        {"iu_ac": [1], "voies": [1], "v_kmh": [30.0], "homogene": [True], "secteur": [False]}
    )
    t = oc.estimer(obs, ser, 5.5).row(0, named=True)
    # occupation du modèle à q_cap, vitesse libre : q x l_eff / v
    assert t["occ_modele_pct"] == pytest.approx(t["q_cap_voie"] * 5.5 / 30000 * 100)
    # Edie : v = q x l_eff / k
    assert t["v_implicite_kmh"] == pytest.approx(t["q_cap_voie"] * 5.5 / (t["k_crit_pct"] * 10))


def test_mediane_ic_deterministe_et_petits_effectifs():
    x = np.arange(1.0, 101.0)
    a = oc.mediane_ic(x, np.random.default_rng(1))
    b = oc.mediane_ic(x, np.random.default_rng(1))
    assert a == b and a["mediane"] == pytest.approx(50.5)
    assert a["ic95"][0] < 50.5 < a["ic95"][1]
    assert oc.mediane_ic(np.array([1.0, 2.0]), np.random.default_rng(1)) == {"n": 2}


def test_nuage_ne_lit_que_stations_et_jours_admis():
    d0, d1 = dt.datetime(2025, 3, 4, 8), dt.datetime(2025, 3, 5, 8)
    counts = pl.DataFrame(
        {
            "iu_ac": pl.Series([1, 1, 2, 1], dtype=pl.Int32),
            "t_start_local": [d0, d1, d0, d0],
            "q": pl.Series([100.0, 999.0, 999.0, None], dtype=pl.Float32),
            "k": pl.Series([5.0, 99.0, 99.0, 5.0], dtype=pl.Float32),
            "usable": [True, True, True, True],
        }
    ).lazy()
    o = oc.nuage(counts, [1], [d0.date()])
    assert o.height == 1 and o["q"][0] == 100.0


def test_series_homogeneite_et_secteur():
    se = pl.DataFrame(
        {
            "kind": ["permanent"] * 4,
            "usable": [True] * 4,
            "k3_role": [None, None, "representant", "doublon_calage"],
            "edge_id": pl.Series([10, 11, 20, 30], dtype=pl.Int32),
            "iu_ac": [1, 1, 2, 3],
        }
    )
    net = pl.DataFrame(
        {
            "edge_id": pl.Series([10, 11, 20, 30], dtype=pl.Int32),
            "lanes": [2, 3, 1, 1],
            "maxspeed_kmh": [30.0, 30.0, 50.0, 30.0],
            "highway": ["primary"] * 4,
            "source_voies": ["osm"] * 4,
        }
    )
    s = oc.series(se, net, {1: "calage", 2: "bordure", 3: "calage"}, {20})
    assert s["iu_ac"].to_list() == [1, 2]  # 3 = doublon K3, écarté
    r1, r2 = s.row(0, named=True), s.row(1, named=True)
    assert not r1["homogene"] and r2["homogene"]
    assert r2["secteur"] and not r1["secteur"] and r2["lot"] == "bordure"


def test_sensibilite_etiquetee_une_seule_cle(tmp_path, monkeypatch):
    base = {"supply": {"saturation_flow_vphgpl": 1800.0, "critical_occupancy_min": 0.12}, "x": 1}
    src = tmp_path / "params.json"
    src.write_text(json.dumps(base), "utf-8")
    monkeypatch.setattr(oc, "PARAMS", src)
    (f,) = oc.sensibilite({"s1500": 1500}, dest=tmp_path)
    p = json.loads(f.read_text("utf-8"))
    assert f.name == "params_sens_offre_s1500.json"
    assert p["supply"]["saturation_flow_vphgpl"] == 1500.0
    assert "SENSIBILITE" in p["etiquette_sensibilite"]
    p.pop("etiquette_sensibilite")
    p["supply"]["saturation_flow_vphgpl"] = 1800.0
    assert p == base


def _table(n=12):
    rng = np.random.default_rng(3)
    return pl.DataFrame(
        {
            "iu_ac": list(range(n)),
            "voies": [1, 2] * (n // 2),
            "v_kmh": [30.0] * (n - 2) + [50.0, 70.0],
            "homogene": [True] * (n - 1) + [False],
            "secteur": [True, False] * (n // 2),
            "interieur": [True] * n,
            "q_cap_voie": rng.uniform(200, 900, n),
            "k_crit_pct": rng.uniform(8, 25, n),
            "occ_modele_pct": rng.uniform(3, 10, n),
            "v_implicite_kmh": rng.uniform(8, 25, n),
        }
    )


def test_agreger_et_par_voies():
    t = _table()
    a = oc.agreger(t)
    assert a["30_kmh_toutes"]["q_cap_voie"]["n"] == 10
    assert a["30_kmh_secteur"]["k_crit_pct"]["n"] == 5
    assert a["50_kmh_toutes"]["q_cap_voie"] == {"n": 1}
    assert a == oc.agreger(t)  # graine fixe
    pv = oc.par_voies(t)
    assert {(r["v_kmh"], r["voies"]) for r in pv} == {(30.0, 1), (30.0, 2), (50.0, 1)}
    assert sum(r["n"] for r in pv) == 11  # la série non homogène (70 km/h) est exclue


def test_gc_refA_min_des_arcs_servis(tmp_path):
    csv = tmp_path / "plans.csv"
    pl.DataFrame(
        {
            "node_id": [1, 1, 2],
            "phase": [0, 1, 0],
            "aretes": ["10 11", "12", ""],
            "eff_green_s": [45.0, 30.0, 20.0],
            "cycle_s": [90.0, 90.0, 90.0],
        }
    ).write_csv(csv)
    se = pl.DataFrame(
        {
            "kind": ["permanent"] * 3,
            "usable": [True] * 3,
            "k3_role": [None] * 3,
            "edge_id": pl.Series([10, 12, 99], dtype=pl.Int32),
            "iu_ac": [1, 1, 2],
        }
    )
    t = pl.DataFrame(
        {
            "iu_ac": [1, 2],
            "voies": [1, 1],
            "q_cap_voie": [300.0, 400.0],
            "k_crit_pct": [15.0, 15.0],
            "interieur": [True, True],
            "secteur": [True, True],
        }
    )
    g = oc.gc_refA(csv, se, t)
    assert g["iu_ac"].to_list() == [1]  # la série 2 n'a aucun arc servi par un plan
    assert g["gc_refA"][0] == pytest.approx(30.0 / 90.0)
    assert g["s_equiv"][0] == pytest.approx(900.0)


def test_main_sens_et_refus_sans_force(tmp_path, monkeypatch, capsys):
    src = tmp_path / "params.json"
    src.write_text(json.dumps({"supply": {"saturation_flow_vphgpl": 1800.0}}), "utf-8")
    monkeypatch.setattr(oc, "PARAMS", src)
    monkeypatch.setattr(oc, "PROC", tmp_path)
    monkeypatch.setattr(oc.sensibilite, "__defaults__", (tmp_path,))
    assert oc.main(["--sens", "s1=1000"]) == 0
    assert (tmp_path / "params_sens_offre_s1.json").exists()
    out = tmp_path / "o.parquet"
    out.write_bytes(b"x")
    monkeypatch.setattr(oc, "OUT", out)
    assert oc.main([]) == 2  # sortie existante, pas de --force


def test_build_et_main_force_sur_donnees_synthetiques(tmp_path, monkeypatch):
    d0 = dt.date(2025, 3, 4)
    rows = _triangle(1, 900.0, 16.0)
    counts = pl.DataFrame(
        {
            "iu_ac": pl.Series([r["iu_ac"] for r in rows], dtype=pl.Int32),
            "t_start_local": [dt.datetime(2025, 3, 4, 8)] * len(rows),
            "q": pl.Series([r["q"] for r in rows], dtype=pl.Float32),
            "k": pl.Series([r["k"] for r in rows], dtype=pl.Float32),
            "usable": [True] * len(rows),
        }
    )
    ser = pl.DataFrame(
        {
            "iu_ac": [1],
            "voies": [1],
            "v_kmh": [30.0],
            "homogene": [True],
            "secteur": [True],
            "lot": ["calage"],
        }
    )
    params = {
        "vehicle": {"occupancy_eff_length_m": 5.5},
        "supply": {
            "saturation_flow_vphgpl": 1800.0,
            "critical_occupancy_min": 0.12,
            "critical_occupancy_max": 0.15,
        },
    }
    monkeypatch.setattr(oc, "charger", lambda: ([d0], {1: "calage"}, ser, params))
    monkeypatch.setattr(oc, "ROOT", tmp_path)
    for nom in ("NETWORK", "SCORE", "SENSORS", "COUNTS", "PAIRES_K3", "PARAMS"):
        f = tmp_path / f"{nom}.bin"
        f.write_bytes(nom.encode())
        monkeypatch.setattr(oc, nom, f)
    monkeypatch.setattr(oc, "PLANS_CSV", tmp_path / "absent.csv")
    monkeypatch.setattr(oc.splits_guard, "splits_hash", lambda: "h")
    t, stats = oc.build(counts.lazy())
    assert t.height == 1 and stats["series_estimees"] == 1 and stats["heures_admises"] == len(rows)
    assert "diagnostic_refA_secteur" not in stats
    assert stats["agregats"]["30_kmh_toutes"]["k_crit_pct"] == {"n": 1}
    counts.write_parquet(oc.COUNTS)
    monkeypatch.setattr(oc, "OUT", tmp_path / "o.parquet")
    monkeypatch.setattr(oc, "OUT_STATS", tmp_path / "o.json")
    assert oc.main(["--force"]) == 0
    s = json.loads((tmp_path / "o.json").read_text("utf-8"))
    assert s["sortie_sha256"] == oc._sha256(tmp_path / "o.parquet")
