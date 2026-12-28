"""Verdict GO / NO-GO du secteur à frontière figée (PROGRAMME 2.8 ; ADR-009, ADR-010 p.14-15).

Définitions FIXÉES AVANT TOUT CHIFFRE RÉEL (sprint GO, étape d2 ; DEC-log du 28 déc.) et testées
sur fixtures (`tests/test_go_secteur.py`). Appelé par `calib_report --go-secteur` ; aucun critère
n'est défini ici autrement que dans CLAUDE.md, PROGRAMME.md l. 47 et ADR-009.

- **Séries** (ADR-009 p.5 amendé par ADR-010 p.16, ADR-002) : stations de calage notées (bordure,
  hors score et jumelles des tenues exclues), règle « au moins une arête `usable` dans le secteur
  noté » ; une série = une station de `sensor_edges_v4` (un représentant par groupe K3 ou
  K3_court : 1308, copie de 1306, sort). Une série sans aucune observation `usable` aux heures de
  pointe des jours de calage (6743) n'est pas mesurable et sort (`series_mesurees`). Nombre
  attendu : 27 séries MESURÉES, refus sinon (contradiction avec un critère annoncé).
- **Valeur simulée d'une série** (BB-R3) : moyenne simple, graine par graine, du débit des arêtes
  `usable` de la série QUI SONT DANS LE SECTEUR NOTÉ (les 2 arêtes hors secteur de 550 et 4980
  sortent) ; jamais de somme par arc.
- **Jours** (ADR-009 p.4) : jours de calage seuls (`splits_guard.restrict_days`) ; stations
  tenues et jumelles des tenues jamais lues (refus si présentes).
- **GEH, verdict** (ADR-009 p.2) : unité = (série, heure de pointe, jour de calage) avec une
  observation `usable` ; pour chaque graine s, p_s = part des unités où GEH(M_s, C_jour) < 5 ;
  valeur = moyenne des p_s, IC 95 % de Student sur les graines. Information sans verdict : même
  calcul sur la moyenne des jours de calage (unité série × heure).
- **Somme horaire, verdict** (ADR-009 p.3, ADR-010 p.14) : pour chaque heure de pointe h, séries
  ayant au moins un jour observé à h ; S_C(h) = Σ séries de la moyenne de C sur leurs jours de
  calage observés à h ; S_M,s(h) = Σ séries de M_s ; écart_s(h) = 100 (S_M,s − S_C) / S_C ;
  valeur = moyenne des écart_s, IC 95 % sur les graines. Critère tenu si |écart| < seuil À CHAQUE
  heure de pointe. Informations sans verdict : pointe agrégée (Σ sur les 5 heures) ; variante
  « jours communs » (R11 de S2_validation_v1 : seuls les jours où toutes les séries de l'heure
  sont observées) ; GEH de la somme.
- **Seuils** : GO = PROGRAMME.md l. 47 (somme < 10 %, GEH ≥ 55 %), options `--go-seuil-*` ;
  critères de CLAUDE.md (5 %, 70 %) rapportés à côté, inchangés.
- **Lignes à part, sans verdict** (S2-2, B4i-W4) : séries dont une arête notée est à 3 arêtes au
  plus en aval d'une entrée observée du run (entrée = 0) ; séries jumelles K3 d'une station hors
  score. Pour chaque sous-ensemble : la valeur sur le sous-ensemble et sur le reste.
"""

from __future__ import annotations

import datetime as dt
import math
from collections import deque
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import polars as pl

from pipeline.calib_report import geh, ic95

SERIES_ATTENDUES = 27  # ADR-010 p.16 (amende ADR-009 p.5) : séries mesurées
AVAL_MAX = 3  # S2-2 (S2_validation_v2) : « 3 arêtes au plus en aval d'une entrée »
GEH_SEUIL = 5.0
GRAINES_MIN = 10  # CLAUDE.md règle 3 : résultats du mémoire sur ≥ 10 graines


