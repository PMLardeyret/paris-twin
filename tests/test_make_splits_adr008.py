"""tools/make_splits_adr008.py et tools/verif_splits_adr008.py : règle A sur données synthétiques.

Aucun test ne lit data/splits.json (conftest : garde-fou pointé sur un fichier absent).
"""

import importlib.util
import json
from pathlib import Path

import numpy as np
import polars as pl
import pytest

from pipeline import splits_guard as sg

ROOT = Path(__file__).resolve().parents[1]


def _charge(nom: str, fichier: str):
    spec = importlib.util.spec_from_file_location(nom, ROOT / "tools" / fichier)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ma = _charge("make_splits_adr008", "make_splits_adr008.py")
va = _charge("verif_splits_adr008", "verif_splits_adr008.py")
X0, Y0 = ma.X0, ma.Y0


def _t(lignes):
    """lignes : (iu_ac, edge_id, u, v, mx, my, entree)."""
    cols = ["iu_ac", "edge_id", "u", "v", "mx", "my", "entree"]
    return pl.DataFrame([dict(zip(cols, r, strict=True)) for r in lignes]).with_columns(
        pl.col("mx").cast(pl.Float64), pl.col("my").cast(pl.Float64)
    )


# E : entrée dans la fenêtre ; E2 : entrée hors fenêtre (point dehors) ; K : K3 avec E, loin ;
# C : 100 m de E ; D : 150 m de C mais 250 m de E (même groupe que C, donc calage) ;
# F : 600 m de E, seul -> tenue ; G : hors fenêtre, ni entrée -> hors secteur.
LIGNES = [
    (1, 10, 100, 101, X0 + 50, Y0 + 700, True),
    (2, 20, 200, 201, X0 - 30, Y0 + 300, True),
    (3, 30, 300, 301, X0 + 1200, Y0 + 1200, False),
    (4, 40, 400, 401, X0 + 150, Y0 + 700, False),
    (5, 50, 500, 501, X0 + 300, Y0 + 700, False),
    (6, 60, 600, 601, X0 + 650, Y0 + 700, False),
    (7, 70, 700, 701, X0 - 500, Y0 - 500, False),
]
K3 = [(1, 3)]


def test_roles_regle_a():
    r = ma.roles_secteur(_t(LIGNES), K3)
    assert r["fenetre"] == {1, 3, 4, 5, 6}
    assert r["entree"] == {1, 2} and r["entree_dans_fenetre"] == {1}
    assert r["k3_bordure"] == {3} and r["bordure"] == {1, 2, 3}
    assert r["tenue"] == {6}
    assert r["calage"] == {4, 5}
    assert 7 not in r["calage"] | r["bordure"] | r["tenue"]


def test_groupe_200m_rattache_au_plus_proche():
    # D (5) est à 250 m de l'entrée mais à 150 m de C (4) : son groupe est à 100 m, donc calage.
    r = ma.roles_secteur(_t(LIGNES), K3)
    assert 5 in r["calage"] and 5 not in r["tenue"]
    sans_c = [x for x in LIGNES if x[0] != 4]
    r2 = ma.roles_secteur(_t(sans_c), K3)
    assert 5 in r2["tenue"]


def test_aretes_entree():
    net = pl.DataFrame(
        {
            "edge_id": [1, 2, 3],
            "u": [1, 2, 3],
            "v": [2, 3, 4],
            "geom_xy": [
                json.dumps([[X0 - 10, Y0 + 10], [X0 + 10, Y0 + 10]]),  # entre
                json.dumps([[X0 + 10, Y0 + 10], [X0 - 10, Y0 + 10]]),  # sort
                json.dumps([[X0 + 10, Y0 + 10], [X0 + 20, Y0 + 10]]),  # intérieure
            ],
        }
    )
    a = ma.aretes(net)
    assert a["entree"].to_list() == [True, False, False]
    assert a["mx"].to_list()[0] == pytest.approx(X0)


def _ancien():
    return {
        "jours": {"calage": ["2025-01-07"], "validation": ["2025-01-08"], "reserve": []},
        "statut": "x",
        "stations": {
            "plis": {"1": [1, 2, 7], "2": [3, 4, 5, 6], "3": [8]},
            "plis_tenus_a_l_ecart": [2],
            "n_plis": 3,
            "n_stations_tenues_a_l_ecart": 4,
        },
    }


