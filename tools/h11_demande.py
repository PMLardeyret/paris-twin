"""H11 (donnees seules) : structure de la demande V1.6 a 8 h (internes / echange / transit).

Usage (racine du depot) :
    uv run --project pipeline python tools/h11_demande.py [--demand demand/provisional.parquet]

Definitions (choix de travail, non sourcees) :
- zone `Axx` = arrondissement, `Pxx` = porte du peripherique (colonnes `origin_zone`, `dest_zone`) ;
- interne = deux zones Axx ; echange = exactement une porte ; transit = deux portes ;
- vehicules-km = somme, sur les trajets de l'heure, de la plus courte distance (longueur des aretes,
  graphe routable statut_connexite in OK_STATUS) entre le noeud d'origine et celui de destination ;
  ce n'est pas le trajet affecte par le moteur ;
- heure = depart_s // 3600 == 8 (departs entre 8 h 00 et 8 h 59).
Etiquette : la demande lue est CONTAMINEE (construite sans fichier de splits, V1.6) ; le fichier de
splits n'est lu que via `splits_guard` (comptages du peripherique, jours et stations de calage).
Sorties : results/H11/H11_demande.json ; le rapport est ecrit a la main.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from pipeline import demand_provisional as dp
from pipeline import splits_guard

PROC = ROOT / "data" / "processed"
HEURE = 8
# Portes de l'Est (A4, Gravelle, Charenton, Vincennes, Bercy) : liste de V1.6 v4 / T1 (P03, P04, P14,
# P32, P36, P37, P38), sans capteur a 1,5 km.
PORTES_EST = (3, 4, 14, 32, 36, 37, 38)
ETIQUETTE = "contaminee : demande V1.6 construite sans fichier de splits"


def classify(trips: pl.DataFrame) -> pl.DataFrame:
    """Ajoute `type` : interne / echange / transit (selon les zones Pxx)."""
    po = pl.col("origin_zone").str.starts_with("P")
    pd = pl.col("dest_zone").str.starts_with("P")
    return trips.with_columns(
        pl.when(po & pd)
        .then(pl.lit("transit"))
        .when(po | pd)
        .then(pl.lit("echange"))
        .otherwise(pl.lit("interne"))
        .alias("type")
    )


def distances_m(trips: pl.DataFrame, edges: pl.DataFrame, chunk: int = 300) -> np.ndarray:
    """Plus courte distance (m) origine -> destination ; inf si sans chemin. Graphe de `dp.Graph`
    pondere par la longueur (vitesse fictive 3,6 km/h => t = longueur en metres)."""
    from scipy.sparse.csgraph import dijkstra

    g = dp.Graph(edges.with_columns(maxspeed_kmh=pl.lit(3.6)))
    o = g.idx(trips["origin"].to_numpy())
    d = g.idx(trips["destination"].to_numpy())
    out = np.full(len(o), np.inf)
    uo = np.unique(o)
    for s in range(0, len(uo), chunk):
        src = uo[s : s + chunk]
        dist = dijkstra(g.csr, directed=True, indices=src)
        pos = {int(v): k for k, v in enumerate(src)}
        m = np.flatnonzero(np.isin(o, src))
        row = np.array([pos[int(v)] for v in o[m]])
        out[m] = dist[row, d[m]]
    return out


def structure(t: pl.DataFrame) -> pl.DataFrame:
    """Par type : trajets, part, vehicules-km, part ; colonne `km` en kilometres (inf = sans chemin)."""
    ok = pl.col("km").is_finite()
    tot_n = t.height
    tot_km = float(t.filter(ok)["km"].sum() or 0.0)
    types = pl.DataFrame({"type": ["interne", "echange", "transit"]})
    return (
        types.join(t.group_by("type").agg(pl.len().alias("trajets")), on="type", how="left")
        .join(
            t.group_by("type").agg(
                pl.col("km").filter(ok).sum().alias("veh_km"),
                pl.col("km").filter(ok).mean().alias("km_moyen"),
                (~ok).sum().alias("sans_chemin"),
            ),
            on="type",
            how="left",
        )
        .with_columns(
            pl.col("trajets", "sans_chemin").fill_null(0),
            pl.col("veh_km").fill_null(0.0),
            (pl.col("trajets") / tot_n).alias("part_trajets"),
            (pl.col("veh_km") / tot_km).alias("part_veh_km"),
        )
        .sort("type")
    )


def par_porte(t: pl.DataFrame) -> pl.DataFrame:
    """Entrees (origine = porte) et sorties (destination = porte) par porte, avec part du total."""
    ent = (
        t.filter(pl.col("origin_zone").str.starts_with("P"))
        .group_by(pl.col("origin_zone").alias("zone"))
        .agg(pl.len().alias("entrees"))
    )
    sor = (
        t.filter(pl.col("dest_zone").str.starts_with("P"))
        .group_by(pl.col("dest_zone").alias("zone"))
        .agg(pl.len().alias("sorties"))
    )
    r = (
        ent.join(sor, on="zone", how="full", coalesce=True)
        .with_columns(pl.col("entrees", "sorties").fill_null(0))
        .sort("zone")
    )
    return r.with_columns(
        (pl.col("entrees") / pl.col("entrees").sum()).alias("part_entrees"),
        (pl.col("sorties") / pl.col("sorties").sum()).alias("part_sorties"),
        pl.col("zone").str.slice(1).cast(pl.Int32).is_in(list(PORTES_EST)).alias("est"),
    )


def asymetrie_horaire(trips: pl.DataFrame) -> pl.DataFrame:
    """Par heure de depart : entrees (origine = porte), sorties (destination = porte), rapport
    entrees / sorties, et part de chaque flux dans sa propre journee (profil horaire)."""
    h = (pl.col("depart_s") // 3600).alias("heure")
    ent = (
        trips.filter(pl.col("origin_zone").str.starts_with("P"))
        .group_by(h)
        .agg(pl.len().alias("entrees"))
    )
    sor = (
        trips.filter(pl.col("dest_zone").str.starts_with("P"))
        .group_by(h)
        .agg(pl.len().alias("sorties"))
    )
    r = ent.join(sor, on="heure", how="full", coalesce=True).fill_null(0).sort("heure")
    return r.with_columns(
        (pl.col("entrees") / pl.col("sorties")).alias("rapport_ent_sor"),
        (pl.col("entrees") / pl.col("entrees").sum()).alias("profil_entrees"),
        (pl.col("sorties") / pl.col("sorties").sum()).alias("profil_sorties"),
    )


def par_porte_jour(trips: pl.DataFrame) -> pl.DataFrame:
    """Par porte, sur la journee : entrees, sorties, part d'entrees (entrees / (entrees + sorties))."""
    r = par_porte(trips)
    return r.with_columns(
        (pl.col("entrees") / (pl.col("entrees") + pl.col("sorties"))).alias("part_ent")
    )