@dataclass(frozen=True)
class SeuilsGO:
    """Seuils du GO / NO-GO : PROGRAMME.md l. 47 (ADR-007 d.6, repris par ADR-009)."""

    somme_pct: float = 10.0
    geh: float = 0.55


SEUILS_GO = SeuilsGO()


@dataclass(frozen=True)
class CriteresClaude:
    """Critères d'acceptation de CLAUDE.md, rapportés à côté (jamais modifiés ici)."""

    somme_pct: float = 5.0
    geh: float = 0.70


CRITERES_CLAUDE = CriteresClaude()


# ----------------------------------------------------------------------------- séries


def series_secteur(se: pl.DataFrame, aretes_score: list[int]) -> pl.DataFrame:
    """(iu_ac, edge_id) des séries du secteur : stations notées avec au moins une arête `usable`
    dans le secteur noté, réduites à leurs arêtes DANS le secteur (BB-R3)."""
    sc = {int(e) for e in aretes_score}
    out = se.filter(pl.col("edge_id").is_in(sorted(sc))).select(
        pl.col("iu_ac").cast(pl.Int64), pl.col("edge_id").cast(pl.Int64)
    )
    return out.unique().sort("iu_ac", "edge_id")


def sim_series(sim: pl.DataFrame, ser: pl.DataFrame) -> pl.DataFrame:
    """M par (série, heure, graine) = moyenne simple des arêtes de la série ; refus si une série
    n'a aucune arête dans la sortie du run."""
    ms = (
        ser.join(
            sim.select(
                pl.col("edge_id").cast(pl.Int64), pl.col("hour").cast(pl.Int64), "seed", "flow_veh"
            ),
            on="edge_id",
        )
        .group_by("iu_ac", "hour", "seed")
        .agg(m=pl.col("flow_veh").cast(pl.Float64).mean(), n_aretes=pl.len())
        .sort("iu_ac", "hour", "seed")
    )
    manque = set(ser["iu_ac"].to_list()) - set(ms["iu_ac"].to_list())
    if manque:
        raise ValueError(f"série(s) sans valeur simulée dans le run : {sorted(manque)}")
    return ms


def obs_jours(counts_path: Path, stations: list[int], days: list[dt.date], hours) -> pl.DataFrame:
    """C par (série, heure locale, jour) : lignes `usable`, jours et heures demandés seulement."""
    return (
        pl.scan_parquet(counts_path)
        .filter(
            pl.col("usable")
            & pl.col("iu_ac").is_in(list(stations))
            & pl.col("t_start_local").dt.date().is_in(list(days))
            & pl.col("t_start_local").dt.hour().is_in(list(hours))
            & pl.col("q").is_not_null()
        )
        .with_columns(
            iu_ac=pl.col("iu_ac").cast(pl.Int64),
            hour=pl.col("t_start_local").dt.hour().cast(pl.Int64),
            jour=pl.col("t_start_local").dt.date(),
        )
        .group_by("iu_ac", "hour", "jour")
        .agg(c=pl.col("q").cast(pl.Float64).mean())
        .sort("iu_ac", "hour", "jour")
        .collect()
    )


def series_mesurees(ser: pl.DataFrame, od: pl.DataFrame) -> tuple[pl.DataFrame, list[int]]:
    """ADR-010 p.16 (V-B2) : garde les séries ayant au moins une observation dans `od` (jours de
    calage, heures de pointe, `usable`) ; renvoie (séries gardées, séries sans donnée)."""
    vues = set(od["iu_ac"].to_list())
    sans = sorted({int(i) for i in ser["iu_ac"].to_list()} - vues)
    return ser.filter(~pl.col("iu_ac").is_in(sans)), sans


def obs_moyenne(od: pl.DataFrame) -> pl.DataFrame:
    """Moyenne des jours de calage observés par (série, heure) ; n_jours."""
    return od.group_by("iu_ac", "hour").agg(c=pl.col("c").mean(), n_jours=pl.len())


