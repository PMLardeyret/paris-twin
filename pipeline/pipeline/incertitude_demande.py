"""Incertitude sur la demande (P4-nuit-1) : D tirages de la liste de trajets x S graines moteur.

Tirage (bootstrap de Poisson) : chaque trajet de la liste de base est repris k ~ Poisson(1) fois,
et chaque copie part à une seconde uniforme dans l'heure du trajet d'origine. Le nombre de trajets
de tout regroupement (OD x heure compris) suit donc Poisson(n), n étant son effectif de base ;
aucune paire origine-destination absente de la base n'est créée.

Plan emboîté : les graines moteur sont distinctes d'un tirage à l'autre. Pour chaque métrique,
IC 95 % = moyenne des moyennes par tirage ± t(0,975 ; D-1) x écart-type de ces moyennes / racine(D),
et composantes de variance de l'ANOVA à un facteur aléatoire équilibrée.

Usage (options du moteur après « -- », sans --trips, --seeds, --out, --summary) :
  uv run python -m pipeline.incertitude_demande --base demande.parquet \
    --engine ../engine/target/release/cli --out ../results/incertitude_x -- --network ... --params ...
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
import polars as pl
from scipy import stats

MIN_DEMANDES = 5
MIN_GRAINES = 10
RESERVEES = ("--trips", "--seeds", "--out", "--summary", "--redraw", "--demand-seed", "--od")
ORDRE = ("depart_s", "origin_edge", "destination_edge")


def sha256(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def draw_trips(base: pl.DataFrame, seed: int) -> pl.DataFrame:
    """Tirage de la liste de trajets ; ne dépend pas de l'ordre des lignes de `base`."""
    autres = [c for c in base.columns if c not in ORDRE]
    b = base.sort([*ORDRE, *autres], maintain_order=True)
    rng = np.random.default_rng(seed)
    idx = np.repeat(np.arange(b.height), rng.poisson(1.0, b.height))
    heure = np.floor(b["depart_s"].to_numpy()[idx] / 3600.0).astype(np.int64)
    depart = heure * 3600 + rng.integers(0, 3600, idx.size)
    t = b[idx].with_columns(pl.Series("depart_s", depart).cast(b.schema["depart_s"]))
    return t.sort(ORDRE, maintain_order=True)


def intervalle(df: pl.DataFrame, value: str = "value") -> dict:
    """IC 95 % et composantes de variance. `df` : demand_seed, engine_seed, `value`.

    Plan équilibré exigé (même nombre S de graines moteur par tirage). `var_demande` est tronquée
    à 0 si l'estimation de l'ANOVA (`var_demande_brute`) est négative.
    """
    if df.select("demand_seed", "engine_seed").is_duplicated().any():
        raise ValueError("couple (demand_seed, engine_seed) en double")
    g = (
        df.group_by("demand_seed")
        .agg(n=pl.len(), m=pl.col(value).mean(), v=pl.col(value).var())
        .sort("demand_seed")
    )
    d, s = g.height, int(g["n"][0]) if g.height else 0
    if d < 2 or s < 2 or g["n"].n_unique() != 1:
        raise ValueError("plan équilibré d'au moins 2 tirages x 2 graines moteur exigé")
    if df[value].null_count() or not np.isfinite(df[value].to_numpy()).all():
        raise ValueError(f"valeurs manquantes ou non finies : {value}")
    m = g["m"].to_numpy()
    moyenne = float(m.mean())
    s_m = float(m.std(ddof=1))
    t = float(stats.t.ppf(0.975, d - 1))
    demi = t * s_m / d**0.5
    ms_entre = s * s_m**2
    ms_intra = float(g["v"].to_numpy().mean())
    brute = (ms_entre - ms_intra) / s
    var_d = max(0.0, brute)
    total = var_d + ms_intra
    return {
        "n_demande": d,
        "n_moteur": s,
        "moyenne": moyenne,
        "ecart_type_moyennes_demande": s_m,
        "t": t,
        "demi_largeur": demi,
        "ic95": [moyenne - demi, moyenne + demi],
        "carre_moyen_entre": ms_entre,
        "carre_moyen_intra": ms_intra,
        "var_demande": var_d,
        "var_demande_brute": brute,
        "var_moteur": ms_intra,
        "part_demande": var_d / total if total > 0 else None,
    }


