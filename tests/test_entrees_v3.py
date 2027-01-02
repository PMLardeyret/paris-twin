"""Protocole v3, P4 (S10_protocole_go_v3_v3 § 5.1 à 5.5, § 5.7, § 9.4) : pipeline.entrees_v3 sur
données SYNTHÉTIQUES.

Aucun fichier réel : réseau, capteurs, comptages, incidence, bilans a priori, sorties de P2 et
split sont fabriqués ici (split dans tmp_path, garde-fou `splits_guard` actif). Les cibles sont
calculées à la main, par boucles sur les itinéraires, indépendamment du tenseur du module.

Monde : entrées observées O = {10, 11}, a priori A = {20, 21, 22, 23, 24} (24 ne passe que par
l'arête 60, non notée : non identifiée), source interne. Séries notées (calage) : 1 (arête 50),
2 (51 et 52, moyenne), 3 (53), 4 (54), 5 (55). Station 6 : calage, hors secteur noté ; 8 :
bordure ; 9 : tenue (arc 50) ; 99 : inconnue ; jour HORS : validation.
"""

import datetime as dt
import json
import math

import numpy as np
import polars as pl
import pytest

from pipeline import entrees_v3 as ev
from pipeline import offre_v3 as ov
from pipeline import splits_guard as sg

UBAR = 0.9639
S0 = 1800.0
JOURS = [dt.date(2025, 3, 4) + dt.timedelta(days=i) for i in range(10)]
HORS = dt.date(2025, 6, 3)
H = ev.H_FEN
OBS = [10, 11]
APR = [20, 21, 22, 23, 24]
# itinéraires : source → [(arête, décalage d'heure de passage)]
ROUTES = {
    "10": [(50, 0), (51, 0)],
    "11": [(52, 0), (53, 0)],
    "20": [(50, 0), (54, 0)],
    "21": [(51, 0), (55, 1)],
    "22": [(53, 0), (55, 0)],
    "23": [(54, 0), (52, 0)],
    "24": [(60, 0)],
    "interne": [(50, 0), (53, 0), (55, 0)],
}
SERIES = {1: [50], 2: [51, 52], 3: [53], 4: [54], 5: [55]}


def p_ap(e, h):
    return 40 + 4 * (e % 10) + 2 * h  # entier pair


def n_int(h):
    return 30 + h


def r_vrai(h):
    return 0.8 + 0.02 * (h - 6)


def _rho():
    sp = np.array([sum(p_ap(e, h) for e in OBS) for h in H], dtype=float)
    sc = np.array([sum(r_vrai(h) * p_ap(e, h) for e in OBS) for h in H])
    r = sc / sp
    return dict(zip(H, r / (sc.sum() / sp.sum()), strict=True))


def _cibles(mu, delta, d_int, e5):
    """y_{s,h} à la main : moyenne des arêtes de la série de Σ_sources échelle × n."""
    rho = _rho()
    y = {}
    for s, edges in SERIES.items():
        for h in ev.C_HEURES:
            tot = 0.0
            for e in edges:
                for src, route in ROUTES.items():
                    for edge, dh in route:
                        if edge != e or (h - dh) not in H:
                            continue
                        he = h - dh
                        if src == "interne":
                            sc = mu * rho[he] * d_int if e5 else 1.0
                            tot += sc * n_int(he)
                        elif int(src) in OBS:
                            tot += r_vrai(he) * p_ap(int(src), he)
                        else:
                            tot += mu * rho[he] * delta[int(src)] * p_ap(int(src), he)
            y[(s, h)] = tot / len(edges)
    return y


def _incidence():
    rows = []
    for seed in (1, 2):
        for src, route in ROUTES.items():
            for h in H:
                n = n_int(h) if src == "interne" else p_ap(int(src), h)
                for edge, dh in route:
                    rows.append((seed, src, "car", h, edge, h + dh, n))
        rows.append((seed, "20", "car", 5, 50, 6, 999))  # h_entree hors fenêtre : ignorée
    return pl.DataFrame(
        rows,
        schema={
            "seed": pl.UInt64,
            "source": pl.String,
            "classe": pl.String,
            "h_entree": pl.Int32,
            "edge_id": pl.Int32,
            "h_passage": pl.Int32,
            "n": pl.UInt64,
        },
        orient="row",
    )


