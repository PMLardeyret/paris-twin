"""M4 : demande V1.7 provisoire (sens aller/retour + couche interne Paris), donnees seulement.

Usage (racine du depot) :
    uv run --project pipeline python tools/m4_demande_v17.py [--out-dir demand] [--results results/M4]

V1.6 (`demand/provisional.parquet`) reste intacte. Produit :
- demand/provisional_v1.7_mobpro.parquet : navetteurs MOBPRO RP2023 (voiture), DEUX SENS : aller
  (domicile -> travail, heures < COUPURE_H) et retour (travail -> domicile, heures >= COUPURE_H) ;
  asymetrie conservee (ext_in = entrants du matin, out = sortants du matin) ;
- demand/provisional_v1.7_interne.parquet : couche interne Paris (livraisons, taxis/VTC, autres
  motifs, non separes faute de source), distincte de MOBPRO ;
- demand/provisional_v1.7.parquet : concatenation des deux (meme format que V1.6) ;
- results/M4/M4_demande_v1.7.json : statistiques, ajustement, tableaux avant / apres, transit.

Aucune lecture hors calage : profils horaires, stations et jours ne passent que par `splits_guard`
(`restrict_days`, `restrict_stations`). Le facteur navetteurs et la taille de la couche interne sont
ajustes (moindres carres non negatifs) sur les stations de calage `usable`, intra-muros, a plus de
RAYON_PORTES_M de toute porte, comptages journaliers des jours de calage. Ni 2,388 ni aucun autre
facteur de V1.6 n'est repris.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
from scipy.optimize import nnls
from scipy.sparse.csgraph import dijkstra

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from pipeline import demand_provisional as dp
from pipeline import splits_guard

PROC = ROOT / "data" / "processed"
# Fenetres de depart (heures, fin exclue) : aller = domicile -> travail le matin, retour l'apres-midi
# et le soir. HYPOTHESES SANS SOURCE (SOURCE A VERIFIER), avec sensibilite ; a remplacer par EMP 2019 /
# ENTD (eqasim, G6). Les departs hors fenetre (nuit) ne sont PAS des navettes : ils vont a la couche
# interne (residu du profil de la Ville).
FENETRES = {
    "base": ((5, 12), (12, 24)),
    "etroite": ((6, 11), (15, 21)),
    "large": ((4, 13), (13, 24)),
}
NETWORK = "network_paris_v12c_v3.parquet"
RAYON_PORTES_M = (
    3000.0  # meme rayon que tools/h11_demande.py (choix de travail, non source)
)
U_INT = 100_000.0  # unite de normalisation de la couche interne (trajets/jour), pas un resultat
FRAC = 0.25  # part des trajets echantillonnes pour l'affectation (comme V1.6)
SOURCE_ALLER = "m4_v1.7_mobpro_aller"
SOURCE_RETOUR = "m4_v1.7_mobpro_retour"
SOURCE_INT = "m4_v1.7_interne_paris"
LABEL_OK = "demande V1.7 provisoire (calage seulement : aucun jour ni station tenu a l'ecart lu)"
LABEL_CONT = "demande V1.7 provisoire CONTAMINEE (pas de fichier de splits : tout vu)"


def _h11():
    spec = importlib.util.spec_from_file_location(
        "h11", ROOT / "tools" / "h11_demande.py"
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ----------------------------------------------------------------------------- profils


def profil_fenetre(prof: np.ndarray, fen: tuple[int, int]) -> np.ndarray:
    """Profil de la Ville (24 parts) restreint a la fenetre [h0, h1) et renormalise (somme 1)."""
    h0, h1 = fen
    if not 0 <= h0 < h1 <= 24:
        raise ValueError(f"fenetre invalide : {fen}")
    p = np.where((np.arange(24) >= h0) & (np.arange(24) < h1), prof, 0.0)
    return p / p.sum()


def couche_residuelle(
    prof: np.ndarray, D: float, nav_h: np.ndarray
) -> tuple[np.ndarray, float]:
    """Trajets par heure de la couche interne : ce qui reste du total horaire D * prof (forme des
    comptages de la Ville) une fois les navettes retirees, borne a 0. Evite toute marche entre
    fenetres. Retourne (trajets par heure, exces de navettes non compense)."""
    gap = D * prof - nav_h
    return np.maximum(gap, 0.0), float(np.maximum(-gap, 0.0).sum())


def observe_horaire(counts_path, stations, days) -> pl.DataFrame:
    """Debit moyen par (station, heure de debut) sur les `days`, stations `usable`, q non nul ;
    ne garde que les stations ayant les 24 heures. Colonnes iu_ac, h, q."""
    d = (
        pl.scan_parquet(counts_path)
        .filter(
            pl.col("usable")
            & pl.col("q").is_not_null()
            & pl.col("iu_ac").is_in(list(stations))
            & pl.col("t_start_local").dt.date().is_in(list(days))
        )
        .with_columns(h=pl.col("t_start_local").dt.hour())
        .group_by("iu_ac", "h")
        .agg(q=pl.col("q").mean())
        .collect()
    )
    full = (
        d.group_by("iu_ac")
        .agg(nh=pl.col("h").n_unique())
        .filter(pl.col("nh") == 24)["iu_ac"]
    )
    return d.filter(pl.col("iu_ac").is_in(full)).with_columns(
        pl.col("iu_ac").cast(pl.Int64)
    )


# ----------------------------------------------------------------------------- gravite


def zone_times(zones, g, zone_ids, rng) -> np.ndarray:
    """Temps a vide moyen (s) entre zones, NaN si aucun chemin (meme methode que V1.6)."""
    nz = len(zone_ids)
    samp = {}
    for (z, role), grp in zones.group_by("zone_id", "role", maintain_order=True):
        w = grp["weight"].to_numpy()
        pick = rng.choice(grp.height, size=dp.K_SAMPLE, p=w / w.sum())
        samp[(z, role)] = grp["node_id"].to_numpy()[pick]
    zpos = {z: i for i, z in enumerate(zone_ids)}
    tt = np.full((nz, nz), np.nan)
    d_idx = {z: g.idx(samp[(z, "dest")]) for z in zone_ids if (z, "dest") in samp}
    for z in zone_ids:
        if (z, "orig") not in samp:
            continue
        dist = g.dist(g.idx(samp[(z, "orig")]))
        for z2, ix in d_idx.items():
            v = dist[:, ix]
            v = v[np.isfinite(v)]
            if v.size:
                tt[zpos[z], zpos[z2]] = v.mean()
    return tt / 60.0


def calibre_beta(seed_fn, o, d, tfill, t_ref) -> float:
    """beta (par minute) tel que le temps moyen interne de la gravite = celui de la reference."""
    target = float((t_ref * tfill[:20, :20]).sum() / t_ref.sum())

    def mean_time(beta):
        t = dp.ipf(seed_fn(beta), o, d)
        return (t[:20, :20] * tfill[:20, :20]).sum() / t[:20, :20].sum()

    lo, hi = 1e-4, 2.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if mean_time(mid) > target else (lo, mid)
    return (lo + hi) / 2


def marges_sens(internal, ext_in, out_, wo, wd, sens: str):
    """Marges (origine, destination) sur 20 arrondissements + portes pour un sens.

    aller : origines A = residents (lignes de `internal` + sortants), P = entrants (ext_in) ;
            destinations A = emplois (colonnes + entrants), P = sortants (out_).
    retour : sens inverse ; P origine = out_ (residents de Paris qui rentrent de l'exterieur),
            P destination = ext_in.
    """
    nz = len(wo)
    o, d = np.zeros(nz), np.zeros(nz)
    res = internal.sum(1) + out_  # actifs voiture par arrondissement de residence
    emp = internal.sum(0) + ext_in  # actifs voiture par arrondissement de travail
    pw_o = wo[20:] / wo[20:].sum()
    pw_d = wd[20:] / wd[20:].sum()
    if sens == "aller":
        o[:20], d[:20] = res, emp
        o[20:], d[20:] = ext_in.sum() * pw_o, out_.sum() * pw_d
    elif sens == "retour":
        o[:20], d[:20] = emp, res
        o[20:], d[20:] = out_.sum() * pw_o, ext_in.sum() * pw_d
    else:
        raise ValueError(sens)
    return o, d


def couche_interne(res, emp, tfill, beta, seed_mask) -> np.ndarray:
    """Matrice 20x20 des deplacements internes (somme 1) : poids d'activite (residents + emplois
    MOBPRO)/2 en origine et en destination (H5), meme decroissance exp(-beta t)."""
    w = (res + emp) / 2.0
    w = w / w.sum()
    seed = np.where(seed_mask[:20, :20], np.exp(-beta * tfill[:20, :20]), 0.0)
    return dp.ipf(seed, w, w)


# ----------------------------------------------------------------------------- affectation


def load_par_groupe(g, o_idx, d_idx, w, grp, n_grp, n_edges, chunk=400) -> np.ndarray:
    """Affectation tout-ou-rien a vide ; charge[groupe, edge_id] ponderee par w. Les trajets sans
    chemin sont ignores (le script de construction refuse de toute facon les non routables)."""
    load = np.zeros((n_grp, n_edges))
    uo = np.unique(o_idx)
    for s in range(0, len(uo), chunk):
        src = uo[s : s + chunk]
        dist, pred = dijkstra(
            g.csr, directed=True, indices=src, return_predecessors=True
        )
        pos = {int(v): k for k, v in enumerate(src)}
        m = np.isin(o_idx, src)
        oi, di, wi, gi = o_idx[m], d_idx[m], w[m], grp[m]
        row = np.array([pos[int(v)] for v in oi], dtype=np.int64)
        ok = np.isfinite(dist[row, di]) & (oi != di)
        row, cur, wi, oi, gi = row[ok], di[ok], wi[ok], oi[ok], gi[ok]
        while len(cur):
            p = pred[row, cur]
            k = p.astype(np.int64) * g.n + cur
            np.add.at(load, (gi, g.edge_of[np.searchsorted(g.key, k)]), wi)
            keep = p != oi
            row, cur, wi, oi, gi = row[keep], p[keep], wi[keep], oi[keep], gi[keep]
    return load


def echantillon_paires(T, zone_ids, ztab, rng, frac=FRAC):
    """Paires de noeuds (origine, destination) tirees dans chaque cellule de T (arrondi stochastique
    de T * frac) ; poids 1/frac. Retourne (o_nodes, d_nodes)."""
    ns = dp.stochastic_round(T * frac, rng)
    o_l, d_l = [], []
    for i, j in np.argwhere(ns > 0):
        no, _, wo_ = ztab[(zone_ids[i], "orig")]
        nd, _, wd_ = ztab[(zone_ids[j], "dest")]
        n = int(ns[i, j])
        o_l.append(no[rng.choice(len(no), size=n, p=wo_)])
        d_l.append(nd[rng.choice(len(nd), size=n, p=wd_)])
    if not o_l:
        return np.zeros(0, np.int64), np.zeros(0, np.int64)
    return np.concatenate(o_l), np.concatenate(d_l)


# ----------------------------------------------------------------------------- ajustement


def stations_eloignees(
    se, net, nodes, portes, stations, rayon=RAYON_PORTES_M
) -> pl.DataFrame:
    """Lignes (station, arete) de calage : `usable`, kind permanent, hors peripherique et autoroutes,
    et dont TOUTES les aretes de la station sont a >= rayon (m) de toute porte (milieu u-v)."""
    nx = dict(
        zip(
            nodes["node_id"].to_list(),
            zip(nodes["x"], nodes["y"], strict=True),
            strict=True,
        )
    )
    px, py = portes["x"].to_numpy(), portes["y"].to_numpy()
    e = net.select("edge_id", "u", "v", "peripherique", "highway")
    mid = np.array(
        [
            ((nx[u][0] + nx[v][0]) / 2, (nx[u][1] + nx[v][1]) / 2)
            for u, v in zip(e["u"], e["v"], strict=True)
        ]
    )
    dmin = np.hypot(
        mid[:, 0][:, None] - px[None, :], mid[:, 1][:, None] - py[None, :]
    ).min(1)
    e = e.with_columns(pl.Series("d_porte_m", dmin))
    u = (
        se.filter(
            (pl.col("kind") == "permanent")
            & pl.col("usable")
            & pl.col("edge_id").is_not_null()
            & pl.col("iu_ac").cast(pl.Int64).is_in(sorted(stations))
        )
        .select(pl.col("iu_ac").cast(pl.Int64), "edge_id")
        .unique()
        .join(e.select("edge_id", "peripherique", "highway", "d_porte_m"), on="edge_id")
    )
    mauvais = u.filter(
        pl.col("peripherique")
        | pl.col("highway").is_in(dp.NO_ROAD_CLASSES)
        | (pl.col("d_porte_m") < rayon)
    )["iu_ac"].unique()
    return u.filter(~pl.col("iu_ac").is_in(mauvais.to_list()))


def pred_stations(load_edge: np.ndarray, st_edges: pl.DataFrame) -> pl.DataFrame:
    """Charge moyenne sur les aretes de chaque station : iu_ac, pred (un vecteur par ligne de load)."""
    return (
        st_edges.with_columns(
            pred=pl.Series(load_edge[st_edges["edge_id"].to_numpy()], dtype=pl.Float64)
        )
        .group_by("iu_ac")
        .agg(pl.col("pred").mean())
        .sort("iu_ac")
    )


def ajuste_facteurs(L_nav, L_int, obs, n_boot=500, seed=dp.SEED) -> dict:
    """obs ~ f_nav * L_nav + f_int * L_int, f >= 0 (NNLS), IC bootstrap sur les stations."""
    A = np.column_stack([L_nav, L_int])
    f, _ = nnls(A, obs)
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(n_boot):
        k = rng.integers(0, len(obs), len(obs))
        bs.append(nnls(A[k], obs[k])[0])
    bs = np.array(bs)
    pred = A @ f
    r = float(np.corrcoef(pred, obs)[0, 1]) if pred.std() > 0 else float("nan")
    return {
        "f_nav": float(f[0]),
        "f_int": float(f[1]),
        "ic95_f_nav": [
            float(np.percentile(bs[:, 0], 2.5)),
            float(np.percentile(bs[:, 0], 97.5)),
        ],
        "ic95_f_int": [
            float(np.percentile(bs[:, 1], 2.5)),
            float(np.percentile(bs[:, 1], 97.5)),
        ],
        "r_stations": r,
        "somme_obs": float(obs.sum()),
        "somme_pred": float(pred.sum()),
        "n_stations": len(obs),
        "corr_colonnes": float(np.corrcoef(L_nav, L_int)[0, 1]),
    }


def applique_k_portes(
    T: np.ndarray, zone_ids: list[str], k: dict[str, float]
) -> np.ndarray:
    """Copie de T dont la ligne (entrants) et la colonne (sortants) de chaque porte de `k` sont
    multipliees par son facteur d'echange (N2). Les trajets porte-porte (transit) valent 0."""
    out = T.copy()
    pos = {z: i for i, z in enumerate(zone_ids)}
    for z, f in k.items():
        if f < 0:
            raise ValueError(f"facteur negatif pour {z}")
        out[pos[z], :] *= f
        out[:, pos[z]] *= f
    return out


