"""H10 (décision PM K2) : audit des phases de feux, croisé avec les anneaux de pointe.

Entrées :
  - CSV d'audit du moteur (`cli --signals-audit`, une ligne par branche entrante de chaque nœud à
    feux : phase, vert, part de vert effectif g/C, calculés par `SignalTable::audit` sur la table
    réellement simulée) ;
  - journal des anneaux du run (`cli --ring-log` : seed, iteration, t_s, ring, size, edge_id) ;
  - réseau (`network_paris.parquet` : edge_id, u, v, name).

Définitions (brief K2) :
  - branche = arête entrante d'un nœud à feux ;
  - branche mal servie = sans phase, ou part de vert effectif < `--seuil-vert` (0,10, brief K2) ;
  - arête d'anneau « en aval » d'une branche mal servie b = arête qui sort du nœud où entre b ;
  - anneaux de pointe = relevés de la simulation finale (`iteration = final`) avec t_s dans
    [`--pointe-debut-h`, `--pointe-fin-h`) ; l'ensemble des arêtes d'anneau est l'union sur les
    graines (et sa version par graine).

Sorties : CSV par branche et JSON de synthèse (chemins en argument).

Usage (depuis pipeline/) :
  uv run python ../tools/h10_phases.py --phases ../results/sim/H10_phases/reference/phases.csv \
      --rings ../results/sim/H10_phases/reference/rings.csv \
      --network ../data/processed/network_paris.parquet \
      --out-csv ../docs/reports/H10_phases_v1.csv --out-json ../results/audit/H10/H10_phases.json
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import polars as pl

SEUIL_VERT = 0.10  # brief K2 (décision PM) : branche mal servie si part de vert < 10 %
SEUIL_BRANCHES = 5  # brief K2 : carrefours >= 5 branches
SEUIL_DECISION = 0.30  # brief K2 : correction testée si > 30 % des arêtes d'anneau en aval


def load_rings(path: Path, debut_h: float, fin_h: float) -> list[dict]:
    """Relevés d'anneau de la simulation finale dans la fenêtre [debut_h, fin_h)."""
    out = []
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            t = float(r["t_s"])
            if r["iteration"] == "final" and debut_h * 3600 <= t < fin_h * 3600:
                out.append({"seed": int(r["seed"]), "t_s": t, "edge_id": int(r["edge_id"])})
    return out


