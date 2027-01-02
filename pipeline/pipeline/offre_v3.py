"""Protocole v3, P2 (S10_protocole_go_v3_v3 § 3.1 à 3.4, § 8, § 9.4) : offre calée, blocs A1 à A4.

Usage (depuis pipeline/ ; étape sur données lancée par PM seulement, § 10.1 pt 4) :
    uv run python -m pipeline.offre_v3 --audit <signals_audit.csv> --ubar <ū> \
        --ubar-source <offre_v3_ubar.json> [--voies-gen <voies_generales_v2.parquet>] \
        [--d-coupe] [--avec-bordure] [--force]

`--ubar-source` est obligatoire (réserve de V3_pipeline_validation_v1) : fichier écrit par
`pipeline.ubar_v3` ; ū passé doit lui être égal à 1e-12 près, sinon arrêt ; son contenu (N_c,
empreinte de l'incidence, commit de la proposition des uvp) est recopié dans
`offre_v3_classes.json` (clé `ubar_calcul`).

Méthode figée (protocole signé, ADR-013) ; ce module l'implémente sans la changer. Les choix
littéraux faits là où le texte est muet sont au DEC-log (1er janv. 2027, « P2 offre_v3 »).

- A1 (§ 3.1), par série : nuage (q, k) des heures des jours de calage, k en points de % ; classes
  de `BIN_K` points, enveloppe = quantile `Q_ENV` de q par classe d'au moins `MIN_BIN` heures ;
  c_s = maximum de l'enveloppe (véh/h, section entière) ; k_crit = centre de la classe du maximum ;
  estimable si ≥ `MIN_H` heures et ≥ `MIN_BINS` classes ; NF_nuit = part des heures `NUIT_H` à
  k ≥ `K_NUIT`, suspecte si ≥ `NF_NUIT_MAX` ; saturante si branche descendante, ≥ `N_CONG_MIN`
  heures à k ≥ k_crit + `DESC_PTS` sur ≥ `J_CONG_MIN` jours et non suspecte ; censurée sinon ;
  IC bootstrap par jours ; ρ_s.
- A2 (§ 3.2) : arêtes de contrôle E*(s) (feu dans la chaîne, sinon descente d'au plus
  `DESCENTE_MAX` arêtes sans bifurcation ni convergence, sinon repli) ; φ_e = ū c_s / (s₀ voies γ),
  max(φ_g, ·) si censurée ou suspecte ; plafond `PHI_MAX`.
- A3 (§ 3.3) : Kaplan-Meier entre séries de x = c_s / voies par groupe de classe, fusions
  algorithmiques, φ_g = ū ĉ_g / (s₀ γ̄_g), alerte sous `PHI_ALERTE`.
- A4 (§ 3.4) : τ_s, τ_g, v_b,g ; fichier `--virtual-loops` (boucle au milieu de la chaîne,
  sensibilités 20, 40, 80 m).
Sorties : `offre_v3_series.parquet`, `offre_v3_classes.json`, `offre_v3_aretes.parquet`,
`surcharges_v3.parquet` (`--sim-overrides` : edge_id, lanes, capacity_factor) et
`boucles_v3.parquet` (`--virtual-loops` : serie, rang, edge_id, voies, d_m). Avec `--d-coupe`
(E4 non vert, § 3.2 pt 8) : capacity_factor = φ / ū, sans nouveau plafonnement.

Observations lues uniquement via `splits_guard` (`feux_reference.stations_admises`) : stations de
calage hors jumelles des tenues (population par défaut), bordure seulement pour la sensibilité
« avec bordure » ; jours de calage seuls ; lignes `usable`.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl

from pipeline import splits_guard, ubar_v3
from pipeline.feux_reference import stations_admises

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
NETWORK = PROC / "network_paris_v12c_v3.parquet"
SIMULE = PROC / "secteur_magenta_simule_v1.parquet"
SCORE = PROC / "secteur_magenta_score_v1.parquet"
SENSORS = PROC / "sensor_edges_v4.parquet"
COUNTS = PROC / "counts.parquet"
PAIRES_K3 = PROC / "doublons_k3_paires_v4.parquet"
VOIES_GEN = PROC / "voies_generales_v1.parquet"
PARAMS = PROC / "params.json"

# ------------------------------------------------------------------ constantes (§ 8, figées)
BIN_K = 2.0  # points de % (repris, offre_calage.py)
Q_ENV = 0.95
MIN_BIN = 5
MIN_H = 200
MIN_BINS = 4
DESC_PTS = 5.0
N_CONG_MIN = 30
J_CONG_MIN = 10
NUIT_H = (1, 2, 3, 4)  # « heures 1 à 4 h » (DEC-log : bornes incluses)
K_NUIT = 15.0  # points de %
NF_NUIT_MAX = 0.05
BOOT_JOURS = 500
BOOT_SERIES = 2000
SEED = 20270102
V_MAX_POP = 30.0  # km/h
KM_N_MIN = 30
KM_EV_MIN = 10
PHI_MAX = 1.0
PHI_ALERTE = 800.0 / 1800.0  # 0,44 (Cerema A p.4, B p.35 ; ADR-013 p.1)
DESCENTE_MAX = 3
K_LIBRE = 10.0  # points de %
Q_LIBRE_MIN = 50.0  # véh/h/voie
TAU_N_MIN = 10
VB_ALERTE = (5.0, 30.0)  # km/h
KCRIT_ALERTE = (10.0, 25.0)  # points de %, § 12.1
D_SENS = (20.0, 40.0, 80.0)  # m, sensibilités de position (§ 3.4)

GROUPES = ("G1", "G2", "G3")
CLASSE_GROUPE = {
    "primary": "G1",
    "secondary": "G2",
    "tertiary": "G3",
    "residential": "G3",
    "living_street": "G3",
    "unclassified": "G3",
}
# cas de la descente publiés (§ 3.2 pt 2) ; « repli_sans_successeur » : DEC-log
CAS = (
    "feu_dans_chaine",
    "feu_par_descente",
    "repli_bifurcation",
    "repli_convergence",
    "repli_longueur",
    "repli_sans_successeur",
)


def _sha256(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def empreinte(obj) -> str:
    """Empreinte SHA-256 d'une table ou d'un dict (preuve d'étanchéité, déterminisme)."""
    if isinstance(obj, pl.DataFrame):
        obj = {"colonnes": obj.columns, "lignes": obj.to_dicts()}
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, default=repr, ensure_ascii=False).encode()
    ).hexdigest()


