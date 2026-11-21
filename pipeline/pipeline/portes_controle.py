"""Poids des portes de la demande vs capteurs `usable` voisins (V1.6-ctrl E2b) : script régénérable.

Usage (depuis pipeline/) :
    uv run python -m pipeline.portes_controle [--trips ../demand/provisional.parquet]
        [--radius 1500] [--out ../results/portes_controle/portes]  (écrit .md et .json)

Méthode (choix explicites) :
- capteurs : `sensor_edges_v2.usable` (M2 : v1 + règle K3 ; une demande V1.6 sert de comparaison :
  V1.6 calée sur 869 stations non filtrées par K3), permanents (`kind != multimodal`), `iu_ac` et `edge_id` non nuls ;
- milieu d'arête = moyenne des coordonnées L93 des nœuds u et v (`network_nodes.parquet`) ;
- une station est « proche » d'une porte si AU MOINS UNE de ses arêtes (lignes de `sensor_edges`)
  a son milieu à <= radius du point de la porte (`portes.parquet` x, y) ; la distance retenue pour
  une station est le minimum sur ses arêtes (règle déterministe : la station 4607 est à 1 476 m
  par une arête et 1 525 m par l'autre, donc proche à 1,5 km) ;
- sens : « entrant » si le nœud aval de l'arête est plus proche du centre (CENTRE, Notre-Dame en
  L93, approximation) que le nœud amont ; une station multi-arêtes prend le sens de l'arête la plus
  proche ;
- un capteur situé près de plusieurs portes compte pour chacune (pas de partage) ;
- observé = débit journalier moyen (somme des 24 moyennes horaires) sur les jours de calage
  (`splits_guard.restrict_days`) ; parts normalisées sur les portes ayant >= 1 capteur du sens ;
- rapport = part demande / part observée ; Spearman sur les portes comparables.
Limite : un capteur proche d'une porte mesure le trafic local, pas le flux de la porte.
Sensibilité : le nombre de portes sans capteur est aussi donné à 1,4 / 1,5 / 1,6 km.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import polars as pl
from scipy.stats import spearmanr

from pipeline import demand_provisional as dp
from pipeline.splits_guard import restrict_days, restrict_stations

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
CENTRE = (652000.0, 6862000.0)  # Notre-Dame, L93 approximatif (choix de travail)
EST = (3, 4, 14, 32, 36, 37, 38)  # P03 P04 P14 P32 P36 P37 P38


def station_table(proc: Path = PROC) -> pl.DataFrame:
    se = pl.read_parquet(proc / "sensor_edges_v2.parquet").filter(  # M2 : v2 (K3 dans usable)
        pl.col("usable")
        & (pl.col("kind") != "multimodal")
        & pl.col("iu_ac").is_not_null()
        & pl.col("edge_id").is_not_null()
    )
    e = pl.read_parquet(proc / "network_paris.parquet").select("edge_id", "u", "v")
    nd = pl.read_parquet(proc / "network_nodes.parquet").select("node_id", "x", "y")
    se = (
        se.select("iu_ac", "edge_id")
        .unique()
        .join(e, on="edge_id")
        .join(nd.rename({"node_id": "u", "x": "xu", "y": "yu"}), on="u")
        .join(nd.rename({"node_id": "v", "x": "xv", "y": "yv"}), on="v")
    )
    cx, cy = CENTRE
    return se.with_columns(
        inb=((pl.col("xv") - cx) ** 2 + (pl.col("yv") - cy) ** 2)
        < ((pl.col("xu") - cx) ** 2 + (pl.col("yu") - cy) ** 2),
        xm=(pl.col("xu") + pl.col("xv")) / 2,
        ym=(pl.col("yu") + pl.col("yv")) / 2,
    ).sort("iu_ac", "edge_id")


def controle(trips: pl.DataFrame, proc: Path = PROC, radius: float = 1500.0) -> dict:
    pt = pl.read_parquet(proc / "portes.parquet").sort("porte_id")
    se = station_table(proc)
    days = restrict_days(dp.jours_retenus())
    stations = restrict_stations(se["iu_ac"].unique().to_list())
    se = se.filter(pl.col("iu_ac").is_in(stations))
    _, daily = dp.hourly_profile(proc / "counts.parquet", stations, days)
    ent = (
        trips.filter(pl.col("origin_zone").str.starts_with("P"))
        .group_by("origin_zone")
        .len()
        .rename({"origin_zone": "z", "len": "ent"})
    )
    sor = (
        trips.filter(pl.col("dest_zone").str.starts_with("P"))
        .group_by("dest_zone")
        .len()
        .rename({"dest_zone": "z", "len": "sor"})
    )
    xm, ym, inb = se["xm"].to_numpy(), se["ym"].to_numpy(), se["inb"].to_numpy()
    iu = se["iu_ac"].to_numpy()
    obs = dict(zip(daily["iu_ac"].to_list(), daily["obs_day"].to_list(), strict=True))

    def near(p, r):
        """{iu_ac: sens de l'arête la plus proche} pour les stations à <= r (min sur arêtes)."""
        d = np.hypot(xm - p["x"], ym - p["y"])
        best: dict[int, tuple[float, bool]] = {}
        for k in np.nonzero(d <= r)[0]:
            s = int(iu[k])
            if s in obs and (s not in best or d[k] < best[s][0]):
                best[s] = (float(d[k]), bool(inb[k]))
        return best

    rows = []
    for p in pt.iter_rows(named=True):
        nb = near(p, radius)
        rows.append(
            {
                "z": f"P{p['porte_id']:02d}",
                "voie": p["nom_voie"],
                "n_in": sum(1 for _, b in nb.values() if b),
                "n_out": sum(1 for _, b in nb.values() if not b),
                "obs_in": float(sum(obs[s] for s, (_, b) in nb.items() if b)),
                "obs_out": float(sum(obs[s] for s, (_, b) in nb.items() if not b)),
            }
        )
    t = pl.DataFrame(rows).join(ent, on="z", how="left").join(sor, on="z", how="left").fill_null(0)
    t = t.with_columns(
        pe=pl.col("ent") / pl.col("ent").sum(),
        ps=pl.col("sor") / pl.col("sor").sum(),
        oe=pl.col("obs_in") / pl.col("obs_in").sum(),
        os_=pl.col("obs_out") / pl.col("obs_out").sum(),
    ).with_columns(re=pl.col("pe") / pl.col("oe"), rs=pl.col("ps") / pl.col("os_"))
    sans = t.filter((pl.col("n_in") + pl.col("n_out")) == 0)
    sens = {}
    for r in (1400.0, 1500.0, 1600.0):
        ns = [f"P{p['porte_id']:02d}" for p in pt.iter_rows(named=True) if not near(p, r)]
        sens[str(int(r))] = {"n_sans_capteur": len(ns), "portes": ns}
    ok_e = t.filter((pl.col("obs_in") > 0) & (pl.col("ent") > 0))
    ok_s = t.filter((pl.col("obs_out") > 0) & (pl.col("sor") > 0))
    east = [f"P{i:02d}" for i in EST]
    synth = {
        "radius_m": radius,
        "n_portes_sans_capteur": sans.height,
        "part_entrees_sans_capteur": float(sans["pe"].sum()),
        "part_sorties_sans_capteur": float(sans["ps"].sum()),
        "est_part_entrees": float(t.filter(pl.col("z").is_in(east))["pe"].sum()),
        "est_part_sorties": float(t.filter(pl.col("z").is_in(east))["ps"].sum()),
        "spearman_entrees": [float(spearmanr(ok_e["ent"], ok_e["obs_in"])[0]), ok_e.height],
        "spearman_sorties": [float(spearmanr(ok_s["sor"], ok_s["obs_out"])[0]), ok_s.height],
        "sensibilite_rayon": sens,
        "jours": len(days),
        "stations": len(obs),
        "capteurs": "sensor_edges_v2 (filtrées par K3) ; "
        "si la demande est V1.6 : V1.6 calée sur 869 stations non filtrées par K3",
    }
    return {"table": t, "synthese": synth}


def to_markdown(t: pl.DataFrame) -> str:
    def f(x):
        return "n/d" if x is None or not np.isfinite(x) else f"{x:.2f}"

    L = [
        (
            "| Porte | Voie | capteurs entrants/sortants | Entrées demande % | Entrées obs. % "
            "| rapport | Sorties demande % | Sorties obs. % | rapport |"
        ),
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in t.iter_rows(named=True):
        L.append(
            f"| {r['z']} | {r['voie'] or '-'} | {r['n_in']}/{r['n_out']} | {r['pe'] * 100:.2f} | "
            f"{r['oe'] * 100:.2f} | {f(r['re'])} | {r['ps'] * 100:.2f} | {r['os_'] * 100:.2f} | "
            f"{f(r['rs'])} |"
        )
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--trips", type=Path, default=dp.OUT)
    ap.add_argument("--radius", type=float, default=1500.0)
    ap.add_argument("--out", type=Path, default=ROOT / "results" / "portes_controle" / "portes")
    a = ap.parse_args(argv)
    res = controle(pl.read_parquet(a.trips), radius=a.radius)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.with_suffix(".md").write_text(to_markdown(res["table"]), encoding="utf-8")
    a.out.with_suffix(".json").write_text(
        json.dumps(res["synthese"], indent=1, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(res["synthese"], indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
