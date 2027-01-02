"""Protocole v3, ū (S10_protocole_go_v3_v3 § 6 ; ajout daté du 2 janv. 2027, point 1, règle U-B2).

Usage (depuis pipeline/ ; étape sur données lancée par PM seulement, § 10.1 pt 3, après le run
`--border-only` a priori) :
    uv run python -m pipeline.ubar_v3 --incidence <incidence.parquet> \
        [--proposition ../docs/params_proposal.toml] [--out <offre_v3_ubar.json>] [--force]

Règle, reprise à la lettre (ajout daté du 2 janv., point 1) :
- ū = Σ_c uvp_c × N_c ÷ Σ_c N_c, N_c = Σ n sur les lignes de `incidence.parquet` de classe c,
  TOUTES sources (edge_id d'entrée et « interne »), toutes arêtes, toutes heures de passage,
  h_entree ∈ {6, …, 19} bornes incluses, sommé sur les graines (rapport des sommes ; jamais la
  moyenne des rapports par graine) ;
- uvp_c : section `[vehicle.pcu]` de la proposition commitée (`docs/params_proposal.toml`),
  égale à la table du § 6 ; une classe de l'incidence absente de la table (dont « sans_classe ») :
  arrêt, jamais un défaut à 1 ;
- écrits : ū (à 1e-12), N_c par classe, empreinte de l'incidence, commit de la proposition ;
  publiée sans usage : la variante « un tronçon une fois » restreinte aux tronçons de bordure
  (lignes `edge_id` = `source`).
Le fichier écrit (`offre_v3_ubar.json`) est la source obligatoire de P2 (`offre_v3 --ubar-source`),
qui le recopie dans `offre_v3_classes.json` (DEC-log, 2 janv.). Aucune observation n'est lue.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
import tomllib
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
PROPOSITION = ROOT / "docs" / "params_proposal.toml"
OUT = PROC / "offre_v3_ubar.json"

H_ENTREE = tuple(range(6, 20))  # h_entree 6 à 19 bornes incluses (ajout du 2 janv., pt 1)
GRAINES_GO = 10  # « sommé sur les 10 graines du GO »
# Table du § 6 (ADR-013 p.4 pour les 2RM) ; la proposition commitée doit lui être égale.
UVP_S6 = {"car": 1.0, "taxi": 1.0, "van": 1.0, "hgv": 2.0, "bus": 2.0, "motorcycle": 0.5}
TOL_UBAR = 1e-12  # « ū à 1e-12 » (écriture et contrôle de P2)


def _sha256(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def lire_uvp(proposition: Path) -> dict[str, float]:
    """Section `[vehicle.pcu]` de la proposition ; arrêt si absente ou différente du § 6."""
    doc = tomllib.loads(Path(proposition).read_text(encoding="utf-8"))
    pcu = doc.get("vehicle", {}).get("pcu")
    if not isinstance(pcu, dict) or not pcu:
        raise ValueError(f"{proposition} : section [vehicle.pcu] absente (§ 10.1 pt 3)")
    uvp = {}
    for c, v in pcu.items():
        if isinstance(v, bool) or not isinstance(v, int | float):
            raise TypeError(f"[vehicle.pcu] : valeur non numérique pour « {c} »")
        uvp[str(c)] = float(v)
    if uvp != UVP_S6:
        raise ValueError(f"[vehicle.pcu] différente de la table du § 6 : {uvp} contre {UVP_S6}")
    return uvp


def commit_de(path: Path) -> str:
    """Commit du dernier changement de `path` ; arrêt si le fichier n'est pas commité tel quel."""
    path = Path(path).resolve()
    cwd = path.parent
    rel = path.name

    def git(*a: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=False)

    if git("ls-files", "--error-unmatch", rel).returncode != 0:
        raise ValueError(f"{path} : proposition non suivie par git (commit exigé)")
    if git("diff", "--quiet", "HEAD", "--", rel).returncode != 0:
        raise ValueError(f"{path} : modifications non commitées (proposition commitée exigée)")
    r = git("log", "-1", "--format=%H", "--", rel)
    sha = r.stdout.strip()
    if r.returncode != 0 or len(sha) != 40:
        raise ValueError(f"{path} : commit introuvable")
    return sha


