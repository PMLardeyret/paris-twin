"""Couches de véhicules : échantillon synthétique de composition, sans données du dépôt."""

import numpy as np
import pytest

from pipeline import demand_couches as dc

ENTETE = "année;site;coordonnées;catégories de véhicules;données;secteur\n"


def _csv(tmp_path):
    lignes = []
    cats = [dc.VP, *[v for vs in dc.CLASSES.values() for v in vs]]
    for site, lon, van, secteur in (
        ("A", 2.30, 10, "Paris-Intra-Muros"),
        ("B", 2.40, 50, "Maréchaux"),
        ("Boulevard Ney", 2.30, 999, "Maréchaux"),
        ("BP", 2.30, 999, "Boulevard Périphérique"),
    ):
        for cat in cats:
            n = 100 if cat == dc.VP else van if cat == "Véhicules Utilitaires" else 1
            lignes.append(f"2022-01-01;{site};48.85, {lon};{cat};{n};{secteur}\n")
        lignes.append(f"2016-01-01;{site};48.85, {lon};{dc.VP};5000;{secteur}\n")
    p = tmp_path / "c.csv"
    p.write_text(ENTETE + "".join(lignes), encoding="utf-8")
    return p


def test_sites_et_ratios(tmp_path):
    s = dc.sites_2022(_csv(tmp_path))
    assert s["site"].to_list() == ["A", "B"]  # ni Ney, ni périphérique, ni 2016
    assert s["bus"].to_list() == [2.0, 2.0]  # bus + cars
    xy = np.array([[s["x"][0], s["y"][0]], [s["x"][1], s["y"][1]]])
    r, sites = dc.ratios_zones(s, xy, k=1)
    assert sites == [["A"], ["B"]]
    assert r[:, 0].tolist() == [0.1, 0.5]  # van / VP
    assert dc.ratios_zones(s, xy, k=2)[0][0, 0] == pytest.approx(0.3)


def test_variante_inconnue():
    with pytest.raises(ValueError):
        dc.melange("autre")


def test_exclusion_rivoli(tmp_path, monkeypatch):
    vus = []
    monkeypatch.setattr(dc, "sites_2022", lambda exclus: vus.append(exclus) or 1 / 0)
    for variante in ("central", "sans_rivoli"):
        with pytest.raises(ZeroDivisionError):
            dc.melange(variante)(None, None, None, None)
    assert "Rue de Rivoli" not in vus[0] and "Rue de Rivoli" in vus[1]
