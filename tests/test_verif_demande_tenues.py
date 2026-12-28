"""tools/verif_demande_tenues.py : contrôles et brouillage sur un échantillon synthétique."""

import datetime as dt
import importlib.util
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("vdt", ROOT / "tools" / "verif_demande_tenues.py")
vdt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vdt)

J1, J2 = dt.date(2025, 1, 8), dt.date(2025, 1, 9)


def _controle(stations, jours):
    groupes = {2: 2, 3: 2, 4: 4, 5: 4}
    return vdt.controles(set(stations), set(jours), {J1}, {3}, {9}, groupes)


def test_conforme():
    assert _controle({1, 4}, {J1}) == []


def test_chaque_fuite_est_detectee():
    assert "tenue(s)" in _controle({3}, {J1})[0]
    assert "hors score" in _controle({9}, {J1})[0]
    assert "jumelle" in _controle({2}, {J1})[0]
    assert "en double" in _controle({4, 5}, {J1})[0]
    assert "hors calage" in _controle({1}, {J1, J2})[0]
    assert "vide" in _controle(set(), {J1})[0]


def test_brouillage_vise_le_complement():
    t = [dt.datetime(2025, 1, 8, 8), dt.datetime(2025, 1, 8, 8), dt.datetime(2025, 1, 9, 8)]
    c = pl.DataFrame({"iu_ac": [1, 2, 1], "t_start_local": t, "q": [10.0, 10.0, 10.0]})
    hors = vdt.brouiller(c, {1}, {J1})["q"].to_list()
    assert hors[0] == 10.0 and hors[1] != 10.0 and hors[2] != 10.0
    temoin = vdt.brouiller(c, {1}, {J1}, utilisees=True)["q"].to_list()
    assert temoin[0] != 10.0 and temoin[1:] == [10.0, 10.0]
