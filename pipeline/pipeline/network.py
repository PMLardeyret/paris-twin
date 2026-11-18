"""Réseau routier de Paris intra-muros + périphérique (V1.2) -> data/processed/network_paris.parquet.

Usage : uv run python -m pipeline.network [--pbf data/raw/osm/ile-de-france-latest.osm.pbf]

Étapes :
1. contour de Paris (relation ref:INSEE=75056) élargi de BUFFER_M (le périphérique déborde de la limite) ;
2. ways `highway` routables dont au moins un nœud est dans le contour ; coupés au 1er nœud extérieur
   (nœud « de bordure », candidat porte) ;
3. découpe aux intersections (nœud partagé, extrémité, feu OSM) ; fusion des tronçons de degré 2 aux
   attributs identiques ; contraction des arêtes courtes (< SHORT_EDGE_M, rayon <= CONTRACT_RADIUS_M) ;
4. arêtes orientées : voies par sens (défaut par classe si `lanes` absent), vitesse, stockage ;
5. portes : nœuds de bordure des classes PORTE_CLASSES, regroupés (DBSCAN) ;
6. attribut `secteur` : VIDE (secteur non choisi, ADR-003 en attente) ;
7. connexité (pipeline.connectivity) : colonnes composante_principale / statut_connexite /
   cause_connexite ; aucune arête retirée.

Toutes les constantes ci-dessous sont des « choix de travail » (non sourcés) sauf mention contraire ;
elles sont proposées dans docs/params_proposal.toml. Voies par défaut : docs/decisions/DEC-log.md.
"""

from __future__ import annotations

import argparse
import itertools
import json
import pickle
import re
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[2]
PBF = ROOT / "data" / "raw" / "osm" / "ile-de-france-latest.osm.pbf"
OUT_DIR = ROOT / "data" / "processed"
INTERIM = OUT_DIR / "interim"

BUFFER_M = 150.0  # choix de travail : couvre le périphérique extérieur (limite administrative)
SHORT_EDGE_M = (
    15.0  # choix de travail : en dessous, l'arête (stockage < 2 véhicules) est contractée
)
CONTRACT_RADIUS_M = 30.0  # choix de travail : rayon max d'un nœud issu d'une contraction
VEH_SPACING_M = 7.5  # choix de travail : longueur de file par véhicule (stockage)
PORTE_EPS_M = 300.0  # choix de travail : regroupement des nœuds de bordure en portes
PORTE_CLASSES = ("motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link")

DRIVABLE = {
    "motorway",
    "motorway_link",
    "trunk",
    "trunk_link",
    "primary",
    "primary_link",
    "secondary",
    "secondary_link",
    "tertiary",
    "tertiary_link",
    "unclassified",
    "residential",
    "living_street",
}  # `service` exclu (parkings, cours) : choix de travail
LINK_BASE = lambda h: h.removesuffix("_link")

# Voies PAR SENS si `lanes` absent (DEC-log 2026-11-18, choix de travail non sourcé).
DEFAULT_LANES = {
    "motorway": 2,
    "trunk": 2,
    "primary": 2,
    "secondary": 1,
    "tertiary": 1,
    "unclassified": 1,
    "residential": 1,
    "living_street": 1,
}
# Vitesse (km/h) si `maxspeed` absent ou non numérique : choix de travail.
DEFAULT_SPEED = {
    "motorway": 70,
    "trunk": 50,
    "primary": 50,
    "secondary": 50,
    "tertiary": 50,
    "unclassified": 50,
    "residential": 30,
    "living_street": 20,
}
SPEED_ALIASES = {"FR:urban": 50, "FR:zone30": 30, "FR:walk": 7, "FR:rural": 80, "FR:motorway": 130}

KEEP_TAGS = (
    "highway",
    "lanes",
    "lanes:forward",
    "lanes:backward",
    "maxspeed",
    "oneway",
    "junction",
    "name",
    "ref",
    "tunnel",
    "bridge",
    "access",
    "motor_vehicle",
    "vehicle",
    "motorcar",
)


