"""Protocole v3, P4 (S10_protocole_go_v3_v3 § 5.1 à 5.5 et § 5.7, § 8, § 9.4, et ajout daté du
2 janv. 2027, texte de `S10_ajout_entrees_v2.md`) : entrées sans capteur, bloc C, garde-fou
d'ADR-013 p.6 et sensibilité de calcul « marges seules ».

Usage (depuis pipeline/ ; étape sur données lancée par PM seulement, § 10.1 pt 6) :
    uv run python -m pipeline.entrees_v3 --apriori-dir <dossier du run --border-only> \
        [--e5-coupe] [--force]

Méthode figée (protocole signé, ADR-013, ajout du 2 janv.) ; ce module l'implémente sans la
changer. Les choix littéraux faits là où le texte est muet sont au DEC-log (2 janv. 2027,
« P4 entrees_v3 » et « P4 v2 »).

Notations par entrée e et heure h (moyenne des graines a priori) : R = réserve, O = départs à
l'origine sur l'arête d'entrée, P = R + O ; F_h = μ ρ_h δ_I si E5 est actif, 1 s'il est coupé.
- Entrées observées O (§ 5.2) : C_{e,h} = min(M_{e,h}, Q_e), Q_e = s₀ × voies_e × φ_e / ū ;
  réserve = C − F_h O (ajout pt 1) ; f = Σ ((C − F O) / R) n_s, soit f⁰ − μ δ_I V si E5 est
  actif. Profil r_h = Σ_O C / Σ_O P, ρ_h = r_h / r̄ écrêté à `C_RHO`.
- Entrées a priori A : x_{e,h} = μ ρ_h δ_e R_{e,h} + F_h O_{e,h} (ajout pt 1) ; prévision
  ŷ = f + μ Σ δ_e U_{s,e,h} + terme interne, U_{s,e,h} = Σ_{h_entrée} ρ_{h_entrée} n_s(e,
  h_entrée, h) ; n_s = moyenne des graines puis moyenne simple des arêtes notées de la série
  (`calib_report.station_sim`) ; colonne de δ_I : μ (U_I − V). Entrée non identifiée si
  Σ U < `C_VIS_MIN` Σ ρ R : δ = 1. E5 coupé : I à l'a priori (terme connu).
- Estimateur (§ 5.3) : résidu e = (ŷ − y) / (`C_GEH0` √max(y, `C_Y_MIN`)), unilatéral min(0, e) sur
  les cellules contraintes (k ≥ `K_CONTRAINT` sur ≥ `PART_CONTRAINT` des jours), par une variable
  d'écart ≥ 0. C1 : μ̂ à δ = 1. C2 : b_e = min(1,30 ; min_{h, R > 0} (Q_e − F_h^max O) /
  (μ̂ ρ_h R)), jamais sous 0, F_h^max = 1,30 μ̂ ρ_h (E5 actif) ou 1 ; b_e < 0,70 : « limitée par la
  capacité », δ_e = b_e ; sinon 0,70 ≤ δ_e ≤ b_e, 0,70 ≤ δ_I ≤ 1,30 ;
  δ̂ = argmin Σ e² + Σ ((δ − 1) / `C_SIGMA`)², `scipy.optimize.lsq_linear` (bvls, tol 1e-10).
- Publications (§ 5.4), garde-fou (§ 5.5 : R_e, R_{e,h}, signalement, T_largeur, T_classe,
  T_apriori, verdict, mention de largeur ; AUCUN effet sur le calcul), cellules (a), (b), (c),
  validation croisée par série, « marges seules » (§ 5.7, aucun run).
Sorties : `bordure_magenta_v4.parquet` (`--border-flows` : edge_id, hour, q_obs_vph, source ∈
{observe, estime_C}, 6 à 19 h), `origines_v3.parquet` (`--origin-scale` : hour, facteur, 6 à 19 h ;
facteur 1 si E5 est coupé), `entrees_v3_entrees.parquet` (une ligne par entrée a priori), et
`entrees_v3_stats.json`.

Observations lues uniquement via `splits_guard` (`offre_v3.charger_admission`) : séries de calage
notées du secteur (N27), jours de calage, lignes `usable` ; jamais une station tenue, de bordure ou
hors score. Les flux des entrées observées viennent du fichier de bordure existant (S2, sous
`splits_guard`), pas des comptages.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl
from scipy.optimize import lsq_linear

from pipeline import offre_v3 as ov
from pipeline import splits_guard
from pipeline.feux_reference import BDTOPO, arcs_observes

ROOT = ov.ROOT
PROC = ov.PROC
ARETES = PROC / "offre_v3_aretes.parquet"
CLASSES = PROC / "offre_v3_classes.json"
BORDURE_OBS = PROC / "bordure_magenta_v3.parquet"
BORDURE_OBS_STATS = PROC / "bordure_magenta_v3_stats.json"
OUT_BORD = PROC / "bordure_magenta_v4.parquet"
OUT_ORIG = PROC / "origines_v3.parquet"
OUT_ENTREES = PROC / "entrees_v3_entrees.parquet"
OUT_STATS = PROC / "entrees_v3_stats.json"

# ------------------------------------------------------------------ constantes (§ 8, figées)
H_FEN = tuple(range(6, 20))  # fenêtre des départs : P, x, fichiers (§ 5.1, 5.3, 5.5)
C_HEURES = tuple(range(7, 20))  # `C_HEURES` 7..19
C_Y_MIN = 25.0  # véh/h
C_GEH0 = 5.0
K_CONTRAINT = 15.0  # `C_CONTRAINT` : k ≥ 15 % (points de %) …
PART_CONTRAINT = 0.5  # … sur ≥ 50 % des jours
C_DELTA = (0.70, 1.30)
C_SIGMA = 0.30
C_VIS_MIN = 0.05
C_RHO = (0.5, 2.0)
MU_ALERTE = (0.5, 2.5)
R_SIGNAL = (0.5, 2.0)  # ADR-013 p.6 : > 2 ou < 0,5
L_VOIE_MIN = 2.50  # m, Certu D p.77 (lu par S7)
LSQ_TOL = 1e-10  # § 5.3
POINTE = (8, 9, 17, 18, 19)  # § 1
INTERNE = "interne"
TOL_BORNE = 1e-9  # « borne haute atteinte » du statut au pire cas (DEC-log, P4 v2)
# Ajout du 2 janv. 2027 pt 2 : mention obligatoire, texte exact, à côté de chaque verdict du § 5.5.
MENTION_LARGEUR = (
    "Largeur BD TOPO : valeur indicative, de trottoir à trottoir en ville (IGN, documentation "
    "BD TOPO, tronçon de route, édition de déc. 2026). Mesurée ou estimée, elle majore la largeur "
    "offerte à la circulation générale ; stationnement, bandes cyclables et couloirs de bus non "
    "documentés. Pour une valeur mesurée, le test de largeur peut infirmer, il ne peut pas "
    "confirmer ; pour une valeur calculée d'après le nombre de voies, il ne peut ni l'un ni "
    "l'autre, et l'origine de la valeur est inconnue pour ce tronçon. Dans ce second cas, le test "
    "est circulaire. Hors sens unique, partage par moitié supposé."
)
ROLES_ENTREE = ("entree", "entree_sortie")
# Bilans a priori de référence (S6_protocole_go_v2_v2 § 2, graines 1 à 10) : contrôle du § 5.1.
S6_BORDURE_SHA256 = {
    1: "debc33b9539fa7ae86219726dba3768478eb3a7deca04068d499e77dfe2f72e0",
    2: "4071c4f517758e2744c4e7e70575bfb18a4749a7732dbc3b9ca776d35792417f",
    3: "acb61c7d6dde9a11a0159ce40fbc1c3146ca6ba77d1ee314ea4136ccc35d3086",
    4: "86131cd71ca66cbeff501ed30a8b15035d61db03003404d0ee3e31bca490c9b3",
    5: "2abb2a5f7084c0e68b7ac6f632e1b382a7755fba138eb49ef80b97fdc37bbe02",
    6: "c9514dde4f07a1e84d758484b338a534e4ab1cc4a971e617c2d6948623336db6",
    7: "53de53c8de5dd6ee56ad12116a77825043720ce5432f559415e7db7e35cb1339",
    8: "3a2d56f79e0c06822e693efacdafa9dca1dfe42fe66737f664407dd101b8581a",
    9: "458652682221c7b3d1f0065390aa4acf36a7dbbbaad63f0701cf8e96597dcc7a",
    10: "1e39549ec22569792daa282ad4155515d4d627996cd9557ef02c270fee018200",
}

empreinte = ov.empreinte


def geh(m, c) -> np.ndarray:
    """GEH = √(2 (M − C)² / (M + C)) ; 0 si M = C = 0 (même définition que `calib_report`)."""
    m = np.asarray(m, dtype=float)
    c = np.asarray(c, dtype=float)
    s = m + c
    with np.errstate(invalid="ignore", divide="ignore"):
        g = np.sqrt(2.0 * (m - c) ** 2 / s)
    return np.where(s > 0, g, 0.0)


# ------------------------------------------------------------------ lecture (splits_guard)


def series_n27(se: pl.DataFrame, lots: dict[int, str], score: set[int]) -> pl.DataFrame:
    """(iu_ac, edge_id) : séries de CALAGE (lot de `splits_guard`) ayant des arcs `usable` du
    représentant dans le secteur noté, réduites à ces arcs (`go_secteur.series_secteur`)."""
    calage = sorted(i for i, lot in lots.items() if lot == "calage")
    arcs = arcs_observes(se, set(calage))
    return (
        arcs.filter(pl.col("edge_id").is_in(sorted(score)))
        .select("iu_ac", "edge_id")
        .sort("iu_ac", "edge_id")
    )


def cibles(counts: pl.LazyFrame, stations: set[int], days: list) -> pl.DataFrame:
    """(iu_ac, hour, y, n_jours, part_k15, n_jours_k) aux heures `C_HEURES` : y = moyenne des q
    `usable` sur les jours de calage (`calib_report.observed`) ; part_k15 = part des jours (à k
    publié) où k ≥ `K_CONTRAINT` ; séries sans `k` : part nulle (jamais contraintes)."""
    t = (
        counts.filter(
            pl.col("usable")
            & pl.col("q").is_not_null()
            & pl.col("iu_ac").cast(pl.Int64).is_in(sorted(stations))
            & pl.col("t_start_local").dt.date().is_in(sorted(days))
            & pl.col("t_start_local").dt.hour().is_in(list(C_HEURES))
        )
        .select(
            pl.col("iu_ac").cast(pl.Int64),
            pl.col("t_start_local").dt.hour().cast(pl.Int64).alias("hour"),
            pl.col("t_start_local").dt.date().alias("jour"),
            pl.col("q").cast(pl.Float64),
            pl.col("k").cast(pl.Float64),
        )
        .collect()
    )
    return (
        t.group_by("iu_ac", "hour")
        .agg(
            y=pl.col("q").mean(),
            n_jours=pl.col("jour").n_unique(),
            n_k15=pl.col("jour").filter(pl.col("k") >= K_CONTRAINT).n_unique(),
            n_jours_k=pl.col("jour").filter(pl.col("k").is_not_null()).n_unique(),
        )
        .with_columns(
            part_k15=pl.when(pl.col("n_jours_k") > 0)
            .then(pl.col("n_k15") / pl.col("n_jours_k"))
            .otherwise(None)
        )
        .with_columns(contraint=pl.col("part_k15").fill_null(0.0) >= PART_CONTRAINT)
        .drop("n_k15")
        .sort("iu_ac", "hour")
    )


# ------------------------------------------------------------------ a priori et incidence


def apriori(bilans: list[pl.DataFrame]) -> pl.DataFrame:
    """P_{e,h} = moyenne des graines de (réserve + origine) des bilans `bordure_s<graine>.csv`
    de `--border-only` (une table par graine), heures `H_FEN` ; colonnes edge_id, hour, P,
    reserve, origine."""
    if not bilans:
        raise ValueError("aucun bilan a priori")
    n = len(bilans)
    t = pl.concat(
        [
            b.select(
                pl.col("edge_id").cast(pl.Int64),
                pl.col("hour").cast(pl.Int64),
                pl.col("reserve").cast(pl.Float64),
                pl.col("origine").cast(pl.Float64),
            )
            for b in bilans
        ]
    ).filter(pl.col("hour").is_in(list(H_FEN)))
    return (
        t.group_by("edge_id", "hour")
        .agg(reserve=pl.col("reserve").sum() / n, origine=pl.col("origine").sum() / n)
        .with_columns(P=pl.col("reserve") + pl.col("origine"))
        .sort("edge_id", "hour")
    )


def tenseur(
    inc: pl.DataFrame, ser: pl.DataFrame, cells: list[tuple[int, int]], sources: list[str]
) -> tuple[np.ndarray, dict]:
    """N[c, j, i] = n_s(source j, h_entrée H_FEN[i], h) pour la cellule c = (s, h) : somme des
    classes, moyenne des graines (toutes les graines du fichier ; ligne absente = 0), puis moyenne
    simple des arêtes notées de la série. Lignes hors `H_FEN` (h_entrée) : ignorées, comptées."""
    n_seeds = inc["seed"].n_unique()
    if n_seeds == 0:
        raise ValueError("incidence vide")
    hors = inc.filter(~pl.col("h_entree").cast(pl.Int64).is_in(list(H_FEN)))
    nar = ser.group_by("iu_ac").agg(n_ar=pl.len())
    t = (
        inc.filter(
            pl.col("h_entree").cast(pl.Int64).is_in(list(H_FEN))
            & pl.col("h_passage").cast(pl.Int64).is_in(list(C_HEURES))
        )
        .select(
            pl.col("source").cast(pl.String),
            pl.col("h_entree").cast(pl.Int64),
            pl.col("edge_id").cast(pl.Int64),
            pl.col("h_passage").cast(pl.Int64).alias("hour"),
            pl.col("n").cast(pl.Float64),
        )
        .join(
            ser.select(pl.col("iu_ac").cast(pl.Int64), pl.col("edge_id").cast(pl.Int64)),
            on="edge_id",
        )
        .group_by("iu_ac", "hour", "source", "h_entree")
        .agg(n=pl.col("n").sum())
        .join(nar, on="iu_ac")
        .with_columns(n=pl.col("n") / n_seeds / pl.col("n_ar"))
    )
    ci = {c: k for k, c in enumerate(cells)}
    si = {s: k for k, s in enumerate(sources)}
    hi = {h: k for k, h in enumerate(H_FEN)}
    arr = np.zeros((len(cells), len(sources), len(H_FEN)))
    inconnues = set()
    for iu, h, src, he, n, _ in t.sort("iu_ac", "hour", "source", "h_entree").iter_rows():
        if (iu, h) not in ci:
            continue
        if src not in si:
            inconnues.add(src)
            continue
        arr[ci[(iu, h)], si[src], hi[he]] += n
    info = {
        "graines": n_seeds,
        "lignes_hors_fenetre_h_entree": hors.height,
        "sources_hors_entrees": sorted(inconnues),
    }
    if inconnues:
        raise ValueError(f"incidence : source(s) qui ne sont pas des entrées {sorted(inconnues)}")
    return arr, info


def verifier_graines(inc: pl.DataFrame, attendues=tuple(S6_BORDURE_SHA256)) -> pl.DataFrame:
    """P4-R2 (§ 5.1 : « moyenne sur les 10 graines du GO ») : l'incidence porte exactement les
    graines des bilans a priori contrôlés (1 à 10) ; sinon arrêt."""
    vues = sorted(int(s) for s in inc["seed"].unique().to_list())
    if vues != sorted(attendues):
        raise ValueError(f"incidence : graines {vues}, attendues {sorted(attendues)}")
    return inc


def p_interne_proxy(inc: pl.DataFrame) -> np.ndarray:
    """Poids horaires de la source interne pour R_I (DEC-log) : passages des tronçons internes
    par heure de départ (toutes arêtes), moyenne des graines ; l'incidence ne donne pas le
    nombre de tronçons internes."""
    n_seeds = max(inc["seed"].n_unique(), 1)
    g = (
        inc.filter(pl.col("source") == INTERNE)
        .group_by(pl.col("h_entree").cast(pl.Int64))
        .agg(n=pl.col("n").cast(pl.Float64).sum())
    )
    d = dict(g.iter_rows())
    return np.array([d.get(h, 0.0) / n_seeds for h in H_FEN])


# ------------------------------------------------------------------ solveur


def _lsq(
    coef: np.ndarray,
    const: np.ndarray,
    y: np.ndarray,
    w: np.ndarray,
    contraint: np.ndarray,
    lb: np.ndarray,
    ub: np.ndarray,
    reg: np.ndarray,
) -> dict:
    """min Σ_c (w_c (const + coef v − y) − σ_c)² + Σ_j reg_j ((v_j − 1) / C_SIGMA)², σ_c ≥ 0
    sur les cellules contraintes seulement (résidu unilatéral min(0, e), § 5.3)."""
    nc, nv = coef.shape
    ic = np.flatnonzero(contraint)
    ns = ic.size
    nr = int(reg.sum())
    a = np.zeros((nc + nr, nv + ns))
    b = np.zeros(nc + nr)
    a[:nc, :nv] = w[:, None] * coef
    b[:nc] = w * (y - const)
    a[ic, nv + np.arange(ns)] = -1.0
    for r, j in enumerate(np.flatnonzero(reg)):
        a[nc + r, j] = 1.0 / C_SIGMA
        b[nc + r] = 1.0 / C_SIGMA
    lo = np.concatenate([lb, np.zeros(ns)])
    hi = np.concatenate([ub, np.full(ns, np.inf)])
    if nv + ns == 0:
        return {"v": np.zeros(0), "active": np.zeros(0, dtype=int)}
    r = lsq_linear(a, b, bounds=(lo, hi), method="bvls", tol=LSQ_TOL)
    if not r.success:
        raise ValueError(f"lsq_linear : échec ({r.message})")
    return {"v": r.x[:nv], "active": np.asarray(r.active_mask[:nv], dtype=int)}


def residus(yhat: np.ndarray, y: np.ndarray, contraint: np.ndarray) -> np.ndarray:
    """e = (ŷ − y) / (C_GEH0 √max(y, C_Y_MIN)) ; min(0, e) sur les cellules contraintes."""
    e = (yhat - y) / (C_GEH0 * np.sqrt(np.maximum(y, C_Y_MIN)))
    return np.where(contraint, np.minimum(e, 0.0), e)


# ------------------------------------------------------------------ bloc C


def flux_entree(mu_rho, delta_e, R, O, F):
    """Ajout du 2 janv. 2027 pt 1 : flux d'une entrée a priori listée, x = μ ρ_h δ_e R + F_h O
    (la réserve prend le facteur de l'entrée, les départs à l'origine prennent F_h)."""
    return mu_rho * delta_e * R + F * O


def reserve_observee(C, F, O):
    """Ajout du 2 janv. 2027 pt 1 : réserve d'une entrée observée, C − F_h O (jamais C R / P)."""
    return C - F * O


