"""K3 : séries de comptage dupliquées entre stations, règle « une série par groupe en calage ».

Critère (celui du diagnostic H9, `docs/params_proposal.toml [audit_h9]`, seuils de méthode non
sourcés) : deux stations sont des copies si, sur les jours de CALAGE, leurs heures communes
(`usable`, q non nul, au moins l'une des deux à q >= Q_MIN) comptent au moins HEURES_MIN heures et
sont égales à au moins PART_MIN. Les groupes sont les composantes connexes. Une empreinte exacte
sur la série complète est trop stricte : elle rate les paires identiques sur leurs heures communes
mais dont une station a quelques heures manquantes.

Jours et stations de calage : UNIQUEMENT via `splits_guard` (le fichier de splits n'est jamais lu
ni modifié). Les groupes sont cherchés parmi toutes les stations (jours de calage seulement) ; un
groupe compte s'il contient au moins une station de calage.

Règle : une seule série par groupe en calage. Représentant déterministe parmi les membres de
calage : meilleur statut d'appariement (matched < ambiguous < unmatched), puis plus petit iu_ac.
Les autres membres de calage : `observe_calage = False`. Les membres hors calage (tenus à l'écart
ou hors split) d'un groupe contenant une station de calage ne sont pas indépendants :
`observe_ecart = False`.

Usage : uv run python -m pipeline.doublons
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import numpy as np
import polars as pl

from pipeline import matching, splits_guard

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
RANK = {"matched": 0, "ambiguous": 1, "unmatched": 2}
Q_MIN = 50.0  # heures comparées : au moins une des deux stations à q >= 50 veh/h
PART_MIN = 0.95  # part d'heures égales sur les heures communes
HEURES_MIN = 500  # heures communes minimales


def series_matrix(counts: pl.DataFrame, days: list[dt.date], stations: set[int] | None = None):
    """(iu_ac triés, matrice stations x heures de q, NaN si absent) sur `days`, heures usable."""
    d = counts.filter(
        pl.col("usable") & pl.col("q").is_not_null() & pl.col("t_start_local").dt.date().is_in(days)
    ).select(
        pl.col("iu_ac").cast(pl.Int64).alias("iu"), "t_start_utc", pl.col("q").cast(pl.Float64)
    )
    if stations is not None:
        d = d.filter(pl.col("iu").is_in(sorted(stations)))
    ids = sorted(d["iu"].unique().to_list())
    ts = sorted(d["t_start_utc"].unique().to_list())
    si = {s: i for i, s in enumerate(ids)}
    ti = {t: i for i, t in enumerate(ts)}
    mat = np.full((len(ids), len(ts)), np.nan)
    for iu, t, q in d.iter_rows():
        mat[si[iu], ti[t]] = q
    return ids, mat


def duplicate_pairs(ids: list[int], mat: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Paires (a, b, heures communes, heures égales) satisfaisant le critère."""
    out = []
    ok = ~np.isnan(mat)
    big = np.nan_to_num(mat, nan=-1.0) >= Q_MIN
    # candidates : paires partageant au moins HEURES_MIN heures égales à q >= Q_MIN
    by_t: dict[tuple[int, float], list[int]] = {}
    for j in range(mat.shape[1]):
        for i in np.flatnonzero(big[:, j]):
            by_t.setdefault((j, float(mat[i, j])), []).append(int(i))
    cnt: dict[tuple[int, int], int] = {}
    for lst in by_t.values():
        for x in range(len(lst)):
            for y in range(x + 1, len(lst)):
                cnt[(lst[x], lst[y])] = cnt.get((lst[x], lst[y]), 0) + 1
    for (a, b), m in sorted(cnt.items()):
        if m < HEURES_MIN:
            continue
        com = ok[a] & ok[b] & ((mat[a] >= Q_MIN) | (mat[b] >= Q_MIN))
        n_com = int(com.sum())
        eq = int((com & (mat[a] == mat[b])).sum())
        if n_com >= HEURES_MIN and eq / n_com >= PART_MIN:
            out.append((ids[a], ids[b], n_com, eq))
    return out


