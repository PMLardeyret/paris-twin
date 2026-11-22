"""N2 : facteur d'echange PAR PORTE pour la demande V1.7 (donnees seulement, aucun run moteur).

Usage (racine du depot) :
    uv run --project pipeline python tools/n2_echange_portes.py [--out-dir demand] [--results results/N2]

Methode (choix explicites, voir docs/reports/N2_echange_portes_v1.md) :
- base = `demand/provisional_v1.7_v2.parquet` (V1.7 actuelle, jamais modifiee, SHA verifie) ;
- capteurs : stations `usable` (sensor_edges_v2), permanentes, a <= RAYON_M du point de la porte
  (milieu d'arete, definition de `pipeline.portes_controle`), sens « entrant » = arete dont l'aval est
  plus proche du centre ; JOURS ET STATIONS D'APPRENTISSAGE SEULEMENT (`splits_guard`) ;
- observe = debit journalier moyen (somme des 24 moyennes horaires, jours de calage) ;
- modele = charge statique tout-ou-rien a vide (meme affectation que M4) de la demande V1.7, separee
  en groupes : trajets de chaque porte (origine OU destination = porte) et reste ;
- facteur k_p (une valeur par porte, appliquee aux entrants ET aux sortants de la porte, hypothese) tel
  que la charge modelee sur les capteurs entrants proches de p egale leur debit observe ; resolution
  par balayages de Gauss-Seidel (les capteurs voient plusieurs portes), k_p >= 0 ; PLAFOND : la charge
  des seuls trajets entrants de p ne depasse jamais l'observe des capteurs entrants (k_p <=
  observe / charge_entrants_p) ;
- portes sans capteur entrant exploitable : REPLI = mediane des k des portes calees, etiquete `repli`.
Hypotheses N7 (fenetres 5-12 h / 12-24 h, 2 trajets par navetteur, rayon 3 000 m du facteur navetteur)
inchangees : seul le passage de T (matrice OD) aux trajets est touche, via `m4.build(k_porte=...)`.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
from scipy.optimize import lsq_linear

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from pipeline import demand_provisional as dp
from pipeline import portes_controle as pc
from pipeline import splits_guard

_spec = importlib.util.spec_from_file_location(
    "m4", ROOT / "tools" / "m4_demande_v17.py"
)
m4 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m4)

PROC = ROOT / "data" / "processed"
BASE = ROOT / "demand" / "provisional_v1.7_v2.parquet"
SHA_BASE = "8f18e32343bc9d6ed916ee454408ed5e220f52331ee2e03cccbe333b00260c16"
RAYON_M = (
    1500.0  # rayon capteur-porte de T1 / portes_controle (choix de travail, non source)
)
TOL = 0.10  # critere PM N2
FLOOR_REL = (
    0.5  # plancher de k_p = 0,5 x k_bar : choix de travail NON SOURCE (params_proposal)
)
LAMBDAS = (
    0.0,
    0.1,
    0.3,
    1.0,
    3.0,
    10.0,
)  # grille de la penalite, choisie par validation croisee
NOMS = (
    "provisional_v1.7_n2_mobpro.parquet",
    "provisional_v1.7_n2_interne.parquet",
    "provisional_v1.7_n2.parquet",
)
SUFFIXE = "+n2_porte"


# ----------------------------------------------------------------------------- capteurs


def stations_portes(
    proc: Path = PROC, rayon: float = RAYON_M, splits_path: Path | None = None
) -> pl.DataFrame:
    """Une ligne (z, iu_ac, entrant, d_m) par porte et station d'apprentissage a <= rayon ; sens et
    distance de l'arete la plus proche (comme `portes_controle.controle`)."""
    pt = pl.read_parquet(proc / "portes.parquet").sort("porte_id")
    se = pc.station_table(proc)
    se = se.filter(
        pl.col("iu_ac").is_in(
            splits_guard.restrict_stations(se["iu_ac"].unique().to_list(), splits_path)
        )
    )
    xm, ym, inb, iu = (se[c].to_numpy() for c in ("xm", "ym", "inb", "iu_ac"))
    rows = []
    for p in pt.iter_rows(named=True):
        d = np.hypot(xm - p["x"], ym - p["y"])
        best: dict[int, tuple[float, bool]] = {}
        for k in np.nonzero(d <= rayon)[0]:
            s = int(iu[k])
            if s not in best or d[k] < best[s][0]:
                best[s] = (float(d[k]), bool(inb[k]))
        for s, (dist, b) in best.items():
            rows.append((f"P{p['porte_id']:02d}", s, b, dist))
    return pl.DataFrame(
        rows,
        schema={
            "z": pl.String,
            "iu_ac": pl.Int64,
            "entrant": pl.Boolean,
            "d_m": pl.Float64,
        },
        orient="row",
    )


