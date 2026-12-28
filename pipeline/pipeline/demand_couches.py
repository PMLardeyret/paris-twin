"""Couches de véhicules (tâche 2.4, ADR-010 p.22a) -> demand/provisional_couches_v1.parquet.

Composition : Ville de Paris, « Compositions du trafic à Paris », moyennes de novembre 2022
(limite : rien après). Méthode fixée avant calcul : docs/reports/S5_couches_v1.md, section 1.
Chaque zone reçoit les ratios véhicules/VP de ses 4 sites les plus proches ; les couches partagent
le total compté (un seul facteur d'échelle sur VP + couches, `demand_provisional.build`).

Usage : uv run python -m pipeline.demand_couches [--variante sans_rivoli|2rm_hors --out ...]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import polars as pl

from pipeline import demand_provisional as dp

COMPOSITIONS = dp.ROOT / "data" / "raw" / "compositions" / "compositions-du-trafic.csv"
OUT = dp.ROOT / "demand" / "provisional_couches_v1.parquet"
STATS = dp.PROC / "demand_provisional_couches_v1_stats.json"
SOURCE = "provisoire_couches_compo2022_v1"
AVERTISSEMENT = (
    b"DEMANDE PROVISOIRE a couches : MOBPRO gravitaire + composition du trafic Ville de Paris "
    b"(novembre 2022, rien apres), un facteur d'echelle"
)
K_SITES = 4
EXCLUS = ("Boulevard Ney",)  # coordonnées de la place de Clichy dans la source
CLASSES = {  # ordre fixe : il fixe le flux aléatoire
    "van": ("Véhicules Utilitaires",),
    "hgv": ("Poids lourds",),
    "taxi": ("Taxis",),
    "motorcycle": ("Deux roues-motorisés",),
    "bus": ("Bus", "Cars"),
}
VP = "Véhicules Particuliers"
VARIANTES = ("central", "sans_rivoli", "2rm_hors")


def sites_2022(path: Path = COMPOSITIONS, exclus: tuple = EXCLUS) -> pl.DataFrame:
    """Une ligne par site hors périphérique : x, y (Lambert-93), effectifs par classe."""
    from pyproj import Transformer

    c = pl.read_csv(path, separator=";", infer_schema_length=0).filter(
        pl.col("année").str.starts_with("2022")
        & (pl.col("secteur") != "Boulevard Périphérique")
        & ~pl.col("site").is_in(list(exclus))
    )
    c = c.with_columns(n=pl.col("données").cast(pl.Float64))
    cats = {"car": (VP,), **CLASSES}
    s = (
        c.group_by("site")
        .agg(
            coord=pl.col("coordonnées").min(),
            **{
                k: pl.col("n").filter(pl.col("catégories de véhicules").is_in(v)).sort().sum()
                for k, v in cats.items()
            },
        )
        .sort("site")
    )
    ll = [[float(v) for v in t.split(",")] for t in s["coord"]]
    tr = Transformer.from_crs(4326, 2154, always_xy=True)
    x, y = tr.transform([b for _, b in ll], [a for a, _ in ll])
    return s.with_columns(x=pl.Series(x), y=pl.Series(y))


def centres(zone_ids: list[str], nodes: pl.DataFrame, portes: pl.DataFrame, arr: dict):
    """Centre (x, y) de chaque zone : centroïde d'arrondissement, moyenne des nœuds d'une porte."""
    xy = dict(zip(nodes["node_id"], zip(nodes["x"], nodes["y"], strict=True), strict=True))
    res = {f"A{a:02d}": (p.centroid.x, p.centroid.y) for a, p in arr.items()}
    for p in portes.iter_rows(named=True):
        pts = np.array([xy[n] for n in sorted(p["node_ids"])])
        res[f"P{p['porte_id']:02d}"] = tuple(pts.mean(axis=0))
    return np.array([res[z] for z in zone_ids])


def ratios_zones(sites: pl.DataFrame, xy: np.ndarray, k: int = K_SITES):
    """(ratios[zone, classe] à `car` sur les k sites les plus proches, sites retenus par zone)."""
    d = np.hypot(xy[:, :1] - sites["x"].to_numpy(), xy[:, 1:] - sites["y"].to_numpy())
    proches = np.argsort(d, axis=1, kind="stable")[:, :k]
    n = sites.select("car", *CLASSES).to_numpy()
    s = n[proches].sum(axis=1)
    return s[:, 1:] / s[:, :1], [sites["site"].to_numpy()[i].tolist() for i in proches]


def melange(variante: str = "central", info: dict | None = None):
    """Fonction `couches` de `demand_provisional.build`."""
    if variante not in VARIANTES:
        raise ValueError(f"variante inconnue : {variante}")
    exclus = EXCLUS + (("Rue de Rivoli",) if variante == "sans_rivoli" else ())

    def f(zone_ids, nodes, portes, arr):
        r, sites = ratios_zones(sites_2022(exclus=exclus), centres(zone_ids, nodes, portes, arr))
        if info is not None:
            info["zones"] = {
                z: {"sites": s, **dict(zip(CLASSES, map(float, v), strict=True))}
                for z, s, v in zip(zone_ids, sites, r, strict=True)
            }
        extra = {c: (r[:, i : i + 1] + r[None, :, i]) / 2 for i, c in enumerate(CLASSES)}
        return extra, {"motorcycle"} if variante == "2rm_hors" else set()

    return f


def build(
    seed: int = dp.SEED, proc: Path = dp.PROC, out: Path = OUT, log=print, variante: str = "central"
):
    info: dict = {}
    trips, st = dp.build(
        seed=seed,
        proc=proc,
        out=out,
        log=log,
        source=SOURCE,
        avertissement=AVERTISSEMENT,
        couches=melange(variante, info),
    )
    n = trips.group_by("classe").len().sort("classe")
    st |= {
        "variante": variante,
        "trips_par_classe": dict(n.iter_rows()),
        "k_sites": K_SITES,
        "compositions_sha256": dp._sha256(COMPOSITIONS),
        "couches_zones": info["zones"],
    }
    if out.resolve() == OUT.resolve():
        STATS.write_text(json.dumps(st, indent=1, ensure_ascii=False), encoding="utf-8")
    return trips, st


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--variante", choices=VARIANTES, default="central")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--stats", type=Path, help="stats d'une variante (hors dépôt possible)")
    a = ap.parse_args(argv)
    if a.variante != "central" and a.out.resolve() == OUT.resolve():
        raise SystemExit("refus : une variante ne s'écrit pas sur la demande centrale")
    if a.out.exists():
        raise SystemExit(f"refus : {a.out} existe (rien n'est écrasé)")
    _, st = build(out=a.out, variante=a.variante, log=lambda *_: None)
    if a.stats:
        a.stats.write_text(json.dumps(st, indent=1, ensure_ascii=False), encoding="utf-8")
    print(a.variante, st["trips_sha256"], st["trips_day_final"], st["scale_factor"])


if __name__ == "__main__":
    main()
