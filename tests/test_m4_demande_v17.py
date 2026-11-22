"""M4 (tools/m4_demande_v17.py) : sens, couche interne, ajustement, garde-fous, sur echantillons."""

import datetime as dt
import importlib.util
import json
from pathlib import Path

import numpy as np
import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "m4", ROOT / "tools" / "m4_demande_v17.py"
)
m4 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m4)
dp = m4.dp


def chaine():
    # 0 -> 1 -> 2 -> 3 (100 m), retour 3 -> 0 direct (300 m)
    return pl.DataFrame(
        {
            "edge_id": [0, 1, 2, 3],
            "u": [0, 1, 2, 3],
            "v": [1, 2, 3, 0],
            "length_m": [100.0, 100.0, 100.0, 300.0],
            "maxspeed_kmh": [36.0] * 4,
            "statut_connexite": ["scc"] * 4,
        }
    )


def test_profil_fenetre_et_couche_residuelle():
    p = np.arange(1.0, 25.0)
    p /= p.sum()
    a = m4.profil_fenetre(p, (5, 12))
    assert a[:5].sum() == 0 and a[12:].sum() == 0 and a.sum() == pytest.approx(1)
    assert a[7] / a[6] == pytest.approx(p[7] / p[6])
    with pytest.raises(ValueError):
        m4.profil_fenetre(p, (12, 12))
    # navettes dans leurs fenetres + residu = D * profil : pas de marche
    nav = 100.0 * m4.profil_fenetre(p, (5, 12)) + 120.0 * m4.profil_fenetre(p, (12, 24))
    D = 500.0
    res, exces = m4.couche_residuelle(p, D, nav)
    assert exces == 0 and (res >= 0).all()
    assert (res + nav) == pytest.approx(D * p)
    assert res[:5].sum() > 0  # la nuit va a la couche interne, pas aux navettes
    res2, exces2 = m4.couche_residuelle(
        p, 10.0, nav
    )  # navettes en exces : borne a 0 et signale
    assert (res2[5:] == 0).all() and exces2 > 0


def test_ecarts_horaires():
    rows = [{"observe": 10.0, "demande": 11.0, "ecart_rel": 0.1} for _ in range(24)]
    r = m4.ecarts_horaires(rows)
    assert r["h8"] == pytest.approx(0.1) and r["jour"] == pytest.approx(0.1)
    assert r["ecart_type_h"] == pytest.approx(0.0, abs=1e-12)


def test_marges_et_asymetrie_conservee():
    rng = np.random.default_rng(1)
    internal = rng.random((20, 20)) * 10
    ext_in, out_ = rng.random(20) * 100, rng.random(20) * 25
    wo = np.r_[np.zeros(20), [1.0, 2.0, 1.0]]
    wd = np.r_[np.zeros(20), [1.0, 1.0, 2.0]]
    oa, da = m4.marges_sens(internal, ext_in, out_, wo, wd, "aller")
    orr, dr = m4.marges_sens(internal, ext_in, out_, wo, wd, "retour")
    assert oa.sum() == pytest.approx(da.sum()) and orr.sum() == pytest.approx(dr.sum())
    assert oa[20:].sum() == pytest.approx(ext_in.sum())  # entrants du matin
    assert da[20:].sum() == pytest.approx(out_.sum())  # sortants du matin
    assert orr[20:].sum() == pytest.approx(out_.sum())  # retour : sens inverse
    assert dr[20:].sum() == pytest.approx(ext_in.sum())
    with pytest.raises(ValueError):
        m4.marges_sens(internal, ext_in, out_, wo, wd, "x")
    # la gravite dirigee garde le rapport entrants / sortants
    tfill = rng.random((23, 23)) * 10 + 1
    mask = np.ones((23, 23), bool)
    mask[20:, 20:] = False
    seed = np.where(mask, np.exp(-0.3 * tfill), 0.0)
    T = dp.ipf(seed, oa, da)
    assert T[20:, :].sum() / T[:, 20:].sum() == pytest.approx(
        ext_in.sum() / out_.sum(), rel=1e-6
    )
    # la couche interne : somme 1, pas de porte
    ti = m4.couche_interne(
        internal.sum(1) + out_, internal.sum(0) + ext_in, tfill, 0.3, mask
    )
    assert ti.sum() == pytest.approx(1.0)


def test_beta_calibre():
    rng = np.random.default_rng(2)
    tfill = rng.random((23, 23)) * 15 + 1
    mask = np.ones((23, 23), bool)
    mask[20:, 20:] = False
    o = np.r_[rng.random(20) * 10, [5, 5, 5]]
    d = np.r_[rng.random(20) * 10, [5, 5, 5]]
    d[:20] *= (o.sum() - d[20:].sum()) / d[:20].sum()
    ref = rng.random((20, 20))
    b = m4.calibre_beta(
        lambda x: np.where(mask, np.exp(-x * tfill), 0.0), o, d, tfill, ref
    )
    assert 1e-4 < b < 2.0