# ----------------------------------------------------------------------------- charges


def charges_par_groupe(
    g, trips: pl.DataFrame, gates: list[str], n_edges: int
) -> tuple[np.ndarray, np.ndarray]:
    """Charge journaliere (tout-ou-rien) par arete pour chaque groupe : [0..n-1] = trajets de la porte
    (origine ou destination), n = reste. Retourne (charge_total[n+1, aretes], charge_entrants[n, aretes])
    ou charge_entrants ne compte que les trajets d'ORIGINE porte."""
    pos = {z: i for i, z in enumerate(gates)}
    n = len(gates)
    oz = trips["origin_zone"].to_list()
    dz = trips["dest_zone"].to_list()
    grp = np.array(
        [pos.get(a, pos.get(b, n)) for a, b in zip(oz, dz, strict=True)], np.int64
    )
    o = g.idx(trips["origin"].to_numpy())
    d = g.idx(trips["destination"].to_numpy())
    tot = m4.load_par_groupe(g, o, d, np.ones(len(o)), grp, n + 1, n_edges)
    ent_g = np.array([pos.get(a, -1) for a in oz], np.int64)
    sel = ent_g >= 0
    ent = m4.load_par_groupe(
        g, o[sel], d[sel], np.ones(int(sel.sum())), ent_g[sel], n, n_edges
    )
    return tot, ent


def matrice_stations(
    load: np.ndarray, st_edges: pl.DataFrame, stations: list[int]
) -> np.ndarray:
    """load[groupe, arete] -> [groupe, station] (moyenne sur les aretes de la station)."""
    out = np.zeros((load.shape[0], len(stations)))
    for j, s in enumerate(stations):
        e = st_edges.filter(pl.col("iu_ac") == s)["edge_id"].to_numpy()
        out[:, j] = load[:, e].mean(1)
    return out


# ----------------------------------------------------------------------------- ajustement


def k_global(
    A: np.ndarray, rest: np.ndarray, obs: np.ndarray, mask: np.ndarray
) -> float:
    """Facteur unique sur tous les trajets de porte : somme observee = k * charge des portes + reste,
    sur les capteurs entrants (somme des charges, pas de poids par capteur), borne a 0."""
    cols = mask.any(0)
    g = A.sum(0)[cols].sum()
    return max(0.0, float((obs[cols].sum() - rest[cols].sum()) / g)) if g > 0 else 1.0


def ajuste_k(
    A: np.ndarray,
    Ae: np.ndarray,
    rest: np.ndarray,
    obs: np.ndarray,
    mask: np.ndarray,
    fit: list[int],
    lam: float,
    floor_rel: float = FLOOR_REL,
) -> tuple[np.ndarray, float, np.ndarray]:
    """Facteurs k par porte (moindres carres bornes, ridge vers le facteur global k_bar).

    Une ligne par porte p de `fit` : (sum_q k_q A[q, M_p] + rest[M_p] - O_p) / O_p, M_p = capteurs
    entrants de p, O_p = leur observe ; les portes hors `fit` valent k_bar (repli) ; penalite
    lam * ||c_p (k_p - k_bar)||^2 (c_p = norme de la colonne ponderee : lam sans dimension, 0 = libre,
    infini = k_bar partout). Bornes : plancher floor_rel * k_bar ; PLAFOND k_p <= O_p / charge des
    seuls entrants de p sur M_p (les entrants seuls ne depassent pas l'observe). Retourne
    (k[n], k_bar, plafonne[n])."""
    n = A.shape[0]
    kb = k_global(A, rest, obs, mask)
    F = [p for p in fit if mask[p].any()]
    k = np.full(n, kb)
    plaf = np.zeros(n, bool)
    if not F:
        return k, kb, plaf
    O = np.array([obs[mask[p]].sum() for p in F])
    M = np.array([[A[q, mask[p]].sum() for q in F] for p in F])
    fixed = np.array(
        [
            rest[mask[p]].sum()
            + kb * sum(A[q, mask[p]].sum() for q in range(n) if q not in F)
            for p in F
        ]
    )
    X, y = M / O[:, None], (O - fixed) / O
    c = np.linalg.norm(X, axis=0)
    ent = np.array([Ae[p, mask[p]].sum() for p in F])
    ub = np.where(ent > 0, O / np.where(ent > 0, ent, 1.0), np.inf)
    lb = np.minimum(floor_rel * kb, ub)
    r = lsq_linear(
        np.vstack([X, np.sqrt(lam) * np.diag(c)]),
        np.concatenate([y, np.sqrt(lam) * c * kb]),
        bounds=(lb, ub),
    )
    k[F] = r.x
    plaf[F] = r.x >= ub - 1e-9
    return k, kb, plaf


