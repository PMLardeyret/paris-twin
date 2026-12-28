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

v3 (B3, audit 2026-12-28) : même règle, appliquée à la table K3 v3 (`doublons_k3_v3.parquet`,
rejouée avec le split courant). Sortie par défaut `sensor_edges_v3.parquet` + stats
`sensor_edges_v3_stats.json` qui recopient la provenance de split des stats K3 (SHA-256) ;
`sensor_edges_v2.parquet` (rôles K3 posés avec le split antérieur à ADR-008) est conservé et
jamais réécrit. Aucune sortie existante n'est écrasée sans `--force`.

v4 (V-B1 de GO_validation_v1, ADR-010 p.16) : même règle, appliquée à la table K3 v4
(`doublons_k3_v4.parquet` : K3 + K3_court dérivé, voir `pipeline.doublons`). Sortie par défaut
`sensor_edges_v4.parquet` ; `sensor_edges_v3.parquet` est conservé et jamais réécrit.
"""

from __future__ import annotations

import argparse
import hashlib
import json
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


V2 = PROC / "sensor_edges_v2.parquet"  # rôles K3 du split antérieur à ADR-008 : conservé
V3 = PROC / "sensor_edges_v3.parquet"  # K3 seule (sans K3_court) : conservé


def _sha16(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sensors", type=Path, default=PROC / "sensor_edges.parquet")
    ap.add_argument("--k3", type=Path, default=PROC / "doublons_k3_v4.parquet")
    ap.add_argument(
        "--k3-stats", type=Path, default=None, help="stats K3 (défaut : <k3>_stats.json)"
    )
    ap.add_argument("--out", type=Path, default=PROC / "sensor_edges_v4.parquet")
    ap.add_argument("--force", action="store_true", help="écrase une sortie existante (hors v1/v2)")
    a = ap.parse_args(argv)
    if a.out.resolve() == a.sensors.resolve():
        raise SystemExit("refus : v1 conservée, donner un autre nom de sortie")
    if a.out.resolve() in (V2.resolve(), V3.resolve()):
        raise SystemExit(f"refus : {a.out.name} conservé, donner un autre nom de sortie")
    stats_out = a.out.with_name(a.out.stem + "_stats.json")
    for f in (a.out, stats_out):
        if f.exists() and not a.force:
            raise SystemExit(f"refus : {f} existe (rien n'est écrasé sans --force)")
    k3_stats = a.k3_stats or a.k3.with_name(a.k3.stem + "_stats.json")
    prov = json.loads(k3_stats.read_text(encoding="utf-8")) if k3_stats.exists() else {}
    out = appliquer_k3(pl.read_parquet(a.sensors), pl.read_parquet(a.k3))
    out.write_parquet(a.out, compression="zstd")
    perm = out.filter(pl.col("kind") == "permanent")
    n1 = perm.filter(pl.col("usable_v1"))["iu_ac"].n_unique()
    n2 = perm.filter(pl.col("usable"))["iu_ac"].n_unique()
    stats_out.write_text(
        json.dumps(
            {
                # provenance du split : celle de la table K3 (None si stats K3 absentes)
                "splits_sha256": prov.get("splits_sha256"),
                "etiquette_splits": prov.get(
                    "etiquette_splits", "inconnue : stats K3 absentes (table K3 non datée)"
                ),
                "sensors": a.sensors.name,
                "sensors_sha256_16": _sha16(a.sensors),
                "k3": a.k3.name,
                "k3_sha256_16": _sha16(a.k3),
                "k3_stats": k3_stats.name if k3_stats.exists() else None,
                "lignes": out.height,
                "lignes_usable_v1": int(out["usable_v1"].sum()),
                "lignes_usable": int(out["usable"].sum()),
                "stations_permanentes_usable_v1": n1,
                "stations_permanentes_usable": n2,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    print("lignes", out.height, "usable v1", out["usable_v1"].sum(), "v2", out["usable"].sum())
    print("stations usable v1/v2", n1, n2)


if __name__ == "__main__":
    main()
