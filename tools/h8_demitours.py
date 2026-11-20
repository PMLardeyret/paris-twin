"""H8 (decision PM I3) : effet de la regle des demi-tours sur la pointe (avant / apres).

Lit, pour chaque run, le resume `summary.json` du CLI (`--summary`, criteres P1 par heure de la
simulation finale) et le journal des anneaux `rings.csv` (`--ring-log`, CSV
seed,iteration,t_s,ring,size,edge_id). Rapporte par graine puis en moyenne [min-max] :

- releves avec anneau en heures 7, 8, 9 et plus grand anneau (aretes) sur 7-9 h ;
- vitesse d'Edie de l'heure 8 (vehicule-km sortis / vehicule-heures presents, `criteria.rs`) ;
- vehicules en route a 8 h (fin de l'heure 7) et a la fin du run ;
- vehicules coinces cumules a la fin du run (et rapportes aux injectes) ;
- anneaux (releve x anneau, simulation finale, 7-9 h) contenant une arete et son arete
  inverse (meme couple de noeuds, sens oppose) : signature d'un demi-tour dans l'anneau.

Usage :
  python tools/h8_demitours.py --network data/processed/network_paris.parquet \
      --out sortie.json --run NOM=DOSSIER [--run ...]
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import pyarrow.parquet as pq

HEURES_ANNEAU = (7, 8, 9)


def reverse_pairs(network: Path) -> set[tuple[int, int]]:
    """Couples (e, f) d'edge_id tels que f relie les memes noeuds que e en sens oppose."""
    t = pq.read_table(network, columns=["edge_id", "u", "v"]).to_pydict()
    by_uv = defaultdict(list)
    for e, u, v in zip(t["edge_id"], t["u"], t["v"]):
        by_uv[(u, v)].append(e)
    out = set()
    for e, u, v in zip(t["edge_id"], t["u"], t["v"]):
        for f in by_uv.get((v, u), ()):
            out.add((e, f))
    return out


def ring_stats(rings_csv: Path, rev: set[tuple[int, int]]) -> dict[int, dict]:
    """Par graine : anneaux (releve, anneau) de la simulation finale en 7-9 h, et ceux qui
    contiennent un couple d'aretes inverses."""
    rings = defaultdict(set)
    with rings_csv.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["iteration"] != "final":
                continue
            h = int(float(r["t_s"]) // 3600)
            if h not in HEURES_ANNEAU:
                continue
            rings[(int(r["seed"]), float(r["t_s"]), int(r["ring"]))].add(int(r["edge_id"]))
    out = defaultdict(lambda: {"anneaux": 0, "avec_demi_tour": 0})
    for (seed, _, _), edges in rings.items():
        out[seed]["anneaux"] += 1
        if any((e, f) in rev for e in edges for f in edges if e < f):
            out[seed]["avec_demi_tour"] += 1
    return dict(out)


def seed_metrics(run: dict, rings: dict | None) -> dict:
    c = run["criteria"]
    by_h = {h["hour"]: h for h in c["heures"]}
    m = {"seed": run["seed"], "injectes": c["injectes_cumules"]}
    for h in HEURES_ANNEAU:
        m[f"releves_anneau_h{h}"] = by_h[h]["releves_anneau"] if h in by_h else None
    m["anneau_max_h7_9"] = max(
        (by_h[h]["anneau_max"] for h in HEURES_ANNEAU if h in by_h), default=None
    )
    m["edie_h8_kmh"] = by_h[8]["edie_kmh"] if 8 in by_h else None
    m["en_route_8h"] = by_h[7]["en_cours_fin"] if 7 in by_h else None
    m["en_route_fin"] = c["en_cours_fin"]
    m["coinces_fin"] = c["coinces_cumules"]
    m["coinces_pct"] = 100.0 * c["coinces_cumules"] / c["injectes_cumules"]
    if rings is not None:
        r = rings.get(run["seed"], {"anneaux": 0, "avec_demi_tour": 0})
        m["anneaux_h7_9"] = r["anneaux"]
        m["anneaux_avec_demi_tour_h7_9"] = r["avec_demi_tour"]
    return m


def summarize(per_seed: list[dict]) -> dict:
    keys = [k for k in per_seed[0] if k != "seed"]
    out = {}
    for k in keys:
        xs = [p[k] for p in per_seed if p[k] is not None]
        if not xs:
            out[k] = None
            continue
        out[k] = {"moyenne": sum(xs) / len(xs), "min": min(xs), "max": max(xs), "n": len(xs)}
    return out


def main(argv=None) -> dict:
    ap = argparse.ArgumentParser()
    ap.add_argument("--network", type=Path, required=True)
    ap.add_argument("--run", action="append", required=True, help="NOM=DOSSIER")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    rev = reverse_pairs(a.network)
    res = {}
    for spec in a.run:
        name, d = spec.split("=", 1)
        d = Path(d)
        runs = json.loads((d / "summary.json").read_text(encoding="utf-8"))
        rc = d / "rings.csv"
        rings = ring_stats(rc, rev) if rc.exists() else None
        per_seed = [seed_metrics(r, rings) for r in runs]
        res[name] = {"par_graine": per_seed, "resume": summarize(per_seed)}
    a.out.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    for name, r in res.items():
        print(f"== {name}")
        for k, s in r["resume"].items():
            if s is not None:
                print(f"  {k}: {s['moyenne']:.2f} [{s['min']:.2f}-{s['max']:.2f}] (n={s['n']})")
    return res


if __name__ == "__main__":
    main()
