"""Vérification INDÉPENDANTE d'une proposition de split : fuite spatiale à 200 m, jours, plis.

Usage (depuis pipeline/) :
    uv run python ../tools/verif_fuite_split.py <fichier_split.json> [--rayon 200]

Ce script n'importe RIEN de tools/make_splits.py ni de pipeline/ (recalcul séparé) : lecture de
data/processed/{sensor_edges,network_paris}.parquet et du JSON passé en argument, géométrie par
numpy (milieu de polyligne à mi-longueur, distances par matrice complète, sans arbre spatial ni
composantes connexes). Codes de sortie : 0 = tous les contrôles passent, 1 = au moins un échec.

Contrôles :
 1. jours : trois lots disjoints, mardi-jeudi 2025, jours exclus absents, effectifs 60/20/20
    (arrondi au plus proche) ;
 2. plis : 10 plis disjoints dont l'union = stations permanentes `usable` de sensor_edges ;
 3. FUITE : pour chaque paire de stations de plis différents, distance minimale entre milieux de
    leurs arêtes (toutes les arêtes de chaque station) ; échec si <= rayon, ou si deux stations de
    plis différents partagent une arête ou portent des arêtes inverses ;
 4. plis tenus à l'écart : 2 plis, tirage reproductible depuis la graine consignée.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"


def milieu(coords: list) -> tuple[float, float]:
    """Point à mi-longueur d'une polyligne."""
    p = np.asarray(coords, dtype=float)
    seg = np.hypot(*np.diff(p, axis=0).T)
    tot = seg.sum()
    if tot == 0:
        return float(p[0, 0]), float(p[0, 1])
    cible, cum = tot / 2, 0.0
    for i, s in enumerate(seg):
        if cum + s >= cible:
            f = (cible - cum) / s
            x = p[i, 0] + f * (p[i + 1, 0] - p[i, 0])
            y = p[i, 1] + f * (p[i + 1, 1] - p[i, 1])
            return float(x), float(y)
        cum += s
    return float(p[-1, 0]), float(p[-1, 1])


def charger(proc: Path) -> pl.DataFrame:
    """Lignes (iu_ac, edge_id, u, v, mx, my) des stations permanentes usable."""
    se = pl.read_parquet(proc / "sensor_edges.parquet")
    se = se.filter(
        (pl.col("kind") == "permanent") & pl.col("usable") & pl.col("iu_ac").is_not_null()
    )
    se = se.select(pl.col("iu_ac").cast(pl.Int64), pl.col("edge_id").cast(pl.Int64)).unique()
    se = se.filter(pl.col("edge_id").is_not_null())
    net = pl.read_parquet(proc / "network_paris.parquet", columns=["edge_id", "u", "v", "geom_xy"])
    net = net.with_columns(pl.col("edge_id").cast(pl.Int64))
    t = se.join(net, on="edge_id", how="left").sort("iu_ac", "edge_id")
    if t["geom_xy"].null_count():
        raise SystemExit("arête de station absente du réseau")
    xy = np.array([milieu(json.loads(g)) for g in t["geom_xy"]])
    return t.with_columns(mx=pl.Series(xy[:, 0]), my=pl.Series(xy[:, 1])).drop("geom_xy")


class Rapport:
    def __init__(self) -> None:
        self.echecs: list[str] = []

    def ok(self, cond: bool, msg: str) -> None:
        print(("  [OK]    " if cond else "  [ECHEC] ") + msg)
        if not cond:
            self.echecs.append(msg)


def controle_jours(prop: dict, r: Rapport) -> None:
    print("1. Jours")
    lots = {k: [dt.date.fromisoformat(d) for d in v] for k, v in prop["jours"].items()}
    tous = [d for v in lots.values() for d in v]
    r.ok(
        len(tous) == len(set(tous)), f"lots disjoints ({len(tous)} jours, {len(set(tous))} uniques)"
    )
    r.ok(all(d.year == 2025 and d.weekday() in (1, 2, 3) for d in tous), "tous mardi-jeudi 2025")
    for e in prop.get("jours_exclus", []):
        r.ok(dt.date.fromisoformat(e) not in tous, f"jour exclu absent : {e}")
    n = len(tous)
    att = {"calage": int(np.floor(0.6 * n + 0.5)), "validation": int(np.floor(0.2 * n + 0.5))}
    att["reserve"] = n - att["calage"] - att["validation"]
    got = {k: len(v) for k, v in lots.items()}
    r.ok(got == att, f"effectifs 60/20/20 attendus {att}, lus {got}")


