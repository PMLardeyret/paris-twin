"""N2 v2 : calage CONJOINT du facteur par porte, du facteur de la couche interne (et des navettes
internes si demande), sur deux groupes de stations de calage (donnees seulement, aucun run moteur).

Usage (racine du depot) :
    uv run --project pipeline python tools/n2_echange_portes_v2.py [--out-dir demand] [--results results/N2v2]

Methode (voir docs/reports/N2_echange_portes_v2.md) :
- base = V1.7 (`demand/provisional_v1.7_v2.parquet`, SHA verifie, jamais modifiee) ;
- groupes de stations (JOURS ET STATIONS D'APPRENTISSAGE SEULEMENT, `splits_guard`) : PRES = <= 1 500 m
  d'une porte (capteurs de `portes_controle`) ; LOIN = toutes les aretes a >= 3 000 m d'une porte
  (stations_eloignees de M4) ; les deux sont ajustes ensemble ;
- modele lineaire par heure h : debit(s, h) = sum_p k_p G[p,h,s] + k_aa AA[h,s] + k_int I[h,s], les
  composantes etant la charge tout-ou-rien a vide des trajets de V1.7 (groupes : trajets de la porte p,
  navettes internes, couche interne), repartie par heure avec la forme horaire propre a chaque groupe ;
- moindres carres bornes ; les portes sans capteur a 1,5 km partagent UN facteur de repli (k_rep, ajuste
  conjointement, etiquete `repli`) ; ridge des k_p vers k_rep, lambda par validation croisee
  leave-one-door-out ;
- bornes (garde-fous SANS SOURCE, docs/params_proposal.toml [n2_v2]) ; plus de plancher 0,2.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from pipeline import demand_provisional as dp
from pipeline import splits_guard


def _load(name: str, fname: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / fname)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


m4 = _load("m4", "m4_demande_v17.py")
n2 = _load("n2v1", "n2_echange_portes.py")

PROC = ROOT / "data" / "processed"
BASE = ROOT / "demand" / "provisional_v1.7_v2.parquet"
SHA_BASE = n2.SHA_BASE
SHA_V1 = "f275b2d9"  # prefixe du fichier N2 v1 (intact)
RAYON_PRES_M = 1500.0
TOL = 0.15  # critere PM N2 v2
H_CRITERE = (8, 18)
# Heures de l'ajustement (choix de travail) : pointes du matin et du soir
H_AJUST = (7, 8, 9, 17, 18, 19)
# Garde-fous (SANS SOURCE, a valider par PM) : bornes des facteurs
LB_K, UB_K = 0.01, 5.0
LB_AUX, UB_AUX = 0.25, 10.0  # k_aa, k_int
LAMBDAS = (0.0, 0.1, 1.0, 10.0, 100.0, 1000.0, 100000.0)
NOMS = (
    "provisional_v1.7_n2v2_mobpro.parquet",
    "provisional_v1.7_n2v2_interne.parquet",
    "provisional_v1.7_n2v2.parquet",
)
SUFFIXE = "+n2v2_porte"
W_SOMME = 50.0  # poids des lignes « somme du groupe » (une erreur de 5 % = W unites)


# ----------------------------------------------------------------------------- composantes


def groupes_trajets(trips: pl.DataFrame, gates: list[str]) -> tuple[np.ndarray, list]:
    """Groupe de chaque trajet : 2*p + (0 aller | 1 retour) pour la porte p ; 2n = navettes internes
    (aller), 2n+1 = navettes internes (retour), 2n+2 = couche interne. Retourne (grp, noms)."""
    n = len(gates)
    pos = {z: i for i, z in enumerate(gates)}
    src = trips["source"].to_list()
    oz, dz = trips["origin_zone"].to_list(), trips["dest_zone"].to_list()
    grp = np.empty(len(src), np.int64)
    for i, (s, a, b) in enumerate(zip(src, oz, dz, strict=True)):
        if "interne_paris" in s:
            grp[i] = 2 * n + 2
            continue
        r = 1 if "retour" in s else 0
        p = pos.get(a, pos.get(b))
        grp[i] = 2 * p + r if p is not None else 2 * n + r
    return grp, n


def composantes(g, trips: pl.DataFrame, gates: list[str], n_edges: int):
    """(load[groupe, arete], part_horaire[groupe, 24]) sur les trajets de base."""
    grp, n = groupes_trajets(trips, gates)
    ng = 2 * n + 3
    o = g.idx(trips["origin"].to_numpy())
    d = g.idx(trips["destination"].to_numpy())
    load = m4.load_par_groupe(g, o, d, np.ones(len(o)), grp, ng, n_edges)
    h = (trips["depart_s"].to_numpy() // 3600).astype(np.int64)
    cnt = np.zeros((ng, 24))
    np.add.at(cnt, (grp, h), 1.0)
    tot = cnt.sum(1, keepdims=True)
    part = np.divide(cnt, tot, out=np.zeros_like(cnt), where=tot > 0)
    return load, part, cnt.sum(1)


def modele_base(
    load, part, cnt, st_edges, stations, n: int, prof, n_int: float
) -> dict:
    """Pieces du modele non lineaire (le residu de la couche interne est ecrete a 0, comme M4) :
    Ex[h][s, c] (c = 0..n-1 portes, n = navettes internes) = charge horaire des navettes du groupe c ;
    navh[c, h] = trajets/h par unite de k ; V[c] = trajets/jour ; ell_i[s] = charge par trajet interne."""
    L = n2.matrice_stations(load, st_edges, stations)  # [groupe, station]
    Ex = {}
    for h in range(24):
        Lh = L * part[:, h][:, None]
        X = np.zeros((len(stations), n + 1))
        for c in range(n + 1):
            X[:, c] = Lh[2 * c] + Lh[2 * c + 1]
        Ex[h] = X
    navh = np.array(
        [
            [
                cnt[2 * c] * part[2 * c, h] + cnt[2 * c + 1] * part[2 * c + 1, h]
                for h in range(24)
            ]
            for c in range(n + 1)
        ]
    )
    V = np.array([cnt[2 * c] + cnt[2 * c + 1] for c in range(n + 1)])
    return {
        "Ex": Ex,
        "navh": navh,
        "V": V,
        "ell_i": L[2 * n + 2] / cnt[2 * n + 2],
        "prof": np.asarray(prof),
        "n_int": n_int,
        "n": n,
    }


def flux(M: dict, kvec: np.ndarray, k_int: float, h: int) -> np.ndarray:
    """Debit modele par station a l'heure h (kvec : n+1 facteurs portes + navettes internes)."""
    nav_h = kvec @ M["navh"]
    D = float(kvec @ M["V"]) + k_int * M["n_int"]
    int_h = np.maximum(D * M["prof"] - nav_h, 0.0)
    return M["Ex"][h] @ kvec + int_h[h] * M["ell_i"]


