"""Fiche de vérification manuelle des appariements (V1.3) -> docs/reports/V1.3_fiche_pm.md.

Usage : uv run python -m pipeline.fiche

Tirage à graine fixe (SEED) : 10 représentants `matched` observés, 20 représentants `ambiguous`
observés (tirés par motif principal, à tour de rôle), 5 sites multimodaux à coordonnées imputées.
Colonnes « juste / faux » laissées vides pour PM.
"""

from __future__ import annotations

import argparse
import json
import random
import re
from pathlib import Path

import polars as pl
from pyproj import Transformer

from pipeline.matching import PROC, ROOT, SEED_FICHE, representatives

N_MATCHED, N_AMBIGUOUS, N_IMPUTED, N_LONG = 10, 20, 5, 5
N_HAUSDORFF_R3 = 15  # archive-v1/1.6_checklist.md


def draw_matched(stations: list[str], n: int, seed: int) -> list[str]:
    return random.Random(seed).sample(sorted(stations), min(n, len(stations)))


def draw_by_reason(items: list[tuple[str, str]], n: int, seed: int) -> list[str]:
    """items : (station, motif principal). Tirage à tour de rôle entre motifs, graine fixe."""
    rng = random.Random(seed)
    pools: dict[str, list[str]] = {}
    for st, reason in sorted(items):
        pools.setdefault(reason, []).append(st)
    for p in pools.values():
        rng.shuffle(p)
    out: list[str] = []
    while len(out) < n and any(pools.values()):
        for key in sorted(pools):
            if pools[key] and len(out) < n:
                out.append(pools[key].pop())
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--edges", type=Path, default=PROC / "sensor_edges.parquet")
    ap.add_argument("--network", type=Path, default=PROC / "network_paris.parquet")
    ap.add_argument("--out", type=Path, default=ROOT / "docs" / "reports" / "V1.3_fiche_pm.md")
    a = ap.parse_args(argv)
    se = pl.read_parquet(a.edges)
    net = pl.read_parquet(
        a.network, columns=["edge_id", "osm_way_id", "name", "highway", "length_m", "geom_xy"]
    )
    netd = {r["edge_id"]: r for r in net.iter_rows(named=True)}
    to_wgs = Transformer.from_crs(2154, 4326, always_xy=True)

    matched = (
        se.filter((pl.col("kind") == "permanent") & pl.col("usable"))
        .unique("station")["station"]
        .to_list()
    )
    amb_all = representatives(se, "ambiguous")
    amb = amb_all.unique("station")
    items = [
        (r["station"], re.sub(r"[\d.]+", "#", r["reasons"].split(";")[0]))
        for r in amb.iter_rows(named=True)
    ]
    pick_m = draw_matched(matched, N_MATCHED, SEED_FICHE)
    pick_a = draw_by_reason(items, N_AMBIGUOUS, SEED_FICHE + 1)
    imp = se.filter((pl.col("kind") == "multimodal") & pl.col("coord_imputee")).unique("station")
    pick_i = draw_matched(imp["station"].to_list(), N_IMPUTED, SEED_FICHE + 2)
    long_m = amb_all.filter(pl.col("matched_assoupli")).unique("station")["station"].to_list()
    pick_l = draw_matched(long_m, N_LONG, SEED_FICHE + 3)
    # Complément R3 : arcs `hausdorff` non déjà tirés en (b), pour atteindre N_HAUSDORFF_R3 au total.
    haus = sorted(st for st, k in items if k.startswith("hausdorff"))
    n_in_b = sum(1 for st in pick_a if st in haus)
    rest = [st for st in haus if st not in pick_a]
    hs = amb.filter(pl.col("station").is_in(haus))
    n_h_gt25 = hs.filter(pl.col("hausdorff_m") > 25).height
    n_pass25 = amb.filter(
        pl.col("reasons")
        .str.split(";")
        .list.eval(pl.element().str.starts_with("hausdorff"))
        .list.all()
        & (pl.col("hausdorff_m") <= 25)
    ).height
    pick_h = draw_matched(rest, max(0, N_HAUSDORFF_R3 - n_in_b), SEED_FICHE + 4)

    def edge_cell(eid: int) -> str:
        e = netd[eid]
        xy = json.loads(e["geom_xy"])
        mid = xy[len(xy) // 2]
        lon, lat = to_wgs.transform(*mid)
        return (
            f"[arête {eid}](https://www.openstreetmap.org/?mlat={lat:.6f}&mlon={lon:.6f}"
            f"#map=19/{lat:.6f}/{lon:.6f}) / [way {e['osm_way_id']}]"
            f"(https://www.openstreetmap.org/way/{e['osm_way_id']}) "
            f"{e['name'] or '(sans nom)'} ({e['highway']}, {e['length_m']:.0f} m)"
        )

    def section(title: str, stations: list[str], kind: str) -> list[str]:
        lines = [
            f"## {title}",
            "",
            (
                "| # | station | libellé | coordonnées (lat, lon) | carte | arête(s) retenue(s) | "
                "distance / motifs | juste | faux |"
            ),
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for n, st in enumerate(stations, 1):
            rows = se.filter((pl.col("kind") == kind) & (pl.col("station") == st)).sort("seq")
            r = rows.row(0, named=True)
            edges = "<br>".join(edge_cell(e) for e in rows["edge_id"].drop_nulls().to_list())
            if kind == "permanent":
                dist = f"Hausdorff {r['hausdorff_m']:.1f} m ; couverture {r['coverage']:.2f}"
            else:
                dist = "pas de segment dans le tampon"
                if r["distance_m"] is not None:
                    dist = f"distance {r['distance_m']:.1f} m"
            if r["reasons"]:
                dist += f" ; {r['reasons']}"
            if r["matched_assoupli"] and not r["usable"]:
                dist += " ; matched seulement en sensibilité (règle assouplie)"
            link = (
                f"[carte](https://www.openstreetmap.org/?mlat={r['lat']:.6f}&mlon={r['lon']:.6f}"
                f"#map=19/{r['lat']:.6f}/{r['lon']:.6f})"
            )
            lines.append(
                f"| {n} | {st} | {r['libelle']} | {r['lat']:.6f}, {r['lon']:.6f} | {link} | "
                f"{edges or '(aucune)'} | {dist} |  |  |"
            )
        return [*lines, ""]

    doc = [
        "# V1.3 - fiche de vérification manuelle des appariements",
        "",
        (
            f"Graine {SEED_FICHE} (`random.Random`, stations triées avant tirage). Générée par "
            "`pipeline/pipeline/fiche.py` depuis `data/processed/sensor_edges.parquet`. Population : "
            "représentants `observe` de l'année 2025."
        ),
        "",
        (
            "Comment : ouvrir « carte » (centre de l'arc du capteur), puis le lien de l'arête "
            "(milieu de l'arête) et le `way` OSM ; vérifier que l'arête est bien la voie de l'arc de "
            "comptage, dans le bon sens de circulation. Cocher « juste » ou « faux » (une seule "
            "colonne), laisser vide si indécidable."
        ),
        "",
        (
            "Règle R3 (ADR-002) : plus de 2 faux sur les 10 `matched` -> Hausdorff 15 m ; plus de 50 % "
            "de justes parmi les ambigus de la strate `hausdorff` -> 25 m ; sinon 20 m maintenu. Le "
            "tirage des ambigus est stratifié par motif principal (non proportionnel). "
            "ATTENTION : la strate `hausdorff` de (b) ne compte que "
            f"{sum(1 for _, k in items if k.startswith('hausdorff'))} arcs tirables sur "
            f"{len(items)} ambigus observés, et seulement {sum(1 for st in pick_a if dict(items)[st].startswith('hausdorff'))} "
            "dans le tirage : R3 (passage à 25 m) ne peut pas se décider sur cette strate seule "
            f"{n_h_gt25} des {len(haus)} arcs `hausdorff` dépassent 25 m ; seuls {n_pass25} ambigus "
            "(motifs tous `hausdorff`, H <= 25 m) passeraient `matched` à 25 m : "
            "un « juste » sur un ambigu ne suffit donc pas pour R3. "
            "(le seuil de >= 15 arcs vient de `archive-v1/1.6_checklist.md`, pas d'ADR-002). "
            f"Le complément (e) tire {len(pick_h)} arcs `hausdorff` supplémentaires (graine "
            f"{SEED_FICHE + 4}) pour atteindre {n_in_b + len(pick_h)} arcs contrôlables avec (b)."
        ),
        "",
        "",
        *section(f"(a) {len(pick_m)} appariements `matched` tirés au hasard", pick_m, "permanent"),
        *section(f"(b) {len(pick_a)} appariements `ambiguous` (par motif)", pick_a, "permanent"),
        *section(
            f"(c) {len(pick_i)} sites multimodaux à coordonnées imputées (D4)", pick_i, "multimodal"
        ),
        *section(
            f"(d) {len(pick_l)} `ambiguous` rattrapables par la règle assouplie (sensibilité)",
            pick_l,
            "permanent",
        ),
        *section(f"(e) {len(pick_h)} arcs `hausdorff` complémentaires (R3)", pick_h, "permanent"),
    ]
    a.out.write_text("\n".join(doc), encoding="utf-8")
    print(a.out, len(pick_m), len(pick_a), len(pick_i))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
