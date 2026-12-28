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

Versions (B3, audit 2026-12-28) : la table v2 (`doublons_k3.parquet`, `doublons_k3_paires.parquet`)
a été posée avec le split antérieur à ADR-008 ; un groupe sans station de calage À CE MOMENT-LÀ en
est absent, donc ses membres devenus visibles avec ADR-008 restent `usable` en double. La v3
(défaut ci-dessous) est la même règle rejouée avec le split courant ; ses stats JSON portent le
SHA-256 du split (`splits_guard.provenance`) pour que les consommateurs refusent une table périmée.
Aucune sortie existante n'est écrasée (refus sans `--force`) ; les noms v2 sont interdits.

v4 (V-B1 de GO_validation_v1, ADR-010 p.16) : règle complémentaire K3_court. Les stations 1306 et
1308 sont identiques sur leurs 144 heures communes des jours de calage, mais le seuil HEURES_MIN
(500) les laisse hors de K3. K3_court relie deux stations de mêmes Q_MIN et PART_MIN quand leurs
heures communes sont entre `h_court` et HEURES_MIN. `h_court` n'est pas choisi : il est DÉRIVÉ des
données (`heures_court_min`) comme le plus petit nombre d'heures n tel que, si deux stations
distinctes coïncident au hasard avec la probabilité p_null par heure, le nombre attendu de fausses
paires parmi toutes les paires testées reste sous ALPHA_COURT :
    n_paires_testees × P(Binomiale(n, p_null) ≥ ceil(PART_MIN × n)) < ALPHA_COURT,
avec p_null = quantile QUANTILE_NULL de la part d'heures égales des paires NON doublons au sens de
K3 (heures communes ≥ HEURES_MIN, part < PART_MIN) : borne haute empirique, prudente. Les paires des
deux règles forment les mêmes composantes ; représentant et rôles inchangés. Sorties v4 ; les v2 et
v3 sont conservées et jamais réécrites.

Usage : uv run python -m pipeline.doublons [--out ...] [--paires ...] [--stats ...] [--csv ...]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

import numpy as np
import polars as pl
from scipy.stats import binom

from pipeline import matching, splits_guard

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
RANK = {"matched": 0, "ambiguous": 1, "unmatched": 2}
Q_MIN = 50.0  # heures comparées : au moins une des deux stations à q >= 50 veh/h
PART_MIN = 0.95  # part d'heures égales sur les heures communes
HEURES_MIN = 500  # heures communes minimales
# K3_court (v4) : constantes de méthode de la dérivation de h_court, non sourcées (comme K3)
ALPHA_COURT = 0.01  # nombre attendu de fausses paires toléré sur toutes les paires testées
QUANTILE_NULL = 0.999  # p_null = ce quantile de la part d'égalité des paires non doublons K3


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


