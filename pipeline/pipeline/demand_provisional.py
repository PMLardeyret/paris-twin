"""Demande PROVISOIRE (V1.6) -> demand/provisional.parquet.

Étiquette (décision PM F2) : « trafic total (MOBPRO × facteur) », pas « navetteurs » : après le facteur
d'échelle unique, la couche représente le trafic total observé ; MOBPRO ne donne que la structure.
Le texte de la métadonnée Parquet `avertissement` garde l'ancienne formulation : la changer
modifierait le hash du parquet livré.

Usage : uv run python -m pipeline.demand_provisional [--seed 20261118]

Méthode (détails et limites : docs/reports/V1.6_demande_v1.md) :
1. zones = 20 arrondissements (polygones OSM ref:INSEE 751xx) + 39 portes ;
2. marges MOBPRO RP2023 (voiture, TRANS=5), domicile-travail, aller + retour = 2 trajets/jour (structure) ;
3. temps à vide entre zones = Dijkstra sur longueur / vitesse libre, graphe restreint à
   statut_connexite in (scc, acces_porte_entrant, acces_porte_sortant) ;
4. modèle gravitaire doublement contraint, f(t) = exp(-beta t), beta calé sur le temps moyen des
   navettes internes MOBPRO ; IPF ; portes : marges réparties sur la capacité (voies) des accès ;
5. profil horaire = comptages permanents 2025, mardi-jeudi hors fériés et vacances (zone C) ;
6. UN facteur d'échelle = somme observée / somme affectée sur les arcs `usable` (affectation tout-ou-rien
   à vide) ; une série par groupe K3 (`sensor_edges_v4`), sans les jumelles des tenues ;
7. trajets individuels : arrondi stochastique par cellule (graine), nœuds tirés selon le poids.

Tout est PROVISOIRE : étiqueté en colonne `statut` et en métadonnée Parquet.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import polars as pl
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from pipeline.splits_guard import (
    calage_scope,
    check_artifact,
    jumelles_tenues,
    provenance,
    restrict_days,
    restrict_stations,
)

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
PBF = ROOT / "data" / "raw" / "osm" / "ile-de-france-latest.osm.pbf"
MOBPRO = ROOT / "data" / "raw" / "mobpro" / "RP2023_mobpro.parquet"
OUT = ROOT / "demand" / "provisional.parquet"
ARR_CACHE = PROC / "interim" / "arrondissements_l93.json"
STATS = PROC / "demand_provisional_stats.json"
# une série dupliquée = une seule mesure sur l'arc du représentant (CLAUDE.md, ADR-002) : base v3
SENSORS_NOM = "sensor_edges_v4.parquet"  # v4 : K3 + K3_court (V-B1, ADR-010 p.16)
PAIRES_NOM = "doublons_k3_paires_v4.parquet"

SEED = 20261118  # choix de travail : date de la tâche
LABEL = "provisoire"
SOURCE = "provisoire_mobpro_gravitaire_v1"
CLASSE = "car"
ANNEE = 2025
TRIPS_PER_WORKER = 2  # aller + retour (choix de travail)
K_SAMPLE = 20  # noeuds tirés par zone pour les temps inter-zones (choix de travail)
ASSIGN_FRACTION = 0.25  # part des trajets affectés pour estimer les charges (choix de travail)
NO_ROAD_CLASSES = ("motorway", "motorway_link", "trunk", "trunk_link")
OK_STATUS = ("scc", "acces_porte_entrant", "acces_porte_sortant")

# Vacances scolaires zone C (Paris), dates locales, fin exclue (jour de reprise).
# Source : data.education.gouv.fr, jeu fr-en-calendrier-scolaire (interrogé le 2026-11-18, dates UTC
# converties en dates locales). Pont de l'Ascension inclus.
VACANCES = [
    ("2024-12-21", "2025-01-06"),
    ("2025-02-15", "2025-03-03"),
    ("2025-04-12", "2025-04-28"),
    ("2025-05-29", "2025-06-02"),
    ("2025-07-05", "2025-09-01"),
    ("2025-10-18", "2025-11-03"),
    ("2025-12-20", "2026-01-05"),
]


def easter(year: int) -> dt.date:
    """Dimanche de Pâques (algorithme grégorien anonyme)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    el = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * el) // 451
    month = (h + el - 7 * m + 114) // 31
    day = (h + el - 7 * m + 114) % 31 + 1
    return dt.date(year, month, day)