def metriques_run(parquet: Path, resume: Path) -> pl.DataFrame:
    """Une ligne par graine moteur : temps perdu, sorties d'arêtes, arrivés, en route à la fin."""
    par_graine = (
        pl.read_parquet(parquet, columns=["seed", "lost_time_s", "flow_veh"])
        .group_by("seed")
        .agg(
            temps_perdu_h=pl.col("lost_time_s").sort().sum() / 3600.0,
            sorties_aretes=pl.col("flow_veh").cast(pl.Int64).sum(),
        )
    )
    r = json.loads(resume.read_text())
    fin = pl.DataFrame(
        {
            "seed": [x["seed"] for x in r],
            "trajets": [x["trips"] for x in r],
            "arrives": [x["result"]["arrived"] for x in r],
            "en_cours": [x["result"]["en_cours"] for x in r],
        },
        schema_overrides={"seed": pl.UInt64},
    )
    out = fin.join(par_graine, on="seed", how="inner").sort("seed")
    if out.height != fin.height:
        raise ValueError("graines différentes entre le Parquet et le résumé")
    return out.rename({"seed": "engine_seed"})


def run(
    base: Path,
    engine: Path,
    out: Path,
    engine_args: list[str],
    n_demandes: int = MIN_DEMANDES,
    n_graines: int = MIN_GRAINES,
    graine_demande: int = 1,
    graine_moteur: int = 1,
    log=print,
) -> dict:
    """Lance D x S simulations et écrit runs.csv et incertitude.json dans `out` (neuf ou vide)."""
    if n_demandes < MIN_DEMANDES or n_graines < MIN_GRAINES:
        raise ValueError(f"au moins {MIN_DEMANDES} tirages et {MIN_GRAINES} graines moteur")
    interdits = [a for a in engine_args if a.split("=")[0] in RESERVEES]
    if interdits:
        raise ValueError(f"options pilotées par l'outil : {interdits}")
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"dossier de sortie non vide : {out}")
    table = pl.read_parquet(base)
    runs, tirages = [], []
    for i in range(n_demandes):
        gd = graine_demande + i
        dossier = out / f"d{gd}"
        dossier.mkdir(parents=True)
        trajets, sortie, resume = (
            dossier / n for n in ("trips.parquet", "out.parquet", "resume.json")
        )
        tirage = draw_trips(table, gd)
        tirage.write_parquet(trajets)
        graines = [graine_moteur + i * n_graines + j for j in range(n_graines)]
        cmd = [str(engine), *engine_args, "--trips", str(trajets), "--out", str(sortie)]
        cmd += ["--summary", str(resume), "--seeds", ",".join(map(str, graines))]
        with open(dossier / "moteur.log", "w") as f:
            subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, check=True)
        m = metriques_run(sortie, resume)
        if m["engine_seed"].to_list() != graines:
            raise ValueError(f"graines moteur inattendues dans {sortie}")
        runs.append(m.select(pl.lit(gd).alias("demand_seed"), pl.all()))
        tirages.append({"demand_seed": gd, "trajets": tirage.height, "sha256": sha256(trajets)})
        log(f"tirage {gd} : {tirage.height} trajets, {n_graines} graines moteur")
    df = pl.concat(runs)
    df.write_csv(out / "runs.csv")
    metriques = [c for c in df.columns if c not in ("demand_seed", "engine_seed")]
    res = {
        "methode": "bootstrap de Poisson(1) par trajet ; plan emboîté ; Student à n_demande-1",
        "base_sha256": sha256(base),
        "base_trajets": table.height,
        "moteur_sha256": sha256(engine),
        "options_moteur": engine_args,
        "graine_demande": graine_demande,
        "graine_moteur": graine_moteur,
        "tirages": tirages,
        "metriques": {c: intervalle(df, c) for c in metriques},
    }
    (out / "incertitude.json").write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n")
    return res


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--engine", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--demandes", type=int, default=MIN_DEMANDES)
    p.add_argument("--moteur", type=int, default=MIN_GRAINES)
    p.add_argument("--graine-demande", type=int, default=1)
    p.add_argument("--graine-moteur", type=int, default=1)
    p.add_argument("engine_args", nargs="*", help="après « -- »")
    a = p.parse_args(argv)
    res = run(
        a.base,
        a.engine,
        a.out,
        a.engine_args,
        a.demandes,
        a.moteur,
        a.graine_demande,
        a.graine_moteur,
    )
    for nom, r in res["metriques"].items():
        print(
            f"{nom} : {r['moyenne']:.6g} ± {r['demi_largeur']:.4g} (IC 95 %) ; "
            f"var demande {r['var_demande']:.4g}, var moteur {r['var_moteur']:.4g}"
        )


if __name__ == "__main__":
    main()