def _ratio(num: np.ndarray, R: np.ndarray) -> np.ndarray:
    """num / R là où R > 0, 0 ailleurs (réserve nulle : aucune incidence de réserve)."""
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(R > 0, num / R, 0.0)


def _part(num: float, den: float) -> float | None:
    return float(num / den) if den > 0 else None


def bornes_b(
    apr: list[int],
    R: dict[int, np.ndarray],
    O: dict[int, np.ndarray],
    Q: dict[int, float],
    mu: float,
    rho: np.ndarray,
    F: np.ndarray,
) -> tuple[dict[int, float], dict[int, bool]]:
    """b_e = min(1,30 ; min_{h ∈ 6..19, R > 0} (Q_e − F_h O) / (μ̂ ρ_h R)), jamais sous 0 ; b_e = 0
    dès que F_h O ≥ Q_e à une heure de 6 à 19 h (« origine seule au-dessus de Q_e »). Avec F = F^max :
    la règle de l'ajout pt 1 ; avec F = F̂ : la publication des statuts qui dépendent du pire cas."""
    nh = len(H_FEN)
    b, zero = {}, {}
    for e in apr:
        zero[e] = any(F[i] * O[e][i] >= Q[e] for i in range(nh))
        q = [(Q[e] - F[i] * O[e][i]) / (mu * rho[i] * R[e][i]) for i in range(nh) if R[e][i] > 0]
        v = min(C_DELTA[1], min(q)) if q else C_DELTA[1]
        b[e] = 0.0 if zero[e] else max(0.0, v)
    return b, zero


