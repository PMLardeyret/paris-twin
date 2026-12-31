"""P4-nuit-4 (EXP-024) : tableau des runs results/p4n4/* (fin de l'heure 9 = 9 h 59).

Usage : python tools/p4n4_table.py [--out results/p4n4/table.json]. Lit summary.json, rings.csv et
meta.txt ; le nom du premier anneau vient du reseau (colonne `name`, si presente).
"""

import csv
import json
import sys
from pathlib import Path

import polars as pl

R = Path(__file__).resolve().parents[1] / "results" / "p4n4"
NET = Path("/home/pm/projets/paris-twin/data/processed/network_paris_v12c_v2.parquet")


def main() -> int:
    net = pl.read_parquet(NET)
    nom = (
        dict(zip(net["edge_id"].to_list(), net["name"].to_list())) if "name" in net.columns else {}
    )
    rows = []
    for d in sorted(p for p in R.iterdir() if (p / "summary.json").exists()):
        for s in json.loads((d / "summary.json").read_text()):
            res = s["result"]
            h9 = next(h for i, h in enumerate(res["hours"]) if res["first_hour"] + i == 9)
            fin = res["hours"][-1]
            ring = []
            with open(d / "rings.csv") as f:
                for r in csv.DictReader(f):
                    if int(r["seed"]) == s["seed"] and r["ring"] == "0":
                        if ring and float(r["t_s"]) != ring[0][0]:
                            break
                        ring.append((float(r["t_s"]), int(r["edge_id"])))
            noms = sorted({str(nom.get(e)) for _, e in ring})[:6]
            fr = res["first_ring_s"]
            rows.append(
                {
                    "run": d.name,
                    "graine": s["seed"],
                    "injectes_9h59": h9["injectes_cumules"],
                    "arrives_9h59": h9["injectes_cumules"] - h9["en_cours_fin"],
                    "en_cours_9h59": h9["en_cours_fin"],
                    "coinces_9h59": h9["coinces_cumules"],
                    "coinces_fin_vidange": fin["coinces_cumules"],
                    "occurrences_regle_coince": res["stuck_total"],
                    "premier_anneau": None
                    if fr is None
                    else f"{int(fr // 3600)}:{int(fr % 3600 // 60):02d}",
                    "premier_anneau_s": fr,
                    "taille_premier_anneau": len(ring),
                    "noms_premier_anneau": noms,
                    "anneau_max": max(h["anneau_max"] for h in res["hours"]),
                    "conservation": all(
                        h["injectes_cumules"] >= h["en_cours_fin"] for h in res["hours"]
                    )
                    and res["departed"] == res["arrived"] + res["en_cours"],
                    "sim_mur_s": s["sim_wall_s"],
                    "prep_mur_s": s["prep_wall_s"],
                }
            )
    for r in rows:
        print(
            f"{r['run']:<26} g{r['graine']} inj {r['injectes_9h59']:>7} arr {r['arrives_9h59']:>7} "
            f"cours {r['en_cours_9h59']:>7} coinc {r['coinces_9h59']:>6} anneau1 {r['premier_anneau']} "
            f"({r['taille_premier_anneau']}) max {r['anneau_max']} cons {r['conservation']} "
            f"sim {r['sim_mur_s']:.1f}s {r['noms_premier_anneau'][:3]}"
        )
    if len(sys.argv) > 2 and sys.argv[1] == "--out":
        Path(sys.argv[2]).write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