def jours_feries(year: int) -> set[dt.date]:
    p = easter(year)
    fixes = [(1, 1), (5, 1), (5, 8), (7, 14), (8, 15), (11, 1), (11, 11), (12, 25)]
    s = {dt.date(year, m, d) for m, d in fixes}
    s |= {p + dt.timedelta(days=n) for n in (1, 39, 50)}  # lundi de Pâques, Ascension, Pentecôte
    return s


def jours_retenus(year: int = ANNEE) -> list[dt.date]:
    """Mardis, mercredis, jeudis de l'année, hors fériés et vacances scolaires."""
    vac = [(dt.date.fromisoformat(a), dt.date.fromisoformat(b)) for a, b in VACANCES]
    fer = jours_feries(year)
    d, out = dt.date(year, 1, 1), []
    while d.year == year:
        if d.weekday() in (1, 2, 3) and d not in fer and not any(a <= d < b for a, b in vac):
            out.append(d)
        d += dt.timedelta(days=1)
    return out


# ----------------------------------------------------------------------------- zones


def read_arrondissements(pbf: Path = PBF, cache: Path = ARR_CACHE) -> dict[int, object]:
    """Polygones des 20 arrondissements en Lambert-93 (cache JSON WKT)."""
    import shapely.wkt

    if cache.exists():
        d = json.loads(cache.read_text(encoding="utf-8"))
        return {int(k): shapely.wkt.loads(v) for k, v in d.items()}
    import osmium
    import shapely.wkb
    from pyproj import Transformer
    from shapely.ops import transform, unary_union

    tags = [("ref:INSEE", str(75100 + a)) for a in range(1, 21)]
    fac = osmium.geom.WKBFactory()
    polys: dict[int, list] = {a: [] for a in range(1, 21)}
    proc = osmium.FileProcessor(str(pbf), osmium.osm.RELATION | osmium.osm.NODE | osmium.osm.WAY)
    proc = proc.with_areas(osmium.filter.TagFilter(*tags)).with_filter(
        osmium.filter.EmptyTagFilter().enable_for(osmium.osm.NODE)
    )
    for o in proc:
        if o.is_area() and o.tags.get("boundary") == "administrative" and not o.from_way():
            code = int(o.tags.get("ref:INSEE", "0")) - 75100
            if code in polys:
                polys[code].append(shapely.wkb.loads(fac.create_multipolygon(o), hex=True))
    miss = [a for a, p in polys.items() if not p]
    if miss:
        raise RuntimeError(f"arrondissements introuvables dans l'extrait OSM : {miss}")
    tr = Transformer.from_crs(4326, 2154, always_xy=True).transform
    res = {a: transform(tr, unary_union(p)) for a, p in polys.items()}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({str(k): v.wkt for k, v in res.items()}), encoding="utf-8")
    return res


def build_zones(nodes: pl.DataFrame, edges: pl.DataFrame, portes: pl.DataFrame, arr: dict):
    """Table des points de placement : zone_id, role (orig/dest), node_id, edge_id, weight.

    Seules les arêtes de statut OK_STATUS sont utilisées. Arrondissement : arêtes `scc` dont le
    milieu (u, v) est dans le polygone, hors autoroutes/périphérique. Porte : arêtes sortant
    des noeuds de la porte (entrant ou scc) en origine, arrivant aux noeuds (sortant ou scc) en destination, si entree_ok / sortie_ok.
    """
    import shapely

    nx = dict(
        zip(nodes["node_id"].to_list(), zip(nodes["x"], nodes["y"], strict=True), strict=True)
    )
    rows = []
    e = edges.filter(
        (pl.col("statut_connexite") == "scc")
        & ~pl.col("highway").is_in(NO_ROAD_CLASSES)
        & ~pl.col("peripherique")
    )
    mx = np.array([(nx[u][0] + nx[v][0]) / 2 for u, v in zip(e["u"], e["v"], strict=True)])
    my = np.array([(nx[u][1] + nx[v][1]) / 2 for u, v in zip(e["u"], e["v"], strict=True)])
    assigned = np.zeros(len(e), dtype=bool)
    for a in range(1, 21):
        inside = shapely.contains_xy(arr[a], mx, my) & ~assigned
        assigned |= inside
        sub = e.filter(pl.Series(inside))
        w = (sub["length_m"] * sub["lanes"]).to_numpy()
        for r_, wi in zip(sub.iter_rows(named=True), w, strict=True):
            rows.append((f"A{a:02d}", "orig", r_["u"], r_["edge_id"], float(wi)))
            rows.append((f"A{a:02d}", "dest", r_["v"], r_["edge_id"], float(wi)))
    for p in portes.iter_rows(named=True):
        ids = set(p["node_ids"])
        zid = f"P{p['porte_id']:02d}"
        if p["entree_ok"]:
            ent = edges.filter(
                pl.col("u").is_in(list(ids))
                & pl.col("statut_connexite").is_in(["scc", "acces_porte_entrant"])
            )
            for r_ in ent.iter_rows(named=True):
                rows.append((zid, "orig", r_["u"], r_["edge_id"], float(r_["lanes"])))
        if p["sortie_ok"]:
            sor = edges.filter(
                pl.col("v").is_in(list(ids))
                & pl.col("statut_connexite").is_in(["scc", "acces_porte_sortant"])
            )
            for r_ in sor.iter_rows(named=True):
                rows.append((zid, "dest", r_["v"], r_["edge_id"], float(r_["lanes"])))
    return pl.DataFrame(
        rows,
        schema={
            "zone_id": pl.String,
            "role": pl.String,
            "node_id": pl.Int64,
            "edge_id": pl.Int32,
            "weight": pl.Float64,
        },
        orient="row",
    )


