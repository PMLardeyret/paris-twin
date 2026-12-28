"""PROGRAMME 2.6 (sprint GO, étape e ; ROADMAP 1d ; AUD-R4, PORTE1-R2) : calage rapide de l'offre.

Usage (depuis pipeline/) :
    uv run python -m pipeline.offre_calage [--force] [--verif] [--sens]

Estime, sur les nuages débit-occupation OBSERVÉS, et sans jamais lire une métrique ni un run du GO :
- le débit maximal par voie de chaque série (enveloppe haute du nuage) : sur une voie à feux, il
  vaut s x g/C (débit de saturation x part de vert effective) ; borne basse de s ;
- l'occupation critique observée (occupation où l'enveloppe culmine), par classe de vitesse
  limite (30 / 50 km/h), à comparer à l'occupation du modèle à la même capacité.

Données admises (refus sinon) : stations de calage hors jumelles des tenues (ADR-010 p.15) et de
bordure (entrées visibles), lues par `splits_guard` ; jours de calage seuls ; une série par groupe
K3 (représentant, ADR-002), arcs `usable` de `sensor_edges_v3` ; lignes `usable` de `counts`.

Définitions (fixées avant tout chiffre) :
- voies d'une série = voies (réseau v12c v3) de ses arcs usables ; série gardée dans l'estimation
  principale seulement si tous ses arcs ont le même nombre de voies et la même vitesse limite ;
- nuage d'une série = heures (q / voies, k en %) des jours de calage ; classes d'occupation de
  `BIN_K` points ; enveloppe = quantile `Q_ENV` du débit par classe d'au moins `MIN_BIN` heures ;
- q_cap = maximum de l'enveloppe ; k_crit = centre de la classe correspondante ; série retenue
  si elle a au moins `MIN_H` heures et une enveloppe sur au moins `MIN_BINS` classes ;
- k_crit « intérieur » si au moins une classe d'enveloppe dépasse k_crit + 5 points (branche
  descendante observée) ; sinon q_cap est une borne basse (capacité jamais atteinte) ;
- occupation du modèle à q_cap (vitesse libre, pas de file sur la boucle) =
  q_cap x `vehicle.occupancy_eff_length_m` / vitesse limite (convention de `loop_occupancy`) ;
- vitesse implicite au maximum = q_cap x l_eff / k_crit (Edie, longueur effective du modèle) ;
- agrégats par classe de vitesse : médiane, quartiles, IC 95 % de la médiane par bootstrap
  (`N_BOOT` tirages, graine `SEED`) sur les séries.
Sorties (jamais écrasées sans --force) : `data/processed/offre_calage_v1.parquet` (une ligne par
série), `data/processed/offre_calage_v1_stats.json` ; `--sens` : fichiers de paramètres de
sensibilité étiquetés `data/processed/params_sens_offre_<étiquette>.json` (copie de
`params.json`, une seule clé changée, étiquette dans la clé `etiquette_sensibilite`).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

from pipeline import splits_guard
from pipeline.feux_reference import arcs_observes, stations_admises

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
NETWORK = PROC / "network_paris_v12c_v3.parquet"
SCORE = PROC / "secteur_magenta_score_v1.parquet"
SENSORS = PROC / "sensor_edges_v4.parquet"
COUNTS = PROC / "counts.parquet"
PAIRES_K3 = PROC / "doublons_k3_paires_v4.parquet"
PARAMS = PROC / "params.json"
OUT = PROC / "offre_calage_v1.parquet"
OUT_STATS = PROC / "offre_calage_v1_stats.json"
PLANS_CSV = ROOT / "docs" / "reports" / "S2_feux_plans_v1.csv"

# Choix de méthode (DEC-log, 28 déc.), fixés avant tout chiffre.
BIN_K = 2.0  # largeur d'une classe d'occupation (points de %)
Q_ENV = 0.95  # quantile de l'enveloppe haute
MIN_BIN = 5  # heures minimales par classe
MIN_H = 200  # heures minimales par série
MIN_BINS = 4  # classes minimales d'enveloppe
DESC_PTS = 5.0  # branche descendante : une classe au-delà de k_crit + 5 points
N_BOOT = 2000
SEED = 20261228
VITESSES = (30.0, 50.0)


def _sha256(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ------------------------------------------------------------------ séries


def series(se: pl.DataFrame, net: pl.DataFrame, lots: dict[int, str], secteur: set[int]):
    """Une ligne par série admise : voies, vitesse limite, homogénéité, secteur."""
    arcs = arcs_observes(se, set(lots))
    a = arcs.join(
        net.select(
            pl.col("edge_id").cast(pl.Int64), "lanes", "maxspeed_kmh", "highway", "source_voies"
        ),
        on="edge_id",
        how="left",
    )
    return (
        a.group_by("iu_ac")
        .agg(
            n_arcs=pl.len(),
            voies=pl.col("lanes").mode().min(),
            voies_min=pl.col("lanes").min(),
            voies_max=pl.col("lanes").max(),
            v_kmh=pl.col("maxspeed_kmh").mode().min(),
            v_min=pl.col("maxspeed_kmh").min(),
            v_max=pl.col("maxspeed_kmh").max(),
            highway=pl.col("highway").mode().min(),
            source_voies=pl.col("source_voies").mode().min(),
            secteur=pl.col("edge_id").is_in(sorted(secteur)).any(),
        )
        .with_columns(
            homogene=(pl.col("voies_min") == pl.col("voies_max"))
            & (pl.col("v_min") == pl.col("v_max")),
            lot=pl.col("iu_ac").replace_strict(lots, return_dtype=pl.String),
        )
        .sort("iu_ac")
    )


def nuage(counts: pl.LazyFrame, stations: list[int], days: list) -> pl.DataFrame:
    """(iu_ac, q, k) des heures admises (lignes usable, q et k présents, jours de calage)."""
    return (
        counts.filter(
            pl.col("usable")
            & pl.col("q").is_not_null()
            & pl.col("k").is_not_null()
            & pl.col("iu_ac").cast(pl.Int64).is_in(sorted(stations))
            & pl.col("t_start_local").dt.date().is_in(sorted(days))
        )
        .select(
            pl.col("iu_ac").cast(pl.Int64),
            pl.col("q").cast(pl.Float64),
            pl.col("k").cast(pl.Float64),
        )
        .collect()
    )


def enveloppe(obs: pl.DataFrame, voies: dict[int, int]) -> pl.DataFrame:
    """Par série : q_cap (véh/h/voie), k_crit (%), intérieur, effectifs (voir docstring)."""
    d = obs.with_columns(
        q_voie=pl.col("q") / pl.col("iu_ac").replace_strict(voies, return_dtype=pl.Float64),
        classe=(pl.col("k") / BIN_K).floor(),
    )
    n_h = d.group_by("iu_ac").agg(n_h=pl.len(), q99_voie=pl.col("q_voie").quantile(0.99))
    env = (
        d.group_by("iu_ac", "classe")
        .agg(qe=pl.col("q_voie").quantile(Q_ENV, interpolation="linear"), n=pl.len())
        .filter(pl.col("n") >= MIN_BIN)
        .sort("iu_ac", "classe")
    )
    rows = []
    for (iu,), g in env.group_by("iu_ac", maintain_order=True):
        if g.height < MIN_BINS:
            continue
        i = int(np.argmax(g["qe"].to_numpy()))
        cl = g["classe"].to_numpy()
        kc = (cl[i] + 0.5) * BIN_K
        rows.append(
            {
                "iu_ac": int(iu),
                "q_cap_voie": float(g["qe"][i]),
                "k_crit_pct": float(kc),
                "interieur": bool((cl * BIN_K > kc + DESC_PTS).any()),
                "n_classes": g.height,
            }
        )
    schema = {
        "iu_ac": pl.Int64,
        "q_cap_voie": pl.Float64,
        "k_crit_pct": pl.Float64,
        "interieur": pl.Boolean,
        "n_classes": pl.Int64,
    }
    r = pl.DataFrame(rows, schema=schema)
    return r.join(n_h, on="iu_ac", how="inner").filter(pl.col("n_h") >= MIN_H).sort("iu_ac")


def mediane_ic(x: np.ndarray, rng: np.random.Generator) -> dict:
    """Médiane, quartiles et IC 95 % bootstrap de la médiane ; None si moins de 5 valeurs."""
    x = np.asarray(x, dtype=float)
    if x.size < 5:
        return {"n": int(x.size)}
    b = np.median(rng.choice(x, size=(N_BOOT, x.size), replace=True), axis=1)
    return {
        "n": int(x.size),
        "mediane": float(np.median(x)),
        "q25": float(np.quantile(x, 0.25)),
        "q75": float(np.quantile(x, 0.75)),
        "p90": float(np.quantile(x, 0.90)),
        "ic95": [float(np.quantile(b, 0.025)), float(np.quantile(b, 0.975))],
    }


def estimer(obs: pl.DataFrame, ser: pl.DataFrame, l_eff: float) -> pl.DataFrame:
    """Table par série : enveloppe + occupation du modèle à q_cap + vitesse implicite."""
    voies = dict(zip(ser["iu_ac"].to_list(), ser["voies"].to_list(), strict=True))
    env = enveloppe(obs.filter(pl.col("iu_ac").is_in(list(voies))), voies)
    return (
        ser.join(env, on="iu_ac", how="inner")
        .with_columns(
            occ_modele_pct=pl.col("q_cap_voie") * l_eff / (pl.col("v_kmh") * 1000.0) * 100.0,
            v_implicite_kmh=pl.col("q_cap_voie") * l_eff / (pl.col("k_crit_pct") * 10.0),
        )
        .sort("iu_ac")
    )


def par_voies(t: pl.DataFrame) -> list[dict]:
    """Diagnostic : q_cap par voie et k_crit médians par (vitesse, voies), séries homogènes."""
    return (
        t.filter(pl.col("homogene") & pl.col("v_kmh").is_in(list(VITESSES)))
        .group_by("v_kmh", "voies")
        .agg(
            n=pl.len(),
            q_cap_voie_med=pl.col("q_cap_voie").median(),
            q_cap_voie_p90=pl.col("q_cap_voie").quantile(0.9),
            q_cap_voie_max=pl.col("q_cap_voie").max(),
            q_cap_serie_med=(pl.col("q_cap_voie") * pl.col("voies")).median(),
            k_crit_med=pl.col("k_crit_pct").median(),
            part_interieur=pl.col("interieur").mean(),
        )
        .sort("v_kmh", "voies")
        .to_dicts()
    )


def gc_refA(plans_csv: Path, se: pl.DataFrame, t: pl.DataFrame) -> pl.DataFrame:
    """DIAGNOSTIC (secteur) : g/C effectif de la référence A sur les arcs des séries du secteur.

    g/C = vert effectif / cycle de la phase qui sert l'arc (min sur les arcs de la série) ;
    `s_equiv` = q_cap / g/C : débit de saturation qui ferait de q_cap la capacité du modèle.
    Circularité : les verts de la référence A viennent des débits de calage (S2_feux_v1)."""
    p = (
        pl.read_csv(plans_csv)
        .with_columns(
            gc=pl.col("eff_green_s") / pl.col("cycle_s"),
            e=pl.col("aretes").cast(pl.String).str.split(" "),
        )
        .explode("e")
        .filter(pl.col("e").str.len_chars() > 0)
        .with_columns(edge_id=pl.col("e").cast(pl.Int64))
    )
    sect = t.filter(pl.col("secteur"))
    a = arcs_observes(se, set(sect["iu_ac"].to_list()))
    g = (
        a.join(p.select("edge_id", "gc"), on="edge_id")
        .group_by("iu_ac")
        .agg(gc_refA=pl.col("gc").min())
    )
    return (
        sect.join(g, on="iu_ac")
        .with_columns(
            s_equiv=pl.col("q_cap_voie") / pl.col("gc_refA"),
        )
        .select("iu_ac", "voies", "q_cap_voie", "k_crit_pct", "interieur", "gc_refA", "s_equiv")
        .sort("iu_ac")
    )


def agreger(t: pl.DataFrame) -> dict:
    """Agrégats par classe de vitesse et sous-ensemble (principal = homogène, intérieur)."""
    rng = np.random.default_rng(SEED)
    out: dict = {}
    for v in VITESSES:
        base = t.filter(pl.col("homogene") & (pl.col("v_kmh") == v))
        for nom, sub in (
            ("toutes", base),
            ("interieur", base.filter(pl.col("interieur"))),
            ("secteur", base.filter(pl.col("secteur"))),
        ):
            out[f"{int(v)}_kmh_{nom}"] = {
                c: mediane_ic(sub[c].to_numpy(), rng)
                for c in ("q_cap_voie", "k_crit_pct", "occ_modele_pct", "v_implicite_kmh")
            }
    return out


# ------------------------------------------------------------------ construction


def charger():
    days, lots = stations_admises(PAIRES_K3)
    se = pl.read_parquet(SENSORS)
    net = pl.read_parquet(
        NETWORK, columns=["edge_id", "lanes", "maxspeed_kmh", "highway", "source_voies"]
    )
    secteur = set(pl.read_parquet(SCORE)["edge_id"].cast(pl.Int64).to_list())
    ser = series(se, net, lots, secteur)
    params = json.loads(PARAMS.read_text(encoding="utf-8"))
    return days, lots, ser, params


def build(counts: pl.LazyFrame | None = None) -> tuple[pl.DataFrame, dict]:
    days, lots, ser, params = charger()
    counts = pl.scan_parquet(COUNTS) if counts is None else counts
    obs = nuage(counts, ser["iu_ac"].to_list(), days)
    l_eff = float(params["vehicle"]["occupancy_eff_length_m"])
    t = estimer(obs, ser, l_eff)
    stats = {
        "tache": "PROGRAMME 2.6, sprint GO étape e (calibration-scientist)",
        "splits_sha256": splits_guard.splits_hash(),
        "jours_calage": len(days),
        "stations_admises": len(lots),
        "series_k3": ser.height,
        "series_homogenes": int(ser["homogene"].sum()),
        "heures_admises": obs.height,
        "series_estimees": t.height,
        "methode": {
            "BIN_K": BIN_K,
            "Q_ENV": Q_ENV,
            "MIN_BIN": MIN_BIN,
            "MIN_H": MIN_H,
            "MIN_BINS": MIN_BINS,
            "DESC_PTS": DESC_PTS,
            "N_BOOT": N_BOOT,
            "SEED": SEED,
        },
        "params_actuels": {
            "saturation_flow_vphgpl": params["supply"]["saturation_flow_vphgpl"],
            "occupancy_eff_length_m": l_eff,
            "critical_occupancy_min": params["supply"]["critical_occupancy_min"],
            "critical_occupancy_max": params["supply"]["critical_occupancy_max"],
        },
        "agregats": agreger(t),
        "par_voies": par_voies(t),
        "entrees_sha256": {
            str(p.relative_to(ROOT)): _sha256(p)
            for p in (NETWORK, SCORE, SENSORS, COUNTS, PAIRES_K3, PARAMS)
        },
    }
    if PLANS_CSV.exists():
        s = float(params["supply"]["saturation_flow_vphgpl"])
        g = gc_refA(PLANS_CSV, pl.read_parquet(SENSORS), t)
        stats["diagnostic_refA_secteur"] = {
            "plans_sha256": _sha256(PLANS_CSV),
            "n_series": g.height,
            "gc_refA_med": float(g["gc_refA"].median()) if g.height else None,
            "cap_modele_voie_med": s * float(g["gc_refA"].median()) if g.height else None,
            "q_cap_voie_med": float(g["q_cap_voie"].median()) if g.height else None,
            "s_equiv_med": float(g["s_equiv"].median()) if g.height else None,
            "s_equiv_max": float(g["s_equiv"].max()) if g.height else None,
            "series": g.to_dicts(),
        }
    return t, stats


def verifier() -> dict:
    """Preuve qu'aucune ligne non admise n'entre : brouillage x3 = identique ; témoin x1,5 change."""
    days, _lots, ser, _ = charger()
    adm = ser["iu_ac"].to_list()
    base = pl.scan_parquet(COUNTS).filter(pl.col("t_start_local").dt.year() == 2025)
    ok_row = pl.col("iu_ac").cast(pl.Int64).is_in(sorted(adm)) & pl.col(
        "t_start_local"
    ).dt.date().is_in(sorted(days))
    t0, _ = build(base)
    brouille = base.with_columns(
        q=pl.when(ok_row).then(pl.col("q")).otherwise(pl.col("q") * 3),
        k=pl.when(ok_row).then(pl.col("k")).otherwise(pl.col("k") * 3),
    )
    t1, _ = build(brouille)
    temoin = base.with_columns(q=pl.when(ok_row).then(pl.col("q") * 1.5).otherwise(pl.col("q")))
    t2, _ = build(temoin)
    return {"brouillage_identique": t0.equals(t1), "temoin_change": not t0.equals(t2)}


def sensibilite(valeurs: dict[str, float], dest: Path = PROC) -> list[Path]:
    """Fichiers de paramètres étiquetés : copie de params.json, `saturation_flow_vphgpl` changé."""
    base = json.loads(PARAMS.read_text(encoding="utf-8"))
    out = []
    for etiq, s in valeurs.items():
        p = json.loads(json.dumps(base))
        p["supply"]["saturation_flow_vphgpl"] = float(s)
        p["etiquette_sensibilite"] = (
            f"SENSIBILITE offre {etiq} (S2_offre_v1) : saturation_flow_vphgpl = {s:g} "
            f"au lieu de {base['supply']['saturation_flow_vphgpl']:g} ; non verrouillé, hors GO"
        )
        f = dest / f"params_sens_offre_{etiq}.json"
        f.write_text(json.dumps(p, ensure_ascii=False, indent=1, sort_keys=True) + "\n", "utf-8")
        out.append(f)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--verif", action="store_true")
    ap.add_argument(
        "--sens",
        nargs="*",
        metavar="ETIQ=S",
        help="fichiers de sensibilité, ex. s1600=1600 s2000=2000",
    )
    a = ap.parse_args(argv)
    if a.sens:
        vals = {kv.split("=")[0]: float(kv.split("=")[1]) for kv in a.sens}
        for f in sensibilite(vals):
            print(f"écrit : {f}")
        return 0
    if a.verif:
        v = verifier()
        print(json.dumps(v))
        return 0 if v["brouillage_identique"] and v["temoin_change"] else 1
    if not a.force and (OUT.exists() or OUT_STATS.exists()):
        print(f"{OUT} existe : --force pour réécrire", file=sys.stderr)
        return 2
    t, stats = build()
    t.write_parquet(OUT)
    stats["sortie_sha256"] = _sha256(OUT)
    OUT_STATS.write_text(json.dumps(stats, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(json.dumps(stats["agregats"], ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
