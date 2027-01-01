"""Protocole v3, P3 (S10_protocole_go_v3_v3 § 4, § 9.4) : pipeline.sorties_v3 sur données SYNTHÉTIQUES.

Monde synthétique de tests/test_offre_v3.py (split dans tmp_path, garde-fou actif) ; aucune donnée
réelle lue. La sortie observée est l'arête 13, dans la descente de la série 2 ; l'arête 20 est
déclarée sortie ici pour exercer la règle de classe.
"""

import datetime as dt

import numpy as np
import polars as pl
import pytest
from test_offre_v3 import JOURS, S0, UBAR, _monde, _run

from pipeline import offre_v3 as ov
from pipeline import sorties_v3 as sv


def _p2(tmp_path, monkeypatch, n_extra=32):
    m = _monde(tmp_path, monkeypatch, n_extra=n_extra)
    m["simule"] = m["simule"].with_columns(
        role=pl.when(pl.col("edge_id") == 20).then(pl.lit("sortie")).otherwise(pl.col("role"))
    )
    res = _run(m)
    return m, res


def _p3(m, res, counts=None, d_coupe=False):
    return sv.run(
        (m["counts"] if counts is None else counts).lazy(),
        m["days"],
        m["lots"],
        res["series"],
        res["aretes"],
        m["simule"],
        UBAR,
        S0,
        d_coupe,
    )


def _obs(rows):
    return pl.DataFrame(
        rows, schema=["iu_ac", "jour", "heure", "q", "k_pct"], orient="row"
    ).with_columns(pl.col("iu_ac").cast(pl.Int64), pl.col("heure").cast(pl.Int64))


def _jour(i):
    return dt.date(2025, 3, 4) + dt.timedelta(days=i)


# ------------------------------------------------------------------ p, q̃ et replis


def test_p_part_des_jours_satures_et_minimum_de_jours():
    rows = [(1, _jour(d), 8, 100.0, 35.0 if d < 6 else 10.0) for d in range(24)]
    rows += [(1, _jour(d), 9, 100.0, 35.0) for d in range(19)]  # 19 jours < 20
    ph = sv.p_heures(_obs(rows))
    r8 = ph.filter(pl.col("heure") == 8).row(0, named=True)
    assert r8["n_jours"] == 24 and r8["n_sat"] == 6 and r8["p"] == pytest.approx(0.25)
    assert ph.filter(pl.col("heure") == 9)["p"].item() is None
    # seuil « 30 % ≤ K » : k = 30 exactement est saturé
    assert sv.p_heures(_obs([(1, _jour(d), 8, 1.0, 30.0) for d in range(20)]))["p"].item() == 1.0


def test_q_tilde_heure_tranche_toutes_aucun():
    sat = [(1, _jour(d), 8, 400.0 + d, 40.0) for d in range(5)]  # 5 jours saturés à 8 h
    sat += [(1, _jour(d), 7, 300.0, 40.0) for d in range(3)]
    sat += [(1, _jour(d), 12, 200.0, 40.0) for d in range(2)]
    fluide = [(1, _jour(d), h, 900.0, 5.0) for d in range(30) for h in (7, 8, 12, 20)]
    o = _obs(sat + fluide)
    assert sv.q_tilde(o, 8) == (402.0, "heure")
    # 7 h : 3 jours saturés < 5 ; tranche 6-9 h : 8 valeurs (5 à 8 h, 3 à 7 h)
    assert sv.q_tilde(o, 7) == (
        float(np.median([400, 401, 402, 403, 404, 300, 300, 300])),
        "tranche",
    )
    # 12 h : 2 dans la tranche 10-15 ; toutes les heures : 10 valeurs
    assert sv.q_tilde(o, 12)[1] == "toutes"
    # 20 h : hors des trois tranches, directement toutes les heures
    assert sv.q_tilde(o, 20)[1] == "toutes" and sv.tranche(20) is None
    assert sv.q_tilde(_obs(sat[:4] + fluide), 8) == (None, "aucun")


# ------------------------------------------------------------------ plafonds