# ----------------------------------------------------------------------------- generation


def emet_trajets(
    n_h, zone_ids, ztab, rng, source: str, classe: str = dp.CLASSE
) -> pl.DataFrame:
    """Trajets individuels depuis un tableau (i, j, h) de comptes entiers (meme tirage que V1.6)."""
    cols = {
        k: []
        for k in (
            "origin",
            "destination",
            "origin_edge",
            "destination_edge",
            "depart_s",
            "origin_zone",
            "dest_zone",
        )
    }
    for i, j in np.argwhere(n_h.sum(2) > 0):
        zo, zd = zone_ids[i], zone_ids[j]
        no, eo, wo_ = ztab[(zo, "orig")]
        nd, ed, wd_ = ztab[(zd, "dest")]
        for h in np.nonzero(n_h[i, j])[0]:
            n = int(n_h[i, j, h])
            io = rng.choice(len(no), size=n, p=wo_)
            idd = rng.choice(len(nd), size=n, p=wd_)
            cols["origin"].append(no[io])
            cols["destination"].append(nd[idd])
            cols["origin_edge"].append(eo[io])
            cols["destination_edge"].append(ed[idd])
            cols["depart_s"].append(h * 3600 + rng.integers(0, 3600, size=n))
            cols["origin_zone"].append(np.full(n, zo))
            cols["dest_zone"].append(np.full(n, zd))
    schema = {
        "origin": pl.Int64,
        "destination": pl.Int64,
        "origin_edge": pl.Int32,
        "destination_edge": pl.Int32,
        "depart_s": pl.Int32,
        "origin_zone": pl.String,
        "dest_zone": pl.String,
    }
    if not cols["origin"]:
        df = pl.DataFrame(schema=schema)
    else:
        df = pl.DataFrame({k: np.concatenate(v) for k, v in cols.items()}).with_columns(
            [
                pl.col(k).cast(t)
                for k, t in schema.items()
                if k not in ("origin_zone", "dest_zone")
            ]
        )
    return df.with_columns(
        classe=pl.lit(classe), source=pl.lit(source), statut=pl.lit(dp.LABEL)
    ).filter(pl.col("origin") != pl.col("destination"))


