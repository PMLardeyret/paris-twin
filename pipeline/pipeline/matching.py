"""Appariement capteurs <-> arêtes du graphe (V1.3, ADR-002 D2/D4/R1-R3).

Usage : uv run python -m pipeline.matching [--year 2025]

Entrées : data/raw/referentiel/*.csv (arcs de comptage, WGS84), data/raw/multimodal/*.parquet
(sites multimodaux), data/processed/counts.parquet, network_paris.parquet.
Sorties : data/processed/sensor_edges.parquet, matching_report.md.

Méthode (arcs permanents) : l'arc est échantillonné tous les 5 m, avec son cap local. Un point
est couvert par une arête si elle passe à <= 15 m ET si son cap est à +-20 degrés (sens de
circulation). Les arêtes couvrantes connexes forment des chaînes candidates ; la meilleure
(couverture, distance, nom) est retenue. Distance de Hausdorff orientée arc -> chaîne <= 20 m.
`matched` : couverture >= 0,8, Hausdorff <= 20 m, nom non discordant, aucun rival à moins de
0,1 de score, chaîne pas plus longue que 1,5 x l'arc (règle stricte de l'archive, décision PM).
`chaine_longue` = chaîne > 1,5 x l'arc : `ambiguous`. Les assouplissements (arête unique plus longue
que l'arc ; marge +30 m sur chaîne multi-arêtes) ne servent qu'à la colonne de sensibilité
`matched_assoupli` (jamais dans l'analyse principale). `unmatched` : aucun candidat ou
couverture < 0,5. Tout le reste : `ambiguous` (jamais forcé).

Représentants (D2/R1/R2) : séries q 2025 identiques (heures `usable`) = un groupe ; le
représentant est choisi APRÈS l'appariement (matched d'abord, plus petit iu_ac). `observe` vaut
True pour le représentant, False pour les autres membres, nul sans série q. Aucune somme par arc
OSM : une ligne par (station, arête de la chaîne), aucune valeur mesurée dans cette table.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

import numpy as np
import polars as pl
import shapely
from shapely import STRtree
from shapely.geometry import LineString

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"

# Choix de travail (docs/params_proposal.toml, [matching.*]) ; tampon, cap, Hausdorff : ADR-002.
BUFFER_M = 15.0
HEADING_TOL_DEG = 20.0
HAUSDORFF_MAX_M = 20.0
SAMPLE_STEP_M = 5.0
ALONGSIDE_EPS_M = 0.01
END_TOL_M = 3.0
MIN_EDGE_POINTS = 2  # points d'arc en regard minimum pour retenir une arête
HEADING_WINDOW_M = 2.0
COVERAGE_MATCHED = 0.8
COVERAGE_MIN = 0.5
RIVAL_MARGIN = 0.1
CHAIN_RATIO_MAX = 1.5
CHAIN_SLACK_M = 30.0  # sensibilité uniquement (matched_assoupli)
NAME_MIN_SCORE = 0.5
W_COVERAGE, W_DIST, W_NAME = 0.4, 0.3, 0.3
SEED_FICHE = 20261118

STOP = {
    "de", "du", "des", "la", "le", "les", "l", "d", "et", "en", "sur", "sous", "aux", "au",
    "rue", "avenue", "boulevard", "quai", "place", "pont", "faubourg", "cours", "route",
    "allee", "passage", "voie", "chemin", "impasse", "sens", "face", "cf",
}  # fmt: skip
ALIAS = {
    "bd": "boulevard", "av": "avenue", "pl": "place", "fg": "faubourg", "fbg": "faubourg",
    "pt": "pont", "st": "saint", "ste": "sainte", "gal": "general", "mal": "marechal",
    "pdt": "president", "rte": "route", "cr": "cours", "bld": "boulevard", "qu": "quai",
    "am": "amiral", "cdt": "commandant", "dr": "docteur", "pte": "porte", "pr": "professeur",
}  # fmt: skip


# --------------------------------------------------------------------------- noms
def tokens(text: str | None) -> set[str]:
    """Mots significatifs d'un nom de rue ou de carrefour (sans accents, sans mots génériques)."""
    if not text:
        return set()
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    out = set()
    for w in re.split(r"[^a-z0-9]+", t):
        if not w or w.isdigit() or re.fullmatch(r"cf\d+", w):
            continue
        w = ALIAS.get(w, w)
        if w in STOP:
            continue
        out.add(w)
    return out


