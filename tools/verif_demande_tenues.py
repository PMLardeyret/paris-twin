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

Portée : la sélection des capteurs (`sensor_edges_v4`) et des jumelles repose sur l'égalité des
séries sur les jours de calage, stations tenues comprises (métadonnée d'exclusion, non brouillée).

S2 (tâche 2.2, réserve B4i-W5), option `--bordure` : mêmes contrôles 2 à 5 sur les flux de bordure
(`pipeline.bordure`, espion sur `serie_bordure`) : reconstruction identique octet pour octet des 4
fichiers livrés, stations transmises toutes de BORDURE (ni calage, ni tenue, ni hors score), jours de
calage, brouillage de toutes les autres lignes sans effet, témoin sensible.
Option `--run-provenance` : la provenance d'un run moteur (`provenance_demande.json`) doit citer
exactement les fichiers vérifiés (demande, flux de bordure, arêtes du secteur) et être terminée.

    uv run python ../tools/verif_demande_tenues.py --bordure \
        --run-provenance <dossier du run>/provenance_demande.json --out <json>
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

from pipeline import bordure as bd
from pipeline import demand_couches as dc
from pipeline import demand_provisional as dp
from pipeline import doublons, splits_guard

LIENS = ("network_nodes.parquet", "network_paris.parquet", "portes.parquet")
CAPTEURS = (dp.SENSORS_NOM, Path(dp.SENSORS_NOM).stem + "_stats.json", dp.PAIRES_NOM)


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


def reconstruire(
    proc: Path, out: Path, seed: int, couches: str | None = None
) -> tuple[str, set[int], set]:
    """dp.build (ou dc.build de la variante `couches`) vers `out` ; (sha256 du Parquet, stations et jours passés à `hourly_profile`)."""
    vu = {}
    original = dp.hourly_profile

    def espion(counts_path, stations, days):
        vu["stations"], vu["jours"] = {int(s) for s in stations}, set(days)
        return original(counts_path, stations, days)

    dp.hourly_profile = espion
    try:
        kw = {"variante": couches} if couches else {}
        (dc if couches else dp).build(seed=seed, proc=proc, out=out, log=lambda *_: None, **kw)
    finally:
        dp.hourly_profile = original
    return sha256(out), vu["stations"], vu["jours"]


def proc_brouille(tmp: Path, proc: Path, counts: pl.DataFrame) -> Path:
    tmp.mkdir(parents=True)
    for nom in (*LIENS, *CAPTEURS):
        (tmp / nom).symlink_to((proc / nom).resolve())
    counts.write_parquet(tmp / "counts.parquet")
    return tmp


def reconstruire_bordure(proc: Path, out: Path, demand_stats: Path) -> tuple[dict, set[int], set]:
    """bd.build vers `out/` ; (sha256 des 4 sorties, stations et jours passés à `serie_bordure`)."""
    vu = {}
    original = bd.serie_bordure

    def espion(counts_path, stations, days):
        vu["stations"], vu["jours"] = {int(s) for s in stations}, set(days)
        return original(counts_path, stations, days)

    bd.serie_bordure = espion
    try:
        st = bd.build(
            proc=proc,
            out_csv=out / bd.OUT_CSV.name,
            out_sim=out / bd.OUT_SIM.name,
            out_score=out / bd.OUT_SCORE.name,
            out_bord=out / bd.OUT_BORD.name,
            out_stats=out / bd.OUT_STATS.name,
            demand_stats=demand_stats,
            log=lambda *_: None,
        )
    finally:
        bd.serie_bordure = original
    return st["sha256_sorties"], vu["stations"], vu["jours"]


def livres_bordure(bstats: dict) -> dict[str, str]:
    """SHA-256 actuels des 4 fichiers de bordure livrés (chemins par défaut de pipeline.bordure)."""
    chemins = (bd.OUT_CSV, bd.OUT_SIM, bd.OUT_SCORE, bd.OUT_BORD)
    return {p.name: sha256(p) for p in chemins if p.name in bstats["sha256_sorties"]}


def verifier_bordure(
    bstats_path: Path, proc: Path, counts: pl.DataFrame, jours_cal, score, groupes, demand_stats
) -> tuple[dict, list[str]]:
    echecs = []
    bstats = json.loads(bstats_path.read_text(encoding="utf-8"))
    try:
        splits_guard.check_artifact(bstats)
    except ValueError as e:
        echecs.append(f"stats de bordure : {e}")
    livres = livres_bordure(bstats)
    if livres != bstats["sha256_sorties"]:
        echecs.append("fichiers de bordure livrés différents de leurs stats")
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "a").mkdir()
        refait, stations, jours = reconstruire_bordure(proc, t / "a", demand_stats)
        if refait != livres:
            echecs.append("reconstruction de la bordure différente des fichiers livrés")
        # mêmes contrôles que la demande, plus : toutes les stations sont de bordure
        echecs += [
            f"bordure : {m}"
            for m in controles(
                stations, jours, jours_cal, score["tenues"], score["hors_score"], groupes
            )
        ]
        for n, motif in (
            (len(stations - score["bordure"]), "station(s) hors bordure"),
            (len(stations & score["calage"]), "station(s) de calage (cibles)"),
        ):
            if n:
                echecs.append(f"bordure : {n} {motif}")
        lien = (bd.NETWORK.name, bd.SENSORS.name)
        pb = proc_brouille_noms(t / "pb", proc, brouiller(counts, stations, jours), lien)
        (t / "b").mkdir()
        brouille = reconstruire_bordure(pb, t / "b", demand_stats)[0]
        if brouille != livres:
            echecs.append("bordure : brouillage des séries non utilisées, la bordure change")
        pc = proc_brouille_noms(
            t / "pc", proc, brouiller(counts, stations, jours, utilisees=True), lien
        )
        (t / "c").mkdir()
        temoin = reconstruire_bordure(pc, t / "c", demand_stats)[0]
        if temoin[bd.OUT_BORD.name] == livres[bd.OUT_BORD.name]:
            echecs.append("bordure : témoin, falsifier les séries utilisées ne change rien")
    res = {
        "stations_bordure_transmises": len(stations),
        "jours_bordure": len(jours),
        "lignes_comptages_brouillees": int(
            (brouiller(counts, stations, jours)["q"] != counts["q"]).sum()
        ),
        "sha256_livres": livres,
        "sha256_reconstruction": refait,
        "sha256_reconstruction_brouillee": brouille,
        "sha256_temoin_bordure": temoin[bd.OUT_BORD.name],
        "borne": bstats.get("borne"),
        "borne_k_sensibilite": bstats.get("borne_k_sensibilite"),
    }
    return res, echecs