def _bilans():
    out = []
    for _ in (1, 2):
        rows = [(e, h, p_ap(e, h), 0) for e in OBS + APR for h in range(6, 21)]
        out.append(
            pl.DataFrame(rows, schema=["edge_id", "hour", "reserve", "origine"], orient="row")
        )
    return out


def _counts(y, k_cell=None, y_cell=None):
    """q = y chaque jour de calage ; k = 5 % sauf `k_cell` {(s, h): liste de k par jour}."""
    k_cell = k_cell or {}
    y_cell = y_cell or {}
    rows = []

    def add(iu, jour, h, q, k):
        rows.append(
            {
                "iu_ac": iu,
                "t_start_local": dt.datetime.combine(jour, dt.time(h)),
                "q": float(q),
                "k": float(k),
                "usable": True,
            }
        )

    for d, jour in enumerate(JOURS):
        for h in range(24):
            for s in SERIES:
                q = y_cell.get((s, h), y.get((s, h), 100.0))
                ks = k_cell.get((s, h))
                add(s, jour, h, q, ks[d] if ks else 5.0)
            for iu in (6, 8, 9, 99):  # hors admission ou hors secteur noté
                add(iu, jour, h, 500.0, 40.0)
    for h in range(24):
        add(1, HORS, h, 5000.0, 60.0)
    c = pl.DataFrame(rows).with_columns(
        pl.col("iu_ac").cast(pl.Int32), pl.col("q").cast(pl.Float64), pl.col("k").cast(pl.Float32)
    )  # q en Float64 : flux retrouvés à la précision du solveur
    bad = c.filter(pl.col("iu_ac") == 1).head(5).with_columns(usable=pl.lit(False), q=pl.lit(9e3))
    return pl.concat([c, bad])