def repli_valeur(k_bar: float) -> float:
    """Repli des portes sans capteur entrant exploitable : facteur global k_bar (voir rapport)."""
    return float(k_bar)


def ecarts_portes(
    A: np.ndarray, rest: np.ndarray, obs: np.ndarray, k: np.ndarray, mask: np.ndarray
) -> np.ndarray:
    """Pour chaque porte : charge modelee / observe - 1 sur ses capteurs (NaN si aucun capteur)."""
    n = A.shape[0]
    out = np.full(n, np.nan)
    pred = (k[:, None] * A).sum(0) + rest
    for p in range(n):
        m = mask[p]
        if m.any() and obs[m].sum() > 0:
            out[p] = pred[m].sum() / obs[m].sum() - 1.0
    return out


# ----------------------------------------------------------------------------- principal


def contexte(
    proc: Path = PROC, splits_path: Path | None = None, rayon: float = RAYON_M
):
    """Reseau, capteurs, observe journalier (jours d'apprentissage) : tout ce qui sert au calage."""
    edges = pl.read_parquet(proc / m4.NETWORK)
    n_edges = int(edges["edge_id"].max()) + 1
    portes = pl.read_parquet(proc / "portes.parquet").sort("porte_id")
    gates = [f"P{p:02d}" for p in portes["porte_id"]]
    days = splits_guard.restrict_days(dp.jours_retenus(), splits_path)
    sp = stations_portes(proc, rayon, splits_path)
    stations_all = sorted(set(sp["iu_ac"].to_list()))
    _, daily = dp.hourly_profile(proc / "counts.parquet", stations_all, days)
    obs_map = dict(
        zip(daily["iu_ac"].to_list(), daily["obs_day"].to_list(), strict=True)
    )
    sp = sp.filter(pl.col("iu_ac").is_in(list(obs_map)))
    stations = sorted(set(sp["iu_ac"].to_list()))
    st_edges = pc.station_table(proc).filter(pl.col("iu_ac").is_in(stations))
    obs = np.array([obs_map[s] for s in stations], float)
    return {
        "edges": edges,
        "n_edges": n_edges,
        "gates": gates,
        "days": days,
        "sp": sp,
        "stations": stations,
        "st_edges": st_edges,
        "obs": obs,
    }


def masques(ctx: dict, entrant: bool, stations: list[int] | None = None) -> np.ndarray:
    """mask[p, s] : station s proche de la porte p dans le sens demande (stations restreintes si
    `stations` est donne)."""
    gates, sts = ctx["gates"], ctx["stations"]
    spos = {s: i for i, s in enumerate(sts)}
    keep = set(stations) if stations is not None else None
    m = np.zeros((len(gates), len(sts)), bool)
    for r in ctx["sp"].filter(pl.col("entrant") == entrant).iter_rows(named=True):
        if keep is None or r["iu_ac"] in keep:
            m[gates.index(r["z"]), spos[r["iu_ac"]]] = True
    return m


def portes_calables(mask: np.ndarray, A: np.ndarray, obs: np.ndarray) -> list[int]:
    """Portes avec au moins un capteur entrant, un debit observe > 0 et des trajets de la porte."""
    return [
        p
        for p in range(mask.shape[0])
        if mask[p].any() and obs[mask[p]].sum() > 0 and A[p, mask[p]].sum() > 0
    ]


