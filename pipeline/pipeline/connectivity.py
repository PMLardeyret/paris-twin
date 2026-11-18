"""Connexité du graphe routier (V1.2 correctif) : composante principale et étiquetage des arêtes hors composante.

`annotate_connectivity(nodes, edges, portes)` ajoute, sans retirer aucune arête (edge_id inchangés) :
- edges.composante_principale : arête dont les deux extrémités sont dans la plus grande composante
  FORTEMENT connexe (SCC) ;
- edges.statut_connexite : `scc` | `acces_porte_entrant` (arête atteinte depuis un nœud de bordure source
  et qui mène à la SCC) | `acces_porte_sortant` (symétrique) | `exclue` ;
- edges.cause_connexite (nulle pour scc et accès) : `poche_bordure` (composante faible isolée contenant un
  nœud de bordure) | `poche_interieure` | `impasse_amont` / `impasse_aval` (mène à / vient de la SCC mais
  depuis une source / vers un puits sans bordure) | `autre_partielle` ;
- edges.acces_lie_a_une_porte : l'accès part d'un nœud de l'une des 39 portes (entrant) ou y arrive
  (sortant) ; faux pour les accès de bordure qui ne sont pas des portes (aucune demande externe) ;
- nodes.composante_principale ; portes.entree_ok / sortie_ok.
Aucune arête n'est corrigée ni ajoutée : l'exclusion est étiquetée, jamais silencieuse.
Usage (rapport, carte, CSV) : uv run python -m pipeline.connectivity [--scan-osm]
"""

from __future__ import annotations

import argparse
import collections
import json
import pickle
from pathlib import Path

import numpy as np
import polars as pl
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import breadth_first_order, connected_components

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
HTML_OUT = ROOT / "docs" / "figures" / "reseau_hors_composante.html"
PBF = ROOT / "data" / "raw" / "osm" / "ile-de-france-latest.osm.pbf"
NEAR_M = 20.0  # choix de travail : rayon de recherche d'une voie non routable voisine (diagnostic)


def _mat(a, b, n):
    return csr_matrix((np.ones(len(a), dtype=np.int8), (a, b)), shape=(n, n))


def _reach(srcs, a, b, n):
    """Nœuds atteignables depuis `srcs` en suivant a -> b (super-source d'indice n)."""
    aa = np.concatenate([a, np.full(len(srcs), n)])
    bb = np.concatenate([b, srcs])
    order = breadth_first_order(_mat(aa, bb, n + 1), n, directed=True, return_predecessors=False)
    r = np.zeros(n, dtype=bool)
    r[order[order < n]] = True
    return r


def analyse(nodes: pl.DataFrame, edges: pl.DataFrame, porte_nodes=frozenset()) -> dict:
    """Statut et cause par arête (alignés sur `edges`), appartenance des nœuds à la SCC."""
    nid = nodes["node_id"].to_numpy()
    assert (nid == np.arange(len(nid))).all(), "node_id doit être 0..N-1"
    n = len(nid)
    u, v = edges["u"].to_numpy(), edges["v"].to_numpy()
    bord = nodes["bordure"].to_numpy()
    _k, lab = connected_components(_mat(u, v, n), directed=True, connection="strong")
    scc = lab == int(np.bincount(lab).argmax())
    sc = np.flatnonzero(scc)
    down, up = _reach(sc, u, v, n), _reach(sc, v, u, n)  # issus de la SCC / menant à la SCC
    indeg, outdeg = np.bincount(v, minlength=n), np.bincount(u, minlength=n)
    bsrc = np.flatnonzero(bord & (indeg == 0) & (outdeg > 0))
    bsnk = np.flatnonzero(bord & (outdeg == 0) & (indeg > 0))
    from_bsrc, to_bsnk = _reach(bsrc, u, v, n), _reach(bsnk, v, u, n)
    isolated = ~(up | down)  # aucun lien orienté avec la SCC
    pk = isolated[u] & isolated[v]
    _kw, lw = connected_components(_mat(u[pk], v[pk], n), directed=False)
    pocket_border = collections.defaultdict(bool)
    for node in np.unique(np.concatenate([u[pk], v[pk]])):
        pocket_border[lw[node]] |= bool(bord[node])
    statut, cause = [], []
    for i in range(len(u)):
        a, b = u[i], v[i]
        c = None
        if scc[a] and scc[b]:
            s = "scc"
        elif from_bsrc[a] and up[b]:
            s = "acces_porte_entrant"
        elif to_bsnk[b] and down[a]:
            s = "acces_porte_sortant"
        else:
            s = "exclue"
            if pk[i]:
                c = "poche_bordure" if pocket_border[lw[a]] else "poche_interieure"
            elif (up[a] and up[b]) or (up[b] and scc[a]):
                c = "impasse_amont"
            elif (down[a] and down[b]) or (down[a] and scc[b]):
                c = "impasse_aval"
            else:
                c = "autre_partielle"
        statut.append(s)
        cause.append(c)
    # accès rattachés à l'une des portes (nœuds de portes passés par `porte_nodes`)
    pn = np.asarray(sorted(porte_nodes), dtype=int)
    psrc = pn[(indeg[pn] == 0) & (outdeg[pn] > 0)] if len(pn) else pn
    psnk = pn[(outdeg[pn] == 0) & (indeg[pn] > 0)] if len(pn) else pn
    from_psrc, to_psnk = _reach(psrc, u, v, n), _reach(psnk, v, u, n)
    lie = [
        bool(
            (s == "acces_porte_entrant" and from_psrc[u[i]])
            or (s == "acces_porte_sortant" and to_psnk[v[i]])
        )
        for i, s in enumerate(statut)
    ]
    return {"scc_nodes": scc, "statut": statut, "cause": cause, "u": u, "v": v, "lie": lie}


