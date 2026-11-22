"""N2 (tools/n2_echange_portes.py) : facteur d'echange par porte, sur echantillons synthetiques."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "n2", ROOT / "tools" / "n2_echange_portes.py"
)
n2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(n2)
m4 = n2.m4


def test_applique_k_portes_ligne_et_colonne():
    ids = ["A01", "P00", "P01"]
    T = np.ones((3, 3))
    out = m4.applique_k_portes(T, ids, {"P00": 0.5, "P01": 2.0})
    assert out[1, 0] == 0.5 and out[0, 1] == 0.5  # entrants et sortants de P00
    assert out[2, 0] == 2.0 and out[0, 2] == 2.0
    assert out[0, 0] == 1.0 and T.sum() == 9  # l'entree n'est pas modifiee
    with pytest.raises(ValueError):
        m4.applique_k_portes(T, ids, {"P00": -1.0})


def jeu():
    # 2 portes, 3 capteurs : s0 voit surtout la porte 0, s1 la porte 1, s2 les deux
    A = np.array([[100.0, 0.0, 50.0], [0.0, 100.0, 50.0]])
    rest = np.array([10.0, 10.0, 10.0])
    mask = np.array([[True, False, True], [False, True, False]])
    return A, A.copy(), rest, mask


def test_ajuste_k_retrouve_les_facteurs_et_les_bornes():
    A, Ae, rest, mask = jeu()
    k_vrai = np.array([0.8, 0.5])
    obs = (k_vrai[:, None] * A).sum(0) + rest
    k, _kb, plaf = n2.ajuste_k(A, Ae, rest, obs, mask, [0, 1], lam=0.0, floor_rel=0.0)
    assert k == pytest.approx(k_vrai, abs=1e-6) and not plaf.any()
    e = n2.ecarts_portes(A, rest, obs, k, mask)
    assert np.abs(e).max() < 1e-6
    # plafond : les entrants seuls ne depassent jamais l'observe des capteurs de la porte
    obs_bas = np.array([20.0, 20.0, 20.0])
    k2, _, _plaf2 = n2.ajuste_k(
        A, Ae, rest, obs_bas, mask, [0, 1], lam=0.0, floor_rel=0.0
    )
    assert (k2[:, None] * Ae)[0, mask[0]].sum() <= obs_bas[mask[0]].sum() + 1e-9
    # plancher : relatif au facteur global
    k3, kb3, _ = n2.ajuste_k(A, Ae, rest, obs_bas, mask, [0, 1], lam=0.0, floor_rel=0.5)
    assert (k3 >= 0.5 * kb3 - 1e-9).all()


def test_ridge_ramene_vers_le_facteur_global_et_repli():
    A, Ae, rest, mask = jeu()
    obs = (np.array([0.9, 0.3])[:, None] * A).sum(0) + rest
    k, kb, _ = n2.ajuste_k(A, Ae, rest, obs, mask, [0, 1], lam=1e8, floor_rel=0.0)
    # la porte 1 est bornee par le plafond (observe 40 < k_bar x 100) ; la porte 0 va a k_bar
    assert k[0] == pytest.approx(kb, rel=1e-3) and k[1] == pytest.approx(0.4, rel=1e-3)
    assert n2.repli_valeur(kb) == kb
    # porte hors `fit` : facteur global
    k4, kb4, _ = n2.ajuste_k(A, Ae, rest, obs, mask, [0], lam=0.0, floor_rel=0.0)
    assert k4[1] == pytest.approx(kb4)


def test_k_global_et_portes_calables():
    A, _, rest, mask = jeu()
    obs = 0.4 * A.sum(0) + rest
    assert n2.k_global(A, rest, obs, mask) == pytest.approx(0.4)
    assert n2.k_global(A, rest, rest * 0.5, mask) == 0.0  # jamais negatif
    mask2 = mask.copy()
    mask2[1, :] = False
    assert n2.portes_calables(mask2, A, obs) == [0]


def test_ecarts_nan_sans_capteur():
    A, _, rest, mask = jeu()
    mask[1, :] = False
    e = n2.ecarts_portes(A, rest, np.ones(3) * 100, np.ones(2), mask)
    assert np.isnan(e[1]) and not np.isnan(e[0])