def plis_stations(ctx: dict) -> list[np.ndarray]:
    """Deux plis de stations (rang pair / impair dans la liste triee), en masques booleens."""
    n = len(ctx["stations"])
    return [np.arange(n) % 2 == i for i in (0, 1)]


def validation_croisee(cal: dict, ctx: dict, lam: float) -> dict:
    """k ajuste sur un pli de stations, ecart mesure sur l'autre (portes ayant des capteurs entrants
    dans les deux plis). Comparaison avec k = 1 (V1.7) et k = k_bar sur les memes portes/plis."""
    A, Ae, rest, obs, m = cal["A"], cal["Ae"], cal["rest"], cal["obs"], cal["m_in"]
    n = A.shape[0]
    e_fit, e_un, e_glob = [], [], []
    for tr in plis_stations(ctx):
        m_tr, m_te = m & tr[None, :], m & ~tr[None, :]
        ok = [p for p in portes_calables(m_tr, A, obs) if m_te[p].any()]
        k, kb, _ = ajuste_k(A, Ae, rest, obs, m_tr, ok, lam)
        for vec, acc in ((k, e_fit), (np.ones(n), e_un), (np.full(n, kb), e_glob)):
            e = ecarts_portes(A, rest, obs, vec, m_te)
            acc += [abs(e[p]) for p in ok]
    ab = np.array(e_fit)
    return {
        "lambda": lam,
        "portes_x_plis": len(e_fit),
        "dans_10pct": int((ab <= TOL).sum()),
        "ecart_abs_median": float(np.median(ab)) if len(ab) else None,
        "ecart_abs_median_k1": float(np.median(e_un)) if e_un else None,
        "ecart_abs_median_kglobal": float(np.median(e_glob)) if e_glob else None,
    }


def calage(ctx: dict, base: pl.DataFrame, log=print) -> dict:
    """Charges de la demande de base, lambda par validation croisee, facteurs par porte."""
    g = dp.Graph(ctx["edges"])
    gates = ctx["gates"]
    tot, ent = charges_par_groupe(g, base, gates, ctx["n_edges"])
    n = len(gates)
    L = matrice_stations(tot, ctx["st_edges"], ctx["stations"])
    Le = matrice_stations(ent, ctx["st_edges"], ctx["stations"])
    cal = {
        "g": g,
        "A": L[:n],
        "Ae": Le,
        "rest": L[n],
        "obs": ctx["obs"],
        "m_in": masques(ctx, True),
        "m_out": masques(ctx, False),
    }
    cal["fit"] = portes_calables(cal["m_in"], cal["A"], cal["obs"])
    cv = [validation_croisee(cal, ctx, lam) for lam in LAMBDAS]
    best = min(cv, key=lambda r: (r["ecart_abs_median"], r["lambda"]))
    k, kb, plaf = ajuste_k(
        cal["A"],
        cal["Ae"],
        cal["rest"],
        cal["obs"],
        cal["m_in"],
        cal["fit"],
        best["lambda"],
    )
    cal.update(
        k_fin=k,
        k_bar=kb,
        cap_hit=plaf,
        repli=repli_valeur(kb),
        lam=best["lambda"],
        cv=cv,
    )
    log(
        f"{len(cal['fit'])} portes calees ; k_bar={kb:.3f} ; lambda={best['lambda']} "
        f"(CV |ecart| median {best['ecart_abs_median']:.3f})"
    )
    return cal


