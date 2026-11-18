"""Nettoyage des comptages routiers permanents (ADR-002) -> data/processed/counts.parquet.

Usage : uv run python -m pipeline.counts [--years 2023 2024 2025]

Règles (ordre d'application, comptées par année dans counts_stats.json) :
1. doublons exacts (iu_ac, t_1h, q, k, etat_trafic, etat_barre) supprimés ; doublons
   conflictuels (même clé, valeurs différentes) : toutes les lignes écartées et comptées ;
2. `t_1h` est l'heure de FIN : étiquette localisée Europe/Paris, puis 1 h absolue retranchée.
   Étiquette inexistante (02:00 du passage à l'heure d'été) : ligne supprimée et comptée.
   Étiquette répétée (02:00 du passage à l'heure d'hiver) : 1re occurrence, `flag_dst_ambiguous` ;
3. lignes vides (q et k nuls) supprimées ;
4. drapeaux : etat_barre == 2 (`flag_barre`, écarté de `usable`), etat_barre == 3
   (`flag_barre3`, gardé : décision D1), journée locale de la station avec < 20 h de mesures
   (`flag_incomplete_day`, décision D3), étiquette ambiguë ;
5. `usable` = aucun drapeau (hors `flag_barre3`).
Les séries copiées (décision D2) sont traitées après appariement, pas ici.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import polars as pl
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw" / "comptages_historique"
OUT_DIR = ROOT / "data" / "processed"

TZ = "Europe/Paris"
MIN_HOURS_PER_DAY = 20  # décision D3 (sensibilité 18/22 h)
BARRE_EXCLUDED = 2  # décision D1
BARRE_FLAG_ONLY = 3  # décision D1
Q_SUSPECT = 8000  # compté, non filtré
MEMBER_RE = re.compile(r"^trafic_capteurs_\d{4}_W\d{2}_\d{8}_\d{8}\.txt$")
MAX_MEMBER_BYTES = 500_000_000
KEEP = ["iu_ac", "t_1h", "q", "k", "etat_trafic", "etat_barre"]
SCHEMA = {
    "iu_ac": pl.Int32,
    "t_1h": pl.String,
    "q": pl.Float32,
    "k": pl.Float32,
    "etat_trafic": pl.Int8,
    "etat_barre": pl.Int8,
}


def _unzip() -> str:
    exe = shutil.which("unzip")
    if exe is None:
        sys.exit("unzip (Info-ZIP) introuvable : requis (zip 2023 en Deflate64).")
    return exe


def list_members(zip_path: Path) -> list[str]:
    out = subprocess.run(
        [_unzip(), "-Z1", "--", str(zip_path)], capture_output=True, check=True, text=True
    ).stdout.split()
    bad = [m for m in out if not MEMBER_RE.match(m)]
    if bad:
        raise ValueError(f"membres inattendus dans {zip_path.name} : {bad[:3]}")
    return sorted(out)


def read_member(zip_path: Path, member: str) -> pl.DataFrame:
    if not MEMBER_RE.match(member):
        raise ValueError(f"nom de membre refusé : {member}")
    data = subprocess.run(
        [_unzip(), "-p", "--", str(zip_path), member], capture_output=True, check=True
    ).stdout
    if len(data) > MAX_MEMBER_BYTES:
        raise ValueError(f"{member} dépasse {MAX_MEMBER_BYTES} octets")
    return pl.read_csv(
        io.BytesIO(data),
        separator=";",
        columns=KEEP,
        schema_overrides=SCHEMA,
        null_values=[""],
    )


def clean(raw: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, int]]:
    """Nettoie les lignes brutes (colonnes KEEP) d'une année ; renvoie (table, statistiques)."""
    stats: dict[str, int] = {"raw_rows": raw.height}

    dedup = raw.unique(maintain_order=True)
    stats["exact_duplicates"] = raw.height - dedup.height
    n_conf = dedup.group_by(["iu_ac", "t_1h"]).len().filter(pl.col("len") > 1)
    stats["conflicting_keys"] = n_conf.height
    if n_conf.height:
        dedup = dedup.join(n_conf.select(["iu_ac", "t_1h"]), on=["iu_ac", "t_1h"], how="anti")
    stats["conflicting_rows_dropped"] = raw.height - stats["exact_duplicates"] - dedup.height

    label = dedup["t_1h"].str.to_datetime("%Y-%m-%d %H:%M:%S")
    earliest = label.dt.replace_time_zone(TZ, ambiguous="earliest", non_existent="null")
    latest = label.dt.replace_time_zone(TZ, ambiguous="latest", non_existent="null")
    df = dedup.drop("t_1h").with_columns(
        end_utc=earliest.dt.convert_time_zone("UTC"),
        flag_dst_ambiguous=(earliest != latest).fill_null(False),
    )
    nonexistent = df["end_utc"].is_null()
    stats["dst_nonexistent_dropped"] = int(nonexistent.sum())
    df = df.filter(~nonexistent)

    empty = df["q"].is_null() & df["k"].is_null()
    stats["empty_dropped"] = int(empty.sum())
    df = df.filter(~empty)

    df = df.with_columns(
        t_start_utc=(pl.col("end_utc") - pl.duration(hours=1)).dt.cast_time_unit("us")
    ).drop("end_utc")
    df = df.with_columns(
        t_start_local=pl.col("t_start_utc").dt.convert_time_zone(TZ).dt.replace_time_zone(None)
    )
    n_hours = pl.len().over(["iu_ac", pl.col("t_start_local").dt.date()])
    df = df.with_columns(
        flag_barre=pl.col("etat_barre") == BARRE_EXCLUDED,
        flag_barre3=pl.col("etat_barre") == BARRE_FLAG_ONLY,
        flag_incomplete_day=n_hours < MIN_HOURS_PER_DAY,
    )
    df = df.with_columns(
        usable=~(
            pl.col("flag_dst_ambiguous") | pl.col("flag_barre") | pl.col("flag_incomplete_day")
        )
    )
    df = df.select(
        "iu_ac",
        "t_start_utc",
        "t_start_local",
        "q",
        "k",
        "etat_trafic",
        "etat_barre",
        "flag_dst_ambiguous",
        "flag_barre",
        "flag_barre3",
        "flag_incomplete_day",
        "usable",
    ).sort(["iu_ac", "t_start_utc"])

    stats |= {
        "final_rows": df.height,
        "stations": df["iu_ac"].n_unique(),
        "dst_ambiguous_rows": int(df["flag_dst_ambiguous"].sum()),
        "barre2_rows": int(df["flag_barre"].sum()),
        "barre3_rows": int(df["flag_barre3"].sum()),
        "incomplete_day_rows": int(df["flag_incomplete_day"].sum()),
        "usable_rows": int(df["usable"].sum()),
        "q_above_suspect": int((df["q"] > Q_SUSPECT).sum()),
    }
    return df, stats


def process_year(year: int, raw_dir: Path = RAW_DIR) -> tuple[pl.DataFrame, dict[str, int]]:
    zip_path = raw_dir / f"opendata_txt_{year}.zip"
    parts = [read_member(zip_path, m) for m in list_members(zip_path)]
    return clean(pl.concat(parts))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--years", type=int, nargs="+", default=[2023, 2024, 2025])
    ap.add_argument("--raw", type=Path, default=RAW_DIR)
    ap.add_argument("--out", type=Path, default=OUT_DIR)
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    target = args.out / "counts.parquet"
    tmp = target.with_suffix(".parquet.tmp")
    all_stats: dict[str, dict[str, int]] = {}
    writer = None
    try:
        for year in args.years:
            df, stats = process_year(year, args.raw)
            all_stats[str(year)] = stats
            table = df.to_arrow()
            if writer is None:
                writer = pq.ParquetWriter(tmp, table.schema, compression="zstd")
            writer.write_table(table)
            print(year, stats, flush=True)
    finally:
        if writer is not None:
            writer.close()
    tmp.replace(target)
    (args.out / "counts_stats.json").write_text(json.dumps(all_stats, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