def controle_plis(prop: dict, t: pl.DataFrame, rayon: float, r: Rapport) -> None:
    print("2. Plis de stations")
    plis = {int(k): v for k, v in prop["stations"]["plis"].items()}
    toutes = [s for v in plis.values() for s in v]
    stations = sorted(t["iu_ac"].unique().to_list())
    r.ok(len(toutes) == len(set(toutes)), f"plis disjoints ({len(toutes)} affectations)")
    r.ok(sorted(toutes) == stations, f"union = stations usables de sensor_edges ({len(stations)})")
    print("  tailles :", {k: len(v) for k, v in sorted(plis.items())})
    pli_de = {s: k for k, v in plis.items() for s in v}

    print(f"3. Fuite spatiale (rayon {rayon:g} m, tous couples d'arêtes, matrice complète)")
    xy = np.column_stack([t["mx"].to_numpy(), t["my"].to_numpy()])
    own = t["iu_ac"].to_numpy()
    pli_l = np.array([pli_de.get(int(s), -1) for s in own])
    d = np.hypot(xy[:, None, 0] - xy[None, :, 0], xy[:, None, 1] - xy[None, :, 1])
    autre = pli_l[:, None] != pli_l[None, :]
    close = (d <= rayon) & autre
    paires = {
        (int(min(own[i], own[j])), int(max(own[i], own[j]))) for i, j in zip(*np.nonzero(close))
    }
    r.ok(not paires, f"paires de stations de plis différents à <= {rayon:g} m : {len(paires)}")
    for a, b in sorted(paires)[:10]:
        print(f"      paire {a} (pli {pli_de[a]}) - {b} (pli {pli_de[b]})")
    par_e: dict[int, set[int]] = {}
    for s, e in zip(own, t["edge_id"]):
        par_e.setdefault(int(e), set()).add(int(s))
    meme = sum(1 for g in par_e.values() if len({pli_de[s] for s in g}) > 1)
    r.ok(meme == 0, f"arêtes portant des stations de plis différents : {meme}")
    uv = {(int(u), int(v)): int(s) for s, u, v in zip(own, t["u"], t["v"])}
    inv = sum(1 for (u, v), s in uv.items() if (v, u) in uv and pli_de[s] != pli_de[uv[(v, u)]])
    r.ok(inv == 0, f"couples d'arêtes inverses dans deux plis : {inv}")
    mini = np.where(autre, d, np.inf).min(axis=1)
    marge = {int(own[i]) for i in np.nonzero((mini > rayon) & (mini <= 2 * rayon))[0]}
    print(f"  distance minimale à une station d'un autre pli : médiane {np.median(mini):.0f} m, ")
    print(
        f"  minimum {mini.min():.0f} m ; stations entre {rayon:g} et {2 * rayon:g} m : {len(marge)}"
    )

    print("4. Plis tenus à l'écart")
    ec = prop["stations"]["plis_tenus_a_l_ecart"]
    graine = prop["stations"].get("graine_tirage_plis_ecart")
    r.ok(isinstance(ec, list) and len(ec) == 2, f"2 plis tenus à l'écart : {ec}")
    if graine is not None and isinstance(ec, list):
        tir = np.random.default_rng(graine).choice(10, 2, replace=False)
        ref = sorted(int(k) + 1 for k in tir)
        r.ok(ref == sorted(ec), f"tirage reproduit depuis la graine {graine} : {ref}")
        tenus = np.isin(pli_l, ec)
        sub = np.where(tenus[:, None] & ~tenus[None, :], d, np.inf)
        n_t = len({int(s) for s in own[tenus]})
        print(
            f"  {n_t} stations tenues à l'écart ; distance minimale écart -> calage : {sub.min():.0f} m"
        )
    else:
        r.ok(False, "graine du tirage absente du JSON")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("splits", type=Path, help="JSON de split à vérifier (proposition ou final)")
    ap.add_argument("--rayon", type=float, default=200.0)
    ap.add_argument("--proc", type=Path, default=PROC)
    a = ap.parse_args(argv)
    raw = a.splits.read_bytes()
    print(f"Fichier : {a.splits}\nSHA-256 : {hashlib.sha256(raw).hexdigest()}")
    prop = json.loads(raw)
    r = Rapport()
    controle_jours(prop, r)
    controle_plis(prop, charger(a.proc), a.rayon, r)
    verdict = "TOUS LES CONTROLES PASSENT" if not r.echecs else f"{len(r.echecs)} ECHEC(S)"
    print("\nRESULTAT : " + verdict)
    for e in r.echecs:
        print("  -", e)
    return 1 if r.echecs else 0


if __name__ == "__main__":
    sys.exit(main())