def estimer(
    y: np.ndarray,
    contraint: np.ndarray,
    N: np.ndarray,
    obs: list[int],
    apr: list[int],
    R: dict[int, np.ndarray],
    O: dict[int, np.ndarray],
    M: dict[int, np.ndarray],
    Q: dict[int, float],
    e5: bool = True,
    masque: np.ndarray | None = None,
) -> dict:
    """C1 puis C2 (§ 5.2, 5.3 et ajout du 2 janv. pt 1). N : tenseur (cellule, source, h_entrée)
    dans l'ordre des sources obs + apr + [interne] ; R, O : réserve et départs à l'origine a priori
    par entrée (P = R + O). `masque` : cellules gardées (validation croisée)."""
    y = np.asarray(y, dtype=float)
    contraint = np.asarray(contraint, dtype=bool)
    nh = len(H_FEN)
    if N.shape != (y.size, len(obs) + len(apr) + 1, nh):
        raise ValueError(f"tenseur de forme {N.shape} incohérente")
    if len(set(obs) | set(apr)) != len(obs) + len(apr):
        raise ValueError("une entrée est à la fois observée et a priori")
    keep = np.ones(y.size, dtype=bool) if masque is None else np.asarray(masque, dtype=bool)
    jo = {e: k for k, e in enumerate(obs)}
    ja = {e: len(obs) + k for k, e in enumerate(apr)}
    ji = len(obs) + len(apr)
    P = {e: R[e] + O[e] for e in obs + apr}

    # entrées observées : flux imposé, profil (§ 5.2)
    C = {e: np.minimum(M[e], Q[e]) for e in obs}
    ecretees = [
        {"edge_id": e, "hour": H_FEN[i], "M": float(M[e][i]), "Q_e": Q[e],
         "ecrete_vph": float(M[e][i] - Q[e])}
        for e in obs for i in range(nh) if M[e][i] > Q[e]
    ]  # fmt: skip
    sc = np.sum([C[e] for e in obs], axis=0)
    sp = np.sum([P[e] for e in obs], axis=0)
    if np.any(sp <= 0):
        raise ValueError("profil : Σ_O P nul à une heure de la fenêtre, r_h non défini")
    r_h = sc / sp
    r_bar = float(sc.sum() / sp.sum())
    rho_brut = r_h / r_bar
    rho = np.clip(rho_brut, *C_RHO)
    rho_ecrete = [H_FEN[i] for i in range(nh) if rho[i] != rho_brut[i]]

    # terme f des entrées observées, réserve = C − F O (ajout pt 1) ; interne si E5 coupé.
    # E5 actif : f = f⁰ − μ δ_I V, f⁰ = Σ (C / R) n_s, V = Σ ρ (O / R) n_s ; colonne de δ_I μ (U_I − V).
    # E5 coupé : f = Σ ((C − O) / R) n_s + incidence interne, terme connu.
    f0 = np.zeros(y.size)
    V = np.zeros(y.size)
    for e in obs:
        if e5:
            f0 += N[:, jo[e], :] @ _ratio(C[e], R[e])
            V += N[:, jo[e], :] @ (rho * _ratio(O[e], R[e]))
        else:
            f0 += N[:, jo[e], :] @ _ratio(reserve_observee(C[e], 1.0, O[e]), R[e])
    if not e5:
        f0 += N[:, ji, :].sum(axis=1)
    U = {e: N[:, ja[e], :] @ rho for e in apr}
    u_int = N[:, ji, :] @ rho
    col_int = u_int - V  # colonne de δ_I (divisée par μ)
    w = 1.0 / (C_GEH0 * np.sqrt(np.maximum(y, C_Y_MIN)))

    # entrées non identifiées (§ 5.2 ; ajout pt 1 : dénominateur Σ ρ R)
    vis = {}
    non_id = set()
    for e in apr:
        den = float(rho @ R[e])
        num = float(U[e][keep].sum())
        vis[e] = num / den if den > 0 else None
        if num < C_VIS_MIN * den:
            non_id.add(e)

    # C1 : niveau μ à δ = 1 (δ_I = 1)
    b1 = sum(U[e] for e in apr) + (col_int if e5 else 0.0)
    s1 = _lsq(
        b1[keep, None], f0[keep], y[keep], w[keep], contraint[keep],
        np.array([-np.inf]), np.array([np.inf]), np.array([False]),
    )  # fmt: skip
    mu = float(s1["v"][0])
    if not mu > 0:
        raise ValueError(f"μ̂ = {mu} ≤ 0 : bornes b_e non définies")
    # part publiée en C1 (ajout pt 1) : E5 actif x = μ̂ ρ P ; E5 coupé x = μ̂ ρ R + O
    x1 = {e: (mu * rho * P[e] if e5 else mu * rho * R[e] + O[e]) for e in apr}
    dep = [(e, i) for e in apr for i in range(nh) if x1[e][i] > Q[e]]
    tot = sum(x1[e][i] for e in apr for i in range(nh))
    c1 = {
        "mu": mu,
        "alerte_mu": not (MU_ALERTE[0] <= mu <= MU_ALERTE[1]),
        "part_cellules_plafond_mord": len(dep) / (len(apr) * nh) if apr else 0.0,
        "part_flux_plafond_mord": (sum(x1[e][i] for e, i in dep) / tot if tot > 0 else 0.0),
    }

    # C2 : bornes au pire cas δ_I = 1,30 (ajout pt 1), entrées limitées, répartition
    f_max = C_DELTA[1] * mu * rho if e5 else np.ones(nh)
    b_e, zero = bornes_b(apr, R, O, Q, mu, rho, f_max)
    limitee = {e for e in apr if b_e[e] < C_DELTA[0]}
    fixe = {e: b_e[e] for e in limitee} | {
        e: min(1.0, b_e[e]) for e in non_id - limitee
    }  # DEC-log : non identifiée = 1, sans dépasser la capacité
    libres = [e for e in apr if e not in fixe and b_e[e] > C_DELTA[0]]
    fixe |= {e: C_DELTA[0] for e in apr if e not in fixe and e not in libres}  # b_e = 0,70
    cols = [U[e] for e in libres]
    lb = [C_DELTA[0]] * len(libres)
    ub_ = [b_e[e] for e in libres]
    if e5:
        cols.append(col_int)
        lb.append(C_DELTA[0])
        ub_.append(C_DELTA[1])
    const = f0 + mu * sum((fixe[e] * U[e] for e in fixe), np.zeros(y.size))
    coef = mu * np.column_stack(cols) if cols else np.zeros((y.size, 0))
    s2 = _lsq(
        coef[keep], const[keep], y[keep], w[keep], contraint[keep],
        np.array(lb), np.array(ub_), np.ones(len(cols), dtype=bool),
    )  # fmt: skip
    delta = dict(fixe)
    borne = {e: False for e in apr}
    for k, e in enumerate(libres):
        delta[e] = float(s2["v"][k])
        borne[e] = bool(s2["active"][k] != 0)
    for e in fixe:
        borne[e] = e not in non_id and e not in limitee  # b_e = 0,70 exactement
    d_int = float(s2["v"][-1]) if e5 else 1.0
    d_int_borne = bool(s2["active"][-1] != 0) if e5 else False

    yhat = const + (coef @ s2["v"] if cols else 0.0)
    facteur = mu * rho * d_int if e5 else np.ones(nh)  # F̂_h, la valeur écrite dans `origines_v3`
    f = f0 - mu * d_int * V if e5 else f0
    x = {e: flux_entree(mu * rho, delta[e], R[e], O[e], facteur) for e in apr}
    reserve = {e: mu * rho * delta[e] * R[e] for e in apr} | {
        e: reserve_observee(C[e], facteur, O[e]) for e in obs
    }
    origine_x = {e: facteur * O[e] for e in obs + apr}
    # prévision par part (ajout pt 3, test 3) : réserve (entrées) et origine (source interne)
    y_orig = N[:, ji, :] @ facteur
    y_res = sum((N[:, jo[e], :] @ _ratio(reserve[e], R[e]) for e in obs), np.zeros(y.size))
    y_res = y_res + sum((N[:, ja[e], :] @ (mu * rho * delta[e]) for e in apr), np.zeros(y.size))

    # cellules listées (a), (b), (c), publiées avec leur écart, sans correction (ajout pt 1)
    cel_a = [
        {"edge_id": e, "hour": H_FEN[i], "C": float(C[e][i]), "origine_echelle": float(o),
         "ecart_vph": float(o - C[e][i])}
        for e in obs for i, o in enumerate(origine_x[e]) if C[e][i] < o
    ]  # fmt: skip
    cel_b = [
        {"edge_id": e, "hour": H_FEN[i], "C": float(C[e][i]), "origine_echelle": float(o),
         "ecart_vph": float(C[e][i] - o)}
        for e in obs for i, o in enumerate(origine_x[e]) if R[e][i] <= 0 and C[e][i] - o > 0
    ]  # fmt: skip
    cel_c = [
        {"edge_id": e, "hour": H_FEN[i], "Q_e": float(Q[e]), "origine_echelle": float(o),
         "ecart_vph": float(o - Q[e])}
        for e in apr for i, o in enumerate(origine_x[e]) if o > Q[e]
    ]  # fmt: skip
    origine_seule = [
        {"edge_id": e, "Q_e": float(Q[e]),
         "F_max_O": [float(v) for v in f_max * O[e]],
         "F_estime_O": [float(v) for v in origine_x[e]]}
        for e in apr if zero[e]
    ]  # fmt: skip
    # statuts qui dépendent du pire cas (publié, sans effet ; δ̂ inchangé, aucune résolution)
    b_est, zero_est = bornes_b(apr, R, O, Q, mu, rho, facteur)
    dep_pire = []
    for e in apr:
        ind, ind_est = (
            (
                b[e] < C_DELTA[0],
                z[e],
                e not in non_id and b[e] >= C_DELTA[0] and delta[e] >= b[e] - TOL_BORNE,
            )
            for b, z in ((b_e, zero), (b_est, zero_est))
        )
        if ind != ind_est:
            dep_pire.append(
                {"edge_id": e, "b_e": float(b_e[e]), "b_e_a_F_estime": float(b_est[e]),
                 "limitee": [ind[0], ind_est[0]], "b_e_nul": [ind[1], ind_est[1]],
                 "borne_haute_atteinte": [ind[2], ind_est[2]]}
            )  # fmt: skip

    ident = [e for e in apr if e not in non_id and e not in limitee]
    n_borne = sum(1 for e in ident if borne[e])
    return {
        "obs": obs,
        "apr": apr,
        "C": C,
        "ecretees": ecretees,
        "r_h": r_h,
        "r_bar": r_bar,
        "rho_brut": rho_brut,
        "rho": rho,
        "rho_ecrete": rho_ecrete,
        "f": f,
        "f0": f0,
        "V": V,
        "col_delta_I": mu * col_int if e5 else None,
        "non_representes": cel_b,
        "U": U,
        "u_int": u_int,
        "vis": vis,
        "non_id": non_id,
        "c1": c1,
        "b_e": b_e,
        "b_e_a_F_estime": b_est,
        "origine_seule": origine_seule,
        "statut_depend_du_pire_cas": dep_pire,
        "limitee": limitee,
        "delta": delta,
        "borne": borne,
        "delta_I": d_int,
        "delta_I_borne": d_int_borne,
        "e5": e5,
        "x": x,
        "reserve": reserve,
        "origine_x": origine_x,
        "ratio_reserve": {e: mu * rho * delta[e] for e in apr},
        "cellules_a": cel_a,
        "cellules_b": cel_b,
        "cellules_c": cel_c,
        "facteur": facteur,
        "yhat": yhat,
        "yhat_reserve": y_res,
        "yhat_origine": y_orig,
        "residus": residus(yhat, y, contraint),
        "objectif": float(
            np.sum(residus(yhat, y, contraint)[keep] ** 2)
            + sum(((delta[e] - 1.0) / C_SIGMA) ** 2 for e in libres)
            + (((d_int - 1.0) / C_SIGMA) ** 2 if e5 else 0.0)
        ),
        "structure_incompatible": bool(ident) and n_borne > len(ident) / 2,
        "n_identifiees": len(ident),
        "n_identifiees_a_une_borne": n_borne,
    }