def groupe(highway: str | None) -> str | None:
    """Groupe de classe (§ 3.3) ; les `_link` suivent leur classe mère ; autre classe : None."""
    if highway is None:
        return None
    return CLASSE_GROUPE.get(highway.removesuffix("_link"))


# ------------------------------------------------------------------ lecture (splits_guard)


def charger_admission(paires: Path = PAIRES_K3) -> tuple[list, dict[int, str]]:
    """(jours de calage, {station: « calage » | « bordure »}) par `splits_guard` ; refus sinon."""
    return stations_admises(paires)


def population_stations(lots: dict[int, str], population: tuple[str, ...]) -> set[int]:
    """Stations de la population (défaut : calage seul ; « avec bordure » = sensibilité)."""
    bad = set(population) - {"calage", "bordure"}
    if bad:
        raise ValueError(f"population inconnue : {sorted(bad)}")
    return {i for i, lot in lots.items() if lot in population}


def nuage(counts: pl.LazyFrame, stations: set[int], days: list) -> pl.DataFrame:
    """(iu_ac, jour, heure, q, k_pct) : lignes `usable`, q et k présents, stations et jours admis."""
    return (
        counts.filter(
            pl.col("usable")
            & pl.col("q").is_not_null()
            & pl.col("k").is_not_null()
            & pl.col("iu_ac").cast(pl.Int64).is_in(sorted(stations))
            & pl.col("t_start_local").dt.date().is_in(sorted(days))
        )
        .select(
            pl.col("iu_ac").cast(pl.Int64),
            pl.col("t_start_local").dt.date().alias("jour"),
            pl.col("t_start_local").dt.hour().cast(pl.Int64).alias("heure"),
            pl.col("q").cast(pl.Float64),
            pl.col("k").cast(pl.Float64).alias("k_pct"),
        )
        .sort("iu_ac", "jour", "heure", "q", "k_pct")
        .collect()
    )


# ------------------------------------------------------------------ A1


def enveloppe(q: np.ndarray, k_pct: np.ndarray) -> dict | None:
    """Enveloppe d'un nuage : c_s, k_crit (points), classes ; None si non estimable."""
    if q.size < MIN_H:
        return None
    cl = np.floor(k_pct / BIN_K).astype(np.int64)
    classes, inv, cnt = np.unique(cl, return_inverse=True, return_counts=True)
    keep = cnt >= MIN_BIN
    if int(keep.sum()) < MIN_BINS:
        return None
    qe = np.full(classes.size, np.nan)
    for j in np.flatnonzero(keep):
        qe[j] = np.quantile(q[inv == j], Q_ENV, method="linear")
    env_cl = classes[keep]
    env_q = qe[keep]
    i = int(np.argmax(env_q))
    kc = (float(env_cl[i]) + 0.5) * BIN_K
    return {
        "c_s": float(env_q[i]),
        "k_crit_pct": kc,
        "n_classes": int(keep.sum()),
        # même définition que offre_calage (branche descendante, DESC_PTS repris)
        "branche_desc": bool((env_cl * BIN_K > kc + DESC_PTS).any()),
    }