def annotate_connectivity(
    nodes: pl.DataFrame, edges: pl.DataFrame, portes: pl.DataFrame | None = None
):
    pnodes = (
        {i for ids in portes["node_ids"].to_list() for i in ids}
        if portes is not None and portes.height
        else set()
    )
    r = analyse(nodes, edges, pnodes)
    edges = edges.with_columns(
        pl.Series("acces_lie_a_une_porte", r["lie"], dtype=pl.Boolean),
        pl.Series("composante_principale", [s == "scc" for s in r["statut"]], dtype=pl.Boolean),
        pl.Series("statut_connexite", r["statut"], dtype=pl.Utf8),
        pl.Series("cause_connexite", r["cause"], dtype=pl.Utf8),
    )
    nodes = nodes.with_columns(pl.Series("composante_principale", r["scc_nodes"], dtype=pl.Boolean))
    if portes is not None and portes.height:
        u, v, st, scc = r["u"], r["v"], np.array(r["statut"]), r["scc_nodes"]
        ent, sor = [], []
        for ids in portes["node_ids"].to_list():
            ids = np.asarray(ids)
            ent.append(
                bool(scc[ids].any() or (np.isin(u, ids) & (st == "acces_porte_entrant")).any())
            )
            sor.append(
                bool(scc[ids].any() or (np.isin(v, ids) & (st == "acces_porte_sortant")).any())
            )
        portes = portes.with_columns(
            pl.Series("entree_ok", ent, dtype=pl.Boolean),
            pl.Series("sortie_ok", sor, dtype=pl.Boolean),
        )
    return nodes, edges, portes


def summary(nodes: pl.DataFrame, edges: pl.DataFrame, portes: pl.DataFrame | None) -> dict:
    d = {
        "noeuds": nodes.height,
        "aretes": edges.height,
        "noeuds_scc": int(nodes["composante_principale"].sum()),
        "aretes_scc": int(edges["composante_principale"].sum()),
        "acces_lies_a_une_porte": {
            k: int((edges["statut_connexite"] == k).__and__(edges["acces_lie_a_une_porte"]).sum())
            for k in ("acces_porte_entrant", "acces_porte_sortant")
        },
        "statuts": dict(sorted(collections.Counter(edges["statut_connexite"]).items())),
        "causes_exclusion": dict(
            sorted(collections.Counter(edges["cause_connexite"].drop_nulls()).items())
        ),
    }
    if portes is not None and portes.height:
        d["portes"] = portes.height
        d["portes_entree_ok"] = int(portes["entree_ok"].sum())
        d["portes_sortie_ok"] = int(portes["sortie_ok"].sum())
        d["portes_entree_et_sortie_ok"] = int((portes["entree_ok"] & portes["sortie_ok"]).sum())
    ex = edges.filter(pl.col("statut_connexite") == "exclue")
    d["exclues_par_classe"] = dict(collections.Counter(ex["highway"]).most_common())
    d["exclues_peripherique"] = int(ex["peripherique"].sum())
    return d