def _monde(tmp_path, monkeypatch, mu=1.4, delta=None, d_int=1.0, e5=True, phi=None, **kc):
    f = tmp_path / "splits.json"
    f.write_text(
        json.dumps(
            {
                "jours": {
                    "calage": [d.isoformat() for d in JOURS],
                    "validation": [HORS.isoformat()],
                },
                "stations": {
                    "plis": {"a": [1, 2, 3, 4, 5, 6], "t": [9], "b": [8]},
                    "plis_tenus_a_l_ecart": ["t"],
                    "plis_bordure": ["b"],
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(sg, "SPLITS", f)
    paires = tmp_path / "paires.parquet"
    pl.DataFrame({"a": [9], "b": [9]}).write_parquet(paires)
    days, lots = ov.charger_admission(paires)
    delta = {e: 1.0 for e in APR} | (delta or {})
    y = _cibles(mu, delta, d_int, e5)
    se = pl.DataFrame(
        {
            "kind": ["permanent"] * 8,
            "iu_ac": [1, 2, 2, 3, 4, 5, 9, 8],
            "edge_id": pl.Series([50, 51, 52, 53, 54, 55, 50, 10], dtype=pl.Int32),
            "usable": [True] * 8,
            "k3_role": [None] * 8,
        }
    )
    ent = OBS + APR
    simule = pl.DataFrame(
        {
            "edge_id": pl.Series([*ent, 50, 51, 52, 53, 54, 55, 60], dtype=pl.Int32),
            "role": ["entree"] * len(ent) + ["interieur"] * 7,
        }
    )
    phi = {e: 1.0 for e in ent} | (phi or {})
    aretes = pl.DataFrame(
        {"edge_id": ent, "phi": [phi[e] for e in ent], "voies_gen": [2] * len(ent)}
    )
    classes = {
        "ubar": UBAR,
        "km": {"fusion": {"G1": "G1", "G2": "G2+G3", "G3": "G2+G3"}},
        "groupes": {
            "G1": {"c_hat": 900.0, "capacite_de_classe": "identifiee"},
            "G2+G3": {"c_hat": None, "capacite_de_classe": "capacité de classe non identifiée"},
        },
    }
    net = pl.DataFrame(
        {
            "edge_id": pl.Series(ent, dtype=pl.Int32),
            "highway": ["primary", "primary", "primary", "secondary", "residential", "primary",
                        "tertiary"],
            "oneway": [True, True, True, False, True, True, True],
            "bdtopo_cleabs": ["A", "A", "A;B", "C", None, "A", "A"],
            "bdtopo_statut": ["ok", "ok", "ok", "ok", "aucun", "ok", "ok"],
        }
    )  # fmt: skip
    return {
        "days": days,
        "lots": lots,
        "se": se,
        "score": {50, 51, 52, 53, 54, 55},
        "inc": _incidence(),
        "pap": ev.apriori(_bilans()),
        "bord_obs": pl.DataFrame(
            [(e, h, r_vrai(h) * p_ap(e, h)) for e in OBS for h in range(24) if h in H]
            + [(e, h, 1.0) for e in OBS for h in range(24) if h not in H],
            schema=["edge_id", "hour", "q_obs_vph"],
            orient="row",
        ),
        "simule": simule,
        "aretes": aretes,
        "classes": classes,
        "net": net,
        "bd": {"A": 12.0, "B": 7.0, "C": 6.0},
        "y": y,
        "counts": _counts(y, **kc),
        "mu": mu,
        "delta": delta,
        "e5": e5,
    }


def _run(m, counts=None, **kw):
    kw = {"e5": m["e5"]} | kw
    return ev.run(
        (m["counts"] if counts is None else counts).lazy(),
        m["days"],
        m["lots"],
        m["se"],
        m["score"],
        m["inc"],
        m["pap"],
        m["bord_obs"],
        m["simule"],
        m["aretes"],
        m["classes"],
        m["net"],
        m["bd"],
        S0,
        **kw,
    )


def _empreintes(out):
    st = {k: v for k, v in out["stats"].items() if k != "splits_sha256"}
    return {k: ev.empreinte(out[k]) for k in ("bordure", "origines", "entrees")} | {
        "stats": ev.empreinte(st)
    }


def _phi_pour(m, e, facteur):
    """φ qui donne b_e = facteur (Q_e = facteur × max_h μ ρ_h P_{e,h}), μ̂ = μ vrai."""
    rho = _rho()
    q = facteur * max(m["mu"] * rho[h] * p_ap(e, h) for h in H)
    return q * UBAR / (S0 * 2)


# ------------------------------------------------------------------ tests


def test_flux_connus_retrouves_sans_bruit(tmp_path, monkeypatch):
    m = _monde(tmp_path, monkeypatch)
    out = _run(m)
    res, st = out["res"], out["stats"]
    assert st["n_series"] == 5 and st["n_cellules"] == 65
    assert st["mu"] == pytest.approx(1.4, abs=1e-9)
    assert not st["c1"]["alerte_mu"]
    rho = _rho()
    assert [st["rho_h"][h] for h in H] == pytest.approx([rho[h] for h in H], abs=1e-12)
    for e in APR[:4]:
        assert res["delta"][e] == pytest.approx(1.0, abs=1e-7)
        x = res["x"][e]
        assert x == pytest.approx([1.4 * rho[h] * p_ap(e, h) for h in H], rel=1e-7)
    assert res["delta_I"] == pytest.approx(1.0, abs=1e-7)
    assert np.max(np.abs(res["residus"])) < 1e-7
    assert st["incidence"]["graines"] == 2 and st["incidence"]["lignes_hors_fenetre_h_entree"] == 2
    o = out["origines"]
    assert o["hour"].to_list() == list(H)
    assert o["facteur"].to_list() == pytest.approx([1.4 * rho[h] for h in H], rel=1e-7)
    b = out["bordure"]
    assert b.columns == ["edge_id", "hour", "q_obs_vph", "source"]
    assert b.height == 7 * len(H)
    assert set(b.filter(pl.col("edge_id").is_in(OBS))["source"]) == {"observe"}
    assert set(b.filter(pl.col("edge_id").is_in(APR))["source"]) == {"estime_C"}
    # flux observés : M recopié (le moteur applique min(M, Q))
    m10 = b.filter(pl.col("edge_id") == 10).sort("hour")["q_obs_vph"].to_list()
    assert m10 == pytest.approx([r_vrai(h) * p_ap(10, h) for h in H])
    assert st["p_geh5_pointe_echantillon"] == 1.0
    assert st["regression_x_sur_P"]["pente"] is not None


def test_borne_b_e_active(tmp_path, monkeypatch):
    m0 = _monde(tmp_path, monkeypatch)
    m = _monde(tmp_path, monkeypatch, phi={20: _phi_pour(m0, 20, 0.9)})
    out = _run(m)
    res = out["res"]
    assert res["b_e"][20] == pytest.approx(0.9, rel=1e-9)
    assert res["delta"][20] == pytest.approx(0.9, rel=1e-9)
    assert ev.statut(res, 20) == "à une borne"
    assert res["x"][20].max() == pytest.approx(out["Q"][20], rel=1e-9)
    assert res["c1"]["part_cellules_plafond_mord"] > 0
    assert res["n_identifiees"] == 4 and res["n_identifiees_a_une_borne"] >= 1


def test_entree_limitee_par_la_capacite(tmp_path, monkeypatch):
    m0 = _monde(tmp_path, monkeypatch)
    m = _monde(tmp_path, monkeypatch, phi={21: _phi_pour(m0, 21, 0.5)})
    out = _run(m)
    res = out["res"]
    assert res["b_e"][21] == pytest.approx(0.5, rel=1e-9)
    assert 21 in res["limitee"] and res["delta"][21] == pytest.approx(0.5, rel=1e-12)
    assert ev.statut(res, 21) == "limitée par la capacité"
    assert res["x"][21].max() == pytest.approx(out["Q"][21], rel=1e-12)
    assert out["stats"]["limitees_par_la_capacite"] == [21]
    t = out["entrees"].filter(pl.col("edge_id") == 21)
    assert t["limitee"].to_list() == [True]


def test_cellule_contrainte_residu_unilateral(tmp_path, monkeypatch):
    cell = (3, 18)
    base = _monde(tmp_path, monkeypatch)
    y_bas = {cell: base["y"][cell] * 0.5}  # observé sous la prévision (débit plafonné)
    # k ≥ 15 % sur 6 jours sur 10 : contrainte ; la sur-prévision n'est pas pénalisée
    kc = {cell: [20.0] * 6 + [5.0] * 4}
    m = _monde(tmp_path, monkeypatch, k_cell=kc, y_cell=y_bas)
    out = _run(m)
    assert out["stats"]["n_cellules_contraintes"] == 1
    assert out["stats"]["mu"] == pytest.approx(1.4, abs=1e-9)
    # 4 jours sur 10 : non contrainte, le niveau bouge
    m2 = _monde(tmp_path, monkeypatch, k_cell={cell: [20.0] * 4 + [5.0] * 6}, y_cell=y_bas)
    out2 = _run(m2)
    assert out2["stats"]["n_cellules_contraintes"] == 0
    assert out2["stats"]["mu"] < 1.4 - 1e-4
    # contrainte, observé AU-DESSUS de la prévision : résidu gardé, le niveau bouge
    m3 = _monde(tmp_path, monkeypatch, k_cell=kc, y_cell={cell: base["y"][cell] * 1.5})
    assert _run(m3)["stats"]["mu"] > 1.4 + 1e-4
    # part des jours : calculée sur les jours où k est publié
    c = ev.cibles(m["counts"].lazy(), {3}, m["days"]).filter(pl.col("hour") == 18)
    assert c["part_k15"].to_list() == [pytest.approx(0.6)] and c["contraint"].to_list() == [True]


def test_entree_non_identifiee(tmp_path, monkeypatch):
    m = _monde(tmp_path, monkeypatch, delta={24: 1.25})  # 24 ne passe par aucune arête notée
    out = _run(m)
    res = out["res"]
    assert res["non_id"] == {24}
    assert res["delta"][24] == 1.0 and ev.statut(res, 24) == "non identifiée"
    assert res["vis"][24] == 0.0
    assert out["stats"]["non_identifiees"] == [24]


def test_flux_prevu_egal_flux_injecte(tmp_path, monkeypatch):
    m0 = _monde(tmp_path, monkeypatch)
    m = _monde(tmp_path, monkeypatch, phi={20: _phi_pour(m0, 20, 0.9), 21: _phi_pour(m0, 21, 0.5)})
    out = _run(m)
    b, Q = out["bordure"], out["Q"]
    est = b.filter(pl.col("source") == "estime_C")
    for e, _h, q, _ in est.iter_rows():
        assert q <= Q[e] * (1 + 1e-12)
    # capacité du moteur (s₀ × lanes × capacity_factor du fichier de P2, D coupé) = Q_e
    sur = ov.surcharges(
        m["aretes"].with_columns(pl.col("edge_id").cast(pl.Int64)), UBAR, d_coupe=True
    )
    for e, lanes, cf in sur.iter_rows():
        assert S0 * lanes * cf == pytest.approx(Q[e], rel=1e-12)
    # règle d'injection du moteur : C = min(q, Q) = q, total = arrondi(x)
    inj = ev.injecte(est, Q, {})
    for (e, h), r in inj.items():
        x = est.filter((pl.col("edge_id") == e) & (pl.col("hour") == h))["q_obs_vph"][0]
        # x ≤ Q_e par construction (à 1 ulp près sur les entrées limitées : b_e = Q / (μ ρ P))
        assert r["C"] == pytest.approx(x, rel=1e-12) and r["total"] == math.floor(x + 0.5)
    # départs à l'origine à une entrée : N = arrondi(C) − origine, total inchangé
    e, h, x, _ = est.row(0)
    r = ev.injecte(est.head(1), Q, {(e, h): 7})[(e, h)]
    assert r["N"] == math.floor(x + 0.5) - 7 and r["total"] == math.floor(x + 0.5)
    # origines internes : facteur = μ̂ ρ_h δ̂_I
    res = out["res"]
    fac = out["origines"]["facteur"].to_numpy()
    assert fac == pytest.approx(res["c1"]["mu"] * res["rho"] * res["delta_I"], rel=1e-12)


def test_cas_e5_coupe(tmp_path, monkeypatch):
    m = _monde(tmp_path, monkeypatch, mu=1.2, e5=False)
    out = _run(m)
    st, res = out["stats"], out["res"]
    assert st["mu"] == pytest.approx(1.2, abs=1e-9)
    assert st["delta_I"] is None and st["e5"].startswith("coupé")
    assert out["origines"]["facteur"].to_list() == [1.0] * len(H)
    assert np.max(np.abs(res["residus"])) < 1e-7
    # la source interne n'est pas mise à l'échelle : avec E5 actif le même monde ne s'ajuste pas
    out_e5 = _run(m, e5=True)
    assert np.max(np.abs(out_e5["res"]["residus"])) > 1e-4


def _res_gf(x, p, obs_c=None, facteur=None):
    """Résultat minimal pour `garde_fou` : entrées a priori 1.. ; interne au facteur donné."""
    apr = sorted(x)
    return {
        "apr": apr,
        "obs": [],
        "C": obs_c or {},
        "x": {e: np.asarray(x[e], dtype=float) for e in apr},
        "facteur": np.ones(len(H)) if facteur is None else np.asarray(facteur, dtype=float),
    }


def test_garde_fou_verdicts_sur_cas_construits():
    nh = len(H)
    P = {e: np.full(nh, 100.0) for e in range(1, 8)}
    P[7] = np.array([100.0] * (nh - 2) + [20.0, 100.0])  # 18 h : P < 25
    x = {
        1: np.full(nh, 250.0),  # haut, largeur et classe tenues : vraisemblable
        2: np.full(nh, 250.0),  # haut, largeur trop étroite : invraisemblable
        3: np.full(nh, 250.0),  # haut, largeur non évaluable, classe tenue : non évaluable
        4: np.full(nh, 40.0),  # bas, a priori au-delà de la classe : baisse expliquée
        5: np.full(nh, 40.0),  # bas, a priori dans la rue : baisse non expliquée
        6: np.full(nh, 40.0),  # bas, ni largeur ni classe : non évaluable
        7: np.full(nh, 100.0),
    }
    x[7][3] = 300.0  # 9 h, P = 100 : R_{e,h} = 3 > 2, signalée haute malgré R_e ≈ 1,14
    x[7][nh - 2] = 100.0  # 18 h, P = 20 < 25 : R = 5 ignoré
    info = {
        1: {"highway": "primary", "voies_gen": 1, "largeur_par_sens_m": 6.0},
        2: {"highway": "primary", "voies_gen": 1, "largeur_par_sens_m": 2.0},
        3: {"highway": "primary", "voies_gen": 1, "largeur_par_sens_m": None},
        4: {"highway": "primary", "voies_gen": 1, "largeur_par_sens_m": 6.0},
        5: {"highway": "primary", "voies_gen": 1, "largeur_par_sens_m": 6.0},
        6: {"highway": "service", "voies_gen": 1, "largeur_par_sens_m": None},
        7: {"highway": "primary", "voies_gen": 1, "largeur_par_sens_m": 6.0},
    }
    c_hat = {1: 800.0, 2: 800.0, 3: 800.0, 4: 90.0, 5: 800.0, 6: None, 7: 800.0}
    # interne signalée haute : non évaluable
    gf = ev.garde_fou(
        _res_gf(x, P, facteur=np.full(nh, 2.5)), P, np.full(nh, 50.0), info, c_hat, S0, UBAR
    )
    r = {row["entree"]: row for row in gf["lignes"]}
    assert r["1"]["signal_haut"] and r["1"]["verdict_haut"] == "vraisemblable"
    assert r["1"]["n_larg"] == 2 and r["1"]["T_largeur"] and r["1"]["T_classe"]
    # 2,0 m : n_larg = max(1, ⌊2 / 2,5⌋) = 1 ; 250 ≤ 1 800 / ū tient ; classe 250 ≤ 800 tient
    assert r["2"]["n_larg"] == 1
    # rendre la largeur insuffisante : x au-delà de s₀ × 1 / ū
    x2 = dict(x) | {2: np.full(nh, 1900.0)}
    gf2 = ev.garde_fou(_res_gf(x2, P), P, np.full(nh, 50.0), info, {**c_hat, 2: 5000.0}, S0, UBAR)
    r2 = {row["entree"]: row for row in gf2["lignes"]}
    assert r2["2"]["T_largeur"] is False and r2["2"]["verdict_haut"] == "invraisemblable"
    assert r["3"]["T_largeur"] is None and r["3"]["verdict_haut"] == "non évaluable"
    assert r["4"]["signal_bas"] and r["4"]["verdict_bas"] == "baisse expliquée par la rue"
    assert r["5"]["T_apriori"] is False and r["5"]["verdict_bas"] == "baisse non expliquée"
    assert r["6"]["T_apriori"] is None and r["6"]["verdict_bas"] == "non évaluable"
    assert r["7"]["signal_haut"] and r["7"]["heures_hautes"] == [9]
    assert not r["7"]["signal_bas"]
    assert r["interne"]["signal_haut"] and r["interne"]["verdict_haut"] == "non évaluable"
    assert "2" in gf2["proposees_en_reserve"] and "5" in gf["proposees_en_reserve"]
    assert gf["n_signalees"] == 8
    assert gf["effet_sur_le_calcul"].startswith("aucun")
    # entrée à R = 1 partout : non signalée, aucun verdict
    gf3 = ev.garde_fou(_res_gf({1: np.full(nh, 100.0)}, P), P, np.full(nh, 50.0), info, c_hat, S0,
                       UBAR)  # fmt: skip
    r3 = gf3["lignes"][0]
    assert not r3["signal_haut"] and not r3["signal_bas"] and r3["verdict_haut"] is None


def test_largeur_par_sens():
    bd = {"A": 12.0, "B": 7.0, "Z": 0.0, "N": None}
    assert ev.largeur_par_sens("A;B", "ok", True, bd) == 7.0  # plus petite largeur
    assert ev.largeur_par_sens("A", "ok", False, bd) == 6.0  # double sens : / 2
    assert ev.largeur_par_sens("A", "ambigu", True, bd) is None  # appariement autre que ok
    assert ev.largeur_par_sens("Z", "ok", True, bd) is None  # largeur nulle
    assert ev.largeur_par_sens("N;X", "ok", True, bd) is None  # largeur absente
    assert ev.largeur_par_sens(None, "ok", True, bd) is None


def test_garde_fou_dans_la_chaine(tmp_path, monkeypatch):
    m = _monde(tmp_path, monkeypatch, mu=2.6)  # μ̂ > 2,5 : alerte ; R_e > 2 pour toutes
    out = _run(m)
    st = out["stats"]
    assert st["c1"]["alerte_mu"]
    gf = {r["entree"]: r for r in st["garde_fou"]["lignes"]}
    assert all(gf[str(e)]["signal_haut"] for e in APR[:4]) and gf["interne"]["signal_haut"]
    assert gf["20"]["largeur_par_sens_m"] == 7.0  # « A;B », sens unique : min(12, 7)
    assert gf["21"]["largeur_par_sens_m"] == 3.0  # « C », double sens : 6 / 2
    assert gf["22"]["largeur_par_sens_m"] is None  # appariement « aucun »
    assert gf["20"]["n_larg"] == 2 and gf["21"]["n_larg"] == 1
    assert gf["20"]["verdict_haut"] == "vraisemblable"  # primary, ĉ = 900 identifié
    assert gf["21"]["T_classe"] is None and gf["21"]["verdict_haut"] == "non évaluable"
    assert gf["22"]["verdict_haut"] == "non évaluable"
    assert 0 < st["garde_fou"]["part_flux_entrant_signale"] < 1
    # aucun effet sur le calcul : mêmes flux qu'un calcul sans garde-fou
    assert out["res"]["x"][20] == pytest.approx(
        2.6 * out["res"]["rho"] * out["res"]["delta"][20] * np.array([p_ap(20, h) for h in H])
    )


def test_validation_croisee(tmp_path, monkeypatch):
    m = _monde(tmp_path, monkeypatch)
    vc = _run(m)["stats"]["validation_croisee"]
    assert [r["iu_ac"] for r in vc] == [1, 2, 3, 4, 5]
    for r in vc:  # sans bruit : la prévision hors échantillon égale la prévision dans l'échantillon
        assert r["p_geh5_pointe_validation_croisee"] == r["p_geh5_pointe_echantillon"] == 1.0
        assert r["mu_sans_la_serie"] == pytest.approx(1.4, abs=1e-8)
        assert r["n_pointe"] == 5
    # une série faussée (× 3) : dans l'échantillon elle tire le niveau ; hors échantillon non
    y3 = {(5, h): m["y"][(5, h)] * 3 for h in ev.C_HEURES}
    m2 = _monde(tmp_path, monkeypatch, y_cell=y3)
    vc2 = {r["iu_ac"]: r for r in _run(m2)["stats"]["validation_croisee"]}
    assert vc2[5]["mu_sans_la_serie"] == pytest.approx(1.4, abs=1e-8)
    assert vc2[1]["mu_sans_la_serie"] != pytest.approx(1.4, abs=1e-4)


def test_marges_seules(tmp_path, monkeypatch):
    """§ 5.7 : y fabriqué par x = m P (interne à l'a priori, ni μ ni ρ) ; m retrouvé."""
    m = _monde(tmp_path, monkeypatch)
    mv = {20: 0.8, 21: 1.2, 22: 1.0, 23: 0.9}
    y = {}
    for s, edges in SERIES.items():
        for h in ev.C_HEURES:
            tot = 0.0
            for e in edges:
                for src, route in ROUTES.items():
                    for edge, dh in route:
                        if edge != e or (h - dh) not in H:
                            continue
                        he = h - dh
                        if src == "interne":
                            tot += n_int(he)
                        elif int(src) in OBS:
                            tot += r_vrai(he) * p_ap(int(src), he)
                        else:
                            tot += mv.get(int(src), 1.0) * p_ap(int(src), he)
            y[(s, h)] = tot / len(edges)
    out = _run(m, counts=_counts(y))
    ms = out["stats"]["marges_seules"]
    for e, v in mv.items():
        assert ms["m"][e] == pytest.approx(v, abs=1e-7)
    assert ms["non_identifiees"] == [24] and ms["m"][24] == 1.0
    assert ms["somme_residus2"] < 1e-12 and ms["p_geh5_pointe_echantillon"] == 1.0


def test_deterministe(tmp_path, monkeypatch):
    m = _monde(tmp_path, monkeypatch)
    out = _run(m)
    assert _empreintes(out) == _empreintes(_run(m))
    json.dumps(out["stats"], ensure_ascii=False)  # sérialisable sans conversion


def test_etancheite_du_split(tmp_path, monkeypatch):
    m = _monde(tmp_path, monkeypatch)
    ref = _empreintes(_run(m))
    adm = pl.col("iu_ac").is_in(list(SERIES)) & pl.col("t_start_local").dt.date().is_in(JOURS)
    x3 = m["counts"].with_columns(
        q=pl.when(adm).then(pl.col("q")).otherwise(pl.col("q") * 3),
        k=pl.when(adm).then(pl.col("k")).otherwise(pl.col("k") * 3),
    )
    assert _empreintes(_run(m, counts=x3)) == ref
    x15 = m["counts"].with_columns(
        q=pl.when(adm).then(pl.col("q") * 1.5).otherwise(pl.col("q")),
        k=pl.when(adm).then(pl.col("k") * 1.5).otherwise(pl.col("k")),
    )
    assert _empreintes(_run(m, counts=x15)) != ref


def test_tenue_jamais_cible(tmp_path, monkeypatch):
    """La tenue 9 a un arc noté (50) et la bordure 8 un arc d'entrée : aucune n'est une série ;
    seules les stations du lot « calage » de `splits_guard` sont lues."""
    m = _monde(tmp_path, monkeypatch)
    assert 9 not in m["lots"] and m["lots"][8] == "bordure"
    ser = ev.series_n27(m["se"], m["lots"], m["score"])
    assert sorted(set(ser["iu_ac"].to_list())) == [1, 2, 3, 4, 5]
    ser = ev.series_n27(m["se"], m["lots"] | {9: "bordure"}, m["score"])
    assert 9 not in set(ser["iu_ac"].to_list())


def test_refus_entrees_incoherentes(tmp_path, monkeypatch):
    m = _monde(tmp_path, monkeypatch)
    bo = m["bord_obs"].filter(~((pl.col("edge_id") == 10) & (pl.col("hour") == 12)))
    with pytest.raises(ValueError, match="heures manquantes"):
        _run(m | {"bord_obs": bo}, avec_vc=False)
    bo = pl.concat(
        [m["bord_obs"], pl.DataFrame({"edge_id": [50], "hour": [8], "q_obs_vph": [1.0]})]
    )
    with pytest.raises(ValueError, match="hors des entrées"):
        _run(m | {"bord_obs": bo}, avec_vc=False)
    inc = pl.concat(
        [
            m["inc"],
            m["inc"].filter(pl.col("h_entree") == 8).head(1).with_columns(source=pl.lit("777")),
        ]
    )
    with pytest.raises(ValueError, match="pas des entrées"):
        _run(m | {"inc": inc}, avec_vc=False)