def a1_serie(
    q: np.ndarray,
    k_pct: np.ndarray,
    jour: np.ndarray,
    heure: np.ndarray,
    rng: np.random.Generator,
    n_boot: int = BOOT_JOURS,
) -> dict:
    """A1 pour une série (§ 3.1) ; champs publiés au pt 5."""
    q = np.asarray(q, float)
    k_pct = np.asarray(k_pct, float)
    nuit = np.isin(heure, NUIT_H)
    nf = float((k_pct[nuit] >= K_NUIT).mean()) if nuit.any() else float("nan")
    suspecte = bool(nf >= NF_NUIT_MAX) if not math.isnan(nf) else False
    out = {
        "n_h": int(q.size),
        "nf_nuit": nf,
        "suspecte": suspecte,
        "estimable": False,
        "c_s": None,
        "k_crit_pct": None,
        "n_classes": None,
        "branche_desc": None,
        "n_cong": None,
        "j_cong": None,
        "rho_s": None,
        "statut": "non_estimable",
        "c_s_ic_bas": None,
        "c_s_ic_haut": None,
        "k_crit_ic_bas": None,
        "k_crit_ic_haut": None,
        "boot_non_estimables": None,
    }
    env = enveloppe(q, k_pct)
    if env is None:
        return out
    cong = k_pct >= env["k_crit_pct"] + DESC_PTS
    n_cong = int(cong.sum())
    j_cong = int(np.unique(jour[cong]).size)
    sat = env["branche_desc"] and n_cong >= N_CONG_MIN and j_cong >= J_CONG_MIN and not suspecte
    out |= env | {
        "estimable": True,
        "n_cong": n_cong,
        "j_cong": j_cong,
        "rho_s": float(np.median(q[cong]) / env["c_s"]) if n_cong and env["c_s"] > 0 else None,
        "statut": "saturante" if sat else "censuree",
    }
    # bootstrap par jours (§ 3.1 pt 4)
    jours_u, jinv = np.unique(jour, return_inverse=True)
    par_jour = [np.flatnonzero(jinv == j) for j in range(jours_u.size)]
    cs, kc, nn = [], [], 0
    for _ in range(n_boot):
        tir = rng.integers(0, jours_u.size, size=jours_u.size)
        idx = np.concatenate([par_jour[t] for t in tir])
        e = enveloppe(q[idx], k_pct[idx])
        if e is None:
            nn += 1
            continue
        cs.append(e["c_s"])
        kc.append(e["k_crit_pct"])
    if cs:
        out |= {
            "c_s_ic_bas": float(np.percentile(cs, 2.5)),
            "c_s_ic_haut": float(np.percentile(cs, 97.5)),
            "k_crit_ic_bas": float(np.percentile(kc, 2.5)),
            "k_crit_ic_haut": float(np.percentile(kc, 97.5)),
        }
    out["boot_non_estimables"] = nn
    return out


def tau_serie(q: np.ndarray, k_pct: np.ndarray, voies: float, suspecte: bool) -> dict:
    """A4, occupation par véhicule en régime fluide (§ 3.4) : τ_s en secondes, ou None."""
    q = np.asarray(q, float)
    k_pct = np.asarray(k_pct, float)
    f = (k_pct <= K_LIBRE) & (q / voies >= Q_LIBRE_MIN)
    n = int(f.sum())
    if suspecte or n < MIN_H:
        return {"n_libre": n, "tau_s": None}
    return {
        "n_libre": n,
        "tau_s": float((k_pct[f] / 100.0).sum() / (q[f] / (3600.0 * voies)).sum()),
    }


def a1(obs: pl.DataFrame, voies: dict[int, float], n_boot: int = BOOT_JOURS) -> pl.DataFrame:
    """A1 et τ_s pour chaque série de `voies` (graine par série : SEED, iu_ac)."""
    rows = []
    parts = {int(k[0]): g for k, g in obs.group_by("iu_ac", maintain_order=True)}
    for iu in sorted(voies):
        g = parts.get(iu)
        if g is None:
            g = obs.clear()
        r = a1_serie(
            g["q"].to_numpy(),
            g["k_pct"].to_numpy(),
            g["jour"].to_numpy(),
            g["heure"].to_numpy(),
            np.random.default_rng([SEED, iu]),
            n_boot,
        )
        r |= tau_serie(g["q"].to_numpy(), g["k_pct"].to_numpy(), voies[iu], r["suspecte"])
        rows.append({"iu_ac": iu} | r)
    schema = {
        "iu_ac": pl.Int64,
        "n_h": pl.Int64,
        "nf_nuit": pl.Float64,
        "suspecte": pl.Boolean,
        "estimable": pl.Boolean,
        "c_s": pl.Float64,
        "k_crit_pct": pl.Float64,
        "n_classes": pl.Int64,
        "branche_desc": pl.Boolean,
        "n_cong": pl.Int64,
        "j_cong": pl.Int64,
        "rho_s": pl.Float64,
        "statut": pl.String,
        "c_s_ic_bas": pl.Float64,
        "c_s_ic_haut": pl.Float64,
        "k_crit_ic_bas": pl.Float64,
        "k_crit_ic_haut": pl.Float64,
        "boot_non_estimables": pl.Int64,
        "n_libre": pl.Int64,
        "tau_s": pl.Float64,
    }
    return pl.DataFrame(rows, schema=schema, orient="row")


# ------------------------------------------------------------------ séries et chaînes


def topologie(edges: pl.DataFrame) -> dict:
    """{edge_id: (u, v)}, successeurs et prédécesseurs par nœud, sur le réseau donné."""
    uv = {int(e): (int(u), int(v)) for e, u, v in edges.select("edge_id", "u", "v").iter_rows()}
    succ: dict[int, list[int]] = {}
    pred: dict[int, list[int]] = {}
    for e, (u, v) in sorted(uv.items()):
        succ.setdefault(u, []).append(e)
        pred.setdefault(v, []).append(e)
    return {"uv": uv, "succ": succ, "pred": pred}