def test_nouveau_split_et_garde_fou(tmp_path, monkeypatch):
    r = ma.roles_secteur(_t(LIGNES), K3)
    an = _ancien()
    prop = ma.nouveau_split(an, r, {"x": 1})
    assert an["stations"]["plis"]["1"] == [1, 2, 7]  # l'ancien n'est pas modifié
    p = prop["stations"]["plis"]
    assert p["1"] == [7] and p["2"] == [] and p["3"] == [8]
    assert p["11"] == [4, 5] and p["12"] == [1, 2, 3] and p["13"] == [6]
    assert prop["jours"] == an["jours"]
    assert prop["stations"]["plis_tenus_a_l_ecart"] == [2, 13, 14]
    assert p["14"] == [] and prop["stations"]["plis_hors_score"] == [14]
    assert prop["stations"]["n_stations_tenues_a_l_ecart"] == 1
    assert prop["stations"]["n_stations_hors_score"] == 0
    assert prop["provenance_adr008"] == {"x": 1}
    f = tmp_path / "p.json"
    monkeypatch.setattr(ma, "INTERDITS", (tmp_path / "splits.json", tmp_path / "params.toml"))
    ma.ecrire(prop, f)
    _jours, vis = sg.calage_scope(f)
    assert vis == {1, 2, 3, 4, 5, 7, 8}  # bordure lisible (entrées), tenue exclue
    assert ma.transitions(an, prop) == {
        "visible->visible": 4,
        "tenue->visible": 3,
        "tenue->tenue": 1,
    }


def test_option_a_hors_score(tmp_path, monkeypatch):
    # 9 : ancienne tenue hors secteur (pli 2) retirée du score -> pli 14, toujours invisible
    r = ma.roles_secteur(_t(LIGNES), K3)
    an = _ancien()
    an["stations"]["plis"]["2"].append(9)
    prop = ma.nouveau_split(an, r, {}, {9})
    p, st = prop["stations"]["plis"], prop["stations"]
    assert p["2"] == [] and p["14"] == [9] and p["13"] == [6]
    assert st["plis_tenus_a_l_ecart"] == [2, 13, 14] and st["plis_hors_score"] == [14]
    assert st["n_stations_tenues_a_l_ecart"] == 2 and st["n_stations_hors_score"] == 1
    monkeypatch.setattr(ma, "INTERDITS", (tmp_path / "splits.json", tmp_path / "params.toml"))
    f = tmp_path / "p.json"
    ma.ecrire(prop, f)
    assert 9 not in sg.calage_scope(f)[1]  # invisible au calage
    assert ma.transitions(an, prop)["tenue->hors_score"] == 1
    assert va.tenues_visibles(prop) == ({6}, {1, 2, 3, 4, 5, 7, 8})  # ni tenue notée ni visible
    assert va.hors_score(prop) == {9}
    with pytest.raises(ValueError):  # station visible dans l'ancien fichier
        ma.nouveau_split(an, r, {}, {8})
    with pytest.raises(ValueError):  # station du secteur
        ma.nouveau_split(an, r, {}, {6})


def test_r047_tenue_deja_vue_rendue_au_calage():
    r = ma.roles_secteur(_t(LIGNES), K3)
    assert r["tenue"] == {6}
    r2 = ma.appliquer_r047(r, {6, 7, 8})  # 6 était visible : rendue au calage
    assert (
        r2["tenue"] == set() and r2["calage"] == {4, 5, 6} and r2["r047_rendues_au_calage"] == {6}
    )
    assert r["tenue"] == {6}  # rôles d'origine non modifiés
    r3 = ma.appliquer_r047(r, {7, 8})  # 6 jamais vue : reste tenue
    assert r3["tenue"] == {6} and r3["calage"] == {4, 5}


def test_controle_interne_distingue_fuites_heritees():
    # hors fenêtre : 8 visible, 9 tenue à 50 m (fuite héritée). Dans la fenêtre : 10 visible
    # (pli 3) à 50 m de 6 ; 6 visible dans l'ancien fichier.
    t = _t(
        [
            *LIGNES,
            (8, 80, 800, 801, X0 - 800, Y0 - 800, False),
            (9, 90, 900, 901, X0 - 800, Y0 - 750, False),
        ]
    )
    an = _ancien()
    an["stations"]["plis"]["2"].remove(6)
    an["stations"]["plis"]["3"].append(6)
    an["stations"]["plis"]["2"].append(9)
    regle_a = ma.roles_secteur(t, K3)
    assert regle_a["tenue"] == {6}
    t2 = pl.concat([t, _t([(10, 100, 1000, 1001, X0 - 30, Y0 + 1200, False)])])
    an["stations"]["plis"]["3"].append(10)
    # sans R-047 : 6 tenue près de 10 visible = fuite créée ; avec R-047 : seule l'héritée reste
    c = ma.controle_interne(ma.nouveau_split(an, regle_a, {}), t2, K3, ancien=an)
    assert c["paires_200m_absentes_de_l_ancien"] == 0  # 10 est à > 200 m de 6 : contrôle témoin
    t3 = pl.concat([t, _t([(10, 100, 1000, 1001, X0 + 650, Y0 + 750, False)])])
    c = ma.controle_interne(ma.nouveau_split(an, regle_a, {}), t3, K3, ancien=an)
    assert c["paires_200m_absentes_de_l_ancien"] == 1
    r = ma.appliquer_r047(regle_a, {1, 2, 6, 7, 8, 10})
    c = ma.controle_interne(ma.nouveau_split(an, r, {}), t3, K3, ancien=an)
    assert c["paires_200m_tenue_visible"] == 1 and c["paires_200m_absentes_de_l_ancien"] == 0


