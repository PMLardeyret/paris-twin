"""Décomposition du déficit simulé / observé du secteur (sprint GO2, étape 1) : sans verdict.

Le GO provisoire v1 donne M/C ≈ 0,54 (médiane) / 0,58 (somme) sur le secteur. On attribue ce
déficit à trois causes : (a) couches manquantes, (b) répartition spatiale de la demande,
(c) itinéraires. Rien n'est réglé ; aucune définition du GO n'est touchée.

Mesures (heures de pointe 8, 9, 17, 18, 19 ; C = moyenne des jours de CALAGE ; stations de calage
seulement, via `splits_guard` ; ratio = Σ M / Σ C sur les couples (série, heure) observés) :
1. Ratio Paris entier contre secteur, même définition : affectation tout-ou-rien à vide (AON) des
   trajets de `demand/provisional.parquet` (même règle que le facteur d'échelle de la demande),
   et, si fourni, un run moteur Paris entier (`--paris-run`).
2. Entrées contre internes : a priori arrivant aux entrées observées (bilans de bordure du run
   secteur : réserve + origine) contre M observé ; AON aux mêmes arêtes ; séries internes.
3. Catégories de véhicules présentes dans la demande (colonnes `classe`, `source`).
4. Trajets traversants : part des véhicules-km des arêtes notées du secteur par classe de trajet
   (interne / échange / traversant, origine et destination rapportées aux arêtes du secteur
   simulé), et part des trajets touchant une porte, contre les parts publiées (sources citées
   dans le rapport S3_deficit_v1).
Gradient spatial : ratio AON par quartile de distance au centre (médiane des nœuds).

Approximation : en AON, un trajet charge son chemin dans son heure de départ.

Usage (depuis pipeline/) :
    uv run python ../tools/s3_deficit.py --run ../results/sim/S2_go/edges_hourly.parquet \
        --paris-run ../results/sim/S3_paris_diag/edges_hourly.parquet \
        --out ../results/calibration/S3_deficit_v1.json
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from pipeline import calib_report as cr
from pipeline import demand_provisional as dp
from pipeline import go_secteur as gs
from pipeline import splits_guard

POINTE = list(cr.POINTE)
SECTEUR_SIMULE = cr.PROC / "secteur_magenta_simule_v1.parquet"
SECTEUR_SCORE = cr.PROC / "secteur_magenta_score_v1.parquet"
BORDURE = cr.PROC / "bordure_magenta_v2.parquet"
CLASSES = ("interne", "echange", "traversant")
# Part des trajets voiture touchant Paris qui sont des échanges avec la banlieue : 73 %
# (docs/CALAGE_RESEARCH.md, tableau EGT/Omnil, calcul fait par le rapport). Hypothèse : appliquée
# aux trajets touchant une porte de la demande (transit banlieue-banlieue inclus dans les deux).
PART_PORTE_EGT = 0.73


# ----------------------------------------------------------------------------- fonctions pures


def ratio_somme(m: pl.DataFrame, c: pl.DataFrame) -> dict:
    """Σ M / Σ C sur les couples (iu_ac, hour) présents des deux côtés.

    m : colonnes iu_ac, hour, m ; c : colonnes iu_ac, hour, c."""
    j = m.join(c, on=["iu_ac", "hour"], how="inner").filter(pl.col("c").is_not_null())
    if j.height == 0:
        return {"ratio": None, "sm": 0.0, "sc": 0.0, "n": 0, "series": 0}
    sm, sc = float(j["m"].sum()), float(j["c"].sum())
    return {
        "ratio": sm / sc if sc > 0 else None,
        "sm": sm,
        "sc": sc,
        "n": j.height,
        "series": j["iu_ac"].n_unique(),
    }


def mediane_mc(m: pl.DataFrame, c: pl.DataFrame) -> float | None:
    """Médiane par série du rapport (moyenne M) / (moyenne C) sur les heures communes."""
    j = m.join(c, on=["iu_ac", "hour"], how="inner")
    if j.height == 0:
        return None
    s = j.group_by("iu_ac").agg(mc=pl.col("m").mean() / pl.col("c").mean())
    return float(s["mc"].median())


def classe_trajet(o_in: np.ndarray, d_in: np.ndarray) -> np.ndarray:
    """0 = interne (O et D dans le secteur), 1 = échange (une seule extrémité), 2 = traversant."""
    o_in, d_in = np.asarray(o_in, bool), np.asarray(d_in, bool)
    return np.where(o_in & d_in, 0, np.where(o_in | d_in, 1, 2)).astype(np.int8)


def decomposition_log(facteurs: dict[str, float]) -> dict[str, float]:
    """Parts de chaque facteur multiplicatif dans le log du produit (somme = 1).

    Un facteur > 1 a une part négative (il réduit le déficit)."""
    logs = {k: math.log(v) for k, v in facteurs.items()}
    tot = sum(logs.values())
    if tot == 0:
        return dict.fromkeys(logs, 0.0)
    return {k: v / tot for k, v in logs.items()}


def series_m(load_eh: pl.DataFrame, ser: pl.DataFrame) -> pl.DataFrame:
    """M par (série, heure) = moyenne simple des arêtes de la série (définition du GO)."""
    return (
        ser.join(load_eh, on="edge_id")
        .group_by("iu_ac", "hour")
        .agg(m=pl.col("load").mean())
        .sort("iu_ac", "hour")
    )


# ----------------------------------------------------------------------------- lecture


def _stations_paris() -> pl.DataFrame:
    """(iu_ac, edge_id) des stations de calage de la demande (représentants K3, sans jumelles)."""
    use, gardees, _ = dp.stations_demande(pl.read_parquet(cr.SENSORS), cr.K3_PAIRES)
    return (
        use.filter(pl.col("edge_id").is_not_null() & pl.col("iu_ac").is_in(gardees))
        .select(pl.col("iu_ac").cast(pl.Int64), pl.col("edge_id").cast(pl.Int64))
        .unique()
    )


def _series_secteur(exclure: set[int]) -> pl.DataFrame:
    se = cr.station_edges(pl.read_parquet(cr.SENSORS))
    se, _ = cr.sans_jumelles(se, cr.K3_PAIRES)
    ser = gs.series_secteur(se, cr.lire_secteur(SECTEUR_SCORE))
    return ser.filter(~pl.col("iu_ac").is_in(sorted(exclure)))


def _obs(ids: list[int], days) -> pl.DataFrame:
    od = gs.obs_jours(cr.COUNTS, ids, days, POINTE)
    return gs.obs_moyenne(od).select("iu_ac", "hour", "c")


def _run_m(run: Path, ser: pl.DataFrame) -> pl.DataFrame:
    sim = pl.read_parquet(run, columns=["edge_id", "hour", "seed", "flow_veh"]).filter(
        pl.col("hour").is_in(POINTE)
    )
    ms = gs.sim_series(sim, ser)
    return ms.group_by("iu_ac", "hour").agg(m=pl.col("m").mean())


def melange_contrefactuel(
    m_porte: float, m_interne: float, part_porte: float, part_cible: float
) -> float:
    """Charge d'une série si la part des trajets touchant une porte passait de `part_porte` à
    `part_cible`, à nombre total de trajets constant (pondération par classe)."""
    return m_porte * part_cible / part_porte + m_interne * (1 - part_cible) / (1 - part_porte)


def aon(trips: pl.DataFrame, edges: pl.DataFrame, sect: set[int]) -> pl.DataFrame:
    """Charges AON par (edge_id, hour, classe, porte) des trajets partant aux heures de pointe."""
    g = dp.Graph(edges)
    n_e = int(edges["edge_id"].max()) + 1
    t = trips.with_columns(hour=(pl.col("depart_s") // 3600).cast(pl.Int64)).filter(
        pl.col("hour").is_in(POINTE)
    )
    cl = classe_trajet(
        t["origin_edge"].is_in(sorted(sect)).to_numpy(),
        t["destination_edge"].is_in(sorted(sect)).to_numpy(),
    )
    t = t.with_columns(
        classe=pl.Series(cl),
        porte=pl.col("origin_zone").str.starts_with("P") | pl.col("dest_zone").str.starts_with("P"),
    )
    frames = []
    for (h, k, p), grp in t.group_by("hour", "classe", "porte"):
        o = g.idx(grp["origin"].to_numpy())
        d = g.idx(grp["destination"].to_numpy())
        load, lost = g.load(o, d, np.ones(len(o)), n_e)
        nz = np.nonzero(load)[0]
        frames.append(
            pl.DataFrame(
                {
                    "edge_id": nz.astype(np.int64),
                    "hour": np.full(len(nz), int(h), np.int64),
                    "classe": np.full(len(nz), CLASSES[int(k)]),
                    "porte": np.full(len(nz), bool(p)),
                    "load": load[nz],
                }
            )
        )
        if lost:
            raise ValueError(f"{lost} trajets non routables (heure {h}, classe {k})")
    return pl.concat(frames)


def _distance_centre(st: pl.DataFrame, edges: pl.DataFrame, nodes: pl.DataFrame) -> pl.DataFrame:
    cx, cy = float(nodes["x"].median()), float(nodes["y"].median())
    e = edges.select(pl.col("edge_id").cast(pl.Int64), "u").join(
        nodes.select(pl.col("node_id").alias("u"), "x", "y"), on="u"
    )
    return (
        st.join(e, on="edge_id")
        .group_by("iu_ac")
        .agg(x=pl.col("x").mean(), y=pl.col("y").mean())
        .with_columns(dist_km=((pl.col("x") - cx) ** 2 + (pl.col("y") - cy) ** 2).sqrt() / 1000)
        .select("iu_ac", "dist_km")
    )


# ----------------------------------------------------------------------------- principal


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", type=Path, required=True, help="run secteur (S2_go)")
    ap.add_argument("--paris-run", type=Path, default=None, help="run moteur Paris entier")
    ap.add_argument("--trips", type=Path, default=cr.TRIPS)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)

    days = sorted(cr.restrict_days(dp.jours_retenus(2025)))
    scope = splits_guard.calage_scope()
    assert scope is not None and set(days) <= scope[0]
    exclure = {1308, 6743}  # ADR-010 p.16 : 27 séries notées
    ser28 = _series_secteur(set())
    ser = ser28.filter(~pl.col("iu_ac").is_in(sorted(exclure)))
    ids_sect = sorted(ser["iu_ac"].unique().to_list())
    st = _stations_paris()
    assert set(st["iu_ac"].to_list()) <= scope[1]
    ids_paris = sorted(st["iu_ac"].unique().to_list())
    c_paris = _obs(sorted(set(ids_paris) | set(ser28["iu_ac"].to_list())), days)

    edges = pl.read_parquet(cr.NETWORK)
    nodes = pl.read_parquet(cr.PROC / "network_nodes.parquet", columns=["node_id", "x", "y"])
    trips = pl.read_parquet(a.trips)
    sect = set(cr.lire_secteur(SECTEUR_SIMULE))
    score = cr.lire_secteur(SECTEUR_SCORE)

    # 3. catégories présentes dans la demande
    cat = trips.group_by("classe", "source").agg(n=pl.len()).sort("n", descending=True)
    tp = trips.filter((pl.col("depart_s") // 3600).is_in(POINTE))
    porte_pointe = tp.select(
        (pl.col("origin_zone").str.starts_with("P") | pl.col("dest_zone").str.starts_with("P"))
        .mean()
        .alias("p")
    )["p"][0]
    porte = trips.select(
        (pl.col("origin_zone").str.starts_with("P") | pl.col("dest_zone").str.starts_with("P"))
        .mean()
        .alias("p")
    )["p"][0]

    # 1. AON
    ld = aon(trips, edges, sect)
    ld_tot = ld.group_by("edge_id", "hour").agg(load=pl.col("load").sum())
    m_aon_paris = series_m(ld_tot, st)
    m_aon_sect = series_m(ld_tot, ser)
    r = {
        "aon_paris": ratio_somme(m_aon_paris, c_paris),
        "aon_paris_hors_secteur": ratio_somme(
            m_aon_paris.filter(~pl.col("iu_ac").is_in(ids_sect)), c_paris
        ),
        "aon_secteur": ratio_somme(m_aon_sect, c_paris),
    }
    m_run = _run_m(a.run, ser)
    m_run28 = _run_m(a.run, ser28)
    r["moteur_secteur"] = ratio_somme(m_run, c_paris)
    r["moteur_secteur_28_series"] = ratio_somme(m_run28, c_paris)
    med = {
        "moteur_secteur_28": mediane_mc(m_run28, c_paris),
        "moteur_secteur_27": mediane_mc(m_run, c_paris),
        "aon_secteur": mediane_mc(m_aon_sect, c_paris),
        "aon_paris": mediane_mc(m_aon_paris, c_paris),
    }
    if a.paris_run is not None and a.paris_run.exists():
        sim = pl.read_parquet(a.paris_run, columns=["edge_id", "hour", "seed", "flow_veh"])
        sim = sim.filter(pl.col("hour").is_in(POINTE))
        mp = (
            st.join(sim.with_columns(pl.col("edge_id").cast(pl.Int64)), on="edge_id")
            .group_by("iu_ac", "hour", "seed")
            .agg(m=pl.col("flow_veh").cast(pl.Float64).mean())
            .group_by("iu_ac", "hour")
            .agg(m=pl.col("m").mean())
        )
        r["moteur_paris"] = ratio_somme(mp, c_paris)
        r["moteur_paris_hors_secteur"] = ratio_somme(
            mp.filter(~pl.col("iu_ac").is_in(ids_sect)), c_paris
        )
        r["moteur_paris_secteur"] = ratio_somme(_run_m(a.paris_run, ser), c_paris)
        med["moteur_paris"] = mediane_mc(mp, c_paris)
        med["moteur_paris_secteur"] = mediane_mc(_run_m(a.paris_run, ser), c_paris)

    # gradient spatial (AON) par quartile de distance au centre
    dist = _distance_centre(st, edges, nodes)
    q = [float(x) for x in np.quantile(dist["dist_km"].to_numpy(), [0.25, 0.5, 0.75])]
    dsect = _distance_centre(ser.select("iu_ac", "edge_id"), edges, nodes)
    grad = []
    bornes = [0.0, *q, 1e9]
    for lo, hi in itertools.pairwise(bornes):
        ids = dist.filter((pl.col("dist_km") >= lo) & (pl.col("dist_km") < hi))["iu_ac"].to_list()
        rr = ratio_somme(m_aon_paris.filter(pl.col("iu_ac").is_in(ids)), c_paris)
        grad.append({"dist_km": [lo, min(hi, 99.0)], **rr})

    # 2. entrées observées contre internes
    bil = []
    for f in sorted(a.run.parent.glob("bordure_s*.csv")):
        b = pl.read_csv(f).filter(pl.col("hour").is_in(POINTE) & (pl.col("source") == "observe"))
        bil.append(
            {
                "m_obs": float(b["m_obs_vph"].sum()),
                "a_priori": float(b["reserve"].sum() + b["origine"].sum()),
            }
        )
    ent_obs = pl.read_parquet(BORDURE).filter(pl.col("hour").is_in(POINTE))
    ent_edges = sorted(ent_obs["edge_id"].unique().to_list())
    aon_ent = float(ld_tot.filter(pl.col("edge_id").is_in(ent_edges))["load"].sum())
    entrees = {
        "aretes_observees": ent_edges,
        "moteur_apriori_sur_obs": float(
            np.mean([x["a_priori"] / x["m_obs"] for x in bil]) if bil else float("nan")
        ),
        "aon_sur_obs": aon_ent / float(ent_obs["q_obs_vph"].sum()),
        "q_obs_pointe": float(ent_obs["q_obs_vph"].sum()),
        "aon_pointe": aon_ent,
    }

    # 4. trajets traversants : véh-km sur les arêtes notées du secteur, par classe
    lg = edges.select(pl.col("edge_id").cast(pl.Int64), "length_m")
    vk = (
        ld.filter(pl.col("edge_id").is_in(score))
        .join(lg, on="edge_id")
        .group_by("classe")
        .agg(vkm=(pl.col("load") * pl.col("length_m")).sum() / 1000)
    )
    tot = float(vk["vkm"].sum())
    parts_vkm = {k: float(v) / tot for k, v in zip(vk["classe"], vk["vkm"], strict=True)}
    m_cls = (
        ser.join(ld.group_by("edge_id", "hour", "classe").agg(pl.col("load").sum()), on="edge_id")
        .group_by("iu_ac", "hour", "classe")
        .agg(m=pl.col("load").mean())
        .group_by("classe")
        .agg(m=pl.col("m").sum())
    )
    tm = float(m_cls["m"].sum())
    parts_series = {k: float(v) / tm for k, v in zip(m_cls["classe"], m_cls["m"], strict=True)}

    # décomposition multiplicative (pointe agrégée, 27 séries)
    rp = r["aon_paris"]["ratio"]
    fact = {
        "niveau_paris_aon": rp,
        "frontiere_secteur_sur_paris": entrees["aon_sur_obs"] / rp,
        "interieur_sur_frontiere_aon": r["aon_secteur"]["ratio"] / entrees["aon_sur_obs"],
        "moteur_et_bordure_sur_aon": r["moteur_secteur"]["ratio"] / r["aon_secteur"]["ratio"],
    }

    # (b) contrefactuel sourcé : part des trajets touchant une porte ramenée à la part publiée
    # (73 % d'échanges avec la banlieue, docs/CALAGE_RESEARCH.md, EGT) ; total de trajets constant
    def _m(ld_, st_, porte):
        return series_m(
            ld_.filter(pl.col("porte") == porte)
            .group_by("edge_id", "hour")
            .agg(pl.col("load").sum()),
            st_,
        ).rename({"m": "mp" if porte else "mi"})

    def _contrefactuel(ld_):
        cf = {}
        for nom, st_ in (("paris", st), ("secteur", ser)):
            mm = _m(ld_, st_, True).join(
                _m(ld_, st_, False), on=["iu_ac", "hour"], how="full", coalesce=True
            )
            mm = mm.with_columns(pl.col("mp", "mi").fill_null(0.0)).with_columns(
                m=melange_contrefactuel(
                    pl.col("mp"), pl.col("mi"), float(porte_pointe), PART_PORTE_EGT
                )
            )
            cf[nom] = ratio_somme(mm.select("iu_ac", "hour", "m"), c_paris)
        return {
            "part_porte_demande_pointe": float(porte_pointe),
            "part_porte_cible": PART_PORTE_EGT,
            "ratio_paris": cf["paris"]["ratio"],
            "ratio_secteur": cf["secteur"]["ratio"],
            "secteur_sur_paris": cf["secteur"]["ratio"] / cf["paris"]["ratio"],
        }

    contrefactuel = _contrefactuel(ld)

    # (c) sensibilité de l'itinéraire : AON au plus court en LONGUEUR (vitesse uniforme)
    ld_len = aon(trips, edges.with_columns(maxspeed_kmh=pl.lit(30.0)), sect)
    lt = ld_len.group_by("edge_id", "hour").agg(load=pl.col("load").sum())
    sens_long = {
        "aon_paris": ratio_somme(series_m(lt, st), c_paris)["ratio"],
        "aon_secteur": ratio_somme(series_m(lt, ser), c_paris)["ratio"],
        "aon_entrees_sur_obs": float(lt.filter(pl.col("edge_id").is_in(ent_edges))["load"].sum())
        / float(ent_obs["q_obs_vph"].sum()),
        "contrefactuel_part_porte": _contrefactuel(ld_len),
    }

    out = {
        "jours_calage": len(days),
        "series_secteur": ids_sect,
        "stations_paris": len(ids_paris),
        "splits_sha256": splits_guard.splits_hash(),
        "trips_sha256": cr._sha256(a.trips, None),
        "run_sha256": cr._sha256(a.run, None),
        "paris_run_sha256": cr._sha256(a.paris_run, None)
        if a.paris_run is not None and a.paris_run.exists()
        else None,
        "ratios_somme_pointe": r,
        "medianes_mc": med,
        "gradient_distance_centre_aon": grad,
        "distance_centre_secteur_km": float(dsect["dist_km"].median()),
        "entrees_observees": entrees,
        "categories_demande": cat.to_dicts(),
        "part_trajets_touchant_porte": float(porte),
        "parts_vkm_aretes_notees_aon": parts_vkm,
        "parts_m_series_aon": parts_series,
        "contrefactuel_part_porte": contrefactuel,
        "sensibilite_itineraire_longueur": sens_long,
        "facteurs": fact,
        "parts_log": decomposition_log(fact),
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: out[k] for k in out if k not in ("series_secteur",)}, indent=1))


if __name__ == "__main__":
    main()