def peripherique_proche(
    portes: pl.DataFrame,
    net: pl.DataFrame,
    sensors: pl.DataFrame,
    counts: pl.DataFrame,
    days,
    stations,
    heure: int = HEURE,
    rayon_m: float = 3000.0,
) -> pl.DataFrame:
    """Stations `usable` sur une arete du peripherique a <= rayon_m d'une porte de l'Est : debit
    moyen a `heure` (jours de calage, stations de calage). INDICATIF : un capteur du peripherique
    mesure le flux qui passe, pas celui qui entre ou sort par la porte."""
    mid = {}
    for r in net.filter(pl.col("peripherique")).select("edge_id", "geom_xy").iter_rows(named=True):
        xy = json.loads(r["geom_xy"])
        mid[r["edge_id"]] = xy[len(xy) // 2]
    se = (
        sensors.filter(
            (pl.col("kind") == "permanent")
            & pl.col("usable")
            & pl.col("edge_id").is_in(list(mid))
            & pl.col("iu_ac").cast(pl.Int64).is_in(sorted(stations))
        )
        .select(pl.col("iu_ac").cast(pl.Int64), "edge_id")
        .unique()
    )
    q = (
        counts.filter(
            pl.col("usable")
            & pl.col("q").is_not_null()
            & pl.col("t_start_local").dt.date().is_in(days)
            & (pl.col("t_start_local").dt.hour() == heure)
        )
        .group_by(pl.col("iu_ac").cast(pl.Int64))
        .agg(pl.col("q").mean().alias("q_moyen_h8"), pl.len().alias("n_heures"))
    )
    est = portes.filter(pl.col("porte_id").is_in(list(PORTES_EST)))
    rows = []
    for r in se.join(q, on="iu_ac", how="inner").iter_rows(named=True):
        mx, my = mid[r["edge_id"]]
        for p in est.iter_rows(named=True):
            dist = float(np.hypot(mx - p["x"], my - p["y"]))
            if dist <= rayon_m:
                rows.append(
                    {
                        "porte": f"P{p['porte_id']:02d}",
                        "iu_ac": r["iu_ac"],
                        "edge_id": r["edge_id"],
                        "distance_m": dist,
                        "q_moyen_h8": r["q_moyen_h8"],
                        "n_heures": r["n_heures"],
                    }
                )
    schema = {
        "porte": pl.Utf8,
        "iu_ac": pl.Int64,
        "edge_id": pl.Int32,
        "distance_m": pl.Float64,
        "q_moyen_h8": pl.Float64,
        "n_heures": pl.UInt32,
    }
    return pl.DataFrame(rows, schema=schema).sort("porte", "distance_m")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--demand", type=Path, default=ROOT / "demand" / "provisional.parquet")
    ap.add_argument("--proc", type=Path, default=PROC, help="dossier data/processed")
    ap.add_argument("--network", type=Path, default=None)
    ap.add_argument("--heure", type=int, default=HEURE)
    ap.add_argument("--out", type=Path, default=ROOT / "results" / "H11")
    a = ap.parse_args(argv)
    net = pl.read_parquet(a.network or a.proc / "network_paris.parquet")
    trips = pl.read_parquet(a.demand)
    out: dict = {
        "demande": str(a.demand),
        "sha256": sha(a.demand),
        "etiquette": ETIQUETTE,
        "heure": a.heure,
        "portes_est": list(PORTES_EST),
    }
    for label, sel in (("heure", pl.col("depart_s") // 3600 == a.heure), ("jour", pl.lit(True))):
        t = classify(trips.filter(sel))
        t = t.with_columns(pl.Series("km", distances_m(t, net) / 1000.0))
        out[f"structure_{label}"] = structure(t).to_dicts()
        if label == "heure":
            p = par_porte(t)
            out["par_porte_heure"] = p.to_dicts()
            est = p.filter(pl.col("est"))
            out["est_heure"] = {
                "entrees": int(est["entrees"].sum()),
                "sorties": int(est["sorties"].sum()),
                "part_entrees": float(est["part_entrees"].sum()),
                "part_sorties": float(est["part_sorties"].sum()),
            }
            out["transit_paires"] = (
                t.filter(pl.col("type") == "transit")
                .group_by("origin_zone", "dest_zone")
                .len()
                .sort("len", descending=True)
                .head(10)
                .to_dicts()
            )
    out["asymetrie_horaire"] = asymetrie_horaire(trips).to_dicts()
    out["par_porte_jour"] = par_porte_jour(trips).to_dicts()
    sc = splits_guard.calage_scope()
    if sc is not None:
        days, stations = sorted(sc[0]), sc[1]
        pr = peripherique_proche(
            pl.read_parquet(a.proc / "portes.parquet"),
            net,
            pl.read_parquet(a.proc / "sensor_edges.parquet"),
            pl.read_parquet(a.proc / "counts.parquet"),
            days,
            stations,
            a.heure,
        )
        out["peripherique_pres_est"] = pr.to_dicts()
        out["splits_sha256"] = splits_guard.splits_hash()
    else:
        out["peripherique_pres_est"] = None
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "H11_demande.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False, default=str), encoding="utf-8"
    )
    print(json.dumps({k: out[k] for k in ("structure_heure", "est_heure")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