def _int(s):
    try:
        return int(str(s).split(";")[0].strip())
    except (ValueError, TypeError):
        return None


def parse_maxspeed(s: str | None) -> int | None:
    if not s:
        return None
    s = s.split(";")[0].strip()
    if s in SPEED_ALIASES:
        return SPEED_ALIASES[s]
    m = re.fullmatch(r"(\d+)(\s*km/h)?", s)
    if m:
        return int(m.group(1))
    return None


def is_routable(tags: dict) -> bool:
    if tags.get("highway") not in DRIVABLE:
        return False
    for k in ("access", "motor_vehicle", "vehicle", "motorcar"):
        if tags.get(k) in ("no", "private"):
            return False
    return True


# ----------------------------------------------------------------------------- lecture PBF


def read_paris_polygon(pbf: Path):
    """Polygone WGS84 (shapely) de la relation administrative de Paris (ref:INSEE=75056)."""
    import osmium
    import shapely.wkb
    from shapely.ops import unary_union

    fac = osmium.geom.WKBFactory()
    polys = []
    proc = osmium.FileProcessor(str(pbf), osmium.osm.RELATION | osmium.osm.NODE | osmium.osm.WAY)
    proc = proc.with_areas(osmium.filter.TagFilter(("ref:INSEE", "75056"))).with_filter(
        osmium.filter.EmptyTagFilter().enable_for(osmium.osm.NODE)
    )
    for o in proc:
        if o.is_area() and o.tags.get("boundary") == "administrative" and not o.from_way():
            polys.append(shapely.wkb.loads(fac.create_multipolygon(o), hex=True))
    if not polys:
        raise RuntimeError("relation ref:INSEE=75056 introuvable dans l'extrait")
    return unary_union(polys)


def read_ways(pbf: Path, poly_wgs, buffer_m: float = BUFFER_M):
    """Ways routables touchant le contour élargi. Retourne (ways, signal_node_ids, poly_l93).

    way = dict(id, tags, nodes=[osm ids], lon=[...], lat=[...])
    """
    import osmium
    import shapely
    from pyproj import Transformer
    from shapely.ops import transform

    tr = Transformer.from_crs(4326, 2154, always_xy=True)
    poly = transform(tr.transform, poly_wgs).buffer(buffer_m)
    shapely.prepare(poly)
    minx, miny, maxx, maxy = poly.bounds
    ways, signals = [], set()
    proc = osmium.FileProcessor(str(pbf), osmium.osm.NODE | osmium.osm.WAY).with_locations()
    proc = proc.with_filter(osmium.filter.KeyFilter("highway"))
    for o in proc:
        if o.is_node():
            if o.tags.get("highway") == "traffic_signals":
                signals.add(o.id)
            continue
        if not o.is_way() or o.tags.get("highway") not in DRIVABLE:
            continue
        tags = {k: o.tags[k] for k in KEEP_TAGS if k in o.tags}
        if not is_routable(tags):
            continue
        try:
            lon = [n.lon for n in o.nodes]
            lat = [n.lat for n in o.nodes]
        except osmium.InvalidLocationError:
            continue
        if len(lon) < 2:
            continue
        x, y = tr.transform(lon, lat)
        x, y = np.asarray(x), np.asarray(y)
        if x.max() < minx or x.min() > maxx or y.max() < miny or y.min() > maxy:
            continue
        if not shapely.contains_xy(poly, x, y).any():
            continue
        ways.append(
            {
                "id": o.id,
                "tags": tags,
                "nodes": [n.ref for n in o.nodes],
                "x": x.tolist(),
                "y": y.tolist(),
            }
        )
    return ways, signals, poly


# ----------------------------------------------------------------------------- graphe


def _hav(x, y):
    return float(np.hypot(np.diff(x), np.diff(y)).sum())