def statut(res: dict, e: int) -> str:
    if e in res["limitee"]:
        return "limitée par la capacité"
    if e in res["non_id"]:
        return "non identifiée"
    return "à une borne" if res["borne"][e] else "identifiée"


def marges_seules(
    y: np.ndarray,
    contraint: np.ndarray,
    N: np.ndarray,
    obs: list[int],
    apr: list[int],
    R: dict[int, np.ndarray],
    O: dict[int, np.ndarray],
    M: dict[int, np.ndarray],
    Q: dict[int, float],
) -> dict:
    """§ 5.7 (sensibilité de calcul, aucun run), avec l'ajout du 2 janv. pt 1 : x = m_e R + O ;
    entrée observée : réserve = C − O ; origines internes à l'a priori ; ni μ ni ρ_h ;
    0,70 ≤ m_e ≤ min(1,30 ; min_{h, R > 0} (Q_e − O) / R), jamais sous 0 ; mêmes résidus, même
    solveur, une passe, sans terme de régularisation (DEC-log)."""
    nh = len(H_FEN)
    jo = {e: k for k, e in enumerate(obs)}
    ja = {e: len(obs) + k for k, e in enumerate(apr)}
    ji = len(obs) + len(apr)
    f = N[:, ji, :].sum(axis=1)
    for e in obs:
        c = np.minimum(M[e], Q[e])
        f = f + N[:, jo[e], :] @ _ratio(reserve_observee(c, 1.0, O[e]), R[e])
    U0 = {e: N[:, ja[e], :].sum(axis=1) for e in apr}
    up = {}
    for e in apr:
        q = [(Q[e] - O[e][i]) / R[e][i] for i in range(nh) if R[e][i] > 0]
        up[e] = max(0.0, min(C_DELTA[1], min(q))) if q else C_DELTA[1]
    non_id = {e for e in apr if U0[e].sum() < C_VIS_MIN * R[e].sum()}
    fixe = {e: up[e] for e in apr if up[e] <= C_DELTA[0]}
    fixe |= {e: min(1.0, up[e]) for e in non_id - set(fixe)}
    libres = [e for e in apr if e not in fixe]
    w = 1.0 / (C_GEH0 * np.sqrt(np.maximum(y, C_Y_MIN)))
    const = f + sum((fixe[e] * U0[e] for e in fixe), np.zeros(y.size))
    coef = np.column_stack([U0[e] for e in libres]) if libres else np.zeros((y.size, 0))
    s = _lsq(
        coef, const, y, w, contraint,
        np.full(len(libres), C_DELTA[0]), np.array([up[e] for e in libres]),
        np.zeros(len(libres), dtype=bool),
    )  # fmt: skip
    m = dict(fixe) | {e: float(s["v"][k]) for k, e in enumerate(libres)}
    yhat = const + (coef @ s["v"] if libres else 0.0)
    e_ = residus(yhat, y, contraint)
    return {
        "m": m,
        "borne_haute": up,
        "a_une_borne": sorted(e for k, e in enumerate(libres) if s["active"][k] != 0),
        "limitees": sorted(e for e in fixe if e not in non_id),
        "non_identifiees": sorted(non_id),
        "somme_residus2": float(np.sum(e_**2)),
        "yhat": yhat,
    }