# ----------------------------------------------------------------------------- MOBPRO


def mobpro_flows(path: Path = MOBPRO) -> dict:
    """Navettes voiture (TRANS=5), pondérées IPONDI.

    Retourne `internal` (20x20, résidence -> travail), `ext_in[j]` (résident hors Paris travaillant
    dans l'arrondissement j) et `out[i]` (résident de l'arrondissement i travaillant hors Paris).
    """
    lf = pl.scan_parquet(path).filter(
        (pl.col("TRANS") == "5")
        & (pl.col("DCLT").str.starts_with("751") | (pl.col("COMMUNE") == "75056"))
    )
    d = lf.select("COMMUNE", "ARM", "DCLT", "IPONDI").collect()
    d = d.with_columns(
        work=pl.when(pl.col("DCLT").str.starts_with("751"))
        .then(pl.col("DCLT").str.slice(3).cast(pl.Int32))
        .otherwise(0),
        res=pl.when(pl.col("COMMUNE") == "75056")
        .then(pl.col("ARM").str.slice(3).cast(pl.Int32, strict=False))
        .otherwise(0),
    )
    if d.filter((pl.col("COMMUNE") == "75056") & pl.col("res").is_null()).height:
        raise RuntimeError("résident de Paris sans arrondissement (ARM) dans MOBPRO")
    internal = np.zeros((20, 20))
    ext_in = np.zeros(20)
    out = np.zeros(20)
    # somme de valeurs triées : indépendante de l'ordre de lecture des threads (S4-2)
    flux = d.group_by("res", "work").agg(pl.col("IPONDI").sort().sum())
    for r_ in flux.iter_rows(named=True):
        i, j, w = r_["res"], r_["work"], r_["IPONDI"]
        if i > 0 and j > 0:
            internal[i - 1, j - 1] += w
        elif j > 0:
            ext_in[j - 1] += w
        elif i > 0:
            out[i - 1] += w
    return {"internal": internal, "ext_in": ext_in, "out": out, "rows": d.height}


# ----------------------------------------------------------------------------- graphe


class Graph:
    """Graphe routable : arêtes de statut OK_STATUS, temps à vide = longueur / vitesse libre."""

    def __init__(self, edges: pl.DataFrame):
        e = edges.filter(pl.col("statut_connexite").is_in(OK_STATUS) & (pl.col("u") != pl.col("v")))
        e = e.with_columns(t=pl.col("length_m") / (pl.col("maxspeed_kmh") / 3.6))
        e = e.sort("t").unique(subset=["u", "v"], keep="first", maintain_order=True)
        ids = np.unique(np.concatenate([e["u"].to_numpy(), e["v"].to_numpy()]))
        self.ids = ids
        self.n = len(ids)
        iu = np.searchsorted(ids, e["u"].to_numpy())
        iv = np.searchsorted(ids, e["v"].to_numpy())
        self.csr = csr_matrix((e["t"].to_numpy(), (iu, iv)), shape=(self.n, self.n))
        key = iu.astype(np.int64) * self.n + iv
        order = np.argsort(key)
        self.key = key[order]
        self.edge_of = e["edge_id"].to_numpy()[order]
        self.edge_ids_present = set(e["edge_id"].to_list())

    def idx(self, node_ids):
        node_ids = np.asarray(node_ids)
        i = np.searchsorted(self.ids, node_ids)
        if np.any(i >= self.n) or np.any(self.ids[np.minimum(i, self.n - 1)] != node_ids):
            raise ValueError("noeud absent du graphe routable")
        return i

    def dist(self, sources_idx):
        return dijkstra(self.csr, directed=True, indices=sources_idx)

    def load(self, o_idx, d_idx, w, n_edges_total, chunk=400):
        """Affectation tout-ou-rien : charge par edge_id (pondérée w). Retourne (charge, non_atteints)."""
        load = np.zeros(n_edges_total)
        lost = 0.0
        uo = np.unique(o_idx)
        for s in range(0, len(uo), chunk):
            src = uo[s : s + chunk]
            dist, pred = dijkstra(self.csr, directed=True, indices=src, return_predecessors=True)
            pos = {int(v): k for k, v in enumerate(src)}
            m = np.isin(o_idx, src)
            oi, di, wi = o_idx[m], d_idx[m], w[m]
            row = np.array([pos[int(v)] for v in oi])
            ok = np.isfinite(dist[row, di]) & (oi != di)
            lost += wi[~ok & (oi != di)].sum()
            row, cur, wi, oi = row[ok], di[ok], wi[ok], oi[ok]
            while len(cur):
                p = pred[row, cur]
                k = p.astype(np.int64) * self.n + cur
                pos_e = np.searchsorted(self.key, k)
                np.add.at(load, self.edge_of[pos_e], wi)
                done = p == oi
                keep = ~done
                row, cur, wi, oi = row[keep], p[keep], wi[keep], oi[keep]
        return load, lost