def trim_ways(ways, inside_fn):
    """Coupe chaque way aux nœuds intérieurs (+ 1 nœud extérieur voisin). Retourne des tronçons bruts."""
    pieces = []
    for w in ways:
        ins = [bool(inside_fn(x, y)) for x, y in zip(w["x"], w["y"])]
        n = len(ins)
        keep = [ins[i] or (i > 0 and ins[i - 1]) or (i < n - 1 and ins[i + 1]) for i in range(n)]
        i = 0
        while i < n:
            if not keep[i]:
                i += 1
                continue
            j = i
            while j + 1 < n and keep[j + 1]:
                j += 1
            if j > i:
                pieces.append(
                    {
                        "way": w["id"],
                        "tags": w["tags"],
                        "nodes": w["nodes"][i : j + 1],
                        "x": w["x"][i : j + 1],
                        "y": w["y"][i : j + 1],
                        "ins": ins[i : j + 1],
                    }
                )
            i = j + 1
    return pieces


def _oneway(tags) -> int:
    """1 = sens du tracé, -1 = inverse, 0 = double sens."""
    ow = tags.get("oneway")
    if ow in ("yes", "true", "1"):
        return 1
    if ow == "-1":
        return -1
    if ow in ("no", "false", "0"):
        return 0
    if tags.get("junction") in ("roundabout", "circular") or tags.get("highway") in (
        "motorway",
        "motorway_link",
    ):
        return 1
    return 0


def _attr_key(p):
    t = p["tags"]
    return (
        t.get("highway"),
        t.get("lanes"),
        t.get("lanes:forward"),
        t.get("lanes:backward"),
        t.get("maxspeed"),
        p["ow"],
        t.get("name"),
        t.get("ref"),
        t.get("tunnel"),
        t.get("bridge"),
    )


def make_pieces(raw, signals):
    """Découpe aux intersections ; normalise le sens (oneway=-1 inversé)."""
    count = defaultdict(int)
    for r in raw:
        for k, nid in enumerate(r["nodes"]):
            count[nid] += 2 if k in (0, len(r["nodes"]) - 1) else 1
    out = []
    for r in raw:
        ow = _oneway(r["tags"])
        tags = dict(r["tags"])
        nodes, x, y, ins = r["nodes"], r["x"], r["y"], r["ins"]
        if ow == -1:
            nodes, x, y, ins = nodes[::-1], x[::-1], y[::-1], ins[::-1]
            ow = 1
        cuts = (
            [0]
            + [k for k in range(1, len(nodes) - 1) if count[nodes[k]] > 1 or nodes[k] in signals]
            + [len(nodes) - 1]
        )
        for a, b in itertools.pairwise(cuts):
            out.append(
                {
                    "way": r["way"],
                    "ways": [r["way"]],
                    "tags": tags,
                    "ow": ow,
                    "nodes": nodes[a : b + 1],
                    "x": x[a : b + 1],
                    "y": y[a : b + 1],
                    "ins": ins[a : b + 1],
                }
            )
    return out


def _rev(p):
    q = dict(p)
    q["nodes"], q["x"], q["y"], q["ins"] = (
        p["nodes"][::-1],
        p["x"][::-1],
        p["y"][::-1],
        p["ins"][::-1],
    )
    t = dict(p["tags"])
    f, b = t.get("lanes:forward"), t.get("lanes:backward")
    t.pop("lanes:forward", None), t.pop("lanes:backward", None)
    if b is not None:
        t["lanes:forward"] = b
    if f is not None:
        t["lanes:backward"] = f
    q["tags"] = t
    return q