# ----------------------------------------------------------------------------- tableaux


def tableau_structure(trips: pl.DataFrame, heures=(8, 18), h11=None) -> list[dict]:
    """Par heure : internes, echange, transit, entrants (origine = porte), sortants (destination =
    porte), rapport entrants / sortants."""
    h11 = h11 or _h11()
    out = []
    for h in heures:
        t = h11.classify(trips.filter(pl.col("depart_s") // 3600 == h))
        n = {k: int((t["type"] == k).sum()) for k in ("interne", "echange", "transit")}
        ent = int(t["origin_zone"].str.starts_with("P").sum())
        sor = int(t["dest_zone"].str.starts_with("P").sum())
        out.append(
            {
                "heure": h,
                **n,
                "total": t.height,
                "entrants": ent,
                "sortants": sor,
                "rapport_ent_sor": (ent / sor) if sor else None,
            }
        )
    return out


def load_horaire(g, trips: pl.DataFrame, n_edges: int) -> np.ndarray:
    """Charge tout-ou-rien a vide par heure de depart : tableau (24, n_edges) en veh/h."""
    o = g.idx(trips["origin"].to_numpy())
    d = g.idx(trips["destination"].to_numpy())
    h = (trips["depart_s"].to_numpy() // 3600).astype(np.int64)
    return load_par_groupe(g, o, d, np.ones(len(o)), h, 24, n_edges)


def compare_horaire(
    load24: np.ndarray, st_edges: pl.DataFrame, obs: pl.DataFrame
) -> pl.DataFrame:
    """Par heure : somme des debits observes (moyenne des jours de calage) et somme de la demande
    affectee sur les stations de `st_edges` ; ecart relatif."""
    rows = []
    stations = sorted(set(st_edges["iu_ac"].to_list()) & set(obs["iu_ac"].to_list()))
    se = st_edges.filter(pl.col("iu_ac").is_in(stations))
    for h in range(24):
        p = pred_stations(load24[h], se)["pred"].sum()
        o = obs.filter((pl.col("h") == h) & pl.col("iu_ac").is_in(stations))["q"].sum()
        rows.append(
            {
                "heure": h,
                "observe": float(o),
                "demande": float(p),
                "ecart_rel": float(p / o - 1) if o > 0 else None,
            }
        )
    return pl.DataFrame(rows)


def peripherique_indicatif(net, se, counts_path, days, stations) -> dict:
    """Chiffre ce qui manque pour le transit : stations du peripherique (arete `peripherique`) dans
    le referentiel apparie, par statut ; debits observes INDICATIFS (jours de calage, stations de
    calage) des stations a candidat peripherique, non `usable` donc jamais utilises ici."""
    ring = set(net.filter(pl.col("peripherique"))["edge_id"].to_list())
    p = se.filter((pl.col("kind") == "permanent") & pl.col("edge_id").is_in(list(ring)))
    par_statut = (
        p.group_by("status", "usable")
        .agg(pl.col("iu_ac").n_unique().alias("stations"), pl.len().alias("lignes"))
        .sort("status", "usable")
        .to_dicts()
    )
    n_matched = int(p.filter(pl.col("status") == "matched")["iu_ac"].n_unique())
    n_usable = int(p.filter(pl.col("usable"))["iu_ac"].n_unique())
    cal = p.filter(pl.col("iu_ac").cast(pl.Int64).is_in(sorted(stations)))
    ids = sorted(cal["iu_ac"].cast(pl.Int64).unique().to_list())
    ind = {}
    if ids:
        q = (
            pl.scan_parquet(counts_path)
            .filter(
                pl.col("q").is_not_null()
                & pl.col("iu_ac").cast(pl.Int64).is_in(ids)
                & pl.col("t_start_local").dt.date().is_in(list(days))
                & pl.col("t_start_local").dt.hour().is_in([8, 18])
            )
            .group_by(
                pl.col("iu_ac").cast(pl.Int64),
                pl.col("t_start_local").dt.hour().alias("h"),
            )
            .agg(pl.col("q").mean())
            .collect()
        )
        for h in (8, 18):
            v = q.filter(pl.col("h") == h)["q"]
            ind[f"h{h}"] = {
                "stations": v.len(),
                "mediane_q": float(v.median()) if v.len() else None,
                "somme_q": float(v.sum()) if v.len() else None,
            }
    return {
        "stations_candidat_peripherique_par_statut": par_statut,
        "stations_matched": n_matched,
        "stations_usable": n_usable,
        "stations_calage_candidat": len(ids),
        "indicatif_non_utilise": ind,
    }


# ----------------------------------------------------------------------------- principal


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ecarts_horaires(cmp_rows: list[dict]) -> dict:
    """Resume d'un tableau 24 h : ecart a 8 h, 18 h, sur le jour, et amplitude de la marche
    (ecart-type et max en valeur absolue des ecarts horaires)."""
    e = np.array([r["ecart_rel"] for r in cmp_rows], dtype=float)
    so = sum(r["observe"] for r in cmp_rows)
    sd = sum(r["demande"] for r in cmp_rows)
    return {
        "h8": float(e[8]),
        "h18": float(e[18]),
        "jour": float(sd / so - 1),
        "ecart_type_h": float(np.nanstd(e)),
        "max_abs_h": float(np.nanmax(np.abs(e))),
    }


def build(
    proc: Path = PROC,
    out_dir: Path | None = ROOT / "demand",
    results: Path | None = ROOT / "results" / "M4",
    seed: int = dp.SEED,
    log=print,
    splits_path: Path | None = None,
    v16: Path | None = None,
    fenetres: str = "base",
    rayon: float = RAYON_PORTES_M,
    network: str = NETWORK,
    k_porte: dict[str, float] | None = None,
    noms: tuple[str, str, str] | None = None,
    suffixe_source: str = "",
    k_aa: float = 1.0,
    k_int: float = 1.0,
    residuel_v2: bool = False,
) -> dict:
    """Construit la demande V1.7 v2. `out_dir=None` : pas d'ecriture de parquet, pas de comparaison
    avec V1.6 ni de periph (utilise pour les sensibilites)."""
    rng = np.random.default_rng(seed)
    fen_a, fen_r = FENETRES[fenetres]
    nodes = pl.read_parquet(proc / "network_nodes.parquet")
    edges = pl.read_parquet(proc / network)
    portes = pl.read_parquet(proc / "portes.parquet")
    n_edges = int(edges["edge_id"].max()) + 1
    zones = dp.build_zones(nodes, edges, portes, dp.read_arrondissements())
    zone_ids = [f"A{a:02d}" for a in range(1, 21)] + [
        f"P{p:02d}" for p in portes["porte_id"]
    ]
    nz, zpos = len(zone_ids), {z: i for i, z in enumerate(zone_ids)}
    g = dp.Graph(edges)
    ztab = {
        (z, r): (
            x["node_id"].to_numpy(),
            x["edge_id"].to_numpy(),
            x["weight"].to_numpy() / x["weight"].sum(),
        )
        for (z, r), x in zones.group_by("zone_id", "role", maintain_order=True)
    }
    wo, wd = np.zeros(nz), np.zeros(nz)
    for r_ in (
        zones.group_by("zone_id", "role")
        .agg(pl.col("weight").sum())
        .iter_rows(named=True)
    ):
        if r_["zone_id"].startswith("P"):
            (wo if r_["role"] == "orig" else wd)[zpos[r_["zone_id"]]] = r_["weight"]

    mp = dp.mobpro_flows()
    internal, ext_in, out_ = mp["internal"], mp["ext_in"], mp["out"]
    tt = zone_times(zones, g, zone_ids, rng)
    seed_mask = ~np.isnan(tt)
    seed_mask[20:, 20:] = False
    tfill = np.where(seed_mask, tt, 0.0)

    def sm(b):
        return np.where(seed_mask, np.exp(-b * tfill), 0.0)

    # beta : meme reference que V1.6 (navettes internes symetrisees), structure OD non touchee
    o_a, d_a = marges_sens(internal, ext_in, out_, wo, wd, "aller")
    o_r, d_r = marges_sens(internal, ext_in, out_, wo, wd, "retour")
    beta = calibre_beta(sm, o_a + o_r, d_a + d_r, tfill, internal + internal.T)
    T_a, T_r = dp.ipf(sm(beta), o_a, d_a), dp.ipf(sm(beta), o_r, d_r)
    T_int_full = np.zeros((nz, nz))
    T_int_full[:20, :20] = couche_interne(
        internal.sum(1) + out_, internal.sum(0) + ext_in, tfill, beta, seed_mask
    )  # somme 1
    log(
        f"beta={beta:.4f}/min ; aller {T_a.sum():.0f} retour {T_r.sum():.0f} navetteurs"
    )

    # --- profils (jours et stations de calage seulement)
    scope = splits_guard.calage_scope(splits_path)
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
    counts_path = proc / "counts.parquet"
    prof, _ = dp.hourly_profile(counts_path, stations, days)
    pa, pr = profil_fenetre(prof, fen_a), profil_fenetre(prof, fen_r)
    obs = observe_horaire(counts_path, stations, days)
    obs_day = obs.group_by("iu_ac").agg(obs_day=pl.col("q").sum())

    # --- ajustement journalier : stations de calage eloignees des portes
    far = stations_eloignees(se, edges, nodes, portes, stations, rayon)
    far = far.filter(pl.col("iu_ac").is_in(obs_day["iu_ac"].to_list()))
    o1, d1 = echantillon_paires(T_a + T_r, zone_ids, ztab, rng)
    o2, d2 = echantillon_paires(T_int_full * U_INT, zone_ids, ztab, rng)
    oo, dd = np.concatenate([o1, o2]), np.concatenate([d1, d2])
    grp = np.concatenate([np.zeros(len(o1), np.int64), np.ones(len(o2), np.int64)])
    ld = load_par_groupe(
        g, g.idx(oo), g.idx(dd), np.full(len(oo), 1.0 / FRAC), grp, 2, n_edges
    )
    j = (
        pred_stations(ld[0], far)
        .rename({"pred": "nav"})
        .join(pred_stations(ld[1], far).rename({"pred": "int"}), on="iu_ac")
        .join(obs_day, on="iu_ac")
        .filter(pl.col("nav") + pl.col("int") > 0)
    )
    fit = ajuste_facteurs(
        j["nav"].to_numpy(), j["int"].to_numpy(), j["obs_day"].to_numpy(), seed=seed
    )
    f_nav, n_int = fit["f_nav"], fit["f_int"] * U_INT
    # total horaire = D * profil de la Ville ; navettes dans leurs fenetres ; la couche interne
    # prend le residu (nuit comprise) : pas de marche entre fenetres
    nav_a_h = f_nav * T_a.sum() * pa
    nav_r_h = f_nav * T_r.sum() * pr
    D = f_nav * (T_a.sum() + T_r.sum()) + n_int
    int_h, exces = couche_residuelle(prof, D, nav_a_h + nav_r_h)
    log(
        f"{j.height} stations ; f_nav={f_nav:.3f} ; couche interne {int_h.sum():.0f} trajets/jour ;"
        f" excès navettes non compensé {exces:.0f}"
    )

    # --- trajets
    def emet_m(Ta, Tr, r, suf=""):
        return pl.concat(
            [
                emet_trajets(
                    hourly_r(Ta, f_nav * pa, r), zone_ids, ztab, r, SOURCE_ALLER + suf
                ),
                emet_trajets(
                    hourly_r(Tr, f_nav * pr, r), zone_ids, ztab, r, SOURCE_RETOUR + suf
                ),
            ]
        ).sort("depart_s", "origin", "destination")

    def hourly_r(T, h_vec, r):
        return dp.stochastic_round(T[:, :, None] * h_vec[None, None, :], r)

    t_m = emet_m(
        T_a, T_r, rng
    )  # avance le generateur comme V1.7 (couche interne inchangee)
    def _kk(T):
        o = applique_k_portes(T, zone_ids, k_porte or {})
        o[:20, :20] *= k_aa
        return o

    if k_porte or k_aa != 1.0:
        # N2 : facteur d'echange par porte (v2 : + facteur des navettes internes k_aa) ; generateur
        # separe pour ne pas deplacer la couche interne
        t_m = emet_m(
            _kk(T_a),
            _kk(T_r),
            np.random.default_rng([seed, 2]),
            suffixe_source,
        )
    int_h_use = int_h
    if residuel_v2:
        # N2 v2 : meme mecanisme residuel que V1.7 (total horaire D * profil de la Ville) rejoue avec les
        # navettes recalees ; k_int multiplie la part libre n_int (hors compensation du residu)
        Ta2, Tr2 = _kk(T_a), _kk(T_r)
        nav2 = f_nav * (Ta2.sum() * pa + Tr2.sum() * pr)
        D2 = f_nav * (Ta2.sum() + Tr2.sum()) + n_int * k_int
        int_h_use, exces = couche_residuelle(prof, D2, nav2)
    t_i = emet_trajets(
        hourly_r(T_int_full, int_h_use, rng), zone_ids, ztab, rng, SOURCE_INT
    ).sort("depart_s", "origin", "destination")
    trips = pl.concat([t_m, t_i]).sort("depart_s", "origin", "destination")
    unr = dp.count_unroutable(trips, edges)
    if unr["jour"]:
        raise RuntimeError(f"trajets non routables : {unr}")
    label = LABEL_OK if scope is not None else LABEL_CONT
    all_st = (
        perm.select(pl.col("iu_ac").cast(pl.Int64), "edge_id")
        .unique()
        .filter(
            pl.col("iu_ac").is_in(stations)
            & pl.col("iu_ac").is_in(obs["iu_ac"].to_list())
        )
    )
    l24 = load_horaire(g, trips, n_edges)
    cmp = {
        "v1.7": {
            "calage_tous": compare_horaire(l24, all_st, obs).to_dicts(),
            "calage_eloignes": compare_horaire(l24, far, obs).to_dicts(),
        }
    }
    h = trips["depart_s"].to_numpy() // 3600
    res_d = {
        "etiquette": label,
        "splits_sha256": splits_guard.splits_hash(splits_path),
        "seed": seed,
        "fenetres": {"nom": fenetres, "aller": fen_a, "retour": fen_r},
        "rayon_portes_m": rayon,
        "reseau": network,
        "beta_per_min": beta,
        "jours_apprentissage": len(days),
        "stations_calage": len(stations),
        "stations_ajustement": j.height,
        "mobpro": {
            "ext_in": float(ext_in.sum()),
            "out": float(out_.sum()),
            "internal": float(internal.sum()),
        },
        "profil_ville": [float(x) for x in prof],
        "ajustement_journalier": fit,
        "couche_interne_trajets_jour": float(int_h_use.sum()),
        "exces_navettes_non_compense": exces,
        "part_nuit_0_5h": {
            "trajets": int((h < 5).sum()),
            "dont_navettes": int(
                ((h < 5) & (trips["source"] != SOURCE_INT).to_numpy()).sum()
            ),
        },
        "trajets": {"mobpro": t_m.height, "interne": t_i.height, "total": trips.height},
        "structure": {"v1.7": tableau_structure(trips)},
        "comparaison_horaire": cmp,
        "resume_ecarts": {
            k: ecarts_horaires(cmp["v1.7"][k])
            for k in ("calage_tous", "calage_eloignes")
        },
        "date": dt.date.today().isoformat(),
    }
    if out_dir is None:
        return res_d
    avert = (
        f"{label}. MOBPRO RP2023 voiture 2 sens + couche interne ; a remplacer par eqasim >= 1.6.0"
    ).encode()
    out_dir.mkdir(parents=True, exist_ok=True)
    f_m, f_i, f_all = (
        out_dir / n
        for n in noms
        or (
            "provisional_v1.7_v2_mobpro.parquet",
            "provisional_v1.7_v2_interne.parquet",
            "provisional_v1.7_v2.parquet",
        )
    )
    for df, p_, s_ in (
        (t_m, f_m, "m4_v1.7_v2_mobpro" + suffixe_source),
        (t_i, f_i, SOURCE_INT),
        (trips, f_all, "m4_v1.7_v2" + suffixe_source),
    ):
        dp.write_parquet(df, p_, seed, s_, avert)
    # --- avant (V1.6) et peripherique
    t16 = pl.read_parquet(v16 or ROOT / "demand" / "provisional.parquet")
    res_d["structure"]["v1.6"] = tableau_structure(t16)
    l16 = load_horaire(g, t16, n_edges)
    cmp["v1.6"] = {
        "calage_tous": compare_horaire(l16, all_st, obs).to_dicts(),
        "calage_eloignes": compare_horaire(l16, far, obs).to_dicts(),
    }
    res_d["resume_ecarts_v1.6"] = {
        k: ecarts_horaires(cmp["v1.6"][k]) for k in ("calage_tous", "calage_eloignes")
    }
    res_d["trajets"]["v1.6"] = t16.height
    st_tous = splits_guard.restrict_stations(
        se.filter((pl.col("kind") == "permanent") & pl.col("iu_ac").is_not_null())[
            "iu_ac"
        ]
        .unique()
        .to_list(),
        splits_path,
    )  # stations de calage, usable ou non (le peripherique n'a aucune station usable)
    res_d["peripherique"] = peripherique_indicatif(
        edges, se, counts_path, days, st_tous
    )
    res_d["fichiers"] = {
        p.name: {"sha256": sha(p), "octets": p.stat().st_size}
        for p in (f_m, f_i, f_all)
    }
    return res_d


def sensibilites(proc: Path = PROC, log=print, **kw) -> list[dict]:
    """Rejoue la construction (sans ecriture) pour : fenetres etroite et large, rayon 2 000 et
    4 000 m, reseau de base (network_paris.parquet). Resume par variante."""
    variantes = [
        ("fenetres_etroite", {"fenetres": "etroite"}),
        ("fenetres_large", {"fenetres": "large"}),
        ("rayon_2000", {"rayon": 2000.0}),
        ("rayon_4000", {"rayon": 4000.0}),
        ("reseau_base", {"network": "network_paris.parquet"}),
    ]
    out = []
    for nom, extra in variantes:
        r = build(proc, out_dir=None, results=None, log=log, **extra, **kw)
        s = r["structure"]["v1.7"]
        out.append(
            {
                "variante": nom,
                "f_nav": r["ajustement_journalier"]["f_nav"],
                "ic95_f_nav": r["ajustement_journalier"]["ic95_f_nav"],
                "couche_interne": r["couche_interne_trajets_jour"],
                "stations_ajustement": r["stations_ajustement"],
                "entrants_sortants_8h": [s[0]["entrants"], s[0]["sortants"]],
                "entrants_sortants_18h": [s[1]["entrants"], s[1]["sortants"]],
                "ecarts": r["resume_ecarts"],
            }
        )
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--proc", type=Path, default=PROC)
    ap.add_argument("--out-dir", type=Path, default=ROOT / "demand")
    ap.add_argument("--results", type=Path, default=ROOT / "results" / "M4")
    ap.add_argument("--seed", type=int, default=dp.SEED)
    ap.add_argument("--sans-sensibilites", action="store_true")
    a = ap.parse_args(argv)
    r = build(a.proc, a.out_dir, a.results, a.seed)
    if not a.sans_sensibilites:
        r["sensibilites"] = sensibilites(a.proc, seed=a.seed)
    a.results.mkdir(parents=True, exist_ok=True)
    (a.results / "M4_demande_v1.7_v2.json").write_text(
        json.dumps(r, indent=1, ensure_ascii=False, default=str), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                k: r[k]
                for k in (
                    "etiquette",
                    "ajustement_journalier",
                    "trajets",
                    "resume_ecarts",
                )
            },
            ensure_ascii=False,
            default=str,
        )
    )


if __name__ == "__main__":
    main()
