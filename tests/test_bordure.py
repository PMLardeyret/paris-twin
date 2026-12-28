"""pipeline.bordure (S2, tâche 2.2) : rôles topologiques, entrée observée par série, séries."""

import datetime as dt

import polars as pl
import pytest

from pipeline import bordure as bd


def _net():
    # 0 -> 1 -> 2 -> 3 -> 6 ; branche parallèle 1 -> 4 -> 6 ; 5 -> 1 (affluent extérieur).
    return pl.DataFrame(
        {
            "edge_id": [10, 11, 12, 13, 14, 15, 16],
            "u": [0, 1, 2, 1, 5, 3, 4],
            "v": [1, 2, 3, 4, 1, 6, 6],
        }
    )


def test_roles_topologiques():
    r = bd.roles(_net(), {11, 12, 13})
    assert r == {11: "entree", 12: "sortie", 13: "entree_sortie"}
    # Une impasse (aucun successeur) n'est pas une sortie.
    assert bd.roles(_net(), {10, 11, 12, 13, 14, 15, 16})[15] == "interieur"


def _se(rows):
    base = {"kind": "permanent", "k3_groupe": None, "k3_role": None}
    base |= {"k3_exclu": False, "usable_v1": True}
    return pl.DataFrame([{**base, **r} for r in rows])


def _sect():
    return pl.DataFrame({"edge_id": [11, 12, 13], "role": ["entree", "sortie", "entree_sortie"]})


def test_entree_observee_branche_principale():
    # Station 7 sur 11, 12 (chaîne) et 13 (arc parallèle isolé) : 11 et 13 sont des entrées,
    # la chaîne la plus longue part de 11.
    se = _se([{"iu_ac": 7, "edge_id": e, "usable": True} for e in (11, 12, 13)])
    d = bd.entrees_observees(se, _sect(), {7}, _net())
    assert d["edge_id"].to_list() == [11]
    assert d["arc_source"].to_list() == ["representant"]
    assert d["entrees_candidates"].to_list() == [2]


def test_arc_d_un_doublon_k3_reste_a_priori():
    # ADR-002 (refus S2 v1, B2) : la série 7 n'est posée que sur l'arc du représentant (12, pas une
    # entrée) ; l'entrée 11, portée par le doublon 8, reste a priori.
    se = _se(
        [
            {"iu_ac": 7, "edge_id": 12, "usable": True, "k3_groupe": 7, "k3_role": "representant"},
            {
                "iu_ac": 8,
                "edge_id": 11,
                "usable": False,
                "k3_exclu": True,
                "k3_groupe": 7,
                "k3_role": "doublon",
            },
        ]
    )
    d = bd.entrees_observees(se, _sect(), {7, 8}, _net())
    assert d.height == 0
    # Représentant sur l'entrée 11 : observée.
    se = se.with_columns(edge_id=pl.Series([11, 12], dtype=pl.Int64))
    d = bd.entrees_observees(se, _sect(), {7, 8}, _net())
    assert d.select("edge_id", "iu_ac", "arc_source").rows() == [(11, 7, "representant")]


def test_refus_somme_par_arc_et_representant_absent():
    se = _se(
        [
            {"iu_ac": 7, "edge_id": 11, "usable": True},
            {"iu_ac": 9, "edge_id": 11, "usable": True},
        ]
    )
    with pytest.raises(ValueError, match="même arête"):
        bd.entrees_observees(se, _sect(), {7, 9}, _net())
    se = _se([{"iu_ac": 7, "edge_id": 11, "usable": False, "k3_exclu": True}])
    with pytest.raises(ValueError, match="représentant"):
        bd.entrees_observees(se, _sect(), {7}, _net())


def test_serie_moyenne_jours_retenus(tmp_path):
    j1, j2, j3 = dt.date(2025, 1, 7), dt.date(2025, 1, 8), dt.date(2025, 1, 9)
    t = [dt.datetime.combine(j, dt.time(8)) for j in (j1, j2, j3)]
    c = pl.DataFrame(
        {
            "iu_ac": pl.Series([7, 7, 7], dtype=pl.Int32),
            "t_start_local": t,
            "q": pl.Series([100.0, 200.0, 9999.0], dtype=pl.Float32),
            "usable": [True, True, True],
        }
    )
    p = tmp_path / "counts.parquet"
    c.write_parquet(p)
    s = bd.serie_bordure(p, [7], [j1, j2])
    assert s.select("iu_ac", "hour", "q", "n").row(0) == (7, 8, 150.0, 2)