def test_load_par_groupe():
    g = dp.Graph(chaine())
    o = g.idx(np.array([0, 0, 1]))
    d = g.idx(np.array([3, 2, 3]))
    load = m4.load_par_groupe(
        g, o, d, np.array([1.0, 2.0, 4.0]), np.array([0, 1, 1]), 2, 4
    )
    assert load[0].tolist() == [1, 1, 1, 0]
    assert load[1].tolist() == [2, 2 + 4, 4, 0]
    un = np.array([1])
    load2 = m4.load_par_groupe(
        g, g.idx(un), g.idx(un), np.ones(1), np.zeros(1, np.int64), 1, 4
    )
    assert load2.sum() == 0  # origine = destination : ignore


def test_ajustement_retrouve_les_facteurs():
    rng = np.random.default_rng(3)
    a, b = rng.random(60) * 10 + 1, rng.random(60) * 10 + 1
    obs = 2.0 * a + 0.5 * b
    r = m4.ajuste_facteurs(a, b, obs, n_boot=50)
    assert r["f_nav"] == pytest.approx(2.0, abs=1e-6)
    assert r["f_int"] == pytest.approx(0.5, abs=1e-6)
    assert r["ic95_f_nav"][0] <= 2.0 + 1e-6 and r["n_stations"] == 60
    assert r["somme_pred"] == pytest.approx(r["somme_obs"])


def edges_stations():
    net = pl.DataFrame(
        {
            "edge_id": [0, 1, 2, 3],
            "u": [0, 1, 2, 3],
            "v": [1, 2, 3, 0],
            "peripherique": [False, False, False, True],
            "highway": ["primary", "primary", "primary", "trunk"],
        }
    )
    nodes = pl.DataFrame(
        {"node_id": [0, 1, 2, 3], "x": [0.0, 10000.0, 20000.0, 30000.0], "y": [0.0] * 4}
    )
    portes = pl.DataFrame({"x": [0.0], "y": [0.0]})
    se = pl.DataFrame(
        {
            "kind": ["permanent"] * 5,
            "iu_ac": [10, 11, 12, 13, 14],
            "edge_id": [0, 1, 2, 3, None],
            "usable": [True, True, False, True, True],
        }
    )
    return net, nodes, portes, se


def test_stations_eloignees():
    net, nodes, portes, se = edges_stations()
    r = m4.stations_eloignees(
        se, net, nodes, portes, {10, 11, 12, 13, 14}, rayon=3000.0
    )
    # 10, 11 : loin ; 12 non usable ; 13 peripherique ; 14 sans arete
    assert sorted(r["iu_ac"].to_list()) == [10, 11]
    r2 = m4.stations_eloignees(se, net, nodes, portes, {10, 11}, rayon=8000.0)
    assert r2["iu_ac"].to_list() == [11]  # 10 est a 5 km < 8 km
    p = m4.pred_stations(np.array([1.0, 3.0, 5.0, 7.0]), r)
    assert p["pred"].to_list() == [1.0, 3.0]


def counts_file(tmp_path):
    rows = []
    for iu in (10, 11):
        for day in (dt.date(2025, 1, 8), dt.date(2025, 1, 9), dt.date(2025, 1, 14)):
            for h in range(24):
                rows.append(
                    {
                        "iu_ac": iu,
                        "t_start_local": dt.datetime(day.year, day.month, day.day, h),
                        "q": 100.0 * iu
                        + (1000.0 if day == dt.date(2025, 1, 14) else 0.0)
                        + h,
                        "usable": True,
                    }
                )
    rows.append(
        {
            "iu_ac": 12,
            "t_start_local": dt.datetime(2025, 1, 8, 8),
            "q": 5.0,
            "usable": True,
        }
    )
    p = tmp_path / "counts.parquet"
    pl.DataFrame(rows).with_columns(pl.col("iu_ac").cast(pl.Int32)).write_parquet(p)
    return p


def test_observe_horaire_n_utilise_que_stations_et_jours_fournis(tmp_path):
    p = counts_file(tmp_path)
    # le 14 janvier n'est pas fourni (jour tenu a l'ecart) ; la station 12 est absente de la liste
    o = m4.observe_horaire(p, [10, 11], [dt.date(2025, 1, 8), dt.date(2025, 1, 9)])
    assert set(o["iu_ac"].to_list()) == {10, 11}
    assert o.filter((pl.col("iu_ac") == 10) & (pl.col("h") == 0))["q"][0] == 1000.0
    o2 = m4.observe_horaire(p, [10, 12], [dt.date(2025, 1, 8)])
    assert set(o2["iu_ac"].to_list()) == {10}  # station 12 : pas les 24 heures
    cmp = m4.compare_horaire(
        np.ones((24, 4)), pl.DataFrame({"iu_ac": [10, 11], "edge_id": [0, 1]}), o
    )
    assert cmp.height == 24 and cmp["demande"][0] == 2.0
    assert cmp["ecart_rel"][0] == pytest.approx(2.0 / 2100.0 - 1)