def part_geh5(yhat: np.ndarray, y: np.ndarray, mask: np.ndarray) -> float | None:
    if not mask.any():
        return None
    return float(np.mean(geh(yhat[mask], y[mask]) < C_GEH0))


def validation_croisee(
    cells: list[tuple[int, int]], y, contraint, N, obs, apr, R, O, M, Q, e5, res
) -> list[dict]:
    """§ 5.4 (information) : par série, C1 et C2 refaits sans ses cellules, puis sa prévision ;
    part de GEH < 5 en pointe, à côté de la valeur dans l'échantillon."""
    y = np.asarray(y, dtype=float)
    iu = np.array([c[0] for c in cells])
    hr = np.array([c[1] for c in cells])
    pointe = np.isin(hr, POINTE)
    out = []
    for s in sorted(set(iu.tolist())):
        sel = iu == s
        cv = estimer(y, contraint, N, obs, apr, R, O, M, Q, e5, masque=~sel)
        out.append(
            {
                "iu_ac": int(s),
                "n_pointe": int((sel & pointe).sum()),
                "p_geh5_pointe_echantillon": part_geh5(res["yhat"], y, sel & pointe),
                "p_geh5_pointe_validation_croisee": part_geh5(cv["yhat"], y, sel & pointe),
                "mu_sans_la_serie": cv["c1"]["mu"],
            }
        )
    return out


