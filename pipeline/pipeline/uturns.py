"""Demi-tours permis par OSM (H8, décision PM I3) -> data/processed/uturns_osm.parquet.

Usage : uv run python -m pipeline.uturns [--pbf ...] [--network ...] [--out ...]

Un **demi-tour** du graphe compilé est un enchaînement d'arêtes e -> f au nœud B = aval(e) tel que
aval(f) = amont(e) (retour immédiat au nœud quitté). Le moteur l'interdit par défaut ; il le
permet seulement pour les couples listés ici avec `autorise = true`, c'est-à-dire quand :

1. **pas de chaussée séparée**. Définition (convention OSM : chaque chaussée d'une route à
   chaussées séparées est cartographiée comme un way distinct à sens unique) : e et f viennent de
   deux tronçons compilés distincts, tous deux à sens unique. Le demi-tour traverse alors le
   terre-plein (ou l'îlot) : interdit. Les deux sens d'un même tronçon à double sens, ou un
   tronçon à double sens et un autre tronçon, ne sont pas des chaussées séparées. Limite : le
   tour d'un petit îlot bordé de deux sens uniques (place) est aussi classé « chaussée séparée » ;
2. **aucune restriction OSM ne l'interdit** au nœud : relation `type=restriction` à nœud `via`
   (clé `restriction` ou `restriction:motorcar`, hors `except` contenant `motorcar`) avec
   - `no_u_turn` : from ∈ ways(e), via ∈ nœuds OSM fusionnés en B, to ∈ ways(f) ;
   - `only_*` (sémantique OSM : seul mouvement permis) : from ∈ ways(e), via en B, to ∉ ways(f).

Exception (`seule_sortie`) : un demi-tour qui est la seule sortie de B dans le graphe compilé
(impasse) est toujours permis, quel que soit le motif, faute de quoi tout véhicule entré sur e
serait piégé. Même règle dans le moteur (`Network::turn_allowed`), qui l'applique aussi sans
fichier. Le motif d'origine reste dans `motif` (préfixé `seule_sortie;`).

Reconnexion (`reconnexion`) : si les interdictions isolent des arêtes (arête hors de la plus grande
composante fortement connexe du graphe des enchaînements permis alors qu'elle est dans celle du
graphe sans interdiction), les demi-tours interdits qui partent de ces arêtes ou y mènent sont
permis à nouveau, et l'on recommence jusqu'à stabilité. Cas typique : petite boucle à sens unique
(raquette, tour d'îlot) classée « chaussée séparée » ; sans cela, des trajets deviennent non
routables. Le motif d'origine reste dans `motif` (préfixé `reconnexion;`).

Non appliqué (compté dans les stats) : restrictions à `via` way (mouvements de plusieurs
arêtes, typiquement les demi-tours par la traverse d'un terre-plein, qui ne sont pas des
demi-tours au sens ci-dessus), restrictions conditionnelles (horaires), `restriction:hgv`.

Le graphe est reconstruit depuis le cache `interim/osm_ways.pkl` (mêmes fonctions que
pipeline.network) et comparé ligne à ligne au réseau livré : toute différence est une erreur
(le fichier produit ne vaut que pour ce réseau ; son SHA-256 est consigné dans les stats).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pickle
from collections import defaultdict
from pathlib import Path

import numpy as np
import polars as pl

from pipeline import network as nw

ROOT = Path(__file__).resolve().parents[2]
OUT = nw.OUT_DIR / "uturns_osm.parquet"
STATS = nw.OUT_DIR / "uturns_osm_stats.json"
RESTRICTION_KEYS = ("restriction", "restriction:motorcar")


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def rebuild_edges(ways, signals, inside_fn, short_m=nw.SHORT_EDGE_M):
    """Mêmes étapes que network.build_graph ; renvoie, dans l'ordre des lignes du réseau livré :
    [(osm_u, osm_v, length, osm_way_id, direction, piece_index)], (ways, sens unique) de chaque
    tronçon et les membres OSM de chaque nœud représentant (contraction)."""
    raw = nw.trim_ways(ways, inside_fn)
    pieces = nw.make_pieces(raw, signals)
    outside = {n for p in pieces for n, i in zip(p["nodes"], p["ins"]) if not i}
    pieces = nw.merge_degree2(pieces, signals, frozenset(outside))
    pieces, rep, _ = nw.contract_short(pieces, signals, short_m)
    pieces = nw.merge_degree2(pieces, signals, frozenset(outside))
    members = defaultdict(set)
    for n, r in rep.items():
        members[r].add(n)
    rows = []
    for k, p in enumerate(pieces):
        lf, lb, *_ = nw.lanes_and_speed(p)
        a, b = p["nodes"][0], p["nodes"][-1]
        length = nw._hav(p["x"], p["y"])
        dirs = [(a, b, lf, "fwd")]
        if p["ow"] == 0:
            dirs.append((b, a, lb, "bwd"))
        for u, v, lanes, d in dirs:
            if lanes <= 0:
                continue
            rows.append((u, v, length, p["ways"][0], d, k))
    return rows, [(set(p["ways"]), p["ow"] == 1) for p in pieces], members


def check_same_network(rows, edges: pl.DataFrame, nodes: pl.DataFrame) -> None:
    """Erreur si la reconstruction ne reproduit pas le réseau livré (ordre, nœuds, longueur)."""
    if len(rows) != edges.height:
        raise ValueError(f"reconstruction : {len(rows)} arêtes contre {edges.height} livrées")
    osm_of = dict(zip(nodes["node_id"].to_list(), nodes["osm_id"].to_list()))
    e = edges.sort("edge_id")
    for i, (eid, u, v, ln, w, d) in enumerate(
        zip(
            e["edge_id"].to_list(),
            e["u"].to_list(),
            e["v"].to_list(),
            e["length_m"].to_list(),
            e["osm_way_id"].to_list(),
            e["direction"].to_list(),
        )
    ):
        ru, rv, rl, rw, rd, _ = rows[i]
        if (
            eid != i
            or osm_of[u] != ru
            or osm_of[v] != rv
            or rw != w
            or rd != d
            or abs(rl - ln) > 1e-6
        ):
            raise ValueError(f"reconstruction différente du réseau livré à l'arête {eid}")


def read_restrictions(pbf: Path) -> tuple[list[dict], dict]:
    """Relations de restriction applicables aux voitures ; stats des cas non appliqués."""
    import osmium

    out, stats = [], defaultdict(int)
    proc = osmium.FileProcessor(str(pbf), osmium.osm.RELATION).with_filter(
        osmium.filter.TagFilter(("type", "restriction"))
    )
    for r in proc:
        tags = dict(r.tags)
        val = next((tags[k] for k in RESTRICTION_KEYS if k in tags), None)
        if val is None:
            stats["ignorees_autre_cle"] += 1
            continue
        if "motorcar" in tags.get("except", "").split(";"):
            stats["ignorees_except_motorcar"] += 1
            continue
        frm = [m.ref for m in r.members if m.role == "from" and m.type == "w"]
        to = [m.ref for m in r.members if m.role == "to" and m.type == "w"]
        via_n = [m.ref for m in r.members if m.role == "via" and m.type == "n"]
        via_w = [m.ref for m in r.members if m.role == "via" and m.type == "w"]
        if via_w or len(via_n) != 1:
            stats[f"non_appliquees_via_way_{val}"] += 1
            continue
        out.append({"id": r.id, "val": val, "from": set(frm), "via": via_n[0], "to": set(to)})
    return out, dict(stats)


def uturn_table(rows, piece_ways, members, edges: pl.DataFrame, nodes: pl.DataFrame, restr):
    """Tous les demi-tours du graphe compilé, avec autorisation et motif."""
    osm_of = dict(zip(nodes["node_id"].to_list(), nodes["osm_id"].to_list()))
    e = edges.sort("edge_id")
    u, v = e["u"].to_list(), e["v"].to_list()
    out_e = defaultdict(list)
    for k in range(len(u)):
        out_e[u[k]].append(k)
    by_via = defaultdict(list)
    for r in restr:
        by_via[r["via"]].append(r)
    rec = []
    for a in range(len(u)):
        b_node = v[a]
        mem = members.get(osm_of[b_node], {osm_of[b_node]})
        for f in out_e[b_node]:
            if v[f] != u[a]:
                continue
            same_piece = rows[a][5] == rows[f][5]
            (wa, ow_a), (wf, ow_f) = piece_ways[rows[a][5]], piece_ways[rows[f][5]]
            separee = not same_piece and ow_a and ow_f
            no_u = only = None
            for n in mem:
                for r in by_via.get(n, ()):
                    if not (r["from"] & wa):
                        continue
                    if r["val"] == "no_u_turn" and r["to"] & wf:
                        no_u = r["id"]
                    elif r["val"].startswith("only_") and not (r["to"] & wf):
                        only = r["id"]
            seule = len(out_e[b_node]) == 1
            motifs = []
            if separee:
                motifs.append("chaussee_separee")
            if no_u is not None:
                motifs.append("no_u_turn")
            if only is not None:
                motifs.append("only_autre_mouvement")
            rec.append(
                {
                    "from_edge_id": a,
                    "to_edge_id": f,
                    "node_id": b_node,
                    "meme_troncon_double_sens": same_piece,
                    "relation_no_u_turn": no_u,
                    "relation_only": only,
                    "seule_sortie": seule,
                    "autorise": seule or not motifs,
                    "motif": ";".join((["seule_sortie"] if seule else []) + motifs)
                    if seule or motifs
                    else "permis_osm",
                }
            )
    return pl.DataFrame(
        rec,
        schema={
            "from_edge_id": pl.Int32,
            "to_edge_id": pl.Int32,
            "node_id": pl.Int64,
            "meme_troncon_double_sens": pl.Boolean,
            "relation_no_u_turn": pl.Int64,
            "relation_only": pl.Int64,
            "seule_sortie": pl.Boolean,
            "autorise": pl.Boolean,
            "motif": pl.Utf8,
        },
    )


def _main_scc(n_edges: int, pairs: list[tuple[int, int]]) -> np.ndarray:
    """Masque des arêtes de la plus grande composante fortement connexe du graphe des
    enchaînements (a -> f)."""
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import connected_components

    r = np.fromiter((a for a, _ in pairs), dtype=np.int64, count=len(pairs))
    c = np.fromiter((f for _, f in pairs), dtype=np.int64, count=len(pairs))
    m = csr_matrix((np.ones(len(pairs)), (r, c)), shape=(n_edges, n_edges))
    _, lab = connected_components(m, directed=True, connection="strong")
    return lab == np.bincount(lab).argmax()


def reconnect(tab: pl.DataFrame, edges: pl.DataFrame) -> tuple[pl.DataFrame, int]:
    """Permet à nouveau les demi-tours interdits qui isolent des arêtes (voir module) ; renvoie
    la table mise à jour et le nombre de passes."""
    e = edges.sort("edge_id")
    u, v = e["u"].to_list(), e["v"].to_list()
    out_e = defaultdict(list)
    for k in range(len(u)):
        out_e[u[k]].append(k)
    base = [(a, f) for a in range(len(u)) for f in out_e[v[a]] if v[f] != u[a]]
    turns = list(zip(tab["from_edge_id"].to_list(), tab["to_edge_id"].to_list()))
    ok = tab["autorise"].to_list()
    ref = _main_scc(len(u), base + turns)
    passes = 0
    rec = [False] * len(turns)
    while True:
        cur = _main_scc(len(u), base + [t for t, o in zip(turns, ok) if o])
        bad = ref & ~cur
        if not bad.any():
            break
        passes += 1
        changed = False
        for i, (a, f) in enumerate(turns):
            if not ok[i] and (bad[a] or bad[f]):
                ok[i] = rec[i] = True
                changed = True
        if not changed:
            raise ValueError(f"reconnexion impossible : {int(bad.sum())} arêtes isolées")
    motif = [("reconnexion;" + m) if r else m for m, r in zip(tab["motif"].to_list(), rec)]
    tab = tab.with_columns(
        pl.Series("reconnexion", rec, dtype=pl.Boolean),
        pl.Series("autorise", ok, dtype=pl.Boolean),
        pl.Series("motif", motif, dtype=pl.Utf8),
    )
    return tab, passes


def main(argv=None):
    import shapely

    ap = argparse.ArgumentParser()
    ap.add_argument("--pbf", type=Path, default=nw.PBF)
    ap.add_argument("--cache", type=Path, default=nw.INTERIM / "osm_ways.pkl")
    ap.add_argument("--network", type=Path, default=nw.OUT_DIR / "network_paris.parquet")
    ap.add_argument("--nodes", type=Path, default=nw.OUT_DIR / "network_nodes.parquet")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--stats", type=Path, default=STATS)
    a = ap.parse_args(argv)
    ways, signals, poly = pickle.loads(a.cache.read_bytes())
    shapely.prepare(poly)
    rows, piece_ways, members = rebuild_edges(
        ways, signals, lambda x, y: shapely.contains_xy(poly, x, y)
    )
    edges = pl.read_parquet(
        a.network, columns=["edge_id", "u", "v", "length_m", "osm_way_id", "direction"]
    )
    nodes = pl.read_parquet(a.nodes, columns=["node_id", "osm_id"])
    check_same_network(rows, edges, nodes)
    restr, rstats = read_restrictions(a.pbf)
    tab = uturn_table(rows, piece_ways, members, edges, nodes, restr)
    tab, passes = reconnect(tab, edges)
    tab.write_parquet(a.out)
    stats = {
        "reseau_sha256": _sha256(a.network),
        "noeuds_sha256": _sha256(a.nodes),
        "pbf_sha256": _sha256(a.pbf),
        "sortie_sha256": _sha256(a.out),
        "demi_tours": tab.height,
        "autorises": int(tab["autorise"].sum()),
        "par_motif": {
            r["motif"]: r["len"]
            for r in tab.group_by("motif").len().sort("motif").iter_rows(named=True)
        },
        "reconnexion_passes": passes,
        "reconnexion_permis": int(tab["reconnexion"].sum()),
        "seule_sortie_permis_malgre_motif": int(
            tab.filter(pl.col("seule_sortie") & (pl.col("motif") != "seule_sortie")).height
        ),
        # Relations de toute l'Île-de-France (extrait Geofabrik), pas seulement de Paris.
        "relations_via_noeud_lues_idf": len(restr),
        "relations_via_noeud_appliquees_paris": int(
            tab.filter(
                pl.col("relation_no_u_turn").is_not_null() | pl.col("relation_only").is_not_null()
            )
            .select(pl.concat_list("relation_no_u_turn", "relation_only").explode().drop_nulls())
            .n_unique()
        ),
        "relations_non_appliquees_idf": rstats,
    }
    a.stats.write_text(json.dumps(stats, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(stats, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