def ordonner_chaine(edges_seq: list[int], topo: dict) -> tuple[list[int], bool]:
    """Chaîne de l'amont vers l'aval, et contiguïté (DEC-log : ordre `seq`, ou son inverse).

    `seq` suit la géométrie de l'arc Ville, pas forcément le sens de circulation : la chaîne est
    l'ordre `seq` s'il est contigu (v(e_i) = u(e_i+1)), sinon l'ordre inverse s'il l'est ; sinon
    elle est déclarée non contiguë et garde l'ordre `seq`."""
    uv = topo["uv"]

    def contigu(ch):
        return all(
            a in uv and b in uv and uv[a][1] == uv[b][0] for a, b in itertools.pairwise(ch)
        ) and all(e in uv for e in ch)

    if contigu(edges_seq):
        return list(edges_seq), True
    rev = list(reversed(edges_seq))
    if contigu(rev):
        return rev, True
    return list(edges_seq), False


def _mode(x: list):
    """Valeur la plus fréquente ; à égalité, la plus petite (déterministe)."""
    n = {v: x.count(v) for v in x}
    return min(v for v, c in n.items() if c == max(n.values()))


def series_table(
    se: pl.DataFrame,
    net: pl.DataFrame,
    voies_gen: dict[int, int],
    lots: dict[int, str],
    population: set[int],
    simule: set[int],
    topo: dict,
) -> pl.DataFrame:
    """Une ligne par série de la population : chaîne (amont → aval), voies, groupe, secteur."""
    arcs = (
        se.filter(
            (pl.col("kind") == "permanent")
            & pl.col("usable")  # `usable` implique `observe` (ADR-002, garde-fou de test_matching)
            & (pl.col("k3_role").is_null() | (pl.col("k3_role") == "representant"))
            & pl.col("edge_id").is_not_null()
            & pl.col("iu_ac").is_in(sorted(population))
        )
        .select(
            pl.col("iu_ac").cast(pl.Int64),
            pl.col("edge_id").cast(pl.Int64),
            pl.col("seq").cast(pl.Int64),
        )
        .unique()
        .sort("iu_ac", "seq", "edge_id")
    )
    attr = {
        int(e): (hw, float(v) if v is not None else None)
        for e, hw, v in net.select("edge_id", "highway", "maxspeed_kmh").iter_rows()
    }
    rows = []
    for (iu,), g in arcs.group_by("iu_ac", maintain_order=True):
        seq = g["edge_id"].to_list()
        chaine, contigue = ordonner_chaine(seq, topo)
        vg = [voies_gen[e] for e in chaine]
        vk = [attr[e][1] for e in chaine]
        hw = [attr[e][0] for e in chaine]

        voies = _mode(vg)
        hwm = _mode([h if h is not None else "" for h in hw]) or None
        vkm = [v for v in vk if v is not None]
        rows.append(
            {
                "iu_ac": int(iu),
                "lot": lots[int(iu)],
                "n_arcs": len(chaine),
                "chaine": chaine,
                "contigue": contigue,
                "voies": voies,
                "homogene": len(set(vg)) == 1 and len(set(vk)) == 1,
                "v_kmh": max(vkm) if vkm else None,
                "highway": hwm,
                "groupe": groupe(hwm),
                "secteur": any(e in simule for e in chaine),
                "longueur_m": None,
            }
        )
    schema = {
        "iu_ac": pl.Int64,
        "lot": pl.String,
        "n_arcs": pl.Int64,
        "chaine": pl.List(pl.Int64),
        "contigue": pl.Boolean,
        "voies": pl.Int64,
        "homogene": pl.Boolean,
        "v_kmh": pl.Float64,
        "highway": pl.String,
        "groupe": pl.String,
        "secteur": pl.Boolean,
        "longueur_m": pl.Float64,
    }
    t = pl.DataFrame(rows, schema=schema, orient="row")
    long = dict(
        zip(net["edge_id"].cast(pl.Int64).to_list(), net["length_m"].to_list(), strict=True)
    )
    return t.with_columns(
        longueur_m=pl.col("chaine").map_elements(
            lambda c: float(sum(long[int(e)] for e in c)), return_dtype=pl.Float64
        )
    ).sort("iu_ac")


# ------------------------------------------------------------------ A2 : descente


def gammas(audit: pl.DataFrame) -> tuple[dict[int, float], set[int]]:
    """γ_e = vert effectif / cycle de l'approche (audit `--signals-audit`) ; nœuds à plan."""
    a = audit.select(
        pl.col("node_id").cast(pl.Int64),
        pl.col("edge_id").cast(pl.Int64),
        pl.col("eff_green_s").cast(pl.Float64),
        pl.col("cycle_s").cast(pl.Float64),
    )
    if a["edge_id"].is_duplicated().any():
        raise ValueError("audit des feux : approche (edge_id) en double")
    g = {int(e): float(gr / c) for _, e, gr, c in a.iter_rows()}
    return g, set(a["node_id"].to_list())