# ----------------------------------------------------------------------------- diagnostic OSM (rapport)


def scan_nonroutable(pbf: Path, cache: Path):
    """Ways `highway` non retenus par le réseau (service, piéton, accès interdit...) dans l'emprise."""
    import osmium
    from pyproj import Transformer

    ways, _sig, poly = pickle.loads((PROC / "interim" / "osm_ways.pkl").read_bytes())
    minx, miny, maxx, maxy = poly.bounds
    tr = Transformer.from_crs(4326, 2154, always_xy=True)
    rout = {w["id"] for w in ways}
    out = []
    proc = (
        osmium.FileProcessor(str(pbf), osmium.osm.NODE | osmium.osm.WAY)
        .with_locations()
        .with_filter(osmium.filter.KeyFilter("highway"))
    )
    for o in proc:
        if not o.is_way() or o.id in rout:
            continue
        try:
            lon, lat = [n.lon for n in o.nodes], [n.lat for n in o.nodes]
        except osmium.InvalidLocationError:
            continue
        x, y = tr.transform(lon, lat)
        x, y = np.asarray(x), np.asarray(y)
        if x.max() < minx or x.min() > maxx or y.max() < miny or y.min() > maxy:
            continue
        keep = ("highway", "access", "motor_vehicle", "vehicle", "motorcar", "oneway")
        t = {k: o.tags[k] for k in keep if k in o.tags}
        out.append((o.id, t, x.tolist(), y.tolist()))
    cache.write_bytes(pickle.dumps(out))
    return out


def diagnose(nodes: pl.DataFrame, edges: pl.DataFrame, nonrout) -> pl.DataFrame:
    """Pour chaque arête exclue : voie non routable voisine (<= NEAR_M) d'une extrémité."""
    from scipy.spatial import cKDTree

    pts, own = [], []
    for i, (_wid, _t, x, y) in enumerate(nonrout):
        pts.extend(zip(x, y, strict=True))
        own.extend([i] * len(x))
    tree, own = cKDTree(np.asarray(pts)), np.asarray(own)
    nx, ny = nodes["x"].to_numpy(), nodes["y"].to_numpy()
    ex = edges.filter(pl.col("statut_connexite") == "exclue")
    voisin = []
    for a, b in zip(ex["u"].to_list(), ex["v"].to_list(), strict=True):
        found = collections.Counter()
        for node in (a, b):
            for j in tree.query_ball_point((nx[node], ny[node]), NEAR_M):
                t = nonrout[own[j]][1]
                lab = t["highway"]
                if any(t.get(k) in ("no", "private") for k in ("access", "motor_vehicle")):
                    lab += " (acces ferme)"
                found[lab] += 1
        voisin.append(found.most_common(1)[0][0] if found else None)
    return ex.with_columns(pl.Series("voie_non_routable_voisine", voisin, dtype=pl.Utf8))


COLORS = {
    "poche_bordure": "#e6550d",
    "poche_interieure": "#d00000",
    "impasse_amont": "#8c2d9c",
    "impasse_aval": "#2ca02c",
    "autre_partielle": "#000000",
    "acces_porte": "#0066cc",
    "scc": "#cccccc",
}


def write_html(edges: pl.DataFrame, out: Path = HTML_OUT) -> None:
    """Carte autonome (canvas, sans fond de carte) : SCC en gris, accès porte en bleu, exclues par cause."""
    groups: dict[str, list] = collections.defaultdict(list)
    for g, s, c in zip(
        edges["geom_xy"], edges["statut_connexite"], edges["cause_connexite"], strict=True
    ):
        key = "scc" if s == "scc" else "acces_porte" if s.startswith("acces") else c
        groups[key].append(np.rint(np.asarray(json.loads(g))).astype(int).flatten().tolist())
    legend = "".join(
        f'<span style="color:{col}">&#9632; {k} ({len(groups[k])})</span>'
        for k, col in COLORS.items()
    )
    data = {"groups": groups, "colors": COLORS}
    html = _TEMPLATE.replace("__LEGEND__", legend).replace(
        "__DATA__", json.dumps(data, separators=(",", ":"))
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"{out} : {out.stat().st_size / 1e6:.2f} Mo")