# ----------------------------------------------------------------------------- gravité


def ipf(seed: np.ndarray, o: np.ndarray, d: np.ndarray, tol=1e-10, maxit=2000) -> np.ndarray:
    """Équilibrage biproportionnel. Lignes/colonnes de marge nulle => 0."""
    t = seed.copy()
    for _ in range(maxit):
        rs = t.sum(1)
        t *= np.divide(o, rs, out=np.zeros_like(o), where=rs > 0)[:, None]
        cs = t.sum(0)
        t *= np.divide(d, cs, out=np.zeros_like(d), where=cs > 0)[None, :]
        if np.abs(t.sum(1) - o).max() <= tol * max(o.max(), 1.0):
            break
    return t


def stochastic_round(x: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    f = np.floor(x)
    return (f + (rng.random(x.shape) < (x - f))).astype(np.int64)


# ----------------------------------------------------------------------------- comptages


def hourly_profile(counts_path: Path, stations: list[int], days: list[dt.date]):
    """Profil horaire (24 parts, somme 1) et débit journalier moyen par station (veh/jour).

    Débit moyen par (station, heure locale de début) sur les jours retenus ; stations ayant les
    24 heures. Profil = moyenne inter-stations normalisée.
    """
    lf = (
        pl.scan_parquet(counts_path)
        .filter(
            pl.col("usable")
            & pl.col("q").is_not_null()
            & pl.col("iu_ac").is_in(stations)
            & pl.col("t_start_local").dt.date().is_in(days)
        )
        .with_columns(h=pl.col("t_start_local").dt.hour())
        .group_by("iu_ac", "h")
        # q est en Float32 : somme en Float64 sur valeurs triées, sinon le résultat dépend de
        # l'ordre des threads (S4-2)
        .agg(s=pl.col("q").cast(pl.Float64).sort().sum(), n=pl.len())
        .with_columns(q=pl.col("s") / pl.col("n"))
    )
    d = lf.collect().sort("iu_ac", "h")
    full = d.group_by("iu_ac").agg(nh=pl.col("h").n_unique()).filter(pl.col("nh") == 24)["iu_ac"]
    d = d.filter(pl.col("iu_ac").is_in(full))
    daily = d.group_by("iu_ac", maintain_order=True).agg(obs_day=pl.col("q").sum())
    prof = d.group_by("h").agg(q=pl.col("q").sort().mean()).sort("h")["q"].to_numpy()
    return prof / prof.sum(), daily


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def stations_demande(
    sensors: pl.DataFrame, paires: Path, splits_path: Path | None = None
) -> tuple[pl.DataFrame, list[int], int]:
    """(lignes capteur-arête, stations, nombre de jumelles retirées) qui entrent dans la demande.

    Lignes `usable` (représentants K3 seulement en base v3), stations de calage, moins les jumelles
    K3 des tenues notées (ADR-010 point 15).
    """
    use = sensors.filter(
        pl.col("usable") & (pl.col("kind") != "multimodal") & pl.col("iu_ac").is_not_null()
    )
    stations = restrict_stations(use["iu_ac"].unique().to_list(), splits_path)
    jumelles = jumelles_tenues(paires, splits_path) if calage_scope(splits_path) else set()
    gardees = sorted(i for i in stations if i not in jumelles)
    return use.filter(pl.col("iu_ac").is_in(gardees)), gardees, len(stations) - len(gardees)


# ----------------------------------------------------------------------------- principal


def build(
    seed: int = SEED,
    proc: Path = PROC,
    out: Path = OUT,
    log=print,
    poids_portes=None,
    scale_fixe: float | None = None,
    source: str = SOURCE,
    avertissement: bytes | None = None,
    couches=None,
):
    """Construit la demande. Options (variante T1, G3) : `poids_portes` = fonction
    {"orig": {zone: voies}, "dest": {...}} -> {"orig": {zone: poids}, "dest": {...}} qui remplace
    le poids « voies » des portes (une porte à poids de voies nul reste à zéro) ; `scale_fixe` impose le facteur d'échelle (même total de trajets que la base).

    `couches` (tâche 2.4, `pipeline.demand_couches`) = fonction (zone_ids, nodes, portes, arr) ->
    ({classe: matrice des ratios à `car`}, classes hors du total compté). None : tout est `car`."""
    t0 = time.time()
    rng = np.random.default_rng(seed)
    nodes = pl.read_parquet(proc / "network_nodes.parquet")
    edges = pl.read_parquet(proc / "network_paris.parquet")
    portes = pl.read_parquet(proc / "portes.parquet")
    n_edges = int(edges["edge_id"].max()) + 1

    arr = read_arrondissements()
    zones = build_zones(nodes, edges, portes, arr)
    zone_ids = [f"A{a:02d}" for a in range(1, 21)] + [f"P{p:02d}" for p in portes["porte_id"]]
    nz = len(zone_ids)
    zpos = {z: i for i, z in enumerate(zone_ids)}
    g = Graph(edges)
    log(f"graphe : {g.n} noeuds, {g.csr.nnz} arcs, zones {nz}")

    # marges MOBPRO
    mp = mobpro_flows()
    internal, ext_in, out_ = mp["internal"], mp["ext_in"], mp["out"]
    t_int = TRIPS_PER_WORKER / 2 * (internal + internal.T)  # aller + retour
    o_arr = t_int.sum(1) + (ext_in + out_)  # trajets partant de l'arrondissement
    d_arr = t_int.sum(0) + (ext_in + out_)
    tot_ext = float(ext_in.sum() + out_.sum())  # trajets porte->arr = arr->porte
    # poids de capacité des portes : voies des accès (origine = entrants, destination = sortants)
    wo = np.zeros(nz)
    wd = np.zeros(nz)
    for r_ in (
        zones.group_by("zone_id", "role", maintain_order=True)
        .agg(pl.col("weight").sum())
        .iter_rows(named=True)
    ):
        if r_["zone_id"].startswith("P"):
            (wo if r_["role"] == "orig" else wd)[zpos[r_["zone_id"]]] = r_["weight"]
    wo_voies, wd_voies = wo.copy(), wd.copy()
    if poids_portes is not None:
        voies = {
            "orig": {zone_ids[i]: float(wo[i]) for i in range(20, nz)},
            "dest": {zone_ids[i]: float(wd[i]) for i in range(20, nz)},
        }
        nouveau = poids_portes(voies)
        for role, w_ in (("orig", wo), ("dest", wd)):
            for z, v in nouveau[role].items():
                if w_[zpos[z]] <= 0 and v > 0:
                    raise ValueError(f"poids > 0 sur une porte inutilisable : {z} {role}")
                if w_[zpos[z]] > 0:
                    w_[zpos[z]] = v
    o = np.zeros(nz)
    d = np.zeros(nz)
    o[:20], d[:20] = o_arr, d_arr
    o[20:] = tot_ext * wo[20:] / wo[20:].sum()
    d[20:] = tot_ext * wd[20:] / wd[20:].sum()

    # noeuds échantillons par zone et temps à vide inter-zones
    samp = {}
    for (z, role), grp in zones.group_by("zone_id", "role", maintain_order=True):
        if grp.height == 0:
            continue
        w = grp["weight"].to_numpy()
        pick = rng.choice(grp.height, size=K_SAMPLE, p=w / w.sum())
        samp[(z, role)] = grp["node_id"].to_numpy()[pick]
    tt = np.full((nz, nz), np.nan)
    d_idx = {z: g.idx(samp[(z, "dest")]) for z in zone_ids if (z, "dest") in samp}
    for z in zone_ids:
        if (z, "orig") not in samp:
            continue
        src = g.idx(samp[(z, "orig")])
        dist = g.dist(src)
        for z2, ix in d_idx.items():
            v = dist[:, ix]
            v = v[np.isfinite(v)]
            if v.size:
                tt[zpos[z], zpos[z2]] = v.mean()
    tmin = tt / 60.0
    # portes -> portes : pas de transit (MOBPRO n'en contient pas) ; cellules sans temps : exclues
    seed_mask = ~np.isnan(tmin)
    seed_mask[20:, 20:] = False
    tfill = np.where(seed_mask, tmin, 0.0)
    # cible de calage : temps moyen MOBPRO des navettes internes (aller + retour)
    target = float((t_int * tfill[:20, :20]).sum() / t_int.sum())

    def seed_matrix(beta):
        return np.where(seed_mask, np.exp(-beta * tfill), 0.0)

    def mean_time(beta):
        t = ipf(seed_matrix(beta), o, d)
        return (t[:20, :20] * tfill[:20, :20]).sum() / t[:20, :20].sum()

    lo, hi = 1e-4, 2.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if mean_time(mid) > target else (lo, mid)
    beta = (lo + hi) / 2
    T = ipf(seed_matrix(beta), o, d)
    gravity_int = T[:20, :20]
    corr = float(np.corrcoef(gravity_int.ravel(), t_int.ravel())[0, 1])
    log(f"beta={beta:.4f}/min, temps moyen cible {target:.2f} min, corr OD {corr:.3f}")

    # couches de véhicules : gabarit par classe ; `tc` = part comptée par les boucles
    ratios, hors_compte = {CLASSE: np.ones((nz, nz))}, set()
    if couches is not None:
        extra, hors_compte = couches(zone_ids, nodes, portes, arr)
        ratios |= extra
    tc = T * sum(r_ for c, r_ in ratios.items() if c not in hors_compte)

    # profil horaire et observations
    days = restrict_days(jours_retenus())  # garde-fou splits : jours de calage seulement
    splits = calage_scope() is not None
    sensors_path = proc / SENSORS_NOM
    if splits:  # rôles K3 datés du split courant
        stats_k3 = sensors_path.with_name(sensors_path.stem + "_stats.json")
        check_artifact(json.loads(stats_k3.read_text(encoding="utf-8")))
    use, stations, n_jumelles = stations_demande(pl.read_parquet(sensors_path), proc / PAIRES_NOM)
    prof, daily = hourly_profile(proc / "counts.parquet", stations, days)

    # affectation d'un échantillon des trajets (charges attendues, journée) et facteur d'échelle
    cells = np.argwhere(tc > 0)
    expect = tc[tc > 0]
    nsamp = stochastic_round(expect * ASSIGN_FRACTION, rng)
    o_nodes, d_nodes = [], []
    for (i, j), n in zip(cells, nsamp, strict=True):
        if n == 0:
            continue
        zo, zd = zone_ids[i], zone_ids[j]
        so = zones.filter((pl.col("zone_id") == zo) & (pl.col("role") == "orig"))
        sd = zones.filter((pl.col("zone_id") == zd) & (pl.col("role") == "dest"))
        po, pd_ = so["weight"].to_numpy(), sd["weight"].to_numpy()
        o_nodes.append(rng.choice(so["node_id"].to_numpy(), size=n, p=po / po.sum()))
        d_nodes.append(rng.choice(sd["node_id"].to_numpy(), size=n, p=pd_ / pd_.sum()))
    o_all, d_all = np.concatenate(o_nodes), np.concatenate(d_nodes)
    w_all = np.full(len(o_all), 1.0 / ASSIGN_FRACTION)
    load, lost = g.load(g.idx(o_all), g.idx(d_all), w_all, n_edges)
    # arcs observés : une ligne (station, arête) usable ; prédiction = moyenne sur les arêtes
    pred = (
        use.filter(pl.col("edge_id").is_not_null())
        .with_columns(
            load=pl.col("edge_id").map_elements(lambda e: load[e], return_dtype=pl.Float64)
        )
        .group_by("iu_ac")
        .agg(pred_day=pl.col("load").sort().mean(), n_edges=pl.len())
        .join(daily, on="iu_ac")
        .sort("iu_ac")  # ordre des sommes du facteur d'échelle fixé
        .filter(pl.col("pred_day") > 0)
    )
    scale = float(pred["obs_day"].sum() / pred["pred_day"].sum())
    ratio = pred["obs_day"] / (scale * pred["pred_day"])
    r_corr = float(np.corrcoef(pred["obs_day"], pred["pred_day"])[0, 1])
    log(f"facteur d'échelle {scale:.3f} sur {pred.height} stations (r={r_corr:.2f})")
    scale_calcule = scale
    if scale_fixe is not None:
        scale = float(scale_fixe)

    ztab = {
        (z, r): (
            g_["node_id"].to_numpy(),
            g_["edge_id"].to_numpy(),
            g_["weight"].to_numpy() / g_["weight"].sum(),
        )
        for (z, r), g_ in zones.group_by("zone_id", "role", maintain_order=True)
    }
    cols = {
        "origin": [],
        "destination": [],
        "origin_edge": [],
        "destination_edge": [],
        "depart_s": [],
        "origin_zone": [],
        "dest_zone": [],
        "classe": [],
    }
    # trajets finaux : T * ratio * scale * profil, arrondi stochastique par (classe, i, j, h)
    cellules = (
        (classe, n_h, i, j)
        for classe, ratio_c in ratios.items()
        for n_h in [stochastic_round((T * ratio_c * scale)[:, :, None] * prof, rng)]
        for i, j in np.argwhere(n_h.sum(2) > 0)
    )
    for classe, n_h, i, j in cellules:
        zo, zd = zone_ids[i], zone_ids[j]
        no, eo, wo_ = ztab[(zo, "orig")]
        nd, ed, wd_ = ztab[(zd, "dest")]
        for h in np.nonzero(n_h[i, j])[0]:
            n = int(n_h[i, j, h])
            io = rng.choice(len(no), size=n, p=wo_)  # même flux aléatoire que choice(no, ...)
            idd = rng.choice(len(nd), size=n, p=wd_)
            cols["origin"].append(no[io])
            cols["destination"].append(nd[idd])
            cols["origin_edge"].append(eo[io])
            cols["destination_edge"].append(ed[idd])
            cols["depart_s"].append(h * 3600 + rng.integers(0, 3600, size=n))
            cols["origin_zone"].append(np.full(n, zo))
            cols["dest_zone"].append(np.full(n, zd))
            cols["classe"].append(np.full(n, classe))
    trips = pl.DataFrame({k: np.concatenate(v) for k, v in cols.items()}).with_columns(
        pl.col("origin").cast(pl.Int64),
        pl.col("destination").cast(pl.Int64),
        pl.col("origin_edge").cast(pl.Int32),
        pl.col("destination_edge").cast(pl.Int32),
        pl.col("depart_s").cast(pl.Int32),
        source=pl.lit(source),
        statut=pl.lit(LABEL),
    )
    cles = ["depart_s", "origin", "destination"]
    if couches is not None:  # ordre total : les ex aequo ne doivent pas dépendre des threads
        cles += ["classe", "origin_edge", "destination_edge", "origin_zone", "dest_zone"]
    trips = trips.filter(pl.col("origin") != pl.col("destination")).sort(cles)
    unr = count_unroutable(trips, edges)
    log(f"trajets non routables (journée) : {unr['jour']} ; 8-9 h : {unr['8_9h']}")
    if unr["jour"]:
        raise RuntimeError(f"trajets non routables : {unr}")
    write_parquet(trips, out, seed, source, avertissement)

    stats = {
        "statut": LABEL,
        "seed": seed,
        "zones": nz,
        "portes_origine_utilisables": int((wo[20:] > 0).sum()),
        "portes_destination_utilisables": int((wd[20:] > 0).sum()),
        "mobpro_rows": mp["rows"],
        "workers_internal_car": float(internal.sum()),
        "workers_ext_in_car": float(ext_in.sum()),
        "workers_out_car": float(out_.sum()),
        "trips_per_worker": TRIPS_PER_WORKER,
        "base_trips_day": float(T.sum()),
        "marge_max_ecart_origine": float(np.abs(T.sum(1) - o).max()),
        "marge_max_ecart_destination": float(np.abs(T.sum(0) - d).max()),
        "marge_total_origine": float(o.sum()),
        "marge_total_destination": float(d.sum()),
        "beta_per_min": beta,
        "temps_moyen_cible_min": target,
        "temps_moyen_gravite_min": float((T[:20, :20] * tfill[:20, :20]).sum() / T[:20, :20].sum()),
        "corr_od_internes_gravite_mobpro": corr,
        "jours_retenus": len(days),
        "splits_json_present": splits,
        **provenance(),
        "stations_profil": int(daily.height),
        "capteurs": sensors_path.name,
        "capteurs_sha256": _sha256(sensors_path),
        "jumelles_tenues_exclues": n_jumelles,
        "trips_sha256": _sha256(out),
        "profil_horaire": [float(x) for x in prof],
        "scale_factor": scale,
        "scale_factor_calcule": scale_calcule,
        "poids_portes_voies": {
            "orig": {zone_ids[i]: float(wo_voies[i]) for i in range(20, nz)},
            "dest": {zone_ids[i]: float(wd_voies[i]) for i in range(20, nz)},
        },
        "poids_portes_utilises": {
            "orig": {zone_ids[i]: float(wo[i]) for i in range(20, nz)},
            "dest": {zone_ids[i]: float(wd[i]) for i in range(20, nz)},
        },
        "scale_stations": pred.height,
        "scale_corr_stations": r_corr,
        "scale_ratio_obs_sur_sim_median": float(ratio.median()),
        "scale_ratio_p10_p90": [float(ratio.quantile(0.1)), float(ratio.quantile(0.9))],
        "trips_day_final": trips.height,
        "non_routables_jour": unr["jour"],
        "non_routables_8_9h": unr["8_9h"],
        "trips_externes": int(
            trips.filter(
                pl.col("origin_zone").str.starts_with("P")
                | pl.col("dest_zone").str.starts_with("P")
            ).height
        ),
        "affectation_non_atteinte_part": float(lost / w_all.sum()),
        "duree_s": time.time() - t0,
    }
    if out.resolve() == OUT.resolve():  # B1 : un chemin de test n'écrase pas les stats livrées
        STATS.write_text(json.dumps(stats, indent=1), encoding="utf-8")
    log(json.dumps({k: v for k, v in stats.items() if k != "profil_horaire"}, indent=1))
    return trips, stats


def count_unroutable(trips: pl.DataFrame, edges: pl.DataFrame) -> dict:
    """Trajets sans chemin dans le graphe orienté des arêtes de statut OK_STATUS.

    Sémantique moteur : le trajet part de l'arête `origin_edge` (on la quitte par son nœud aval) et
    finit sur l'arête `destination_edge` (on l'atteint par son nœud amont). Origine et destination
    doivent donc être des arêtes OK_STATUS, et aval(origine) doit atteindre amont(destination).
    """
    from scipy.sparse.csgraph import breadth_first_order

    ok = edges.filter(pl.col("statut_connexite").is_in(OK_STATUS))
    n = int(max(edges["u"].max(), edges["v"].max())) + 1
    a = csr_matrix((np.ones(ok.height), (ok["u"].to_numpy(), ok["v"].to_numpy())), shape=(n, n))
    u_of, v_of = edges["u"].to_numpy(), edges["v"].to_numpy()
    st_ok = np.zeros(int(edges["edge_id"].max()) + 1, dtype=bool)
    st_ok[ok["edge_id"].to_numpy()] = True
    oe, de = trips["origin_edge"].to_numpy(), trips["destination_edge"].to_numpy()
    src, dst = v_of[oe], u_of[de]
    bad = ~(st_ok[oe] & st_ok[de])
    pairs = pl.DataFrame({"s": src, "t": dst, "i": np.arange(len(src))}).filter(
        pl.Series(~bad) & (pl.col("s") != pl.col("t"))
    )
    for s_, grp in pairs.group_by("s"):
        reach = np.zeros(n, dtype=bool)
        reach[breadth_first_order(a, int(s_[0]), directed=True, return_predecessors=False)] = True
        miss = grp.filter(~pl.Series(reach[grp["t"].to_numpy()]))["i"].to_numpy()
        bad[miss] = True
    h = trips["depart_s"].to_numpy() // 3600
    return {"jour": int(bad.sum()), "8_9h": int(bad[h == 8].sum())}


def write_parquet(
    trips: pl.DataFrame,
    out: Path,
    seed: int,
    source: str = SOURCE,
    avertissement: bytes | None = None,
) -> None:
    import pyarrow.parquet as pq

    out.parent.mkdir(parents=True, exist_ok=True)
    tbl = trips.to_arrow()
    meta = {
        b"statut": LABEL.encode(),
        b"source": source.encode(),
        b"seed": str(seed).encode(),
        b"avertissement": avertissement
        or (
            b"DEMANDE PROVISOIRE (V1.6) : MOBPRO voiture domicile-travail, gravitaire, un facteur "
            b"d'echelle ; a remplacer par eqasim >= 1.6.0"
        ),
    }
    tbl = tbl.replace_schema_metadata({**(tbl.schema.metadata or {}), **meta})
    pq.write_table(tbl, out, compression="zstd")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args(argv)
    build(seed=a.seed, out=a.out)


if __name__ == "__main__":
    main()