def street_score(libelle: str | None, names: list[str | None]) -> float | None:
    """Meilleure part des mots du libellé retrouvée dans un nom OSM ; None si indéterminé."""
    a = tokens(libelle)
    named = [tokens(n) for n in names if n]
    if not a or not named:
        return None
    return max(len(a & b) / len(a) for b in named)


# --------------------------------------------------------------------------- géométrie
def _bearing(xa, ya, xb, yb):
    return (np.degrees(np.arctan2(xb - xa, yb - ya))) % 360.0


def _heading_at(line: LineString, s: np.ndarray) -> np.ndarray:
    length = line.length
    pa = shapely.line_interpolate_point(line, np.clip(s - HEADING_WINDOW_M, 0, length))
    pb = shapely.line_interpolate_point(line, np.clip(s + HEADING_WINDOW_M, 0, length))
    return _bearing(shapely.get_x(pa), shapely.get_y(pa), shapely.get_x(pb), shapely.get_y(pb))


def _angdiff(a, b):
    return np.abs((a - b + 180.0) % 360.0 - 180.0)


def sample_arc(geom) -> tuple[np.ndarray, np.ndarray, float]:
    """Points (n,2) tous les 5 m, caps (n,) et longueur totale d'une (multi)ligne L93."""
    parts = list(geom.geoms) if geom.geom_type == "MultiLineString" else [geom]
    pts, heads, total = [], [], 0.0
    for part in parts:
        length = part.length
        if length <= 0:
            continue
        n = max(2, math.ceil(length / SAMPLE_STEP_M) + 1)
        s = np.linspace(0.0, length, n)
        p = shapely.line_interpolate_point(part, s)
        pts.append(np.column_stack([shapely.get_x(p), shapely.get_y(p)]))
        heads.append(_heading_at(part, s))
        total += length
    if not pts:
        return np.empty((0, 2)), np.empty(0), 0.0
    return np.vstack(pts), np.concatenate(heads), total


class Network:
    """Arêtes orientées du graphe : géométries, index spatial, noms aux nœuds."""

    def __init__(self, edges: pl.DataFrame):
        self.edge_id = edges["edge_id"].to_numpy()
        self.u = edges["u"].to_numpy()
        self.v = edges["v"].to_numpy()
        self.name = edges["name"].to_list()
        self.way = edges["osm_way_id"].to_numpy()
        self.length = edges["length_m"].to_numpy()
        self.geoms = np.array(
            [LineString(json.loads(g)) for g in edges["geom_xy"].to_list()], dtype=object
        )
        self.tree = STRtree(self.geoms)
        self.node_names: dict[int, set[str]] = defaultdict(set)
        for i, (u, v, n) in enumerate(zip(self.u, self.v, self.name)):
            if n:
                self.node_names[int(u)].add(n)
                self.node_names[int(v)].add(n)

    def candidates(self, geom, dist: float = BUFFER_M) -> np.ndarray:
        return self.tree.query(geom, predicate="dwithin", distance=dist)


def _components(net: Network, idx: list[int]) -> list[list[int]]:
    parent = {i: i for i in idx}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    by_node: dict[int, int] = {}
    for i in idx:
        for n in (int(net.u[i]), int(net.v[i])):
            if n in by_node:
                parent[find(i)] = find(by_node[n])
            else:
                by_node[n] = i
    comps: dict[int, list[int]] = defaultdict(list)
    for i in idx:
        comps[find(i)].append(i)
    return list(comps.values())


def _node_hit(net: Network, libelle: str | None, nodes: set[int]) -> bool | None:
    t = tokens(libelle)
    if not t:
        return None
    have = set()
    for n in nodes:
        for nm in net.node_names.get(n, ()):
            have |= tokens(nm)
    return bool(t & have)


