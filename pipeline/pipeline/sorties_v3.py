"""Protocole v3, P3 (S10_protocole_go_v3_v3 § 4, § 8, § 9.4) : plafond des sorties, bloc B.

Usage (depuis pipeline/ ; étape sur données lancée par PM seulement, § 10.1 pt 5) :
    uv run python -m pipeline.sorties_v3 [--force]

Lit les sorties de P2 (`offre_v3_series.parquet`, `offre_v3_aretes.parquet`,
`offre_v3_classes.json` : ū et état de D) et écrit `sorties_v3.parquet`, fichier de `--exit-caps`
(E2) : `edge_id`, `hour` (6 à 20), `plafond_uvp_h`, puis, ignorées par le moteur : `source`, `p`,
`q_tilde`, `C_e`, `serie`, etc. Méthode figée (protocole signé, ADR-013) ; choix littéraux au
DEC-log (1er janv. 2027, « P3 sorties_v3 »).

- Capacité horaire d'une sortie : C_e = s₀ × voies_e × φ_e × γ_e / ū (véh/h, § 4).
- Sortie observée (§ 4.1) : série de calage avec `k`, non suspecte, dont la chaîne ou la descente
  contient la sortie. p_{e,h} = part des jours à k ≥ `K_B` (≥ `B_JOURS_MIN` jours, sinon règle de
  classe pour l'heure) ; q̃ = médiane des débits saturés à l'heure, sinon de la tranche, sinon de
  toutes les heures (≥ `B_N_MIN` chacun), sinon p = 0 ;
  plafond = (1 − p) C_e + p min(q̃, C_e).
- Règle de classe (§ 4.2) : π_{g,h} = moyenne des p_{s,h} ; ρ_g = médiane, sur les séries
  saturantes ayant ≥ `N_CONG_MIN` heures à k ≥ `K_B`, de médiane(q | k ≥ K_B) / c_s ;
  ≥ `TAU_N_MIN` séries, sinon mêmes fusions ; non identifié : plafond = C_e ;
  plafond = C_e (1 − π (1 − ρ)), borné à C_e (DEC-log) ; alerte si réduction > 10 %.
- `plafond_uvp_h` = ū × plafond ; D coupé : plafond en véh/h (conversion unique, § 4.3).
Observations lues uniquement via `splits_guard` (`offre_v3.charger_admission`).
"""

from __future__ import annotations

import argparse
import json
import math
import sys

import numpy as np
import polars as pl

from pipeline import offre_v3 as ov
from pipeline import splits_guard

ROOT = ov.ROOT
PROC = ov.PROC
SERIES = PROC / "offre_v3_series.parquet"
ARETES = PROC / "offre_v3_aretes.parquet"
CLASSES = PROC / "offre_v3_classes.json"
OUT = PROC / "sorties_v3.parquet"
OUT_STATS = PROC / "sorties_v3_stats.json"

# constantes (§ 8, figées)
K_B = 30.0  # points de % (« 30 % ≤ K < 50 % Saturé », notice de la Ville, p. 3)
B_JOURS_MIN = 20
B_N_MIN = 5
TRANCHES = ((6, 9), (10, 15), (16, 19))
HEURES = tuple(range(6, 21))  # heures écrites (§ 4.3)
N_CONG_MIN = ov.N_CONG_MIN  # 30 h (règle de ρ_g, § 4.2)
N_MIN_REGLE = ov.TAU_N_MIN  # 10 séries
ALERTE_REDUCTION = 0.10  # Cerema A p.2, B p.32 (lus par S7)
ROLES_SORTIE = ("sortie", "entree_sortie")


def tranche(h: int) -> tuple[int, int] | None:
    for a, b in TRANCHES:
        if a <= h <= b:
            return (a, b)
    return None


def p_heures(obs: pl.DataFrame) -> pl.DataFrame:
    """(iu_ac, heure, n_jours, n_sat, p) ; p nul si moins de `B_JOURS_MIN` jours utilisables."""
    return (
        obs.group_by("iu_ac", "heure")
        .agg(
            n_jours=pl.col("jour").n_unique(),
            n_sat=pl.col("jour").filter(pl.col("k_pct") >= K_B).n_unique(),
        )
        .with_columns(
            p=pl.when(pl.col("n_jours") >= B_JOURS_MIN).then(pl.col("n_sat") / pl.col("n_jours"))
        )
        .sort("iu_ac", "heure")
    )


