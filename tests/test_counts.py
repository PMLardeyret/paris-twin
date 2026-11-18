"""Tests de pipeline.counts : cas limites réels (changements d'heure 2025, barre, doublons)."""

import shutil
import subprocess
import sys
from datetime import datetime

import polars as pl
import pytest

from pipeline import counts

COLS = ["iu_ac", "t_1h", "q", "k", "etat_trafic", "etat_barre"]


def frame(rows):
    return pl.DataFrame(rows, schema=counts.SCHEMA, orient="row")[COLS] if rows else None


def row(iu, t, q=100.0, k=5.0, et=1, eb=0):
    return (iu, t, q, k, et, eb)


def run(rows):
    df, stats = counts.clean(frame(rows))
    return df, stats


def test_label_is_end_of_period_winter():
    # 2025-01-01 01:00 (fin) = période 00:00-01:00 locale = 23:00 UTC la veille
    df, _ = run([row(1, "2025-01-01 01:00:00")])
    assert df["t_start_local"][0] == datetime(2025, 1, 1, 0, 0)
    assert df["t_start_utc"][0].replace(tzinfo=None) == datetime(2024, 12, 31, 23, 0)


def test_label_summer_offset():
    df, _ = run([row(1, "2025-07-01 09:00:00")])
    assert df["t_start_local"][0] == datetime(2025, 7, 1, 8, 0)
    assert df["t_start_utc"][0].replace(tzinfo=None) == datetime(2025, 7, 1, 6, 0)


def test_year_end_label_midnight_belongs_to_last_hour_of_year():
    df, _ = run([row(1, "2026-01-01 00:00:00")])
    assert df["t_start_local"][0] == datetime(2025, 12, 31, 23, 0)


def test_spring_nonexistent_label_dropped_and_counted():
    # 2025-03-30 02:00 n'existe pas en heure murale
    df, st = run([row(1, "2025-03-30 02:00:00"), row(1, "2025-03-30 04:00:00")])
    assert st["dst_nonexistent_dropped"] == 1
    assert df.height == 1
    assert df["t_start_local"][0] == datetime(2025, 3, 30, 3, 0)


def test_autumn_ambiguous_label_flagged_not_usable_first_occurrence():
    # journée de 23 étiquettes (>= 20 h) : seul le drapeau d'ambiguïté peut rendre 02:00 inutilisable
    df, st = run([row(1, f"2025-10-26 {h:02d}:00:00") for h in range(1, 24)])
    assert not df["flag_incomplete_day"].any()
    assert df["usable"].sum() == df.height - 1
    amb = df.filter(pl.col("flag_dst_ambiguous"))
    assert st["dst_ambiguous_rows"] == 1 and amb.height == 1
    # 1re occurrence : fin 02:00 CEST = 00:00 UTC, début 23:00 UTC la veille
    assert amb["t_start_utc"][0].replace(tzinfo=None) == datetime(2025, 10, 25, 23, 0)
    assert not amb["usable"][0]
    # étiquette 03:00 (CET) : non ambiguë, début 01:00 UTC
    nxt = df.filter(
        pl.col("t_start_utc") == datetime(2025, 10, 26, 1, 0, tzinfo=amb["t_start_utc"][0].tzinfo)
    )
    assert nxt.height == 1 and not nxt["flag_dst_ambiguous"][0] and nxt["usable"][0]


def test_empty_rows_dropped_but_q_or_k_alone_kept():
    rows = [
        row(1, "2025-01-01 01:00:00", q=None, k=None),
        row(1, "2025-01-01 02:00:00", q=None, k=12.0),  # station d'occupation seule
        row(1, "2025-01-01 03:00:00", q=50.0, k=None),
    ]
    df, st = run(rows)
    assert st["empty_dropped"] == 1 and df.height == 2


def test_exact_duplicates_removed_conflicts_dropped():
    rows = [
        row(1, "2025-01-01 01:00:00"),
        row(1, "2025-01-01 01:00:00"),  # exact
        row(2, "2025-01-01 01:00:00", q=10.0),
        row(2, "2025-01-01 01:00:00", q=99.0),  # conflit
    ]
    df, st = run(rows)
    assert st["exact_duplicates"] == 1
    assert st["conflicting_keys"] == 1 and st["conflicting_rows_dropped"] == 2
    assert df["iu_ac"].to_list() == [1]


def test_barre_codes():
    rows = [
        row(1, "2025-01-01 01:00:00", eb=2),
        row(1, "2025-01-01 02:00:00", eb=3),
        row(1, "2025-01-01 03:00:00", eb=0),
    ]
    df, _ = run(rows)
    df = df.sort("t_start_utc")
    assert df["flag_barre"].to_list() == [True, False, False]
    assert df["flag_barre3"].to_list() == [False, True, False]


