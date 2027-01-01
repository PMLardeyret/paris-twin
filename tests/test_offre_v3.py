"""Protocole v3, P2 (S10_protocole_go_v3_v3 § 3, § 9.4) : pipeline.offre_v3 sur données SYNTHÉTIQUES.

Aucun fichier de données réelles n'est lu : réseau, capteurs, comptages, audit des feux et split
sont fabriqués ici (split dans tmp_path, garde-fou `splits_guard` actif).
"""

import datetime as dt
import json

import numpy as np
import polars as pl
import pytest

from pipeline import offre_v3 as ov
from pipeline import splits_guard as sg

UBAR = 0.9639
S0 = 1800.0
L_EFF = 5.5
JOURS = [dt.date(2025, 3, 4) + dt.timedelta(days=i) for i in range(30)]
HORS = dt.date(2025, 6, 3)  # jour de validation, jamais lu


def _tri(k, qmax, kc, kmax=40.0):
    return qmax * k / kc if k <= kc else qmax * max(kmax - k, 0.0) / (kmax - kc)


def _k(i):
    """Occupation déterministe couvrant 0 à 40 %."""
    return (i * 7.31) % 40.0


def _serie(iu, days, qmax, kc, kmax=40.0, nuit_k=None, kmax_obs=None):
    """Lignes de comptage d'une série : nuage triangulaire (capacité qmax à kc)."""
    rows = []
    for d, jour in enumerate(days):
        for h in range(24):
            k = _k(d * 24 + h + iu)
            if kmax_obs is not None:
                k = k * kmax_obs / 40.0
            if h in (1, 2, 3, 4):
                k = nuit_k if nuit_k is not None else 1.0 + 0.1 * h
            rows.append(
                {
                    "iu_ac": iu,
                    "t_start_local": dt.datetime.combine(jour, dt.time(h)),
                    "q": float(_tri(k, qmax, kc, kmax)),
                    "k": float(k),
                    "usable": True,
                }
            )
    return rows


def _arrays(rows):
    d = pl.DataFrame(rows)
    return (
        d["q"].to_numpy(),
        d["k"].to_numpy(),
        np.array([r["t_start_local"].date() for r in rows]),
        np.array([r["t_start_local"].hour for r in rows]),
    )


# ------------------------------------------------------------------ A1


def test_a1_nuage_a_capacite_et_k_crit_connus():
    rows = _serie(1, JOURS, 900.0, 16.0)
    r = ov.a1_serie(*_arrays(rows), np.random.default_rng(1), n_boot=30)
    assert r["estimable"] and r["statut"] == "saturante"
    assert r["c_s"] == pytest.approx(900.0, rel=0.05)
    assert abs(r["k_crit_pct"] - 16.0) <= ov.BIN_K
    assert r["n_cong"] >= ov.N_CONG_MIN and r["j_cong"] >= ov.J_CONG_MIN
    assert r["c_s_ic_bas"] <= r["c_s"] <= r["c_s_ic_haut"]
    # ρ_s : médiane de q à k ≥ k_crit + 5 rapportée à c_s (branche descendante)
    d = pl.DataFrame(rows).filter(pl.col("k") >= r["k_crit_pct"] + ov.DESC_PTS)
    assert r["rho_s"] == pytest.approx(d["q"].median() / r["c_s"])
    assert not r["suspecte"] and r["nf_nuit"] == 0.0


def test_a1_serie_censuree_branche_montante_seule():
    rows = _serie(2, JOURS, 500.0, 30.0, kmax=60.0, kmax_obs=20.0)
    r = ov.a1_serie(*_arrays(rows), np.random.default_rng(1), n_boot=10)
    assert r["estimable"] and r["statut"] == "censuree" and not r["branche_desc"]