def _base(lignes):
    """lignes : (iu_ac, edge_id, u, v, x mi-longueur, y, x moyenne des sommets, y)."""
    cols = ["iu_ac", "edge_id", "u", "v", "ml_x", "ml_y", "ms_x", "ms_y"]
    return pl.DataFrame([dict(zip(cols, r, strict=True)) for r in lignes]).with_columns(
        pl.col(cols[4:]).cast(pl.Float64)
    )


def test_premier_anneau_sans_chaine():
    # cible 1 en (0, 0). 10 : 150 m ; 11 : 150 m en moyenne des sommets seulement ; 12 : arête
    # inverse ; 13 : K3 ; 14 : 150 m de 10 mais 350 m de 1 (chaîne, non retenue) ; 15 : 250 m.
    b = _base(
        [
            (1, 1, 1, 2, 0, 0, 0, 0),
            (10, 10, 10, 11, 150, 0, 150, 0),
            (11, 11, 20, 21, 300, 0, 0, 150),
            (12, 12, 2, 1, 5000, 0, 5000, 0),
            (13, 13, 30, 31, 9000, 0, 9000, 0),
            (14, 14, 40, 41, 350, 0, 350, 0),
            (15, 15, 50, 51, 0, -250, 0, -250),
        ]
    )
    cand = {10, 11, 12, 13, 14, 15}
    assert ma.premier_anneau([b], cand, {1}, [(13, 1)]) == {10, 11, 12, 13}
    # une seconde base peut seule porter le lien (ici 15 rapproché à 100 m)
    b2 = _base([(1, 1, 1, 2, 0, 0, 0, 0), (15, 15, 50, 51, 0, -100, 0, -100)])
    assert 15 in ma.premier_anneau([b, b2], cand, {1}, [])
    bv = b.rename({"ml_x": "x_ml", "ml_y": "y_ml", "ms_x": "x_ms", "ms_y": "y_ms"})
    assert va.liees([bv], None, cand, {1}, 200.0, k3=[(13, 1)]) == {10, 11, 12, 13}
    assert ma.milieu_longueur(np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 10.0]])) == (10.0, 0.0)
    assert ma.milieu_longueur(np.array([[3.0, 4.0], [3.0, 4.0]])) == (3.0, 4.0)


def test_station_du_secteur_hors_plis_refusee():
    r = ma.roles_secteur(_t(LIGNES), K3)
    an = _ancien()
    an["stations"]["plis"]["2"].remove(6)
    with pytest.raises(ValueError):
        ma.nouveau_split(an, r, {})


def test_ecrire_refuse_les_fichiers_de_pm(tmp_path, monkeypatch):
    interdits = (tmp_path / "data" / "splits.json", tmp_path / "data" / "params.toml")
    monkeypatch.setattr(ma, "INTERDITS", interdits)
    for cible in interdits:
        with pytest.raises(SystemExit):
            ma.ecrire({}, cible)
        assert not cible.exists()
    a = ma.ecrire({"a": 1}, tmp_path / "data" / "autre.json")
    assert a == ma.ecrire({"a": 1}, tmp_path / "data" / "autre.json")  # déterministe


def test_controle_interne_detecte_une_fuite():
    t = _t(LIGNES)
    prop = ma.nouveau_split(_ancien(), ma.roles_secteur(t, K3), {})
    c = ma.controle_interne(prop, t, K3)
    assert c["paires_200m_tenue_visible"] == 0 and c["paires_k3_tenue_visible"] == 0
    # station 8 (pli 3, visible) posée à 50 m de la tenue 6, et K3 entre 6 et 7
    t2 = pl.concat([t, _t([(8, 80, 800, 801, X0 + 700, Y0 + 700, False)])])
    c2 = ma.controle_interne(prop, t2, K3 + [(6, 7)])
    assert c2["paires_200m_tenue_visible"] == 1
    assert c2["paires_k3_tenue_visible"] == 1 and c2["paires_k3_tenue_usable_v2"] == 1


def test_verif_mi_longueur_et_fuites():
    assert va.mi_longueur(np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 10.0]])) == (10.0, 0.0)
    assert va.mi_longueur(np.array([[3.0, 4.0], [3.0, 4.0]])) == (3.0, 4.0)
    tab = pl.DataFrame(
        {
            "iu_ac": [1, 2, 3],
            "edge_id": [10, 20, 30],
            "u": [1, 2, 5],
            "v": [2, 1, 6],
            "x_ml": [0.0, 0.0, 1000.0],
            "y_ml": [0.0, 150.0, 0.0],
            "x_ms": [0.0, 0.0, 1000.0],
            "y_ms": [0.0, 150.0, 0.0],
        }
    )
    f = va.fuites(tab, {1}, {2, 3}, 200.0)
    assert f["paires_200m_mi_longueur"] == 1 and f["aretes_inverses"] == 1
    f = va.fuites(tab, {3}, {1, 2}, 200.0)
    assert f["paires_200m_mi_longueur"] == 0 and f["aretes_inverses"] == 0
    s = {"stations": {"plis": {"1": [1], "13": [3]}, "plis_tenus_a_l_ecart": [13]}}
    assert va.tenues_visibles(s) == ({3}, {1})
