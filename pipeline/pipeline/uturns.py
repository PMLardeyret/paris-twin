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

Restriction explicite (`explicite`) : relation OSM `no_u_turn` ou `only_*` qui interdit le
demi-tour. Décision PM J1 : elle est respectée sans exception ; ni l'impasse ni la reconnexion
ci-dessous ne la rouvrent. Les trajets rendus non routables sont comptés par le moteur.

Exception (`seule_sortie`) : un demi-tour qui est la seule sortie de B dans le graphe compilé
(impasse) est permis, sauf restriction explicite, faute de quoi tout véhicule entré sur e serait
piégé. La table fait foi dans le moteur (mode OSM) ; la borne « tous interdits » du moteur
applique la même exception, sans table. Le motif d'origine reste dans `motif` (préfixé
`seule_sortie;`).

Reconnexion minimale (`reconnexion`, H8 v4) : si les interdictions isolent des arêtes (arête hors de
la plus grande composante fortement connexe du graphe des enchaînements permis), on rouvre, parmi
les demi-tours interdits sans restriction explicite, un ensemble minimal qui ramène dans la
composante principale toutes les arêtes qu'on peut y ramener sans rouvrir de restriction explicite
(cible). Méthode : tous les candidats ouverts, puis test de nécessité par retrait dans l'ordre
(from_edge_id, to_edge_id) ; un candidat est refermé si la cible reste atteinte sans lui. Chaque
demi-tour gardé est donc nécessaire dans la table finale (vérifié de nouveau par `exceptions`).
Cible non atteinte : erreur (aucune sortie silencieuse). Cas typique : petite boucle à sens unique
(raquette, tour d'îlot) classée « chaussée séparée ». Le motif d'origine reste dans `motif`
(préfixé `reconnexion;`). Les arêtes isolées par une restriction explicite (hors cible) sont
listées dans les stats et signalées sur la sortie d'erreur ; le moteur les recompte lui-même et
les inscrit dans la provenance du run.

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
import sys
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
            explicite = no_u is not None or only is not None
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
                    "explicite": explicite,
                    "autorise": (seule and not explicite) or not motifs,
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
            "explicite": pl.Boolean,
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


def _turn_base(edges: pl.DataFrame) -> tuple[int, list[tuple[int, int]]]:
    """Nombre d'arêtes et enchaînements qui ne sont pas des demi-tours (toujours permis)."""
    e = edges.sort("edge_id")
    u, v = e["u"].to_list(), e["v"].to_list()
    out_e = defaultdict(list)
    for k in range(len(u)):
        out_e[u[k]].append(k)
    return len(u), [(a, f) for a in range(len(u)) for f in out_e[v[a]] if v[f] != u[a]]


def isolated_without(
    n: int, base: list[tuple[int, int]], allowed: list[tuple[int, int]], target: np.ndarray, t
) -> list[int]:
    """Arêtes de `target` qui sortent de la composante principale si l'on retire le seul
    demi-tour `t` de `allowed` (test de nécessité par retrait)."""
    cur = _main_scc(n, base + [x for x in allowed if x != t])
    return [int(k) for k in np.flatnonzero(target & ~cur)]


def reconnect(tab: pl.DataFrame, edges: pl.DataFrame) -> tuple[pl.DataFrame, int, list[int]]:
    """Reconnexion minimale (voir module) : permet à nouveau, parmi les demi-tours interdits sans
    restriction explicite, un ensemble minimal qui ramène dans la composante principale toutes
    les arêtes qu'on peut y ramener sans rouvrir de restriction explicite (cible). Renvoie la
    table mise à jour, le nombre de demi-tours examinés par retrait et les arêtes isolées par une
    restriction explicite (hors cible, jamais rouvertes). Lève ValueError si la cible n'est pas
    atteinte (aucune sortie silencieuse)."""
    n, base = _turn_base(edges)
    turns = list(zip(tab["from_edge_id"].to_list(), tab["to_edge_id"].to_list()))
    ok = tab["autorise"].to_list()
    expl = tab["explicite"].to_list() if "explicite" in tab.columns else [False] * len(turns)
    ref = _main_scc(n, base + turns)
    # Cible : tout ce qui est atteignable en rouvrant tous les demi-tours non explicites.
    target = _main_scc(n, base + [t for t, o, x in zip(turns, ok, expl) if o or not x])
    if (target & ~ref).any():
        raise ValueError("reconnexion : la cible dépasse la composante sans interdiction")
    cur = _main_scc(n, base + [t for t, o in zip(turns, ok) if o])
    rec = [False] * len(turns)
    examined = 0
    if (target & ~cur).any():
        # 1. Ouverture : tous les candidats (interdits non explicites), cible atteinte par
        #    construction. 2. Retrait dans l'ordre (from_edge_id, to_edge_id) : un candidat est
        #    refermé si la cible reste atteinte sans lui. Résultat minimal par inclusion : chaque
        #    demi-tour gardé est nécessaire dans la configuration finale (monotonie).
        cand = sorted(
            (i for i in range(len(turns)) if not ok[i] and not expl[i]), key=turns.__getitem__
        )
        opened = set(cand)
        for i in cand:
            examined += 1
            trial = [turns[k] for k in range(len(turns)) if (ok[k] or k in opened) and k != i]
            if not (target & ~_main_scc(n, base + trial)).any():
                opened.discard(i)
        for i in opened:
            ok[i] = rec[i] = True
        cur = _main_scc(n, base + [t for t, o in zip(turns, ok) if o])
        if (target & ~cur).any():
            raise ValueError("reconnexion : cible non atteinte après la passe minimale")
    motif = [("reconnexion;" + m) if r else m for m, r in zip(tab["motif"].to_list(), rec)]
    tab = tab.with_columns(
        pl.Series("reconnexion", rec, dtype=pl.Boolean),
        pl.Series("autorise", ok, dtype=pl.Boolean),
        pl.Series("motif", motif, dtype=pl.Utf8),
    )
    return tab, examined, [int(k) for k in np.flatnonzero(ref & ~target)]


def exceptions(tab: pl.DataFrame, edges: pl.DataFrame, nodes: pl.DataFrame) -> pl.DataFrame:
    """Demi-tours permis contre un motif d'interdiction OSM (impasse ou reconnexion), avec le
    mécanisme, une justification recalculée (nécessité par retrait pour la reconnexion) et
    l'indicateur de nœud de bordure (H8 v4, J1)."""
    e = edges.sort("edge_id")
    name = [n or "(sans nom)" for n in e["name"].to_list()]
    bord = dict(zip(nodes["node_id"].to_list(), nodes["bordure"].to_list()))
    n, base = _turn_base(edges)
    allowed = [
        (a, f) for a, f, o in zip(tab["from_edge_id"], tab["to_edge_id"], tab["autorise"]) if o
    ]
    # Composante principale de la configuration finale ; nécessité recalculée par retrait.
    main = _main_scc(n, base + allowed)
    rows = []
    for r in tab.filter(
        pl.col("autorise") & (pl.col("motif") != "seule_sortie") & (pl.col("motif") != "permis_osm")
    ).iter_rows(named=True):
        a, f, node = r["from_edge_id"], r["to_edge_id"], r["node_id"]
        motif = r["motif"].split(";", 1)[1]
        if r["reconnexion"]:
            iso = isolated_without(n, base, allowed, main, (a, f))
            if not iso:
                raise ValueError(f"reconnexion {a}->{f} non nécessaire (aucune arête isolée)")
            meca = "reconnexion"
            just = (
                f"retiré seul de la table finale, {len(iso)} arête(s) sortent de la composante "
                f"principale ({', '.join(map(str, iso))}) : trajets non routables"
            )
        else:
            meca = "seule_sortie"
            just = (
                f"seule sortie du nœud {node} : sans lui, l'arête {a} n'a aucune issue "
                "(trajets qui en partent non routables, véhicules piégés)"
            )
        rows.append(
            {
                "from_edge_id": a,
                "to_edge_id": f,
                "node_id": node,
                "rue_from": name[a],
                "rue_to": name[f],
                "motif_osm": motif,
                "mecanisme": meca,
                "justification": just,
                "bordure": bool(bord.get(node, False)),
            }
        )
    return pl.DataFrame(
        rows,
        schema={
            "from_edge_id": pl.Int32,
            "to_edge_id": pl.Int32,
            "node_id": pl.Int64,
            "rue_from": pl.Utf8,
            "rue_to": pl.Utf8,
            "motif_osm": pl.Utf8,
            "mecanisme": pl.Utf8,
            "justification": pl.Utf8,
            "bordure": pl.Boolean,
        },
    ).sort("mecanisme", "from_edge_id", "to_edge_id")


def main(argv=None):
    import shapely

    ap = argparse.ArgumentParser()
    ap.add_argument("--pbf", type=Path, default=nw.PBF)
    ap.add_argument("--cache", type=Path, default=nw.INTERIM / "osm_ways.pkl")
    ap.add_argument("--network", type=Path, default=nw.OUT_DIR / "network_paris.parquet")
    ap.add_argument("--nodes", type=Path, default=nw.OUT_DIR / "network_nodes.parquet")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--stats", type=Path, default=STATS)
    ap.add_argument(
        "--exceptions",
        type=Path,
        default=None,
        help="CSV des demi-tours permis contre un motif OSM (rapport H8)",
    )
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
    tab, examines, isolees = reconnect(tab, edges)
    if isolees:
        print(
            f"ATTENTION : {len(isolees)} arête(s) isolée(s) par une restriction explicite "
            f"(jamais rouverte, J1) : {isolees}",
            file=sys.stderr,
        )
    tab.write_parquet(a.out)
    if a.exceptions is not None:
        full = pl.read_parquet(a.network, columns=["edge_id", "name"])
        exceptions(tab, edges.join(full, on="edge_id"), pl.read_parquet(a.nodes)).write_csv(
            a.exceptions
        )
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
        "reconnexion_methode": "minimale_par_retrait_v4",
        "reconnexion_candidats_examines": examines,
        "reconnexion_permis": int(tab["reconnexion"].sum()),
        "aretes_isolees_restriction_explicite": isolees,
        "seule_sortie_permis_malgre_motif": int(
            tab.filter(
                pl.col("seule_sortie") & (pl.col("motif") != "seule_sortie") & pl.col("autorise")
            ).height
        ),
        "seule_sortie_interdits_restriction_explicite": int(
            tab.filter(pl.col("seule_sortie") & pl.col("explicite")).height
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