def calculer(inc: pl.DataFrame, uvp: dict[str, float], graines: int | None = None) -> dict:
    """ū selon la règle du 2 janv. (pt 1) ; `graines` : nombre de graines exigé (None : libre)."""
    need = {"seed", "source", "classe", "h_entree", "edge_id", "n"}
    if need - set(inc.columns):
        raise ValueError(f"incidence : colonnes manquantes {sorted(need - set(inc.columns))}")
    seeds = sorted(int(s) for s in inc["seed"].unique().to_list())
    if graines is not None and len(seeds) != graines:
        raise ValueError(f"incidence : {len(seeds)} graine(s), {graines} exigées")
    inconnues = sorted(set(inc["classe"].unique().to_list()) - set(uvp))
    if inconnues:  # arrêt, jamais un défaut à 1 (toute l'incidence, fenêtre ou non)
        raise ValueError(f"classe(s) de l'incidence absentes de la table des uvp : {inconnues}")
    fen = inc.filter(pl.col("h_entree").cast(pl.Int64).is_in(list(H_ENTREE)))

    def par_classe(t: pl.DataFrame) -> dict[str, int]:
        g = t.group_by("classe").agg(pl.col("n").cast(pl.UInt64).sum()).sort("classe")
        return {str(c): int(n) for c, n in g.iter_rows()}

    def rapport(nc: dict[str, int]) -> float | None:
        tot = sum(nc.values())
        if tot == 0:
            return None
        return math.fsum(uvp[c] * n for c, n in nc.items()) / tot

    n_c = par_classe(fen)
    ub = rapport(n_c)
    if ub is None:
        raise ValueError("incidence : aucun passage à h_entree 6-19, ū non défini")
    bord = fen.filter(pl.col("source") == pl.col("edge_id").cast(pl.String))
    n_b = par_classe(bord)
    return {
        "regle": "ajout daté du 2 janv. 2027, point 1 (U-B2) : passages pondérés, toutes sources, "
        "h_entree 6-19 inclus, rapport des sommes sur les graines",
        "ubar": float(f"{ub:.12f}"),
        "ubar_brut": ub,
        "N_c": n_c,
        "uvp": dict(sorted(uvp.items())),
        "graines": seeds,
        "h_entree": [H_ENTREE[0], H_ENTREE[-1]],
        "lignes_lues": inc.height,
        "lignes_fenetre": fen.height,
        "n_hors_fenetre": int(inc["n"].cast(pl.UInt64).sum()) - sum(n_c.values()),
        "variante_bordure_une_fois": {
            "usage": "publiée sans usage (lignes edge_id = source)",
            "ubar": rapport(n_b),
            "N_c": n_b,
        },
    }


def lire_source(path: Path, ubar: float) -> dict:
    """Contrôle de P2 (`--ubar-source`, réserve du validator) : fichier écrit par ce module, ū
    passé égal à son ū à `TOL_UBAR` près en relatif ; renvoie le contenu et son empreinte."""
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    for k in ("ubar", "N_c", "incidence_sha256", "proposition_commit"):
        if k not in doc:
            raise ValueError(f"{path} : champ « {k} » absent (source de ū non conforme)")
    if not (math.isfinite(ubar) and abs(ubar - float(doc["ubar"])) <= TOL_UBAR * abs(ubar)):
        raise ValueError(f"ū passé ({ubar!r}) différent de celui de {path} ({doc['ubar']!r})")
    return doc | {"source_sha256": _sha256(path), "source": str(path)}


def main(argv=None) -> int:  # pragma: no cover - étape sur données, lancée par PM
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--incidence", type=Path, required=True)
    ap.add_argument("--proposition", type=Path, default=PROPOSITION)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    if a.out.exists() and not a.force:
        print("sortie existante : --force pour réécrire", file=sys.stderr)
        return 2
    uvp = lire_uvp(a.proposition)
    commit = commit_de(a.proposition)
    res = calculer(pl.read_parquet(a.incidence), uvp, GRAINES_GO)
    res |= {
        "incidence": str(a.incidence),
        "incidence_sha256": _sha256(a.incidence),
        "proposition": str(a.proposition),
        "proposition_commit": commit,
        "proposition_sha256": _sha256(a.proposition),
    }
    a.out.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"ū = {res['ubar']:.12f} ({a.out})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
