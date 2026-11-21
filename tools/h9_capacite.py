"""H9 (decision PM J5) : audit de capacite, DONNEES SEULEMENT (aucune simulation).

Pour chaque arete `usable` (capteur permanent apparie, `observe=true`, representant) des stations
de CALAGE, compare le debit horaire observe au 99e centile (jours de calage seulement) a la
capacite d'ecoulement statique du moteur :

    capacite (veh/h) = debit de saturation x voies x part de vert effectif (g/C)

reproduite a l'identique du moteur (constantes du fichier de parametres des runs) :
- `EdgeConsts::new` (engine/core/src/network.rs:107-119) : cap_vps = s x voies x capacity_factor,
  capacity_factor = 1 a la lecture du Parquet (network.rs:593), voies = max(lanes, 1) (:590) ;
- credit d'ecoulement = cap x part de vert du pas (engine/core/src/sim.rs:588-603) ;
- feux : `SignalTable::reconstruct` (engine/core/src/signals.rs:269-294, appele par
  engine/cli/src/main.rs:393), deux phases par axe (`split_two_phases`, :174-197), Webster
  (:115-170), vert effectif g = G + jaune + rouge integral - temps perdu (:65-80). Tous les plans
  sont `reconstructed` (hypothese Webster par classe de voie, y de conception NON SOURCE).

Jours et stations : UNIQUEMENT via `pipeline.splits_guard` (le fichier de splits n'est jamais lu
ici) ; refus si le split est absent (sinon tout serait vu).

Usage (depuis la racine du depot) :
  uv run --project pipeline python tools/h9_capacite.py [--check-run DOSSIER]
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from pipeline import demand_provisional, splits_guard

PROC = ROOT / "data" / "processed"
POINTE = [8, 9, 17, 18, 19]  # pointe du projet (pipeline/pipeline/calib_report.py:76)
CENTILE = 0.99
CENTILES_SENSIB = (0.95, 0.99, 1.0)
# Sensibilite « premier feu aval sur le meme axe » : distance maximale parcourue (m).
# Choix de travail NON SOURCE (docs/params_proposal.toml [audit_h9.corridor_max_m]).
CORRIDOR_MAX_M = 500.0
# Diagnostic de series dupliquees entre stations (constat, ne filtre rien dans le resultat
# principal). Choix de travail NON SOURCES (docs/params_proposal.toml [audit_h9.dup_*]).
DUP_Q_MIN = 50.0  # heures comparees : q >= 50 veh/h (evite les egalites triviales de petits debits)
DUP_PART_MIN = 0.95  # part d'heures identiques (sur la station la moins couverte)
DUP_HEURES_MIN = 500  # heures communes identiques minimales


def duplicate_groups(obs: pl.LazyFrame) -> dict[int, int]:
    """Station -> plus petit iu_ac de son groupe de series identiques (composantes connexes)."""
    c = obs.filter(pl.col("q") >= DUP_Q_MIN).select("iu_ac", "t", "q").collect()
    n = c.group_by("iu_ac").agg(n=pl.len())
    j = (
        c.join(c, on=["t", "q"])
        .filter(pl.col("iu_ac") < pl.col("iu_ac_right"))
        .group_by("iu_ac", "iu_ac_right")
        .agg(m=pl.len())
        .join(n, on="iu_ac")
        .join(n.rename({"iu_ac": "iu_ac_right", "n": "n_r"}), on="iu_ac_right")
        .filter(
            (pl.col("m") >= DUP_HEURES_MIN)
            & (pl.col("m") / pl.min_horizontal("n", "n_r") >= DUP_PART_MIN)
        )
        .sort("iu_ac", "iu_ac_right")
    )
    par: dict[int, int] = {}

    def root(x: int) -> int:
        while par.get(x, x) != x:
            x = par[x]
        return x

    for a, b in j.select("iu_ac", "iu_ac_right").iter_rows():
        ra, rb = root(a), root(b)
        if ra != rb:
            par[max(ra, rb)] = min(ra, rb)
    members = set(j["iu_ac"].to_list()) | set(j["iu_ac_right"].to_list())
    return {s: root(s) for s in sorted(members)}


def corridor_caps(net: pl.DataFrame, nodes: pl.DataFrame, cap: list[float], feu: list[bool]):
    """Pour chaque arete : capacite du premier feu rencontre en aval en suivant les aretes de meme
    nom (successeur de plus petit changement de cap, demi-tour exclu), dans CORRIDOR_MAX_M ; la
    capacite de l'arete elle-meme si elle porte le feu. None si aucun feu atteint."""
    index = {v: i for i, v in enumerate(nodes["node_id"].to_list())}
    xy = list(zip(nodes["x"].to_list(), nodes["y"].to_list()))
    frm = [index[u] for u in net["u"].to_list()]
    to = [index[v] for v in net["v"].to_list()]
    name = net["name"].to_list()
    length = net["length_m"].to_list()
    out = defaultdict(list)
    for i, f in enumerate(frm):
        out[f].append(i)

    def head(e: int) -> float:
        (x0, y0), (x1, y1) = xy[frm[e]], xy[to[e]]
        return math.degrees(math.atan2(y1 - y0, x1 - x0))

    def turn(a: int, b: int) -> float:
        d = abs(head(a) - head(b)) % 360.0
        return min(d, 360.0 - d)

    def first(e: int):
        dist, cur, seen = 0.0, e, {e}
        while True:
            if feu[cur]:
                return cur, dist
            nm = name[cur]
            succ = [f for f in out[to[cur]] if name[f] == nm and nm and to[f] != frm[cur]]
            if not succ:
                return None, dist
            nxt = min(succ, key=lambda f: (turn(cur, f), f))
            dist += length[cur]
            if nxt in seen or dist > CORRIDOR_MAX_M:
                return None, dist
            seen.add(nxt)
            cur = nxt

    return first


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ----------------------------------------------------------------------------- capacite moteur


