"""Protocole v3, P1 (S10_protocole_go_v3_v3 § 3.0, ADR-013 p.2) : A0, voies générales de tout Paris.

Usage (depuis pipeline/) :
    uv run python -m pipeline.voies_generales [--force]

Règle a_bas de S7_capacite_v1 § A (a), reprise à l'identique de tools/s7_capacite.py
(`suffixes`, `voies_reservees`, `voies_corrigees`, `lire_tags`), sans changement :
voies générales = `lanes` moins les positions `designated` de `psv:lanes`, `bus:lanes`,
`bicycle:lanes` (union) ou `lanes:psv` / `lanes:bus` si plus grand, dans le sens de l'arête,
jamais sous 1. Les voies latérales `busway*=lane` ne comptent pas en a_bas (colonne `laterales`
publiée à titre d'information seulement).

Ce module ne lit que le réseau et l'extrait OSM inscrit dans data/SOURCES.md ; il ne lit aucun
comptage ni station. Sorties : `voies_generales_v1.parquet`, `voies_generales_v1_stats.json`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import xml.etree.ElementTree as ET
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
NETWORK = PROC / "network_paris_v12c_v3.parquet"
OSM = ROOT / "data" / "raw" / "osm" / "paris_highways.osm"
SECTEUR = PROC / "secteur_magenta_simule_v1.parquet"
OUT = PROC / "voies_generales_v2.parquet"
STATS = PROC / "voies_generales_v2_stats.json"
OUT_V1 = PROC / "voies_generales_v1.parquet"  # gardé sur disque, comparaison v1 / v2
CLES_LISTE = ("psv:lanes", "bus:lanes", "bicycle:lanes")
CLES_NOMBRE = ("lanes:psv", "lanes:bus")
# Chiffres de S7_capacite_v1 § A (a) / résultats : arêtes du secteur simulé corrigées en a_bas.
S7_A_BAS_SECTEUR = 58
S7_SECTEUR_ARETES = 580


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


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


def _entier(v: str | None) -> int | None:
    return int(v.strip()) if v and v.strip().isdigit() else None


def voies_depart(lanes: int, tags: dict, oneway: bool) -> tuple[int, str]:
    """v2 (A0-B1, DEC-log du 2 janv. 2027, à la lettre) : voies de départ d'une arête de way à
    sens unique, sans les voies du sens opposé. Retourne (voies de départ, statut) ; statut
    `appliquee` (départ lu dans `lanes:forward|backward`), `a_part` (le `lanes` du réseau n'égale
    pas le `lanes` total du way alors que la clause s'applique), `` (hors clause, inchangé).
    Sens lus dans le sens de circulation : pour `oneway=-1` forward et backward sont permutés.
    Clause : lanes:forward < total, ou lanes:backward >= 1."""
    if not oneway:
        return lanes, ""
    fwd, bwd = _entier(tags.get("lanes:forward")), _entier(tags.get("lanes:backward"))
    if tags.get("oneway") == "-1":
        fwd, bwd = bwd, fwd
    total = _entier(tags.get("lanes"))
    if total is None:
        # total du way absent : la clause (lanes:forward < lanes) n'est pas évaluable ; seule la
        # moitié `lanes:backward >= 1` l'est, et elle exige l'égalité avec le `lanes` du réseau
        if bwd is not None and bwd >= 1:
            return lanes, "a_part"
        return lanes, ""
    clause = (fwd is not None and fwd < total) or (bwd is not None and bwd >= 1)
    if not clause:
        return lanes, ""
    if lanes != total:
        return lanes, "a_part"
    depart = fwd if fwd is not None else total - bwd
    return max(1, depart), "appliquee"


def regle(lanes: int, explicites: int, laterales: int, etiquettes: bool) -> str:
    """Règle appliquée à une arête (effectifs du fichier de statistiques)."""
    if explicites == 0:
        return (
            "busway_lateral_ignore_a_bas"
            if laterales > 0
            else ("etiquette_absente" if not etiquettes else "aucune_voie_reservee")
        )
    if lanes <= explicites:
        return "reservees_sans_effet_lanes_insuffisantes"
    if lanes - explicites < 1:  # pragma: no cover - inatteignable (lanes > explicites)
        return "plancher_1"
    return "voies_reservees_retirees"


def table(net: pl.DataFrame, tags: dict[int, dict], v2: bool = True) -> pl.DataFrame:
    rows = []
    for r in net.select("edge_id", "osm_way_id", "lanes", "direction", "oneway").iter_rows(
        named=True
    ):
        t = tags.get(int(r["osm_way_id"]), {})
        ex, lat = voies_reservees(t, r["direction"], bool(r["oneway"]))
        lanes = int(r["lanes"])
        dep, clause = voies_depart(lanes, t, bool(r["oneway"])) if v2 else (lanes, "")
        vg = voies_corrigees(dep, ex)
        rows.append(
            {
                "edge_id": int(r["edge_id"]),
                "osm_way_id": int(r["osm_way_id"]),
                "lanes": lanes,
                "explicites": ex,
                "laterales": lat,
                "voies_depart": dep,
                "a_part": clause == "a_part",
                "voies_gen": vg,
                "regle": regle(dep, ex, lat, bool(t)),
            }
        )
    schema = {
        "edge_id": pl.Int32, "osm_way_id": pl.Int64, "lanes": pl.Int64, "explicites": pl.Int64,
        "laterales": pl.Int64, "voies_depart": pl.Int64, "a_part": pl.Boolean, "voies_gen": pl.Int64,
        "regle": pl.String,
    }  # fmt: skip
    return pl.DataFrame(rows, schema=schema).sort("edge_id")


GRAINE_ECHANTILLON = 20270101
N_ECHANTILLON = 10
CLES_ECHO = (
    CLES_LISTE
    + CLES_NOMBRE
    + (
        "lanes",
        "lanes:forward",
        "lanes:backward",
        "oneway",
        "busway",
        "busway:left",
        "busway:right",
        "busway:both",
    )
)


def brut(t: dict) -> dict:
    return dict(
        sorted((k, v) for k, v in t.items() if k in CLES_ECHO or k.startswith(CLES_ECHO[:5]))
    )


def echantillon(
    tv: pl.DataFrame, tags: dict[int, dict], n: int = N_ECHANTILLON, v2: bool = False
) -> list[dict]:
    """n ways tirés au hasard (graine fixe) parmi ceux dont au moins une arête change (v1) ou
    que la clause v2 touche (voies de départ < `lanes`)."""
    col = "voies_depart" if v2 else "voies_gen"
    ways = sorted(tv.filter(pl.col(col) < pl.col("lanes"))["osm_way_id"].unique().to_list())
    choix = sorted(random.Random(GRAINE_ECHANTILLON).sample(ways, min(n, len(ways))))
    out = []
    for w in choix:
        t = tags.get(w, {})
        brut_w = brut(t)
        ar = tv.filter(pl.col("osm_way_id") == w).select(
            "edge_id", "lanes", "explicites", "voies_gen"
        )
        out.append({"way": w, "osm": brut_w, "aretes": ar.rows()})
    return out


def run(
    net_path: Path,
    osm: Path,
    out: Path,
    stats: Path,
    secteur: Path | None = None,
    v2: bool = True,
    v1: Path | None = None,
) -> dict:
    net = pl.read_parquet(net_path)
    ids = {int(w) for w in net["osm_way_id"].to_list()}
    tags = lire_tags(osm, ids)
    tv = table(net, tags, v2)
    tv.write_parquet(out, compression="zstd", statistics=False)
    st: dict = {
        "aretes": tv.height,
        "ways_reseau": len(ids),
        "ways_trouves_osm": len(tags),
        "effectifs_par_regle": dict(sorted(tv.group_by("regle").len().iter_rows())),
        "aretes_voies_gen_inferieur_lanes": int((tv["voies_gen"] < tv["lanes"]).sum()),
        "voies_retirees": int((tv["lanes"] - tv["voies_gen"]).sum()),
        "sha256_entrees": {net_path.name: sha256(net_path), osm.name: sha256(osm)},
        "sha256_sortie": sha256(out),
    }
    if secteur is not None and secteur.exists():
        sec = {int(e) for e in pl.read_parquet(secteur)["edge_id"].to_list()}
        sub = tv.filter(pl.col("edge_id").is_in(sec))
        st["secteur"] = {
            "aretes": sub.height,
            "voies_gen_inferieur_lanes": int((sub["voies_gen"] < sub["lanes"]).sum()),
            "S7_a_bas": S7_A_BAS_SECTEUR,
            "S7_aretes": S7_SECTEUR_ARETES,
        }
        st["secteur"]["ecart_vs_S7"] = st["secteur"]["voies_gen_inferieur_lanes"] - S7_A_BAS_SECTEUR
    if v2:
        st["aretes_a_part_lanes_reseau_differe_du_total"] = int(tv["a_part"].sum())
        st["aretes_clause_appliquee_voies_depart_inferieur_lanes"] = int(
            (tv["voies_depart"] < tv["lanes"]).sum()
        )
        if v1 is not None and v1.exists():
            t1 = pl.read_parquet(v1).select("edge_id", v1=pl.col("voies_gen"))
            j = tv.join(t1, on="edge_id", how="left")
            ch = j.filter(pl.col("voies_gen") != pl.col("v1"))
            st["sha256_entrees"][v1.name] = sha256(v1)
            st["v1_v2_aretes_qui_changent"] = ch.height
            st["v1_v2_aretes_double_sens_qui_changent"] = int(
                ch.join(net.select("edge_id", "oneway"), on="edge_id")["oneway"].not_().sum()
            )
            hors = j.filter(pl.col("voies_depart") == pl.col("lanes"))
            st["v1_v2_ecarts_hors_clause"] = int((hors["voies_gen"] != hors["v1"]).sum())
            if "secteur" in st:
                sec = {int(e) for e in pl.read_parquet(secteur)["edge_id"].to_list()}
                cs = ch.filter(pl.col("edge_id").is_in(sec))
                st["secteur"]["v1_v2_aretes_qui_changent"] = [
                    {
                        "edge_id": r["edge_id"], "osm_way_id": r["osm_way_id"], "lanes": r["lanes"],
                        "v1": r["v1"], "v2": r["voies_gen"], "osm": brut(tags.get(r["osm_way_id"], {})),
                    }
                    for r in cs.iter_rows(named=True)
                ]  # fmt: skip
    st["echantillon_graine"] = GRAINE_ECHANTILLON
    st["echantillon"] = echantillon(tv, tags, v2=v2)
    stats.write_text(json.dumps(st, indent=1, sort_keys=True), encoding="utf-8")
    return st


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    if OUT.exists() and not a.force:
        raise SystemExit(f"{OUT} existe déjà (--force pour refaire)")
    print(json.dumps(run(NETWORK, OSM, OUT, STATS, SECTEUR, v1=OUT_V1), indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
