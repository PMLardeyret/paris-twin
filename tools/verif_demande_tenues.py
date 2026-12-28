"""V-R2 : prouve qu'aucune série tenue à l'écart (ni jumelle K3) ni jour hors calage n'entre dans
la demande a priori. Code de sortie 0 = tous les contrôles passent, 1 = au moins un échec.

Usage (depuis pipeline/) :
    uv run python ../tools/verif_demande_tenues.py --out ../data/processed/verif_demande_tenues.json

Contrôles (splits lus par `splits_guard` seul ; paires K3 RECALCULÉES depuis les comptages) :
 1. les paires K3 stockées (celles qui décident des exclusions) sont les paires recalculées ;
 2. reconstruction avec espion sur `hourly_profile` : Parquet identique octet pour octet à la
    demande livrée et au `trips_sha256` des stats ;
 3. stations et jours transmis : ni tenue, ni hors score, ni jumelle d'une tenue notée, au plus une
    station par groupe K3, jours de calage seulement ;
 4. brouillage : on falsifie q sur TOUTES les lignes hors (stations utilisées x jours de calage) et
    on reconstruit : la demande doit rester identique (aucune autre série ni jour n'agit) ;
 5. témoin : falsifier les lignes utilisées doit changer la demande (le contrôle 4 est sensible).

Portée : la sélection des capteurs (`sensor_edges_v3`) et des jumelles repose sur l'égalité des
séries sur les jours de calage, stations tenues comprises (métadonnée d'exclusion, non brouillée).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from pipeline import demand_provisional as dp
from pipeline import doublons, splits_guard

LIENS = ("network_nodes.parquet", "network_paris.parquet", "portes.parquet")
CAPTEURS = (dp.SENSORS_NOM, "sensor_edges_v3_stats.json", dp.PAIRES_NOM)


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def controles(
    stations: set[int],
    jours: set,
    jours_calage: set,
    tenues: set[int],
    hors_score: set[int],
    groupes: dict[int, int],
) -> list[str]:
    """Échecs sur les stations et jours transmis (liste vide = conforme). Aucun identifiant tenu
    n'est cité : des effectifs seulement."""
    echecs = []
    liees = {groupes[i] for i in tenues if i in groupes}
    jumelles = {i for i in stations if groupes.get(i) in liees}
    g = [groupes[i] for i in stations if i in groupes]
    for n, motif in (
        (len(stations & tenues), "station(s) tenue(s) notée(s) dans la demande"),
        (len(stations & hors_score), "station(s) hors score dans la demande"),
        (len(jumelles - tenues), "jumelle(s) K3 d'une tenue dans la demande"),
        (len(g) - len(set(g)), "série(s) K3 en double dans la demande"),
        (len(jours - jours_calage), "jour(s) hors calage dans la demande"),
    ):
        if n:
            echecs.append(f"{n} {motif}")
    if not stations or not jours:
        echecs.append("aucune station ou aucun jour transmis : contrôle vide")
    return echecs


def brouiller(counts: pl.DataFrame, stations: set[int], jours: set, utilisees: bool = False):
    """Falsifie q hors (stations x jours), ou sur ces lignes elles-mêmes si `utilisees` (témoin)."""
    dedans = pl.col("iu_ac").cast(pl.Int64).is_in(sorted(stations)) & pl.col(
        "t_start_local"
    ).dt.date().is_in(sorted(jours))
    cible = dedans if utilisees else ~dedans.fill_null(False)
    # témoin : facteur dépendant de l'heure, sinon le profil normalisé seul resterait inchangé
    faux = pl.col("q") * (pl.col("t_start_local").dt.hour() + 2) + 1000
    return counts.with_columns(q=pl.when(cible).then(faux).otherwise(pl.col("q")).cast(pl.Float64))


def reconstruire(proc: Path, out: Path, seed: int) -> tuple[str, set[int], set]:
    """dp.build vers `out` ; (sha256 du Parquet, stations et jours passés à `hourly_profile`)."""
    vu = {}
    original = dp.hourly_profile

    def espion(counts_path, stations, days):
        vu["stations"], vu["jours"] = {int(s) for s in stations}, set(days)
        return original(counts_path, stations, days)

    dp.hourly_profile = espion
    try:
        dp.build(seed=seed, proc=proc, out=out, log=lambda *_: None)
    finally:
        dp.hourly_profile = original
    return sha256(out), vu["stations"], vu["jours"]