def match_arc(arc: dict, net: Network) -> dict:
    """Apparie un arc du référentiel. `arc` : geom (L93), libelle, libelle_nd_amont/aval."""
    pts, heads, arc_len = sample_arc(arc["geom"])
    res = {
        "status": "unmatched",
        "reasons": [],
        "edges": [],
        "hausdorff_m": None,
        "coverage": 0.0,
        "mean_dist_m": None,
        "chain_len_m": None,
        "arc_len_m": arc_len,
        "name_score": None,
        "n_rivals": 0,
        "reverse_coverage": 0.0,
        "chaine_longue": None,
    }
    if len(pts) == 0:
        res["reasons"].append("arc_degenere")
        return res
    cand = net.candidates(arc["geom"])
    pshape = shapely.points(pts)
    info: dict[int, tuple[np.ndarray, np.ndarray]] = {}
    covered_any = np.zeros(len(pts), bool)
    rev_any = np.zeros(len(pts), bool)
    for i in cand:
        line = net.geoms[i]
        d = shapely.distance(line, pshape)
        loc = shapely.line_locate_point(line, pshape)
        he = _heading_at(line, loc)
        diff = _angdiff(he, heads)
        # « en regard » : projection strictement à l'intérieur de l'arête (sinon une arête qui
        # prolonge l'arc au-delà de son extrémité compterait comme couvrante).
        # Un point qui tombe sur l'extrémité même (nœud commun, <= 3 m) reste en regard.
        alongside = ((loc > ALONGSIDE_EPS_M) & (loc < line.length - ALONGSIDE_EPS_M)) | (
            d <= END_TOL_M
        )
        cov = (d <= BUFFER_M) & (diff <= HEADING_TOL_DEG) & alongside
        rev_any |= (d <= BUFFER_M) & (diff >= 180.0 - HEADING_TOL_DEG)
        if cov.sum() >= MIN_EDGE_POINTS:
            info[int(i)] = (d, cov)
            covered_any |= cov
    res["reverse_coverage"] = float(rev_any.mean())
    if not info:
        res["reasons"].append("aucun_candidat_dans_le_tampon_et_le_cap")
        return res
    comps = []
    for comp in _components(net, list(info)):
        cov = np.zeros(len(pts), bool)
        dmin = np.full(len(pts), np.inf)
        for i in comp:
            cov |= info[i][1]
            dmin = np.minimum(dmin, info[i][0])
        us = {int(net.u[i]) for i in comp}
        vs = {int(net.v[i]) for i in comp}
        starts = (us - vs) or us | vs
        ends = (vs - us) or us | vs
        names = [net.name[i] for i in comp]
        ss = street_score(arc.get("libelle"), names)
        hit_a = _node_hit(net, arc.get("libelle_nd_amont"), starts)
        hit_b = _node_hit(net, arc.get("libelle_nd_aval"), ends)
        discordant = ss is not None and ss < NAME_MIN_SCORE and not (hit_a or hit_b)
        name_val = max(ss if ss is not None else 0.5, 1.0 if (hit_a or hit_b) else 0.0)
        coverage = float(cov.mean())
        mean_d = float(dmin[cov].mean())
        score = (
            W_COVERAGE * coverage
            + W_DIST * (1 - min(mean_d, BUFFER_M) / BUFFER_M)
            + W_NAME * name_val
        )
        comps.append(
            {
                "edges": comp,
                "coverage": coverage,
                "mean_dist": mean_d,
                "hausdorff": float(dmin.max()),
                "chain_len": float(sum(net.length[i] for i in comp)),
                "name_score": ss,
                "discordant": discordant,
                "score": score,
            }
        )
    comps.sort(key=lambda c: (-c["score"], min(int(net.edge_id[i]) for i in c["edges"])))
    best = comps[0]
    rivals = [
        c
        for c in comps[1:]
        if c["coverage"] >= COVERAGE_MIN and c["score"] >= best["score"] - RIVAL_MARGIN
    ]
    # Ordre des arêtes de la chaîne : abscisse du premier sommet sur la plus longue pièce de l'arc.
    g = arc["geom"]
    ref_line = max(g.geoms, key=lambda x: x.length) if g.geom_type == "MultiLineString" else g
    order = sorted(
        best["edges"],
        key=lambda i: (
            shapely.line_locate_point(ref_line, shapely.Point(net.geoms[i].coords[0])),
            int(net.edge_id[i]),
        ),
    )
    res |= {
        "edges": [int(net.edge_id[i]) for i in order],
        "hausdorff_m": best["hausdorff"],
        "coverage": best["coverage"],
        "mean_dist_m": best["mean_dist"],
        "chain_len_m": best["chain_len"],
        "name_score": best["name_score"],
        "n_rivals": len(rivals),
        "chaine_longue": best["chain_len"] > CHAIN_RATIO_MAX * arc_len,
        "matched_assoupli": False,
    }
    if best["coverage"] < COVERAGE_MIN:
        res["reasons"].append(f"couverture_{best['coverage']:.2f}_sous_{COVERAGE_MIN}")
        return res
    reasons = []
    if best["coverage"] < COVERAGE_MATCHED:
        reasons.append(f"couverture_partielle_{best['coverage']:.2f}")
    if best["hausdorff"] > HAUSDORFF_MAX_M:
        reasons.append(f"hausdorff_{best['hausdorff']:.0f}m_sup_{HAUSDORFF_MAX_M:.0f}m")
    if best["discordant"]:
        reasons.append("nom_discordant")
    if rivals:
        reasons.append(f"rival_{len(rivals)}_chaine(s)_de_score_proche")
    long_relaxed = best["chain_len"] > CHAIN_RATIO_MAX * arc_len + CHAIN_SLACK_M and len(order) > 1
    if res["chaine_longue"]:
        # Règle stricte : le débit peut changer entre les arêtes d'une chaîne trop longue.
        reasons.append(f"chaine_trop_longue_{best['chain_len']:.0f}m_pour_arc_{arc_len:.0f}m")
    # Sensibilité : seule la longueur est assouplie ; tous les autres motifs restent bloquants.
    only_length = all(r.startswith("chaine_trop_longue") for r in reasons)
    res["matched_assoupli"] = (not reasons) or (only_length and not long_relaxed)
    res["status"] = "ambiguous" if reasons else "matched"
    res["reasons"] = reasons
    return res