def ajuste(
    M: dict,
    Oh: dict[int, np.ndarray],
    grp_idx: dict[str, np.ndarray],
    own: list[int],
    lam: float,
    exclu: np.ndarray | None = None,
    fit_aa: bool = True,
    heures=H_AJUST,
) -> dict:
    """Moindres carres non lineaires bornes. Parametres : k_p des portes `own` (capteur), k_rep (portes
    restantes), k_aa, k_int. `exclu` : stations retirees de l'ajustement (leave-one-door-out)."""
    n = M["n"]
    own = list(own)
    no = len(own)
    keep = np.ones(len(next(iter(Oh.values()))), bool)
    if exclu is not None:
        keep &= ~exclu
    obs_med = float(np.median(np.concatenate([Oh[h][keep] for h in heures])))
    sc = {h: 0.3 * np.sqrt(np.maximum(Oh[h], 1.0) * obs_med) for h in heures}
    owns = {p: q for q, p in enumerate(own)}

    def kvec(th):
        k = np.empty(n + 1)
        for p in range(n):
            k[p] = th[owns[p]] if p in owns else th[no]
        k[n] = th[no + 1]
        return k

    cscale = np.ones(
        no
    )  # echelle de la penalite : poids relatif d'une porte (volume de ses trajets)
    cscale[:] = [M["V"][p] / M["V"][:n].sum() * n for p in own]

    def res(th):
        k = kvec(th)
        out = []
        for h in heures:
            f = flux(M, k, th[no + 2], h)
            out.append(((f - Oh[h]) / sc[h])[keep])
            for idx in grp_idx.values():
                m = idx & keep
                if m.any() and Oh[h][m].sum() > 0:
                    out.append(
                        np.array([W_SOMME * (f[m].sum() / Oh[h][m].sum() - 1.0) / 0.05])
                    )
        out.append(np.sqrt(lam) * cscale * (th[:no] - th[no]))
        return np.concatenate(out)

    lb = np.array([LB_K] * (no + 1) + [LB_AUX, LB_AUX])
    ub = np.array([UB_K] * (no + 1) + [UB_AUX, UB_AUX])
    if not fit_aa:
        lb[no + 1], ub[no + 1] = 1.0 - 1e-9, 1.0 + 1e-9
    th0 = np.clip(np.array([0.4] * (no + 1) + [1.0, 1.0]), lb + 1e-6, ub - 1e-6)
    th0[no + 1] = np.clip(1.0, lb[no + 1], ub[no + 1])
    r = least_squares(
        res, th0, bounds=(lb, ub), method="trf", x_scale=1.0, max_nfev=300
    )
    th = r.x
    k = kvec(th)
    return {
        "k": k[:n],
        "k_rep": float(th[no]),
        "k_aa": float(th[no + 1]),
        "k_int": float(th[no + 2]),
        "cout": float(r.cost),
        "nfev": int(r.nfev),
        "bornes": [
            (
                ["k_rep", "k_aa", "k_int"][q - no] if q >= no else f"k_P{own[q]:02d}",
                "inf" if th[q] <= lb[q] + 1e-6 else "sup",
            )
            for q in range(no + 3)
            if th[q] <= lb[q] + 1e-6 or th[q] >= ub[q] - 1e-6
        ],
    }