def design_y(dfr: dict, highway: str) -> float:
    """params.rs:162-170 : `_link` ramene a la classe mere, sinon `default`."""
    base = highway
    while base.endswith("_link"):  # trim_end_matches
        base = base[: -len("_link")]
    return float(dfr.get(base, dfr["default"]))


def green_ratios(net: pl.DataFrame, nodes: pl.DataFrame, inter: pl.DataFrame, sig: dict) -> dict:
    """g/C effectif par indice d'arete (absent = sans feu, g/C = 1) et cycle par noeud."""
    nid = nodes["node_id"].to_list()
    index = {v: i for i, v in enumerate(nid)}
    xy = list(zip(nodes["x"].to_list(), nodes["y"].to_list()))
    signalized = [False] * len(nid)
    for v in inter["node_id"].to_list():
        signalized[index[int(v)]] = True
    frm = [index[u] for u in net["u"].to_list()]
    to = [index[v] for v in net["v"].to_list()]
    lanes = [max(int(x), 1) for x in net["lanes"].to_list()]
    hw = net["highway"].fill_null("").to_list()
    in_edges = defaultdict(list)
    for i, t in enumerate(to):
        in_edges[t].append(i)  # ordre des lignes, comme network.rs:157

    def axis(e: int) -> float:  # network.rs:527-532
        (x0, y0), (x1, y1) = xy[frm[e]], xy[to[e]]
        return math.degrees(math.atan2(y1 - y0, x1 - x0)) % 180.0

    ye, ar, lost = sig["yellow_s"], sig["all_red_s"], sig["lost_time_per_phase_s"]
    gmin, cmin, cmax = sig["min_green_s"], sig["cycle_min_s"], sig["cycle_max_s"]
    gc, plan_of = {}, {}
    for node in range(len(nid)):
        ins = in_edges.get(node, [])
        if not signalized[node] or not ins:
            continue
        # reference : plus grand nombre de voies, egalite -> plus petit indice (signals.rs:178-183)
        ref = min(ins, key=lambda e: (-lanes[e], e))
        ra = axis(ref)
        groups = [[], []]
        for e in ins:
            d = abs(axis(e) - ra)
            d = min(d, 180.0 - d)
            groups[0 if d <= 45.0 else 1].append(e)
        y = [
            max([design_y(sig["design_flow_ratio"], hw[e]) for e in g], default=0.0) for g in groups
        ]
        y = [max(0.0, v) for v in y]  # fold(0.0, f64::max)
        n = len(y)
        yt = sum(y)
        if yt >= 0.95:
            c = cmax
        else:
            c = min(max((1.5 * n * lost + 5.0) / (1.0 - yt), cmin), cmax)
        a = ye + ar - lost
        fixed = sum(gmin for v in y if v <= 0.0)
        n_var = sum(1 for v in y if v > 0.0)
        y_var = sum(v for v in y if v > 0.0)
        d_var = c - n * (ye + ar) - fixed
        if n_var == 0 or d_var <= 0.0:
            raise ValueError(f"noeud {nid[node]} : cycle trop court (le moteur refuserait)")
        g_eff_total = d_var + n_var * a
        greens = [gmin if v <= 0.0 else max(g_eff_total * v / y_var - a, gmin) for v in y]
        cycle = sum(g + ye + ar for g in greens)
        for k, g in enumerate(greens):
            eff = g + ye + ar - lost
            for e in groups[k]:
                gc[e] = eff / cycle
                plan_of[e] = (nid[node], cycle, y[k], len(groups[1]) == 0)
    return {"gc": gc, "plan": plan_of}