# ------------------------------------------------------------------ garde-fou (§ 5.5)


def largeur_par_sens(
    cleabs: str | None, statut_bd: str | None, oneway: bool, bd: dict[str, float | None]
) -> float | None:
    """W_e (m) : plus petite largeur `largeur_de_chaussee` des tronçons appariés (`ok`) ; par
    sens : largeur si sens unique, largeur / 2 sinon ; None = « largeur non évaluable »."""
    if statut_bd != "ok" or not cleabs:
        return None
    ws = [bd.get(c) for c in cleabs.split(";")]
    ws = [float(v) for v in ws if v is not None and float(v) > 0]
    if not ws:
        return None
    w = min(ws)
    return w if oneway else w / 2.0


def garde_fou(
    res: dict,
    P: dict[int, np.ndarray],
    p_int: np.ndarray,
    info: dict[int, dict],
    c_hat: dict[int, float | None],
    s0: float,
    ubar: float,
) -> dict:
    """§ 5.5 : rapports R_e et R_{e,h}, signalement, tests et verdict. AUCUN effet sur le calcul.
    `info[e]` : highway, voies_gen, largeur W_e (ou None) ; `c_hat[e]` : ĉ_{g(e)} (None : capacité
    de classe non identifiée ou hors groupe)."""
    rows = []
    hsig = [i for i, h in enumerate(H_FEN) if h in C_HEURES]
    srcs = [(e, res["x"][e], P[e]) for e in res["apr"]]
    srcs.append((INTERNE, res["facteur"] * p_int, p_int))
    for e, x, p in srcs:
        r_e = float(x.sum() / p.sum()) if p.sum() > 0 else None
        with np.errstate(invalid="ignore", divide="ignore"):
            r_h = np.where(p > 0, x / p, np.nan)
        if e == INTERNE:  # R_{I,h} = μ ρ_h δ_I, défini à toute heure
            r_h = np.asarray(res["facteur"], dtype=float)
        h_hi = [H_FEN[i] for i in hsig if p[i] >= C_Y_MIN and r_h[i] > R_SIGNAL[1]]
        h_lo = [H_FEN[i] for i in hsig if p[i] >= C_Y_MIN and r_h[i] < R_SIGNAL[0]]
        haut = (r_e is not None and r_e > R_SIGNAL[1]) or bool(h_hi)
        bas = (r_e is not None and r_e < R_SIGNAL[0]) or bool(h_lo)
        row = {
            "entree": str(e),
            "R_e": r_e,
            "R_h": [None if np.isnan(v) else float(v) for v in r_h],
            "signal_haut": haut,
            "signal_bas": bas,
            "heures_hautes": h_hi,
            "heures_basses": h_lo,
            "x_max": float(x.max()),
            "flux_estime": float(x.sum()),
        }
        rr = res.get("ratio_reserve", {}).get(e)  # publié à côté, sans signalement (ajout pt 1)
        row["R_h_reserve_seule"] = None if rr is None else [float(v) for v in rr]
        if e == INTERNE:
            row |= {"controle": "non évaluable (source interne, sans rue)"}
            row |= {"verdict_haut": "non évaluable" if haut else None}
            row |= {"verdict_bas": "non évaluable" if bas else None}
            row["mention_largeur"] = MENTION_LARGEUR if (haut or bas) else None
            rows.append(row)
            continue
        d = info[e]
        v = d["voies_gen"]
        w = d["largeur_par_sens_m"]
        n_larg = max(1, math.floor(w / L_VOIE_MIN)) if w is not None else None
        cap_larg = s0 * n_larg / ubar if n_larg is not None else None
        cg = c_hat.get(e)
        t_larg = None if cap_larg is None else bool(x.max() <= cap_larg)
        t_cls = None if cg is None else bool(x.max() / v <= cg)
        parts = [
            None if cg is None else bool(p.max() / v > cg),
            None if cap_larg is None else bool(p.max() > cap_larg),
        ]
        ev = [q for q in parts if q is not None]
        t_apr = None if not ev else any(ev)
        vh = vb = None
        if haut:
            if t_larg is False or t_cls is False:
                vh = "invraisemblable"
            elif t_larg is True and t_cls is True:
                vh = "vraisemblable"
            else:
                vh = "non évaluable"
        if bas:
            vb = (
                "non évaluable"
                if t_apr is None
                else ("baisse expliquée par la rue" if t_apr else "baisse non expliquée")
            )
        row |= {
            "highway": d["highway"],
            "voies_gen": v,
            "largeur_par_sens_m": w,
            "n_larg": n_larg,
            "c_hat_g": cg,
            "T_largeur": t_larg,
            "T_classe": t_cls,
            "T_apriori": t_apr,
            "verdict_haut": vh,
            "verdict_bas": vb,
            "mention_largeur": MENTION_LARGEUR if (vh or vb) else None,  # ajout pt 2
        }
        rows.append(row)
    sig = [r for r in rows if r["signal_haut"] or r["signal_bas"]]
    entrant = sum(float(res["C"][e].sum()) for e in res["obs"]) + sum(
        float(res["x"][e].sum()) for e in res["apr"]
    )
    flux_sig = sum(r["flux_estime"] for r in sig if r["entree"] != INTERNE)
    reserves = [
        r["entree"]
        for r in sig
        if r["verdict_haut"] == "invraisemblable" or r["verdict_bas"] == "baisse non expliquée"
    ]
    return {
        "lignes": rows,
        "n_signalees": len(sig),
        "part_flux_entrant_signale": flux_sig / entrant if entrant > 0 else None,
        "proposees_en_reserve": reserves,
        "effet_sur_le_calcul": "aucun (§ 5.5)",
        "mention_largeur": MENTION_LARGEUR,
    }


# ------------------------------------------------------------------ fichiers du moteur


def fichiers(res: dict, M: dict[int, np.ndarray]) -> tuple[pl.DataFrame, pl.DataFrame]:
    """`bordure_magenta_v4` (observe : M ; estime_C : x = μ̂ ρ_h δ̂_e R + F̂_h O, total de l'entrée,
    ajout du 2 janv. pt 1) et `origines_v3` (facteur = F̂_h, la valeur qui entre dans x), 6 à 19 h."""
    rows = [(e, h, float(M[e][i]), "observe") for e in res["obs"] for i, h in enumerate(H_FEN)] + [
        (e, h, float(res["x"][e][i]), "estime_C") for e in res["apr"] for i, h in enumerate(H_FEN)
    ]
    bord = pl.DataFrame(
        rows,
        schema={
            "edge_id": pl.Int64,
            "hour": pl.Int64,
            "q_obs_vph": pl.Float64,
            "source": pl.String,
        },
        orient="row",
    ).sort("edge_id", "hour")
    orig = pl.DataFrame(
        {"hour": list(H_FEN), "facteur": [float(v) for v in res["facteur"]]},
        schema={"hour": pl.Int64, "facteur": pl.Float64},
    )
    return bord, orig