def q_tilde(obs_s: pl.DataFrame, h: int) -> tuple[float | None, str]:
    """q̃ d'une série à l'heure h (§ 4.1) et niveau du repli ; (None, « aucun ») sinon."""
    sat = obs_s.filter(pl.col("k_pct") >= K_B)
    t = tranche(h)
    for niveau, f in (
        ("heure", pl.col("heure") == h),
        ("tranche", pl.col("heure").is_between(*t) if t else pl.lit(False)),
        ("toutes", pl.lit(True)),
    ):
        q = sat.filter(f)["q"]
        if q.len() >= B_N_MIN:
            return float(q.median()), niveau
    return None, "aucun"


def observateurs(
    series: pl.DataFrame, sorties: set[int], avec_k: set[int], population: tuple[str, ...]
) -> dict[int, dict]:
    """{sortie: série} (§ 4.1) ; plusieurs candidates : chaîne avant descente, puis plus petit c_s,
    puis plus petit iu_ac (DEC-log)."""
    cand: dict[int, list] = {}
    for r in series.iter_rows(named=True):
        if r["lot"] not in population or r["suspecte"] or r["iu_ac"] not in avec_k:
            continue
        chaine = r["chaine"] or []
        desc = r["descente"] or []
        for e in sorties & (set(chaine) | set(desc)):
            cs = r["c_s"] if r["c_s"] is not None else math.inf
            cand.setdefault(e, []).append((e not in chaine, cs, r["iu_ac"]))
    return {e: {"iu_ac": min(v)[2], "n_candidates": len(v)} for e, v in sorted(cand.items())}


def regle_classe(obs: pl.DataFrame, series: pl.DataFrame, ph: pl.DataFrame) -> dict:
    """π_{g,h} et ρ_g par groupe final (§ 4.2) ; population de P2 (`pop_classe`) avec `k`."""
    pop = series.filter(
        pl.col("pop_classe") & pl.col("iu_ac").is_in(sorted(obs["iu_ac"].unique().to_list()))
    )
    grp = dict(zip(pop["iu_ac"].to_list(), pop["groupe"].to_list(), strict=True))
    rho_s = {}
    for r in pop.filter(pl.col("statut") == "saturante").iter_rows(named=True):
        q = obs.filter((pl.col("iu_ac") == r["iu_ac"]) & (pl.col("k_pct") >= K_B))["q"]
        if q.len() >= N_CONG_MIN and r["c_s"]:
            rho_s[r["iu_ac"]] = float(q.median()) / r["c_s"]
    eff = {
        g: (
            sum(1 for v in grp.values() if v == g),
            sum(1 for i in rho_s if grp[i] == g),
        )
        for g in ov.GROUPES
    }
    fmap = ov.fusions(eff, N_MIN_REGLE, N_MIN_REGLE)
    ph = ph.filter(pl.col("iu_ac").is_in(list(grp)) & pl.col("p").is_not_null())
    res = {}
    for final in sorted(set(fmap.values())):
        membres = sorted(g for g, f in fmap.items() if f == final)
        ius = [i for i, g in grp.items() if g in membres]
        rs = [rho_s[i] for i in ius if i in rho_s]
        identifie = len(ius) >= N_MIN_REGLE and len(rs) >= N_MIN_REGLE
        pi = {}
        for h in HEURES:
            x = ph.filter(pl.col("iu_ac").is_in(ius) & (pl.col("heure") == h))["p"]
            pi[h] = float(x.mean()) if x.len() else None
        res[final] = {
            "membres": membres,
            "n_series_k": len(ius),
            "n_rho": len(rs),
            "rho_g": float(np.median(rs)) if identifie else None,
            "pi": pi,
            "identifie": identifie,
        }
    return {"effectifs": eff, "fusion": fmap, "groupes": res}


