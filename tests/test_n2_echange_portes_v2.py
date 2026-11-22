"""N2 v2 (tools/n2_echange_portes_v2.py) : modele et ajustement sur un jeu synthetique."""

import importlib.util
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "n2v2", ROOT / "tools" / "n2_echange_portes_v2.py"
)
n2v2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(n2v2)


def modele(n=2, ns=6, seed=0):
    """2 portes + navettes internes, 6 stations ; profil plat, jamais d'ecretage."""
    rng = np.random.default_rng(seed)
    prof = np.full(24, 1 / 24)
    navh = np.zeros((n + 1, 24))
    navh[:, 7:10] = 100.0
    V = navh.sum(1)
    Ex = {h: rng.uniform(0.1, 1.0, (ns, n + 1)) * navh[:, h] / 100 for h in range(24)}
    return {
        "Ex": Ex,
        "navh": navh,
        "V": V,
        "ell_i": rng.uniform(0.5, 1.5, ns),
        "prof": prof,
        "n_int": 5000.0,
        "n": n,
    }


def test_flux_residu_ecrete_a_zero():
    M = modele()
    # navettes tres nombreuses a 8 h : D * prof < nav_h, la couche interne vaut 0 (pas de negatif)
    f = n2v2.flux(M, np.array([50.0, 50.0, 50.0]), 0.0, 8)
    assert np.all(f >= M["Ex"][8] @ np.array([50.0, 50.0, 50.0]) - 1e-9)
    assert np.allclose(f, M["Ex"][8] @ np.array([50.0, 50.0, 50.0]))


def test_ajuste_retrouve_les_facteurs():
    M = modele()
    k_vrai = np.array([0.6, 1.4, 1.0])
    Oh = {h: n2v2.flux(M, k_vrai, 1.2, h) for h in (7, 8, 9)}
    grp = {
        "a": np.array([1, 1, 1, 0, 0, 0], bool),
        "b": np.array([0, 0, 0, 1, 1, 1], bool),
    }
    sol = n2v2.ajuste(M, Oh, grp, [0, 1], 0.0, heures=(7, 8, 9))
    assert abs(sol["k"][0] - 0.6) < 0.05 and abs(sol["k"][1] - 1.4) < 0.05
    assert abs(sol["k_int"] - 1.2) < 0.1
    # les sommes de groupe sont retrouvees
    pr = n2v2.predit(M, 8, sol)
    assert abs(pr[grp["a"]].sum() / Oh[8][grp["a"]].sum() - 1) < 0.01


def test_ajuste_respecte_les_bornes_et_le_repli():
    M = modele()
    Oh = {h: n2v2.flux(M, np.array([0.0, 0.0, 1.0]), 1.0, h) for h in (7, 8, 9)}
    grp = {"a": np.ones(6, bool)}
    sol = n2v2.ajuste(M, Oh, grp, [0], 0.0, heures=(7, 8, 9))
    assert sol["k"].min() >= n2v2.LB_K - 1e-12
    assert sol["k"][1] == sol["k_rep"]  # porte sans capteur : repli partage


def test_groupes_trajets():
    trips = pl.DataFrame(
        {
            "source": [
                "m4_v1.7_mobpro_aller",
                "m4_v1.7_mobpro_retour",
                "m4_v1.7_mobpro_aller",
                "m4_v1.7_interne_paris",
            ],
            "origin_zone": ["P01", "A01", "A01", "A02"],
            "dest_zone": ["A01", "P01", "A02", "A03"],
        }
    )
    grp, n = n2v2.groupes_trajets(trips, ["P00", "P01"])
    assert n == 2 and grp.tolist() == [2, 3, 4, 6]


def test_ecart_groupe():
    pr, ob = np.array([110.0, 90.0]), np.array([100.0, 100.0])
    assert n2v2.ecart_groupe(pr, ob, np.array([True, True])) == 0.0
    assert np.isnan(n2v2.ecart_groupe(pr, ob, np.array([False, False])))