def match_point(site: dict, net: Network) -> dict:
    """Site multimodal ponctuel (sans sens) : arêtes à <= 15 m ; une seule voie OSM exigée."""
    res = {"status": "unmatched", "reasons": [], "edges": [], "distance_m": None}
    if site.get("x") is None:
        res["reasons"].append("exclu_sans_coordonnees")
        return res
    p = shapely.Point(site["x"], site["y"])
    cand = net.candidates(p)
    if len(cand) == 0:
        res["reasons"].append("aucun_segment_dans_le_tampon")
        return res
    dist = {int(i): float(shapely.distance(net.geoms[i], p)) for i in cand}
    ways = sorted({int(net.way[i]) for i in dist})
    reasons = []
    chosen = ways
    if len(ways) > 1:
        label = site.get("label")
        okways = [
            w
            for w in ways
            if (s := street_score(label, [net.name[i] for i in dist if int(net.way[i]) == w]))
            is not None
            and s >= NAME_MIN_SCORE
        ]
        if len(okways) == 1:
            chosen = okways
        else:
            near = min(dist, key=lambda i: (dist[i], int(net.edge_id[i])))
            chosen = [int(net.way[near])]
            reasons.append(f"plusieurs_voies_dans_le_tampon_{len(ways)}")
    sel = [i for i in dist if int(net.way[i]) in chosen]
    s = street_score(site.get("label"), [net.name[i] for i in sel])
    if s is not None and s < NAME_MIN_SCORE:
        reasons.append("nom_discordant")
    if site.get("coord_imputee"):
        reasons.append("coordonnees_imputees_a_controler")
    res["edges"] = [int(net.edge_id[i]) for i in sorted(sel, key=lambda i: int(net.edge_id[i]))]
    res["distance_m"] = min(dist[i] for i in sel)
    res["status"] = "ambiguous" if reasons else "matched"
    res["matched_assoupli"] = res["status"] == "matched"  # invariant : matched => matched_assoupli
    res["reasons"] = reasons
    return res


def representatives(df: pl.DataFrame, status: str) -> pl.DataFrame:
    """Lignes des représentants permanents (observe) d'un statut donné : seul point d'accès hors usable."""
    return df.filter(
        (pl.col("kind") == "permanent") & pl.col("observe").fill_null(False)
        & (pl.col("status") == status)
    )  # fmt: skip