def plafonds(
    obs: pl.DataFrame,
    series: pl.DataFrame,
    aretes: pl.DataFrame,
    simule: pl.DataFrame,
    ubar: float,
    s0: float,
    d_coupe: bool,
    population: tuple[str, ...] = ("calage",),
) -> tuple[pl.DataFrame, dict]:
    """Table des plafonds (une ligne par sortie et heure 6 à 20) et statistiques."""
    if not (math.isfinite(ubar) and ubar > 0):
        raise ValueError(f"ū invalide : {ubar}")
    sorties = set(
        simule.filter(pl.col("role").is_in(ROLES_SORTIE))["edge_id"].cast(pl.Int64).to_list()
    )
    a = {r["edge_id"]: r for r in aretes.to_dicts()}
    if sorties - set(a):
        raise ValueError(f"sorties absentes de offre_v3_aretes : {sorties - set(a)}")
    ph = p_heures(obs)
    avec_k = set(obs["iu_ac"].unique().to_list())
    obsv = observateurs(series, sorties, avec_k, population)
    regle = regle_classe(obs, series, ph)
    pmap = {(i, h): p for i, h, p in ph.select("iu_ac", "heure", "p").iter_rows()}
    rows = []
    for e in sorted(sorties):
        r = a[e]
        c_e = s0 * r["voies_gen"] * r["phi"] * r["gamma"] / ubar
        g = r["groupe"]
        rg = regle["groupes"][regle["fusion"][g]] if g else None
        s = obsv.get(e, {}).get("iu_ac")
        obs_s = obs.filter(pl.col("iu_ac") == s) if s is not None else None
        for h in HEURES:
            p = pmap.get((s, h)) if s is not None else None
            base = {
                "edge_id": e,
                "hour": h,
                "C_e": c_e,
                "groupe_final": regle["fusion"][g] if g else None,
            }
            if p is not None:
                qt, niv = q_tilde(obs_s, h)
                if qt is None:
                    p = 0.0
                pl_ = (1 - p) * c_e + p * min(qt, c_e) if qt is not None else c_e
                rows.append(
                    base
                    | {
                        "source": "observee",
                        "serie": s,
                        "p": p,
                        "q_tilde": qt,
                        "q_tilde_niveau": niv,
                        "pi": None,
                        "rho": None,
                        "plafond_vph": pl_,
                    }
                )
                continue
            pi = rg["pi"].get(h) if rg and rg["identifie"] else None
            if pi is None:
                src = "classe_non_identifiee"
                pl_, rho = c_e, None
            else:
                src, rho = "classe", rg["rho_g"]
                pl_ = min(c_e, c_e * (1 - pi * (1 - rho)))  # borné à C_e (DEC-log)
            rows.append(
                base
                | {
                    "source": src,
                    "serie": None,
                    "p": None,
                    "q_tilde": None,
                    "q_tilde_niveau": None,
                    "pi": pi,
                    "rho": rho,
                    "plafond_vph": pl_,
                }
            )
    schema = {
        "edge_id": pl.Int64,
        "hour": pl.Int64,
        "C_e": pl.Float64,
        "groupe_final": pl.String,
        "source": pl.String,
        "serie": pl.Int64,
        "p": pl.Float64,
        "q_tilde": pl.Float64,
        "q_tilde_niveau": pl.String,
        "pi": pl.Float64,
        "rho": pl.Float64,
        "plafond_vph": pl.Float64,
    }
    t = pl.DataFrame(rows, schema=schema, orient="row")
    t = t.with_columns(
        plafond_uvp_h=pl.col("plafond_vph") if d_coupe else pl.col("plafond_vph") * ubar,
        reduction=1 - pl.col("plafond_vph") / pl.col("C_e"),
    ).with_columns(alerte_reduction=pl.col("reduction") > ALERTE_REDUCTION)
    t = t.select(
        "edge_id",
        "hour",
        "plafond_uvp_h",
        *[c for c in t.columns if c not in ("edge_id", "hour", "plafond_uvp_h")],
    ).sort("edge_id", "hour")
    stats = {
        "ubar": ubar,
        "d_coupe": d_coupe,
        "sorties": len(sorties),
        "observees": {str(k): v for k, v in obsv.items()},
        "series_heures_imposees": t.filter((pl.col("source") == "observee") & (pl.col("p") > 0))
        .select("serie", "edge_id", "hour", "p")
        .to_dicts(),
        "regle_classe": {
            "effectifs": regle["effectifs"],
            "fusion": regle["fusion"],
            "groupes": {
                k: v | {"pi": {str(h): x for h, x in v["pi"].items()}}
                for k, v in regle["groupes"].items()
            },
        },
        "rho_g_sup_1": sorted(
            k for k, v in regle["groupes"].items() if v["rho_g"] is not None and v["rho_g"] > 1
        ),
        "alertes_reduction": int(t["alerte_reduction"].sum()),
    }
    return t, stats