def tableau_portes(
    cal: dict, ctx: dict, apres: dict, base: pl.DataFrame, new: pl.DataFrame
) -> pl.DataFrame:
    """Tableau par porte : entrants/sortants avant et apres, facteur, source, ecarts entrants/sortants
    (charge modelee / observe - 1, capteurs entrants et sortants proches)."""
    gates = ctx["gates"]
    n = len(gates)
    rows = []
    obs = cal["obs"]
    e_av = ecarts_portes(cal["A"], cal["rest"], obs, np.ones(n), cal["m_in"])
    s_av = ecarts_portes(cal["A"], cal["rest"], obs, np.ones(n), cal["m_out"])
    e_ap = ecarts_portes(apres["A"], apres["rest"], obs, np.ones(n), cal["m_in"])
    s_ap = ecarts_portes(apres["A"], apres["rest"], obs, np.ones(n), cal["m_out"])
    for p, z in enumerate(gates):

        def cnt(df, col, z=z):
            return int(df.filter(pl.col(col) == z).height)

        source = "capteur" if p in cal["fit"] else "repli"
        rows.append(
            {
                "porte": z,
                "capteurs_entrants": int(cal["m_in"][p].sum()),
                "capteurs_sortants": int(cal["m_out"][p].sum()),
                "obs_entrants_somme_j": float(obs[cal["m_in"][p]].sum()),
                "obs_entrant_max_j": float(obs[cal["m_in"][p]].max())
                if cal["m_in"][p].any()
                else None,
                "entrants_avant": cnt(base, "origin_zone"),
                "entrants_apres": cnt(new, "origin_zone"),
                "sortants_avant": cnt(base, "dest_zone"),
                "sortants_apres": cnt(new, "dest_zone"),
                "facteur": float(cal["k_fin"][p]),
                "borne": "plafond"
                if cal["cap_hit"][p]
                else (
                    "plancher"
                    if abs(cal["k_fin"][p] - FLOOR_REL * cal["k_bar"]) < 1e-6
                    and p in cal["fit"]
                    else ""
                ),
                "source": source,
                "ecart_ent_avant": float(e_av[p]),
                "ecart_ent_apres": float(e_ap[p]),
                "ecart_sor_avant": float(s_av[p]),
                "ecart_sor_apres": float(s_ap[p]),
            }
        )
    return pl.DataFrame(rows)


def sha(path: Path) -> str:
    return m4.sha(path)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--proc", type=Path, default=PROC)
    ap.add_argument("--base", type=Path, default=BASE)
    ap.add_argument("--out-dir", type=Path, default=ROOT / "demand")
    ap.add_argument("--results", type=Path, default=ROOT / "results" / "N2")
    ap.add_argument("--seed", type=int, default=dp.SEED)
    a = ap.parse_args(argv)
    if sha(a.base) != SHA_BASE:
        raise SystemExit(
            f"base V1.7 modifiee ou differente : {sha(a.base)} != {SHA_BASE}"
        )
    ctx = contexte(a.proc)
    base = pl.read_parquet(a.base)
    cal = calage(ctx, base)
    cv = cal["cv"]
    k_porte = {z: float(cal["k_fin"][i]) for i, z in enumerate(ctx["gates"])}
    r = m4.build(
        a.proc,
        out_dir=a.out_dir,
        results=a.results,
        seed=a.seed,
        k_porte=k_porte,
        noms=NOMS,
        suffixe_source=SUFFIXE,
    )
    new = pl.read_parquet(a.out_dir / NOMS[2])
    n = len(ctx["gates"])
    tot, _ent = charges_par_groupe(cal["g"], new, ctx["gates"], ctx["n_edges"])
    Ln = matrice_stations(tot, ctx["st_edges"], ctx["stations"])
    apres = {"A": Ln[:n], "rest": Ln[n]}
    tab = tableau_portes(cal, ctx, apres, base, new)
    a.results.mkdir(parents=True, exist_ok=True)
    tab.write_parquet(a.results / "N2_portes_avant_apres.parquet")
    out = {
        "base_sha256": SHA_BASE,
        "splits_sha256": splits_guard.splits_hash(),
        "jours_apprentissage": len(ctx["days"]),
        "stations": len(ctx["stations"]),
        "rayon_m": RAYON_M,
        "repli": cal["repli"],
        "lambda": cal["lam"],
        "floor_rel": FLOOR_REL,
        "portes_calees": len(cal["fit"]),
        "validation_croisee": cv,
        "k_porte": k_porte,
        "trajets": {"base": base.height, "n2": new.height},
        "fichiers": r["fichiers"],
        "structure_n2": r["structure"]["v1.7"],
        "resume_ecarts_n2": r["resume_ecarts"],
        "ajustement_journalier": r["ajustement_journalier"],
    }
    (a.results / "N2_echange_portes.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False, default=str), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                k: out[k]
                for k in ("repli", "portes_calees", "validation_croisee", "trajets")
            },
            default=str,
        )
    )


if __name__ == "__main__":
    main()