def injecte(bord: pl.DataFrame, Q: dict[int, float], origine: dict[tuple[int, int], int]) -> dict:
    """Règle d'injection du moteur à une entrée listée (`border.rs`) : C = min(q_obs, Q),
    N = max(0, arrondi(C) − départs à l'origine mis à l'échelle) ; total = N + origine."""
    out = {}
    for e, h, q, _ in bord.iter_rows():
        c = min(q, Q[e])
        o = origine.get((e, h), 0)
        n = max(0, math.floor(c + 0.5) - o)  # f64::round : demi loin de zéro (c ≥ 0)
        out[(e, h)] = {"C": c, "N": n, "total": n + o}
    return out


# ------------------------------------------------------------------ chaîne complète


def run(
    counts: pl.LazyFrame,
    days: list,
    lots: dict[int, str],
    se: pl.DataFrame,
    score: set[int],
    inc: pl.DataFrame,
    pap: pl.DataFrame,
    bord_obs: pl.DataFrame,
    simule: pl.DataFrame,
    aretes: pl.DataFrame,
    classes: dict,
    net: pl.DataFrame,
    bd: dict[str, float | None],
    s0: float,
    e5: bool = True,
    avec_vc: bool = True,
) -> dict:
    """Bloc C complet à partir des entrées admises. `pap` : P a priori (`apriori`) ; `bord_obs` :
    flux observés des entrées observées (edge_id, hour, q_obs_vph) ; `aretes`, `classes` : sorties
    de P2 ; `net` : edge_id, highway, oneway, bdtopo_cleabs, bdtopo_statut."""
    ubar = float(classes["ubar"])
    if not (math.isfinite(ubar) and ubar > 0):
        raise ValueError(f"ū invalide : {ubar}")
    ser = series_n27(se, lots, score)
    stations = set(ser["iu_ac"].to_list())
    if {lots.get(i) for i in stations} - {"calage"}:
        raise ValueError("série non de calage parmi les cibles : refus")
    cib = cibles(counts, stations, days)
    # P4-R4 (filtre hors du § 5.1, gardé tel quel, DEC-log) : séries sans mesure en pointe retirées
    mesurees = set(cib.filter(pl.col("hour").is_in(list(POINTE)))["iu_ac"].to_list())
    cib = cib.filter(pl.col("iu_ac").is_in(sorted(mesurees)))
    ser = ser.filter(pl.col("iu_ac").is_in(sorted(mesurees)))
    cells = list(zip(cib["iu_ac"].to_list(), cib["hour"].to_list(), strict=True))
    y = cib["y"].to_numpy().astype(float)
    contraint = cib["contraint"].to_numpy().astype(bool)

    ent = simule.filter(pl.col("role").is_in(list(ROLES_ENTREE)))
    entrees = sorted(int(e) for e in ent["edge_id"].to_list())
    obs = sorted({int(e) for e in bord_obs["edge_id"].to_list()})
    if set(obs) - set(entrees):
        raise ValueError(f"entrée observée hors des entrées du secteur : {set(obs) - set(entrees)}")
    apr = [e for e in entrees if e not in obs]
    phi = dict(
        zip(aretes["edge_id"].cast(pl.Int64).to_list(), aretes["phi"].to_list(), strict=True)
    )
    vg = dict(
        zip(aretes["edge_id"].cast(pl.Int64).to_list(), aretes["voies_gen"].to_list(), strict=True)
    )
    Q = {e: s0 * vg[e] * phi[e] / ubar for e in entrees}

    def serie_h(t: pl.DataFrame, col: str, e: int) -> np.ndarray:
        d = dict(t.filter(pl.col("edge_id") == e).select("hour", col).iter_rows())
        return np.array([float(d.get(h, 0.0)) for h in H_FEN])

    R = {e: serie_h(pap, "reserve", e) for e in entrees}
    O = {e: serie_h(pap, "origine", e) for e in entrees}
    P = {e: R[e] + O[e] for e in entrees}
    M = {}
    for e in obs:
        hs = set(bord_obs.filter(pl.col("edge_id") == e)["hour"].to_list())
        if not set(H_FEN) <= hs:
            raise ValueError(f"entrée observée {e} : heures manquantes {sorted(set(H_FEN) - hs)}")
        M[e] = serie_h(bord_obs, "q_obs_vph", e)
    sources = [str(e) for e in obs + apr] + [INTERNE]
    N, tinfo = tenseur(inc, ser, cells, sources)
    res = estimer(y, contraint, N, obs, apr, R, O, M, Q, e5)

    # garde-fou : données du contrôle
    km_f = classes["km"]["fusion"]
    hw = dict(zip(net["edge_id"].cast(pl.Int64).to_list(), net["highway"].to_list(), strict=True))
    nrow = {int(r["edge_id"]): r for r in net.iter_rows(named=True)}
    info, c_hat = {}, {}
    for e in apr:
        g = ov.groupe(hw.get(e))
        cg = None
        if g is not None:
            gr = classes["groupes"][km_f[g]]
            if gr.get("capacite_de_classe") == "identifiee" and gr.get("c_hat") is not None:
                cg = float(gr["c_hat"])
        c_hat[e] = cg
        r = nrow[e]
        info[e] = {
            "highway": hw.get(e),
            "voies_gen": int(vg[e]),
            "largeur_par_sens_m": largeur_par_sens(
                r.get("bdtopo_cleabs"), r.get("bdtopo_statut"), bool(r.get("oneway")), bd
            ),
        }
    p_int = p_interne_proxy(inc)
    gf = garde_fou(res, P, p_int, info, c_hat, s0, ubar)
    ms = marges_seules(y, contraint, N, obs, apr, R, O, M, Q)
    vc = (
        validation_croisee(cells, y, contraint, N, obs, apr, R, O, M, Q, e5, res) if avec_vc else []
    )
    bord, orig = fichiers(res, M)

    hr = np.array([c[1] for c in cells])
    pointe = np.isin(hr, POINTE)
    xs = np.concatenate([res["x"][e] for e in apr]) if apr else np.zeros(0)
    ps = np.concatenate([P[e] for e in apr]) if apr else np.zeros(0)
    if ps.size > 1 and np.ptp(ps) > 0:
        pente, ordo = np.polyfit(ps, xs, 1)
        r2 = float(np.corrcoef(ps, xs)[0, 1] ** 2)
    else:
        pente = ordo = r2 = None
    zero_ids = {d["edge_id"] for d in res["origine_seule"]}
    tab = pl.DataFrame(
        [
            {
                "edge_id": e,
                "P": float(P[e].sum()),
                "x": float(res["x"][e].sum()),
                "delta": float(res["delta"][e]),
                "b_e": float(res["b_e"][e]),
                "Q_e": float(Q[e]),
                "statut": statut(res, e),
                "non_identifiee": e in res["non_id"],
                "limitee": e in res["limitee"],
                "part_vue": res["vis"][e],
                "R": float(R[e].sum()),
                "O": float(O[e].sum()),
                "O_sur_P": _part(O[e].sum(), P[e].sum()),
                "reserve_estimee": float(res["reserve"][e].sum()),
                "origine_seule_au_dessus_de_Q": e in zero_ids,
            }
            for e in apr
        ],
        schema={
            "edge_id": pl.Int64, "P": pl.Float64, "x": pl.Float64, "delta": pl.Float64,
            "b_e": pl.Float64, "Q_e": pl.Float64, "statut": pl.String,
            "non_identifiee": pl.Boolean, "limitee": pl.Boolean, "part_vue": pl.Float64,
            "R": pl.Float64, "O": pl.Float64, "O_sur_P": pl.Float64,
            "reserve_estimee": pl.Float64, "origine_seule_au_dessus_de_Q": pl.Boolean,
        },
        orient="row",
    )  # fmt: skip
    obs_parts = [
        {"edge_id": e, "R": float(R[e].sum()), "O": float(O[e].sum()),
         "O_sur_P": _part(O[e].sum(), P[e].sum()), "C": float(res["C"][e].sum()),
         "reserve_estimee": float(res["reserve"][e].sum())}
        for e in obs
    ]  # fmt: skip
    cel = {
        k: {"n": len(res[f"cellules_{k}"]),
            "flux_ecart_vph": float(sum(c["ecart_vph"] for c in res[f"cellules_{k}"])),
            "liste": res[f"cellules_{k}"]}
        for k in ("a", "b", "c")
    }  # fmt: skip
    stats = {
        "e5": "actif" if e5 else "coupé : source interne à l'a priori (facteur 1, § 5.2)",
        "n_series": len(stations & mesurees),
        "n_cellules": len(cells),
        "n_cellules_contraintes": int(contraint.sum()),
        "entrees_observees": obs,
        "entrees_a_priori": apr,
        "incidence": tinfo,
        "ubar": ubar,
        "s0": s0,
        "mu": res["c1"]["mu"],
        "c1": res["c1"],
        "r_bar": res["r_bar"],
        "rho_h": dict(zip(H_FEN, map(float, res["rho"]), strict=True)),
        "rho_h_brut": dict(zip(H_FEN, map(float, res["rho_brut"]), strict=True)),
        "rho_ecrete_aux_heures": res["rho_ecrete"],
        "delta_I": res["delta_I"] if e5 else None,
        "delta_I_a_une_borne": res["delta_I_borne"],
        "cellules_observees_ecretees": res["ecretees"],
        "cellules_observees_non_representees": res["non_representes"],
        "non_identifiees": sorted(res["non_id"]),
        "limitees_par_la_capacite": sorted(res["limitee"]),
        "n_identifiees": res["n_identifiees"],
        "n_identifiees_a_une_borne": res["n_identifiees_a_une_borne"],
        "structure": "structure a priori incompatible avec les comptages à ±30 %"
        if res["structure_incompatible"]
        else "moins de la moitié des entrées identifiées à une borne",
        "regression_x_sur_P": {"pente": pente, "ordonnee": ordo, "R2": r2},
        "total_entrees_avant": float(sum(P[e].sum() for e in entrees)),
        "total_entrees_apres": float(
            sum(res["C"][e].sum() for e in obs) + sum(res["x"][e].sum() for e in apr)
        ),
        "interne_poids_avant": float(p_int.sum()),
        "interne_poids_apres": float((res["facteur"] * p_int).sum()),
        "objectif": res["objectif"],
        "p_geh5_pointe_echantillon": part_geh5(res["yhat"], y, pointe),
        "garde_fou": gf,
        "validation_croisee": vc,
        "marges_seules": {k: v for k, v in ms.items() if k != "yhat"}
        | {"p_geh5_pointe_echantillon": part_geh5(ms["yhat"], y, pointe)},
        "splits_sha256": splits_guard.splits_hash(),
        # ajout du 2 janv. 2027 pt 1 (en information, en tête de S12 ; aucun seuil)
        "definition_du_flux": "x = μ ρ_h δ_e R + F_h O ; entrée observée : réserve = C − F_h O",
        "part_origine_6_19h": {
            "par_entree": {str(e): _part(O[e].sum(), P[e].sum()) for e in entrees},
            "total": _part(sum(O[e].sum() for e in entrees), sum(P[e].sum() for e in entrees)),
        },
        "cellules_a_b_c": cel,
        "origine_seule_au_dessus_de_Q": res["origine_seule"],
        "b_e_a_F_estime": {str(e): float(v) for e, v in res["b_e_a_F_estime"].items()},
        "statut_depend_du_pire_cas": res["statut_depend_du_pire_cas"],
        "entrees_observees_parts": obs_parts,
        "n_series_retirees_sans_pointe": len(stations - mesurees),  # P4-R4
    }
    return {"bordure": bord, "origines": orig, "entrees": tab, "stats": stats, "res": res, "Q": Q}