def station_status_observe(sensors: pl.DataFrame) -> tuple[dict[int, str], set[int]]:
    """K3 : (meilleur statut par station permanente, stations usable ET observe). Seul point
    d'accès hors `representatives` aux colonnes status/observe (garde-fou des tests)."""
    rank = {"matched": 0, "ambiguous": 1, "unmatched": 2}
    perm = sensors.filter((pl.col("kind") == "permanent") & pl.col("iu_ac").is_not_null())
    status = {
        int(r["iu_ac"]): min(r["s"], key=lambda x: rank[x])
        for r in perm.group_by("iu_ac").agg(s=pl.col("status")).iter_rows(named=True)
    }
    observe = set(
        perm.filter(pl.col("usable") & pl.col("observe").fill_null(False))["iu_ac"]
        .cast(pl.Int64)
        .to_list()
    )
    return status, observe


# --------------------------------------------------------------------------- séries q copiées
def q_groups(counts: pl.DataFrame, year: int = 2025) -> pl.DataFrame:
    """Groupes de stations à série (t, q) identique (heures `usable`, q non nul) sur l'année.

    Renvoie (iu_ac, q_group) ; q_group = plus petit iu_ac du groupe. Stations sans q : absentes.
    """
    d = (
        counts.filter(
            (pl.col("t_start_utc").dt.year() == year) & pl.col("usable") & pl.col("q").is_not_null()
        )
        .select("iu_ac", "t_start_utc", "q")
        .sort("iu_ac", "t_start_utc")
    )
    sig: dict[int, str] = {}
    for key, part in d.partition_by("iu_ac", as_dict=True).items():
        h = hashlib.sha256()
        h.update(part["t_start_utc"].dt.epoch("us").to_numpy().astype("<i8").tobytes())
        h.update(part["q"].to_numpy().astype("<f4").tobytes())
        sig[int(key[0])] = h.hexdigest()
    first: dict[str, int] = {}
    for st in sorted(sig):
        first.setdefault(sig[st], st)
    return pl.DataFrame(
        {"iu_ac": list(sig), "q_group": [first[s] for s in sig.values()]},
        schema={"iu_ac": pl.Int32, "q_group": pl.Int32},
    )


def choose_representatives(stations: pl.DataFrame) -> pl.DataFrame:
    """stations : iu_ac, q_group (nul si pas de q), status. Ajoute representant et observe (R1/R2).

    Représentant : membre `matched` d'abord, puis `ambiguous`, puis `unmatched`, plus petit iu_ac.
    """
    rank = {"matched": 0, "ambiguous": 1, "unmatched": 2}
    s = stations.with_columns(_rk=pl.col("status").replace_strict(rank, return_dtype=pl.Int8))
    rep = (
        s.filter(pl.col("q_group").is_not_null())
        .sort("q_group", "_rk", "iu_ac")
        .group_by("q_group", maintain_order=True)
        .agg(pl.col("iu_ac").first().alias("rep_iu_ac"))
    )
    s = s.join(rep, on="q_group", how="left").with_columns(
        observe=pl.when(pl.col("q_group").is_null())
        .then(None)
        .otherwise(pl.col("iu_ac") == pl.col("rep_iu_ac")),
    )
    return s.with_columns(representant=pl.col("observe")).drop("_rk", "rep_iu_ac")


# --------------------------------------------------------------------------- entrées
def load_referentiel(path: Path) -> pl.DataFrame:
    """Un arc par iu_ac : toutes les périodes du référentiel fusionnées (pièces d'une polyligne)."""
    from pyproj import Transformer

    tr = Transformer.from_crs(4326, 2154, always_xy=True)
    r = pl.read_csv(path, separator=";", infer_schema_length=0)
    rows: dict[int, dict] = {}
    pieces: dict[int, list] = defaultdict(list)
    for row in r.iter_rows(named=True):
        iu = int(row["iu_ac"])
        coords = json.loads(row["geo_shape"])["coordinates"]
        xs, ys = tr.transform([c[0] for c in coords], [c[1] for c in coords])
        pieces[iu].append(LineString(list(zip(xs, ys))))
        rows.setdefault(iu, row)
    out = []
    for iu in sorted(rows):
        g = shapely.line_merge(shapely.union_all(pieces[iu]))
        row = rows[iu]
        c = shapely.centroid(g)
        lon, lat = Transformer.from_crs(2154, 4326, always_xy=True).transform(c.x, c.y)
        out.append(
            {
                "iu_ac": iu,
                "geom": g,
                "libelle": row["libelle"],
                "libelle_nd_amont": row["libelle_nd_amont"],
                "libelle_nd_aval": row["libelle_nd_aval"],
                "lat": lat,
                "lon": lon,
            }
        )
    return pl.DataFrame(out, schema_overrides={"iu_ac": pl.Int64}, strict=False)


