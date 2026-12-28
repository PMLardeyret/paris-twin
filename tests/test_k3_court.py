"""K3_court (V-B1 de GO_validation_v1, ADR-010 p.16) : séries identiques sous le seuil d'heures K3.

Fixtures seules ; la règle et la dérivation de `h_court` sont celles de `pipeline.doublons`.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from pipeline import doublons as d


def _tail(n: int, p: float) -> float:
    """P(Bin(n, p) >= ceil(PART_MIN n)), recalculé ici sans scipy."""
    k = math.ceil(d.PART_MIN * n - 1e-12)
    return sum(math.comb(n, j) * p**j * (1 - p) ** (n - j) for j in range(k, n + 1))


def test_heures_court_min_derivee_de_la_borne():
    p, n_tests = 0.0303, 789_911
    h = d.heures_court_min(p, n_tests)
    assert n_tests * _tail(h, p) < d.ALPHA_COURT
    assert n_tests * _tail(h - 1, p) >= d.ALPHA_COURT  # le plus petit
    assert d.heures_court_min(0.2, n_tests) > h  # plus de coïncidences -> plus d'heures exigées
    assert d.heures_court_min(0.0, n_tests) == 1
    with pytest.raises(ValueError, match="dérivation impossible"):
        d.heures_court_min(d.PART_MIN, n_tests)


def _matrice(rng):
    """6 stations x 700 heures : 1 = 2 (longue copie) ; 4 = copie de 3 sur 40 heures seulement ;
    5 et 6 indépendantes (non doublons) ; 3 et 5 partagent 40 heures dont 20 égales (part 0,5)."""
    t = 700
    m = np.full((6, t), np.nan)
    m[0] = rng.integers(60, 2000, t)
    m[1] = m[0]
    m[2] = rng.integers(60, 2000, t)
    m[3, :40] = m[2, :40]
    m[4] = rng.integers(60, 2000, t)
    m[4, 100:120] = m[2, 100:120]
    m[5] = rng.integers(60, 2000, t)
    return [1, 2, 3, 4, 5, 6], m


def test_paires_doublons_k3_et_k3_court():
    ids, m = _matrice(np.random.default_rng(1))
    pairs, der = d.paires_doublons(ids, m)
    par = {(a, b): r for a, b, _, _, r in pairs}
    assert par[(1, 2)] == "K3"
    assert par[(3, 4)] == "K3_court"
    assert (3, 5) not in par  # 20/700 égales : non doublon
    assert der["heures_court_min"] <= 40 and der["paires_k3_court"] == 1
    # K3 seule (v3) inchangée : mêmes paires que duplicate_pairs
    longues, _ = d.paires_doublons(ids, m, court=False)
    assert [(a, b) for a, b, *_ in longues] == [(a, b) for a, b, *_ in d.duplicate_pairs(ids, m)]
    # une composante par copie, représentant inchangé (plus petit iu_ac à statut égal)
    assert d.components(pairs) == {1: 1, 2: 1, 3: 3, 4: 3}


def test_k3_court_sous_le_seuil_derive_ne_relie_pas(monkeypatch):
    ids, m = _matrice(np.random.default_rng(2))
    monkeypatch.setattr(d, "heures_court_min", lambda *a, **k: 41)
    pairs, der = d.paires_doublons(ids, m)
    assert {(a, b) for a, b, *_ in pairs} == {(1, 2)} and der["paires_k3_court"] == 0


def test_k3_court_exige_part_min(monkeypatch):
    ids, m = _matrice(np.random.default_rng(3))
    m[3, :3] = m[2, :3] + 1  # 37/40 = 0,925 < PART_MIN
    pairs, _ = d.paires_doublons(ids, m)
    assert (3, 4) not in {(a, b) for a, b, *_ in pairs}


def test_v3_protegee(tmp_path):
    with pytest.raises(SystemExit, match="v2/v3 conservée"):
        d.run(tmp_path / "c.parquet", tmp_path / "s.parquet", d.PROC / "doublons_k3_v3.parquet")