def descente(chaine: list[int], topo: dict, noeuds_feu: set[int]) -> dict:
    """E*(s) et cas (§ 3.2 pt 2) : [(arête, distance en arêtes)], cas, arêtes descendues."""
    uv, succ, pred = topo["uv"], topo["succ"], topo["pred"]
    estar = [(e, 0) for e in chaine if e in uv and uv[e][1] in noeuds_feu]
    last = chaine[-1]
    if last in uv and uv[last][1] in noeuds_feu:
        return {"estar": estar, "cas": "feu_dans_chaine", "descente": []}
    cur, parcours = last, []
    cas = "repli_longueur"
    if cur not in uv:
        cas = "repli_sans_successeur"
    else:
        for k in range(1, DESCENTE_MAX + 1):
            x, n = uv[cur]
            s = [f for f in succ.get(n, []) if uv[f][1] != x]  # demi-tour exclu
            if not s:
                cas = "repli_sans_successeur"
                break
            if len(s) > 1:
                cas = "repli_bifurcation"
                break
            nxt = s[0]
            p = [f for f in pred.get(n, []) if uv[f][0] != uv[nxt][1]]  # demi-tour exclu
            if len(p) > 1:
                cas = "repli_convergence"
                break
            parcours.append(nxt)
            cur = nxt
            if uv[nxt][1] in noeuds_feu:
                return {
                    "estar": estar + [(nxt, k)],
                    "cas": "feu_par_descente",
                    "descente": parcours,
                }
    return {"estar": estar + [(last, 0)], "cas": cas, "descente": parcours, "repli": last}


# ------------------------------------------------------------------ A3 : Kaplan-Meier, fusions


def kaplan_meier(x: np.ndarray, evenement: np.ndarray) -> dict:
    """Produit-limite entre séries (§ 3.3) ; ĉ = plus petit x tel que S(x) ≤ 0,5, ou None.

    À chaque valeur d'événement x_i : n_i = séries avec x ≥ x_i, d_i = événements à x_i (les
    censures à valeur égale restent dans n_i)."""
    x = np.asarray(x, float)
    ev = np.asarray(evenement, bool)
    s, table, c = 1.0, [], None
    for xi in np.unique(x[ev]):
        n_i = int((x >= xi).sum())
        d_i = int((ev & (x == xi)).sum())
        s *= 1.0 - d_i / n_i
        table.append((float(xi), n_i, d_i, s))
        if c is None and s <= 0.5:
            c = float(xi)
    return {"mediane": c, "table": table}


def fusions(effectifs: dict[str, tuple[int, int]], n_min: int, ev_min: int) -> dict[str, str]:
    """Groupes finaux (§ 3.3) : tels quels si chacun a ≥ n_min séries et ≥ ev_min événements ;
    sinon G3 fusionné avec G2 ; sinon les trois. Renvoie {groupe: groupe final}."""

    def ok(part: dict[str, tuple[str, ...]]) -> bool:
        for membres in part.values():
            n = sum(effectifs.get(g, (0, 0))[0] for g in membres)
            e = sum(effectifs.get(g, (0, 0))[1] for g in membres)
            if n < n_min or e < ev_min:
                return False
        return True

    for part in (
        {"G1": ("G1",), "G2": ("G2",), "G3": ("G3",)},
        {"G1": ("G1",), "G2+G3": ("G2", "G3")},
        {"G1+G2+G3": ("G1", "G2", "G3")},
    ):
        if ok(part):
            return {g: nom for nom, m in part.items() for g in m}
    return {g: "G1+G2+G3" for g in GROUPES}


def km_groupes(pop: pl.DataFrame, n_boot: int = BOOT_SERIES) -> dict:
    """ĉ_g par groupe final (Kaplan-Meier, fusions, IC bootstrap sur les séries)."""
    x = (pop["c_s"] / pop["voies"]).to_numpy()
    ev = (pop["statut"] == "saturante").to_numpy()
    grp = pop["groupe"].to_numpy()
    eff = {g: (int((grp == g).sum()), int(ev[grp == g].sum())) for g in GROUPES}
    fmap = fusions(eff, KM_N_MIN, KM_EV_MIN)
    out = {"effectifs": {g: {"n": n, "evenements": e} for g, (n, e) in eff.items()}}
    out["fusion"] = fmap
    res = {}
    for j, final in enumerate(sorted(set(fmap.values()))):
        m = np.isin(grp, [g for g, f in fmap.items() if f == final])
        n, e = int(m.sum()), int(ev[m].sum())
        identifie = n >= KM_N_MIN and e >= KM_EV_MIN
        km = kaplan_meier(x[m], ev[m]) if identifie else {"mediane": None, "table": []}
        rng = np.random.default_rng([SEED, 1000 + j])
        boot, nn = [], 0
        if km["mediane"] is not None:
            xs, es = x[m], ev[m]
            for _ in range(n_boot):
                t = rng.integers(0, n, size=n)
                b = kaplan_meier(xs[t], es[t])["mediane"]
                if b is None:
                    nn += 1
                else:
                    boot.append(b)
        res[final] = {
            "membres": sorted(g for g, f in fmap.items() if f == final),
            "n": n,
            "evenements": e,
            "part_censuree": float(1 - e / n) if n else None,
            "c_hat": km["mediane"],
            "ic95": [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))]
            if boot
            else None,
            "boot_mediane_non_atteinte": nn,
            "mediane_saturantes": float(np.median(x[m & ev])) if (m & ev).any() else None,
            "identifie": km["mediane"] is not None,
            "km_table": km["table"],
        }
    out["groupes"] = res
    return out


def tau_groupes(pop: pl.DataFrame) -> dict:
    """τ_g = médiane des τ_s (≥ TAU_N_MIN séries, sinon mêmes fusions, critère propre)."""
    t = pop.filter(pl.col("tau_s").is_not_null())
    grp = t["groupe"].to_numpy()
    eff = {g: (int((grp == g).sum()), int((grp == g).sum())) for g in GROUPES}
    fmap = fusions(eff, TAU_N_MIN, 0)
    res = {}
    for final in sorted(set(fmap.values())):
        m = np.isin(grp, [g for g, f in fmap.items() if f == final])
        n = int(m.sum())
        tau = float(np.median(t["tau_s"].to_numpy()[m])) if n >= TAU_N_MIN else None
        res[final] = {
            "membres": sorted(g for g, f in fmap.items() if f == final),
            "n": n,
            "tau_g": tau,
        }
    return {"fusion": fmap, "groupes": res}