def test_sortie_observee_formule_et_plafond_inferieur_a_c_e(tmp_path, monkeypatch):
    m, res = _p2(tmp_path, monkeypatch)
    t, st = _p3(m, res)
    assert st["observees"] == {"13": {"iu_ac": 2, "n_candidates": 1}}
    o = t.filter(pl.col("edge_id") == 13)
    assert o["source"].unique().to_list() == ["observee"] and (o["serie"] == 2).all()
    a13 = res["aretes"].filter(pl.col("edge_id") == 13).row(0, named=True)
    c_e = S0 * a13["voies_gen"] * a13["phi"] * a13["gamma"] / UBAR
    assert o["C_e"].to_numpy() == pytest.approx(c_e)
    obs2 = ov.nuage(m["counts"].lazy(), {2}, JOURS)
    ph = sv.p_heures(obs2)
    for r in o.iter_rows(named=True):
        p = ph.filter(pl.col("heure") == r["hour"])["p"].item()
        qt, _ = sv.q_tilde(obs2, r["hour"])
        assert r["p"] == pytest.approx(p) and r["q_tilde"] == pytest.approx(qt)
        assert r["plafond_vph"] == pytest.approx((1 - p) * c_e + p * min(qt, c_e))
    assert (o["p"] > 0).all()  # heures imposées listées
    assert len(st["series_heures_imposees"]) == o.height
    assert (t["plafond_vph"] <= t["C_e"] * (1 + 1e-12)).all()


def test_regle_de_classe_formule(tmp_path, monkeypatch):
    m, res = _p2(tmp_path, monkeypatch)
    t, st = _p3(m, res)
    rc = st["regle_classe"]
    assert set(rc["fusion"].values()) == {"G1+G2+G3"}  # G1 et G3 trop petits
    g = rc["groupes"]["G1+G2+G3"]
    assert g["identifie"] and g["n_rho"] >= sv.N_MIN_REGLE and 0 < g["rho_g"] < 1
    c = t.filter(pl.col("edge_id") == 20)
    assert c["source"].unique().to_list() == ["classe"]
    for r in c.iter_rows(named=True):
        pi = g["pi"][str(r["hour"])]
        assert r["pi"] == pytest.approx(pi)
        assert r["plafond_vph"] == pytest.approx(r["C_e"] * (1 - pi * (1 - g["rho_g"])))
        assert r["alerte_reduction"] == (r["reduction"] > sv.ALERTE_REDUCTION)
    # ρ_g calculé à la main sur une série saturante
    pop = res["series"].filter(pl.col("pop_classe") & (pl.col("statut") == "saturante"))
    obs = ov.nuage(m["counts"].lazy(), set(pop["iu_ac"].to_list()), JOURS)
    rhos = []
    for r in pop.iter_rows(named=True):
        q = obs.filter((pl.col("iu_ac") == r["iu_ac"]) & (pl.col("k_pct") >= 30))["q"]
        if q.len() >= 30:
            rhos.append(q.median() / r["c_s"])
    assert g["rho_g"] == pytest.approx(float(np.median(rhos)))
    assert (t["plafond_vph"] <= t["C_e"] * (1 + 1e-12)).all()


def test_regle_non_identifiee_plafond_egal_c_e(tmp_path, monkeypatch):
    m, res = _p2(tmp_path, monkeypatch, n_extra=0)
    t, _ = _p3(m, res)
    c = t.filter(pl.col("edge_id") == 20)
    assert c["source"].unique().to_list() == ["classe_non_identifiee"]
    assert (c["plafond_vph"] == c["C_e"]).all()