def test_incomplete_day_threshold_is_20_hours_inclusive():
    d19 = [row(1, f"2025-02-04 {h:02d}:00:00") for h in range(1, 20)]  # 19 h
    d20 = [row(2, f"2025-02-04 {h:02d}:00:00") for h in range(1, 21)]  # 20 h
    df, st = run(d19 + d20)
    assert df.filter(pl.col("iu_ac") == 1)["flag_incomplete_day"].all()
    assert not df.filter(pl.col("iu_ac") == 2)["flag_incomplete_day"].any()
    assert st["usable_rows"] == 20


def test_day_is_local_not_utc():
    # 20 h locales couvrant 00:00-20:00 du 2025-07-01 (UTC+2) : un jour local complet
    rows = [row(1, f"2025-07-01 {h:02d}:00:00") for h in range(1, 21)]
    df, _ = run(rows)
    assert not df["flag_incomplete_day"].any()


def test_usable_combines_flags_barre3_kept():
    rows = [row(1, f"2025-02-04 {h:02d}:00:00", eb=3) for h in range(1, 21)]
    df, st = run(rows)
    assert df["usable"].all() and st["barre3_rows"] == 20


def test_output_sorted_and_schema():
    df, _ = run([row(2, "2025-01-01 03:00:00"), row(1, "2025-01-01 02:00:00")])
    assert df.columns == [
        "iu_ac", "t_start_utc", "t_start_local", "q", "k", "etat_trafic", "etat_barre",
        "flag_dst_ambiguous", "flag_barre", "flag_barre3", "flag_incomplete_day", "usable",
    ]  # fmt: skip
    assert df["iu_ac"].to_list() == [1, 2]


def test_member_name_validated():
    with pytest.raises(ValueError):
        counts.read_member(counts.RAW_DIR / "x.zip", "../evil.txt")


@pytest.mark.skipif(shutil.which("unzip") is None, reason="unzip absent")
def test_read_member_real_format_with_quoted_pline(tmp_path):
    """Format réel : champ `dessin` entre guillemets doublés, q décimal, k vide."""
    name = "trafic_capteurs_2025_W00_20250101_20250108.txt"
    content = (
        "iu_ac;libelle;iu_nd_amont;libelle_nd_amont;iu_nd_aval;libelle_nd_aval;t_1h;q;k;"
        "etat_trafic;etat_barre;dessin\n"
        "799;Bd_Kellermann;460;A;459;B;2025-01-01 01:00:00;127.0;;0;3;"
        '"""<PLINE COURBE=""""1""""><PT X=""""601352"""" Y=""""124511""""/></PLINE>"""\n'
        "800;Bd_X;1;A;2;B;2025-01-01 01:00:00;;4.5;1;0;\n"
    )
    (tmp_path / name).write_text(content, encoding="utf-8")
    zp = tmp_path / "z.zip"
    subprocess.run(
        [sys.executable, "-c", "import zipfile,sys;zipfile.ZipFile(sys.argv[1],'w').write(sys.argv[2],sys.argv[3])",
         str(zp), str(tmp_path / name), name],
        check=True,
    )  # fmt: skip
    df = counts.read_member(zp, name)
    assert df.shape == (2, 6)
    assert df["q"].to_list() == [127.0, None]
    assert df["k"].to_list() == [None, 4.5]
    assert df["etat_barre"].to_list() == [3, 0]


@pytest.mark.skipif(shutil.which("unzip") is None, reason="unzip absent")
def test_main_end_to_end_on_small_zip(tmp_path):
    name = "trafic_capteurs_2025_W00_20250101_20250108.txt"
    header = "iu_ac;libelle;iu_nd_amont;libelle_nd_amont;iu_nd_aval;libelle_nd_aval;t_1h;q;k;"
    lines = [header + "etat_trafic;etat_barre;dessin"]
    for h in range(1, 24):
        lines.append(f"799;B;1;A;2;B;2025-01-01 {h:02d}:00:00;10.0;3.0;0;3;")
    lines.append("799;B;1;A;2;B;2025-01-01 05:00:00;10.0;3.0;0;3;")  # doublon exact
    (tmp_path / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    raw = tmp_path / "raw"
    raw.mkdir()
    zipfile_cmd = (
        "import zipfile,sys;zipfile.ZipFile(sys.argv[1],'w').write(sys.argv[2],sys.argv[3])"
    )
    subprocess.run(
        [
            sys.executable,
            "-c",
            zipfile_cmd,
            str(raw / "opendata_txt_2025.zip"),
            str(tmp_path / name),
            name,
        ],
        check=True,
    )
    out = tmp_path / "out"
    assert counts.main(["--years", "2025", "--raw", str(raw), "--out", str(out)]) == 0
    df = pl.read_parquet(out / "counts.parquet")
    assert df.height == 23 and df["usable"].all()  # 23 h >= 20 h
    assert (out / "counts_stats.json").exists()
