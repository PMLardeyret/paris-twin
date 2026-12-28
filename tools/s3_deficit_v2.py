"""Déficit du secteur, v2 (refus du validator sur S3_deficit_v1) : B3 et (a) ; sans verdict.

B3 : suit, dans le run secteur S2_go, le débit des 6 entrées observées jusqu'aux 7 séries situées
à ≤ 3 arêtes en aval (524, 525, 556, 1324, 1325, 1341, 1558). Pour chaque série :
- chemin le plus court (en arêtes) depuis l'entrée observée la plus proche, dans le secteur simulé ;
- M (moyenne des graines et des heures de pointe) et charge AON a priori le long du chemin ;
- à chaque nœud : Σ entrant, Σ sortant (conservation), part qui continue sur le chemin, et
  première sortie hors chemin (où « tournent » les véhicules) ;
- C de l'entrée (bordure v2) contre C de la série (jours de calage) : part de C que l'entrée
  observée peut expliquer ;
- appariement : nom OSM des arêtes de la série contre libellé de la station, Hausdorff.
(a) : composition du trafic, données ouvertes déjà présentes (`data/raw/compositions`, licence
INCERTAINE dans data/SOURCES.md : chiffres agrégés seulement), 2022, heures de pointe, sites
intra-muros et Maréchaux : part des voitures particulières par site.

Usage (depuis pipeline/) :
    uv run python ../tools/s3_deficit_v2.py --run ../results/sim/S2_go/edges_hourly.parquet \
        --out ../results/calibration/S3_deficit_v2.json
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from collections import deque
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

import itertools

from pipeline import calib_report as cr
from pipeline import demand_provisional as dp
from pipeline import splits_guard

_spec = importlib.util.spec_from_file_location("s3d", ROOT / "tools" / "s3_deficit.py")
s3d = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s3d)

POINTE = list(cr.POINTE)
SERIES_B3 = [524, 525, 556, 1324, 1325, 1341, 1558]
COMPOSITIONS = ROOT / "data" / "raw" / "compositions" / "compositions-du-trafic.csv"
HEURES_COMPO = ("08h-09h", "09h-10h", "17h-18h", "18h-19h", "19h-20h")
MOTORISES = (
    "Véhicules Particuliers",
    "Véhicules Utilitaires",
    "Taxis",
    "Deux roues-motorisés",
    "Poids lourds",
    "Bus",
    "Cars",
)


# ----------------------------------------------------------------------------- fonctions pures


def chemin_aval(
    aretes: list[tuple[int, int, int]], depart: list[int], cibles: set[int]
) -> list[int] | None:
    """Plus court chemin (en arêtes) d'une arête de `depart` à une arête de `cibles`.

    aretes : (edge_id, u, v) ; successeur de e = f avec u(f) = v(e). Retourne la liste
    [entrée, ..., cible] ou None."""
    v = {e: vv for e, _, vv in aretes}
    par_u: dict[int, list[int]] = {}
    for e, u, _ in aretes:
        par_u.setdefault(u, []).append(e)
    pred: dict[int, int | None] = {e: None for e in depart if e in v}
    q = deque(sorted(pred))
    while q:
        e = q.popleft()
        if e in cibles:
            out = [e]
            while pred[out[-1]] is not None:
                out.append(pred[out[-1]])
            return out[::-1]
        for f in sorted(par_u.get(v[e], [])):
            if f not in pred:
                pred[f] = e
                q.append(f)
    return None


def bilan_noeud(flux: dict[int, float], entrants: list[int], sortants: list[int]) -> dict:
    """Σ entrant, Σ sortant et écart relatif à un nœud (flux par arête ; absent = 0)."""
    si = float(sum(flux.get(e, 0.0) for e in entrants))
    so = float(sum(flux.get(e, 0.0) for e in sortants))
    return {"entrant": si, "sortant": so, "ecart": (so - si) / si if si > 0 else None}


def part_vp(df: pl.DataFrame) -> pl.DataFrame:
    """Part des voitures particulières parmi les motorisés, par site (colonnes site, categorie, n)."""
    tot = (
        df.filter(pl.col("categorie").is_in(MOTORISES)).group_by("site").agg(tot=pl.col("n").sum())
    )
    vp = (
        df.filter(pl.col("categorie") == "Véhicules Particuliers")
        .group_by("site")
        .agg(vp=pl.col("n").sum())
    )
    return tot.join(vp, on="site").with_columns(part_vp=pl.col("vp") / pl.col("tot")).sort("site")


def shapley2(g: float, b: float, c: float, bc: float) -> dict:
    """Parts de Shapley de deux contrefactuels b et c dans l'écart log g (g < 0).

    b, c, bc : écart log restant avec b seul, c seul, b et c ensemble."""
    gb, gc, gbc = g - b, g - c, g - bc  # écart comblé (négatif si g < 0)
    sb = 0.5 * (gb + (gbc - gc))
    sc = 0.5 * (gc + (gbc - gb))
    return {"b": sb / g, "c": sc / g, "residu": 1 - (sb + sc) / g}


def poids_echange(part_dem: float, part_cible: float) -> tuple[float, float]:
    """Poids (échange, interne) qui portent la part d'échanges des trajets non traversants de
    `part_dem` à `part_cible`, à nombre de trajets non traversants constant."""
    return part_cible / part_dem, (1 - part_cible) / (1 - part_dem)


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp_, dl = p2 - p1, np.radians(np.asarray(lon2) - np.asarray(lon1))
    a = np.sin(dp_ / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * r * np.arcsin(np.sqrt(a))


# ----------------------------------------------------------------------------- (b) et (c)


def contrefactuels(days) -> dict:
    """(b) part d'échanges des trajets NON traversants (portes-portes exclus) ramenée à 73 %
    (EGT, docs/CALAGE_RESEARCH.md : trajets voiture touchant Paris, journée, transit exclu) ;
    (c) itinéraire au plus court en longueur ; Shapley. Pointe, 27 séries, AON."""
    trips = pl.read_parquet(cr.TRIPS)
    edges = pl.read_parquet(cr.NETWORK)
    sect = set(cr.lire_secteur(s3d.SECTEUR_SIMULE))
    zo = pl.col("origin_zone").str.starts_with("P")
    zd = pl.col("dest_zone").str.starts_with("P")
    trips = trips.with_columns(
        type=pl.when(zo & zd)
        .then(pl.lit("transit"))
        .when(zo | zd)
        .then(pl.lit("echange"))
        .otherwise(pl.lit("interne"))
    )
    pointe = trips.filter((pl.col("depart_s") // 3600).is_in(POINTE))
    parts = {
        "journee": trips["type"].value_counts(normalize=True).sort("type").to_dicts(),
        "pointe": pointe["type"].value_counts(normalize=True).sort("type").to_dicts(),
    }
    nt = pointe.filter(pl.col("type") != "transit")
    s_ech = float((nt["type"] == "echange").mean())
    w_e, w_i = poids_echange(s_ech, s3d.PART_PORTE_EGT)
    ser = s3d._series_secteur({1308, 6743})
    st = s3d._stations_paris()
    c = s3d._obs(sorted(set(st["iu_ac"].to_list()) | set(ser["iu_ac"].to_list())), days)

    def ratios(edges_, poids):
        tot = None
        for t, w in poids.items():
            sous = trips.filter(pl.col("type") == t)
            if sous.height == 0:  # la demande provisoire n'a aucun trajet porte-porte
                continue
            ld = s3d.aon(sous, edges_, sect)
            ld = ld.group_by("edge_id", "hour").agg(load=pl.col("load").sum() * w)
            tot = ld if tot is None else pl.concat([tot, ld])
        tot = tot.group_by("edge_id", "hour").agg(pl.col("load").sum())
        rp = s3d.ratio_somme(s3d.series_m(tot, st), c)["ratio"]
        rs = s3d.ratio_somme(s3d.series_m(tot, ser), c)["ratio"]
        return {"paris": rp, "secteur": rs, "secteur_sur_paris": rs / rp}

    base = {"transit": 1.0, "echange": 1.0, "interne": 1.0}
    mix = {"transit": 1.0, "echange": w_e, "interne": w_i}
    longueur = edges.with_columns(maxspeed_kmh=pl.lit(30.0))
    r = {
        "base": ratios(edges, base),
        "b": ratios(edges, mix),
        "c": ratios(longueur, base),
        "bc": ratios(longueur, mix),
    }
    lg = {k: float(np.log(v["secteur_sur_paris"])) for k, v in r.items()}
    return {
        "parts_types": parts,
        "part_echange_non_traversants_pointe": s_ech,
        "poids_echange_interne": [w_e, w_i],
        "ratios": r,
        "shapley": shapley2(lg["base"], lg["b"], lg["c"], lg["bc"]),
    }


# ----------------------------------------------------------------------------- B3


def b3(run: Path, days) -> dict:
    net = pl.read_parquet(cr.NETWORK, columns=["edge_id", "u", "v", "name", "highway", "lanes"])
    sect = cr.lire_secteur(s3d.SECTEUR_SIMULE)
    sub = net.filter(pl.col("edge_id").is_in(sect))
    aretes = [(int(e), int(u), int(v)) for e, u, v in sub.select("edge_id", "u", "v").iter_rows()]
    nom = dict(zip(net["edge_id"].to_list(), net["name"].to_list(), strict=True))
    v_of = {e: v for e, _, v in aretes}
    par_u, par_v = {}, {}
    for e, u, v in aretes:
        par_u.setdefault(u, []).append(e)
        par_v.setdefault(v, []).append(e)

    sim = (
        pl.read_parquet(run, columns=["edge_id", "hour", "seed", "flow_veh"])
        .filter(pl.col("hour").is_in(POINTE))
        .group_by("edge_id")
        .agg(
            m=pl.col("flow_veh").cast(pl.Float64).sum() / (len(POINTE) * pl.col("seed").n_unique())
        )
    )
    flux = dict(zip(sim["edge_id"].to_list(), sim["m"].to_list(), strict=True))

    bord = pl.read_parquet(s3d.BORDURE).filter(pl.col("hour").is_in(POINTE))
    c_ent = bord.group_by("edge_id", "iu_ac").agg(c=pl.col("q_obs_vph").mean())
    entrees = sorted(int(e) for e in c_ent["edge_id"].to_list())
    c_ent_d = dict(zip(c_ent["edge_id"].to_list(), c_ent["c"].to_list(), strict=True))
    st_ent = dict(zip(c_ent["edge_id"].to_list(), c_ent["iu_ac"].to_list(), strict=True))

    ser = s3d._series_secteur(set()).filter(pl.col("iu_ac").is_in(SERIES_B3))
    c_ser = s3d._obs(SERIES_B3, days).group_by("iu_ac").agg(c=pl.col("c").mean())
    c_ser_d = dict(zip(c_ser["iu_ac"].to_list(), c_ser["c"].to_list(), strict=True))
    sens = pl.read_parquet(cr.SENSORS).filter(pl.col("iu_ac").is_in(SERIES_B3) & pl.col("usable"))
    lib = dict(zip(sens["iu_ac"].to_list(), sens["libelle"].to_list(), strict=False))
    hd = sens.group_by("iu_ac").agg(h=pl.col("hausdorff_m").max())
    hd_d = dict(zip(hd["iu_ac"].to_list(), hd["h"].to_list(), strict=True))

    # a priori (AON) des mêmes arêtes, pour les rues parallèles
    trips = pl.read_parquet(cr.TRIPS)
    edges = pl.read_parquet(cr.NETWORK)
    ld = s3d.aon(trips, edges, set(sect))
    aon_e = ld.group_by("edge_id").agg(a=pl.col("load").sum() / len(POINTE))
    aon_d = dict(zip(aon_e["edge_id"].to_list(), aon_e["a"].to_list(), strict=True))

    out = []
    for i in SERIES_B3:
        ae = sorted(int(e) for e in ser.filter(pl.col("iu_ac") == i)["edge_id"].to_list())
        ch = chemin_aval(aretes, entrees, set(ae))
        rec = {
            "iu_ac": i,
            "libelle": lib.get(i),
            "hausdorff_m": hd_d.get(i),
            "aretes": ae,
            "noms_aretes": sorted({str(nom.get(e)) for e in ae}),
            "c_serie": c_ser_d.get(i),
            "m_serie": float(np.mean([flux.get(e, 0.0) for e in ae])),
            "aon_serie": float(np.mean([aon_d.get(e, 0.0) for e in ae])),
            "chemin": None,
        }
        if ch is not None:
            e0 = ch[0]
            etapes = []
            for a, b in itertools.pairwise(ch):
                node = v_of[a]
                sortants = par_u.get(node, [])
                bn = bilan_noeud(flux, par_v.get(node, []), sortants)
                hors = sorted(((flux.get(f, 0.0), f) for f in sortants if f != b), reverse=True)[:2]
                etapes.append(
                    {
                        "de": a,
                        "vers": b,
                        "nom_vers": nom.get(b),
                        "m_de": flux.get(a, 0.0),
                        "m_vers": flux.get(b, 0.0),
                        "aon_vers": aon_d.get(b, 0.0),
                        "part_continue": flux.get(b, 0.0) / flux[a] if flux.get(a) else None,
                        **bn,
                        "sorties_hors_chemin": [
                            {"edge_id": f, "nom": nom.get(f), "m": m, "aon": aon_d.get(f, 0.0)}
                            for m, f in hors
                        ],
                    }
                )
            rec["chemin"] = {
                "entree": e0,
                "station_entree": st_ent.get(e0),
                "nom_entree": nom.get(e0),
                "c_entree": c_ent_d.get(e0),
                "m_entree": flux.get(e0, 0.0),
                "aon_entree": aon_d.get(e0, 0.0),
                "longueur_aretes": len(ch) - 1,
                "c_entree_sur_c_serie": c_ent_d.get(e0) / c_ser_d[i] if c_ser_d.get(i) else None,
                "etapes": etapes,
            }
        out.append(rec)

    # conservation sur tout le secteur : nœuds intérieurs (toutes arêtes dans le secteur)
    ecarts = []
    for node in set(par_u) & set(par_v):
        bn = bilan_noeud(flux, par_v[node], par_u[node])
        if bn["entrant"] > 50:
            ecarts.append(bn["ecart"])
    return {
        "series": out,
        "conservation_noeuds": {
            "n": len(ecarts),
            "mediane_ecart": float(np.median(ecarts)),
            "p05_p95": [float(np.quantile(ecarts, 0.05)), float(np.quantile(ecarts, 0.95))],
        },
    }


# ----------------------------------------------------------------------------- (a)


def compositions() -> dict:
    c = pl.read_csv(COMPOSITIONS, separator=";", infer_schema_length=0).with_columns(
        n=pl.col("données").cast(pl.Float64),
        categorie=pl.col("catégories de véhicules"),
    )
    c = c.filter(
        (pl.col("année") == "2022-01-01")
        & pl.col("heure").is_in(HEURES_COMPO)
        & (pl.col("secteur") != "Boulevard Périphérique")
    )
    pv = part_vp(c).join(
        c.select("site", "arrondissement", "secteur").unique(subset="site"), on="site"
    )
    tot = float(pv["vp"].sum() / pv["tot"].sum())
    # distance des sites au centre des stations de calage du secteur (lat/lon des capteurs)
    sens = pl.read_parquet(cr.SENSORS, columns=["iu_ac", "lat", "lon", "usable"]).filter(
        pl.col("usable") & pl.col("lat").is_not_null()
    )
    ids = s3d._series_secteur({1308, 6743})["iu_ac"].unique().to_list()
    ss = sens.filter(pl.col("iu_ac").is_in(ids))
    la0, lo0 = float(ss["lat"].median()), float(ss["lon"].median())
    xy = pl.col("coordonnées").str.split(",")
    ll = c.select(
        "site",
        latitude=xy.list.get(0).str.strip_chars().cast(pl.Float64),
        longitude=xy.list.get(1).str.strip_chars().cast(pl.Float64),
    ).unique(subset="site")
    ll = ll.with_columns(
        dist_secteur_km=pl.Series(
            haversine_km(la0, lo0, ll["latitude"].to_numpy(), ll["longitude"].to_numpy())
        )
    )
    pv = pv.join(ll.select("site", "dist_secteur_km"), on="site").sort("dist_secteur_km")
    proches = pv.head(4)
    sans2rm = part_vp(c.filter(pl.col("categorie") != "Deux roues-motorisés"))
    return {
        "annee": 2022,
        "heures": list(HEURES_COMPO),
        "sites": pv.to_dicts(),
        "part_vp_ensemble": tot,
        "centre_secteur_latlon": [la0, lo0],
        "sites_proches": proches["site"].to_list(),
        "part_vp_sites_proches": float(proches["vp"].sum() / proches["tot"].sum()),
        "facteur_a_sites_proches": float(proches["vp"].sum() / proches["tot"].sum()) / tot,
        "part_vp_min_max": [float(pv["part_vp"].min()), float(pv["part_vp"].max())],
        "part_vp_sans_2rm_min_max": [
            float(sans2rm["part_vp"].min()),
            float(sans2rm["part_vp"].max()),
        ],
        "part_vp_sans_2rm_ensemble": float(sans2rm["vp"].sum() / sans2rm["tot"].sum()),
    }


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    days = sorted(cr.restrict_days(dp.jours_retenus(2025)))
    scope = splits_guard.calage_scope()
    assert scope is not None and set(days) <= scope[0]
    assert set(SERIES_B3) <= scope[1]
    out = {
        "run_sha256": cr._sha256(a.run, None),
        "splits_sha256": splits_guard.splits_hash(),
        "b3": b3(a.run, days),
        "compositions": compositions(),
        "contrefactuels": contrefactuels(days),
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