# ----------------------------------------------------------------------------- observe


def scope():
    sc = splits_guard.calage_scope()
    if sc is None:
        raise SystemExit("fichier de splits absent : refus (tous les jours seraient vus)")
    days = splits_guard.restrict_days(demand_provisional.jours_retenus(2025))
    if set(days) != sc[0]:
        raise SystemExit("jours de calage hors mardi-jeudi 2025 hors vacances : a examiner")
    return sorted(days), sc[1]


def observed(counts: Path, stations: list[int], days: list[dt.date]) -> pl.LazyFrame:
    return (
        pl.scan_parquet(counts)
        .filter(
            pl.col("usable")
            & pl.col("q").is_not_null()
            & pl.col("iu_ac").cast(pl.Int64).is_in(stations)
            & pl.col("t_start_local").dt.date().is_in(days)
        )
        .with_columns(
            iu_ac=pl.col("iu_ac").cast(pl.Int64),
            hour=pl.col("t_start_local").dt.hour().cast(pl.Int32),
            q=pl.col("q").cast(pl.Float64),
        )
        .select("iu_ac", "hour", "q", t="t_start_local")
    )


def q(col: str, p: float) -> pl.Expr:
    return pl.col(col).quantile(p, interpolation="linear")


# ----------------------------------------------------------------------------- carte SVG