def merge_degree2(pieces, signals, frozen=frozenset()):
    """Fusionne deux tronçons se touchant seulement en un nœud sans feu, mêmes attributs."""
    changed = True
    while changed:
        changed = False
        inc = defaultdict(list)
        for i, p in enumerate(pieces):
            inc[p["nodes"][0]].append(i)
            inc[p["nodes"][-1]].append(i)
        dead = set()
        for n, lst in inc.items():
            if len(lst) != 2 or lst[0] == lst[1] or n in signals or n in frozen:
                continue
            i, j = lst
            if i in dead or j in dead:
                continue
            a, b = pieces[i], pieces[j]
            if a["ow"] != b["ow"]:
                continue
            if a["ow"] == 1:
                if not (a["nodes"][-1] == n and b["nodes"][0] == n):
                    if b["nodes"][-1] == n and a["nodes"][0] == n:
                        a, b = b, a
                    else:
                        continue
            else:
                if a["nodes"][-1] != n:
                    a = _rev(a)
                if b["nodes"][0] != n:
                    b = _rev(b)
            if _attr_key(a) != _attr_key(b):
                continue
            m = dict(a)
            m["nodes"] = a["nodes"] + b["nodes"][1:]
            m["x"] = a["x"] + b["x"][1:]
            m["y"] = a["y"] + b["y"][1:]
            m["ins"] = a["ins"] + b["ins"][1:]
            m["ways"] = a["ways"] + [w for w in b["ways"] if w not in a["ways"]]
            pieces[i] = m
            dead.update({j})
            changed = True
            # les index de inc sont périmés : on recommence après cette passe
            break
        if dead:
            pieces = [p for k, p in enumerate(pieces) if k not in dead]
    return pieces


def contract_short(pieces, signals, short_m=SHORT_EDGE_M, radius_m=CONTRACT_RADIUS_M):
    """Contracte les tronçons courts (union-find borné par un rayon). Retourne (pieces, rep, n_contracted).

    Les nœuds de bordure (hors contour) ne sont jamais contractés."""
    xy, outside = {}, set()
    for p in pieces:
        for nid, x, y, ins in zip(p["nodes"], p["x"], p["y"], p["ins"]):
            xy[nid] = (x, y)
            if not ins:
                outside.add(nid)
    parent = {n: n for n in xy}
    members = {n: [n] for n in xy}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    shorts = sorted(
        (_hav(p["x"], p["y"]), k) for k, p in enumerate(pieces) if _hav(p["x"], p["y"]) < short_m
    )
    n_con = 0
    for _, k in shorts:
        p = pieces[k]
        a, b = find(p["nodes"][0]), find(p["nodes"][-1])
        if a == b or p["nodes"][0] in outside or p["nodes"][-1] in outside:
            continue
        if any(n in outside for n in (a, b)):
            continue
        mem = members[a] + members[b]
        pts = np.array([xy[m] for m in mem])
        c = pts.mean(axis=0)
        if np.hypot(*(pts - c).T).max() > radius_m:
            continue
        parent[b] = a
        members[a] = mem
        del members[b]
        n_con += 1
    rep = {n: find(n) for n in xy}
    out = []
    for p in pieces:
        a, b = rep[p["nodes"][0]], rep[p["nodes"][-1]]
        if a == b and _hav(p["x"], p["y"]) < short_m:
            continue
        q = dict(p)
        q["nodes"] = [a] + p["nodes"][1:-1] + [b]
        out.append(q)
    return out, rep, n_con


