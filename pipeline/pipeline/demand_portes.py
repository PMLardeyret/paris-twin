"""T1 (G3, décision PM 2026-11-20) : demande avec poids des portes ~ débit des capteurs d'accès.

Usage (depuis pipeline/) :
    uv run python -m pipeline.demand_portes [--base ../demand/provisional.parquet]
        [--out ../demand/provisional_portes_capteurs_v1.parquet]
        [--table ../results/portes_controle/T1_portes_avant_apres]

Méthode (choix explicites) :
- le poids d'une porte, par sens (entrées = origine, sorties = destination), n'est plus son nombre
  de voies d'accès mais le débit journalier observé des capteurs `usable` à <= 1,5 km dont le sens
  est celui de la porte (même définition que `pipeline.portes_controle` : somme des moyennes
  journalières, jours de calage) ; les capteurs proches de deux portes comptent pour chacune ;
- REPLI, portes sans capteur de ce sens dans le rayon : poids = nombre de voies x (somme des débits capteurs / somme des
  voies) des portes avec capteurs, même sens. C'est le poids « voies » de la base remis à
  l'échelle des capteurs ; il ne contient aucune information nouvelle sur ces portes (étiquette
  `repli_voies` dans le tableau et les stats). Choix de l'agent : le ratio de sommes laisse la
  part de l'ensemble des portes sans capteur (dont l'Est) inchangée par rapport au poids « voies »,
  donc T1 ne les charge ni ne les décharge ; la médiane des ratios (plus haute, queue lourde des
  sommes de capteurs) ajouterait ~3,7 points de part à l'Est (non retenue, sensibilité du rapport) ;
- une porte à zéro voie utilisable reste à zéro (inchangé) ;
- mêmes marges totales (trajets externes), même graine, et facteur d'échelle de la base IMPOSÉ
  (`scale_fixe`) : le total attendu de trajets est celui de la base, seul l'arrondi stochastique
  (qui dépend de la graine et des cellules) fait varier le total de quelques unités.
Limite : un capteur proche d'une porte mesure le trafic local, pas le flux de la porte ; une porte
entourée de nombreux capteurs (somme) est favorisée.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import polars as pl

from pipeline import demand_provisional as dp
from pipeline import portes_controle as pc

ROOT = Path(__file__).resolve().parents[2]
BASE = dp.OUT
OUT = ROOT / "demand" / "provisional_portes_capteurs_v1.parquet"
STATS = dp.PROC / "demand_provisional_portes_capteurs_v1_stats.json"
TABLE = ROOT / "results" / "portes_controle" / "T1_portes_avant_apres"
SOURCE = "provisoire_mobpro_gravitaire_v1_portes_capteurs"
AVERTISSEMENT = (
    b"DEMANDE PROVISOIRE, TRAFIC TOTAL (MOBPRO voiture x facteur d'echelle), gravitaire ; poids "
    b"des portes = debit des capteurs d'acces a 1,5 km, repli voies pour les portes sans capteur ; "
    b"a remplacer par eqasim >= 1.6.0"
)
ROLES = (("orig", "n_in", "obs_in"), ("dest", "n_out", "obs_out"))


def poids_capteurs(voies: dict, obs: dict, n_capteurs: dict) -> tuple[dict, dict]:
    """Poids par porte et étiquette (`capteurs`, `repli_voies`, `inutilisable`) pour un sens."""
    avec = [z for z, v in voies.items() if v > 0 and n_capteurs.get(z, 0) > 0 and obs[z] > 0]
    if not avec:
        raise ValueError("aucune porte avec capteur : repli impossible")
    ratio = float(sum(obs[z] for z in avec) / sum(voies[z] for z in avec))
    poids, etiquette = {}, {}
    for z, v in voies.items():
        if v <= 0:
            poids[z], etiquette[z] = 0.0, "inutilisable"
        elif z in avec:
            poids[z], etiquette[z] = float(obs[z]), "capteurs"
        else:
            poids[z], etiquette[z] = float(v * ratio), "repli_voies"
    return poids, etiquette


def construire(base: Path = BASE, out: Path = OUT, seed: int = dp.SEED, log=print) -> dict:
    base_trips = pl.read_parquet(base)
    base_stats = json.loads(dp.STATS.read_text(encoding="utf-8"))
    ctl = pc.controle(base_trips)["table"]  # n_in, n_out, obs_in, obs_out par porte
    n_cap = {r["z"]: r for r in ctl.iter_rows(named=True)}
    etiquettes: dict = {}

    def f(voies):
        res = {}
        for role, kn, ko in ROLES:
            obs = {z: n_cap[z][ko] if z in n_cap else 0.0 for z in voies[role]}
            nc = {z: n_cap[z][kn] if z in n_cap else 0 for z in voies[role]}
            res[role], etiquettes[role] = poids_capteurs(voies[role], obs, nc)
        return res

    trips, stats = dp.build(
        seed=seed,
        out=out,
        log=log,
        poids_portes=f,
        scale_fixe=base_stats["scale_factor"],
        source=SOURCE,
        avertissement=AVERTISSEMENT,
    )
    stats["variante"] = "T1 portes ~ capteurs d'accès"
    stats["base_parquet"] = str(base.name)
    stats["etiquettes_portes"] = etiquettes
    stats["trips_day_base"] = base_trips.height
    return {"trips": trips, "stats": stats, "base": base_trips, "ctl": ctl, "etiq": etiquettes}


def tableau(res: dict) -> pl.DataFrame:
    """Tableau par porte : voies, débit capteur, entrées/sorties simulées avant et après."""
    st = res["stats"]
    av, ap, ctl = res["base"], res["trips"], res["ctl"]

    def cnt(df, col):
        return df.filter(pl.col(col).str.starts_with("P")).group_by(col).len().rename({col: "z"})

    t = ctl.select("z", "voie", "n_in", "n_out", "obs_in", "obs_out")
    for nom, df, col in (
        ("ent_avant", av, "origin_zone"),
        ("ent_apres", ap, "origin_zone"),
        ("sor_avant", av, "dest_zone"),
        ("sor_apres", ap, "dest_zone"),
    ):
        t = t.join(cnt(df, col).rename({"len": nom}), on="z", how="left")
    voies = st["poids_portes_voies"]
    t = t.with_columns(
        voies_in=pl.col("z").map_elements(lambda z: voies["orig"][z], return_dtype=pl.Float64),
        voies_out=pl.col("z").map_elements(lambda z: voies["dest"][z], return_dtype=pl.Float64),
        etiq_in=pl.col("z").map_elements(lambda z: res["etiq"]["orig"][z], return_dtype=pl.String),
        etiq_out=pl.col("z").map_elements(lambda z: res["etiq"]["dest"][z], return_dtype=pl.String),
    ).fill_null(0)
    return t.sort("z")


def to_markdown(t: pl.DataFrame) -> str:
    L = [
        (
            "| Porte | Voie | voies E/S | capteurs E/S | débit capteur E (veh/j) | entrées avant "
            "| entrées après | étiquette E | débit capteur S (veh/j) | sorties avant "
            "| sorties après | étiquette S |"
        ),
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in t.iter_rows(named=True):
        L.append(
            f"| {r['z']} | {r['voie'] or '-'} | {r['voies_in']:.0f}/{r['voies_out']:.0f} "
            f"| {r['n_in']}/{r['n_out']} | {r['obs_in']:.0f} | {r['ent_avant']} | {r['ent_apres']} "
            f"| {r['etiq_in']} | {r['obs_out']:.0f} | {r['sor_avant']} | {r['sor_apres']} "
            f"| {r['etiq_out']} |"
        )
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base", type=Path, default=BASE)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--table", type=Path, default=TABLE)
    a = ap.parse_args(argv)
    if a.out.resolve() == a.base.resolve():
        raise SystemExit("refus : la sortie écraserait la base")
    res = construire(a.base, a.out)
    t = tableau(res)
    a.table.parent.mkdir(parents=True, exist_ok=True)
    a.table.with_suffix(".md").write_text(to_markdown(t), encoding="utf-8")
    t.write_parquet(a.table.with_suffix(".parquet"))
    if a.out.resolve() == OUT.resolve():
        STATS.write_text(
            json.dumps(res["stats"], indent=1, ensure_ascii=False, default=float), encoding="utf-8"
        )


if __name__ == "__main__":
    main()