def test_a1_signature_nocturne_rend_la_serie_suspecte_et_censuree():
    rows = _serie(3, JOURS, 900.0, 16.0, nuit_k=20.0)
    r = ov.a1_serie(*_arrays(rows), np.random.default_rng(1), n_boot=10)
    assert r["nf_nuit"] == 1.0 and r["suspecte"]
    assert r["branche_desc"] and r["statut"] == "censuree"
    # seuil : 5 % des heures 1 à 4 h à k ≥ 15 %
    q, k, j, h = _arrays(_serie(3, JOURS, 900.0, 16.0))
    nuit = np.flatnonzero(np.isin(h, ov.NUIT_H))
    k2 = k.copy()
    assert nuit.size == 120  # 30 jours x 4 heures
    k2[nuit[:6]] = 15.0  # 6 / 120 = 5 % : suspecte
    assert ov.a1_serie(q, k2, j, h, np.random.default_rng(1), n_boot=0)["suspecte"]
    k2[nuit[5]] = 14.9  # 5 / 120 < 5 %
    assert not ov.a1_serie(q, k2, j, h, np.random.default_rng(1), n_boot=0)["suspecte"]


def test_a1_trop_peu_d_heures_non_estimable():
    rows = _serie(4, JOURS[:8], 900.0, 16.0)  # 192 h < 200
    r = ov.a1_serie(*_arrays(rows), np.random.default_rng(1), n_boot=10)
    assert not r["estimable"] and r["statut"] == "non_estimable" and r["c_s"] is None


def test_tau_serie_calcule_a_la_main():
    q = np.array([100.0] * 150 + [200.0] * 60 + [40.0] * 10 + [900.0] * 5)
    k = np.array([2.0] * 150 + [5.0] * 60 + [1.0] * 10 + [30.0] * 5)
    r = ov.tau_serie(q, k, 2.0, False)
    # F : k ≤ 10 % et q / voies ≥ 50 : 150 + 60 heures (40 / 2 = 20 < 50 exclu ; k = 30 exclu)
    assert r["n_libre"] == 210
    attendu = (150 * 0.02 + 60 * 0.05) / (150 * 100 / 7200 + 60 * 200 / 7200)
    assert r["tau_s"] == pytest.approx(attendu, rel=1e-12)
    assert ov.tau_serie(q, k, 2.0, True)["tau_s"] is None
    assert ov.tau_serie(q[:150], k[:150], 2.0, False)["tau_s"] is None  # < 200 heures


# ------------------------------------------------------------------ A3


def test_kaplan_meier_contre_exemple_calcule_a_la_main():
    x = np.array([300.0, 400.0, 400.0, 500.0, 600.0, 700.0])
    ev = np.array([True, True, False, True, False, True])
    km = ov.kaplan_meier(x, ev)
    # 300 : n = 6, d = 1 -> 5/6 ; 400 : n = 5 (censure à 400 comptée), d = 1 -> 2/3 ;
    # 500 : n = 3, d = 1 -> 4/9 ≤ 0,5 -> ĉ = 500
    assert [t[:3] for t in km["table"]] == [
        (300.0, 6, 1),
        (400.0, 5, 1),
        (500.0, 3, 1),
        (700.0, 1, 1),
    ]
    assert km["table"][0][3] == pytest.approx(5 / 6)
    assert km["table"][1][3] == pytest.approx(2 / 3)
    assert km["table"][2][3] == pytest.approx(4 / 9)
    assert km["mediane"] == 500.0
    # médiane non atteinte : toutes censurées au-dessus
    assert (
        ov.kaplan_meier(np.array([1.0, 2.0, 3.0]), np.array([True, False, False]))["mediane"]
        is None
    )


def test_fusions_algorithmiques():
    ok = (30, 10)
    assert ov.fusions({"G1": ok, "G2": ok, "G3": ok}, 30, 10) == {
        "G1": "G1",
        "G2": "G2",
        "G3": "G3",
    }
    # G3 à 29 séries (cas connu du § 3.3) : fusion avec G2
    f = ov.fusions({"G1": ok, "G2": ok, "G3": (29, 12)}, 30, 10)
    assert f == {"G1": "G1", "G2": "G2+G3", "G3": "G2+G3"}
    # G3 à 9 événements : fusion aussi
    assert ov.fusions({"G1": ok, "G2": ok, "G3": (40, 9)}, 30, 10)["G3"] == "G2+G3"
    # G1 insuffisant : les trois
    f = ov.fusions({"G1": (10, 3), "G2": ok, "G3": ok}, 30, 10)
    assert set(f.values()) == {"G1+G2+G3"}
    # G2 seul insuffisant mais G2 + G3 suffisant
    assert ov.fusions({"G1": ok, "G2": (20, 5), "G3": (15, 6)}, 30, 10)["G2"] == "G2+G3"