def lanes_and_speed(p):
    """Voies par sens, vitesse : (lanes_fwd, lanes_bwd, source, kmh, speed_source)."""
    t = p["tags"]
    hw = LINK_BASE(t["highway"])
    default = DEFAULT_LANES.get(hw, 1)
    one = p["ow"] == 1
    total = _int(t.get("lanes"))
    f, b = _int(t.get("lanes:forward")), _int(t.get("lanes:backward"))
    if one:
        lf, src = (total, "osm") if total else (f, "osm") if f else (default, "default")
        lb = 0
    else:
        if f and b:
            lf, lb, src = f, b, "osm"
        elif total:
            lf = lb = max(1, total // 2)
            src = "osm"
        else:
            lf = lb = default
            src = "default"
        if f and not b:
            lf, src = f, "osm"
        if b and not f:
            lb, src = b, "osm"
    v = parse_maxspeed(t.get("maxspeed"))
    if v:
        return lf, lb, src, v, "osm"
    return lf, lb, src, DEFAULT_SPEED.get(hw, 50), "default"


def build_graph(ways, signals, inside_fn, short_m=SHORT_EDGE_M):
    """Cœur testable : ways -> (nodes DataFrame, edges DataFrame, stats)."""
    stats = {"ways_in": len(ways)}
    raw = trim_ways(ways, inside_fn)
    pieces = make_pieces(raw, signals)
    stats["pieces_apres_decoupe"] = len(pieces)
    outside = {n for p in pieces for n, i in zip(p["nodes"], p["ins"]) if not i}
    pieces = merge_degree2(pieces, signals, frozenset(outside))
    stats["pieces_apres_fusion_deg2"] = len(pieces)
    pieces, rep, ncon = contract_short(pieces, signals, short_m)
    stats["noeuds_contractes"] = ncon
    pieces = merge_degree2(pieces, signals, frozenset(outside))
    stats["pieces_final"] = len(pieces)

    xy = {}
    for p in pieces:
        for nid in (p["nodes"][0], p["nodes"][-1]):
            xy.setdefault(nid, [])
    # coordonnées d'un nœud : moyenne des positions des membres contractés
    pos = defaultdict(list)
    raw_xy = {}
    for p in raw:
        for nid, x, y in zip(p["nodes"], p["x"], p["y"]):
            raw_xy[nid] = (x, y)
    for nid, r in rep.items():
        pos[r].append(raw_xy[nid])
    sig_by_rep = defaultdict(bool)
    for nid, r in rep.items():
        if nid in signals:
            sig_by_rep[r] = True
    node_ids = sorted(xy)
    index = {n: i for i, n in enumerate(node_ids)}
    outside_rep = {rep.get(n, n) for n in outside}
    nodes = pl.DataFrame(
        {
            "node_id": list(range(len(node_ids))),
            "osm_id": node_ids,
            "x": [
                float(np.mean([q[0] for q in pos[n]])) if n in pos else raw_xy[n][0]
                for n in node_ids
            ],
            "y": [
                float(np.mean([q[1] for q in pos[n]])) if n in pos else raw_xy[n][1]
                for n in node_ids
            ],
            "signal_osm": [bool(sig_by_rep[n]) or n in signals for n in node_ids],
            "bordure": [n in outside_rep for n in node_ids],
        }
    )
    rows = []
    for p in pieces:
        lf, lb, src, kmh, ssrc = lanes_and_speed(p)
        length = _hav(p["x"], p["y"])
        t = p["tags"]
        base = {
            "osm_way_id": p["ways"][0],
            "n_osm_ways": len(p["ways"]),
            "highway": t["highway"],
            "name": t.get("name"),
            "ref": t.get("ref"),
            "lanes_source": src,
            "maxspeed_kmh": float(kmh),
            "speed_source": ssrc,
            "length_m": length,
            "tunnel": t.get("tunnel") not in (None, "no"),
            "bridge": t.get("bridge") not in (None, "no"),
            "roundabout": t.get("junction") in ("roundabout", "circular"),
            "peripherique": "periph" in (t.get("name") or "").lower().replace("é", "e"),
        }
        us, vs = index[p["nodes"][0]], index[p["nodes"][-1]]
        coords = list(zip(p["x"], p["y"]))
        dirs = [(us, vs, lf, coords, "fwd")]
        if p["ow"] == 0:
            dirs.append((vs, us, lb, coords[::-1], "bwd"))
        for u, v, lanes, cs, d in dirs:
            if lanes <= 0:
                continue
            rows.append(
                {
                    **base,
                    "u": u,
                    "v": v,
                    "lanes": int(lanes),
                    "direction": d,
                    "storage_veh": length * lanes / VEH_SPACING_M,
                    "geom_xy": json.dumps([[round(a, 2), round(b, 2)] for a, b in cs]),
                    "oneway": p["ow"] == 1,
                }
            )
    edges = pl.DataFrame(rows, infer_schema_length=None)
    edges = edges.with_columns(
        pl.int_range(pl.len(), dtype=pl.Int32).alias("edge_id"),
        pl.lit(None, dtype=pl.Utf8).alias("secteur"),
    )
    return nodes, edges, stats


# ----------------------------------------------------------------------------- portes


def find_portes(nodes: pl.DataFrame, edges: pl.DataFrame, classes=PORTE_CLASSES, eps=PORTE_EPS_M):
    """Portes = clusters (DBSCAN eps m) des nœuds de bordure touchés par une arête de `classes`."""
    from sklearn.cluster import DBSCAN

    bord = set(nodes.filter(pl.col("bordure"))["node_id"].to_list())
    e = edges.filter(
        pl.col("highway").is_in(classes) & (pl.col("u").is_in(bord) | pl.col("v").is_in(bord))
    )
    ids = sorted(set(e["u"].to_list()) & bord | set(e["v"].to_list()) & bord)
    if not ids:
        return pl.DataFrame(), nodes.with_columns(pl.lit(None, dtype=pl.Int32).alias("porte_id"))
    sub = nodes.filter(pl.col("node_id").is_in(ids)).sort("node_id")
    pts = sub.select("x", "y").to_numpy()
    lab = DBSCAN(eps=eps, min_samples=1).fit(pts).labels_
    sub = sub.with_columns(pl.Series("porte_id", lab, dtype=pl.Int32))
    names = {}
    for pid in sorted(set(lab.tolist())):
        nid = set(sub.filter(pl.col("porte_id") == pid)["node_id"].to_list())
        nm = (
            e.filter(pl.col("u").is_in(nid) | pl.col("v").is_in(nid))["name"].drop_nulls().to_list()
        )
        names[pid] = max(set(nm), key=nm.count) if nm else None
    portes = (
        sub.group_by("porte_id")
        .agg(
            pl.col("x").mean().alias("x"),
            pl.col("y").mean().alias("y"),
            pl.col("node_id").alias("node_ids"),
            pl.len().alias("n_noeuds_bordure"),
        )
        .sort("porte_id")
        .with_columns(
            pl.col("porte_id").replace_strict(names, return_dtype=pl.Utf8).alias("nom_voie")
        )
    )
    nodes = nodes.join(sub.select("node_id", "porte_id"), on="node_id", how="left")
    return portes, nodes


# ----------------------------------------------------------------------------- main


def main(argv=None):
    import shapely

    ap = argparse.ArgumentParser()
    ap.add_argument("--pbf", type=Path, default=PBF)
    ap.add_argument("--reuse-extract", action="store_true", help="réutilise interim/osm_ways.pkl")
    a = ap.parse_args(argv)
    t0 = time.time()
    INTERIM.mkdir(parents=True, exist_ok=True)
    cache = INTERIM / "osm_ways.pkl"
    if a.reuse_extract and cache.exists():
        ways, signals, poly = pickle.loads(cache.read_bytes())
    else:
        from pyproj import Transformer
        from shapely.ops import transform

        poly_wgs = read_paris_polygon(a.pbf)
        print(f"contour lu ({time.time() - t0:.0f}s)", flush=True)
        ways, signals, poly = read_ways(a.pbf, poly_wgs)
        tr = Transformer.from_crs(4326, 2154, always_xy=True)
        poly_in = transform(tr.transform, poly_wgs)
        cache.write_bytes(pickle.dumps((ways, signals, poly)))
        shapely.to_wkb(poly_in)  # validation
        print(f"{len(ways)} ways, {len(signals)} feux OSM ({time.time() - t0:.0f}s)", flush=True)
    shapely.prepare(poly)
    nodes, edges, stats = build_graph(ways, signals, lambda x, y: shapely.contains_xy(poly, x, y))
    portes, nodes = find_portes(nodes, edges)
    from pipeline.connectivity import annotate_connectivity, summary

    nodes, edges, portes = annotate_connectivity(nodes, edges, portes)
    stats["connexite"] = summary(nodes, edges, portes)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    edges.write_parquet(OUT_DIR / "network_paris.parquet")
    nodes.write_parquet(OUT_DIR / "network_nodes.parquet")
    portes.write_parquet(OUT_DIR / "portes.parquet")
    stats.update(
        {
            "aretes": edges.height,
            "noeuds": nodes.height,
            "portes": portes.height,
            "duree_s": round(time.time() - t0, 1),
        }
    )
    (OUT_DIR / "network_stats.json").write_text(json.dumps(stats, indent=1))
    print(json.dumps(stats, indent=1))


if __name__ == "__main__":
    main()
