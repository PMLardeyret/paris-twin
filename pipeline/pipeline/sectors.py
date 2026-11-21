"""Carte des secteurs candidats (V1.4).

Usage : uv run python -m pipeline.sectors [--sensors ...] [--network ...] [--out ...] [--html ...]

1. stations `usable` avec debit (`sensor_edges_v2.usable` par defaut, M2 : v1 + regle K3, un seul
   representant par groupe de series dupliquees ; permanents seulement : une station = un point,
   moyenne des milieux de ses aretes appariees) ; carrefours a feux (`intersections.parquet`) ;
2. fenetres carrees de 1 500 m (ADR-001), pas de 250 m, comptees par image integrale ;
3. fenetre valide : >= 30 stations ET >= 20 carrefours (BRIEF V1.4) ;
4. zones distinctes : on prend la meilleure fenetre restante (score), la zone regroupe les fenetres
   valides dont le centre est a <= 750 m (chevauchement >= 50 %), puis on ecarte tout centre a < 2 250 m
   (zones disjointes) ; jusqu'a 6 zones ;
5. classement : score = stations x (1 - part de voies par defaut) x (1 - part de carrefours `loin`).
Aucun axe prefectoral exclu (liste absente). Attribut `secteur` : non touche (vide).
Reseau (defaut, M2 v3) : `network_paris_v12c_v3.parquet` ; part de voies par defaut =
`source_voies == "defaut"` (voir `voies_defaut`) ; V1.4 et v2 lisaient `network_paris.parquet`
(`lanes_source == "default"`).
Sorties (defaut, M2 v3) : data/processed/secteurs_candidats_v3.parquet,
docs/figures/secteurs_candidats_v3.html. V1.4 (`secteurs_candidats.parquet`, capteurs v1 non filtres
par K3) et v2 (`secteurs_candidats_v2.parquet`, capteurs v2, reseau V1.2) sont conservees et jamais
ecrasees par ce defaut. Aucun choix de secteur ici.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
SENSORS = PROC / "sensor_edges_v2.parquet"  # M2 (DEC-log M1-M6)
NETWORK = (
    PROC / "network_paris_v12c_v3.parquet"
)  # M2 v3 : voies corrigees BD TOPO (reseau valide PM)
OUT = PROC / "secteurs_candidats_v3.parquet"  # M2 v3 : nouvelle version, V1.4 et v2 conservees
HTML_OUT = ROOT / "docs" / "figures" / "secteurs_candidats_v3.html"

WINDOW_M = 1500.0  # ADR-001
CELL_M = 250.0  # choix de travail : pas de la grille
MIN_STATIONS = 30  # BRIEF V1.4
MIN_CARREFOURS = 20  # BRIEF V1.4
MEMBER_M = 750.0  # choix de travail : regroupement (chevauchement >= 50 %)
SEPARATION_M = 2250.0  # choix de travail : zones disjointes (750 + 750 + 750)
MAX_ZONES = 6  # BRIEF V1.4

REFS = {  # reperes approximatifs (WGS84), pour la comparaison avec ROADMAP 0e ; non sources
    "Bastille-Nation": (48.8508, 2.3830),
    "Montparnasse": (48.8422, 2.3219),
}


def _grid(x: np.ndarray, y: np.ndarray, x0: float, y0: float, shape: tuple[int, int], w=None):
    """Histogramme 2D (colonne = x, ligne = y) sur cellules de CELL_M."""
    ix = np.floor((x - x0) / CELL_M).astype(int)
    iy = np.floor((y - y0) / CELL_M).astype(int)
    g = np.zeros(shape)
    np.add.at(g, (iy, ix), 1.0 if w is None else w)
    return g


def _window_sum(g: np.ndarray, n: int) -> np.ndarray:
    """Somme glissante n x n (image integrale). Sortie [j, i] = somme des cellules j..j+n-1, i..i+n-1."""
    c = np.zeros((g.shape[0] + 1, g.shape[1] + 1))
    c[1:, 1:] = g.cumsum(0).cumsum(1)
    return c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]


def edge_midpoints(edges: pl.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    xs, ys = [], []
    for g in edges["geom_xy"].to_list():
        p = np.asarray(json.loads(g), dtype=float)
        xs.append(p[:, 0].mean())
        ys.append(p[:, 1].mean())
    return np.asarray(xs), np.asarray(ys)


def compute_windows(
    st_xy, ix_xy, ed_xy, ed_len, ed_default, ix_loin, window_m=WINDOW_M, origin=None
) -> dict:
    """Comptes par fenetre. st_xy, ix_xy, ed_xy : (x, y). Retourne des tableaux [j, i]."""
    allx = np.concatenate([st_xy[0], ix_xy[0], ed_xy[0]])
    ally = np.concatenate([st_xy[1], ix_xy[1], ed_xy[1]])
    x0 = origin[0] if origin else np.floor(allx.min() / CELL_M) * CELL_M
    y0 = origin[1] if origin else np.floor(ally.min() / CELL_M) * CELL_M
    nx = int((allx.max() - x0) // CELL_M) + 1
    ny = int((ally.max() - y0) // CELL_M) + 1
    n = round(window_m / CELL_M)
    shape = (max(ny, n), max(nx, n))
    ws = lambda a: _window_sum(a, n)
    out = {
        "x0": x0,
        "y0": y0,
        "n": n,
        "stations": ws(_grid(*st_xy, x0, y0, shape)),
        "carrefours": ws(_grid(*ix_xy, x0, y0, shape)),
        "loin": ws(_grid(*ix_xy, x0, y0, shape, w=ix_loin.astype(float))),
        "aretes": ws(_grid(*ed_xy, x0, y0, shape)),
        "km": ws(_grid(*ed_xy, x0, y0, shape, w=ed_len / 1000.0)),
        "defaut": ws(_grid(*ed_xy, x0, y0, shape, w=ed_default.astype(float))),
    }
    with np.errstate(invalid="ignore", divide="ignore"):
        out["part_defaut"] = np.where(out["aretes"] > 0, out["defaut"] / out["aretes"], 1.0)
        out["part_loin"] = np.where(out["carrefours"] > 0, out["loin"] / out["carrefours"], 1.0)
    out["score"] = out["stations"] * (1 - out["part_defaut"]) * (1 - out["part_loin"])
    out["valide"] = (out["stations"] >= MIN_STATIONS) & (out["carrefours"] >= MIN_CARREFOURS)
    return out


def pick_zones(w: dict, max_zones=MAX_ZONES, member_m=MEMBER_M, sep_m=SEPARATION_M) -> list[dict]:
    """Zones distinctes par choix glouton sur le score (departage : index le plus petit)."""
    member, sep = int(member_m // CELL_M), int(sep_m // CELL_M)
    avail = w["valide"].copy()
    jj, ii = np.indices(avail.shape)
    zones = []
    while avail.any() and len(zones) < max_zones:
        s = np.where(avail, w["score"], -np.inf)
        j, i = np.unravel_index(np.argmax(s), s.shape)
        near = (np.maximum(abs(jj - j), abs(ii - i)) <= member) & w["valide"]
        zones.append({"j": int(j), "i": int(i), "n_fenetres": int(near.sum()), "members": near})
        avail &= np.maximum(abs(jj - j), abs(ii - i)) > sep
    return zones


def voies_defaut(net: pl.DataFrame) -> np.ndarray:
    """Arete a nombre de voies par defaut : `source_voies == "defaut"` si la colonne existe (reseau
    v12c_v3, correction BD TOPO), sinon `lanes_source == "default"` (reseau V1.2, regle V1.4)."""
    if "source_voies" in net.columns:
        return (net["source_voies"] == "defaut").to_numpy()
    return (net["lanes_source"] == "default").to_numpy()


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sensors", type=Path, default=SENSORS)
    ap.add_argument("--network", type=Path, default=NETWORK)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--html", type=Path, default=HTML_OUT)
    a = ap.parse_args(argv)
    se = pl.read_parquet(a.sensors).filter(
        pl.col("usable") & (pl.col("kind") == "permanent") & pl.col("edge_id").is_not_null()
    )
    net = pl.read_parquet(a.network)
    ixs = pl.read_parquet(PROC / "intersections.parquet")
    emx, emy = edge_midpoints(net)
    net = net.with_columns(pl.Series("mx", emx), pl.Series("my", emy))
    pts = (
        se.join(net.select("edge_id", "mx", "my"), on="edge_id")
        .group_by("station")
        .agg(pl.col("mx").mean().alias("x"), pl.col("my").mean().alias("y"))
        .sort("station")
    )
    w = compute_windows(
        (pts["x"].to_numpy(), pts["y"].to_numpy()),
        (ixs["x"].to_numpy(), ixs["y"].to_numpy()),
        (emx, emy),
        net["length_m"].to_numpy(),
        voies_defaut(net),
        ixs["loin"].to_numpy(),
    )
    zones = pick_zones(w)
    rows = []
    from pyproj import Transformer

    tr = Transformer.from_crs(2154, 4326, always_xy=True)
    for rank, z in enumerate(zones, 1):
        j, i = z["j"], z["i"]
        xa, ya = w["x0"] + i * CELL_M, w["y0"] + j * CELL_M
        cx, cy = xa + WINDOW_M / 2, ya + WINDOW_M / 2
        lon, lat = tr.transform(cx, cy)
        inwin = (net["mx"] >= xa) & (net["mx"] < xa + WINDOW_M) & (net["my"] >= ya)
        inwin &= net["my"] < ya + WINDOW_M
        names = (
            net.filter(inwin & pl.col("name").is_not_null())
            .group_by("name")
            .agg(pl.col("length_m").sum())
            .sort("length_m", descending=True)
            .head(3)["name"]
            .to_list()
        )
        d_ref = {}
        tr_fwd = Transformer.from_crs(4326, 2154, always_xy=True)
        for k, (la, lo) in REFS.items():
            rx, ry = tr_fwd.transform(lo, la)
            d_ref[k] = float(np.hypot(rx - cx, ry - cy) / 1000)
        rows.append(
            {
                "rang": rank,
                "x_min": xa,
                "y_min": ya,
                "centre_lat": lat,
                "centre_lon": lon,
                "stations": int(w["stations"][j, i]),
                "carrefours": int(w["carrefours"][j, i]),
                "km_aretes": float(w["km"][j, i]),
                "part_voies_defaut": float(w["part_defaut"][j, i]),
                "part_carrefours_loin": float(w["part_loin"][j, i]),
                "score": float(w["score"][j, i]),
                "n_fenetres_valides": z["n_fenetres"],
                "voies_principales": " ; ".join(names),
                "dist_Bastille_Nation_km": d_ref["Bastille-Nation"],
                "dist_Montparnasse_km": d_ref["Montparnasse"],
            }
        )
    table = pl.DataFrame(rows)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    table.write_parquet(a.out)
    stats = {
        "fenetres_total": int(w["valide"].size),
        "fenetres_valides": int(w["valide"].sum()),
        "stations_usable_permanentes": pts.height,
        "carrefours": ixs.height,
        "zones": len(zones),
    }
    print(json.dumps(stats))
    with pl.Config(tbl_cols=-1, tbl_width_chars=250, fmt_str_lengths=60):
        print(table)
    write_html(table, net, pts, ixs, a.html)


def write_html(
    table: pl.DataFrame,
    net: pl.DataFrame,
    pts: pl.DataFrame,
    ixs: pl.DataFrame,
    html_out: Path = HTML_OUT,
) -> None:
    """Carte autonome : canvas + donnees embarquees, sans fond de carte ni bibliotheque."""
    seen, segs = set(), []
    for g, u, v in zip(net["geom_xy"], net["u"], net["v"], strict=True):
        key = (min(u, v), max(u, v))
        if key in seen:
            continue
        seen.add(key)
        p = np.rint(np.asarray(json.loads(g))).astype(int)
        segs.append(p.flatten().tolist())
    zones = [
        {
            "r": r["rang"],
            "x": r["x_min"],
            "y": r["y_min"],
            "lbl": f"{r['rang']} - {r['voies_principales'].split(' ; ')[0]}",
        }
        for r in table.iter_rows(named=True)
    ]
    data = {
        "segs": segs,
        "st": np.rint(np.c_[pts["x"].to_numpy(), pts["y"].to_numpy()]).astype(int).tolist(),
        "ix": np.rint(np.c_[ixs["x"].to_numpy(), ixs["y"].to_numpy()]).astype(int).tolist(),
        "zones": zones,
        "w": WINDOW_M,
    }
    cols = [
        ("rang", "Rang"),
        ("voies_principales", "Voies principales"),
        ("stations", "Stations usable"),
        ("carrefours", "Carrefours"),
        ("km_aretes", "km d'arêtes"),
        ("part_voies_defaut", "Voies par défaut"),
        ("part_carrefours_loin", "Carrefours loin"),
        ("score", "Score"),
        ("n_fenetres_valides", "Fenêtres valides"),
    ]
    th = "".join(f"<th>{c[1]}</th>" for c in cols)
    trs = ""
    for r in table.iter_rows(named=True):
        tds = ""
        for k, _ in cols:
            v = r[k]
            if k.startswith("part"):
                v = f"{100 * v:.0f} %"
            elif isinstance(v, float):
                v = f"{v:.1f}"
            tds += f"<td>{v}</td>"
        trs += f"<tr>{tds}</tr>"
    html = (
        _TEMPLATE.replace("__TH__", th)
        .replace("__TR__", trs)
        .replace("__DATA__", json.dumps(data, separators=(",", ":")))
    )
    html_out.parent.mkdir(parents=True, exist_ok=True)
    html_out.write_text(html, encoding="utf-8")
    print(f"{html_out} : {html_out.stat().st_size / 1e6:.2f} Mo")


_TEMPLATE = """<!doctype html><html lang="fr"><meta charset="utf-8">
<title>Secteurs candidats</title>
<style>body{font:13px sans-serif;margin:8px}canvas{border:1px solid #888;width:100%;height:70vh;
cursor:grab}table{border-collapse:collapse;margin-top:8px}td,th{border:1px solid #aaa;padding:2px 6px}
.l span{margin-right:12px}</style>
<h3>Secteurs candidats (V1.4) - fenêtres de 1,5 km, aucun axe préfectoral exclu</h3>
<div class="l"><span style="color:#999">&#9632; arêtes</span><span style="color:#d00">&#9679; stations usable
</span><span style="color:#06c">&#9632; carrefours à feux</span><span>cadre noir = fenêtre de référence
de la zone ; molette = zoom, glisser = déplacer</span></div>
<canvas id="c"></canvas>
<table><tr>__TH__</tr>__TR__</table>
<script>
const D=__DATA__;const cv=document.getElementById('c');const g=cv.getContext('2d');
let xs=D.segs.flatMap(s=>s.filter((_,i)=>i%2==0)),ys=D.segs.flatMap(s=>s.filter((_,i)=>i%2==1));
let x0=Math.min(...xs.slice(0,1e5)),x1=0,y0=0;
let minx=1e9,maxx=-1e9,miny=1e9,maxy=-1e9;for(const v of xs){if(v<minx)minx=v;if(v>maxx)maxx=v}
for(const v of ys){if(v<miny)miny=v;if(v>maxy)maxy=v}
let S,ox,oy;function fit(){cv.width=cv.clientWidth;cv.height=cv.clientHeight;
S=Math.min(cv.width/(maxx-minx),cv.height/(maxy-miny));ox=minx;oy=maxy}
fit();
function P(x,y){return[(x-ox)*S,(oy-y)*S]}
function draw(){g.clearRect(0,0,cv.width,cv.height);g.strokeStyle='#bbb';g.lineWidth=1;g.beginPath();
for(const s of D.segs){let a=P(s[0],s[1]);g.moveTo(a[0],a[1]);
for(let i=2;i<s.length;i+=2){a=P(s[i],s[i+1]);g.lineTo(a[0],a[1])}}g.stroke();
g.fillStyle='#06c';for(const p of D.ix){const a=P(p[0],p[1]);g.fillRect(a[0]-1.5,a[1]-1.5,3,3)}
g.fillStyle='#d00';for(const p of D.st){const a=P(p[0],p[1]);g.beginPath();g.arc(a[0],a[1],2.2,0,7);g.fill()}
g.strokeStyle='#000';g.lineWidth=2;g.font='bold 14px sans-serif';g.fillStyle='#000';
for(const z of D.zones){const a=P(z.x,z.y+D.w),w=D.w*S;g.strokeRect(a[0],a[1],w,w);g.fillText(z.lbl,a[0]+3,a[1]-4)}}
draw();
cv.onwheel=e=>{e.preventDefault();const r=cv.getBoundingClientRect(),px=e.clientX-r.left,py=e.clientY-r.top;
const wx=ox+px/S,wy=oy-py/S,f=e.deltaY<0?1.2:1/1.2;S*=f;ox=wx-px/S;oy=wy+py/S;draw()};
let dr=null;cv.onmousedown=e=>dr=[e.clientX,e.clientY];window.onmouseup=()=>dr=null;
cv.onmousemove=e=>{if(!dr)return;ox-=(e.clientX-dr[0])/S;oy+=(e.clientY-dr[1])/S;dr=[e.clientX,e.clientY];draw()};
</script></html>
"""


if __name__ == "__main__":
    main()