def svg_map(net: pl.DataFrame, tab: pl.DataFrame, out: Path, titre: str) -> None:
    geoms = [json.loads(g) for g in net["geom_xy"].to_list()]
    xs = [p[0] for g in geoms for p in g]
    ys = [p[1] for g in geoms for p in g]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    w = 1100.0
    sc = (w - 40) / (x1 - x0)
    h = (y1 - y0) * sc + 110

    def path(g):
        return "M" + " L".join(f"{20 + (x - x0) * sc:.0f},{60 + (y1 - y) * sc:.0f}" for x, y in g)

    classes = [
        ("r ≤ 0,5", lambda r: r <= 0.5, "#9ecae1", 1.4),
        ("0,5 &lt; r ≤ 0,8", lambda r: 0.5 < r <= 0.8, "#3182bd", 1.8),
        ("0,8 &lt; r ≤ 1", lambda r: 0.8 < r <= 1.0, "#fd8d3c", 2.4),
        ("r > 1 (depasse)", lambda r: r > 1.0, "#d7191c", 3.4),
    ]
    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" '
            f'viewBox="0 0 {w:.0f} {h:.0f}" font-family="sans-serif" font-size="13">'
        ),
        '<rect width="100%" height="100%" fill="white"/>',
        f'<text x="20" y="24" font-size="15">{titre}</text>',
        (
            '<text x="20" y="44" fill="#555">r = debit observe P99 (jours de calage) / capacite '
            "moteur (s x voies x g/C) ; calcule ici, tools/h9_capacite.py</text>"
        ),
        '<g fill="none" stroke="#d9d9d9" stroke-width="0.5">',
    ]
    parts += [f'<path d="{path(g)}"/>' for g in geoms]
    parts.append("</g>")
    ratio = dict(zip(tab["edge_id"].to_list(), tab["ratio_p99"].to_list()))
    for lab, f, col, sw in classes:
        ids = [e for e, r in ratio.items() if f(r)]
        parts.append(f'<g fill="none" stroke="{col}" stroke-width="{sw}" stroke-linecap="round">')
        parts += [f'<path d="{path(geoms[e])}"/>' for e in ids]
        parts.append("</g>")
    ly = h - 30
    for k, (lab, f, col, _sw) in enumerate(classes):
        n = sum(1 for r in ratio.values() if f(r))
        x = 20 + k * 260
        parts.append(f'<rect x="{x}" y="{ly - 10}" width="22" height="8" fill="{col}"/>')
        parts.append(f'<text x="{x + 28}" y="{ly}">{lab} ({n} aretes)</text>')
    parts.append("</svg>")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(parts) + "\n", encoding="utf-8")


# ----------------------------------------------------------------------------- principal