_TEMPLATE = """<!doctype html><html lang="fr"><meta charset="utf-8">
<title>Réseau hors composante principale</title>
<style>body{font:13px sans-serif;margin:8px}canvas{border:1px solid #888;width:100%;height:80vh;
cursor:grab}.l span{margin-right:12px}</style>
<h3>Arêtes hors de la plus grande composante fortement connexe (V1.2 correctif)</h3>
<div class="l">__LEGEND__ <span>molette = zoom, glisser = déplacer</span></div>
<canvas id="c"></canvas>
<script>
const D=__DATA__;const cv=document.getElementById('c');const g=cv.getContext('2d');
let minx=1e9,maxx=-1e9,miny=1e9,maxy=-1e9;
for(const k in D.groups)for(const s of D.groups[k])for(let i=0;i<s.length;i+=2){
if(s[i]<minx)minx=s[i];if(s[i]>maxx)maxx=s[i];if(s[i+1]<miny)miny=s[i+1];if(s[i+1]>maxy)maxy=s[i+1]}
let S,ox,oy;cv.width=cv.clientWidth;cv.height=cv.clientHeight;
S=Math.min(cv.width/(maxx-minx),cv.height/(maxy-miny));ox=minx;oy=maxy;
function P(x,y){return[(x-ox)*S,(oy-y)*S]}
function draw(){g.clearRect(0,0,cv.width,cv.height);
const order=['scc','acces_porte','impasse_amont','impasse_aval','autre_partielle','poche_bordure','poche_interieure'];
for(const k of order){const L=D.groups[k]||[];g.strokeStyle=D.colors[k];g.lineWidth=k=='scc'?1:3;g.beginPath();
for(const s of L){let a=P(s[0],s[1]);g.moveTo(a[0],a[1]);
for(let i=2;i<s.length;i+=2){a=P(s[i],s[i+1]);g.lineTo(a[0],a[1])}}g.stroke()}}
draw();
cv.onwheel=e=>{e.preventDefault();const r=cv.getBoundingClientRect(),px=e.clientX-r.left,py=e.clientY-r.top;
const wx=ox+px/S,wy=oy-py/S,f=e.deltaY<0?1.2:1/1.2;S*=f;ox=wx-px/S;oy=wy+py/S;draw()};
let dr=null;cv.onmousedown=e=>dr=[e.clientX,e.clientY];window.onmouseup=()=>dr=null;
cv.onmousemove=e=>{if(!dr)return;ox-=(e.clientX-dr[0])/S;oy+=(e.clientY-dr[1])/S;dr=[e.clientX,e.clientY];draw()};
</script></html>
"""


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--network-dir", type=Path, default=PROC)
    ap.add_argument("--scan-osm", action="store_true", help="voies non routables voisines")
    ap.add_argument("--pbf", type=Path, default=PBF)
    a = ap.parse_args(argv)
    nodes = pl.read_parquet(a.network_dir / "network_nodes.parquet")
    edges = pl.read_parquet(a.network_dir / "network_paris.parquet")
    portes = pl.read_parquet(a.network_dir / "portes.parquet")
    d = summary(nodes, edges, portes)
    ex = edges.filter(pl.col("statut_connexite") == "exclue")
    cols = [
        "edge_id", "u", "v", "highway", "name", "oneway", "length_m", "peripherique",
        "statut_connexite", "cause_connexite", "osm_way_id",
    ]  # fmt: skip
    if a.scan_osm:
        cache = a.network_dir / "interim" / "nonroutable.pkl"
        nonrout = (
            pickle.loads(cache.read_bytes()) if cache.exists() else scan_nonroutable(a.pbf, cache)
        )
        ex = diagnose(nodes, edges, nonrout)
        cols.append("voie_non_routable_voisine")
        d["voisine_par_cause"] = {
            c: dict(
                collections.Counter(
                    ex.filter(pl.col("cause_connexite") == c)[
                        "voie_non_routable_voisine"
                    ].fill_null("aucune")
                ).most_common(6)
            )
            for c in sorted(set(ex["cause_connexite"]))
        }
    ex.select(cols).write_csv(a.network_dir / "reseau_hors_composante.csv")
    (a.network_dir / "connectivity_stats.json").write_text(
        json.dumps(d, indent=1, ensure_ascii=False)
    )
    write_html(edges)
    print(json.dumps(d, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
