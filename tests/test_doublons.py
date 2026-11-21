"""Tests de pipeline.doublons sur un échantillon synthétique (aucun split réel lu)."""

import datetime as dt

import numpy as np
import polars as pl

from pipeline import doublons as d
from pipeline import matching

N_H = 600


def counts():
    t0 = dt.datetime(2025, 3, 4, 0)
    rows = []
    for h in range(N_H):
        t = t0 + dt.timedelta(hours=h)
        base = 100 + 7 * (h % 50)
        # 10, 11 identiques ; 12 = 10 sauf 3 heures manquantes (empreinte exacte la rate) ;
        # 13 diffère (+1 partout) ; 20, 21 identiques ; 40 à q < 50 (ignorée)
        for s, q in [(10, base), (11, base), (12, base), (13, base + 1), (20, base + 3),
                     (21, base + 3), (40, 10 + h % 3)]:  # fmt: skip
            if s == 12 and h < 3:
                continue
            rows.append({"iu_ac": s, "t_start_local": t, "t_start_utc": t, "q": float(q),
                         "usable": True})  # fmt: skip
        rows.append(
            {
                "iu_ac": 50,
                "t_start_local": t,
                "t_start_utc": t,
                "q": None,
                "usable": True,
            }
        )
        rows.append(
            {
                "iu_ac": 51,
                "t_start_local": t,
                "t_start_utc": t,
                "q": 5.0,
                "usable": False,
            }
        )
    return pl.DataFrame(rows).with_columns(pl.col("iu_ac").cast(pl.Int32))


DAYS = [dt.date(2025, 3, 4) + dt.timedelta(days=i) for i in range(26)]


def test_paires_et_groupes_heures_manquantes():
    ids, mat = d.series_matrix(counts(), DAYS)
    assert 50 not in ids and 51 not in ids  # q nul ou non usable écartés
    pairs = d.duplicate_pairs(ids, mat)
    got = {(a, b) for a, b, _, _ in pairs}
    assert (10, 11) in got and (10, 12) in got and (11, 12) in got and (20, 21) in got
    assert not any(13 in p or 40 in p for p in got)
    grp = d.components(pairs)
    assert grp[12] == 10 and grp[11] == 10 and grp[21] == 20
    assert 13 not in grp


def test_series_matrix_station_filtre():
    ids, mat = d.series_matrix(counts(), DAYS, stations={10, 20})
    assert ids == [10, 20] and mat.shape[0] == 2 and not np.isnan(mat).any()


def test_seuil_heures_minimales():
    ids, mat = d.series_matrix(counts(), DAYS[:1])  # 24 h seulement
    assert d.duplicate_pairs(ids, mat) == []


def test_representant_et_candidats():
    grp = {10: 10, 11: 10, 12: 10, 20: 20, 21: 20, 30: 30, 31: 30}
    status = {10: "ambiguous", 11: "matched", 12: "matched", 20: "matched", 21: "matched",
              30: "matched", 31: "matched"}  # fmt: skip
    t = d.build_table(grp, {s: 600 for s in grp}, {10, 11, 12, 30}, status, observe={21, 31})
    # groupe 10 : 3 membres de calage, représentant 11 (matched avant ambiguous, plus petit)
    assert t.filter(pl.col("representant"))["iu_ac"].to_list() == [11, 30]
    assert t.filter(pl.col("observe_calage"))["iu_ac"].to_list() == [11, 30]
    # groupe 20 sans station de calage : ignoré
    assert 20 not in t["iu_ac"].to_list() and 21 not in t["iu_ac"].to_list()
    # groupe mixte {30 calage, 31 hors calage observe} : 31 non indépendant
    x = t.filter(pl.col("iu_ac") == 31).row(0, named=True)
    assert x["observe_ecart"] is False and x["candidat_ecart"] and not x["observe_calage"]


def test_determinisme():
    grp = {10: 10, 11: 10}
    a = d.build_table(grp, {}, {10, 11}, {}, set())
    b = d.build_table(dict(reversed(list(grp.items()))), {}, {10, 11}, {}, set())
    assert a.equals(b)


def test_station_status_observe():
    s = pl.DataFrame(
        {
            "kind": ["permanent"] * 4 + ["multimodal"],
            "iu_ac": [1, 1, 2, 3, None],
            "status": ["unmatched", "matched", "ambiguous", "unmatched", "matched"],
            "usable": [True, True, True, False, True],
            "observe": [False, True, False, True, True],
        },
        schema_overrides={"iu_ac": pl.Int64},
    )
    status, observe = matching.station_status_observe(s)
    assert status == {1: "matched", 2: "ambiguous", 3: "unmatched"}
    assert observe == {1}