def share(df: pl.DataFrame, by: str | list[str], col: str = "depasse_p99") -> list[dict]:
    return (
        df.group_by(by)
        .agg(
            n=pl.len(),
            n_depasse=pl.col(col).sum(),
            part_depasse=pl.col(col).mean(),
            ratio_median=pl.col("ratio_p99").median(),
        )
        .sort(by)
        .to_dicts()
    )


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--network", type=Path, default=PROC / "network_paris.parquet")
    ap.add_argument("--nodes", type=Path, default=PROC / "network_nodes.parquet")
    ap.add_argument("--intersections", type=Path, default=PROC / "intersections.parquet")
    # M2 (DEC-log M1-M6) : v2 = v1 + règle K3 dans `usable` ; v1 conservée
    ap.add_argument("--sensors", type=Path, default=PROC / "sensor_edges_v2.parquet")
    ap.add_argument("--counts", type=Path, default=PROC / "counts.parquet")
    # fichier de parametres effectivement passe au CLI par les runs (provenance H8 : params_v1.json)
    ap.add_argument("--params", type=Path, default=ROOT / "engine/core/tests/data/params_v1.json")
    ap.add_argument("--out-csv", type=Path, default=ROOT / "results/audit/H9_capacite.csv")
    ap.add_argument("--out-json", type=Path, default=ROOT / "results/audit/H9_capacite.json")
    ap.add_argument("--out-svg", type=Path, default=ROOT / "results/audit/H9_capacite_carte.svg")
    ap.add_argument("--check-run", type=Path, default=None, help="dossier d'un run (edges_hourly)")
    a = ap.parse_args(argv)

    params = json.loads(a.params.read_text(encoding="utf-8"))
    s = float(params["supply"]["saturation_flow_vphgpl"])
    sig = params["signals"]

    net = pl.read_parquet(a.network)
    if not (net["edge_id"] == pl.Series(range(net.height))).all():
        raise SystemExit("edge_id != indice de ligne : la correspondance moteur ne tient plus")
    nodes = pl.read_parquet(a.nodes)
    inter = pl.read_parquet(a.intersections)
    gr = green_ratios(net, nodes, inter, sig)

    lanes = [max(int(x), 1) for x in net["lanes"].to_list()]
    eng = pl.DataFrame(
        {
            "edge_id": net["edge_id"].cast(pl.Int32),
            "voies": lanes,
            "g_sur_c": [gr["gc"].get(i, 1.0) for i in range(net.height)],
            "feu": [i in gr["gc"] for i in range(net.height)],
            "noeud_feu": [gr["plan"].get(i, (None,))[0] for i in range(net.height)],
            "cycle_s": [gr["plan"].get(i, (None, None))[1] for i in range(net.height)],
            "phase_seule": [
                gr["plan"].get(i, (None, None, None, False))[3] for i in range(net.height)
            ],
        }
    ).with_columns(
        cap_sans_feu=s * pl.col("voies"),
        cap_vph=s * pl.col("voies") * pl.col("g_sur_c"),
    )

    days, cal_st = scope()
    sens = pl.read_parquet(a.sensors)
    se = (
        sens.filter(
            pl.col("usable")
            & pl.col("observe").fill_null(False)
            & pl.col("iu_ac").is_not_null()
            & pl.col("iu_ac").cast(pl.Int64).is_in(sorted(cal_st))
        )
        .select(pl.col("iu_ac").cast(pl.Int64), "edge_id", "libelle")
        .unique(["iu_ac", "edge_id"])
    )
    n_usable_total = sens.filter(pl.col("usable") & pl.col("iu_ac").is_not_null())[
        "iu_ac"
    ].n_unique()
    stations = se["iu_ac"].unique().sort().to_list()
    obs = observed(a.counts, stations, days)
    st_all = (
        obs.group_by("iu_ac")
        .agg(
            *[q("q", p).alias(f"q_p{round(p * 100)}") for p in CENTILES_SENSIB],
            n_heures=pl.len(),
        )
        .collect()
    )
    st_pt = (
        obs.filter(pl.col("hour").is_in(POINTE))
        .group_by("iu_ac")
        .agg(
            q_pointe_p99=q("q", CENTILE),
            q_pointe_moy=pl.col("q").mean(),
            n_heures_pointe=pl.len(),
        )
        .collect()
    )
    st_h = (
        obs.filter(pl.col("hour").is_in(POINTE))
        .group_by("iu_ac", "hour")
        .agg(q_p99=q("q", CENTILE), q_moy=pl.col("q").mean(), n=pl.len())
        .collect()
    )
    stn = st_all.join(st_pt, on="iu_ac", how="left")

    # arete : debit observe = max sur ses stations (60 aretes partagees par plusieurs stations usable)
    pair = se.join(stn, on="iu_ac", how="inner")
    edge = (
        pair.group_by("edge_id")
        .agg(
            n_stations=pl.col("iu_ac").n_unique(),
            stations=pl.col("iu_ac").sort().cast(pl.String).str.join(";"),
            libelle=pl.col("libelle").sort().first(),
            q_p99=pl.col("q_p99").max(),
            q_p99_min_stations=pl.col("q_p99").min(),
            q_p95=pl.col("q_p95").max(),
            q_max=pl.col("q_p100").max(),
            q_pointe_p99=pl.col("q_pointe_p99").max(),
            q_pointe_moy=pl.col("q_pointe_moy").max(),
            n_heures=pl.col("n_heures").min(),
        )
        .join(eng, on="edge_id")
        .join(
            net.select(
                "edge_id",
                "name",
                "highway",
                "lanes_source",
                "oneway",
                "length_m",
                "secteur",
            ),
            on="edge_id",
        )
        .with_columns(
            ratio_p99=pl.col("q_p99") / pl.col("cap_vph"),
            ratio_p99_sans_feu=pl.col("q_p99") / pl.col("cap_sans_feu"),
            depasse_p99=pl.col("q_p99") > pl.col("cap_vph"),
            depasse_p99_min_stations=pl.col("q_p99_min_stations") > pl.col("cap_vph"),
            depasse_p95=pl.col("q_p95") > pl.col("cap_vph"),
            depasse_max=pl.col("q_max") > pl.col("cap_vph"),
            depasse_pointe_p99=pl.col("q_pointe_p99") > pl.col("cap_vph"),
            depasse_pointe_moy=pl.col("q_pointe_moy") > pl.col("cap_vph"),
            depasse_sans_feu=pl.col("q_p99") > pl.col("cap_sans_feu"),
            depasse_s2000=pl.col("q_p99") > pl.col("cap_vph") * (2000.0 / s),
            depasse_voies_defaut_plus1=pl.when(pl.col("lanes_source") == "default")
            .then(pl.col("q_p99") > s * (pl.col("voies") + 1) * pl.col("g_sur_c"))
            .otherwise(pl.col("q_p99") > pl.col("cap_vph")),
            classe=pl.col("highway").str.replace("_link$", ""),
            osm_double_sens=(pl.col("lanes_source") == "osm") & ~pl.col("oneway"),
        )
        .sort("ratio_p99", descending=True)
    )

    # sensibilite « couloir » : premier feu aval sur le meme axe (nom), CORRIDOR_MAX_M
    cap_l = eng["cap_vph"].to_list()
    first = corridor_caps(net, nodes, cap_l, eng["feu"].to_list())
    fa, da = [], []
    for e in edge["edge_id"].to_list():
        f, d = first(int(e))
        fa.append(f)
        da.append(d if f is not None else None)
    edge = (
        edge.with_columns(
            arete_feu_aval=pl.Series(fa, dtype=pl.Int32),
            dist_feu_aval_m=pl.Series(da, dtype=pl.Float64),
        )
        .with_columns(
            cap_couloir=pl.min_horizontal(
                "cap_vph",
                pl.col("arete_feu_aval").replace_strict(
                    list(range(len(cap_l))),
                    cap_l,
                    default=None,
                    return_dtype=pl.Float64,
                ),
            )
        )
        .with_columns(depasse_couloir=pl.col("q_p99") > pl.col("cap_couloir"))
    )
    # debit de saturation pour lequel 10 % des aretes depasseraient (calcule ici, pas une valeur)
    unit = edge["q_p99"] / (edge["voies"] * edge["g_sur_c"])
    unit_c = edge["q_p99"] / (edge["cap_couloir"] / s)

    # diagnostic : stations aux series identiques ; arete gardee si une de ses stations est
    # la premiere de son groupe (ou hors groupe)
    groups = duplicate_groups(obs)
    redondantes = {k for k, v in groups.items() if k != v}
    garde = [
        any(int(x) not in redondantes for x in sts.split(";")) for sts in edge["stations"].to_list()
    ]
    edge = edge.with_columns(station_redondante=~pl.Series(garde))
    ded = edge.filter(~pl.col("station_redondante"))

    # par heure de pointe : aretes x heure
    eh = (
        se.join(st_h, on="iu_ac")
        .group_by("edge_id", "hour")
        .agg(q_p99=pl.col("q_p99").max(), q_moy=pl.col("q_moy").max())
        .join(eng.select("edge_id", "cap_vph"), on="edge_id")
        .group_by("hour")
        .agg(
            n_aretes=pl.len(),
            part_p99_depasse=(pl.col("q_p99") > pl.col("cap_vph")).mean(),
            part_moy_depasse=(pl.col("q_moy") > pl.col("cap_vph")).mean(),
        )
        .sort("hour")
    )

    # station : goulot de sa chaine (capacite minimale de ses aretes)
    st_lvl = (
        pair.join(eng.select("edge_id", "cap_vph"), on="edge_id")
        .group_by("iu_ac")
        .agg(q_p99=pl.col("q_p99").first(), cap_min=pl.col("cap_vph").min())
        .with_columns(depasse=pl.col("q_p99") > pl.col("cap_min"))
    )

    n = edge.height
    resume = {
        "date": "calcule ici, tools/h9_capacite.py",
        "entrees": {
            "params": {
                "fichier": a.params.resolve().relative_to(ROOT).as_posix(),
                "sha256": sha256(a.params),
            },
            "network": sha256(a.network),
            "nodes": sha256(a.nodes),
            "intersections": sha256(a.intersections),
            "sensor_edges": sha256(a.sensors),
            "counts": sha256(a.counts),
            "splits_sha256": splits_guard.splits_hash(),
        },
        "constantes": {
            "saturation_flow_vphgpl": s,
            **{
                k: sig[k]
                for k in (
                    "yellow_s",
                    "all_red_s",
                    "lost_time_per_phase_s",
                    "min_green_s",
                    "cycle_min_s",
                    "cycle_max_s",
                )
            },
            "design_flow_ratio": sig["design_flow_ratio"],
        },
        "perimetre": {
            "jours_calage": len(days),
            "stations_calage_usable": len(stations),
            "stations_usable_toutes": int(n_usable_total),
            "stations_avec_comptage": int(stn.height),
            "aretes": n,
            "aretes_partagees": int((edge["n_stations"] > 1).sum()),
            "heures_par_station_min": int(stn["n_heures"].min()),
            "heures_par_station_mediane": float(stn["n_heures"].median()),
            "stations_moins_de_100_heures": int((stn["n_heures"] < 100).sum()),
            "aretes_a_feu": int(edge["feu"].sum()),
            "plans_reconstructed_reseau": len({v[0] for v in gr["plan"].values()}),
        },
        "part_depasse": {
            "p99_principal": float(edge["depasse_p99"].mean()),
            "n_depasse_p99": int(edge["depasse_p99"].sum()),
            "sensibilite": {
                k: float(edge[c].mean())
                for k, c in [
                    ("p95", "depasse_p95"),
                    ("max", "depasse_max"),
                    ("p99_min_des_stations_partagees", "depasse_p99_min_stations"),
                    ("pointe_p99", "depasse_pointe_p99"),
                    ("pointe_moyenne", "depasse_pointe_moy"),
                    ("sans_feu_gC_1", "depasse_sans_feu"),
                    ("s_2000_FHWA_ideal", "depasse_s2000"),
                    ("voies_defaut_plus_1_test", "depasse_voies_defaut_plus1"),
                    ("couloir_premier_feu_aval", "depasse_couloir"),
                ]
            },
            "s_pour_10pct_depassements_vphgpl": float(unit.quantile(0.90)),
            "s_pour_10pct_depassements_couloir_vphgpl": float(unit_c.quantile(0.90)),
            "couloir": {
                "aretes_avec_feu_atteint": int(edge["arete_feu_aval"].is_not_null().sum()),
                "dont_feu_sur_l_arete": int(edge["feu"].sum()),
                "distance_mediane_m": float(edge["dist_feu_aval_m"].median()),
                "corridor_max_m": CORRIDOR_MAX_M,
                "par_source_voies": share(edge, "lanes_source", "depasse_couloir"),
                "par_classe": share(edge, "classe", "depasse_couloir"),
            },
            "stations_goulot_de_chaine": float(st_lvl["depasse"].mean()),
            "dedoublonnage_series": {
                "stations_dans_un_groupe": len(groups),
                "groupes": len(set(groups.values())),
                "stations_redondantes": len(redondantes),
                "aretes_gardees": ded.height,
                "part_depasse_p99": float(ded["depasse_p99"].mean()),
                "n_depasse_p99": int(ded["depasse_p99"].sum()),
                "part_depasse_couloir": float(ded["depasse_couloir"].mean()),
                "seuils": [DUP_Q_MIN, DUP_PART_MIN, DUP_HEURES_MIN],
            },
        },
        "par_source_voies": share(edge, "lanes_source"),
        "par_source_voies_et_sens": share(edge, ["lanes_source", "oneway"]),
        "par_classe": share(edge, "classe"),
        "par_highway": share(edge, "highway"),
        "par_feu": share(edge, "feu"),
        "par_voies": share(edge, "voies"),
        "par_heure_pointe": eh.to_dicts(),
        "ratio_quantiles_depassements": {
            str(p): float(edge.filter("depasse_p99")["ratio_p99"].quantile(p))
            for p in (0.25, 0.5, 0.75, 0.9)
        }
        if edge["depasse_p99"].any()
        else {},
        "g_sur_c_aretes_a_feu": {
            str(p): float(edge.filter("feu")["g_sur_c"].quantile(p))
            for p in (0.0, 0.1, 0.5, 0.9, 1.0)
        },
        "pires_10": edge.head(10)
        .select(
            "edge_id",
            "name",
            "libelle",
            "stations",
            "highway",
            "voies",
            "lanes_source",
            "oneway",
            "feu",
            "g_sur_c",
            "cycle_s",
            "cap_vph",
            "q_p99",
            "ratio_p99",
        )
        .to_dicts(),
        "pires_10_couloir": edge.with_columns(r_c=pl.col("q_p99") / pl.col("cap_couloir"))
        .sort("r_c", descending=True)
        .head(10)
        .select(
            "edge_id",
            "name",
            "stations",
            "highway",
            "voies",
            "lanes_source",
            "feu",
            "arete_feu_aval",
            "dist_feu_aval_m",
            "cap_couloir",
            "q_p99",
            "r_c",
        )
        .to_dicts(),
    }

    if a.check_run is not None:
        sim = pl.read_parquet(a.check_run / "edges_hourly.parquet")
        chk = (
            sim.group_by("edge_id")
            .agg(f_max=pl.col("flow_veh").max())
            .join(eng.select("edge_id", "cap_vph", "feu"), on="edge_id")
            .with_columns(r=pl.col("f_max") / pl.col("cap_vph"))
        )
        resume["controle_moteur"] = {
            "run": a.check_run.resolve().relative_to(ROOT).as_posix(),
            "edges_hourly_sha256": sha256(a.check_run / "edges_hourly.parquet"),
            "aretes": chk.height,
            "flux_horaire_max_sur_cap_quantiles_feu": {
                str(p): float(chk.filter("feu")["r"].quantile(p)) for p in (0.5, 0.99, 0.999, 1.0)
            },
            "aretes_feu_flux_sup_cap_plus_2pct": int(
                chk.filter(pl.col("feu") & (pl.col("r") > 1.02)).height
            ),
            "aretes_sans_feu_flux_sup_cap_plus_2pct": int(
                chk.filter(~pl.col("feu") & (pl.col("r") > 1.02)).height
            ),
            "pires_feu": chk.filter("feu").sort("r", descending=True).head(5).to_dicts(),
        }

    a.out_csv.parent.mkdir(parents=True, exist_ok=True)
    edge.with_columns(pl.col("g_sur_c", "ratio_p99").round(4)).write_csv(a.out_csv)
    a.out_json.write_text(
        json.dumps(resume, ensure_ascii=False, indent=1, default=str) + "\n",
        encoding="utf-8",
    )
    svg_map(
        net,
        edge,
        a.out_svg,
        f"H9 : debit P99 observe / capacite moteur, {n} aretes usable des stations de calage "
        f"({edge['depasse_p99'].sum()} au-dessus de 1)",
    )
    print(json.dumps({k: resume[k] for k in ("perimetre", "part_depasse")}, indent=1))


if __name__ == "__main__":
    main()