# ----------------------------------------------------------------------------- métriques


def _ic(vals) -> dict:
    m, h = ic95(np.asarray(vals, dtype=float))
    return {"valeur": m, "ic95": h, "par_graine": [float(v) for v in vals]}


def geh_par_jour(ms: pl.DataFrame, od: pl.DataFrame) -> dict:
    """VERDICT (ADR-009 p.2) : part des (série, heure, jour) en GEH < 5, par graine ; moyenne et
    IC 95 % sur les graines."""
    t = od.join(ms.select("iu_ac", "hour", "seed", "m"), on=["iu_ac", "hour"], how="inner")
    t = t.with_columns(ok=pl.Series(geh(t["m"], t["c"]) < GEH_SEUIL))
    g = t.group_by("seed").agg(p=pl.col("ok").mean(), n=pl.len()).sort("seed")
    out = _ic(g["p"].to_list())
    out["n_unites"] = int(g["n"][0]) if g.height else 0
    out["n_series"] = int(t["iu_ac"].n_unique())
    out["graines"] = [int(s) for s in g["seed"].to_list()]
    return out


def geh_moyenne_jours(ms: pl.DataFrame, od: pl.DataFrame) -> dict:
    """INFORMATION (ADR-009 p.2) : GEH sur la moyenne des jours de calage, par graine."""
    om = obs_moyenne(od)
    t = om.join(ms.select("iu_ac", "hour", "seed", "m"), on=["iu_ac", "hour"], how="inner")
    t = t.with_columns(ok=pl.Series(geh(t["m"], t["c"]) < GEH_SEUIL))
    g = t.group_by("seed").agg(p=pl.col("ok").mean(), n=pl.len()).sort("seed")
    out = _ic(g["p"].to_list())
    out["n_unites"] = int(g["n"][0]) if g.height else 0
    return out


def geh_par_serie(ms: pl.DataFrame, od: pl.DataFrame) -> list[dict]:
    """Diagnostic : par série, part des (heure, jour) en GEH < 5 (moyenne des graines), débits."""
    t = od.join(ms.select("iu_ac", "hour", "seed", "m"), on=["iu_ac", "hour"], how="inner")
    t = t.with_columns(ok=pl.Series(geh(t["m"], t["c"]) < GEH_SEUIL))
    g = (
        t.group_by("iu_ac", "seed")
        .agg(p=pl.col("ok").mean(), n=pl.len(), m=pl.col("m").mean(), c=pl.col("c").mean())
        .group_by("iu_ac")
        .agg(
            p_geh5=pl.col("p").mean(),
            n_heures_jours=pl.col("n").first(),
            m_moy=pl.col("m").mean(),
            c_moy=pl.col("c").mean(),
        )
        .sort("iu_ac")
    )
    return g.to_dicts()