def toutes_paires(ids: list[int], mat: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Toutes les paires candidates (au moins une heure égale à q >= Q_MIN) : (a, b, heures
    communes, heures égales), mêmes définitions que `duplicate_pairs`, sans seuil d'heures."""
    ok = ~np.isnan(mat)
    big = np.nan_to_num(mat, nan=-1.0) >= Q_MIN
    by_t: dict[tuple[int, float], list[int]] = {}
    for j in range(mat.shape[1]):
        for i in np.flatnonzero(big[:, j]):
            by_t.setdefault((j, float(mat[i, j])), []).append(int(i))
    cand: set[tuple[int, int]] = set()
    for lst in by_t.values():
        for x in range(len(lst)):
            for y in range(x + 1, len(lst)):
                cand.add((lst[x], lst[y]))
    out = []
    for a, b in sorted(cand):
        com = ok[a] & ok[b] & ((mat[a] >= Q_MIN) | (mat[b] >= Q_MIN))
        out.append((ids[a], ids[b], int(com.sum()), int((com & (mat[a] == mat[b])).sum())))
    return out


def heures_court_min(p_null: float, n_tests: int, alpha: float = ALPHA_COURT) -> int:
    """Plus petit n >= 1 tel que n_tests × P(Bin(n, p_null) >= ceil(PART_MIN n)) < alpha."""
    if not 0.0 <= p_null < PART_MIN:
        raise ValueError(f"p_null = {p_null} hors de [0, PART_MIN[ : dérivation impossible")
    for n in range(1, HEURES_MIN + 1):
        k = int(np.ceil(PART_MIN * n - 1e-12))
        if n_tests * float(binom.sf(k - 1, n, p_null)) < alpha:
            return n
    return HEURES_MIN


def paires_doublons(
    ids: list[int], mat: np.ndarray, court: bool = True
) -> tuple[list[tuple[int, int, int, int, str]], dict]:
    """Paires K3 (+ K3_court si `court`) : (a, b, heures communes, heures égales, règle), et la
    dérivation de h_court (p_null, paires testées, h_court, paires par règle)."""
    tp = toutes_paires(ids, mat)
    longues = [(a, b, n, e, "K3") for a, b, n, e in tp if n >= HEURES_MIN and e / n >= PART_MIN]
    if not court:
        return longues, {"court": False}
    nulles = [e / n for a, b, n, e in tp if n >= HEURES_MIN and e / n < PART_MIN]
    p_null = float(np.quantile(nulles, QUANTILE_NULL)) if nulles else 0.0
    h = heures_court_min(p_null, len(tp))
    courtes = [
        (a, b, n, e, "K3_court") for a, b, n, e in tp if h <= n < HEURES_MIN and e / n >= PART_MIN
    ]
    entre = sum(1 for a, b, n, e in tp if n < HEURES_MIN and 0.2 <= e / n < PART_MIN)
    der = {
        "court": True,
        "alpha_court": ALPHA_COURT,
        "quantile_null": QUANTILE_NULL,
        "paires_testees": len(tp),
        "paires_non_doublons_k3": len(nulles),
        "p_null": p_null,
        "heures_court_min": h,
        "paires_k3": len(longues),
        "paires_k3_court": len(courtes),
        "paires_courtes_part_0_2_a_part_min": entre,
        "heures_communes_min_k3_court": min((p[2] for p in courtes), default=None),
    }
    return sorted(longues + courtes), der


def components(pairs: list[tuple[int, int, int, int]]) -> dict[int, int]:
    """Station -> plus petit iu_ac de sa composante connexe (stations en paire seulement)."""
    par: dict[int, int] = {}

    def root(x: int) -> int:
        while par.get(x, x) != x:
            x = par[x]
        return x

    for a, b, *_ in pairs:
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


OUT = PROC / "doublons_k3_v4.parquet"
PAIRES = PROC / "doublons_k3_paires_v4.parquet"
STATS = PROC / "doublons_k3_v4_stats.json"
CSV = ROOT / "docs" / "reports" / "K3_doublons_v4.csv"
# sorties v2 (split antérieur à ADR-008) et v3 (K3 seule) : conservées, jamais réécrites
V2 = (
    PROC / "doublons_k3.parquet",
    PROC / "doublons_k3_paires.parquet",
    PROC / "doublons_k3_v3.parquet",
    PROC / "doublons_k3_paires_v3.parquet",
    PROC / "doublons_k3_v3_stats.json",
)


def run(
    counts_path: Path,
    sensors_path: Path,
    out: Path,
    paires: Path | None = None,
    stats: Path | None = None,
    force: bool = False,
    court: bool = True,
) -> pl.DataFrame:
    """Table K3 (+ K3_court si `court`) sur les jours de calage du split courant ; écrit table, paires et stats.

    `paires` : défaut = `out` avec `doublons_k3` -> `doublons_k3_paires` (à défaut
    `<out>_paires.parquet`) ; `stats` : défaut =
    `<out>_stats.json`. Refus d'écraser une sortie existante sans `force`, et toujours les v2."""
    if paires is None:
        nom = out.name.replace("doublons_k3", "doublons_k3_paires", 1)
        paires = out.with_name(nom if nom != out.name else out.stem + "_paires.parquet")
    stats = stats or out.with_name(out.stem + "_stats.json")
    if len({out.resolve(), paires.resolve(), stats.resolve()}) < 3:
        raise SystemExit("refus : table, paires et stats doivent être trois fichiers distincts")
    for f in (out, paires, stats):
        if f.resolve() in {v.resolve() for v in V2}:
            raise SystemExit(
                f"refus : {f.name} est une sortie v2/v3 conservée (nouveau nom requis)"
            )
        if f.exists() and not force:
            raise SystemExit(f"refus : {f} existe (rien n'est écrasé sans --force)")
    sc = splits_guard.calage_scope()
    if sc is None:
        raise SystemExit("fichier de splits absent : refus (tous les jours seraient vus)")
    days, cal_st = sorted(sc[0]), sc[1]
    status, observe = matching.station_status_observe(pl.read_parquet(sensors_path))
    ids, mat = series_matrix(pl.read_parquet(counts_path), days)
    pairs, derivation = paires_doublons(ids, mat, court=court)
    grp = components(pairs)
    heures = {s: int((~np.isnan(mat[i])).sum()) for i, s in enumerate(ids)}
    t = build_table(grp, heures, cal_st, status, observe)
    out.parent.mkdir(parents=True, exist_ok=True)
    t.write_parquet(out)
    pl.DataFrame(
        pairs,
        schema={
            "a": pl.Int64, "b": pl.Int64, "heures_communes": pl.Int64,
            "heures_egales": pl.Int64, "regle": pl.String,
        },
        orient="row",
    ).write_parquet(paires)  # fmt: skip
    stats.write_text(
        json.dumps(
            {
                **splits_guard.provenance(),
                "regle": "K3_doublons_v2 (q >= Q_MIN, part >= PART_MIN, heures >= HEURES_MIN)"
                + (" + K3_court (heures >= heures_court_min dérivé)" if court else ""),
                "derivation_k3_court": derivation,
                "q_min": Q_MIN,
                "part_min": PART_MIN,
                "heures_min": HEURES_MIN,
                "jours_calage": len(days),
                "stations_calage_scope": len(cal_st),
                "paires": len(pairs),
                "groupes": int(t["groupe"].n_unique()),
                "lignes": t.height,
                "table": out.name,
                "fichier_paires": paires.name,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    return t


def main(argv=None) -> pl.DataFrame:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--counts", type=Path, default=PROC / "counts.parquet")
    ap.add_argument("--sensors", type=Path, default=PROC / "sensor_edges.parquet")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--paires", type=Path, default=PAIRES)
    ap.add_argument("--stats", type=Path, default=STATS)
    ap.add_argument("--csv", type=Path, default=CSV, help="liste versionnée (stations de calage)")
    ap.add_argument("--force", action="store_true", help="écrase les sorties v3 existantes")
    a = ap.parse_args(argv)
    if a.csv.exists() and not a.force:
        raise SystemExit(f"refus : {a.csv} existe (rapport versionné, jamais écrasé)")
    tab = run(a.counts, a.sensors, a.out, a.paires, a.stats, force=a.force)
    print(tab.height, "lignes", tab["groupe"].n_unique(), "groupes")
    # liste versionnée : membres de CALAGE seulement (aucun identifiant hors calage publié)
    tab.filter(pl.col("en_calage")).write_csv(a.csv)
    return tab


if __name__ == "__main__":
    main()
