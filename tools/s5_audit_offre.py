"""S5 : audit de l'offre du secteur (P-sprint-GO3, point 1) : sans verdict, aucun réglage.

1. États observés en pointe (8-9 h, 17-19 h) sur les séries de CALAGE du secteur (mêmes 27 séries,
   mêmes jours de calage que `calib_report --go-secteur`, via `splits_guard`) : part des
   heures-capteurs-jours fluides / pré-saturées / saturées / bloquées (seuils CLAUDE.md, colonne
   `k` en %), et la même chose sur la moyenne des jours (définition du GO v1). États simulés
   (colonne `occupancy` du run) sur les mêmes séries et heures.
2. v/c : reproduit le calcul de `tools/go_diagnostic.py` (médiane 0,08) puis le refait :
   - plan du RUN (`feux_secteur_refA_v1`, lu dans `cmd_run_go.sh`), pas le plan v3 ;
   - g/C de la ligne d'arrêt qui CONTRÔLE l'arête : l'arête elle-même si elle est une approche
     de feu, sinon la première approche en aval tant que le chemin ne bifurque pas (au plus
     `AVAL_MAX` arêtes) ; nœuds du plan A : plan A ; autres nœuds à feux : plan reconstruit par le
     moteur (audit `--signals-audit`, colonne `green_share`) ;
   - capacité = s × voies × g/C de cette approche ; v/c simulé (débit de l'approche) et v/c de la
     demande OBSERVÉE (C de la série rapporté à la capacité la plus faible de ses arêtes).
3. Voies : `lanes` du réseau contre OSM avant V1.2c (`lanes_avant_v12c`) et BD TOPO
   (`bdtopo_voies`), sur les arêtes notées et leurs approches de contrôle.
4. Débit observé par voie (enveloppe P95 des jours de calage, toutes heures) contre s × g/C.

Usage (depuis pipeline/) :
    uv run python ../tools/s5_audit_offre.py --run ../results/sim/S2_go/edges_hourly.parquet \
        --phases <audit.csv> --out <json>
où <audit.csv> = sortie de `engine/target/release/cli ... --signals-audit` (sans demande).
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

from pipeline import calib_report as cr
from pipeline import demand_provisional as dp
from pipeline import go_secteur as gs
from pipeline import splits_guard

AVAL_MAX = 6  # arêtes parcourues vers l'aval pour trouver la ligne d'arrêt (choix ici)
NOMS = ("fluide", "pre_sature", "sature", "bloque")


def _sha16(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]


def parts_etats(occ) -> dict:
    """Parts des 4 états (bornes CLAUDE.md via `calib_report.etat`) ; occ en fraction."""
    o = np.asarray(occ, dtype=float)
    o = o[np.isfinite(o)]
    if o.size == 0:
        return {"n": 0, **{k: None for k in NOMS}}
    e = cr.etat(o)
    return {"n": int(o.size), **{k: float((e == i).mean()) for i, k in enumerate(NOMS)}}


def table_gc(plan_run: pl.DataFrame, phases: pl.DataFrame) -> pl.DataFrame:
    """g/C par approche (edge_id) telle que le moteur l'applique : plan du run sur ses nœuds,
    plan reconstruit (`green_share`) sur les autres nœuds à feux. Une approche de plusieurs
    phases : somme des parts (jamais le max)."""
    a_nodes = set(plan_run["node_id"].to_list())
    a = (
        plan_run.filter(pl.col("edge_id").is_not_null())  # phases sans approche (piétons)
        .group_by("node_id", "edge_id")
        .agg(gc=(pl.col("green_s") / pl.col("cycle_s")).sum())
        .with_columns(source=pl.lit("plan_run"))
    )
    r = (
        phases.filter(~pl.col("node_id").is_in(sorted(a_nodes)))
        .group_by("node_id", "edge_id")
        .agg(gc=pl.col("green_share").fill_null(0.0).sum())
        .with_columns(source=pl.lit("reconstruit"))
    )
    cols = ["node_id", "edge_id", "gc", "source"]
    return pl.concat(
        [
            a.select(pl.col(c).cast(pl.Int64) if c in ("node_id", "edge_id") else c for c in cols),
            r.select(pl.col(c).cast(pl.Int64) if c in ("node_id", "edge_id") else c for c in cols),
        ]
    )


def approche_de_controle(e: int, succ: dict, uv: dict, approches: set, k: int = AVAL_MAX):
    """(approche, pas, raison) : `e` si c'est une approche de feu ; sinon on suit l'unique
    successeur (demi-tour exclu) jusqu'à une approche, au plus k arêtes. Raisons d'arrêt :
    `approche`, `bifurcation`, `impasse`, `trop_loin`."""
    cur, pas = e, 0
    while True:
        if cur in approches:
            return cur, pas, "approche"
        if pas >= k:
            return None, pas, "trop_loin"
        u, v = uv[cur]
        nxt = [f for f in succ.get(v, []) if uv[f][1] != u]
        if not nxt:
            return None, pas, "impasse"
        if len(nxt) > 1:
            return None, pas, "bifurcation"
        cur, pas = nxt[0], pas + 1


def vc_corrige(
    aretes: list[int], net: pl.DataFrame, gc: pl.DataFrame, s: float, k: int = AVAL_MAX
) -> pl.DataFrame:
    """Par arête notée : approche de contrôle, g/C, voies et capacité s × voies × g/C de cette
    approche (g/C = 1 et capacité de section si aucune ligne d'arrêt n'est trouvée)."""
    uv = {int(r[0]): (int(r[1]), int(r[2])) for r in net.select("edge_id", "u", "v").iter_rows()}
    lanes = dict(zip(net["edge_id"].cast(pl.Int64).to_list(), net["lanes"].to_list(), strict=True))
    succ: dict[int, list[int]] = {}
    for e, (u, _v) in uv.items():
        succ.setdefault(u, []).append(e)
    g = {int(r[0]): (float(r[1]), r[2]) for r in gc.select("edge_id", "gc", "source").iter_rows()}
    rows = []
    for e in aretes:
        a, pas, raison = approche_de_controle(int(e), succ, uv, set(g), k)
        gcv, src = g[a] if a is not None else (1.0, "aucun_feu")
        voies = lanes[a] if a is not None else lanes[int(e)]
        rows.append(
            {
                "edge_id": int(e),
                "approche": a,
                "pas_aval": pas,
                "raison": raison,
                "gc": gcv,
                "source_gc": src,
                "voies_ctrl": int(voies),
                "cap": s * voies * gcv,
            }
        )
    return pl.DataFrame(rows, schema_overrides={"approche": pl.Int64})


def _q(x: pl.Series, p: float):
    return None if x.len() == 0 else float(x.quantile(p, "nearest"))


def resume(x: pl.Series) -> dict:
    x = x.drop_nulls()
    return {
        "n": x.len(),
        "p10": _q(x, 0.1),
        "mediane": _q(x, 0.5),
        "p90": _q(x, 0.9),
        "max": None if x.len() == 0 else float(x.max()),
        "part_sup_0_9": None if x.len() == 0 else float((x > 0.9).mean()),
    }


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--phases", type=Path, required=True, help="audit --signals-audit du moteur")
    ap.add_argument("--plan-run", type=Path, default=cr.PROC / "feux_secteur_refA_v1.parquet")
    ap.add_argument("--plan-diag", type=Path, default=cr.PROC / "feux_secteur_refA_v3.parquet")
    ap.add_argument("--secteur", type=Path, default=cr.PROC / "secteur_magenta_score_v1.parquet")
    ap.add_argument("--params", type=Path, default=cr.PROC / "params.json")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)

    s = float(json.loads(a.params.read_text())["supply"]["saturation_flow_vphgpl"])
    if splits_guard.calage_scope() is None:
        raise SystemExit("fichier de split absent : audit refusé (calage seul, splits_guard)")
    days = sorted(cr.restrict_days(dp.jours_retenus(2025)))
    assert set(days) <= splits_guard.calage_scope()[0]
    se = cr.station_edges(pl.read_parquet(cr.SENSORS))
    se, _ = cr.sans_jumelles(se, cr.K3_PAIRES)
    ser = gs.series_secteur(se, cr.lire_secteur(a.secteur))
    ids = sorted(int(i) for i in ser["iu_ac"].unique().to_list())
    assert set(ids) <= splits_guard.score_scope()["calage"]
    aretes = sorted(int(e) for e in ser["edge_id"].unique().to_list())
    P = cr.POINTE

    # 1. états observés (heures-capteurs-jours) et simulés
    obs = (
        pl.scan_parquet(cr.COUNTS)
        .filter(
            pl.col("usable")
            & pl.col("iu_ac").is_in(ids)
            & pl.col("t_start_local").dt.date().is_in(days)
        )
        .with_columns(
            iu_ac=pl.col("iu_ac").cast(pl.Int64),
            hour=pl.col("t_start_local").dt.hour().cast(pl.Int64),
            jour=pl.col("t_start_local").dt.date(),
        )
        .group_by("iu_ac", "hour", "jour")
        .agg(
            q=pl.col("q").cast(pl.Float64).mean(),
            k=pl.col("k").cast(pl.Float64).mean() / 100.0,
            etat_ville=pl.col("etat_trafic").mode().first(),
        )
        .collect()
    )
    op = obs.filter(pl.col("hour").is_in(P))
    op_k = op.filter(pl.col("k") > 0)  # k = 0 partout : station sans occupation publiée
    sans_k = sorted(
        set(op["iu_ac"].to_list()) - set(op_k.group_by("iu_ac").agg(pl.len())["iu_ac"].to_list())
    )
    op_k = op_k.filter(~pl.col("iu_ac").is_in(sans_k))
    moy = op_k.group_by("iu_ac", "hour").agg(k=pl.col("k").mean(), q=pl.col("q").mean())
    par_heure = {int(h): parts_etats(op_k.filter(pl.col("hour") == h)["k"].to_numpy()) for h in P}
    par_serie = (
        op_k.with_columns(ns=(pl.col("k") >= 0.15))
        .group_by("iu_ac")
        .agg(part_non_fluide=pl.col("ns").mean(), k_med=pl.col("k").median(), n=pl.len())
        .sort(["part_non_fluide", "iu_ac"], descending=[True, False])
    )

    sim = pl.read_parquet(a.run, columns=["edge_id", "hour", "seed", "flow_veh", "occupancy"])
    sim = sim.with_columns(pl.col("edge_id").cast(pl.Int64), pl.col("hour").cast(pl.Int64))
    simp = sim.filter(pl.col("hour").is_in(P))
    eh = simp.group_by("edge_id", "hour").agg(
        q=pl.col("flow_veh").cast(pl.Float64).mean(), occ=pl.col("occupancy").mean()
    )
    ms = (
        ser.join(eh, on="edge_id")
        .group_by("iu_ac", "hour")
        .agg(occ=pl.col("occ").mean(), m=pl.col("q").mean())
        .filter(~pl.col("iu_ac").is_in(sans_k))
    )

    # 2. v/c : reproduction puis correction
    net = pl.read_parquet(cr.NETWORK).with_columns(pl.col("edge_id").cast(pl.Int64))
    pdiag = pl.read_parquet(a.plan_diag)
    gc_diag = (
        pdiag.group_by("edge_id")
        .agg(gc=(pl.col("green_s") / pl.col("cycle_s")).max())
        .with_columns(pl.col("edge_id").cast(pl.Int64))
    )
    vc_old = (
        eh.filter(pl.col("edge_id").is_in(aretes))
        .join(net.select("edge_id", "lanes"), on="edge_id")
        .join(gc_diag, on="edge_id", how="left")
        .with_columns(gc_connu=pl.col("gc").is_not_null(), gc=pl.col("gc").fill_null(1.0))
        .with_columns(vc=pl.col("q") / (s * pl.col("lanes") * pl.col("gc")))
    )
    phases = pl.read_csv(a.phases)
    gc = table_gc(pl.read_parquet(a.plan_run), phases)
    ctrl = vc_corrige(aretes, net, gc, s)
    q_ap = eh.rename({"edge_id": "approche", "q": "q_ap"}).select("approche", "hour", "q_ap")
    vc_new = (
        eh.filter(pl.col("edge_id").is_in(aretes))
        .join(ctrl, on="edge_id")
        .join(q_ap, on=["approche", "hour"], how="left")
        .with_columns(q_ctrl=pl.coalesce("q_ap", "q"))
        .with_columns(vc=pl.col("q_ctrl") / pl.col("cap"))
    )
    cap_serie = (
        ser.join(ctrl, on="edge_id")
        .join(net.select("edge_id", "lanes", "highway"), on="edge_id")
        .group_by("iu_ac")
        .agg(
            cap_min=pl.col("cap").min(),
            gc_min=pl.col("gc").min(),
            voies=pl.col("lanes").min(),
            highway=pl.col("highway").first(),
        )
    )
    vc_obs_j = op.join(cap_serie, on="iu_ac").with_columns(vc=pl.col("q") / pl.col("cap_min"))
    vc_obs_m = (
        op.group_by("iu_ac", "hour")
        .agg(q=pl.col("q").mean())
        .join(cap_serie, on="iu_ac")
        .with_columns(vc=pl.col("q") / pl.col("cap_min"))
    )
    vc_sim_serie = ms.join(cap_serie, on="iu_ac").with_columns(vc=pl.col("m") / pl.col("cap_min"))
    # v/c observé par état observé (le lien que l'audit cherche)
    lien = (
        vc_obs_j.join(op_k.select("iu_ac", "hour", "jour", "k"), on=["iu_ac", "hour", "jour"])
        .with_columns(etat=pl.col("k").map_batches(lambda x: pl.Series(cr.etat(x.to_numpy()))))
        .group_by("etat")
        .agg(
            n=pl.len(),
            vc_med=pl.col("vc").median(),
            q_par_voie_med=(pl.col("q") / pl.col("voies")).median(),
        )
        .sort("etat")
    )

    # 3. voies
    def voies(edges: list[int]) -> dict:
        n = net.filter(pl.col("edge_id").is_in(edges))
        return {
            "n": n.height,
            "source_voies": dict(n.group_by("source_voies").len().iter_rows()),
            "lanes_sup_osm": int((n["lanes"] > n["lanes_avant_v12c"]).sum()),
            "lanes_inf_osm": int((n["lanes"] < n["lanes_avant_v12c"]).sum()),
            "bdtopo_ok": int((n["bdtopo_statut"] == "ok").sum()),
            "lanes_ne_bdtopo": int(
                ((n["bdtopo_statut"] == "ok") & (n["lanes"] != n["bdtopo_voies"])).sum()
            ),
            "osm_ne_bdtopo": int(
                ((n["bdtopo_statut"] == "ok") & (n["lanes_avant_v12c"] != n["bdtopo_voies"])).sum()
            ),
            "voies": dict(n.group_by("lanes").len().sort("lanes").iter_rows()),
        }

    approches = sorted({int(x) for x in ctrl["approche"].drop_nulls().to_list()})

    # 4. enveloppe du débit observé par voie (toutes heures, jours de calage)
    env = (
        obs.join(cap_serie, on="iu_ac")
        .group_by("iu_ac")
        .agg(
            q95=pl.col("q").quantile(0.95, "nearest"),
            voies=pl.col("voies").first(),
            cap_min=pl.col("cap_min").first(),
            gc_min=pl.col("gc_min").first(),
        )
        .with_columns(q95_voie=pl.col("q95") / pl.col("voies"), r=pl.col("q95") / pl.col("cap_min"))
    )

    # table par série : ce qui sature à l'observé et l'offre du modèle au même endroit
    osm = (
        ser.join(net.select("edge_id", "lanes_avant_v12c"), on="edge_id")
        .group_by("iu_ac")
        .agg(voies_osm=pl.col("lanes_avant_v12c").min())
    )
    tab = (
        cap_serie.join(
            par_serie.select("iu_ac", "part_non_fluide", "k_med"), on="iu_ac", how="left"
        )
        .join(env.select("iu_ac", "q95", "q95_voie", "r"), on="iu_ac", how="left")
        .join(osm, on="iu_ac", how="left")
        .join(
            vc_obs_j.group_by("iu_ac").agg(vc_obs_p90=pl.col("vc").quantile(0.9, "nearest")),
            on="iu_ac",
            how="left",
        )
        .join(
            vc_sim_serie.group_by("iu_ac").agg(vc_sim_med=pl.col("vc").median()),
            on="iu_ac",
            how="left",
        )
        .sort(["part_non_fluide", "iu_ac"], descending=[True, False], nulls_last=True)
    )
    nf = op_k.filter(pl.col("k") >= 0.15).join(cap_serie, on="iu_ac")
    qv_nf = (nf["q"] / nf["voies"]).drop_nulls()

    out = {
        "table_series": tab.to_dicts(),
        "controle_pas_raison": ctrl.group_by("raison", "pas_aval")
        .len()
        .sort("raison", "pas_aval")
        .to_dicts(),
        "q_par_voie_heures_non_fluides": resume(qv_nf),
        "run": str(a.run),
        "run_sha16": _sha16(a.run),
        "phases_sha16": _sha16(a.phases),
        "plan_run": f"{a.plan_run.name} {_sha16(a.plan_run)}",
        "plan_diag": f"{a.plan_diag.name} {_sha16(a.plan_diag)}",
        "s": s,
        "jours_calage": len(days),
        "series": ids,
        "aretes_notees": len(aretes),
        "series_sans_k": sans_k,
        "obs_etats_jours": parts_etats(op_k["k"].to_numpy()),
        "obs_etats_par_heure": par_heure,
        "obs_etats_moyenne_jours": parts_etats(moy["k"].to_numpy()),
        "obs_etat_ville_pointe": dict(op_k.group_by("etat_ville").len().sort("etat_ville").rows()),
        "obs_par_serie": par_serie.to_dicts(),
        "sim_etats": parts_etats(ms["occ"].to_numpy()),
        "sim_occ_max": float(ms["occ"].max()),
        "vc_reproduit": {
            **resume(vc_old["vc"]),
            "aretes_gc_connu": int(vc_old.filter(pl.col("gc_connu"))["edge_id"].n_unique()),
        },
        "vc_corrige_sim": resume(vc_new["vc"]),
        "controle": {
            "raisons": dict(ctrl.group_by("raison").len().iter_rows()),
            "source_gc": dict(ctrl.group_by("source_gc").len().iter_rows()),
            "gc": resume(ctrl["gc"]),
            "aretes_approche_elles_memes": int((ctrl["pas_aval"] == 0).sum()),
        },
        "vc_sim_series": resume(vc_sim_serie["vc"]),
        "vc_obs_series_moyenne_jours": resume(vc_obs_m["vc"]),
        "vc_obs_series_jours": resume(vc_obs_j["vc"]),
        "vc_obs_par_etat_obs": lien.to_dicts(),
        "cap_series": cap_serie.sort("iu_ac").to_dicts(),
        "voies_aretes_notees": voies(aretes),
        "voies_approches": voies(approches),
        "enveloppe_q95": {
            "q95_par_voie": resume(env["q95_voie"]),
            "q95_sur_cap": resume(env["r"]),
        },
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(
        json.dumps(out, ensure_ascii=False, indent=1, default=str, sort_keys=True), encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in out.items() if k not in ("cap_series", "obs_par_serie")}))


if __name__ == "__main__":
    main()