def main(argv=None) -> int:  # pragma: no cover - étape sur données, lancée par PM
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apriori-dir", type=Path, required=True)
    ap.add_argument("--e5-coupe", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    outs = (OUT_BORD, OUT_ORIG, OUT_ENTREES, OUT_STATS)
    if not a.force and any(p.exists() for p in outs):
        print("sortie existante : --force pour réécrire", file=sys.stderr)
        return 2
    bilans = []
    for s, sha in S6_BORDURE_SHA256.items():  # § 5.1 : contrôle des empreintes a priori de S6
        p = a.apriori_dir / f"bordure_s{s}.csv"
        if ov._sha256(p) != sha:
            raise SystemExit(f"{p} : empreinte différente de S6_protocole_go_v2_v2 § 2, arrêt")
        bilans.append(pl.read_csv(p))
    inc_p = a.apriori_dir / "incidence.parquet"
    inc = verifier_graines(pl.read_parquet(inc_p))  # P4-R2 : les 10 graines de S6
    splits_guard.check_artifact(json.loads(BORDURE_OBS_STATS.read_text(encoding="utf-8")))
    classes = json.loads(CLASSES.read_text(encoding="utf-8"))
    days, lots = ov.charger_admission(ov.PAIRES_K3)
    params = json.loads(ov.PARAMS.read_text(encoding="utf-8"))
    feats = json.loads(BDTOPO.read_text(encoding="utf-8"))["features"]
    bd = {f["properties"]["cleabs"]: f["properties"].get("largeur_de_chaussee") for f in feats}
    out = run(
        pl.scan_parquet(ov.COUNTS),
        days,
        lots,
        pl.read_parquet(ov.SENSORS),
        set(pl.read_parquet(ov.SCORE)["edge_id"].cast(pl.Int64).to_list()),
        inc,
        apriori(bilans),
        pl.read_parquet(BORDURE_OBS),
        pl.read_parquet(ov.SIMULE),
        pl.read_parquet(ARETES),
        classes,
        pl.read_parquet(
            ov.NETWORK, columns=["edge_id", "highway", "oneway", "bdtopo_cleabs", "bdtopo_statut"]
        ),
        bd,
        float(params["supply"]["saturation_flow_vphgpl"]),
        e5=not a.e5_coupe,
    )
    if len(out["stats"]["entrees_observees"]) + len(out["stats"]["entrees_a_priori"]) != 38:
        raise SystemExit("nombre d'entrées différent de 38 (§ 5.1), arrêt")
    out["bordure"].write_parquet(OUT_BORD)
    out["origines"].write_parquet(OUT_ORIG)
    out["entrees"].write_parquet(OUT_ENTREES)
    st = out["stats"] | {
        "entrees_sha256": {
            str(p.relative_to(ROOT)): ov._sha256(p)
            for p in (ov.COUNTS, ov.SENSORS, ov.SCORE, ov.SIMULE, ov.NETWORK, ov.PAIRES_K3,
                      ov.PARAMS, BORDURE_OBS, ARETES, CLASSES, BDTOPO)
        } | {str(inc_p): ov._sha256(inc_p)},
        "sorties_sha256": {str(p.relative_to(ROOT)): ov._sha256(p) for p in outs[:3]},
    }  # fmt: skip
    OUT_STATS.write_text(json.dumps(st, ensure_ascii=False, indent=1, default=str) + "\n", "utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
