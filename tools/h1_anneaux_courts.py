"""P1-H (H1) : les anneaux de files pleines sont-ils sur-representes en aretes courtes ?

Lit le journal des anneaux du CLI (`--ring-log`, CSV seed,iteration,t_s,ring,size,edge_id), le
reseau et, pour la reference « aretes chargees », le Parquet horaire du run. Compare la longueur
et le stockage des aretes d'anneaux a la distribution du reseau ; test exact unilateral
(hypergeometrique, equivalent du test de Fisher) sur la part d'aretes < 20 m et < 30 m.

Stockage moteur = max(m, floor(longueur x voies / jam_spacing_m)), m = 1 (reference) :
`engine/core/src/network.rs`, `EdgeConsts::new`.

Usage :
  python tools/h1_anneaux_courts.py --network data/processed/network_paris.parquet \
      --params engine/core/tests/data/params_v1.json --out sortie.json \
      --run NOM=DOSSIER [--run ...]

Chaque DOSSIER contient rings.csv et edges_hourly.parquet (et iter0.parquet si present).
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

import pyarrow.parquet as pq

SEUILS_M = (20.0, 30.0)
QUANTILES = (0.10, 0.25, 0.50, 0.75, 0.90)


def quantile(xs: list[float], q: float) -> float:
    """Quantile par interpolation lineaire (methode 7 de Hyndman-Fan, defaut numpy)."""
    s = sorted(xs)
    if not s:
        return float("nan")
    h = (len(s) - 1) * q
    lo = math.floor(h)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (h - lo) * (s[hi] - s[lo])


def log_comb(n: int, k: int) -> float:
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def hypergeom_sf(k: int, big_n: int, big_k: int, n: int) -> float:
    """P(X >= k), X ~ Hypergeometrique(population big_n, succes big_k, tirages n)."""
    lo = max(k, 0)
    hi = min(big_k, n)
    if lo > hi:
        return 0.0
    den = log_comb(big_n, n)
    terms = [
        log_comb(big_k, i) + log_comb(big_n - big_k, n - i) - den
        for i in range(lo, hi + 1)
        if n - i <= big_n - big_k
    ]
    if not terms:
        return 0.0
    m = max(terms)
    return min(1.0, math.exp(m) * sum(math.exp(t - m) for t in terms))


def describe(ids: list[int], length: dict[int, float], storage: dict[int, int]) -> dict:
    ls = [length[e] for e in ids]
    st = [storage[e] for e in ids]
    out = {"n": len(ids)}
    for q in QUANTILES:
        out[f"q{int(q * 100):02d}_m"] = round(quantile(ls, q), 1)
    for s in SEUILS_M:
        out[f"part_lt{int(s)}m"] = round(sum(x < s for x in ls) / len(ls), 4) if ls else None
    for s in (1, 2, 3):
        out[f"part_stock_le{s}"] = round(sum(x <= s for x in st) / len(st), 4) if st else None
    out["stock_median"] = quantile([float(x) for x in st], 0.5) if st else None
    return out


def test_court(ring: set[int], base: set[int], length: dict[int, float], seuil: float) -> dict:
    """Test exact unilateral : les aretes d'anneaux (sous-ensemble de base) sont-elles plus
    souvent < seuil que les aretes de base ? n, k, N, K explicites."""
    ring = ring & base
    big_n = len(base)
    big_k = sum(length[e] < seuil for e in base)
    n = len(ring)
    k = sum(length[e] < seuil for e in ring)
    attendu = n * big_k / big_n if big_n else float("nan")
    return {
        "seuil_m": seuil,
        "N_base": big_n,
        "K_base_courtes": big_k,
        "n_anneau": n,
        "k_anneau_courtes": k,
        "attendu": round(attendu, 1),
        "rapport_obs_attendu": round(k / attendu, 3) if attendu else None,
        "p_unilateral_sur_rep": hypergeom_sf(k, big_n, big_k, n),
    }


def load_rings(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [
            {
                "seed": int(r["seed"]),
                "iteration": r["iteration"],
                "t_s": float(r["t_s"]),
                "ring": int(r["ring"]),
                "size": int(r["size"]),
                "edge_id": int(r["edge_id"]),
            }
            for r in csv.DictReader(f)
        ]


def charged_edges(parquet: Path, hours: set[int], fill_min: float) -> set[int]:
    """Aretes dont le remplissage du stock atteint `fill_min` sur au moins une (heure, graine)."""
    t = pq.read_table(parquet, columns=["edge_id", "hour", "storage_fill"]).to_pylist()
    return {r["edge_id"] for r in t if r["hour"] in hours and r["storage_fill"] >= fill_min}


def analyse_group(rows, length, storage, all_edges, charged, attrs) -> dict:
    ids = sorted({r["edge_id"] for r in rows})
    occ = [r["edge_id"] for r in rows]
    rings = defaultdict(list)
    for r in rows:
        rings[(r["seed"], r["t_s"], r["ring"])].append(r["edge_id"])
    distinct = defaultdict(int)
    for v in rings.values():
        distinct[tuple(sorted(v))] += 1
    small = sorted(
        ({"aretes": list(k), "releves": c} for k, c in distinct.items() if len(k) <= 5),
        key=lambda d: (-d["releves"], d["aretes"]),
    )
    for d in small:
        d["details"] = [attrs[e] for e in d["aretes"]]
    out = {
        "releves_anneau": len({(r["seed"], r["t_s"]) for r in rows}),
        "anneaux_releves": len(rings),
        "anneaux_distincts": len(distinct),
        "taille_mediane_anneaux": quantile([float(len(v)) for v in rings.values()], 0.5)
        if rings
        else None,
        "aretes_distinctes": describe(ids, length, storage),
        "aretes_ponderees_par_releve": describe(occ, length, storage),
        "petits_anneaux_le5": small[:20],
        "tests": {},
    }
    if ids:
        s = set(ids)
        for seuil in SEUILS_M:
            out["tests"][f"reseau_lt{int(seuil)}"] = test_court(s, all_edges, length, seuil)
            if charged:
                out["tests"][f"chargees_lt{int(seuil)}"] = test_court(s, charged, length, seuil)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--network", type=Path, required=True)
    ap.add_argument("--params", type=Path, required=True)
    ap.add_argument("--run", action="append", required=True, help="NOM=DOSSIER")
    ap.add_argument("--fill-min", type=float, default=0.5)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    jam = json.loads(a.params.read_text(encoding="utf-8"))["vehicle"]["jam_spacing_m"]
    net = pq.read_table(
        a.network, columns=["edge_id", "length_m", "lanes", "highway", "name", "osm_way_id"]
    ).to_pylist()
    length = {r["edge_id"]: r["length_m"] for r in net}
    storage = {
        r["edge_id"]: max(1, math.floor(r["length_m"] * max(r["lanes"], 1) / jam)) for r in net
    }
    attrs = {
        r["edge_id"]: {
            "edge_id": r["edge_id"],
            "osm_way_id": r["osm_way_id"],
            "highway": r["highway"],
            "name": r["name"],
            "longueur_m": round(r["length_m"], 1),
            "voies": r["lanes"],
            "stockage": storage[r["edge_id"]],
        }
        for r in net
    }
    all_edges = set(length)
    res = {
        "jam_spacing_m": jam,
        "reseau": describe(sorted(all_edges), length, storage),
        "runs": {},
    }
    for spec in a.run:
        name, d = spec.split("=", 1)
        d = Path(d)
        rows = load_rings(d / "rings.csv")
        groups = defaultdict(list)
        for r in rows:
            h = int(r["t_s"] // 3600)
            groups[(r["iteration"], h)].append(r)
            groups[(r["iteration"], "toutes")].append(r)
        run = {}
        for (it, h), g in sorted(groups.items(), key=lambda x: (x[0][0], str(x[0][1]))):
            pq_path = d / ("edges_hourly.parquet" if it == "final" else "iter0.parquet")
            hours = {h} if h != "toutes" else {int(r["t_s"] // 3600) for r in g}
            charged = charged_edges(pq_path, hours, a.fill_min) if pq_path.exists() else set()
            key = f"it{it}_h{h}"
            run[key] = analyse_group(g, length, storage, all_edges, charged, attrs)
            run[key]["n_aretes_chargees"] = len(charged)
        res["runs"][name] = run
    a.out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"ecrit {a.out}")


if __name__ == "__main__":
    main()