def test_fichier_accepte_par_exit_caps(tmp_path, monkeypatch):
    m, res = _p2(tmp_path, monkeypatch)
    t, _ = _p3(m, res)
    assert t.columns[:3] == ["edge_id", "hour", "plafond_uvp_h"]
    assert t.schema["edge_id"] == pl.Int64 and t.schema["hour"] == pl.Int64
    assert t.schema["plafond_uvp_h"] == pl.Float64
    assert sorted(t["hour"].unique().to_list()) == list(range(6, 21))
    sv.verifier_exit_caps(t, m["simule"])
    p = tmp_path / "sorties.parquet"
    t.write_parquet(p)
    sv.verifier_exit_caps(pl.read_parquet(p), m["simule"])
    # refus mimant le moteur
    with pytest.raises(ValueError):
        sv.verifier_exit_caps(t.filter(pl.col("hour") != 12), m["simule"])
    with pytest.raises(ValueError):
        sv.verifier_exit_caps(pl.concat([t, t.head(1)]), m["simule"])
    with pytest.raises(ValueError):
        sv.verifier_exit_caps(t.with_columns(edge_id=pl.lit(11, pl.Int64)), m["simule"])
    with pytest.raises(ValueError):
        sv.verifier_exit_caps(t.with_columns(plafond_uvp_h=pl.lit(-1.0)), m["simule"])
    with pytest.raises(ValueError):
        sv.verifier_exit_caps(t.clear(), m["simule"])


def test_conversion_si_d_coupe(tmp_path, monkeypatch):
    m, res = _p2(tmp_path, monkeypatch)
    avec_d, _ = _p3(m, res)
    sans_d, _ = _p3(m, res, d_coupe=True)
    assert avec_d["plafond_vph"].equals(sans_d["plafond_vph"])
    assert (avec_d["plafond_uvp_h"] == avec_d["plafond_vph"] * UBAR).all()
    assert (sans_d["plafond_uvp_h"] == sans_d["plafond_vph"]).all()


def test_deterministe_et_etancheite(tmp_path, monkeypatch):
    m, res = _p2(tmp_path, monkeypatch)
    e0 = ov.empreinte(_p3(m, res)[0])
    assert ov.empreinte(_p3(m, res)[0]) == e0
    admises = [i for i, lot in m["lots"].items() if lot == "calage"]
    adm = (
        pl.col("usable")
        & pl.col("iu_ac").cast(pl.Int64).is_in(admises)
        & pl.col("t_start_local").dt.date().is_in(JOURS)
    )
    c = m["counts"]
    brouille = c.with_columns(
        q=pl.when(adm).then(pl.col("q")).otherwise(pl.col("q") * 3),
        k=pl.when(adm).then(pl.col("k")).otherwise(pl.col("k") * 3),
    )
    assert ov.empreinte(_p3(m, res, brouille)[0]) == e0
    temoin = c.with_columns(
        q=pl.when(adm).then(pl.col("q") * 1.5).otherwise(pl.col("q")),
        k=pl.when(adm).then(pl.col("k") * 1.5).otherwise(pl.col("k")),
    )
    assert ov.empreinte(_p3(m, res, temoin)[0]) != e0


def test_serie_suspecte_ou_sans_k_n_observe_pas():
    series = pl.DataFrame(
        {
            "iu_ac": [1, 2, 3, 4],
            "lot": ["calage", "calage", "calage", "bordure"],
            "suspecte": [True, False, False, False],
            "chaine": [[13], [13], [12], [13]],
            "descente": [None, None, [13], None],
            "c_s": [500.0, 700.0, 400.0, 100.0],
        }
    )
    # 1 suspecte, 2 sans k ; 3 l'observe par sa descente ; 4 est de bordure
    assert sv.observateurs(series, {13}, {1, 3, 4}, ("calage",)) == {
        13: {"iu_ac": 3, "n_candidates": 1}
    }
    # chaîne avant descente, même si c_s plus grand
    assert sv.observateurs(series, {13}, {2, 3}, ("calage",))[13]["iu_ac"] == 2


def test_ubar_invalide_refuse(tmp_path, monkeypatch):
    m, res = _p2(tmp_path, monkeypatch, n_extra=0)
    with pytest.raises(ValueError):
        sv.plafonds(
            ov.nuage(m["counts"].lazy(), {2}, JOURS),
            res["series"],
            res["aretes"],
            m["simule"],
            float("nan"),
            S0,
            False,
        )