def proc_brouille(tmp: Path, proc: Path, counts: pl.DataFrame) -> Path:
    tmp.mkdir(parents=True)
    for nom in (*LIENS, *CAPTEURS):
        (tmp / nom).symlink_to((proc / nom).resolve())
    counts.write_parquet(tmp / "counts.parquet")
    return tmp


def verifier(demande: Path, stats_path: Path, proc: Path, log=print) -> dict:
    sc = splits_guard.calage_scope()
    if sc is None:
        raise SystemExit("fichier de splits absent : rien à prouver, refus")
    jours_cal = sc[0]
    score = splits_guard.score_scope()
    stats = json.loads(stats_path.read_text(encoding="utf-8"))
    echecs = []
    try:
        splits_guard.check_artifact(stats)
    except ValueError as e:
        echecs.append(f"stats de la demande : {e}")

    counts = pl.read_parquet(proc / "counts.parquet")
    ids, mat = doublons.series_matrix(counts, sorted(jours_cal))
    paires = doublons.duplicate_pairs(ids, mat)
    groupes = doublons.components(paires)
    stockees = set(pl.read_parquet(proc / dp.PAIRES_NOM, columns=["a", "b"]).iter_rows())
    if stockees != {(a, b) for a, b, _, _ in paires}:
        echecs.append("paires K3 stockées différentes des paires recalculées")

    livree = sha256(demande)
    if stats.get("trips_sha256") != livree:
        echecs.append("trips_sha256 des stats différent du Parquet livré")
    seed = int(stats["seed"])
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        refait, stations, jours = reconstruire(proc, t / "a.parquet", seed)
        if refait != livree:
            echecs.append("reconstruction différente de la demande livrée")
        echecs += controles(
            stations, jours, jours_cal, score["tenues"], score["hors_score"], groupes
        )
        p4 = proc_brouille(t / "p4", proc, brouiller(counts, stations, jours))
        brouille = reconstruire(p4, t / "b.parquet", seed)[0]
        if brouille != livree:
            echecs.append("brouillage des séries non utilisées : la demande change")
        p5 = proc_brouille(t / "p5", proc, brouiller(counts, stations, jours, utilisees=True))
        temoin = reconstruire(p5, t / "c.parquet", seed)[0]
        if temoin == livree:
            echecs.append("témoin : falsifier les séries utilisées ne change pas la demande")

    liees_hs = {groupes[i] for i in score["hors_score"] if i in groupes}
    entrees = [proc / n for n in ("counts.parquet", *CAPTEURS, *LIENS)]
    entrees += [dp.MOBPRO, dp.ARR_CACHE, Path(dp.__file__), Path(splits_guard.__file__)]
    res = {
        "verdict": "CONFORME" if not echecs else "ECHEC",
        "echecs": echecs,
        "splits_sha256": splits_guard.splits_hash(),
        "stations_demande": len(stations),
        "jours_demande": len(jours),
        "stations_bordure": len(stations & score["bordure"]),
        "lignes_comptages_brouillees": int(
            (brouiller(counts, stations, jours)["q"] != counts["q"]).sum()
        ),
        "paires_k3": len(paires),
        "info_jumelles_de_hors_score_seul": sum(groupes.get(i) in liees_hs for i in stations),
        "sha256_entrees": {p.name: sha256(p) for p in entrees},
        "sha256_sorties": {
            demande.name: livree,
            stats_path.name: sha256(stats_path),
            "reconstruction": refait,
            "reconstruction_brouillee": brouille,
            "temoin": temoin,
        },
    }
    log(json.dumps(res, ensure_ascii=False, indent=1))
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--demande", type=Path, default=dp.OUT)
    ap.add_argument("--stats", type=Path, default=dp.STATS)
    ap.add_argument("--proc", type=Path, default=dp.PROC)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    if a.out.exists() and not a.force:
        raise SystemExit(f"refus : {a.out} existe (rien n'est écrasé sans --force)")
    res = verifier(a.demande, a.stats, a.proc)
    a.out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if res["verdict"] == "CONFORME" else 1


if __name__ == "__main__":
    sys.exit(main())
