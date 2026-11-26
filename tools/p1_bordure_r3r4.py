"""Mesure des réserves R3 et R4 (ADR008_validation_v1) sur la bordure du secteur Magenta.

Lecture seule, sans tirage, n'écrit rien et ne lit pas le fichier de splits. Affiche des effectifs,
jamais d'identifiant de station.

Usage (depuis pipeline/) :
    uv run python ../tools/p1_bordure_r3r4.py [--proc ../data/processed]

- R3 : la bordure de `tools/fiche_secteur_1.py` (l. 163-218) et de `tools/make_splits_adr008.py`
  (`roles_secteur`) prend toute station `usable` portant une arête d'entrée, sans filtre `observe`
  (`obs_edges` calculé puis inutilisé, fiche_1 l. 171). On recalcule les arêtes d'entrée « avec
  station » et les rôles de la règle A en ne gardant que les lignes `observe`.
- R4 : la règle « origine dehors, extrémité dedans » ignore les arêtes dont les deux extrémités
  sont hors fenêtre mais dont la géométrie traverse la fenêtre. On les compte (shapely,
  intersection de la polyligne avec le carré ADR-003) et on recalcule les rôles en les traitant
  comme des entrées.
Rôles recalculés par `make_splits_adr008.roles_secteur` (règle A, avant R-047), comparés à la
référence (même fonction, entrées d'origine).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
from shapely import LineString, box

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "pipeline"))

import make_splits_adr008 as ms

ROLES = ("fenetre", "entree", "pool", "k3_bordure", "bordure", "tenue", "calage")


def traversantes(net: pl.DataFrame) -> pl.DataFrame:
    """Arêtes dont l'origine ET l'extrémité sont hors fenêtre mais qui coupent la fenêtre."""
    carre = box(ms.X0, ms.Y0, ms.X0 + ms.COTE, ms.Y0 + ms.COTE)
    g = [np.asarray(json.loads(s), dtype=float) for s in net["geom_xy"].to_list()]
    u_in = ms.dans_fenetre([a[0, 0] for a in g], [a[0, 1] for a in g])
    v_in = ms.dans_fenetre([a[-1, 0] for a in g], [a[-1, 1] for a in g])
    coupe = np.array(
        [len(a) >= 2 and LineString(a).intersection(carre).length > 0 for a in g], dtype=bool
    )
    return net.filter(pl.Series(~u_in & ~v_in & coupe)).select(
        pl.col("edge_id").cast(pl.Int64), "length_m", "highway", "name"
    )


def comparer(ref: dict, var: dict) -> dict:
    return {
        r: {
            "ref": len(ref[r]),
            "var": len(var[r]),
            "entrent": len(var[r] - ref[r]),
            "sortent": len(ref[r] - var[r]),
        }
        for r in ROLES
    }


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--proc", type=Path, default=ms.PROC)
    a = ap.parse_args(argv)
    net = pl.read_parquet(a.proc / "network_paris_v12c_v3.parquet")
    se = pl.read_parquet(a.proc / "sensor_edges_v2.parquet")
    pr = pl.read_parquet(a.proc / "doublons_k3_paires.parquet")
    k3 = [(int(x), int(y)) for x, y in pr.select("a", "b").iter_rows()]
    ar = ms.aretes(net)
    t = ms.stations_v2(se, ar)
    base = se.filter(
        pl.col("usable") & (pl.col("kind") == "permanent") & pl.col("edge_id").is_not_null()
    ).select(
        pl.col("iu_ac").cast(pl.Int64),
        pl.col("edge_id").cast(pl.Int64),
        pl.col("observe").fill_null(False),
    )
    ref = ms.roles_secteur(t, k3)

    # ---- R3
    print("== R3 : filtre `observe`")
    print(
        f"lignes station-arête usable permanentes appariées : {base.height} ; "
        f"observe vrai : {int(base['observe'].sum())} ; stations : {base['iu_ac'].n_unique()}"
    )
    obs = base.filter("observe").select("iu_ac", "edge_id")
    ent = ar.filter("entree")
    sens = set(base["edge_id"].to_list())
    sens_obs = set(obs["edge_id"].to_list())
    e_ids = set(ent["edge_id"].to_list())
    print(
        f"arêtes d'entrée : {ent.height} ; avec station (sans filtre) : {len(e_ids & sens)} ; "
        f"avec station observe : {len(e_ids & sens_obs)}"
    )
    t_obs = t.join(obs, on=["iu_ac", "edge_id"], how="semi")
    var3 = ms.roles_secteur(t_obs, k3)
    for r, d in comparer(ref, var3).items():
        print(f"  {r} : {d}")

    # ---- R4
    print("== R4 : arêtes traversant la fenêtre (deux extrémités dehors)")
    tr = traversantes(net)
    tr_st = tr.filter(pl.col("edge_id").is_in(sorted(sens)))
    print(
        f"arêtes traversantes : {tr.height} ({tr['length_m'].sum():.0f} m) ; "
        f"avec station usable : {tr_st.height} ({tr_st['length_m'].sum():.0f} m)"
    )
    print(
        "  par highway :",
        tr.group_by("highway").agg(pl.len()).sort("len", descending=True).to_dicts(),
    )
    st_tr = set(t.filter(pl.col("edge_id").is_in(tr["edge_id"].to_list()))["iu_ac"].to_list())
    print(
        f"stations portant une arête traversante : {len(st_tr)} ; rôle de référence : "
        + ", ".join(
            f"{r} {len(st_tr & ref[r])}"
            for r in ("fenetre", "entree", "bordure", "calage", "tenue")
        )
        + f" ; hors fenêtre et hors entrée : {len(st_tr - ref['fenetre'] - ref['entree'])}"
    )
    t4 = t.with_columns(entree=pl.col("entree") | pl.col("edge_id").is_in(tr["edge_id"].to_list()))
    var4 = ms.roles_secteur(t4, k3)
    for r, d in comparer(ref, var4).items():
        print(f"  {r} : {d}")

    # ---- R3 + R4
    print("== R3 + R4")
    var34 = ms.roles_secteur(t4.join(obs, on=["iu_ac", "edge_id"], how="semi"), k3)
    for r, d in comparer(ref, var34).items():
        print(f"  {r} : {d}")
    chg = any(ref[r] != v[r] for v in (var3, var4, var34) for r in ("bordure", "tenue", "calage"))
    print(f"jeu de bordure / tenue / calage modifié par une variante : {'OUI' if chg else 'non'}")


if __name__ == "__main__":
    main()
