"""Protocole v3, P4 (S10_protocole_go_v3_v3 § 5.1 à 5.5, § 5.7, § 9.4) : pipeline.entrees_v3 sur
données SYNTHÉTIQUES.

Aucun fichier réel : réseau, capteurs, comptages, incidence, bilans a priori, sorties de P2 et
split sont fabriqués ici (split dans tmp_path, garde-fou `splits_guard` actif). Les cibles sont
calculées à la main, par boucles sur les itinéraires, indépendamment du tenseur du module.

Monde : entrées observées O = {10, 11}, a priori A = {20, 21, 22, 23, 24} (24 ne passe que par
l'arête 60, non notée : non identifiée), source interne. Séries notées (calage) : 1 (arête 50),
2 (51 et 52, moyenne), 3 (53), 4 (54), 5 (55). Station 6 : calage, hors secteur noté ; 8 :
bordure ; 9 : tenue (arc 50) ; 99 : inconnue ; jour HORS : validation.

Ajout du 2 janv. 2027 (ENT-B1, `S10_ajout_entrees_v2.md` pt 3) : tests `test_ajout_1` à
`test_ajout_8`, sur le même monde avec des départs à l'origine (`ORIG`) ; `origine` = 0 partout
par défaut (monde de 144a78c, comparé au code signé par `test_ajout_8`, copie dans `tests/ref/`).
"""

import datetime as dt
import hashlib
import importlib.machinery
import importlib.util
import json
import math
from collections import defaultdict
from pathlib import Path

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


# Départs à l'origine sur les arêtes d'entrée (ajout du 2 janv. 2027) : O_{e,h} = c_e + (h mod 3)
# si c_e > 0 ; ces tronçons sont dans la source « interne » de l'incidence et suivent l'itinéraire
# de leur entrée. Observée 10 et a priori 20, 22 portent des départs ; 21 est l'entrée témoin (O = 0).
ORIG = {10: 12, 20: 30, 22: 16}


def o_ap(e, h, orig=None):
    c = (orig or {}).get(e, 0)
    return c + (h % 3) if c else 0


def r_ap(e, h, r0=None):
    """Réserve a priori ; nulle aux cellules (e, h) de `r0`."""
    return 0 if (e, h) in (r0 or set()) else p_ap(e, h)


def _rho(orig=None, r0=None):
    pp = {(e, h): r_ap(e, h, r0) + o_ap(e, h, orig) for e in OBS for h in H}
    sp = np.array([sum(pp[(e, h)] for e in OBS) for h in H], dtype=float)
    sc = np.array([sum(r_vrai(h) * pp[(e, h)] for e in OBS) for h in H])
    r = sc / sp
    return dict(zip(H, r / (sc.sum() / sp.sum()), strict=True))


def _cibles(mu, delta, d_int, e5, orig=None, r0=None):
    """y_{s,h} à la main : moyenne des arêtes de la série de Σ_sources échelle × n. Entrée
    observée : réserve C − F O ; a priori : μ ρ δ R ; départs à l'origine et source interne : F,
    F = μ ρ δ_I (E5 actif) ou 1 (E5 coupé)."""
    rho = _rho(orig, r0)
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
                        F = mu * rho[he] * d_int if e5 else 1.0
                        if src == "interne":
                            tot += F * n_int(he)
                            continue
                        k = int(src)
                        o = o_ap(k, he, orig)
                        tot += F * o  # départs à l'origine de l'entrée (source interne)
                        if k in OBS:
                            c = r_vrai(he) * (r_ap(k, he, r0) + o)
                            tot += c - F * o if r_ap(k, he, r0) > 0 else 0.0
                        else:
                            tot += mu * rho[he] * delta[k] * r_ap(k, he, r0)
            y[(s, h)] = tot / len(edges)
    return y


def _incidence(orig=None, r0=None):
    rows = []
    for seed in (1, 2):
        for src, route in ROUTES.items():
            for h in H:
                n = n_int(h) if src == "interne" else r_ap(int(src), h, r0)
                for edge, dh in route:
                    if n > 0:
                        rows.append((seed, src, "car", h, edge, h + dh, n))
                    if src != "interne" and o_ap(int(src), h, orig) > 0:
                        rows.append((seed, "interne", "car", h, edge, h + dh,
                                     o_ap(int(src), h, orig)))  # fmt: skip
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


def _bilans(orig=None, r0=None):
    out = []
    for _ in (1, 2):
        rows = [(e, h, r_ap(e, h, r0), o_ap(e, h, orig)) for e in OBS + APR for h in range(6, 21)]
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


