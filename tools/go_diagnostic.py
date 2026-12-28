"""Diagnostic du GO provisoire du secteur (PROGRAMME 2.8, S2E R1 / R8) : sans verdict.

Lit uniquement ce que lit `calib_report --go-secteur` (jours de calage, 29 séries de calage du
secteur, mêmes définitions `pipeline.go_secteur`), plus le run et ses bilans de bordure.
Sorties : JSON + section Markdown (ajoutée à la main sous le rapport généré).

1. M/C par série et par heure de pointe (M = moyenne des graines, moyenne simple des arêtes notées
   de la série, BB-R3 ; C = moyenne des jours de calage).
2. R8 : séries à plusieurs arêtes dont deux arêtes sont de sens opposés (cap > 135°) ; M/C si
   l'on SOMMAIT ces arêtes (contrôle seulement, la définition signée reste la moyenne).
3. R1 : offre non limitante : débit simulé / (1 800 × voies × g/C du plan A) sur les arêtes
   notées, heures de pointe ; part des arêtes-heures au-delà de 0,9.
4. Entrées sans capteur : véhicules injectés par source (observée, a priori, origine dans le
   secteur) aux heures de pointe, moyenne des graines (bilans `bordure_s<g>.csv`).

Usage (depuis pipeline/) :
    uv run python ../tools/go_diagnostic.py --run ../results/sim/S2_go/edges_hourly.parquet \
        --out ../results/calibration/GO_provisoire_v1_diagnostic.json
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from pipeline.demand_provisional import jours_retenus

from pipeline import calib_report as cr
from pipeline import go_secteur as gs
from pipeline import splits_guard

SAT = 1800.0  # params.toml, saturation_flow_vphgpl (params.json sha 4231960d)


def _cap(net, nodes, a, b) -> float:
    def h(e):
        r = net.row(by_predicate=pl.col("edge_id") == e, named=True)
        pu = nodes[r["u"]]
        pv = nodes[r["v"]]
        return math.degrees(math.atan2(pv[0] - pu[0], pv[1] - pu[1]))

    d = abs(h(a) - h(b)) % 360
    return min(d, 360 - d)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--plans", type=Path, default=cr.PROC / "feux_secteur_refA_v1.parquet")
    ap.add_argument("--secteur", type=Path, default=cr.PROC / "secteur_magenta_score_v1.parquet")
    a = ap.parse_args(argv)

    days = sorted(cr.restrict_days(jours_retenus(2025)))
    assert set(days) <= splits_guard.calage_scope()[0]
    se = cr.station_edges(pl.read_parquet(cr.SENSORS))
    se, _ = cr.sans_jumelles(se, cr.K3_PAIRES)
    ser = gs.series_secteur(se, cr.lire_secteur(a.secteur))
    ids = sorted(int(i) for i in ser["iu_ac"].unique().to_list())
    assert len(ids) == gs.SERIES_ATTENDUES, len(ids)
    sim = pl.read_parquet(a.run, columns=["edge_id", "hour", "seed", "flow_veh"])
    ms = gs.sim_series(sim, ser).filter(pl.col("hour").is_in(cr.POINTE))
    od = gs.obs_jours(cr.COUNTS, ids, days, cr.POINTE)
    c = od.group_by(["iu_ac", "hour"]).agg(c=pl.col("c").mean(), n_jours=pl.len())
    m = ms.group_by(["iu_ac", "hour"]).agg(m=pl.col("m").mean())
    mc = m.join(c, on=["iu_ac", "hour"], how="left").with_columns(mc=pl.col("m") / pl.col("c"))
    mc = mc.sort(["iu_ac", "hour"])

    # R8 : sens opposés dans une série à plusieurs arêtes
    net = pl.read_parquet(cr.NETWORK, columns=["edge_id", "u", "v", "lanes"])
    nd = pl.read_parquet(cr.PROC / "network_nodes.parquet", columns=["node_id", "x", "y"])
    nodes = {r[0]: (r[1], r[2]) for r in nd.iter_rows()}
    r8 = []
    for (i,), g in ser.group_by(["iu_ac"], maintain_order=True):
        es = sorted(int(e) for e in g["edge_id"].to_list())
        opp = [
            (x, y, round(_cap(net, nodes, x, y)))
            for k, x in enumerate(es)
            for y in es[k + 1 :]
            if _cap(net, nodes, x, y) > 135
        ]
        if len(es) > 1:
            r8.append({"iu_ac": int(i), "aretes": es, "paires_opposees": opp})

    # R1 : v/c du modèle sur les arêtes notées
    pl_ = pl.read_parquet(a.plans)
    cyc = pl_.group_by(["node_id", "phase"]).agg(
        g=pl.col("green_s").first(), cy=pl.col("cycle_s").first()
    )
    gc = (
        pl_.select("node_id", "phase", "edge_id")
        .join(cyc, on=["node_id", "phase"])
        .group_by("edge_id")
        .agg(gc=(pl.col("g") / pl.col("cy")).max())
    )
    aretes = ser["edge_id"].unique().to_list()
    vc = (
        sim.filter(pl.col("edge_id").is_in(aretes) & pl.col("hour").is_in(cr.POINTE))
        .group_by(["edge_id", "hour"])
        .agg(q=pl.col("flow_veh").mean())
        .join(net.select("edge_id", "lanes"), on="edge_id")
        .join(gc, on="edge_id", how="left")
        .with_columns(gc=pl.col("gc").fill_null(1.0))
        .with_columns(vc=pl.col("q") / (SAT * pl.col("lanes") * pl.col("gc")))
    )

    # entrées : bilans de bordure par graine
    rows = []
    for f in sorted(a.run.parent.glob("bordure_s*.csv")):
        b = pl.read_csv(f).filter(pl.col("hour").is_in(cr.POINTE))
        rows.append(b.group_by("source").agg(inj=pl.col("injectes").sum(), n=pl.len()))
    src = pl.concat(rows).group_by("source").agg(inj=pl.col("inj").mean(), n=pl.col("n").first())
    n_entrees = (
        pl.read_csv(min(a.run.parent.glob("bordure_s*.csv")))
        .group_by("source")
        .agg(pl.col("edge_id").n_unique())
    )

    out = {
        "run": str(a.run),
        "run_sha256": cr._sha256(a.run, None),
        "jours_calage": len(days),
        "series": ids,
        "mc_par_serie_heure": mc.to_dicts(),
        "mc_par_serie": mc.group_by("iu_ac")
        .agg(m=pl.col("m").mean(), c=pl.col("c").mean())
        .with_columns(mc=pl.col("m") / pl.col("c"))
        .sort("iu_ac")
        .to_dicts(),
        "r8_series_multi_aretes": r8,
        "vc_aretes_notees": {
            "n": vc.height,
            "mediane": vc["vc"].median(),
            "max": vc["vc"].max(),
            "part_sup_0_9": float((vc["vc"] > 0.9).mean()),
            "gc_mediane": vc["gc"].median(),
        },
        "entrees_pointe": {
            "injectes_par_source_moy_graines": src.sort("source").to_dicts(),
            "n_entrees_par_source": n_entrees.sort("source").to_dicts(),
        },
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("vc_aretes_notees", "entrees_pointe")}, indent=1))


if __name__ == "__main__":
    main()
