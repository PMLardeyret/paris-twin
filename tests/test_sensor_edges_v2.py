"""Tests de pipeline.sensor_edges_v2 (échantillon synthétique)."""

import polars as pl
import pytest

from pipeline import sensor_edges_v2 as s2


def sample():
    sens = pl.DataFrame(
        {
            "kind": ["permanent"] * 6 + ["multimodal"],
            "iu_ac": [1, 1, 2, 3, 4, 5, None],
            "edge_id": [10, 11, 12, 13, 14, 15, 16],
            "usable": [True] * 7,
            "usable_sensibilite": [True] * 7,
        },
        schema_overrides={"iu_ac": pl.Int64},
    )
    k3 = pl.DataFrame(
        {
            "iu_ac": [1, 2, 3, 9],
            "groupe": [1, 1, 1, 1],
            "en_calage": [True, True, False, False],
            "representant": [True, False, False, False],
        }
    )
    return sens, k3


def test_appliquer_k3_un_representant_par_groupe():
    sens, k3 = sample()
    out = s2.appliquer_k3(sens, k3)
    assert out.height == sens.height
    assert out["usable"].to_list() == [True, True, False, False, True, True, True]
    assert out["k3_role"].to_list() == [
        "representant", "representant", "doublon_calage", "copie_hors_calage", None, None, None
    ]  # fmt: skip
    assert out["usable_v1"].to_list() == [True] * 7
    # usable_sensibilite suit usable, et usable => usable_sensibilite
    assert out["usable_sensibilite"].to_list() == out["usable"].to_list()
    assert out.filter(pl.col("usable"))["usable_sensibilite"].all()
    assert out["k3_exclu"].sum() == 2
    # le multimodal n'est jamais exclu
    assert out.filter(pl.col("kind") == "multimodal")["usable"].all()


def test_main_refuse_d_ecraser_v1_et_ecrit_v2(tmp_path, capsys):
    sens, k3 = sample()
    sp, kp = tmp_path / "s.parquet", tmp_path / "k.parquet"
    sens.write_parquet(sp)
    k3.write_parquet(kp)
    with pytest.raises(SystemExit):
        s2.main(["--sensors", str(sp), "--k3", str(kp), "--out", str(sp)])
    o = tmp_path / "v2.parquet"
    s2.main(["--sensors", str(sp), "--k3", str(kp), "--out", str(o)])
    assert pl.read_parquet(o)["usable"].sum() == 5
    assert "usable v1 7 v2 5" in capsys.readouterr().out