def _pop(groupes_n):
    rows, iu = [], 0
    rng = np.random.default_rng(5)
    for g, (n, ev) in groupes_n.items():
        for i in range(n):
            iu += 1
            rows.append(
                {
                    "iu_ac": iu,
                    "groupe": g,
                    "voies": 2,
                    "c_s": float(2 * rng.uniform(400, 900)),
                    "statut": "saturante" if i < ev else "censuree",
                    "tau_s": 0.5,
                }
            )
    return pl.DataFrame(rows)


def test_km_groupes_fusion_et_identification():
    r = ov.km_groupes(_pop({"G1": (31, 12), "G2": (35, 15), "G3": (29, 14)}), n_boot=50)
    assert r["fusion"]["G3"] == "G2+G3" and r["fusion"]["G1"] == "G1"
    g23 = r["groupes"]["G2+G3"]
    assert g23["n"] == 64 and g23["evenements"] == 29 and g23["identifie"]
    assert g23["ic95"][0] <= g23["c_hat"] <= g23["ic95"][1]
    # trois groupes insuffisants même fusionnés : capacité de classe non identifiée
    r = ov.km_groupes(_pop({"G1": (5, 1), "G2": (5, 1), "G3": (5, 1)}), n_boot=10)
    assert r["groupes"]["G1+G2+G3"]["c_hat"] is None


# ------------------------------------------------------------------ A2 : descente


def _topo(edges):
    return ov.topologie(pl.DataFrame(edges, schema=["edge_id", "u", "v"], orient="row"))


def test_descente_feu_dans_chaine_et_par_descente():
    topo = _topo([(1, 10, 11), (2, 11, 12), (3, 12, 13), (4, 13, 14)])
    d = ov.descente([1, 2], topo, {12})
    assert d["cas"] == "feu_dans_chaine" and d["estar"] == [(2, 0)]
    d = ov.descente([1], topo, {13})
    assert d["cas"] == "feu_par_descente" and d["estar"] == [(3, 2)] and d["descente"] == [2, 3]


def test_descente_demi_tour_exclu():
    # 11 -> 10 est le demi-tour de 10 -> 11 : ni successeur ni prédécesseur compté
    topo = _topo([(1, 10, 11), (9, 11, 10), (2, 11, 12), (8, 12, 11)])
    d = ov.descente([1], topo, {12})
    assert d["cas"] == "feu_par_descente" and d["estar"] == [(2, 1)]


def test_descente_bifurcation_convergence_longueur():
    bif = _topo([(1, 10, 11), (2, 11, 12), (3, 11, 13)])
    d = ov.descente([1], bif, {12, 13})
    assert d["cas"] == "repli_bifurcation" and d["estar"] == [(1, 0)]
    conv = _topo([(1, 10, 11), (5, 15, 11), (2, 11, 12)])
    d = ov.descente([1], conv, {12})
    assert d["cas"] == "repli_convergence" and d["estar"] == [(1, 0)]
    # convergence plus bas, après une première arête descendue
    conv2 = _topo([(1, 10, 11), (2, 11, 12), (5, 15, 12), (3, 12, 13)])
    assert ov.descente([1], conv2, {13})["cas"] == "repli_convergence"
    lon = _topo([(1, 10, 11), (2, 11, 12), (3, 12, 13), (4, 13, 14), (6, 14, 15)])
    d = ov.descente([1], lon, {15})  # le feu est à la 4e arête descendue
    assert d["cas"] == "repli_longueur" and d["estar"] == [(1, 0)] and d["descente"] == [2, 3, 4]
    assert ov.descente([1], lon, {14})["cas"] == "feu_par_descente"  # 3e arête : admise
    fin = _topo([(1, 10, 11)])
    assert ov.descente([1], fin, {99})["cas"] == "repli_sans_successeur"


def test_ordonner_chaine_suit_le_sens_de_circulation():
    topo = _topo([(1, 10, 11), (2, 11, 12), (3, 20, 21)])
    assert ov.ordonner_chaine([1, 2], topo) == ([1, 2], True)
    assert ov.ordonner_chaine([2, 1], topo) == ([1, 2], True)  # seq contre le sens
    assert ov.ordonner_chaine([1, 3], topo) == ([1, 3], False)


