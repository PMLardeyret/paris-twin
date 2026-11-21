"""V1.9 : export des données de la visualisation web statique (web/data/*.js).

Tout est écrit en scripts `window.TWIN_*` (et non en JSON chargé par fetch) pour que web/index.html
s'ouvre sans serveur (file://) comme via `python -m http.server`. Coordonnées en Lambert-93 (m),
relatives à une origine, en décimètres entiers.

Sources : sortie assemblée des fenêtres horaires V1.8 (heures >= 1 : la heure 0 n'a pas de chauffe),
`counts.parquet` + `sensor_edges_v2.parquet` via `calib_report.SENSORS` (lignes `usable` seulement), réseau V1.2, carrefours V1.3,
secteurs candidats V1.4. Demande PROVISOIRE, moteur V1, pas de calage : aucune conclusion.
"""

from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path

import numpy as np
import polars as pl

from pipeline import calib_report as cr
from pipeline.demand_provisional import jours_retenus
from pipeline.sectors import WINDOW_M
from pipeline.splits_guard import check_demand_artifact, restrict_days

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
WEB_DATA = ROOT / "web" / "data"
RUN = cr.RUN
LABEL = "demande PROVISOIRE, moteur V1, pas de calage, aucune conclusion"
NODATA = 255  # octet « pas de donnée »
QMAX = 254  # occupation 0..1 -> 0..254
HOUR_MIN = 1  # fenêtre de chauffe : l'heure 0 n'a pas de chauffe, écartée
CLASSES = {"motorway": 0, "trunk": 1, "primary": 2, "secondary": 3, "tertiary": 4}


def hw_class(h: str | None) -> int:
    """Classe d'arête pour le style (0 = autoroute/périphérique ... 5 = autres)."""
    base = (h or "").replace("_link", "")
    return CLASSES.get(base, 5)


def parse_geom(s: str) -> list[list[float]]:
    return json.loads(s)


def edges_payload(net: pl.DataFrame) -> tuple[dict, list[int]]:
    """Arêtes triées par edge_id ; géométrie en décimètres relatifs à l'origine."""
    net = net.sort("edge_id")
    geoms = [parse_geom(g) for g in net["geom_xy"].to_list()]
    allx = [p[0] for g in geoms for p in g]
    ally = [p[1] for g in geoms for p in g]
    ox, oy = float(np.floor(min(allx))), float(np.floor(min(ally)))
    out = []
    for g, hw, lanes, per in zip(
        geoms,
        net["highway"].to_list(),
        net["lanes"].to_list(),
        net["peripherique"].to_list(),
        strict=True,
    ):
        flat: list[int] = []
        for x, y in g:
            flat += [round((x - ox) * 10), round((y - oy) * 10)]
        cls = 0 if per else hw_class(hw)
        out.append([cls, int(lanes or 1), flat])
    ids = net["edge_id"].to_list()
    return {"origin": [ox, oy], "unit_m": 0.1, "edges": out}, ids


def state_bytes(sim: pl.DataFrame, ids: list[int], hours: list[int]) -> bytes:
    """Un octet par arête et par tranche : occupation moyenne des graines (0..1 -> 0..254),
    255 = pas de donnée. Ordre : tranche majeure, arête (ordre de `ids`) mineure."""
    mean = sim.group_by("edge_id", "hour").agg(o=pl.col("occupancy").mean())
    pos = {e: i for i, e in enumerate(ids)}
    buf = np.full((len(hours), len(ids)), NODATA, dtype=np.uint8)
    hidx = {h: i for i, h in enumerate(hours)}
    for e, h, o in mean.select("edge_id", "hour", "o").iter_rows():
        if e in pos and h in hidx and o is not None and np.isfinite(o):
            buf[hidx[h], pos[e]] = round(min(max(o, 0.0), 1.0) * QMAX)
    return buf.tobytes()