# ------------------------------------------------------------------ construction


def estimer(
    obs: pl.DataFrame,
    ser: pl.DataFrame,
    topo_sim: dict,
    simule: pl.DataFrame,
    score: set[int],
    hw_edge: dict[int, str],
    voies_gen: dict[int, int],
    audit: pl.DataFrame,
    ubar: float,
    s0: float,
    l_eff: float,
    d_coupe: bool = False,
    n_boot_jours: int = BOOT_JOURS,
    n_boot_series: int = BOOT_SERIES,
) -> dict:
    """A1 à A4 sur des entrées déjà admises ; renvoie les tables et le dict des classes."""
    if not (math.isfinite(ubar) and ubar > 0):
        raise ValueError(f"ū invalide : {ubar}")
    voies = dict(zip(ser["iu_ac"].to_list(), ser["voies"].to_list(), strict=True))
    t = ser.join(a1(obs, {k: float(v) for k, v in voies.items()}, n_boot_jours), on="iu_ac")
    t = t.with_columns(
        pop_classe=pl.col("estimable")
        & pl.col("homogene")
        & (pl.col("v_kmh") <= V_MAX_POP)
        & ~pl.col("suspecte")
        & pl.col("groupe").is_not_null()
    )
    pop = t.filter(pl.col("pop_classe"))
    km = km_groupes(pop, n_boot_series)
    tau = tau_groupes(pop)

    gam, noeuds_feu = gammas(audit)
    uv = topo_sim["uv"]
    sim_ids = sorted(int(e) for e in simule["edge_id"].to_list())

    def gamma_e(e: int) -> float:
        if uv[e][1] in noeuds_feu:
            if e not in gam:
                raise ValueError(f"arête {e} : nœud aval à plan sans approche dans l'audit")
            return gam[e]
        return 1.0

    # A3 : γ̄_g et φ_g par groupe final
    classes = {}
    for final, r in km["groupes"].items():
        gs = [
            gamma_e(e)
            for e in sim_ids
            if groupe(hw_edge.get(e)) in r["membres"] and uv[e][1] in noeuds_feu
        ]
        gbar = float(np.median(gs)) if gs else None
        phi = None
        if r["c_hat"] is not None and gbar:
            phi = min(PHI_MAX, ubar * r["c_hat"] / (s0 * gbar))
        classes[final] = r | {
            "gamma_bar": gbar,
            "phi_g_brut": ubar * r["c_hat"] / (s0 * gbar) if phi is not None else None,
            "phi_g": phi if phi is not None else 1.0,
            "capacite_de_classe": "identifiee"
            if phi is not None
            else "capacité de classe non identifiée",
            "alerte_phi_044": phi is not None and phi < PHI_ALERTE,
            "phi_g_ecrete_044": max(phi, PHI_ALERTE) if phi is not None else 1.0,
        }
        kc = pop.filter(pl.col("groupe").is_in(r["membres"]))["k_crit_pct"]
        classes[final]["k_crit_mediane_pct"] = float(kc.median()) if kc.len() else None
        if classes[final]["k_crit_mediane_pct"] is not None:
            classes[final]["alerte_k_crit"] = not (
                KCRIT_ALERTE[0] <= classes[final]["k_crit_mediane_pct"] <= KCRIT_ALERTE[1]
            )
    phi_g_de = {g: classes[km["fusion"][g]]["phi_g"] for g in GROUPES}

    # τ_g, v_b, occupation critique du modèle à la boucle
    tau_out = {}
    for final, r in tau["groupes"].items():
        vb = l_eff / r["tau_g"] * 3.6 if r["tau_g"] else None
        tau_out[final] = r | {
            "v_b_kmh": vb,
            "alerte_v_b": vb is not None and not (VB_ALERTE[0] <= vb <= VB_ALERTE[1]),
        }
    occ_crit = {}
    for g in GROUPES:
        c = classes[km["fusion"][g]]["c_hat"]
        tg = tau["groupes"][tau["fusion"][g]]["tau_g"]
        occ_crit[g] = c * tg / 3600.0 if c is not None and tg is not None else None

    # A2 : E*(s), φ_e
    cand: dict[int, list[tuple]] = {}
    # population de `run` : calage seul par défaut ; « avec bordure » = sensibilité (§ 3.2 pt 11)
    sect = t.filter(pl.col("secteur") & pl.col("estimable"))
    estar_col, cas_col, desc_col = {}, {}, {}
    for r in sect.iter_rows(named=True):
        d = descente(r["chaine"], topo_sim, noeuds_feu)
        estar_col[r["iu_ac"]] = [e for e, _ in d["estar"]]
        cas_col[r["iu_ac"]] = d["cas"]
        desc_col[r["iu_ac"]] = d["descente"]
        for e, dist in d["estar"]:
            if e not in uv:
                continue
            g_e = gamma_e(e)  # repli : nœud aval sans plan, donc γ = 1
            brut = ubar * r["c_s"] / (s0 * voies_gen[e] * g_e)
            if r["statut"] == "saturante":
                phi_b, src = brut, "serie_saturante"
            else:
                pg = phi_g_de.get(groupe(hw_edge.get(e)), 1.0)
                phi_b = max(pg, brut)
                src = "serie_suspecte" if r["suspecte"] else "serie_censuree"
            note = e in score and e in r["chaine"]
            cand.setdefault(e, []).append(
                (not note, dist, r["c_s"], r["iu_ac"], phi_b, src, g_e, brut)
            )
    rows = []
    for e in sim_ids:
        g = groupe(hw_edge.get(e))
        base = {
            "edge_id": e,
            "highway": hw_edge.get(e),
            "groupe": g,
            "groupe_final": km["fusion"][g] if g else None,
            "voies_gen": int(voies_gen[e]),
            "signal": uv[e][1] in noeuds_feu,
        }
        if e in cand:
            c = min(cand[e])  # tuple : (non notée, distance, c_s, iu_ac, …)
            _, dist, cs, iu, phi_b, src, g_e, _brut = c
            phi = min(PHI_MAX, phi_b)
            rows.append(
                base
                | {
                    "gamma": g_e,
                    "source": src,
                    "serie": iu,
                    "distance": dist,
                    "n_series_candidates": len(cand[e]),
                    "c_s": cs,
                    "phi_brut": phi_b,
                    "phi": phi,
                    "plafonne": phi_b > PHI_MAX,
                    "ecart_plafond_vph": cs - s0 * voies_gen[e] * g_e / ubar
                    if phi_b > PHI_MAX
                    else None,
                }
            )
        else:
            phi_b = phi_g_de[g] if g else 1.0
            rows.append(
                base
                | {
                    "gamma": gamma_e(e),
                    "source": "classe" if g else "hors_groupe",
                    "serie": None,
                    "distance": None,
                    "n_series_candidates": 0,
                    "c_s": None,
                    "phi_brut": phi_b,
                    "phi": min(PHI_MAX, phi_b),
                    "plafonne": False,
                    "ecart_plafond_vph": None,
                }
            )
    aretes = pl.DataFrame(
        rows,
        schema={
            "edge_id": pl.Int64,
            "highway": pl.String,
            "groupe": pl.String,
            "groupe_final": pl.String,
            "voies_gen": pl.Int64,
            "signal": pl.Boolean,
            "gamma": pl.Float64,
            "source": pl.String,
            "serie": pl.Int64,
            "distance": pl.Int64,
            "n_series_candidates": pl.Int64,
            "c_s": pl.Float64,
            "phi_brut": pl.Float64,
            "phi": pl.Float64,
            "plafonne": pl.Boolean,
            "ecart_plafond_vph": pl.Float64,
        },
        orient="row",
    ).with_columns(capacite_vph=s0 * pl.col("voies_gen") * pl.col("phi") * pl.col("gamma") / ubar)
    t = t.with_columns(
        estar=pl.col("iu_ac").replace_strict(
            estar_col, default=None, return_dtype=pl.List(pl.Int64)
        ),
        cas_descente=pl.col("iu_ac").replace_strict(cas_col, default=None, return_dtype=pl.String),
        descente=pl.col("iu_ac").replace_strict(
            desc_col, default=None, return_dtype=pl.List(pl.Int64)
        ),
    )
    cas_n = {c: sum(1 for v in cas_col.values() if v == c) for c in CAS}
    return {
        "series": t,
        "aretes": aretes,
        "surcharges": surcharges(aretes, ubar, d_coupe),
        "boucles": boucles(t, set(sim_ids)),
        "classes": {
            "ubar": ubar,
            "d_coupe": d_coupe,
            "s0": s0,
            "l_eff": l_eff,
            "km": {k: v for k, v in km.items() if k != "groupes"},
            "groupes": classes,
            "tau": {"fusion": tau["fusion"], "groupes": tau_out},
            "occupation_critique_boucle": occ_crit,
            "cas_descente": cas_n,
            "aretes_plafonnees": aretes.filter(pl.col("plafonne"))
            .select("edge_id", "serie", "c_s", "gamma", "ecart_plafond_vph")
            .to_dicts(),
            "alertes_phi_044": sorted(f for f, c in classes.items() if c["alerte_phi_044"]),
        },
    }