# ------------------------------------------------------------------ monde synthétique complet


def _monde(tmp_path, monkeypatch, n_extra=0):
    """Réseau en ligne 1 → 2 → 3 → 4 → 5 (+ 6 → 3), feu au nœud 3 ; stations :
    1 (calage, arête 10), 2 (calage, arête 12), 3 (tenue, 11), 4 (jumelle K3 de la tenue),
    5 (bordure, 13), 7 (calage, hors secteur) ; `n_extra` séries de calage secondary hors
    secteur (100 + i, arête 1000 + i), les 12 premières saturantes, les autres censurées."""
    extra = list(range(100, 100 + n_extra))
    f = tmp_path / "splits.json"
    f.write_text(
        json.dumps(
            {
                "jours": {
                    "calage": [d.isoformat() for d in JOURS],
                    "validation": [HORS.isoformat()],
                },
                "stations": {
                    "plis": {"a": [1, 2, 4, 7, *extra], "t": [3], "b": [5]},
                    "plis_tenus_a_l_ecart": ["t"],
                    "plis_bordure": ["b"],
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(sg, "SPLITS", f)
    paires = tmp_path / "paires.parquet"
    pl.DataFrame({"a": [3], "b": [4]}).write_parquet(paires)
    days, lots = ov.charger_admission(paires)
    net = pl.DataFrame(
        {
            "edge_id": pl.Series(
                [10, 11, 12, 13, 20, 30] + [900 + i for i in extra], dtype=pl.Int32
            ),
            "u": [1, 2, 3, 4, 6, 7] + [2000 + 2 * i for i in extra],
            "v": [2, 3, 4, 5, 3, 8] + [2001 + 2 * i for i in extra],
            "highway": ["secondary", "secondary", "primary", "residential", "tertiary", "primary"]
            + ["secondary"] * n_extra,
            "maxspeed_kmh": [30.0, 30.0, 30.0, 30.0, 30.0, 50.0] + [30.0] * n_extra,
            "length_m": [120.0, 80.0, 100.0, 60.0, 90.0, 200.0] + [100.0] * n_extra,
        }
    )
    se = pl.DataFrame(
        {
            "kind": ["permanent"] * (6 + n_extra),
            "iu_ac": [1, 2, 3, 4, 5, 7, *extra],
            "edge_id": pl.Series(
                [10, 12, 11, 11, 13, 30] + [900 + i for i in extra], dtype=pl.Int32
            ),
            "seq": pl.Series([0] * (6 + n_extra), dtype=pl.Int32),
            "usable": [True] * (6 + n_extra),
            "observe": [True] * (6 + n_extra),
            "k3_role": [None, None, "representant", "doublon", None, None] + [None] * n_extra,
        }
    )
    simule = pl.DataFrame(
        {
            "edge_id": pl.Series([10, 11, 12, 13, 20], dtype=pl.Int32),
            "role": ["entree", "interieur", "interieur", "sortie", "entree"],
        }
    )
    audit = pl.DataFrame(
        {
            "node_id": [3, 3],
            "edge_id": [11, 20],
            "cycle_s": [90.0, 90.0],
            "eff_green_s": [40.0, 44.0],
        }
    )
    voies_gen = {10: 1, 11: 1, 12: 2, 13: 1, 20: 1, 30: 2} | {900 + i: 1 for i in extra}
    rows = (
        _serie(1, JOURS, 2500.0, 16.0)  # capacité au-delà de s₀ γ : plafond φ = 1
        + _serie(2, JOURS, 900.0, 14.0)
        + _serie(7, JOURS, 800.0, 14.0)
        + _serie(3, JOURS, 700.0, 12.0)  # tenue
        + _serie(4, JOURS, 650.0, 12.0)  # jumelle de la tenue
        + _serie(5, JOURS, 600.0, 12.0)  # bordure
        + _serie(99, JOURS, 300.0, 12.0)  # station inconnue
        + _serie(1, [HORS], 100.0, 12.0)  # jour de validation
        + _serie(2, [HORS], 100.0, 12.0)
    )
    for j, i in enumerate(extra):
        if j < 12:
            rows += _serie(i, JOURS, 500.0 + 20.0 * j, 14.0)
        else:
            rows += _serie(i, JOURS, 900.0, 30.0, kmax=60.0, kmax_obs=20.0)
    counts = pl.DataFrame(rows).with_columns(
        pl.col("iu_ac").cast(pl.Int32), pl.col("q").cast(pl.Float32), pl.col("k").cast(pl.Float32)
    )
    # lignes non utilisables d'une station admise
    bad = counts.filter(pl.col("iu_ac") == 2).head(30).with_columns(usable=pl.lit(False))
    counts = pl.concat([counts, bad])
    return {
        "days": days,
        "lots": lots,
        "se": se,
        "net": net,
        "simule": simule,
        "score": {10, 11, 12},
        "voies_gen": voies_gen,
        "audit": audit,
        "counts": counts,
    }


def _run(m, counts=None, **kw):
    kw = {"n_boot_jours": 20, "n_boot_series": 20} | kw
    return ov.run(
        (m["counts"] if counts is None else counts).lazy(),
        m["days"],
        m["lots"],
        m["se"],
        m["net"],
        m["simule"],
        m["score"],
        m["voies_gen"],
        m["audit"],
        UBAR,
        S0,
        L_EFF,
        **kw,
    )


def _empreintes(res):
    return {k: ov.empreinte(res[k]) for k in ("series", "aretes", "surcharges", "boucles")} | {
        "classes": ov.empreinte({k: v for k, v in res["classes"].items() if k != "splits_sha256"})
    }


def test_monde_admission_par_splits_guard(tmp_path, monkeypatch):
    m = _monde(tmp_path, monkeypatch)
    assert m["lots"] == {1: "calage", 2: "calage", 7: "calage", 5: "bordure"}
    assert m["days"] == JOURS


def test_a2_descente_plafond_et_classe(tmp_path, monkeypatch):
    m = _monde(tmp_path, monkeypatch)
    res = _run(m)
    a = {r["edge_id"]: r for r in res["aretes"].to_dicts()}
    s = {r["iu_ac"]: r for r in res["series"].to_dicts()}
    # série 1 sur l'arête 10 : descente jusqu'au feu du nœud 3 (arête 11, γ = 40 / 90)
    assert s[1]["cas_descente"] == "feu_par_descente" and s[1]["estar"] == [11]
    g = 40.0 / 90.0
    assert a[11]["serie"] == 1 and a[11]["distance"] == 1 and a[11]["gamma"] == pytest.approx(g)
    assert s[1]["statut"] == "saturante"
    brut = UBAR * s[1]["c_s"] / (S0 * 1 * g)
    assert brut > 1 and a[11]["phi_brut"] == pytest.approx(brut)
    assert a[11]["phi"] == ov.PHI_MAX and a[11]["plafonne"]
    assert a[11]["ecart_plafond_vph"] == pytest.approx(s[1]["c_s"] - S0 * g / UBAR)
    assert res["classes"]["aretes_plafonnees"][0]["edge_id"] == 11
    # série 2 sur l'arête 12 : pas de feu en aval ; repli sur la dernière arête, γ = 1
    assert s[2]["cas_descente"] == "repli_sans_successeur" and s[2]["estar"] == [12]
    assert a[12]["gamma"] == 1.0 and a[12]["serie"] == 2
    assert a[12]["phi"] == pytest.approx(min(1.0, UBAR * s[2]["c_s"] / (S0 * 2)))
    # arêtes sans série : règle de classe (ici non identifiée : φ_g = 1)
    for e in (10, 13, 20):
        assert a[e]["source"] == "classe" and a[e]["phi"] == 1.0
    assert res["classes"]["cas_descente"]["feu_par_descente"] == 1
    # la série hors secteur (7) est estimée en A1 mais n'a pas d'arête de contrôle
    assert s[7]["estimable"] and s[7]["estar"] is None
    # la tenue (3), sa jumelle (4), la bordure (5) et l'inconnue (99) ne sont pas lues
    assert set(s) == {1, 2, 7}


def test_serie_censuree_prend_le_max_avec_phi_g(tmp_path, monkeypatch):
    m = _monde(tmp_path, monkeypatch)
    # série 2 rendue censurée : branche montante seule
    c = m["counts"].filter(pl.col("iu_ac") != 2)
    c2 = pl.DataFrame(_serie(2, JOURS, 400.0, 30.0, kmax=60.0, kmax_obs=20.0)).with_columns(
        pl.col("iu_ac").cast(pl.Int32), pl.col("q").cast(pl.Float32), pl.col("k").cast(pl.Float32)
    )
    res = _run(m, pl.concat([c, c2]))
    a = {r["edge_id"]: r for r in res["aretes"].to_dicts()}
    assert a[12]["source"] == "serie_censuree"
    assert a[12]["phi"] == 1.0  # max(φ_g = 1 non identifié, ū c_s / (s₀ voies))


def test_bordure_ignoree_par_defaut_et_sensibilite(tmp_path, monkeypatch):
    m = _monde(tmp_path, monkeypatch)
    res = _run(m)
    assert 5 not in res["series"]["iu_ac"].to_list()
    a13 = res["aretes"].filter(pl.col("edge_id") == 13).row(0, named=True)
    assert a13["source"] == "classe"  # arête portée par la bordure seule : règle de classe
    sens = _run(m, population=("calage", "bordure"))
    assert 5 in sens["series"]["iu_ac"].to_list()
    assert sens["aretes"].filter(pl.col("edge_id") == 13)["serie"].item() == 5
    with pytest.raises(ValueError):
        _run(m, population=("tenues",))


def test_conversion_par_un_sur_ubar_si_d_coupe(tmp_path, monkeypatch):
    m = _monde(tmp_path, monkeypatch)
    avec_d = _run(m)["surcharges"]
    sans_d = _run(m, d_coupe=True)["surcharges"]
    assert avec_d["edge_id"].to_list() == sans_d["edge_id"].to_list()
    assert avec_d["lanes"].to_list() == sans_d["lanes"].to_list()
    a = (S0 * avec_d["lanes"] * avec_d["capacity_factor"]).to_numpy()
    b = (S0 * sans_d["lanes"] * sans_d["capacity_factor"]).to_numpy()
    assert np.all(np.abs(a - UBAR * b) <= 1e-12 * np.abs(a))
    # aucun nouveau plafonnement : le facteur peut atteindre 1 / ū
    assert sans_d["capacity_factor"].max() == pytest.approx(1.0 / UBAR)


def test_format_des_fichiers_moteur(tmp_path, monkeypatch):
    m = _monde(tmp_path, monkeypatch)
    res = _run(m)
    s = res["surcharges"]
    assert s.schema == {"edge_id": pl.Int64, "lanes": pl.Int64, "capacity_factor": pl.Float64}
    assert s["edge_id"].is_unique().all() and s.height == 5
    assert (s["lanes"] >= 1).all() and (s["capacity_factor"] > 0).all()
    assert s.filter(pl.col("edge_id") == 12)["lanes"].item() == 2  # voies générales (A0)
    b = res["boucles"]
    assert b.schema == {
        "serie": pl.String,
        "rang": pl.Int64,
        "edge_id": pl.Int64,
        "voies": pl.Float64,
        "d_m": pl.String,
    }
    r1 = b.filter(pl.col("serie") == "1").row(0, named=True)
    assert r1["rang"] == 0 and r1["edge_id"] == 10
    assert [float(x) for x in r1["d_m"].split(";")] == [60.0, 20.0, 40.0, 80.0]
    assert "7" not in b["serie"].to_list()  # chaîne hors du secteur simulé
    p = tmp_path / "s.parquet"
    s.write_parquet(p)
    assert pl.read_parquet(p).equals(s)


def test_boucles_chaine_de_l_aval_vers_l_amont():
    t = pl.DataFrame(
        {
            "iu_ac": [9],
            "secteur": [True],
            "contigue": [True],
            "chaine": [[10, 11]],
            "longueur_m": [200.0],
            "voies": [2],
        }
    )
    b = ov.boucles(t, {10, 11})
    assert b["edge_id"].to_list() == [11, 10] and b["rang"].to_list() == [0, 1]
    assert b["d_m"][0].split(";")[0] == "100.0"
    assert ov.boucles(t, {10}).height == 0


def test_deterministe(tmp_path, monkeypatch):
    m = _monde(tmp_path, monkeypatch)
    assert _empreintes(_run(m)) == _empreintes(_run(m))


def test_etancheite_du_split(tmp_path, monkeypatch):
    """§ 1 : ×3 sur toutes les lignes non admises (bordure comprise) = sorties identiques ;
    ×1,5 sur les lignes admises = sorties changées."""
    m = _monde(tmp_path, monkeypatch)
    c = m["counts"]
    adm = (
        pl.col("usable")
        & pl.col("iu_ac").cast(pl.Int64).is_in([1, 2, 7])
        & pl.col("t_start_local").dt.date().is_in(JOURS)
    )
    e0 = _empreintes(_run(m))
    brouille = c.with_columns(
        q=pl.when(adm).then(pl.col("q")).otherwise(pl.col("q") * 3),
        k=pl.when(adm).then(pl.col("k")).otherwise(pl.col("k") * 3),
    )
    assert _empreintes(_run(m, brouille)) == e0
    temoin = c.with_columns(q=pl.when(adm).then(pl.col("q") * 1.5).otherwise(pl.col("q")))
    e2 = _empreintes(_run(m, temoin))
    assert e2["series"] != e0["series"] and e2["aretes"] != e0["aretes"]


def test_ubar_invalide_refuse(tmp_path, monkeypatch):
    m = _monde(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        ov.run(
            m["counts"].lazy(), m["days"], m["lots"], m["se"], m["net"], m["simule"],
            m["score"], m["voies_gen"], m["audit"], 0.0, S0, L_EFF,
        )  # fmt: skip


def test_audit_incoherent_refuse():
    with pytest.raises(ValueError):
        ov.gammas(
            pl.DataFrame(
                {
                    "node_id": [3, 3],
                    "edge_id": [11, 11],
                    "cycle_s": [90.0] * 2,
                    "eff_green_s": [40.0] * 2,
                }
            )
        )


def test_groupes_de_classe():
    assert ov.groupe("primary_link") == "G1" and ov.groupe("secondary") == "G2"
    assert ov.groupe("living_street") == "G3" and ov.groupe("service") is None
    assert ov.groupe(None) is None


def test_phi_g_identifie_gamma_bar_et_alerte(tmp_path, monkeypatch):
    m = _monde(tmp_path, monkeypatch, n_extra=32)
    res = _run(m)
    c = res["classes"]
    # G1 (1 série) insuffisant : les trois groupes fusionnent (§ 3.3)
    assert set(c["km"]["fusion"].values()) == {"G1+G2+G3"}
    g = c["groupes"]["G1+G2+G3"]
    pop = res["series"].filter(pl.col("pop_classe"))
    assert g["n"] == pop.height == 34 and g["evenements"] == 14
    km = ov.kaplan_meier(
        (pop["c_s"] / pop["voies"]).to_numpy(), (pop["statut"] == "saturante").to_numpy()
    )
    assert g["c_hat"] == km["mediane"] is not None
    # γ̄ = médiane des γ des arêtes du secteur à feu (11 : 40/90, 20 : 44/90)
    assert g["gamma_bar"] == pytest.approx(42.0 / 90.0)
    phi_g = UBAR * g["c_hat"] / (S0 * 42.0 / 90.0)
    assert g["phi_g_brut"] == pytest.approx(phi_g) and g["phi_g"] == pytest.approx(min(1.0, phi_g))
    a10 = res["aretes"].filter(pl.col("edge_id") == 10).row(0, named=True)
    assert a10["source"] == "classe" and a10["phi"] == pytest.approx(min(1.0, phi_g))
    assert g["alerte_phi_044"] == (phi_g < ov.PHI_ALERTE)
    assert g["phi_g_ecrete_044"] == pytest.approx(max(min(1.0, phi_g), ov.PHI_ALERTE))
    # τ_g, v_b, occupation critique du modèle à la boucle (§ 3.4)
    tg = c["tau"]["groupes"]["G1+G2+G3"]["tau_g"]
    assert tg == pytest.approx(float(pop["tau_s"].drop_nulls().median()))
    assert c["tau"]["groupes"]["G1+G2+G3"]["v_b_kmh"] == pytest.approx(L_EFF / tg * 3.6)
    assert c["occupation_critique_boucle"]["G2"] == pytest.approx(g["c_hat"] * tg / 3600.0)
