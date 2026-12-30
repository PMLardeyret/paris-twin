"""P4-nuit-3 (ADR-011, étape 3) : planchers piétons des plans de référence du secteur, pour l'AG.

Pour chaque (nœud, phase) d'un fichier de plans (format `twin_core::signals::read_plans`), le
plancher du vert affiché de `pipeline.plancher_pieton.planchers_phases` (IISR 6e partie art. 110 C,
constantes de `docs/params_proposal.toml`, largeurs BD TOPO), intervert = jaune + rouge intégral
des paramètres. Sortie Parquet lue par `twin_core::ga_sector::read_floors` : `node_id`, `phase`,
`plancher_s` (nul = largeur inconnue, pas de plancher), `traversee_m`, `aretes_sans_largeur` ; et
un JSON des empreintes à côté (`<sortie>.json`).

HORS GO v2 : refuse tout chemin de la liste `.usine/nuit_gelees.txt` du dépôt parent (seule la
liste est lue) et n'écrase rien.

Usage (depuis pipeline/) :
    uv run python ../tools/p4n3_planchers.py --parent /home/pm/projets/paris-twin \
        --plans /home/pm/projets/paris-twin/data/processed/feux_secteur_refA_v2.parquet \
        --network /home/pm/projets/paris-twin/data/processed/network_paris_v12c_v2.parquet \
        --bdtopo ../data/raw/bdtopo/troncon_de_route_75_2026-11-21.geojson \
        --params-json ../data/processed/p4n2/params_p4n2.json \
        --out ../data/processed/p4n3/planchers_refA_v2.parquet
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from pipeline import plancher_pieton as pp


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def gelees(parent: Path) -> set[Path]:
    """Chemins absolus de la liste des fichiers gelés (la liste seule est lue)."""
    lst = parent / ".usine" / "nuit_gelees.txt"
    return {(parent / x.strip()).resolve() for x in lst.read_text().splitlines() if x.strip()}


def garde(p: Path, interdits: set[Path]) -> Path:
    if Path(p).resolve() in interdits:
        raise SystemExit(f"refus : {p} est une entrée gelée du GO v2")
    return Path(p)


def phases_par_noeud(plans: pl.DataFrame) -> dict[int, list[list[int]]]:
    """{node_id: arêtes servies par phase 0..n-1} ; refus si les phases ne sont pas 0..n-1."""
    out: dict[int, list[list[int]]] = {}
    for node, g in plans.group_by("node_id", maintain_order=True):
        nid = int(node[0])
        ks = sorted(set(g["phase"].to_list()))
        if ks != list(range(len(ks))):
            raise ValueError(f"nœud {nid} : phases non numérotées 0..n-1 ({ks})")
        ph: list[list[int]] = [[] for _ in ks]
        for k, e in g.select("phase", "edge_id").iter_rows():
            if e is not None:
                ph[int(k)].append(int(e))
        out[nid] = ph
    return dict(sorted(out.items()))


def construire(
    plans: pl.DataFrame, largeur: dict[int, float], regle: pp.Regle, intervert: float
) -> pl.DataFrame:
    rows = []
    for nid, ph in phases_par_noeud(plans).items():
        for k, (f, lk, sans) in enumerate(pp.planchers_phases(ph, largeur, regle, intervert)):
            rows.append(
                {
                    "node_id": nid,
                    "phase": k,
                    "plancher_s": f,
                    "traversee_m": lk,
                    "aretes_sans_largeur": sans,
                }
            )
    return pl.DataFrame(
        rows,
        schema={
            "node_id": pl.Int64,
            "phase": pl.Int64,
            "plancher_s": pl.Float64,
            "traversee_m": pl.Float64,
            "aretes_sans_largeur": pl.Int64,
        },
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--parent", type=Path, required=True)
    ap.add_argument("--plans", type=Path, required=True)
    ap.add_argument("--network", type=Path, required=True)
    ap.add_argument("--bdtopo", type=Path, required=True)
    ap.add_argument("--params-json", type=Path, required=True)
    ap.add_argument("--proposal", type=Path, default=pp.PROPOSAL)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    interdits = gelees(a.parent)
    entrees = [a.plans, a.network, a.bdtopo, a.params_json, a.proposal]
    for p in entrees + [a.out]:
        garde(p, interdits)
    stats_path = a.out.with_suffix(".json")
    if a.out.exists() or stats_path.exists():
        raise SystemExit(f"refus : {a.out} ou {stats_path} existe (rien n'est écrasé)")
    sig = json.loads(a.params_json.read_text())["signals"]
    intervert = float(sig["yellow_s"]) + float(sig["all_red_s"])
    regle = pp.charger_regle(a.proposal)
    largeur = pp.largeurs_aretes(a.network, a.bdtopo)
    plans = pl.read_parquet(a.plans, columns=["node_id", "phase", "edge_id"])
    df = construire(plans, largeur, regle, intervert)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(a.out)
    stats = {
        "tache": "P4-nuit-3, planchers piétons pour l'AG (ADR-011, hors GO v2)",
        "entrees_sha256": {str(p): sha(p) for p in entrees},
        "regle": {
            "vert_pieton_min_s": regle.vert_pieton_min_s,
            "degagement_mps": regle.degagement_mps,
            "source": regle.source,
            "sha256": regle.sha256,
        },
        "intervert_s": intervert,
        "noeuds": int(df["node_id"].n_unique()),
        "phases": df.height,
        "phases_avec_plancher": int(df["plancher_s"].is_not_null().sum()),
        "phases_sans_largeur": int(df["plancher_s"].is_null().sum()),
        "plancher_max_s": df["plancher_s"].max(),
        "sortie_sha256": sha(a.out),
    }
    stats_path.write_text(json.dumps(stats, ensure_ascii=False, indent=1))
    print(json.dumps(stats, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
