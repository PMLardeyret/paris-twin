"""P4-nuit-2 (ADR-011, étape 2) : entrées de la mesure de performance du secteur à frontière figée.

HORS GO v2 : aucune entrée gelée (liste `.usine/nuit_gelees.txt` du dépôt parent) n'est ouverte,
copiée ni hachée ; le script refuse tout chemin de cette liste. Les entrées gelées sont remplacées
par des versions antérieures du dépôt parent ou reconstruites depuis `data/raw/` dans le worktree :

- nœuds et réseau de base : `python -m pipeline.network` (lancé avant ; ses sorties et son
  `interim/` sont ensuite déplacés dans `--base`, pour que la racine `data/processed` du worktree
  reste vide et que les tests à données restent inactifs) ;
- arêtes : `network_paris_v12c_v2.parquet` (parent ; même topologie que la base reconstruite,
  contrôlée ici) ;
- carrefours : `pipeline.intersections` sur la base reconstruite (sortie dans `--out-dir`) ;
- secteur simulé : `pipeline.bordure.aretes_secteur` sur v12c_v2 (fenêtre de la fiche ADR-003 v3) ;
- paramètres : `pipeline.params_json` sur `data/params.toml` du worktree (lecture seule) ;
- demande avec couches : `pipeline.demand_couches.build`, graine `--seed`, capteurs
  `sensor_edges_v3` et paires `doublons_k3_paires_v3` (v4 gelés), sortie sous un nom neuf.

Usage (depuis pipeline/) :
    uv run python ../tools/p4n2_entrees.py --parent /home/pm/projets/paris-twin \
        --base ../data/processed/p4n2_base --out-dir ../data/processed/p4n2 \
        --demand ../demand/provisional_couches_p4n2_s20261229.parquet

Écrit `manifeste.json` (SHA-256 de chaque entrée et sortie) dans `--out-dir`. Rien n'est écrasé.
DEMANDE PROVISOIRE, PERFORMANCE SEULEMENT : aucun chiffre de trafic n'est interprétable.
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

from pipeline import bordure, demand_couches, intersections, params_json
from pipeline import demand_provisional as dp

SEED = 20261229  # choix de travail : date du run de nuit (autre graine que la demande du GO)
CAPTEURS = "sensor_edges_v3.parquet"
PAIRES = "doublons_k3_paires_v3.parquet"
LIENS = (CAPTEURS, "sensor_edges_v3_stats.json", PAIRES, "counts.parquet")
TOPO = ["edge_id", "u", "v", "geom_xy"]


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def gelees(parent: Path) -> set[Path]:
    """Chemins absolus de la liste des fichiers gelés (la liste seule est lue)."""
    lst = parent / ".usine" / "nuit_gelees.txt"
    return {(parent / x.strip()).resolve() for x in lst.read_text().splitlines() if x.strip()}


def garde(p: Path, interdits: set[Path]) -> Path:
    if p.resolve() in interdits:
        raise SystemExit(f"refus : {p} est une entrée gelée du GO v2")
    return p


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--parent", type=Path, required=True)
    ap.add_argument("--base", type=Path, required=True, help="sorties de pipeline.network")
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--demand", type=Path, required=True)
    ap.add_argument("--seed", type=int, default=SEED)
    a = ap.parse_args(argv)
    interdits = gelees(a.parent)
    proc = a.base.resolve()
    pp = a.parent / "data" / "processed"
    out = a.out_dir
    if out.exists() or a.demand.exists():
        raise SystemExit(f"refus : {out} ou {a.demand} existe (rien n'est écrasé)")
    out.mkdir(parents=True)
    man: dict = {"tache": "P4-nuit-2, performance seulement (ADR-011)", "entrees": {}}

    # réseau : base reconstruite (worktree) et v12c_v2 (parent) de même topologie
    base = proc / "network_paris.parquet"
    nodes = proc / "network_nodes.parquet"
    v2 = garde(pp / "network_paris_v12c_v2.parquet", interdits)
    eb, ev = pl.read_parquet(base).sort("edge_id"), pl.read_parquet(v2).sort("edge_id")
    if not eb.select(TOPO).equals(ev.select(TOPO)):
        raise SystemExit("refus : v12c_v2 et la base reconstruite n'ont pas la même topologie")
    for p in (base, nodes, proc / "portes.parquet", v2):
        man["entrees"][str(p)] = sha(p)

    # carrefours reconstruits
    feux = intersections.FEUX
    intersections.main(["--network-dir", str(proc), "--out-dir", str(out)])
    man["entrees"][str(feux)] = sha(feux)

    # secteur simulé (rôles topologiques)
    sect = bordure.aretes_secteur(ev)
    sect.select("edge_id", "role").write_parquet(out / "secteur_p4n2_simule.parquet")

    # paramètres
    src = ROOT / "data" / "params.toml"
    params_json.toml_to_json(src, out / "params_p4n2.json")
    man["entrees"][str(src)] = sha(src)

    # flux de bordure observés v2 et plans de feux v2 (parent), contrôlés contre le secteur
    bord = garde(pp / "bordure_magenta_v2.parquet", interdits)
    plans = garde(pp / "feux_secteur_refA_v2.parquet", interdits)
    ent = set(sect.filter(pl.col("role").str.starts_with("entree"))["edge_id"].to_list())
    manq = set(pl.read_parquet(bord)["edge_id"].to_list()) - ent
    if manq:
        raise SystemExit(f"refus : entrées observées hors des entrées du secteur : {sorted(manq)}")
    for p in (bord, plans, pp / "uturns_osm.parquet"):
        man["entrees"][str(garde(p, interdits))] = sha(p)

    # demande avec couches : liens vers les entrées antérieures du parent, capteurs v3
    for n in LIENS:
        s, d = garde(pp / n, interdits), proc / n
        if not d.exists():
            d.symlink_to(s)
        man["entrees"][str(s)] = sha(s)
    dp.SENSORS_NOM, dp.PAIRES_NOM = CAPTEURS, PAIRES
    arr = proc / "interim" / "arrondissements_l93.json"  # cache construit depuis data/raw/osm
    lire_arr = dp.read_arrondissements
    dp.read_arrondissements = lambda: lire_arr(cache=arr)
    a.demand.parent.mkdir(parents=True, exist_ok=True)
    _, st = demand_couches.build(seed=a.seed, proc=proc, out=a.demand, log=lambda *_: None)
    (out / "demande_p4n2_stats.json").write_text(
        json.dumps(st, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    man["demande"] = {
        "graine": a.seed,
        "capteurs": CAPTEURS,
        "paires": PAIRES,
        "trajets_jour": st["trips_day_final"],
        "par_classe": st["trips_par_classe"],
        "scale_factor": st["scale_factor"],
    }
    man["sorties"] = {str(p): sha(p) for p in sorted(out.iterdir()) if p.is_file()}
    man["sorties"][str(a.demand)] = sha(a.demand)
    man["roles_secteur"] = dict(sect.group_by("role").len().sort("role").iter_rows())
    (out / "manifeste.json").write_text(json.dumps(man, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(man, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