def predit(M, h, sol):
    """Debit modele par station a l'heure h pour la solution `sol`."""
    return flux(M, np.concatenate([sol["k"], [sol["k_aa"]]]), sol["k_int"], h)


def ecart_groupe(pred, obs, m) -> float:
    return float(pred[m].sum() / obs[m].sum() - 1.0) if m.any() else float("nan")


# ----------------------------------------------------------------------------- contexte


def contexte(proc: Path = PROC, splits_path: Path | None = None) -> dict:
    edges = pl.read_parquet(proc / m4.NETWORK)
    nodes = pl.read_parquet(proc / "network_nodes.parquet")
    portes = pl.read_parquet(proc / "portes.parquet").sort("porte_id")
    gates = [f"P{p:02d}" for p in portes["porte_id"]]
    days = splits_guard.restrict_days(dp.jours_retenus(), splits_path)
    se = pl.read_parquet(proc / "sensor_edges_v2.parquet")
    perm = se.filter(
        (pl.col("kind") == "permanent")
        & pl.col("usable")
        & pl.col("iu_ac").is_not_null()
    )
    stations = splits_guard.restrict_stations(
        perm["iu_ac"].unique().to_list(), splits_path
    )
    obs = m4.observe_horaire(proc / "counts.parquet", stations, days)
    obs_ids = set(obs["iu_ac"].to_list())
    far = m4.stations_eloignees(se, edges, nodes, portes, stations)
    far_ids = set(far["iu_ac"].to_list()) & obs_ids
    sp = n2.stations_portes(proc, RAYON_PRES_M, splits_path)
    near_ids = (set(sp["iu_ac"].to_list()) & obs_ids) - far_ids
    fit_ids = sorted(near_ids | far_ids)
    return {
        "edges": edges,
        "n_edges": int(edges["edge_id"].max()) + 1,
        "gates": gates,
        "days": days,
        "se": se,
        "obs": obs,
        "sp": sp,
        "near": near_ids,
        "far": far_ids,
        "fit": fit_ids,
        "stations_calage": sorted(obs_ids),
    }