def verifier_exit_caps(t: pl.DataFrame, simule: pl.DataFrame, h0: int = 6, h1: int = 20) -> None:
    """Règles de lecture de `exit_caps::ExitCapsFile::read` et de `build` (E2), en Python :
    colonnes et types, arête connue et de rôle sortie, heure 0-23, plafond fini ≥ 0, pas de
    doublon, fichier non vide, toutes les heures de départs [h0, h1) pour chaque arête listée."""
    for c, ty in (("edge_id", pl.Int64), ("hour", pl.Int64), ("plafond_uvp_h", pl.Float64)):
        if t.schema.get(c) != ty:
            raise ValueError(
                f"plafonds de sortie : colonne {c} absente ou de type {t.schema.get(c)}"
            )
    if t.height == 0:
        raise ValueError("plafonds de sortie : fichier vide")
    if t.select("edge_id", "hour", "plafond_uvp_h").null_count().sum_horizontal().item():
        raise ValueError("plafonds de sortie : valeur nulle")
    roles = dict(
        zip(simule["edge_id"].cast(pl.Int64).to_list(), simule["role"].to_list(), strict=True)
    )
    for e in t["edge_id"].unique().to_list():
        if roles.get(e) not in ROLES_SORTIE:
            raise ValueError(
                f"plafonds de sortie : l'arête {e} n'est pas une sortie du sous-réseau"
            )
    if not t["hour"].is_between(0, 23).all():
        raise ValueError("plafonds de sortie : heure hors 0-23")
    v = t["plafond_uvp_h"].to_numpy()
    if not (np.isfinite(v).all() and (v >= 0).all()):
        raise ValueError("plafonds de sortie : plafond non fini ou négatif")
    if t.select("edge_id", "hour").is_duplicated().any():
        raise ValueError("plafonds de sortie : doublon (arête, heure)")
    for (e,), g in t.group_by("edge_id"):
        if set(range(h0, h1)) - set(g["hour"].to_list()):
            raise ValueError(f"plafonds de sortie : heures de départs manquantes pour l'arête {e}")


def run(
    counts: pl.LazyFrame,
    days: list,
    lots: dict[int, str],
    series: pl.DataFrame,
    aretes: pl.DataFrame,
    simule: pl.DataFrame,
    ubar: float,
    s0: float,
    d_coupe: bool,
    population: tuple[str, ...] = ("calage",),
) -> tuple[pl.DataFrame, dict]:
    """B à partir des observations ; seules les séries de `population` sont lues."""
    stations = ov.population_stations(lots, population)
    ser = series.filter(pl.col("lot").is_in(list(population)))
    obs = ov.nuage(counts, stations & set(ser["iu_ac"].to_list()), days)
    t, stats = plafonds(obs, ser, aretes, simule, ubar, s0, d_coupe, population)
    verifier_exit_caps(t, simule)
    stats |= {"population": list(population), "jours": len(days), "heures_lues": obs.height}
    return t, stats


def main(argv=None) -> int:  # pragma: no cover - étape sur données, lancée par PM
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    if not a.force and (OUT.exists() or OUT_STATS.exists()):
        print(f"{OUT} existe : --force pour réécrire", file=sys.stderr)
        return 2
    cls = json.loads(CLASSES.read_text(encoding="utf-8"))
    params = json.loads(ov.PARAMS.read_text(encoding="utf-8"))
    days, lots = ov.charger_admission(ov.PAIRES_K3)
    t, stats = run(
        pl.scan_parquet(ov.COUNTS),
        days,
        lots,
        pl.read_parquet(SERIES),
        pl.read_parquet(ARETES),
        pl.read_parquet(ov.SIMULE),
        float(cls["ubar"]),
        float(params["supply"]["saturation_flow_vphgpl"]),
        bool(cls["d_coupe"]),
        tuple(cls.get("population", ["calage"])),
    )
    t.write_parquet(OUT)
    stats |= {
        "splits_sha256": splits_guard.splits_hash(),
        "entrees_sha256": {
            str(p.relative_to(ROOT)): ov._sha256(p)
            for p in (SERIES, ARETES, CLASSES, ov.SIMULE, ov.COUNTS, ov.PARAMS)
        },
        "sortie_sha256": ov._sha256(OUT),
    }
    OUT_STATS.write_text(json.dumps(stats, ensure_ascii=False, indent=1) + "\n", "utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