def decode_point(wkb: bytes | None) -> tuple[float, float] | None:
    """Point (EWKB ou WKB, little ou big endian) -> (lon, lat) ; None si absent ou illisible."""
    if not wkb or len(wkb) < 21:
        return None
    try:
        g = shapely.from_wkb(bytes(wkb))
    except Exception:  # noqa: BLE001 - WKB illisible : traité comme absent
        return None
    return (g.x, g.y) if g.geom_type == "Point" else None


SITE_ID_RE = re.compile(r"^\d+(_\d+)?$")


def load_multimodal_sites(path: Path) -> pl.DataFrame:
    """Sites multimodaux : id valide, coordonnées WKB, imputation par préfixe avant « _ » (D4)."""
    m = (
        pl.scan_parquet(path)
        .select("id_site", "label", "coordonnees_geo")
        .unique()
        .collect()
        .filter(pl.col("id_site").str.contains(SITE_ID_RE.pattern))
    )
    coords: dict[str, tuple[float, float]] = {}
    labels: dict[str, str] = {}
    for row in m.sort("id_site").iter_rows(named=True):
        c = decode_point(row["coordonnees_geo"])
        if c is not None:
            coords.setdefault(row["id_site"], c)
        if row["label"]:
            labels.setdefault(row["id_site"], row["label"])
    sites = []
    for sid in sorted(set(m["id_site"])):
        c, imputed, src = coords.get(sid), False, None
        if c is None:
            pre = sid.split("_")[0]
            for cand in sorted(coords):
                if cand.split("_")[0] == pre:
                    c, imputed, src = coords[cand], True, cand
                    break
        label = labels.get(sid)
        if label is None:
            pre = sid.split("_")[0]
            label = next((labels[k] for k in sorted(labels) if k.split("_")[0] == pre), None)
        sites.append(
            {"id_site": sid, "label": label, "lon": c[0] if c else None,
             "lat": c[1] if c else None, "coord_imputee": imputed, "coord_source_site": src}
        )  # fmt: skip
    return pl.DataFrame(sites)


# --------------------------------------------------------------------------- assemblage
SCHEMA = {
    "kind": pl.String, "station": pl.String, "iu_ac": pl.Int64, "edge_id": pl.Int32,
    "seq": pl.Int32, "status": pl.String, "ambigu": pl.Boolean, "reasons": pl.String,
    "hausdorff_m": pl.Float64, "distance_m": pl.Float64, "coverage": pl.Float64,
    "mean_dist_m": pl.Float64, "arc_len_m": pl.Float64, "chain_len_m": pl.Float64,
    "name_score": pl.Float64, "n_rivals": pl.Int32, "reverse_coverage": pl.Float64,
    "chaine_longue": pl.Boolean, "matched_assoupli": pl.Boolean,
    "observe_assoupli": pl.Boolean,
    "usable": pl.Boolean, "usable_sensibilite": pl.Boolean, "q_group": pl.Int32, "representant": pl.Boolean, "observe": pl.Boolean,
    "coord_imputee": pl.Boolean, "lat": pl.Float64, "lon": pl.Float64, "libelle": pl.String,
}  # fmt: skip


def _rows(kind, station, iu, res, meta, extra) -> list[dict]:
    base = {
        "kind": kind, "station": station, "iu_ac": iu, "status": res["status"],
        "ambigu": res["status"] == "ambiguous", "reasons": ";".join(res["reasons"]) or None,
        "hausdorff_m": res.get("hausdorff_m"), "distance_m": res.get("distance_m"),
        "coverage": res.get("coverage"), "mean_dist_m": res.get("mean_dist_m"),
        "arc_len_m": res.get("arc_len_m"), "chain_len_m": res.get("chain_len_m"),
        "name_score": res.get("name_score"), "n_rivals": res.get("n_rivals"),
        "reverse_coverage": res.get("reverse_coverage"),
        "chaine_longue": res.get("chaine_longue"),
        "matched_assoupli": res.get("matched_assoupli", False), **meta, **extra,
    }  # fmt: skip
    edges = [] if res["status"] == "unmatched" else res["edges"]  # non apparié : aucune arête
    if not edges:
        return [{**base, "edge_id": None, "seq": None}]
    return [{**base, "edge_id": e, "seq": k} for k, e in enumerate(edges)]