def sensors_payload(
    sim: pl.DataFrame, sensors: pl.DataFrame, net: pl.DataFrame, days: list, counts: Path, hours
) -> list[dict]:
    """Par station `usable` (permanente) : position, débit observé et simulé par heure."""
    from pyproj import Transformer

    se = cr.station_edges(sensors)
    obs = cr.observed(counts, se["iu_ac"].unique().to_list(), days)
    ssim = cr.station_sim(sim, se)
    msim = ssim.group_by("iu_ac", "hour").agg(m=pl.col("m").mean(), o=pl.col("occ_sim").mean())
    j = obs.join(msim, on=["iu_ac", "hour"], how="inner").filter(pl.col("hour").is_in(hours))
    meta = (
        sensors.filter(pl.col("usable") & pl.col("iu_ac").is_not_null())
        .group_by(pl.col("iu_ac").cast(pl.Int64))
        .agg(
            lat=pl.col("lat").first(), lon=pl.col("lon").first(), libelle=pl.col("libelle").first()
        )
    )
    tr = Transformer.from_crs(4326, 2154, always_xy=True)
    hidx = {h: i for i, h in enumerate(hours)}
    out = []
    for sid, grp in j.group_by("iu_ac"):
        iu = sid[0]
        row = meta.filter(pl.col("iu_ac") == iu)
        if row.height == 0 or row["lat"][0] is None:
            continue
        x, y = tr.transform(row["lon"][0], row["lat"][0])
        c = [None] * len(hours)
        m = [None] * len(hours)
        for h, cc, mm in grp.select("hour", "c", "m").iter_rows():
            c[hidx[h]] = round(cc, 1)
            m[hidx[h]] = round(mm, 1)
        out.append(
            {
                "id": int(iu),
                "x": round(x, 1),
                "y": round(y, 1),
                "name": row["libelle"][0],
                "c": c,
                "m": m,
            }
        )
    out.sort(key=lambda d: d["id"])
    return out


def sectors_payload(sect: pl.DataFrame) -> list[dict]:
    return [
        {
            "rang": int(r["rang"]),
            "x": float(r["x_min"]),
            "y": float(r["y_min"]),
            "w": WINDOW_M,
            "stations": int(r["stations"]),
            "carrefours": int(r["carrefours"]),
            "voies": r["voies_principales"],
        }
        for r in sect.iter_rows(named=True)
    ]


def junctions_payload(ix: pl.DataFrame) -> list[list[float]]:
    """Carrefours à feux (toutes lignes de `intersections`) : [x, y, signal_osm]."""
    return [
        [round(x, 1), round(y, 1), int(s)]
        for x, y, s in ix.select("x", "y", "signal_osm").iter_rows()
    ]


def write_js(path: Path, var: str, obj) -> int:
    txt = f"window.{var}=" + json.dumps(obj, separators=(",", ":"), ensure_ascii=False) + ";\n"
    path.write_text(txt, encoding="utf-8")
    return path.stat().st_size


def export(run: Path = RUN, out: Path = WEB_DATA, counts: Path = cr.COUNTS) -> dict:
    check_demand_artifact()  # refus d'une demande construite avec un autre split (ou sans)
    out.mkdir(parents=True, exist_ok=True)
    sim = pl.read_parquet(run)
    hours = sorted(h for h in sim["hour"].unique().to_list() if h >= HOUR_MIN)
    sim = sim.filter(pl.col("hour").is_in(hours))
    net = pl.read_parquet(cr.NETWORK)
    edges, ids = edges_payload(net)
    state = state_bytes(sim, ids, hours)
    sensors = pl.read_parquet(cr.SENSORS)
    days = restrict_days(jours_retenus(2025))  # garde-fou splits
    sens = sensors_payload(sim, sensors, net, days, counts, hours)
    sect = pl.read_parquet(PROC / "secteurs_candidats.parquet")
    ix = pl.read_parquet(PROC / "intersections.parquet")
    meta = {
        "label": LABEL,
        "hours": hours,
        "n_edges": len(ids),
        "n_hours": len(hours),
        "slot": "heure (fenêtres horaires V1.8 ; pas de tranche de 15 min dans la source)",
        "occ_quant": QMAX,
        "nodata": NODATA,
        "seeds": sorted(sim["seed"].unique().to_list()),
        "n_days_obs": len(days),
        "junctions_label": "reconstructed",
        "junctions_note": "feux estimés (Webster), aucun relevé terrain",
    }
    sizes = {
        "meta.js": write_js(out / "meta.js", "TWIN_META", meta),
        "network.js": write_js(out / "network.js", "TWIN_NET", edges),
        "sensors.js": write_js(out / "sensors.js", "TWIN_SENSORS", sens),
        "sectors.js": write_js(out / "sectors.js", "TWIN_SECTORS", sectors_payload(sect)),
        "junctions.js": write_js(out / "junctions.js", "TWIN_JUNCTIONS", junctions_payload(ix)),
    }
    b64 = base64.b64encode(state).decode("ascii")
    (out / "state.js").write_text(f'window.TWIN_STATE="{b64}";\n', encoding="ascii")
    (out / "state.bin").write_bytes(state)
    sizes["state.js"] = (out / "state.js").stat().st_size
    sizes["state.bin"] = len(state)
    return {"sizes": sizes, "n_sensors": len(sens), "hours": hours, "n_edges": len(ids)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", type=Path, default=RUN)
    ap.add_argument("--out", type=Path, default=WEB_DATA)
    a = ap.parse_args(argv)
    r = export(a.run.resolve(), a.out.resolve())
    print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    main()
