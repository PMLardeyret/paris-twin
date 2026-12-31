"""P4-nuit-2 (EXP-022) : tableau des temps des runs de `tools/p4n2_perf.sh` (bibliothèque standard).

Lit `results/perf/p4n2/<run>/{meta.txt,run.log}` : mur, CPU utilisateur + système, RSS max
(`/usr/bin/time -v`), charge avant le run, et par graine « demande+routage » et « simulation »
(sortie du CLI), SHA-256 du Parquet de sortie. Écrit un JSON (`--out`) et imprime un tableau.

Usage : python3 tools/p4n2_perf_table.py [--dir results/perf/p4n2] [--out .../perf_p4n2.json]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

RE_SEED = re.compile(
    r"^graine (\d+) .*?trajets=(\d+) .*?coinces=(\d+) .*?mur : demande\+routage ([\d.]+) s, "
    r"simulation ([\d.]+) s"
)


def wall_s(txt: str) -> float:
    m = re.search(r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\): ([\d:.]+)", txt)
    if not m:
        return float("nan")
    parts = [float(x) for x in m.group(1).split(":")]
    s = 0.0
    for p in parts:
        s = s * 60 + p
    return s


def num(txt: str, label: str) -> float:
    m = re.search(rf"{re.escape(label)}: ([\d.]+)", txt)
    return float(m.group(1)) if m else float("nan")


def parse(d: Path) -> dict:
    log = (d / "run.log").read_text(encoding="utf-8", errors="replace")
    meta = (d / "meta.txt").read_text(encoding="utf-8")
    seeds = [m.groups() for line in log.splitlines() if (m := RE_SEED.match(line))]
    pq = d / "edges_hourly.parquet"
    charge = re.search(r"charge ([\d.]+)", meta)
    fils = re.search(r"fils=(\d+)", meta)
    return {
        "run": d.name,
        "fils": int(fils.group(1)) if fils else None,
        "rc": re.search(r"rc=(\d+)", meta).group(1) if "rc=" in meta else None,
        "charge_1min_avant": float(charge.group(1)) if charge else None,
        "mur_s": wall_s(log),
        "cpu_s": num(log, "User time (seconds)") + num(log, "System time (seconds)"),
        "rss_mo": num(log, "Maximum resident set size (kbytes)") / 1024,
        "graines": [
            {
                "graine": int(s),
                "trajets": int(n),
                "coinces": int(c),
                "prep_s": float(p),
                "sim_s": float(x),
            }
            for s, n, c, p, x in seeds
        ],
        "parquet_sha256": hashlib.sha256(pq.read_bytes()).hexdigest() if pq.exists() else None,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", type=Path, default=Path("results/perf/p4n2"))
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    rows = [parse(d) for d in sorted(a.dir.iterdir()) if (d / "run.log").exists()]
    for r in rows:
        g = r["graines"]
        prep = sum(x["prep_s"] for x in g) / len(g) if g else float("nan")
        sim = sum(x["sim_s"] for x in g) / len(g) if g else float("nan")
        print(
            f"{r['run']:<14} fils={r['fils']!s:>2} rc={r['rc']} charge={r['charge_1min_avant']} "
            f"mur={r['mur_s']:.2f} cpu={r['cpu_s']:.1f} rss={r['rss_mo']:.0f}Mo "
            f"graines={len(g)} prep_moy={prep:.2f} sim_moy={sim:.2f} "
            f"sha={(r['parquet_sha256'] or '-')[:12]}"
        )
    # M3 : un lot = N processus lancés ensemble ; mur du lot = max des murs (départ commun)
    lots: dict[int, list[dict]] = {}
    for r in rows:
        if m := re.match(r"m3_n(\d+)_p\d+$", r["run"]):
            lots.setdefault(int(m.group(1)), []).append(r)
    agg = []
    for n, rs in sorted(lots.items()):
        sims = [g["sim_s"] for r in rs for g in r["graines"]]
        preps = [g["prep_s"] for r in rs for g in r["graines"]]
        agg.append(
            {
                "lot_m3_n": n,
                "processus": len(rs),
                "mur_lot_s": max(r["mur_s"] for r in rs),
                "cpu_s": sum(r["cpu_s"] for r in rs),
                "rss_total_mo": sum(r["rss_mo"] for r in rs),
                "prep_moy_s": sum(preps) / len(preps),
                "sim_moy_s": sum(sims) / len(sims),
                "sim_max_s": max(sims),
                "rc": sorted({r["rc"] for r in rs}),
            }
        )
    for x in agg:
        print(
            f"M3 N={x['lot_m3_n']:>2} mur_lot={x['mur_lot_s']:.2f} cpu={x['cpu_s']:.1f} "
            f"rss_total={x['rss_total_mo']:.0f}Mo prep_moy={x['prep_moy_s']:.2f} "
            f"sim_moy={x['sim_moy_s']:.2f} sim_max={x['sim_max_s']:.2f} rc={x['rc']}"
        )
    if a.out:
        a.out.write_text(
            json.dumps({"runs": rows, "lots_m3": agg}, indent=1) + "\n", encoding="utf-8"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