def _monde(
    tmp_path, monkeypatch, mu=1.4, delta=None, d_int=1.0, e5=True, phi=None, orig=None, r0=None,
    m_obs=None, **kc,
):  # fmt: skip
    """Monde synthétique ; `orig` : départs à l'origine (défaut : aucun, monde de 144a78c) ;
    `r0` : cellules (e, h) à réserve nulle ; `m_obs` : flux observés M imposés {(e, h): M}."""
    m_obs = m_obs or {}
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
    y = _cibles(mu, delta, d_int, e5, orig, r0)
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
        "inc": _incidence(orig, r0),
        "pap": ev.apriori(_bilans(orig, r0)),
        "bilans": _bilans(orig, r0),
        "orig": orig or {},
        "r0": r0 or set(),
        "phi": phi,
        "d_int": d_int,
        "bord_obs": pl.DataFrame(
            [
                (e, h, m_obs.get((e, h), r_vrai(h) * (r_ap(e, h, r0) + o_ap(e, h, orig))))
                for e in OBS
                for h in range(24)
                if h in H
            ]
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


def _run(m, counts=None, mod=ev, **kw):
    kw = {"e5": m["e5"]} | kw
    return mod.run(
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


# ------------------------------------------------------------------ ajout du 2 janv. 2027 (ENT-B1)
# Tests 1 à 8 du pt 3 de `S10_ajout_entrees_v2.md`. Flux d'une entrée : x = μ ρ_h δ_e R + F_h O ;
# entrée observée : réserve = C − F_h O ; F_h = μ ρ_h δ_I (E5 actif) ou 1 (E5 coupé).

CELLS = [(s, h) for s in sorted(SERIES) for h in ev.C_HEURES]
# copie verbatim de pipeline/pipeline/entrees_v3.py à 144a78c ; extension .ref : hors ruff, octets
# inchangés (l'empreinte ci-dessous est celle du blob de 144a78c)
REF = Path(__file__).parent / "ref" / "entrees_v3_144a78c.py.ref"
REF_SHA256 = "ff2b64a542c1da2a2ad8fdf22b91a23cda3c9fb7cf8d39b774267007fb1aa857"  # git 144a78c
MENTION = (
    "Largeur BD TOPO : valeur indicative, de trottoir à trottoir en ville (IGN, documentation BD "
    "TOPO, tronçon de route, édition de déc. 2026). Mesurée ou estimée, elle majore la largeur "
    "offerte à la circulation générale ; stationnement, bandes cyclables et couloirs de bus non "
    "documentés. Pour une valeur mesurée, le test de largeur peut infirmer, il ne peut pas "
    "confirmer ; pour une valeur calculée d'après le nombre de voies, il ne peut ni l'un ni "
    "l'autre, et l'origine de la valeur est inconnue pour ce tronçon. Dans ce second cas, le test "
    "est circulaire. Hors sens unique, partage par moitié supposé."
)  # ajout pt 2, recopié du texte


def rnd(v):
    """Arrondi demi loin de zéro (`f64::round`), v ≥ 0."""
    return math.floor(v + 0.5)


def _f(m, e5, mu, rho, h, d_int=1.0):
    return (ev.C_DELTA[1] if d_int is None else d_int) * mu * rho[h] if e5 else 1.0


def _phi_b(m, e, b, e5):
    """φ qui donne b_e = b avec la règle de l'ajout (pire cas δ_I = 1,30), μ̂ = μ vrai :
    Q_e = max_h (b μ ρ_h R + F_h^max O)."""
    rho = _rho(m["orig"], m["r0"])
    mu = m["mu"]
    q = max(
        b * mu * rho[h] * r_ap(e, h, m["r0"]) + _f(m, e5, mu, rho, h, None) * o_ap(e, h, m["orig"])
        for h in H
    )
    return q * UBAR / (S0 * 2)


def _monde_o(tmp_path, monkeypatch, e5=True, mu=1.4, **kw):
    """Monde de l'ajout : départs à l'origine `ORIG` sur l'observée 10 et les a priori 20 et 22,
    21 témoin (O = 0) ; δ_20 = b_20 = 0,9 (borne haute atteinte) ≠ δ_I = 1. Les séries 1 et 4 (seules
    vues par 20) sont contraintes (k ≥ 15 % tous les jours) : à δ = 1, C1 y sur-prévoit sans
    pénalité, donc μ̂ = μ exactement, et δ_20 est retrouvé à sa borne, la seule valeur ≠ 1 qu'un
    estimateur régularisé vers 1 retrouve sans biais."""
    m0 = _monde(tmp_path, monkeypatch, orig=ORIG, mu=mu, e5=e5)
    kc = {(s, h): [20.0] * len(JOURS) for s in (1, 4) for h in ev.C_HEURES}
    phi = {20: _phi_b(m0, 20, 0.9, e5)} | kw.pop("phi", {})
    return _monde(
        tmp_path, monkeypatch, orig=ORIG, mu=mu, e5=e5, delta={20: 0.9}, phi=phi, k_cell=kc, **kw
    )


def _n_moy(inc):
    """Incidence à la main : (arête, h_passage) → [(source, h_entrée, n moyen des graines)]."""
    seeds = set(inc["seed"].to_list())
    d = defaultdict(float)
    for _seed, src, _cl, he, edge, hp, n in inc.iter_rows():
        if he in H:
            d[(edge, hp, src, he)] += n / len(seeds)
    idx = defaultdict(list)
    for (edge, hp, src, he), n in sorted(d.items()):
        idx[(edge, hp)].append((src, he, n))
    return idx


def _termes(idx, s, h):
    """Termes (source, h_entrée, n_s) de la cellule (s, h) : moyenne simple des arêtes notées."""
    return [(src, he, n / len(SERIES[s])) for edge in SERIES[s] for src, he, n in idx[(edge, h)]]


def _RO(m):
    rows = [{(r[0], r[1]): (r[2], r[3]) for r in b.iter_rows()} for b in m["bilans"]]
    n = len(rows)
    R = {k: sum(r[k][0] for r in rows) / n for k in rows[0] if k[1] in H}
    O = {k: sum(r[k][1] for r in rows) / n for k in rows[0] if k[1] in H}
    return R, O


def test_ajout_1_parametres_retrouves_avec_origine(tmp_path, monkeypatch):
    """Test 1 : origine > 0 sur une entrée non observée (20, 22) et une observée (10), témoin 21 à
    origine nulle, δ_20 ≠ δ_I ; μ, δ_e, δ_I retrouvés sans bruit (E5 actif), μ, δ_e (E5 coupé)."""
    for e5, mu in ((True, 1.4), (False, 1.2)):
        m = _monde_o(tmp_path, monkeypatch, e5=e5, mu=mu)
        out = _run(m)
        res = out["res"]
        assert all(o_ap(21, h, m["orig"]) == 0 for h in H) and o_ap(10, 8, m["orig"]) > 0
        assert res["c1"]["mu"] == pytest.approx(mu, abs=1e-9)
        assert res["b_e"][20] == pytest.approx(0.9, rel=1e-9)
        assert res["delta"][20] == pytest.approx(0.9, rel=1e-9)
        assert ev.statut(res, 20) == "à une borne"
        for e in (21, 22, 23):
            assert res["delta"][e] == pytest.approx(1.0, abs=1e-7)
        if e5:
            assert res["delta_I"] == pytest.approx(1.0, abs=1e-7)
        assert np.max(np.abs(res["residus"])) < 1e-7
        rho = _rho(m["orig"], m["r0"])
        F = np.array([_f(m, e5, mu, rho, h) for h in H])
        for e in (20, 21, 22):
            R = np.array([r_ap(e, h) for h in H], dtype=float)
            O = np.array([o_ap(e, h, m["orig"]) for h in H], dtype=float)
            r = np.array([rho[h] for h in H])
            assert res["x"][e] == pytest.approx(mu * r * res["delta"][e] * R + F * O, rel=1e-8)
        C10 = np.array([r_vrai(h) * (r_ap(10, h) + o_ap(10, h, m["orig"])) for h in H])
        O10 = np.array([o_ap(10, h, m["orig"]) for h in H], dtype=float)
        assert res["reserve"][10] == pytest.approx(C10 - F * O10, rel=1e-8)
    # le code de 144a78c (x = μ ρ δ P, f sur C ÷ P) ne retrouve pas ce monde (E5 actif) : il voit B1
    m = _monde_o(tmp_path, monkeypatch)
    old = _run(m, mod=_ref(), avec_vc=False)["res"]
    assert abs(old["c1"]["mu"] - 1.4) > 1e-4 or np.max(np.abs(old["residus"])) > 1e-4


def test_ajout_2_cas_du_validator():
    """Test 2 : R = 100, O = 20, μ ρ = 1,2, δ_e = 1,1, δ_I = 0,9, C = 150 : réserves injectées
    132, 132 et 128,4 égales aux réserves prévues ; l'ancienne formule échoue de 4,8, 6,4 et 3,4."""
    R, O, mr, de, di, C = 100.0, 20.0, 1.2, 1.1, 0.9, 150.0
    prevue = mr * de * R  # la réserve prend le facteur de l'entrée
    for F, ecart_ancien in ((mr * di, 4.8), (1.0, 6.4)):  # E5 actif, E5 coupé
        x = ev.flux_entree(mr, de, R, O, F)
        injectee = x - F * O  # le moteur retire O′ = F O et tire le reste dans la réserve
        assert injectee == pytest.approx(132.0, abs=1e-12)
        assert injectee - prevue == pytest.approx(0.0, abs=1e-12)
        x_ancien = mr * de * (R + O)
        assert (x_ancien - F * O) - prevue == pytest.approx(ecart_ancien, abs=1e-12)
    assert ev.flux_entree(mr, de, R, O, mr * di) == pytest.approx(153.6, abs=1e-12)
    assert ev.flux_entree(mr, de, R, O, 1.0) == pytest.approx(152.0, abs=1e-12)
    # entrée observée : injectée C − O′ = prévue ; ancienne prévision C × R ÷ P = 125
    F = mr * di
    assert ev.reserve_observee(C, F, O) == pytest.approx(128.4, abs=1e-12)
    assert (C - F * O) - ev.reserve_observee(C, F, O) == pytest.approx(0.0, abs=1e-12)
    assert (C - F * O) - C * R / (R + O) == pytest.approx(3.4, abs=1e-12)
    assert ev.reserve_observee(C, 1.0, O) == pytest.approx(130.0, abs=1e-12)


def _test3(m, out, tmp_path, ancien=False):
    """Prévision refaite à la main sur la réserve injectée, à partir des deux fichiers écrits et
    des bilans a priori, sans `injecte` ; tolérance du DEC-log (écrite avant le premier passage)."""
    res = out["res"]
    pb, po = tmp_path / "bordure_magenta_v4.parquet", tmp_path / "origines_v3.parquet"
    out["bordure"].write_parquet(pb)
    out["origines"].write_parquet(po)
    bord = pl.read_parquet(pb)
    fac = dict(pl.read_parquet(po).iter_rows())
    phi = {e: 1.0 for e in OBS + APR} | (m["phi"] or {})
    Q = {e: S0 * 2 * phi[e] / UBAR for e in OBS + APR}
    R, O = _RO(m)
    k = {key: (1 if O[key] > 0 else 0) for key in O}  # une classe (car) parmi les départs
    assert not any(res[f"cellules_{c}"] for c in "abc")  # aucune cellule listée dans ce monde
    idx = _n_moy(m["inc"])
    rate = 0
    for b in m["bilans"]:  # par graine
        Ob = {(r[0], r[1]): r[3] for r in b.iter_rows()}
        N = {}
        for e, h, q, _src in bord.iter_rows():
            i = H.index(h)
            o_inj = rnd(fac[h] * Ob[(e, h)])
            N[(e, h)] = max(0, rnd(min(q, Q[e])) - o_inj)
            assert abs(N[(e, h)] - res["reserve"][e][i]) < k[(e, h)] + 1
            assert abs(o_inj - res["origine_x"][e][i]) < k[(e, h)] + 1
            if ancien and e in APR:  # formule de 144a78c : x = μ ρ δ P
                x_a = res["c1"]["mu"] * res["rho"][i] * res["delta"][e] * (R[(e, h)] + O[(e, h)])
                rate += abs(max(0, rnd(x_a) - o_inj) - res["reserve"][e][i]) >= k[(e, h)] + 1
        for c, (s, h) in enumerate(CELLS):
            yr = yo = tol = 0.0
            for src, he, n in _termes(idx, s, h):
                if src == ev.INTERNE:
                    yo += fac[he] * n
                else:
                    e = int(src)
                    yr += N[(e, he)] / R[(e, he)] * n
                    tol += (k[(e, he)] + 1) * n / R[(e, he)]
            assert abs(yr - res["yhat_reserve"][c]) < tol
            assert abs(yo - res["yhat_origine"][c]) < 1e-9 * max(1.0, yo)
    yh = res["yhat_reserve"] + res["yhat_origine"]
    assert yh == pytest.approx(res["yhat"], rel=1e-12, abs=1e-9)
    return rate


def test_ajout_3_prevision_refaite_sur_la_reserve_injectee(tmp_path, monkeypatch):
    """Test 3 : N = max(0, arrondi(min(q_obs_vph, Q_e)) − arrondi(facteur × O)) ; ŷ = N ÷ R ×
    incidence de la réserve + facteur × incidence interne, égal par part à |écart| < k + 1."""
    for e5, mu in ((True, 1.4), (False, 1.2)):
        m = _monde_o(tmp_path, monkeypatch, e5=e5, mu=mu)
        out = _run(m)
        rate = _test3(m, out, tmp_path, ancien=True)
        assert rate > 0  # la formule de 144a78c sort de la tolérance sur ce monde
        assert _empreintes(out) == _empreintes(_run(m))  # déterministe avec départs à l'origine


def test_ajout_4_terme_f_et_colonne_delta_I(tmp_path, monkeypatch):
    """Test 4 : f construit sur C − O′ (E5 actif et coupé) ; colonne de δ_I = μ (U_I − V)."""
    for e5, mu in ((True, 1.4), (False, 1.2)):
        m = _monde_o(tmp_path, monkeypatch, e5=e5, mu=mu)
        res = _run(m)["res"]
        R, O = _RO(m)
        F = {h: float(res["facteur"][i]) for i, h in enumerate(H)}
        rho = {h: float(res["rho"][i]) for i, h in enumerate(H)}
        C = {(e, h): float(res["C"][e][i]) for e in OBS for i, h in enumerate(H)}
        idx = _n_moy(m["inc"])
        for c, (s, h) in enumerate(CELLS):
            f = ui = v = 0.0
            for src, he, n in _termes(idx, s, h):
                if src == ev.INTERNE:
                    ui += rho[he] * n
                    f += 0.0 if e5 else n  # E5 coupé : source interne à l'a priori
                elif int(src) in OBS:
                    e = int(src)
                    f += (C[(e, he)] - F[he] * O[(e, he)]) / R[(e, he)] * n
                    v += rho[he] * O[(e, he)] / R[(e, he)] * n
            assert res["f"][c] == pytest.approx(f, rel=1e-10, abs=1e-9)
            if e5:
                mu_hat = res["c1"]["mu"]
                assert res["col_delta_I"][c] == pytest.approx(mu_hat * (ui - v), rel=1e-10)
                assert res["V"][c] == pytest.approx(v, rel=1e-10, abs=1e-12)
        if not e5:
            assert res["col_delta_I"] is None
        assert np.max(np.abs(res["V"])) > 0 if e5 else True


def test_ajout_5_b_e_origine_seule_cellules_a_b(tmp_path, monkeypatch):
    """Test 5 : b_e avec O > 0 ; x ≤ Q_e à δ_I = 1,30 ; « origine seule au-dessus de Q_e » ;
    cellules (a) (C < O′) et (b) (R = 0, C − O′ > 0) listées ; cellules (c)."""
    q22 = 5.0  # véh/h : en dessous des départs à l'origine de 22 (16 à 18 véh/h a priori)
    orig = ORIG | {11: 5}
    for e5 in (True, False):
        m0 = _monde(tmp_path, monkeypatch, orig=orig, r0={(11, 15)}, e5=e5)
        m = _monde(
            tmp_path, monkeypatch, orig=orig, r0={(11, 15)}, e5=e5,
            m_obs={(10, 12): 1.0, (11, 15): 100.0},
            phi={20: _phi_b(m0, 20, 0.9, e5), 22: q22 * UBAR / (S0 * 2)},
        )  # fmt: skip
        out = _run(m)
        res, st, Q = out["res"], out["stats"], out["Q"]
        mu, rho, fac = res["c1"]["mu"], res["rho"], res["facteur"]
        R, O = _RO(m)
        fmax = ev.C_DELTA[1] * mu * rho if e5 else np.ones(len(H))
        for e in APR:
            r = np.array([R[(e, h)] for h in H])
            o = np.array([O[(e, h)] for h in H])
            zero = bool(np.any(fmax * o >= Q[e]))
            q = [(Q[e] - fmax[i] * o[i]) / (mu * rho[i] * r[i]) for i in range(len(H)) if r[i] > 0]
            b = 0.0 if zero else max(0.0, min(1.3, min(q)))
            assert res["b_e"][e] == pytest.approx(b, rel=1e-12, abs=1e-15)
            if not zero:  # x ≤ Q_e pour tout δ_I admis (pire cas 1,30)
                assert np.all(mu * rho * res["b_e"][e] * r + fmax * o <= Q[e] * (1 + 1e-12))
            cel_c = {c["hour"] for c in res["cellules_c"] if c["edge_id"] == e}
            assert cel_c == {h for i, h in enumerate(H) if fac[i] * o[i] > Q[e]}
            ok = [i for i, h in enumerate(H) if h not in cel_c]
            assert np.all(res["x"][e][ok] <= Q[e] * (1 + 1e-12))
        assert res["b_e"][21] == pytest.approx(
            min(1.3, min(Q[21] / (mu * rho[i] * R[(21, h)]) for i, h in enumerate(H))), rel=1e-12
        )  # témoin à origine nulle : formule signée
        # origine seule au-dessus de Q_e : b_e = 0, réserve nulle, listée avec F^max O et F̂ O
        assert res["b_e"][22] == 0.0 and 22 in res["limitee"] and res["delta"][22] == 0.0
        assert ev.statut(res, 22) == "limitée par la capacité"
        o22 = np.array([O[(22, h)] for h in H])
        assert res["x"][22] == pytest.approx(fac * o22, rel=1e-12)
        (os22,) = [d for d in st["origine_seule_au_dessus_de_Q"] if d["edge_id"] == 22]
        assert os22["F_max_O"] == pytest.approx(list(fmax * o22), rel=1e-12)
        assert os22["F_estime_O"] == pytest.approx(list(fac * o22), rel=1e-12)
        t = out["entrees"].filter(pl.col("edge_id") == 22)
        assert t["origine_seule_au_dessus_de_Q"].to_list() == [True]
        c22 = [c for c in res["cellules_c"] if c["edge_id"] == 22]
        assert len(c22) == len(H)  # F̂ O > 5 à toute heure
        assert sum(c["ecart_vph"] for c in c22) == pytest.approx(float((fac * o22 - q22).sum()))
        # cellule (a) : observée 10 à 12 h, C = 1 < F̂ O ; cellule (b) : observée 11 à 15 h, R = 0
        i12, i15 = H.index(12), H.index(15)
        (a,) = [c for c in res["cellules_a"] if (c["edge_id"], c["hour"]) == (10, 12)]
        assert a["ecart_vph"] == pytest.approx(fac[i12] * O[(10, 12)] - 1.0, rel=1e-12)
        assert [(c["edge_id"], c["hour"]) for c in res["cellules_b"]] == [(11, 15)]
        assert res["cellules_b"][0]["ecart_vph"] == pytest.approx(100.0 - fac[i15] * 5.0)
        cel = st["cellules_a_b_c"]
        for kk in "abc":
            assert cel[kk]["n"] == len(res[f"cellules_{kk}"]) > 0
            s = sum(c["ecart_vph"] for c in res[f"cellules_{kk}"])
            assert cel[kk]["flux_ecart_vph"] == pytest.approx(s)
        # statut dépendant du pire cas : ici δ̂_I = 1,30 (F̂ = F^max) ou E5 coupé, liste vide
        if not e5 or res["delta_I"] == pytest.approx(ev.C_DELTA[1], abs=1e-9):
            assert st["statut_depend_du_pire_cas"] == []
        assert st["part_origine_6_19h"]["par_entree"]["21"] == 0.0
        assert st["part_origine_6_19h"]["total"] == pytest.approx(
            sum(O.values()) / (sum(O.values()) + sum(R.values()))
        )
    # statut dépendant du pire cas (publié, sans effet) : monde du test 1, δ̂_I = 1 < 1,30 ;
    # 20 est à sa borne haute au pire cas (b_e = 0,9), pas à F̂ (b_e plus haut, δ̂ inchangé)
    st = _run(_monde_o(tmp_path, monkeypatch), avec_vc=False)["stats"]
    dep = {d["edge_id"]: d for d in st["statut_depend_du_pire_cas"]}
    assert set(dep) == {20}
    assert dep[20]["borne_haute_atteinte"] == [True, False]
    assert dep[20]["limitee"] == [False, False] and dep[20]["b_e_nul"] == [False, False]
    assert dep[20]["b_e_a_F_estime"] > dep[20]["b_e"] == pytest.approx(0.9, rel=1e-9)
    assert st["b_e_a_F_estime"]["20"] == dep[20]["b_e_a_F_estime"]


def test_ajout_6_garde_fou_sur_le_nouveau_x(tmp_path, monkeypatch):
    """Test 6 : R_e, R_{e,h} sur le nouveau x ; entrée signalée par la seule part des départs à
    l'origine ; T_largeur et T_classe sur le nouveau x ; mention de largeur à chaque verdict."""
    nh = len(H)
    mr, d_i = 2.0, 1.3
    F = np.full(nh, mr * d_i)  # F = μ ρ δ_I = 2,6
    RO = {
        1: (50.0, 100.0, 0.8),
        2: (1000.0, 800.0, 1.0),
        3: (400.0, 100.0, 1.0),
        4: (100.0, 0, 0.5),
    }
    P = {e: np.full(nh, r + o) for e, (r, o, _) in RO.items()}
    x = {e: ev.flux_entree(mr, d, np.full(nh, r), np.full(nh, float(o)), F)
         for e, (r, o, d) in RO.items()}  # fmt: skip
    res = {
        "apr": [1, 2, 3, 4], "obs": [], "C": {}, "x": x, "facteur": F,
        "ratio_reserve": {e: np.full(nh, mr * d) for e, (_, _, d) in RO.items()},
    }  # fmt: skip
    info = {
        1: {"highway": "primary", "voies_gen": 1, "largeur_par_sens_m": 12.0},
        2: {"highway": "primary", "voies_gen": 2, "largeur_par_sens_m": 6.0},
        3: {"highway": "primary", "voies_gen": 1, "largeur_par_sens_m": 12.0},
        4: {"highway": "primary", "voies_gen": 1, "largeur_par_sens_m": 12.0},
    }
    c_hat = {1: 800.0, 2: 5000.0, 3: 900.0, 4: 800.0}
    gf = ev.garde_fou(res, P, np.full(nh, 50.0), info, c_hat, S0, UBAR)
    r = {row["entree"]: row for row in gf["lignes"]}
    # 1 : réserve seule à 1,6 (non signalée), total (80 + 260) ÷ 150 = 2,27 : signalée haute
    assert r["1"]["R_h_reserve_seule"] == pytest.approx([1.6] * nh)
    assert r["1"]["R_e"] == pytest.approx(340.0 / 150.0) and r["1"]["signal_haut"]
    assert r["1"]["R_h"] == pytest.approx([340.0 / 150.0] * nh)
    assert r["1"]["verdict_haut"] == "vraisemblable"
    # 2 : n_larg = 2, s₀ × 2 ÷ ū = 3 734,8 ; réserve seule 2 000 tiendrait, x = 4 080 échoue
    cap2 = S0 * 2 / UBAR
    assert 2000.0 <= cap2 < r["2"]["x_max"] == pytest.approx(4080.0)
    assert r["2"]["T_largeur"] is False and r["2"]["T_classe"] is True
    assert r["2"]["verdict_haut"] == "invraisemblable" and "2" in gf["proposees_en_reserve"]
    # 3 : ĉ = 900 ; réserve seule 800 tiendrait, x = 1 060 échoue
    assert r["3"]["x_max"] == pytest.approx(1060.0) and r["3"]["T_classe"] is False
    assert r["3"]["T_largeur"] is True and r["3"]["verdict_haut"] == "invraisemblable"
    assert not r["4"]["signal_haut"] and not r["4"]["signal_bas"]
    # mention obligatoire (texte exact) à côté de chaque verdict, source interne comprise
    assert ev.MENTION_LARGEUR == MENTION and gf["mention_largeur"] == MENTION
    for row in gf["lignes"]:
        a_verdict = row["verdict_haut"] is not None or row["verdict_bas"] is not None
        assert row["mention_largeur"] == (MENTION if a_verdict else None)
    assert r["interne"]["verdict_haut"] == "non évaluable"
    # dans la chaîne : R_e = Σ x ÷ Σ P et R_{e,h} = x ÷ P, x du nouveau flux, P = R + O
    m = _monde_o(tmp_path, monkeypatch, mu=2.6)
    out = _run(m, avec_vc=False)
    res, st = out["res"], out["stats"]
    R, O = _RO(m)
    rows = {row["entree"]: row for row in st["garde_fou"]["lignes"]}
    for e in APR:
        p = np.array([R[(e, h)] + O[(e, h)] for h in H])
        xe = res["x"][e]
        assert rows[str(e)]["R_e"] == pytest.approx(xe.sum() / p.sum(), rel=1e-12)
        assert rows[str(e)]["R_h"] == pytest.approx(list(xe / p), rel=1e-12)
        assert rows[str(e)]["x_max"] == pytest.approx(xe.max(), rel=1e-12)
        rr = res["c1"]["mu"] * res["rho"] * res["delta"][e]
        assert rows[str(e)]["R_h_reserve_seule"] == pytest.approx(list(rr), rel=1e-12)
        if rows[str(e)]["verdict_haut"] or rows[str(e)]["verdict_bas"]:
            assert rows[str(e)]["mention_largeur"] == MENTION


def test_ajout_7_marges_seules_et_facteur(tmp_path, monkeypatch):
    """Test 7 : « marges seules » avec O > 0 (x = m R + O, observée : réserve C − O) ; égalité entre
    le F_h de x et `facteur` de `origines_v3`."""
    m = _monde(tmp_path, monkeypatch, orig=ORIG)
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
                            continue
                        k = int(src)
                        o = o_ap(k, he, ORIG)
                        tot += o  # départs à l'origine, à l'a priori
                        if k in OBS:
                            tot += r_vrai(he) * (p_ap(k, he) + o) - o
                        else:
                            tot += mv.get(k, 1.0) * p_ap(k, he)
            y[(s, h)] = tot / len(edges)
    out = _run(m, counts=_counts(y), avec_vc=False)
    ms = out["stats"]["marges_seules"]
    for e, v in mv.items():
        assert ms["m"][e] == pytest.approx(v, abs=1e-7)
    assert ms["somme_residus2"] < 1e-12 and ms["non_identifiees"] == [24]
    R, O = _RO(m)
    Q = out["Q"]
    for e in APR:
        up = min(1.3, min((Q[e] - O[(e, h)]) / R[(e, h)] for h in H))
        assert ms["borne_haute"][e] == pytest.approx(up, rel=1e-12)
    # F_h de x = `facteur` écrit dans origines_v3 (E5 actif et coupé)
    for e5, mu in ((True, 1.4), (False, 1.2)):
        m = _monde_o(tmp_path, monkeypatch, e5=e5, mu=mu)
        out = _run(m, avec_vc=False)
        res = out["res"]
        fac = dict(out["origines"].iter_rows())
        R, O = _RO(m)
        for e, h, q, src in out["bordure"].iter_rows():
            if src != "estime_C":
                continue
            i = H.index(h)
            xr = res["c1"]["mu"] * res["rho"][i] * res["delta"][e] * R[(e, h)]
            assert q == pytest.approx(xr + fac[h] * O[(e, h)], rel=1e-12)
        if not e5:
            assert set(fac.values()) == {1.0}


def _ref():
    """Code signé de P4 (144a78c), copie verbatim, empreinte contrôlée."""
    assert hashlib.sha256(REF.read_bytes()).hexdigest() == REF_SHA256
    nom = "entrees_v3_144a78c"
    spec = importlib.util.spec_from_file_location(
        nom, REF, loader=importlib.machinery.SourceFileLoader(nom, str(REF))
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _inclus(old, new, chemin="stats"):
    """Toute clé et toute valeur de l'ancienne sortie se retrouvent à l'identique dans la
    nouvelle (les clés ajoutées par l'ajout du 2 janv. sont ignorées)."""
    if isinstance(old, dict):
        assert isinstance(new, dict), chemin
        for k, v in old.items():
            assert k in new, f"{chemin}.{k}"
            _inclus(v, new[k], f"{chemin}.{k}")
    elif isinstance(old, (list, tuple)):
        assert isinstance(new, (list, tuple)) and len(old) == len(new), chemin
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            _inclus(a, b, f"{chemin}[{i}]")
    elif isinstance(old, float) and math.isnan(old):
        assert math.isnan(new), chemin
    else:
        assert old == new, f"{chemin} : {old!r} ≠ {new!r}"


def test_ajout_8_non_regression_origine_nulle(tmp_path, monkeypatch):
    """Test 8 : avec `origine` = 0 partout, sorties identiques à celles du code signé (144a78c) :
    fichiers du moteur et tableau par entrée bit à bit, statistiques clé à clé."""
    ref = _ref()
    m0 = _monde(tmp_path, monkeypatch)
    mondes = [
        ("base", {}),
        ("E5 coupé", {"mu": 1.2, "e5": False}),
        ("bornes", {"phi": {20: _phi_pour(m0, 20, 0.9), 21: _phi_pour(m0, 21, 0.5)}}),
        ("non identifiée", {"delta": {24: 1.25}}),
        ("contrainte", {"k_cell": {(3, 18): [20.0] * 6 + [5.0] * 4},
                        "y_cell": {(3, 18): m0["y"][(3, 18)] * 0.5}}),
        ("E5 coupé, bornes", {"mu": 1.2, "e5": False, "phi": {21: _phi_pour(m0, 21, 0.5)}}),
    ]  # fmt: skip
    for nom, kw in mondes:
        m = _monde(tmp_path, monkeypatch, **kw)
        assert all(r[3] == 0 for b in m["bilans"] for r in b.iter_rows()), nom
        new, old = _run(m), _run(m, mod=ref)
        assert new["bordure"].equals(old["bordure"]), nom
        assert new["origines"].equals(old["origines"]), nom
        assert new["entrees"].select(old["entrees"].columns).equals(old["entrees"]), nom
        _inclus(old["stats"], new["stats"], nom)
        for e in old["res"]["x"]:
            assert np.array_equal(new["res"]["x"][e], old["res"]["x"][e]), nom
        assert np.array_equal(new["res"]["yhat"], old["res"]["yhat"]), nom
        assert new["stats"]["cellules_a_b_c"]["a"]["n"] == 0, nom
        assert new["stats"]["statut_depend_du_pire_cas"] == [], nom


def test_graines_de_l_incidence():
    """P4-R2 : l'incidence doit porter exactement les graines attendues (1 à 10 dans `main`)."""
    inc = _incidence()
    assert ev.verifier_graines(inc, attendues=(1, 2)) is inc
    with pytest.raises(ValueError, match="graines"):
        ev.verifier_graines(inc)
    with pytest.raises(ValueError, match="graines"):
        ev.verifier_graines(inc.filter(pl.col("seed") == 1), attendues=(1, 2))