def run(
    year: int = 2025,
    referentiel: Path | None = None,
    multimodal: Path | None = None,
    counts: Path | None = None,
    network: Path | None = None,
    out: Path | None = None,
) -> dict:
    referentiel = referentiel or RAW / "referentiel" / "referentiel-comptages-routiers.csv"
    multimodal = multimodal or next((RAW / "multimodal").glob("*.parquet"))
    counts = counts or PROC / "counts.parquet"
    network = network or PROC / "network_paris.parquet"
    out = out or PROC
    net = Network(
        pl.read_parquet(
            network, columns=["edge_id", "u", "v", "name", "osm_way_id", "length_m", "geom_xy"]
        )
    )
    ref = load_referentiel(referentiel)
    qg = q_groups(pl.read_parquet(counts), year)
    all_ids = sorted(set(ref["iu_ac"].to_list()) | set(qg["iu_ac"].to_list()))
    refd = {r["iu_ac"]: r for r in ref.iter_rows(named=True)}
    results: dict[int, dict] = {}
    for iu in all_ids:
        if iu not in refd:
            results[iu] = {
                "status": "unmatched", "reasons": ["absent_du_referentiel"], "edges": [],
                "hausdorff_m": None, "coverage": 0.0,
            }  # fmt: skip
        else:
            results[iu] = match_arc(refd[iu], net)
    st = pl.DataFrame(
        {"iu_ac": all_ids, "status": [results[i]["status"] for i in all_ids]},
        schema={"iu_ac": pl.Int64, "status": pl.String},
    ).join(qg.with_columns(pl.col("iu_ac").cast(pl.Int64)), on="iu_ac", how="left")
    st = choose_representatives(st)
    relaxed = st.select("iu_ac", "q_group").with_columns(
        status=pl.Series(
            [
                "matched" if results[i].get("matched_assoupli") else results[i]["status"]
                for i in st["iu_ac"].to_list()
            ]
        )
    )
    relaxed = choose_representatives(relaxed).select("iu_ac", observe_assoupli=pl.col("observe"))
    st = st.join(relaxed, on="iu_ac", how="left")
    stm = {r["iu_ac"]: r for r in st.iter_rows(named=True)}
    rows: list[dict] = []
    for iu in all_ids:
        r = refd.get(iu, {})
        meta = {"libelle": r.get("libelle"), "lat": r.get("lat"), "lon": r.get("lon"),
                "coord_imputee": False}  # fmt: skip
        s = stm[iu]
        extra = {"q_group": s["q_group"], "representant": s["representant"],
                 "observe": s["observe"],
                 "observe_assoupli": s["observe_assoupli"]}  # fmt: skip
        rows += _rows("permanent", str(iu), iu, results[iu], meta, extra)
    sites = load_multimodal_sites(multimodal)
    from pyproj import Transformer

    tr = Transformer.from_crs(4326, 2154, always_xy=True)
    for s in sites.iter_rows(named=True):
        x = y = None
        if s["lon"] is not None:
            x, y = tr.transform(s["lon"], s["lat"])
        res = match_point(
            {"x": x, "y": y, "label": s["label"], "coord_imputee": s["coord_imputee"]}, net
        )
        meta = {"libelle": s["label"], "lat": s["lat"], "lon": s["lon"],
                "coord_imputee": s["coord_imputee"]}  # fmt: skip
        extra = {"q_group": None, "representant": True, "observe": True, "observe_assoupli": True}
        rows += _rows("multimodal", s["id_site"], None, res, meta, extra)
    df = (
        pl.DataFrame(rows, schema=SCHEMA)
        .with_columns(
            # Seule colonne à utiliser en aval : règle stricte, représentant.
            usable=(pl.col("status") == "matched") & pl.col("observe").fill_null(False),
            # Sensibilité : règle assouplie, représentant assoupli.
            usable_sensibilite=pl.col("matched_assoupli").fill_null(False)
            & pl.col("observe_assoupli").fill_null(False),
        )
        .sort("kind", "station", "seq", nulls_last=True)
    )
    out.mkdir(parents=True, exist_ok=True)
    df.write_parquet(out / "sensor_edges.parquet", compression="zstd")
    stats = write_report(df, out / "matching_report.md", year)
    return stats