def components(pairs: list[tuple[int, int, int, int]]) -> dict[int, int]:
    """Station -> plus petit iu_ac de sa composante connexe (stations en paire seulement)."""
    par: dict[int, int] = {}

    def root(x: int) -> int:
        while par.get(x, x) != x:
            x = par[x]
        return x

    for a, b, _, _ in pairs:
        ra, rb = root(a), root(b)
        if ra != rb:
            par[max(ra, rb)] = min(ra, rb)
    return {s: root(s) for s in sorted({x for p in pairs for x in p[:2]})}


def build_table(
    grp: dict[int, int],
    heures: dict[int, int],
    cal_st: set[int],
    status: dict[int, str],
    observe: set[int],
) -> pl.DataFrame:
    """Une ligne par station membre d'un groupe contenant au moins une station de calage.

    grp : station -> groupe ; heures : station -> nombre d'heures sur les jours de calage ;
    status : iu_ac -> meilleur statut ; observe : stations usable et observe=true (candidates à
    une évaluation, donc à une évaluation tenue à l'écart si hors calage).
    """
    by: dict[int, list[int]] = {}
    for s, g in grp.items():
        by.setdefault(g, []).append(s)
    rows = []
    for g, members in sorted(by.items()):
        members = sorted(members)
        cal = [s for s in members if s in cal_st]
        if len(members) < 2 or not cal:
            continue
        rep = min(cal, key=lambda s: (RANK.get(status.get(s, "unmatched"), 2), s))
        for s in members:
            in_cal = s in cal_st
            rows.append(
                {
                    "iu_ac": s,
                    "groupe": g,
                    "n_membres": len(members),
                    "n_membres_calage": len(cal),
                    "en_calage": in_cal,
                    "statut": status.get(s),
                    "n_heures_calage": heures.get(s, 0),
                    "representant": s == rep,
                    "observe_calage": s == rep,
                    "observe_ecart": None if in_cal else False,
                    "candidat_ecart": (not in_cal) and s in observe,
                }
            )
    return pl.DataFrame(
        rows,
        schema={
            "iu_ac": pl.Int64, "groupe": pl.Int64, "n_membres": pl.Int32,
            "n_membres_calage": pl.Int32, "en_calage": pl.Boolean, "statut": pl.String,
            "n_heures_calage": pl.Int64, "representant": pl.Boolean, "observe_calage": pl.Boolean,
            "observe_ecart": pl.Boolean, "candidat_ecart": pl.Boolean,
        },
    ).sort("groupe", "iu_ac")  # fmt: skip


def run(counts_path: Path, sensors_path: Path, out: Path) -> pl.DataFrame:
    sc = splits_guard.calage_scope()
    if sc is None:
        raise SystemExit("fichier de splits absent : refus (tous les jours seraient vus)")
    days, cal_st = sorted(sc[0]), sc[1]
    status, observe = matching.station_status_observe(pl.read_parquet(sensors_path))
    ids, mat = series_matrix(pl.read_parquet(counts_path), days)
    pairs = duplicate_pairs(ids, mat)
    grp = components(pairs)
    heures = {s: int((~np.isnan(mat[i])).sum()) for i, s in enumerate(ids)}
    t = build_table(grp, heures, cal_st, status, observe)
    out.parent.mkdir(parents=True, exist_ok=True)
    t.write_parquet(out)
    pl.DataFrame(
        pairs, schema=["a", "b", "heures_communes", "heures_egales"], orient="row"
    ).write_parquet(out.with_name("doublons_k3_paires.parquet"))
    return t


if __name__ == "__main__":
    tab = run(PROC / "counts.parquet", PROC / "sensor_edges.parquet", PROC / "doublons_k3.parquet")
    print(tab.height, "lignes", tab["groupe"].n_unique(), "groupes")
    pert = tab.group_by("groupe").agg(
        k=((pl.col("n_membres_calage").first() >= 2) | pl.col("candidat_ecart").any())
    )
    csv = ROOT / "docs" / "reports" / "K3_doublons_v2.csv"
    tab.join(pert.filter("k").select("groupe"), on="groupe").filter(
        pl.col("en_calage") | pl.col("candidat_ecart")
    ).write_csv(csv)