def matrices(ctx, base):
    """Charges de base, modele et observe sur les stations d'ajustement (pres + loin)."""
    g = dp.Graph(ctx["edges"])
    n = len(ctx["gates"])
    load, part, cnt = composantes(g, base, ctx["gates"], ctx["n_edges"])
    ids = ctx["fit"]
    st_edges = (
        ctx["se"]
        .filter(
            (pl.col("kind") == "permanent")
            & pl.col("usable")
            & pl.col("iu_ac").is_not_null()
            & pl.col("edge_id").is_not_null()
        )
        .select(pl.col("iu_ac").cast(pl.Int64), "edge_id")
        .unique()
        .filter(pl.col("iu_ac").is_in(ids))
        .sort("iu_ac", "edge_id")
    )
    ids = sorted(set(st_edges["iu_ac"].to_list()))
    ctx["fit"] = ids
    obs = ctx["obs"]
    Oh = {}
    for h in range(24):
        q = obs.filter((pl.col("h") == h) & pl.col("iu_ac").is_in(ids))
        qm = dict(zip(q["iu_ac"].to_list(), q["q"].to_list(), strict=True))
        Oh[h] = np.array([qm[s] for s in ids], float)
    prof, _ = dp.hourly_profile(
        PROC / "counts.parquet", ctx["stations_calage"], ctx["days"]
    )
    m4j = json.loads(
        (ROOT / "results" / "M4" / "M4_demande_v1.7_v2.json").read_text(
            encoding="utf-8"
        )
    )
    n_int = m4j["ajustement_journalier"]["f_int"] * m4.U_INT
    M = modele_base(load, part, cnt, st_edges, ids, n, prof, n_int)
    ctx["near_m"] = np.array([s in ctx["near"] for s in ids])
    ctx["far_m"] = np.array([s in ctx["far"] for s in ids])
    return g, M, Oh, cnt, st_edges


def portes_capteur(ctx) -> dict[int, np.ndarray]:
    """Pour chaque porte p ayant au moins un capteur d'apprentissage a <= 1,5 km : masque stations."""
    ids = ctx["fit"]
    pos = {s: i for i, s in enumerate(ids)}
    out = {}
    for z, sub in ctx["sp"].group_by("z"):
        m = np.zeros(len(ids), bool)
        for s in sub["iu_ac"].to_list():
            if s in pos:
                m[pos[s]] = True
        if m.any():
            out[ctx["gates"].index(z[0])] = m
    return out


def groupes(ctx):
    return {"pres": ctx["near_m"], "loin": ctx["far_m"]}


def resume_groupes(M, Oh, sol, ctx, heures=range(24)):
    rows = []
    for h in heures:
        pr = predit(M, h, sol)
        for gname, m in groupes(ctx).items():
            rows.append(
                {
                    "heure": h,
                    "groupe": gname,
                    "stations": int(m.sum()),
                    "observe": float(Oh[h][m].sum()),
                    "modele": float(pr[m].sum()),
                    "ecart": ecart_groupe(pr, Oh[h], m),
                }
            )
    return rows


def lodo(M, Oh, ctx, lam, fit_aa, own) -> list[dict]:
    """Leave-one-door-out : la porte p devient repli et ses stations (<= 1,5 km) sont retirees de
    l'ajustement ; ecart (somme des stations de p, 8 h et 18 h) modele / observe."""
    pc = portes_capteur(ctx)
    out = []
    for p in own:
        sol = ajuste(
            M,
            Oh,
            groupes(ctx),
            [q for q in own if q != p],
            lam,
            exclu=pc[p],
            fit_aa=fit_aa,
        )
        r = {
            "porte": ctx["gates"][p],
            "stations": int(pc[p].sum()),
            "k_hors_echantillon": float(sol["k"][p]),
        }
        for h in H_CRITERE:
            r[f"ecart_{h}h"] = ecart_groupe(predit(M, h, sol), Oh[h], pc[p])
        out.append(r)
    return out


def baseline_v17(M, Oh, ctx, own) -> list[dict]:
    """Memes portes, k = 1 partout (V1.7 inchangee) : ecart sur les stations de chaque porte."""
    pc = portes_capteur(ctx)
    ones = {"k": np.ones(M["n"]), "k_aa": 1.0, "k_int": 1.0}
    return [
        {"porte": ctx["gates"][p]}
        | {
            f"ecart_{h}h": ecart_groupe(predit(M, h, ones), Oh[h], pc[p])
            for h in H_CRITERE
        }
        for p in own
    ]