def sommes_par_heure(ms: pl.DataFrame, od: pl.DataFrame, hours) -> dict:
    """VERDICT (ADR-009 p.3, ADR-010 p.14) : écart de la somme par heure de pointe, sur la moyenne
    des jours de calage ; + pointe agrégée et variante « jours communs » (information)."""
    om = obs_moyenne(od)
    rows = []
    agr_m: dict[int, float] = {}
    agr_c = 0.0
    for h in hours:
        oh = om.filter(pl.col("hour") == h)
        mh = ms.filter(pl.col("hour") == h)
        series = sorted(set(oh["iu_ac"].to_list()) & set(mh["iu_ac"].to_list()))
        if not series:
            rows.append({"hour": int(h), "n_series": 0, "evaluable": False})
            continue
        oh = oh.filter(pl.col("iu_ac").is_in(series))
        sc = float(oh["c"].sum())
        sm = (
            mh.filter(pl.col("iu_ac").is_in(series))
            .group_by("seed")
            .agg(m=pl.col("m").sum())
            .sort("seed")
        )
        ec = [100.0 * (x - sc) / sc for x in sm["m"].to_list()]
        for s, x in zip(sm["seed"].to_list(), sm["m"].to_list(), strict=True):
            agr_m[int(s)] = agr_m.get(int(s), 0.0) + float(x)
        agr_c += sc
        # R11 : mêmes jours pour toutes les séries de l'heure
        dh = od.filter((pl.col("hour") == h) & pl.col("iu_ac").is_in(series))
        par_jour = dh.group_by("jour").agg(c=pl.col("c").sum(), n=pl.len())
        communs = par_jour.filter(pl.col("n") == len(series))
        sm_moy = float(np.mean(sm["m"].to_numpy()))
        if communs.height:
            scc = float(communs["c"].mean())
            ecc = 100.0 * (sm_moy - scc) / scc if scc else float("nan")
        else:
            scc = ecc = float("nan")
        e = _ic(ec)
        rows.append(
            {
                "hour": int(h),
                "evaluable": True,
                "n_series": len(series),
                "series_absentes": sorted(set(ms["iu_ac"].to_list()) - set(series)),
                "c_somme": sc,
                "m_somme": sm_moy,
                "m_somme_ic95": ic95(sm["m"].to_numpy())[1],
                "ecart_pct": e["valeur"],
                "ecart_pct_ic95": e["ic95"],
                "ecart_pct_par_graine": e["par_graine"],
                "geh_somme": float(geh(sm_moy, sc)),
                "n_jours_min": int(oh["n_jours"].min()),
                "n_jours_max": int(oh["n_jours"].max()),
                "jours_communs": communs.height,
                "c_somme_jours_communs": scc,
                "ecart_pct_jours_communs": ecc,
            }
        )
    agr = None
    if agr_c > 0:
        e = _ic([100.0 * (x - agr_c) / agr_c for _, x in sorted(agr_m.items())])
        agr = {"c_somme": agr_c, "ecart_pct": e["valeur"], "ecart_pct_ic95": e["ic95"]}
    return {"heures": rows, "pointe_agregee_information": agr}


# ----------------------------------------------------------------------------- lignes à part


def distances_aval(net: pl.DataFrame, aretes: list[int], entrees: list[int]) -> dict[int, int]:
    """Nombre d'arêtes en aval de la plus proche entrée (entrée = 0), dans le sous-réseau
    `aretes` ; successeur de e = arête f avec u(f) = v(e)."""
    sub = net.filter(pl.col("edge_id").is_in(list(aretes))).select("edge_id", "u", "v")
    v = dict(zip(sub["edge_id"].to_list(), sub["v"].to_list(), strict=True))
    par_u: dict[int, list[int]] = {}
    for e, u in zip(sub["edge_id"].to_list(), sub["u"].to_list(), strict=True):
        par_u.setdefault(u, []).append(e)
    d = {int(e): 0 for e in entrees if e in v}
    q = deque(sorted(d))
    while q:
        e = q.popleft()
        for f in par_u.get(v[e], []):
            if f not in d:
                d[f] = d[e] + 1
                q.append(f)
    return d


def series_pres_entrees(ser: pl.DataFrame, dist: dict[int, int], k: int = AVAL_MAX) -> list[int]:
    return sorted(
        {int(i) for i, e in ser.select("iu_ac", "edge_id").iter_rows() if dist.get(e, k + 1) <= k}
    )