def summary(df: pl.DataFrame) -> dict:
    """Chiffres du rapport, calculés sur la table de sortie (une ligne par station et statut)."""
    perm = df.filter(pl.col("kind") == "permanent").unique("station")
    withq = perm.filter(pl.col("q_group").is_not_null())
    reps = withq.filter(pl.col("observe"))
    cnt = lambda d, s: d.filter(pl.col("status") == s).height
    return {
        "arcs": perm.height,
        "stations_q": withq.height,
        "independantes": reps.height,
        "observe_matched": cnt(reps, "matched"),
        "observe_ambiguous": cnt(reps, "ambiguous"),
        "observe_unmatched": cnt(reps, "unmatched"),
        "observe_false": withq.filter(~pl.col("observe")).height,
        "observe_false_matched": cnt(withq.filter(~pl.col("observe")), "matched"),
        "no_q": perm.filter(pl.col("q_group").is_null()).height,
        "arcs_matched": cnt(perm, "matched"),
        "arcs_ambiguous": cnt(perm, "ambiguous"),
        "arcs_unmatched": cnt(perm, "unmatched"),
        "groupes": withq["q_group"].n_unique(),
        "groupes_sans_matched": (
            withq.group_by("q_group")
            .agg((pl.col("status") == "matched").any().alias("m"))
            .filter(~pl.col("m"))
            .height
        ),
    }


def write_report(df: pl.DataFrame, path: Path, year: int) -> dict:
    stats = summary(df)
    perm = df.filter(pl.col("kind") == "permanent").unique("station").sort("iu_ac")
    mm = df.filter(pl.col("kind") == "multimodal").unique("station")
    lines = [
        f"# Rapport d'appariement capteurs - arêtes (année q {year})",
        "",
        (
            "Généré par `pipeline/pipeline/matching.py`. Liste exhaustive des ambiguïtés "
            "ci-dessous ; un appariement douteux n'est jamais forcé. Usage aval : "
            "`status == 'matched'` ET `observe` ; agréger PAR STATION, jamais par arête OSM."
        ),
        "",
        "## Totaux",
        "",
        *(f"- {k} : {v}" for k, v in stats.items()),
        "",
        (
            f"Multimodal : {mm.height} sites, "
            f"matched {mm.filter(pl.col('status') == 'matched').height}, "
            f"ambiguous {mm.filter(pl.col('status') == 'ambiguous').height}, "
            f"unmatched {mm.filter(pl.col('status') == 'unmatched').height}, "
            f"coordonnées imputées {mm.filter(pl.col('coord_imputee')).height}."
        ),
        "",
        "## Ambiguïtés : arcs permanents",
        "",
        "| iu_ac | libellé | observe | couverture | Hausdorff m | rivaux | motifs |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in perm.filter(pl.col("status") == "ambiguous").iter_rows(named=True):
        h = f"{r['hausdorff_m']:.1f}" if r["hausdorff_m"] is not None else ""
        lines.append(
            f"| {r['iu_ac']} | {r['libelle']} | {r['observe']} | {r['coverage']:.2f} | {h} | "
            f"{r['n_rivals']} | {r['reasons']} |"
        )
    lines += ["", "## Ambiguïtés : sites multimodaux", "", "| site | label | imputé | motifs |",
              "|---|---|---|---|"]  # fmt: skip
    for r in mm.filter(pl.col("status") == "ambiguous").sort("station").iter_rows(named=True):
        lines.append(f"| {r['station']} | {r['libelle']} | {r['coord_imputee']} | {r['reasons']} |")
    lines += ["", "## Non appariés (motifs)", ""]
    unm = perm.filter(pl.col("status") == "unmatched")
    reasons = unm["reasons"].fill_null("").str.replace_all(r"\d+\.\d+", "#")
    for k, v in reasons.value_counts().sort("count", descending=True).iter_rows():
        lines.append(f"- {k} : {v}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--year", type=int, default=2025)
    ap.add_argument("--referentiel", type=Path)
    ap.add_argument("--multimodal", type=Path)
    ap.add_argument("--counts", type=Path)
    ap.add_argument("--network", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    stats = run(a.year, a.referentiel, a.multimodal, a.counts, a.network, a.out)
    print(json.dumps(stats, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
