"""P4-nuit-3 (EXP-023) : figures SVG de l'AG niveau 1, sans dépendance de tracé.

1. `webster_retard_cycle.svg` : retard moyen du balayage exhaustif (meilleure part de vert à
   chaque cycle) en fonction du cycle, pour les deux carrefours isolés ; C0 de Webster et point
   de l'AG. Étiquette : test de vérité, carrefours isolés synthétiques.
2. `convergence_<nom>.svg` : meilleur et médiane par génération d'un journal `run_<graine>.parquet`
   (une figure par journal), avec l'étiquette donnée.

Usage (depuis pipeline/) :
    uv run python ../tools/p4n3_figures.py --webster ../results/ga/p4n3_webster \
        --journal ../results/ga/p4n3_webster/run_1.parquet "test de vérité (synthétique)" \
        --journal ../results/ga/p4n3_fumee/run_1.parquet "NON INTERPRÉTABLE (demande provisoire)" \
        --out ../results/ga
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import polars as pl

W, H, ML, MR, MT, MB = 640, 400, 70, 20, 50, 50
COULEURS = ["#1f4e9c", "#c03030"]


def _echelle(v0: float, v1: float, p0: float, p1: float):
    if v1 == v0:
        v1 = v0 + 1.0
    return lambda v: p0 + (v - v0) * (p1 - p0) / (v1 - v0)


def _svg(titre: str, etiquette: str, corps: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'font-family="sans-serif" font-size="12">\n'
        f'<rect width="{W}" height="{H}" fill="#fff"/>\n'
        f'<text x="{ML}" y="20" font-size="14">{titre}</text>\n'
        f'<text x="{ML}" y="38" fill="#a00">{etiquette}</text>\n{corps}</svg>\n'
    )


def _axes(xs, ys, xlab: str, ylab: str):
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    pad = 0.05 * (y1 - y0 if y1 > y0 else 1.0)
    y0, y1 = y0 - pad, y1 + pad
    fx = _echelle(x0, x1, ML, W - MR)
    fy = _echelle(y0, y1, H - MB, MT)
    c = f'<rect x="{ML}" y="{MT}" width="{W - ML - MR}" height="{H - MT - MB}" fill="none" stroke="#000"/>\n'
    for i in range(6):
        xv = x0 + i * (x1 - x0) / 5
        yv = y0 + i * (y1 - y0) / 5
        c += f'<text x="{fx(xv):.1f}" y="{H - MB + 16}" text-anchor="middle">{xv:.4g}</text>\n'
        c += f'<text x="{ML - 6}" y="{fy(yv) + 4:.1f}" text-anchor="end">{yv:.4g}</text>\n'
    c += f'<text x="{(ML + W - MR) / 2}" y="{H - 10}" text-anchor="middle">{xlab}</text>\n'
    c += f'<text x="14" y="{(MT + H - MB) / 2}" transform="rotate(-90 14 {(MT + H - MB) / 2})" text-anchor="middle">{ylab}</text>\n'
    return fx, fy, c


def _ligne(fx, fy, xs, ys, couleur: str, tirets: bool = False) -> str:
    pts = " ".join(f"{fx(x):.1f},{fy(y):.1f}" for x, y in zip(xs, ys))
    d = ' stroke-dasharray="5,3"' if tirets else ""
    return f'<polyline points="{pts}" fill="none" stroke="{couleur}" stroke-width="2"{d}/>\n'


def figure_webster(dossier: Path) -> str:
    curve = pl.read_csv(dossier / "balayage.csv")
    v = json.loads((dossier / "verdict.json").read_text())
    best = (
        curve.group_by("cycle_s")
        .agg(pl.col("mean_delay_0_s").min(), pl.col("mean_delay_1_s").min())
        .sort("cycle_s")
    )
    xs = best["cycle_s"].to_list()
    ys0, ys1 = best["mean_delay_0_s"].to_list(), best["mean_delay_1_s"].to_list()
    fx, fy, c = _axes(xs, ys0 + ys1, "cycle (s)", "retard moyen (s/véh), meilleure part de vert")
    for j, ys in enumerate([ys0, ys1]):
        n = v["nodes"][j]
        col = COULEURS[j]
        c += _ligne(fx, fy, xs, ys, col)
        x0 = fx(n["c0_s"])
        c += f'<line x1="{x0:.1f}" x2="{x0:.1f}" y1="{MT}" y2="{H - MB}" stroke="{col}" stroke-dasharray="4,3"/>\n'
        c += f'<circle cx="{fx(n["ga_cycle_s"]):.1f}" cy="{fy(n["ga_mean_delay_s"]):.1f}" r="5" fill="{col}"/>\n'
        c += (
            f'<text x="{W - MR - 6}" y="{MT + 16 + 16 * j}" text-anchor="end" fill="{col}">'
            f"Y = {n['y_total']} : C0 = {n['c0_s']:.1f} s (tirets), AG C = {n['ga_cycle_s']:.1f} s (point)</text>\n"
        )
    return _svg(
        "EXP-023 A : balayage du moteur et AG, deux carrefours isolés",
        "Test de vérité : carrefours isolés synthétiques, demande de Poisson, 30 graines (référence : Webster)",
        c,
    )


def figure_convergence(journal: Path, etiquette: str) -> str:
    df = pl.read_parquet(journal).sort("generation")
    g = df["generation"].to_list()
    fx, fy, c = _axes(
        g, df["best"].to_list() + df["median"].to_list(), "génération", "fitness (véh.s)"
    )
    c += _ligne(fx, fy, g, df["best"].to_list(), COULEURS[0])
    c += _ligne(fx, fy, g, df["median"].to_list(), COULEURS[1], tirets=True)
    c += f'<text x="{W - MR - 6}" y="{MT + 16}" text-anchor="end" fill="{COULEURS[0]}">meilleur</text>\n'
    c += f'<text x="{W - MR - 6}" y="{MT + 32}" text-anchor="end" fill="{COULEURS[1]}">médiane</text>\n'
    return _svg(f"Convergence de l'AG : {journal.parent.name}/{journal.name}", etiquette, c)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--webster", type=Path)
    ap.add_argument(
        "--journal", nargs=2, action="append", default=[], metavar=("PARQUET", "ETIQUETTE")
    )
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    faits = []
    if a.webster:
        p = a.out / "webster_retard_cycle.svg"
        p.write_text(figure_webster(a.webster), encoding="utf-8")
        faits.append(p)
    for j, et in a.journal:
        j = Path(j)
        p = a.out / f"convergence_{j.parent.name}.svg"
        p.write_text(figure_convergence(j, et), encoding="utf-8")
        faits.append(p)
    for p in faits:
        print(p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