def tableau_lodo(rows):
    a = np.array([[abs(r["ecart_8h"]), abs(r["ecart_18h"])] for r in rows])
    return {
        "portes": len(rows),
        "mediane_abs_8h": float(np.median(a[:, 0])),
        "mediane_abs_18h": float(np.median(a[:, 1])),
        "dans_15pct_8h": int((a[:, 0] <= TOL).sum()),
        "dans_15pct_18h": int((a[:, 1] <= TOL).sum()),
        "dans_15pct_8h_et_18h": int(((a <= TOL).all(1)).sum()),
    }


def sha(p: Path) -> str:
    return m4.sha(p)


def main(argv=None) -> None:
    global W_SOMME, UB_AUX, LB_K
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--proc", type=Path, default=PROC)
    ap.add_argument("--base", type=Path, default=BASE)
    ap.add_argument("--out-dir", type=Path, default=ROOT / "demand")
    ap.add_argument("--results", type=Path, default=ROOT / "results" / "N2v2")
    ap.add_argument("--seed", type=int, default=dp.SEED)
    ap.add_argument(
        "--sans-aa", action="store_true", help="k_aa fixe a 1 (f_nav inchange)"
    )
    ap.add_argument("--sans-fichier", action="store_true")
    ap.add_argument("--w-somme", type=float, default=W_SOMME)
    ap.add_argument("--ub-aux", type=float, default=UB_AUX)
    ap.add_argument("--lb-k", type=float, default=LB_K)
    ap.add_argument("--lambdas", type=float, nargs="*", default=list(LAMBDAS))
    ap.add_argument("--sans-lodo-final", action="store_true")
    a = ap.parse_args(argv)
    if sha(a.base) != SHA_BASE:
        raise SystemExit("base V1.7 modifiee")
    W_SOMME, UB_AUX, LB_K = a.w_somme, a.ub_aux, a.lb_k
    fit_aa = not a.sans_aa
    ctx = contexte(a.proc)
    base = pl.read_parquet(a.base)
    g, M, Oh, cnt, st_edges = matrices(ctx, base)
    n = len(ctx["gates"])
    pcap = portes_capteur(ctx)
    own = sorted(p for p in pcap if cnt[2 * p] + cnt[2 * p + 1] > 0)
    print(
        f"stations pres {ctx['near_m'].sum()} loin {ctx['far_m'].sum()} ; portes calees {len(own)}",
        flush=True,
    )
    cv = []
    for lam in a.lambdas:
        rows = lodo(M, Oh, ctx, lam, fit_aa, own)
        t = tableau_lodo(rows)
        t["lambda"] = lam
        cv.append(t)
        print(t, flush=True)
    # regle de parcimonie fixee avant lecture : le PLUS GRAND lambda (modele le plus simple) dont le score
    # leave-one-door-out (somme des medianes 8 h + 18 h) est a <= 5 % du meilleur
    sc_ = {t["lambda"]: t["mediane_abs_8h"] + t["mediane_abs_18h"] for t in cv}
    best = next(
        t
        for t in sorted(cv, key=lambda t: -t["lambda"])
        if sc_[t["lambda"]] <= 1.05 * min(sc_.values())
    )
    lam = best["lambda"]
    sol = ajuste(M, Oh, groupes(ctx), own, lam, fit_aa=fit_aa)
    ones = {"k": np.ones(n), "k_aa": 1.0, "k_int": 1.0, "k_rep": 1.0}
    avant = resume_groupes(M, Oh, ones, ctx)
    apres = resume_groupes(M, Oh, sol, ctx)
    lo = lodo(M, Oh, ctx, lam, fit_aa, own)
    a.results.mkdir(parents=True, exist_ok=True)
    res = {
        "base_sha256": SHA_BASE,
        "splits_sha256": splits_guard.splits_hash(),
        "jours_apprentissage": len(ctx["days"]),
        "stations_pres": int(ctx["near_m"].sum()),
        "stations_loin": int(ctx["far_m"].sum()),
        "heures_ajustement": list(H_AJUST),
        "lambda": lam,
        "cv_lambda": cv,
        "k_porte": {ctx["gates"][p]: float(sol["k"][p]) for p in range(n)},
        "portes_capteur": [ctx["gates"][p] for p in own],
        "k_rep": sol["k_rep"],
        "k_aa": sol["k_aa"],
        "k_int": sol["k_int"],
        "bornes_atteintes": sol["bornes"],
        "fit_aa": fit_aa,
        "avant_modele": avant,
        "apres_modele": apres,
        "lodo": lo,
        "lodo_resume": tableau_lodo(lo),
        "lodo_k1": baseline_v17(M, Oh, ctx, own),
        "lodo_k1_resume": tableau_lodo(baseline_v17(M, Oh, ctx, own)),
    }
    if not a.sans_fichier:
        k_porte = {z: float(sol["k"][i]) for i, z in enumerate(ctx["gates"])}
        r = m4.build(
            a.proc,
            out_dir=a.out_dir,
            results=a.results,
            seed=a.seed,
            k_porte=k_porte,
            noms=NOMS,
            suffixe_source=SUFFIXE,
            k_aa=sol["k_aa"],
            k_int=sol["k_int"],
            residuel_v2=True,
            log=print,
        )
        new = pl.read_parquet(a.out_dir / NOMS[2])
        l24 = m4.load_horaire(g, new, ctx["n_edges"])
        l24b = m4.load_horaire(g, base, ctx["n_edges"])
        obs = ctx["obs"]
        fin = {}
        for nom, l in (("v1.7", l24b), ("n2v2", l24)):
            for gname, m in groupes(ctx).items():
                ids = [s for s, k in zip(ctx["fit"], m, strict=True) if k]
                se_ = st_edges.filter(pl.col("iu_ac").is_in(ids))
                fin[f"{nom}_{gname}"] = m4.compare_horaire(l, se_, obs).to_dicts()
        mid = sorted(set(ctx["stations_calage"]) - set(ctx["fit"]))
        se_mid = (
            ctx["se"]
            .filter(
                (pl.col("kind") == "permanent")
                & pl.col("usable")
                & pl.col("edge_id").is_not_null()
            )
            .select(pl.col("iu_ac").cast(pl.Int64), "edge_id")
            .unique()
            .filter(pl.col("iu_ac").is_in(mid))
        )
        for nom, l in (("v1.7", l24b), ("n2v2", l24)):
            fin[f"{nom}_milieu"] = m4.compare_horaire(l, se_mid, obs).to_dicts()
        pcap2 = portes_capteur(ctx)
        tab = []
        for p, z in enumerate(ctx["gates"]):
            row = {
                "porte": z,
                "facteur": float(sol["k"][p]),
                "source": "capteur" if p in own else "repli",
                "entrants_avant": base.filter(pl.col("origin_zone") == z).height,
                "entrants_apres": new.filter(pl.col("origin_zone") == z).height,
                "sortants_avant": base.filter(pl.col("dest_zone") == z).height,
                "sortants_apres": new.filter(pl.col("dest_zone") == z).height,
            }
            if p in pcap2:
                ids_p = [s_ for s_, k_ in zip(ctx["fit"], pcap2[p], strict=True) if k_]
                se_p = st_edges.filter(pl.col("iu_ac").is_in(ids_p))
                row["stations"] = len(ids_p)
                for nom, l in (("avant", l24b), ("apres", l24)):
                    c = m4.compare_horaire(l, se_p, obs)
                    for h in H_CRITERE:
                        row[f"observe_{h}h"] = float(c["observe"][h])
                        row[f"ecart_{nom}_{h}h"] = float(c["ecart_rel"][h])
                lo_p = next((r_ for r_ in lo if r_["porte"] == z), None)
                if lo_p:
                    for h in H_CRITERE:
                        row[f"lodo_{h}h"] = lo_p[f"ecart_{h}h"]
            tab.append(row)
        pl.DataFrame(tab).write_parquet(a.results / "N2v2_portes_avant_apres.parquet")
        res["tableau_portes"] = tab
        res["trajets_reels"] = fin
        res["trajets"] = {"base": base.height, "n2v2": new.height}
        res["fichiers"] = r["fichiers"]
        res["resume_ecarts_m4"] = r["resume_ecarts"]
        res["structure"] = r["structure"]["v1.7"]
    (a.results / "N2v2.json").write_text(
        json.dumps(res, indent=1, ensure_ascii=False, default=str), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                k: res[k]
                for k in (
                    "lambda",
                    "k_rep",
                    "k_aa",
                    "k_int",
                    "bornes_atteintes",
                    "lodo_resume",
                )
            },
            default=str,
        )
    )


if __name__ == "__main__":
    main()