def audit(
    phases: pl.DataFrame,
    rings: list[dict],
    net: pl.DataFrame,
    seuil_vert: float = SEUIL_VERT,
    seuil_branches: int = SEUIL_BRANCHES,
) -> tuple[pl.DataFrame, dict]:
    """Tableau par branche et synthèse (parts d'arêtes d'anneau en aval d'une branche mal servie)."""
    ph = phases.with_columns(
        sans_phase=pl.col("phase").is_null(),
        vert_faible=pl.col("green_share").is_not_null() & (pl.col("green_share") < seuil_vert),
        carrefour_ge5=pl.col("n_branches") >= seuil_branches,
    ).with_columns(mal_servie=pl.col("sans_phase") | pl.col("vert_faible"))

    node_of_from = dict(zip(net["edge_id"].to_list(), net["u"].to_list(), strict=True))
    name = dict(zip(net["edge_id"].to_list(), net["name"].to_list(), strict=True))

    # Relevés d'anneau par arête (nombre de couples (graine, t_s)) et ensembles par graine.
    rel = defaultdict(set)
    par_graine = defaultdict(set)
    for r in rings:
        rel[r["edge_id"]].add((r["seed"], r["t_s"]))
        par_graine[r["seed"]].add(r["edge_id"])
    ring_edges = set(rel)

    noeuds_mal = set(ph.filter(pl.col("mal_servie"))["node_id"].to_list())
    noeuds_ge5 = set(ph.filter(pl.col("carrefour_ge5"))["node_id"].to_list())
    noeuds_feu = set(ph["node_id"].to_list())

    def part(edges: set[int], noeuds: set[int]) -> dict:
        n_aval = sum(1 for e in edges if node_of_from.get(e) in noeuds)
        return {
            "aretes_anneau": len(edges),
            "aretes_en_aval": n_aval,
            "part": (n_aval / len(edges)) if edges else None,
        }

    branches_anneau = ring_edges & set(ph["edge_id"].to_list())
    shares_ring = ph.filter(pl.col("edge_id").is_in(list(branches_anneau)))["green_share"]
    rows = ph.with_columns(
        name=pl.col("edge_id").replace_strict(name, default=None, return_dtype=pl.String),
        releves_anneau_pointe=pl.col("edge_id").replace_strict(
            {e: len(s) for e, s in rel.items()}, default=0, return_dtype=pl.Int64
        ),
    )
    nodes = ph.group_by("node_id").agg(
        pl.first("n_branches"), pl.first("n_phases_servies"), pl.first("cycle_s")
    )
    synth = {
        "seuil_vert": seuil_vert,
        "seuil_branches": seuil_branches,
        "seuil_decision": SEUIL_DECISION,
        "noeuds_a_feux": nodes.height,
        "branches": ph.height,
        "branches_sans_phase": int(ph["sans_phase"].sum()),
        "branches_vert_faible": int(ph["vert_faible"].sum()),
        "branches_mal_servies": int(ph["mal_servie"].sum()),
        "part_de_vert_min": ph["green_share"].min(),
        "part_de_vert_p01": ph["green_share"].quantile(0.01, "linear"),
        "part_de_vert_mediane": ph["green_share"].median(),
        "part_de_vert_max": ph["green_share"].max(),
        "carrefours_ge5": nodes.filter(pl.col("n_branches") >= seuil_branches).height,
        "branches_par_carrefour": {
            str(k): v for k, v in nodes["n_branches"].value_counts().sort("n_branches").iter_rows()
        },
        "phases_servies_par_carrefour": {
            str(k): v
            for k, v in nodes["n_phases_servies"]
            .value_counts()
            .sort("n_phases_servies")
            .iter_rows()
        },
        "cycles": {
            f"{k:.1f}": v for k, v in nodes["cycle_s"].value_counts().sort("cycle_s").iter_rows()
        },
        "releves_anneau": len({(r["seed"], r["t_s"]) for r in rings}),
        "aval_mal_servie_union": part(ring_edges, noeuds_mal),
        "aval_mal_servie_par_graine": {
            str(s): part(es, noeuds_mal) for s, es in sorted(par_graine.items())
        },
        "anneau_qui_sont_des_branches": len(branches_anneau),
        "anneau_qui_sont_des_branches_mal_servies": int(
            ph.filter(pl.col("edge_id").is_in(list(branches_anneau)))["mal_servie"].sum()
        ),
        "part_de_vert_branches_anneau_min": shares_ring.min(),
        "part_de_vert_branches_anneau_mediane": shares_ring.median(),
        "aval_carrefour_ge5_union": part(ring_edges, noeuds_ge5),
        "aval_carrefour_a_feux_union": part(ring_edges, noeuds_feu),
    }
    synth["correction_requise"] = bool(
        synth["aval_mal_servie_union"]["part"] is not None
        and synth["aval_mal_servie_union"]["part"] > SEUIL_DECISION
    )
    return rows, synth


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--phases", type=Path, required=True)
    ap.add_argument("--rings", type=Path, required=True)
    ap.add_argument("--network", type=Path, required=True)
    ap.add_argument("--pointe-debut-h", type=float, default=7.0)
    ap.add_argument("--pointe-fin-h", type=float, default=10.0)
    ap.add_argument("--out-csv", type=Path, required=True)
    ap.add_argument("--out-json", type=Path, required=True)
    a = ap.parse_args(argv)
    phases = pl.read_csv(a.phases)
    net = pl.read_parquet(a.network, columns=["edge_id", "u", "v", "name"])
    rings = load_rings(a.rings, a.pointe_debut_h, a.pointe_fin_h)
    rows, synth = audit(phases, rings, net)
    synth["fenetre_pointe_h"] = [a.pointe_debut_h, a.pointe_fin_h]
    a.out_csv.parent.mkdir(parents=True, exist_ok=True)
    a.out_json.parent.mkdir(parents=True, exist_ok=True)
    rows.write_csv(a.out_csv)
    a.out_json.write_text(json.dumps(synth, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(synth["aval_mal_servie_union"]), synth["branches_mal_servies"])


if __name__ == "__main__":
    main()