def proc_brouille_noms(tmp: Path, proc: Path, counts: pl.DataFrame, noms) -> Path:
    tmp.mkdir(parents=True)
    for nom in noms:
        (tmp / nom).symlink_to((proc / nom).resolve())
    counts.write_parquet(tmp / "counts.parquet")
    return tmp


def verifier_run(prov_path: Path, attendus: dict[str, str]) -> list[str]:
    """La provenance du run cite exactement les fichiers vérifiés (`attendus` : clé -> sha256)."""
    p = json.loads(prov_path.read_text(encoding="utf-8"))
    echecs = []
    # `bordure_seule` : run `--border-only` (flux de bordure sans simulation)
    if p.get("statut") not in ("termine", "bordure_seule"):
        echecs.append(f"run : statut `{p.get('statut')}` (attendu `termine`)")
    vus = {
        "demande": p.get("trips_sha256"),
        "bordure": (p.get("border_flows") or {}).get("sha256"),
        "secteur": (p.get("sector_edges") or {}).get("sha256"),
    }
    for cle, sha in attendus.items():
        if vus.get(cle) != sha:
            echecs.append(f"run : {cle} passé au moteur différent du fichier vérifié")
    return echecs


def verifier(
    demande: Path,
    stats_path: Path,
    proc: Path,
    log=print,
    bordure_stats: Path | None = None,
    run_prov: Path | None = None,
    couches: bool = False,
) -> dict:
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
    paires, _ = doublons.paires_doublons(ids, mat)  # K3 + K3_court (v4)
    groupes = doublons.components(paires)
    stockees = set(pl.read_parquet(proc / dp.PAIRES_NOM, columns=["a", "b"]).iter_rows())
    if stockees != {(p[0], p[1]) for p in paires}:
        echecs.append("paires K3 stockées différentes des paires recalculées")

    livree = sha256(demande)
    if stats.get("trips_sha256") != livree:
        echecs.append("trips_sha256 des stats différent du Parquet livré")
    seed = int(stats["seed"])
    variante = stats.get("variante", "central") if couches else None
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        refait, stations, jours = reconstruire(proc, t / "a.parquet", seed, variante)
        if refait != livree:
            echecs.append("reconstruction différente de la demande livrée")
        echecs += controles(
            stations, jours, jours_cal, score["tenues"], score["hors_score"], groupes
        )
        p4 = proc_brouille(t / "p4", proc, brouiller(counts, stations, jours))
        brouille = reconstruire(p4, t / "b.parquet", seed, variante)[0]
        if brouille != livree:
            echecs.append("brouillage des séries non utilisées : la demande change")
        p5 = proc_brouille(t / "p5", proc, brouiller(counts, stations, jours, utilisees=True))
        temoin = reconstruire(p5, t / "c.parquet", seed, variante)[0]
        if temoin == livree:
            echecs.append("témoin : falsifier les séries utilisées ne change pas la demande")

    bres = None
    if bordure_stats is not None:
        bres, becs = verifier_bordure(
            bordure_stats, proc, counts, jours_cal, score, groupes, stats_path
        )
        echecs += becs
    if run_prov is not None:
        attendus = {"demande": livree}
        if bres is not None:
            attendus["bordure"] = bres["sha256_livres"][bd.OUT_BORD.name]
            attendus["secteur"] = bres["sha256_livres"][bd.OUT_SIM.name]
        echecs += verifier_run(run_prov, attendus)

    liees_hs = {groupes[i] for i in score["hors_score"] if i in groupes}
    entrees = [proc / n for n in ("counts.parquet", *CAPTEURS, *LIENS)]
    entrees += [dp.MOBPRO, dp.ARR_CACHE, Path(dp.__file__), Path(splits_guard.__file__)]
    if couches:
        entrees += [dc.COMPOSITIONS, Path(dc.__file__)]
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
    if bres is not None:
        res["bordure"] = bres
        res["sha256_entrees"][bd.OUT_STATS.name] = sha256(bordure_stats)
        res["sha256_entrees"]["bordure.py"] = sha256(Path(bd.__file__))
    if run_prov is not None:
        res["run_provenance"] = {"fichier": str(run_prov), "sha256": sha256(run_prov)}
    log(json.dumps(res, ensure_ascii=False, indent=1))
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--demande", type=Path, default=dp.OUT)
    ap.add_argument("--stats", type=Path, default=dp.STATS)
    ap.add_argument("--proc", type=Path, default=dp.PROC)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--force", action="store_true")
    ap.add_argument(
        "--bordure", action="store_true", help="vérifier aussi les flux de bordure (S2)"
    )
    ap.add_argument("--bordure-stats", type=Path, default=bd.OUT_STATS)
    ap.add_argument("--run-provenance", type=Path, help="provenance_demande.json d'un run moteur")
    ap.add_argument("--couches", action="store_true", help="demande à couches (tâche 2.4)")
    a = ap.parse_args(argv)
    if a.couches:  # défauts de la demande à couches
        a.demande = dc.OUT if a.demande == dp.OUT else a.demande
        a.stats = dc.STATS if a.stats == dp.STATS else a.stats
    if a.out.exists() and not a.force:
        raise SystemExit(f"refus : {a.out} existe (rien n'est écrasé sans --force)")
    res = verifier(
        a.demande,
        a.stats,
        a.proc,
        bordure_stats=a.bordure_stats if a.bordure else None,
        run_prov=a.run_provenance,
        couches=a.couches,
    )
    a.out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if res["verdict"] == "CONFORME" else 1


if __name__ == "__main__":
    sys.exit(main())