def surcharges(aretes: pl.DataFrame, ubar: float, d_coupe: bool) -> pl.DataFrame:
    """Fichier de `--sim-overrides` (§ 3.0, § 3.2 pt 8) : lanes = voies générales ;
    capacity_factor = φ (avec D) ou φ / ū (D coupé, conversion unique sans replafonnement)."""
    f = pl.col("phi") / ubar if d_coupe else pl.col("phi")
    return aretes.select(
        pl.col("edge_id").cast(pl.Int64),
        pl.col("voies_gen").cast(pl.Int64).alias("lanes"),
        f.cast(pl.Float64).alias("capacity_factor"),
    ).sort("edge_id")


def boucles(t: pl.DataFrame, simule: set[int]) -> pl.DataFrame:
    """Fichier de `--virtual-loops` (§ 3.4) : rang 0 = aval ; d_m = milieu, puis 20, 40, 80 m.

    Séries gardées (DEC-log) : chaîne contiguë et entièrement dans le secteur simulé."""
    rows = []
    for r in t.filter(pl.col("secteur") & pl.col("contigue")).iter_rows(named=True):
        ch = r["chaine"]
        if not all(e in simule for e in ch):
            continue
        d = ";".join(repr(float(x)) for x in (r["longueur_m"] / 2.0, *D_SENS))
        for j, e in enumerate(reversed(ch)):
            rows.append(
                {
                    "serie": str(r["iu_ac"]),
                    "rang": j,
                    "edge_id": int(e),
                    "voies": float(r["voies"]),
                    "d_m": d,
                }
            )
    return pl.DataFrame(
        rows,
        schema={
            "serie": pl.String,
            "rang": pl.Int64,
            "edge_id": pl.Int64,
            "voies": pl.Float64,
            "d_m": pl.String,
        },
        orient="row",
    )


