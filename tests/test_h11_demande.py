"""H11 (tools/h11_demande.py) : structure de la demande sur un echantillon synthetique."""

import datetime as dt
import importlib.util
import json
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("h11", ROOT / "tools" / "h11_demande.py")
h11 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(h11)


def edges():
    # chaine 0 -> 1 -> 2 -> 3 (100 m chacune, aller seulement) + arete peripherique
    return pl.DataFrame(
        {
            "edge_id": [0, 1, 2, 3],
            "u": [0, 1, 2, 5],
            "v": [1, 2, 3, 6],
            "length_m": [100.0, 100.0, 100.0, 50.0],
            "maxspeed_kmh": [50.0] * 4,
            "statut_connexite": ["scc"] * 4,
            "peripherique": [False, False, False, True],
            "geom_xy": [json.dumps([[0, 0], [1, 1]])] * 3 + [json.dumps([[0, 0], [1000, 0]])],
        }
    )


def trips():
    return pl.DataFrame(
        {
            "origin": [0, 0, 1, 0],
            "destination": [3, 2, 3, 3],
            "origin_zone": ["A01", "P03", "P04", "A02"],
            "dest_zone": ["A02", "A01", "P05", "P06"],
            "depart_s": [28800, 28900, 32399, 40000],
        }
    )


def test_classify_et_structure():
    t = h11.classify(trips())
    assert t["type"].to_list() == ["interne", "echange", "transit", "echange"]
    t = t.with_columns(km=pl.Series([0.3, 0.2, 0.2, float("inf")]))
    s = h11.structure(t).sort("type")
    d = {r["type"]: r for r in s.iter_rows(named=True)}
    assert d["interne"]["trajets"] == 1 and d["transit"]["trajets"] == 1
    assert d["echange"]["sans_chemin"] == 1
    assert abs(d["interne"]["part_trajets"] - 0.25) < 1e-12
    assert abs(d["interne"]["part_veh_km"] - 0.3 / 0.7) < 1e-12
    # aucun transit : la ligne existe avec 0 trajet
    z = h11.structure(t.filter(pl.col("type") != "transit"))
    assert z.filter(pl.col("type") == "transit")["trajets"][0] == 0


def test_distances():
    d = h11.distances_m(trips(), edges())
    assert d.tolist() == [300.0, 200.0, 200.0, 300.0]
    t = pl.DataFrame({"origin": [3], "destination": [0]})  # sens interdit : sans chemin
    assert np.isinf(h11.distances_m(t, edges())[0])


def test_par_porte():
    p = h11.par_porte(h11.classify(trips())).sort("zone")
    assert p["zone"].to_list() == ["P03", "P04", "P05", "P06"]
    assert p["entrees"].to_list() == [1, 1, 0, 0] and p["sorties"].to_list() == [0, 0, 1, 1]
    assert p["est"].to_list() == [True, True, False, False]
    assert abs(sum(p["part_entrees"].to_list()) - 1.0) < 1e-12


def test_asymetrie_horaire_et_jour():
    r = h11.asymetrie_horaire(trips()).sort("heure")
    assert r["heure"].to_list() == [8, 11]
    assert r["entrees"].to_list() == [2, 0] and r["sorties"].to_list() == [1, 1]
    assert r["rapport_ent_sor"].to_list()[0] == 2.0
    assert abs(sum(r["profil_entrees"].to_list()) - 1.0) < 1e-12
    j = h11.par_porte_jour(trips()).sort("zone")
    assert j["part_ent"].to_list() == [1.0, 1.0, 0.0, 0.0]


def _portes():
    return pl.DataFrame({"porte_id": [3, 5], "x": [0.0, 90000.0], "y": [0.0, 0.0]})


def _sensors():
    return pl.DataFrame(
        {
            "kind": ["permanent", "permanent", "permanent"],
            "iu_ac": [1, 2, 3],
            "edge_id": [3, 3, 0],
            "usable": [True, False, True],
        }
    )


def _counts():
    t = dt.datetime(2025, 3, 4, 8)
    rows = [{"iu_ac": i, "t_start_local": t, "q": 100.0 * i, "usable": True} for i in (1, 2, 3)]
    return pl.DataFrame(rows)


def test_peripherique_proche():
    days = [dt.date(2025, 3, 4)]
    r = h11.peripherique_proche(_portes(), edges(), _sensors(), _counts(), days, {1, 2, 3})
    assert r["iu_ac"].to_list() == [1] and r["porte"].to_list() == ["P03"]  # P05 trop loin
    assert r["q_moyen_h8"].to_list() == [100.0]
    assert h11.peripherique_proche(_portes(), edges(), _sensors(), _counts(), days, {2}).is_empty()


def test_main_de_bout_en_bout(tmp_path, monkeypatch):
    proc = tmp_path / "proc"
    proc.mkdir()
    edges().write_parquet(proc / "network_paris.parquet")
    _portes().write_parquet(proc / "portes.parquet")
    _sensors().write_parquet(proc / "sensor_edges.parquet")
    _counts().write_parquet(proc / "counts.parquet")
    dem = tmp_path / "d.parquet"
    trips().write_parquet(dem)
    monkeypatch.setattr(h11.splits_guard, "calage_scope", lambda: ({dt.date(2025, 3, 4)}, {1, 3}))
    monkeypatch.setattr(h11.splits_guard, "splits_hash", lambda: "abc")
    out = tmp_path / "out"
    h11.main(["--demand", str(dem), "--proc", str(proc), "--out", str(out)])
    j = json.loads((out / "H11_demande.json").read_text(encoding="utf-8"))
    assert j["etiquette"].startswith("contaminee")
    h8 = {r["type"]: r["trajets"] for r in j["structure_heure"]}
    assert h8 == {"interne": 1, "echange": 1, "transit": 1}  # le trajet de 40 000 s est hors heure
    assert j["structure_jour"][0]["type"] in ("interne", "echange", "transit")
    assert j["peripherique_pres_est"][0]["iu_ac"] == 1 and j["splits_sha256"] == "abc"
    monkeypatch.setattr(h11.splits_guard, "calage_scope", lambda: None)
    h11.main(["--demand", str(dem), "--proc", str(proc), "--out", str(out)])
    assert (
        json.loads((out / "H11_demande.json").read_text(encoding="utf-8"))["peripherique_pres_est"]
        is None
    )