def test_emet_trajets_structure_et_charge():
    zone_ids = ["A01", "P01"]
    ztab = {
        ("A01", "orig"): (np.array([0, 1]), np.array([0, 1]), np.array([0.5, 0.5])),
        ("A01", "dest"): (np.array([2, 3]), np.array([2, 3]), np.array([0.5, 0.5])),
        ("P01", "orig"): (np.array([0]), np.array([0]), np.array([1.0])),
        ("P01", "dest"): (np.array([3]), np.array([3]), np.array([1.0])),
    }
    n_h = np.zeros((2, 2, 24), dtype=np.int64)
    n_h[1, 0, 8] = 5  # porte -> arrondissement a 8 h
    n_h[0, 1, 18] = 3  # arrondissement -> porte a 18 h
    n_h[0, 0, 8] = 2
    rng = np.random.default_rng(0)
    t = m4.emet_trajets(n_h, zone_ids, ztab, rng, "s")
    assert t.height <= 10 and (t["origin"] != t["destination"]).all()
    assert set(t["source"]) == {"s"} and set(t["classe"]) == {"car"}
    tab = m4.tableau_structure(t, heures=(8, 18))
    assert tab[0]["entrants"] == 5 and tab[0]["sortants"] == 0
    assert tab[1]["sortants"] == 3 and tab[1]["rapport_ent_sor"] == 0
    assert (
        m4.emet_trajets(np.zeros((2, 2, 24), np.int64), zone_ids, ztab, rng, "s").height
        == 0
    )
    g = dp.Graph(chaine())
    tr = pl.DataFrame(
        {"origin": [0, 0], "destination": [3, 2], "depart_s": [8 * 3600 + 5, 18 * 3600]}
    )
    l24 = m4.load_horaire(g, tr, 4)
    assert l24[8].tolist() == [1, 1, 1, 0] and l24[18].tolist() == [1, 1, 0, 0]


def test_peripherique_indicatif(tmp_path):
    net, _, _, se = edges_stations()
    se = se.with_columns(status=pl.lit("ambiguous"))
    p = counts_file(tmp_path)
    jour = [dt.date(2025, 1, 8)]
    r = m4.peripherique_indicatif(net, se, p, jour, {11})
    assert r["stations_matched"] == 0 and r["stations_calage_candidat"] == 0
    assert r["stations_usable"] == 1  # 13 est usable dans ce jeu d'essai
    net2 = net.with_columns(peripherique=pl.col("edge_id") == 0)
    r3 = m4.peripherique_indicatif(net2, se, p, jour, {10})
    assert r3["indicatif_non_utilise"]["h8"]["stations"] == 1
    assert r3["indicatif_non_utilise"]["h8"]["mediane_q"] == 1008.0


_DONNEES = (
    dp.MOBPRO.exists()
    and (m4.PROC / "counts.parquet").exists()
    and dp.PBF.exists()
    and (ROOT / "demand" / "provisional.parquet").exists()
)


@pytest.mark.skipif(not _DONNEES, reason="donnees locales absentes")
def test_build_bout_en_bout(tmp_path):
    r = m4.build(out_dir=tmp_path / "d", results=tmp_path / "r", log=lambda *_: None)
    t = pl.read_parquet(tmp_path / "d" / "provisional_v1.7_v2.parquet")
    assert t.height == r["trajets"]["total"] > 0
    assert set(t["source"].unique()) == {
        m4.SOURCE_ALLER,
        m4.SOURCE_RETOUR,
        m4.SOURCE_INT,
    }
    assert r["structure"]["v1.7"][0]["rapport_ent_sor"] > 2  # pointe du matin
    assert r["structure"]["v1.7"][1]["rapport_ent_sor"] < 0.5  # pointe du soir
    # conftest isole le split : sans fichier l'etiquette doit dire CONTAMINEE, avec fichier calage
    assert ("calage seulement" in r["etiquette"]) == bool(r["splits_sha256"])
    assert ("CONTAMINEE" in r["etiquette"]) == (not r["splits_sha256"])
    assert (
        r["ajustement_journalier"]["f_nav"] >= 0
        and r["ajustement_journalier"]["f_int"] >= 0
    )
    assert (
        r["part_nuit_0_5h"]["dont_navettes"] == 0
    )  # aucun aller domicile-travail la nuit
    assert (
        r["resume_ecarts"]["calage_tous"]["ecart_type_h"] < 0.15
    )  # pas de marche a la coupure
    assert r["exces_navettes_non_compense"] >= 0 and "peripherique" in r
    json.dumps(r, default=str)