def run(
    counts: pl.LazyFrame,
    days: list,
    lots: dict[int, str],
    se: pl.DataFrame,
    net: pl.DataFrame,
    simule: pl.DataFrame,
    score: set[int],
    voies_gen: dict[int, int],
    audit: pl.DataFrame,
    ubar: float,
    s0: float,
    l_eff: float,
    population: tuple[str, ...] = ("calage",),
    d_coupe: bool = False,
    n_boot_jours: int = BOOT_JOURS,
    n_boot_series: int = BOOT_SERIES,
) -> dict:
    """Chaîne complète à partir des observations ; seules les stations de `population` sont lues."""
    stations = population_stations(lots, population)
    sim_ids = {int(e) for e in simule["edge_id"].to_list()}
    net_sim = net.filter(pl.col("edge_id").cast(pl.Int64).is_in(sorted(sim_ids)))
    topo_sim = topologie(net_sim)
    ser = series_table(se, net, voies_gen, lots, stations, sim_ids, topo_sim)
    obs = nuage(counts, set(ser["iu_ac"].to_list()), days)
    hw = dict(zip(net["edge_id"].cast(pl.Int64).to_list(), net["highway"].to_list(), strict=True))
    res = estimer(
        obs,
        ser,
        topo_sim,
        simule,
        score,
        hw,
        voies_gen,
        audit,
        ubar,
        s0,
        l_eff,
        d_coupe,
        n_boot_jours,
        n_boot_series,
    )
    res["classes"] |= {
        "population": list(population),
        "jours": len(days),
        "series": ser.height,
        "heures_lues": obs.height,
        "splits_sha256": splits_guard.splits_hash(),
    }
    return res


def main(argv=None) -> int:  # pragma: no cover - étape sur données, lancée par PM
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--audit", type=Path, required=True)
    ap.add_argument("--ubar", type=float, required=True)
    ap.add_argument("--ubar-source", type=Path, required=True)
    ap.add_argument("--voies-gen", type=Path, default=VOIES_GEN)
    ap.add_argument("--d-coupe", action="store_true")
    ap.add_argument("--avec-bordure", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    suf = "_avec_bordure" if a.avec_bordure else ""
    outs = {
        "series": PROC / f"offre_v3_series{suf}.parquet",
        "aretes": PROC / f"offre_v3_aretes{suf}.parquet",
        "surcharges": PROC / f"surcharges_v3{suf}.parquet",
        "boucles": PROC / f"boucles_v3{suf}.parquet",
    }
    cls = PROC / f"offre_v3_classes{suf}.json"
    if not a.force and any(p.exists() for p in [*outs.values(), cls]):
        print("sortie existante : --force pour réécrire", file=sys.stderr)
        return 2
    ubar_calcul = ubar_v3.lire_source(a.ubar_source, a.ubar)  # arrêt si ū ≠ source
    days, lots = charger_admission(PAIRES_K3)
    params = json.loads(PARAMS.read_text(encoding="utf-8"))
    vg = pl.read_parquet(a.voies_gen)
    res = run(
        pl.scan_parquet(COUNTS),
        days,
        lots,
        pl.read_parquet(SENSORS),
        pl.read_parquet(
            NETWORK, columns=["edge_id", "u", "v", "highway", "maxspeed_kmh", "length_m"]
        ),
        pl.read_parquet(SIMULE),
        set(pl.read_parquet(SCORE)["edge_id"].cast(pl.Int64).to_list()),
        dict(zip(vg["edge_id"].cast(pl.Int64).to_list(), vg["voies_gen"].to_list(), strict=True)),
        pl.read_csv(a.audit),
        a.ubar,
        float(params["supply"]["saturation_flow_vphgpl"]),
        float(params["vehicle"]["occupancy_eff_length_m"]),
        ("calage", "bordure") if a.avec_bordure else ("calage",),
        a.d_coupe,
    )
    for k, p in outs.items():
        res[k].write_parquet(p)
    res["classes"] |= {
        "ubar_source": str(a.ubar_source),
        "ubar_calcul": ubar_calcul,
        "entrees_sha256": {
            str(p.relative_to(ROOT)): _sha256(p)
            for p in (NETWORK, SIMULE, SCORE, SENSORS, COUNTS, PAIRES_K3, PARAMS, a.voies_gen)
        }
        | {str(a.audit): _sha256(a.audit)},
        "sorties_sha256": {str(p.relative_to(ROOT)): _sha256(p) for p in outs.values()},
    }
    cls.write_text(json.dumps(res["classes"], ensure_ascii=False, indent=1) + "\n", "utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
