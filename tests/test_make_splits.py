"""Script de proposition de splits (tools/make_splits.py) : disjonction, cibles, déterminisme."""

import datetime as dt
import importlib.util
import json
from collections import Counter
from pathlib import Path

import numpy as np
import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("make_splits", ROOT / "tools" / "make_splits.py")
ms = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ms)


def _jours():
    return ms.jours_retenus(2025)


def test_cibles_60_20_20():
    assert ms.cibles(104) == {"calage": 62, "validation": 21, "reserve": 21}
    assert ms.cibles(100) == {"calage": 60, "validation": 20, "reserve": 20}
    for n in range(5, 200):
        c = ms.cibles(n)
        assert sum(c.values()) == n and min(c.values()) >= 0


def test_split_jours_disjoint_complet_et_cibles():
    jours = _jours()
    lot = ms.split_jours(jours, np.random.default_rng(1))
    assert set(lot) == set(jours)
    assert Counter(lot.values()) == Counter(ms.cibles(len(jours)))


def test_split_jours_equilibre_semaine():
    jours = _jours()
    lot = ms.split_jours(jours, np.random.default_rng(7))
    for wd in (1, 2, 3):
        n = sum(d.weekday() == wd for d in jours)
        c = Counter(v for d, v in lot.items() if d.weekday() == wd)
        # blocs complets de 5 = 3/1/1 ; le reliquat (< 5 jours) peut s'ajouter
        assert c["calage"] >= 3 * (n // 5) and c["validation"] >= n // 5
        assert c["reserve"] >= n // 5


def test_split_jours_deterministe():
    jours = _jours()
    a = ms.split_jours(jours, np.random.default_rng(3))
    b = ms.split_jours(jours, np.random.default_rng(3))
    c = ms.split_jours(jours, np.random.default_rng(4))
    assert a == b and a != c


def test_strates_et_plis_equilibres():
    stations = list(range(1, 106))
    q = {s: float(s) for s in stations[:-3]}  # 3 stations sans débit
    strate, seuils = ms.strates_stations(stations, q)
    assert len(seuils) == ms.N_QUANTILES - 1
    assert Counter(strate.values())["sans_debit"] == 3
    groupe = {s: s for s in stations}  # aucun lien : groupes singletons
    pli = ms.split_stations(strate, groupe, np.random.default_rng(2))
    assert set(pli) == set(stations)
    tailles = Counter(pli.values())
    assert set(tailles) == set(range(1, ms.N_PLIS + 1))
    assert max(tailles.values()) - min(tailles.values()) <= 1
    for name in set(strate.values()):
        c = Counter(pli[s] for s in stations if strate[s] == name)
        assert max(c.values()) - min(c.get(k, 0) for k in range(1, ms.N_PLIS + 1)) <= 1


def test_groupes_jamais_coupes():
    stations = list(range(1, 61))
    strate = {s: f"Q{s % 4 + 1}" for s in stations}
    groupe = {s: (s - 1) // 3 * 3 + 1 for s in stations}  # 20 groupes de 3
    pli = ms.split_stations(strate, groupe, np.random.default_rng(9))
    for g in set(groupe.values()):
        assert len({pli[s] for s in stations if groupe[s] == g}) == 1
    tailles = Counter(pli.values())
    assert max(tailles.values()) - min(tailles.values()) <= 3


def _reseau_synthetique(tmp_path):
    """24 arêtes à 1 km les unes des autres, sauf : arête 3 = inverse de l'arête 2 ; arête 5 à
    50 m de l'arête 4. Station 100 + i porte l'arête i ; la station 101 porte aussi l'arête 0."""
    nets = []
    for e in range(24):
        x = 1000.0 * e
        u, v = 2 * e, 2 * e + 1
        if e == 3:
            x, u, v = 2000.0, 5, 4
        if e == 5:
            x = 4050.0
        geom = json.dumps([[x, 0.0], [x, 40.0]])
        nets.append((e, u, v, geom))
    pl.DataFrame(nets, schema=["edge_id", "u", "v", "geom_xy"], orient="row").with_columns(
        pl.col("edge_id").cast(pl.Int32)
    ).write_parquet(tmp_path / "network_paris.parquet")
    se = pl.DataFrame(
        {
            "kind": ["permanent"] * 25 + ["multimodal"],
            "iu_ac": list(range(100, 124)) + [101, None],
            "edge_id": list(range(24)) + [0, 7],
            "usable": [True] * 22 + [False, False, True, True],
            "q_group": list(range(24)) + [1, None],
        },
        schema_overrides={"iu_ac": pl.Int64, "q_group": pl.Int32, "edge_id": pl.Int32},
    )
    se.write_parquet(tmp_path / "sensor_edges.parquet")


def _proc_synthetique(tmp_path):
    jours = _jours()[:12]
    _reseau_synthetique(tmp_path)
    rows = []
    for s in range(100, 124):
        for d in jours[1:]:  # le premier jour n'a aucune donnée
            for h in (8, 9):
                t = dt.datetime.combine(d, dt.time(h))
                rows.append((s, t, float(s * 10 + h), True))
    pl.DataFrame(rows, schema=["iu_ac", "t_start_local", "q", "usable"], orient="row").with_columns(
        pl.col("iu_ac").cast(pl.Int32), pl.col("q").cast(pl.Float32)
    ).write_parquet(tmp_path / "counts.parquet")
    return tmp_path, jours


def test_main_idempotent_et_refus_data(tmp_path, monkeypatch):
    proc, _ = _proc_synthetique(tmp_path)
    out = tmp_path / "out" / "p.json"
    ms.main(["--proc", str(proc), "--out", str(out), "--seed", "5"])
    b1 = out.read_bytes()
    ms.main(["--proc", str(proc), "--out", str(out), "--seed", "5"])
    assert out.read_bytes() == b1
    prop = json.loads(b1)
    plis = prop["stations"]["plis"]
    toutes = [s for v in plis.values() for s in v]
    assert sorted(toutes) == list(range(100, 122))  # usables permanentes seulement
    jours = [d for v in prop["jours"].values() for d in v]
    assert len(jours) == len(set(jours)) == len(_jours()) - len(ms.JOURS_EXCLUS)
    assert not {d.isoformat() for d in ms.JOURS_EXCLUS} & set(jours)  # F3 : 2025-05-15 retiré
    assert (out.parent / "p_resume.md").exists()
    pli = {s: k for k, v in plis.items() for s in v}
    assert pli[100] == pli[101] and pli[102] == pli[103] and pli[104] == pli[105]
    assert "usage_quartiles" in prop["stations"] and "regle_groupes" in prop["stations"]
    st = prop["stations"]
    assert st["graine_tirage_plis_ecart"] == ms.SEED_ECART  # G7 : graine consignée
    assert len(st["plis_tenus_a_l_ecart"]) == 2 == ms.N_ECART
    assert st["plis_tenus_a_l_ecart"] == ms.plis_ecart(ms.SEED_ECART)
    tenus = st["plis_tenus_a_l_ecart"]
    assert st["n_stations_tenues_a_l_ecart"] == sum(len(plis[str(k)]) for k in tenus)
    # racine factice : le vrai data/ n'est jamais visé par le test
    monkeypatch.setattr(ms, "ROOT", tmp_path / "depot")
    for cible in ("splits.json", "sous/x.json"):
        with pytest.raises(SystemExit):
            ms.ecrire(prop, tmp_path / "depot" / "data" / cible)
    assert not (tmp_path / "depot").exists()


def test_jours_sans_donnee(tmp_path):
    proc, jours = _proc_synthetique(tmp_path)
    assert ms.jours_sans_donnee(proc, list(range(100, 124)), jours) == [jours[0]]


def test_q_group_duplique_refuse(tmp_path):
    pl.DataFrame(
        {
            "kind": ["permanent"] * 2,
            "iu_ac": [1, 2],
            "edge_id": [1, 2],
            "usable": [True, True],
            "q_group": [7, 7],
        }
    ).write_parquet(tmp_path / "sensor_edges.parquet")
    with pytest.raises(ValueError):
        ms.stations_usables(tmp_path)


def test_ne_lit_jamais_le_fichier_de_splits():
    src = (ROOT / "tools" / "make_splits.py").read_text(encoding="utf-8")
    assert '"splits.json"' not in src  # aucun chemin construit vers le fichier verrouillé


def test_liens_synthetiques(tmp_path):
    _reseau_synthetique(tmp_path)
    lks = ms.liens(tmp_path, ms.aretes_stations(tmp_path))
    assert lks["meme_arete"] == {(100, 101)}
    assert lks["sens_opposes"] == {(102, 103)}
    assert lks["voisines_200m"] == {(100, 101), (102, 103), (104, 105)}
    g = ms.groupes(sorted(range(100, 122)), lks)
    assert g[101] == 100 and g[103] == 102 and g[105] == 104 and g[106] == 106


def test_verifier_detecte_une_fuite(tmp_path):
    _reseau_synthetique(tmp_path)
    lks = ms.liens(tmp_path, ms.aretes_stations(tmp_path))
    stations = list(range(100, 122))
    plis = {str(k): [] for k in range(1, ms.N_PLIS + 1)}
    for i, s in enumerate(stations):
        plis[str(i % ms.N_PLIS + 1)].append(s)  # 100 et 101 dans deux plis : fuite
    prop = {"jours": {"calage": []}, "stations": {"plis": plis}}
    with pytest.raises(AssertionError, match="fuite"):
        ms.verifier(prop, [], stations, lks)


@pytest.mark.skipif(
    not (ms.PROC / "network_paris.parquet").exists(), reason="data/processed absent (CI)"
)
def test_aucune_fuite_sur_les_donnees_reelles():
    ar = ms.aretes_stations(ms.PROC)
    stations = sorted(ar["iu_ac"].unique().to_list())
    lks = ms.liens(ms.PROC, ar)
    pli = ms.split_stations(
        {s: "Q1" for s in stations}, ms.groupes(stations, lks), np.random.default_rng(1)
    )
    f = ms.fuite(pli, lks)
    assert f["stations_voisin_200m_hors_pli"] == 0
    assert all(f[f"{k}_hors_pli"] == 0 for k in ms.LIENS)


def test_jour_exclu_et_note_validation(tmp_path):
    assert dt.date(2025, 5, 15) in ms.jours_retenus(2025)  # exclu ici, pas dans la règle commune
    assert ms.JOURS_EXCLUS == (dt.date(2025, 5, 15),) and ms.RAYON_M == 200.0
    jours = [dt.date(2025, 1, 7), dt.date(2025, 2, 4)]
    lot = {jours[0]: "validation", jours[1]: "calage"}
    assert ms.notes_jours(lot, jours) == ["aucun jour de validation en février"]
    assert ms.notes_jours({jours[0]: "validation", jours[1]: "validation"}, jours) == []


def test_plis_ecart_deterministe_distinct_et_dependant_de_la_graine():
    assert ms.plis_ecart(1) == ms.plis_ecart(1)
    for g in range(50):
        a, b = ms.plis_ecart(g)
        assert 1 <= a < b <= ms.N_PLIS  # sans remise, triés
    assert len({tuple(ms.plis_ecart(g)) for g in range(50)}) > 5
