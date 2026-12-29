"""S7 (ADR-010 p.32) : piste capacité, HORS protocole GO v2. Aucune métrique GO.

Deux sous-commandes (méthode : docs/reports/S7_capacite_v1.md § A, fixée avant les chiffres) :

- `prepare` : entrées des runs contrefactuels du moteur, jamais dans data/processed :
  réseaux à voies corrigées (a_bas, a_haut, a_osm) d'après les étiquettes OSM des ways du secteur
  simulé, et copies de params.json où seul `supply.saturation_flow_vphgpl` change (b).
- `analyse` : part non fluide (occupation >= 15 %) en pointe sur les 24 séries de calage du
  secteur, observée (heures-capteurs-jours) et simulée (séries-heures, moyenne des graines) pour
  chaque run ; part de chaque piste dans l'écart ; signature nocturne « boucle dans la file » (d) ;
  stock plein et coincés (d) ; débit simulé rapporté à la base (diagnostic).

Usage (depuis pipeline/) :
    uv run python ../tools/s7_capacite.py prepare --out-dir ../results/sim/S7_inputs
    uv run python ../tools/s7_capacite.py analyse --base S7_base --run a_bas=S7_a_bas ... --out <json>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "tools"))

from pipeline import calib_report as cr
from pipeline import demand_provisional as dp
from pipeline import go_secteur as gs
from pipeline import splits_guard

SIM = ROOT / "results" / "sim"
OSM = ROOT / "data" / "raw" / "osm" / "paris_highways.osm"
SIMULE = cr.PROC / "secteur_magenta_simule_v1.parquet"
SCORE = cr.PROC / "secteur_magenta_score_v1.parquet"
VEH_SPACING_M = 7.5  # pipeline.network.VEH_SPACING_M (params.toml vehicle.jam_spacing_m)
SEUIL_NF = 0.15  # CLAUDE.md : fluide < 15 %
NUIT = [1, 2, 3, 4]  # heures « sans demande » de la signature (d), choix fixé avant calcul
STOCK_PLEIN = 0.9  # storage_fill à partir duquel l'arête est dite à stock plein (choix ici)
S_VALEURS = {"b_s1000": 1000.0, "b_s800": 800.0, "b_s1200": 1200.0}  # Cerema A p.4, B p.35
CLES_LISTE = ("psv:lanes", "bus:lanes", "bicycle:lanes")
CLES_NOMBRE = ("lanes:psv", "lanes:bus")


def _sha16(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16]


def suffixes(direction: str, oneway: bool) -> tuple[str, ...]:
    """Suffixes d'étiquettes OSM qui décrivent le sens de l'arête."""
    if oneway:
        return ("", ":forward")
    return (":forward",) if direction == "fwd" else (":backward",)


def voies_reservees(tags: dict, direction: str, oneway: bool) -> tuple[int, int]:
    """(explicites, latérales) : voies réservées comprises dans `lanes` (listes `*:lanes` et
    nombres `lanes:psv|bus`), et voies de bus latérales `busway*=lane` du côté du sens."""
    pos: set[int] = set()
    nombre = 0
    for suf in suffixes(direction, oneway):
        for k in CLES_LISTE:
            v = tags.get(k + suf)
            if v:
                pos |= {i for i, x in enumerate(v.split("|")) if x.strip() == "designated"}
        for k in CLES_NOMBRE:
            v = tags.get(k + suf)
            if v and v.strip().isdigit():
                nombre = max(nombre, int(v))
    explicites = max(len(pos), nombre)
    if oneway:
        cotes = ("busway", "busway:right", "busway:left", "busway:both")
    elif direction == "fwd":
        cotes = ("busway", "busway:right", "busway:both")
    else:
        cotes = ("busway", "busway:left", "busway:both")
    laterales = sum(1 for c in cotes if tags.get(c) == "lane")
    return explicites, laterales


def voies_corrigees(lanes: int, n_reservees: int) -> int:
    """Voies générales : jamais sous 1 (une voie unique étiquetée bus n'a pas été comptée)."""
    return max(1, lanes - n_reservees) if lanes > n_reservees else lanes


def lire_tags(path: Path, ids: set[int]) -> dict[int, dict]:
    tags: dict[int, dict] = {}
    for _, el in ET.iterparse(path, events=("end",)):
        if el.tag == "way":
            i = int(el.get("id"))
            if i in ids:
                tags[i] = {t.get("k"): t.get("v") for t in el.findall("tag")}
            el.clear()
        elif el.tag == "node":
            el.clear()
    return tags


def table_voies(net: pl.DataFrame, aretes: list[int], tags: dict[int, dict]) -> pl.DataFrame:
    """Par arête du secteur simulé : voies du réseau et des trois variantes."""
    rows = []
    sub = net.filter(pl.col("edge_id").is_in(aretes))
    for r in sub.select(
        "edge_id", "osm_way_id", "lanes", "direction", "oneway", "lanes_avant_v12c", "source_voies"
    ).iter_rows(named=True):
        t = tags.get(int(r["osm_way_id"]), {})
        ex, lat = voies_reservees(t, r["direction"], bool(r["oneway"]))
        bas = voies_corrigees(int(r["lanes"]), ex)
        haut = voies_corrigees(int(r["lanes"]), max(ex, lat))
        osm = haut
        avant = r["lanes_avant_v12c"]
        if r["source_voies"] in ("bdtopo", "osm_bdtopo") and avant is not None and avant < osm:
            osm = max(1, int(avant))
        rows.append(
            {
                "edge_id": int(r["edge_id"]),
                "lanes": int(r["lanes"]),
                "explicites": ex,
                "laterales": lat,
                "a_bas": bas,
                "a_haut": haut,
                "a_osm": osm,
                "source_voies": r["source_voies"],
            }
        )
    return pl.DataFrame(rows)


def reseau_variante(net: pl.DataFrame, tv: pl.DataFrame, col: str) -> pl.DataFrame:
    """Réseau complet dont seules `lanes` et `storage_veh` changent sur les arêtes de `tv`."""
    m = dict(zip(tv["edge_id"].to_list(), tv[col].to_list(), strict=True))
    out = net.with_columns(
        lanes=pl.col("edge_id").replace_strict(m, default=pl.col("lanes")).cast(net["lanes"].dtype)
    )
    return out.with_columns(storage_veh=pl.col("length_m") * pl.col("lanes") / VEH_SPACING_M)


def part_ecart(nf_p: float, nf_0: float, nf_obs: float) -> float:
    """Part de l'écart d'états comblée par la piste p (négative si elle l'agrandit)."""
    return (nf_p - nf_0) / (nf_obs - nf_0)


def signature_nuit(par_serie: pl.DataFrame) -> float:
    """Plancher de (d) : Σ n_pointe × min(NF_pointe, NF_nuit) / Σ n_pointe (fraction)."""
    p = par_serie.drop_nulls(["nf_pointe", "nf_nuit"])
    w = p["n_pointe"].to_numpy().astype(float)
    m = np.minimum(p["nf_pointe"].to_numpy(), p["nf_nuit"].to_numpy())
    return float((w * m).sum() / w.sum()) if w.sum() > 0 else float("nan")


def perimetre():
    if splits_guard.calage_scope() is None:
        raise SystemExit("fichier de split absent : refusé (calage seul, splits_guard)")
    days = sorted(cr.restrict_days(dp.jours_retenus(2025)))
    assert set(days) <= splits_guard.calage_scope()[0]
    se = cr.station_edges(pl.read_parquet(cr.SENSORS))
    se, _ = cr.sans_jumelles(se, cr.K3_PAIRES)
    ser = gs.series_secteur(se, cr.lire_secteur(SCORE))
    ids = sorted(int(i) for i in ser["iu_ac"].unique().to_list())
    assert set(ids) <= splits_guard.score_scope()["calage"]
    return days, ser, ids


def observe(ids: list[int], days) -> pl.DataFrame:
    return (
        pl.scan_parquet(cr.COUNTS)
        .filter(
            pl.col("usable")
            & pl.col("iu_ac").is_in(ids)
            & pl.col("t_start_local").dt.date().is_in(days)
        )
        .with_columns(
            iu_ac=pl.col("iu_ac").cast(pl.Int64),
            hour=pl.col("t_start_local").dt.hour().cast(pl.Int64),
            jour=pl.col("t_start_local").dt.date(),
        )
        .group_by("iu_ac", "hour", "jour")
        .agg(q=pl.col("q").cast(pl.Float64).mean(), k=pl.col("k").cast(pl.Float64).mean() / 100.0)
        .collect()
    )


def etats_run(run_dir: Path, ser: pl.DataFrame, sans_k: list[int]) -> dict:
    sim = pl.read_parquet(
        run_dir / "edges_hourly.parquet",
        columns=["edge_id", "hour", "seed", "flow_veh", "occupancy", "storage_fill", "stuck"],
    ).with_columns(pl.col("edge_id").cast(pl.Int64), pl.col("hour").cast(pl.Int64))
    simp = sim.filter(pl.col("hour").is_in(cr.POINTE))
    eh = simp.group_by("edge_id", "hour").agg(
        q=pl.col("flow_veh").cast(pl.Float64).mean(), occ=pl.col("occupancy").mean()
    )
    ms = (
        ser.join(eh, on="edge_id")
        .group_by("iu_ac", "hour")
        .agg(occ=pl.col("occ").mean(), m=pl.col("q").mean())
        .filter(~pl.col("iu_ac").is_in(sans_k))
        .sort("iu_ac", "hour")
    )
    notees = simp.filter(pl.col("edge_id").is_in(ser["edge_id"].unique().to_list()))
    occ = ms["occ"].to_numpy()
    return {
        "nf": float((occ >= SEUIL_NF).mean()),
        "n": int(occ.size),
        "occ_max": float(occ.max()),
        "occ_med": float(np.median(occ)),
        "debit_series_pointe": float(ms["m"].sum()),
        "stock_plein_notees": float((notees["storage_fill"] >= STOCK_PLEIN).mean()),
        "stock_plein_secteur": float((simp["storage_fill"] >= STOCK_PLEIN).mean()),
        "coinces_pointe_notees": int(notees["stuck"].sum()),
        "coinces_jour_total": int(sim["stuck"].sum()),
        "nf_par_serie": dict(
            ms.group_by("iu_ac")
            .agg(nf=(pl.col("occ") >= SEUIL_NF).mean())
            .sort("iu_ac")
            .iter_rows()
        ),
        "edges_sha16": _sha16(run_dir / "edges_hourly.parquet"),
        "nf_par_serie_heure": ms.select("iu_ac", "hour", nf_sim=pl.col("occ") >= SEUIL_NF),
    }


def localisation(okp: pl.DataFrame, sim_nf: pl.DataFrame) -> dict:
    """Le non fluide simulé tombe-t-il au bon endroit ? Sur les heures-capteurs-jours observées :
    rappel = P(simulé non fluide | observé non fluide), fausse alarme = P(simulé non fluide |
    observé fluide) ; série-heure simulée appariée à chaque jour observé."""
    j = okp.join(sim_nf, on=["iu_ac", "hour"]).with_columns(nf_obs=pl.col("k") >= SEUIL_NF)
    nf = j.filter(pl.col("nf_obs"))
    fl = j.filter(~pl.col("nf_obs"))
    return {
        "rappel_nf": float(nf["nf_sim"].mean()) if nf.height else float("nan"),
        "fausse_alarme_nf": float(fl["nf_sim"].mean()) if fl.height else float("nan"),
    }


def arrondi(x, n: int = 9):
    """Arrondit les flottants (sortie idempotente malgré l'ordre de sommation de polars)."""
    if isinstance(x, float):
        return round(x, n)
    if isinstance(x, dict):
        return {k: arrondi(v, n) for k, v in x.items()}
    if isinstance(x, list):
        return [arrondi(v, n) for v in x]
    return x


def cmd_prepare(a) -> None:
    net = pl.read_parquet(cr.NETWORK)
    aretes = sorted(int(e) for e in pl.read_parquet(SIMULE)["edge_id"].to_list())
    ids = {int(w) for w in net.filter(pl.col("edge_id").is_in(aretes))["osm_way_id"].to_list()}
    tags = lire_tags(OSM, ids)
    tv = table_voies(net, aretes, tags)
    a.out_dir.mkdir(parents=True, exist_ok=True)
    tv.write_parquet(a.out_dir / "voies_s7.parquet")
    out = {"osm_sha16": _sha16(OSM), "reseau_sha16": _sha16(cr.NETWORK), "ways": len(tags)}
    for col in ("a_bas", "a_haut", "a_osm"):
        p = a.out_dir / f"network_{col}.parquet"
        reseau_variante(net, tv, col).write_parquet(p)
        ch = tv.filter(pl.col(col) != pl.col("lanes"))
        out[col] = {
            "aretes_changees": ch.height,
            "voies_retirees": int((ch["lanes"] - ch[col]).sum()),
            "sha16": _sha16(p),
        }
    par = json.loads(a.params.read_text())
    for nom, s in S_VALEURS.items():
        q = json.loads(json.dumps(par))
        q["supply"]["saturation_flow_vphgpl"] = s
        q["etiquette_sensibilite"] = f"S7 {nom} HORS GO, Cerema A p.4 / B p.35"
        p = a.out_dir / f"params_{nom}.json"
        p.write_text(json.dumps(q, indent=1, sort_keys=True), encoding="utf-8")
        out[nom] = {"s": s, "sha16": _sha16(p)}
    out["params_sha16"] = _sha16(a.params)
    (a.out_dir / "prepare.json").write_text(json.dumps(out, indent=1, sort_keys=True))
    print(json.dumps(out, indent=1, sort_keys=True))


def cmd_analyse(a) -> None:
    days, ser, ids = perimetre()
    obs = observe(ids, days)
    op = obs.filter(pl.col("hour").is_in(cr.POINTE))
    avec_k = set(op.filter(pl.col("k") > 0)["iu_ac"].unique().to_list())
    sans_k = sorted(set(ids) - avec_k)
    ok = obs.filter(~pl.col("iu_ac").is_in(sans_k) & (pl.col("k") > 0))
    okp = ok.filter(pl.col("hour").is_in(cr.POINTE))
    nf_obs = float((okp["k"] >= SEUIL_NF).mean())
    moy = okp.group_by("iu_ac", "hour").agg(k=pl.col("k").mean())
    nf_obs_moy = float((moy["k"] >= SEUIL_NF).mean())
    nuit = ok.filter(pl.col("hour").is_in(NUIT))
    par_serie = (
        okp.group_by("iu_ac")
        .agg(nf_pointe=(pl.col("k") >= SEUIL_NF).mean(), n_pointe=pl.len())
        .join(
            nuit.group_by("iu_ac").agg(
                nf_nuit=(pl.col("k") >= SEUIL_NF).mean(),
                n_nuit=pl.len(),
                q_nuit=pl.col("q").median(),
            ),
            on="iu_ac",
            how="left",
        )
        .sort("iu_ac")
    )
    plancher_d = signature_nuit(par_serie)

    base = etats_run(SIM / a.base, ser, sans_k)
    runs = {"base": base}
    for spec in a.run:
        nom, d = spec.split("=", 1)
        runs[nom] = etats_run(SIM / d, ser, sans_k)
    if a.s2_go:
        runs["S2_go"] = etats_run(SIM / "S2_go", ser, sans_k)
    for r in runs.values():
        r["part_ecart"] = part_ecart(r["nf"], base["nf"], nf_obs)
        r["debit_rel_base"] = r["debit_series_pointe"] / base["debit_series_pointe"] - 1.0
        r.update(localisation(okp, r["nf_par_serie_heure"]))
        del r["nf_par_serie_heure"]
    out = {
        "jours_calage": len(days),
        "series": ids,
        "series_sans_k": sans_k,
        "nf_obs_heures_jours": nf_obs,
        "nf_obs_moyenne_jours": nf_obs_moy,
        "n_obs_pointe": okp.height,
        "ecart_pts": nf_obs - base["nf"],
        "d_plancher_nuit": plancher_d,
        "d_part_ecart": plancher_d / (nf_obs - base["nf"]),
        "par_serie_obs": par_serie.to_dicts(),
        "runs": runs,
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(
        json.dumps(arrondi(out), ensure_ascii=False, indent=1, sort_keys=True, default=str)
    )
    print(json.dumps({k: v for k, v in out.items() if k != "par_serie_obs"}, default=str))


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--params", type=Path, default=cr.PROC / "params.json")
    q = sub.add_parser("analyse")
    q.add_argument("--base", required=True, help="dossier de results/sim du run de base")
    q.add_argument("--run", action="append", default=[], help="nom=dossier de results/sim")
    q.add_argument("--s2-go", action="store_true", help="ajoute results/sim/S2_go")
    q.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    cmd_prepare(a) if a.cmd == "prepare" else cmd_analyse(a)


if __name__ == "__main__":
    main()
