"""L2 : `sensor_edges` v2 = v1 + règle K3_doublons_v2 intégrée à `usable`.

Entrées : `data/processed/sensor_edges.parquet` (v1, jamais modifié) et
`data/processed/doublons_k3.parquet` (sortie de `pipeline.doublons`, règle K3_doublons_v2 ; la
séparation calage / hors calage y a été faite via `splits_guard`, ce module ne lit pas les splits).
Sortie : `data/processed/sensor_edges_v2.parquet`.

Règle : un seul représentant par groupe de séries dupliquées ; tout autre membre du groupe
(doublon de calage, copie hors calage) passe `usable = False` (et `usable_sensibilite = False`).
Les colonnes `observe` / `status` ne sont pas touchées (garde-fou : seul `usable` est lu en aval) ;
les colonnes ajoutées : `usable_v1`, `usable_sensibilite_v1`, `k3_groupe`, `k3_role`
(representant / doublon_calage / copie_hors_calage), `k3_exclu`.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"


def k3_roles(k3: pl.DataFrame) -> pl.DataFrame:
    """Une ligne par station : groupe et rôle (`representant`, `doublon_calage`, `copie_hors_calage`)."""
    return k3.select(
        pl.col("iu_ac").cast(pl.Int64),
        pl.col("groupe").alias("k3_groupe"),
        pl.when(pl.col("representant"))
        .then(pl.lit("representant"))
        .when(pl.col("en_calage"))
        .then(pl.lit("doublon_calage"))
        .otherwise(pl.lit("copie_hors_calage"))
        .alias("k3_role"),
    ).unique("iu_ac")


def appliquer_k3(sensors: pl.DataFrame, k3: pl.DataFrame) -> pl.DataFrame:
    """Intègre K3 à `usable` ; les stations non multimodales hors table K3 restent inchangées."""
    roles = k3_roles(k3)
    d = sensors.with_columns(
        pl.col("usable").alias("usable_v1"),
        pl.col("usable_sensibilite").alias("usable_sensibilite_v1"),
    ).join(roles, on="iu_ac", how="left", maintain_order="left")
    exclu = (pl.col("kind") == "permanent") & (
        pl.col("k3_role").fill_null("representant") != "representant"
    )
    return d.with_columns(
        exclu.alias("k3_exclu"),
        (pl.col("usable") & ~exclu).alias("usable"),
        (pl.col("usable_sensibilite") & ~exclu).alias("usable_sensibilite"),
    )


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sensors", type=Path, default=PROC / "sensor_edges.parquet")
    ap.add_argument("--k3", type=Path, default=PROC / "doublons_k3.parquet")
    ap.add_argument("--out", type=Path, default=PROC / "sensor_edges_v2.parquet")
    a = ap.parse_args(argv)
    if a.out.resolve() == a.sensors.resolve():
        raise SystemExit("refus : v1 conservée, donner un autre nom de sortie")
    out = appliquer_k3(pl.read_parquet(a.sensors), pl.read_parquet(a.k3))
    out.write_parquet(a.out, compression="zstd")
    perm = out.filter(pl.col("kind") == "permanent")
    print("lignes", out.height, "usable v1", out["usable_v1"].sum(), "v2", out["usable"].sum())
    print(
        "stations usable v1/v2",
        perm.filter(pl.col("usable_v1"))["iu_ac"].n_unique(),
        perm.filter(pl.col("usable"))["iu_ac"].n_unique(),
    )


if __name__ == "__main__":
    main()