def jumelles_de(ids: set[int], paires: pl.DataFrame, parmi: set[int]) -> set[int]:
    """Stations de `parmi` dans une composante de paires K3 (a, b) contenant une station de `ids`."""
    parent: dict[int, int] = {}

    def racine(x: int) -> int:
        while parent.get(x, x) != x:
            x = parent[x]
        return x

    for a, b in paires.select("a", "b").iter_rows():
        parent.setdefault(a, a)
        parent.setdefault(b, b)
        ra, rb = racine(a), racine(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    liees = {racine(i) for i in parent if i in ids}
    return {i for i in parent if racine(i) in liees and i not in ids} & parmi


def _sous_ensemble(ms, od, hours, ids: list[int]) -> dict:
    if not ids:
        return {"n_series": 0}
    msi = ms.filter(pl.col("iu_ac").is_in(ids))
    odi = od.filter(pl.col("iu_ac").is_in(ids))
    s = sommes_par_heure(msi, odi, hours)
    return {
        "n_series": len(ids),
        "geh_par_jour": geh_par_jour(msi, odi),
        "ecarts_somme_pct": {r["hour"]: r.get("ecart_pct") for r in s["heures"]},
    }


def ligne_a_part(ms, od, hours, ids: list[int], titre: str) -> dict:
    tous = sorted(set(ms["iu_ac"].to_list()))
    ids = sorted(set(ids) & set(tous))
    reste = sorted(set(tous) - set(ids))
    return {
        "titre": titre,
        "series": ids,
        "sous_ensemble": _sous_ensemble(ms, od, hours, ids),
        "reste": _sous_ensemble(ms, od, hours, reste),
    }


# ----------------------------------------------------------------------------- verdict


def verdict(
    g: dict, s: dict, seuils: SeuilsGO, n_graines: int, sensibilite: bool | list[str]
) -> dict:
    """`sensibilite` : vrai (ancien appel, `--border-k`) ou liste de motifs (S2E-B1) ; non vide =
    SENSIBILITÉ, jamais de GO / NO-GO."""
    hs = s["heures"]
    evaluable = bool(hs) and all(r["evaluable"] for r in hs)
    if not evaluable:
        return {"evaluable": False, "go": None, "libelle": "non évaluable (heure de pointe vide)"}
    som_go = all(abs(r["ecart_pct"]) < seuils.somme_pct for r in hs)
    som_cl = all(abs(r["ecart_pct"]) < CRITERES_CLAUDE.somme_pct for r in hs)
    geh_go = g["valeur"] >= seuils.geh
    geh_cl = g["valeur"] >= CRITERES_CLAUDE.geh
    # robustesse : l'IC 95 % ne franchit pas le seuil (IC indisponible = non robuste)
    som_rob = all(
        abs(r["ecart_pct"]) + r["ecart_pct_ic95"] < seuils.somme_pct
        or abs(r["ecart_pct"]) - r["ecart_pct_ic95"] >= seuils.somme_pct
        for r in hs
    )
    geh_rob = g["valeur"] - g["ic95"] >= seuils.geh or g["valeur"] + g["ic95"] < seuils.geh
    go = som_go and geh_go
    if sensibilite:
        mot = sensibilite if isinstance(sensibilite, list) else ["--border-k"]
        lib = f"SENSIBILITÉ ({' ; '.join(mot)}) : pas de verdict GO / NO-GO"
    else:
        lib = ("GO" if go else "NO-GO") + (
            "" if n_graines >= GRAINES_MIN else f" PROVISOIRE ({n_graines} graines < {GRAINES_MIN})"
        )
    return {
        "evaluable": True,
        "go": None if sensibilite else go,
        "sensibilite_motifs": list(sensibilite) if isinstance(sensibilite, list) else [],
        "libelle": lib,
        "somme_go": som_go,
        "geh_go": geh_go,
        "somme_claude_md": som_cl,
        "geh_claude_md": geh_cl,
        "somme_robuste_ic95": som_rob,
        "geh_robuste_ic95": geh_rob,
        "heures_somme_hors_seuil_go": [
            r["hour"] for r in hs if abs(r["ecart_pct"]) >= seuils.somme_pct
        ],
    }


def bloc_go(
    sim: pl.DataFrame,
    ser: pl.DataFrame,
    od: pl.DataFrame,
    hours,
    *,
    seuils: SeuilsGO = SEUILS_GO,
    pres_entrees: list[int] | None = None,
    jumelles_hors_score: list[int] | None = None,
    sensibilite: bool | list[str] = False,
) -> dict:
    """Toutes les métriques du GO à partir de tables déjà filtrées (jours de calage, séries)."""
    ms = sim_series(sim, ser)
    ms = ms.filter(pl.col("hour").is_in(list(hours)))
    n_graines = int(ms["seed"].n_unique())
    g = geh_par_jour(ms, od)
    s = sommes_par_heure(ms, od, hours)
    return {
        "definitions": "pipeline/go_secteur.py (docstring) ; DEC-log 28 déc. (étape d2)",
        "seuils_go": asdict(seuils),
        "seuils_go_programme": asdict(SEUILS_GO),
        "criteres_claude_md": asdict(CRITERES_CLAUDE),
        "heures_pointe": [int(h) for h in hours],
        "n_graines": n_graines,
        "n_series": int(ser["iu_ac"].n_unique()),
        "geh_par_jour": g,
        "geh_moyenne_jours_information": geh_moyenne_jours(ms, od),
        "geh_par_serie": geh_par_serie(ms, od),
        "sommes": s,
        "verdict": verdict(g, s, seuils, n_graines, sensibilite),
        "lignes_a_part": [
            ligne_a_part(
                ms,
                od,
                hours,
                pres_entrees or [],
                f"séries à ≤ {AVAL_MAX} arêtes d'une entrée observée",
            ),
            ligne_a_part(ms, od, hours, jumelles_hors_score or [], "jumelles K3 d'une hors score"),
        ],
    }


# ----------------------------------------------------------------------------- rendu


def _vide(x) -> bool:
    return x is None or math.isnan(x)


def _p(x) -> str:
    return "n/d" if _vide(x) else f"{100 * x:.1f} %".replace(".", ",")


def _e(x) -> str:
    return "n/d" if _vide(x) else f"{x:+.1f} %".replace(".", ",")


def _ic_txt(x) -> str:
    return "n/d" if _vide(x) else f"± {x:.1f}".replace(".", ",")


def render(b: dict, ctx: dict) -> str:
    """Section Markdown du verdict ; `ctx` : provenance (fichiers, empreintes, run)."""
    v, g, s = b["verdict"], b["geh_par_jour"], b["sommes"]
    sg, sp = b["seuils_go"], b["seuils_go_programme"]
    opt = "" if sg == sp else f" (seuils passés en option ; PROGRAMME : {sp})"
    out = [
        "## Verdict GO / NO-GO du secteur (ADR-009, PROGRAMME 2.8)\n",
        (
            f"**{v['libelle']}**{opt}. Jours de calage seuls ; stations tenues et jumelles des "
            f"tenues jamais lues ; {b['n_series']} séries ; {b['n_graines']} graines ; IC 95 % "
            "de Student sur les graines (calculé ici). Définitions : `pipeline/go_secteur.py`.\n"
        ),
        "| Critère (définition ADR-009) | Valeur | Seuil GO | GO | Cible CLAUDE.md | Atteint |",
        "|---|---|---|---|---|---|",
    ]
    if v["evaluable"]:
        pire = max(s["heures"], key=lambda r: abs(r["ecart_pct"]))
        out.append(
            "| Somme horaire, chaque heure de pointe, moyenne des jours de calage | pire heure "
            f"{pire['hour']} h : {_e(pire['ecart_pct'])} ({_ic_txt(pire['ecart_pct_ic95'])}) | "
            f"< {sg['somme_pct']:g} % | {'oui' if v['somme_go'] else 'non'} | < 5 % | "
            f"{'oui' if v['somme_claude_md'] else 'non'} |"
        )
        out.append(
            "| GEH < 5, (série, heure de pointe, jour de calage) | "
            f"{_p(g['valeur'])} ({_ic_txt(None if _vide(g['ic95']) else 100 * g['ic95'])} "
            f"pts ; {g['n_unites']} unités) | ≥ {100 * sg['geh']:g} % | "
            f"{'oui' if v['geh_go'] else 'non'} | ≥ 70 % | {'oui' if v['geh_claude_md'] else 'non'} |"
        )
        out.append(
            f"\nRobustesse (information) : somme {'stable' if v['somme_robuste_ic95'] else 'IC 95 % à cheval sur le seuil'} ; "
            f"GEH {'stable' if v['geh_robuste_ic95'] else 'IC 95 % à cheval sur le seuil'}.\n"
        )
    out.append("### Somme horaire par heure de pointe (verdict)\n")
    out.append(
        "| Heure | Séries | Σ C (moy. jours) | Σ M (moy. graines) | Écart | IC 95 % | GEH somme "
        "| Jours (min-max) | Jours communs | Écart jours communs (info) |"
    )
    out.append("|---|---|---|---|---|---|---|---|---|---|")
    for r in s["heures"]:
        if not r["evaluable"]:
            out.append(f"| {r['hour']} h | 0 | n/d | n/d | n/d | n/d | n/d | n/d | n/d | n/d |")
            continue
        out.append(
            f"| {r['hour']} h | {r['n_series']} | {r['c_somme']:.0f} | {r['m_somme']:.0f} | "
            f"{_e(r['ecart_pct'])} | {_ic_txt(r['ecart_pct_ic95'])} | "
            f"{r['geh_somme']:.1f} | {r['n_jours_min']}-{r['n_jours_max']} | "
            f"{r['jours_communs']} | {_e(r['ecart_pct_jours_communs'])} |".replace(".", ",")
        )
    a = s["pointe_agregee_information"]
    if a:
        out.append(
            f"\nPointe agrégée (information, pas un critère : ADR-009 p.3) : {_e(a['ecart_pct'])} "
            f"({_ic_txt(a['ecart_pct_ic95'])}).\n"
        )
    gi = b["geh_moyenne_jours_information"]
    out.append(
        f"GEH < 5 sur la moyenne des jours de calage (information, lecture britannique, sans "
        f"verdict) : {_p(gi['valeur'])} ({gi['n_unites']} série-heures).\n"
    )
    out.append("### Lignes à part (sans verdict)\n")
    out.append("| Ligne | Séries | GEH < 5 (sous-ensemble) | GEH < 5 (reste) |")
    out.append("|---|---|---|---|")
    for la in b["lignes_a_part"]:
        se, re_ = la["sous_ensemble"], la["reste"]
        out.append(
            f"| {la['titre']} | {', '.join(map(str, la['series'])) or 'aucune'} | "
            f"{_p(se.get('geh_par_jour', {}).get('valeur'))} | "
            f"{_p(re_.get('geh_par_jour', {}).get('valeur'))} |"
        )
    out.append("\n### Séries notées (ADR-009 p.5, ADR-010 p.16)\n")
    out.append(f"Fichiers : {ctx.get('fichiers_txt', 'n/d')}\n")
    sd = ctx.get("sans_donnee") or []
    out.append(
        "Séries appariées sans observation aux heures de pointe des jours de calage, hors score : "
        f"{', '.join(map(str, sd)) or 'aucune'}.\n"
    )
    out.append("| Série (iu_ac) | Arêtes notées | GEH < 5 | Σ jours-heures | M moy. | C moy. |")
    out.append("|---|---|---|---|---|---|")
    par = {r["iu_ac"]: r for r in b["geh_par_serie"]}
    for i, aretes in ctx.get("series_aretes", []):
        r = par.get(i, {})
        out.append(
            f"| {i} | {', '.join(map(str, aretes))} | {_p(r.get('p_geh5'))} | "
            f"{r.get('n_heures_jours', 0)} | {r.get('m_moy', float('nan')):.0f} | "
            f"{r.get('c_moy', float('nan')):.0f} |"
        )
    return "\n".join(out) + "\n"
