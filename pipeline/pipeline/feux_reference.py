"""PROGRAMME 2.1 (ADR-007 d.4, option A) : feux du secteur, « référence synthétique A ».

Usage (depuis pipeline/) :
    uv run python -m pipeline.feux_reference --audit <signals_audit.csv> \
        --apriori <run ref C>/edges_hourly.parquet [--force] [--verif]

Recette : `docs/reports/FEUX_reference_tuteur_v1.md` (§ 3, référence A), réduite au minimum du
GO provisoire (choix au DEC-log, 28 déc.). Produit, sans rien écraser (refus si une sortie existe,
sauf --force) :
- `data/processed/feux_secteur_refA_v3.parquet` : plans pour `--signal-plans` du moteur, une
  ligne par (nœud, phase, arête servie) ; étiquette `reference_synthetique_A` ;
- `data/processed/feux_secteur_refA_v3_stats.json` : provenance, empreintes, effectifs ;
- `docs/reports/S2_feux_plans_v3.csv` (versionné) : une ligne par (nœud, phase), y et sources.

Définitions :
- plans visés = nœuds à feux (`intersections_v12c`) du sous-réseau simulé
  (`secteur_magenta_simule_v1`, 580 arêtes) ; phases = celles du moteur (`split_two_phases`, lues
  dans l'audit `--signals-audit` du moteur, plans `reconstructed`) ;
- cycle commun = `signals.cycle_max_s` de `data/params.toml` (90 s : paris.fr, PC Circulation,
  « 90 s le jour sur les axes chargés » ; Cerema 2014, annexe 3) ; un seul plan de jour ;
- y d'une arête = q / (voies x `supply.saturation_flow_vphgpl`), q = débit de conception =
  maximum, sur les heures de pointe (`calib_report.POINTE`), de la moyenne horaire sur les jours
  de CALAGE seuls. Source de q, dans l'ordre : (1) `observe` : station de calage (hors jumelles
  des tenues, ADR-010 p.15) ou de bordure, une série par groupe K3, sur un arc du représentant
  (ADR-002) ; (2) `a_priori_simule` : débit simulé du run a priori (référence C, demande vérifiée
  V-R2), moyenne des graines ; (3) `classe` : `signals.design_flow_ratio` (params.toml, non sourcé,
  étiqueté) pour les arêtes hors du sous-réseau. y de phase = max de ses arêtes ;
- verts : Webster à cycle imposé (verts effectifs proportionnels aux y), vert minimal et
  plancher de capacité g/C >= y des approches observées ; une phase sous plancher est fixée au
  plancher et le reste repartagé. Si les planchers ne tiennent pas dans le cycle, le carrefour est
  signalé (`planchers_infaisables`) et garde le partage proportionnel, sans correction silencieuse ;
- onde verte sur l'axe majeur (Bd de Magenta, ADR-003) dans un seul sens : le sens dont les
  stations admises ont le plus fort débit de conception moyen ; début de vert effectif de la phase
  de l'axe au feu k = ancre + temps de parcours à vide (longueur / vitesse limite de l'arête,
  30 km/h dans le secteur = vitesse d'onde de la Ville, S1) ; convention du moteur
  (`twin_core::signals::wave_offset`). Hors axe : décalage nul.
- plancher piéton réglementaire (v3, ADR-010 p.19, `pipeline.plancher_pieton`) : vert affiché de
  la phase k >= vert piéton minimal + L_k / dégagement - intervert. Priorité au règlement : si
  vert minimal + piéton + capacité ne tiennent pas, le plancher de capacité est relâché
  (`capacite_relachee`) ; si le piéton seul ne tient pas, partage au vert minimal et carrefour
  signalé `pieton_infaisable` (plan NON conforme, publié tel quel, jamais corrigé en silence).
Non fait (DEC-log) : plages horaires (12-14 h, nuit), autres axes, variante B,
T2 (Grands Boulevards 2013, reporté).
Aucune station tenue, hors score ou jumelle d'une tenue, aucun jour hors calage : refus sinon ;
`--verif` le prouve (reconstruction sur les seules lignes admises = identique ; témoin sensible).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl

from pipeline import plancher_pieton as pp
from pipeline import splits_guard

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
NETWORK = PROC / "network_paris_v12c_v3.parquet"
INTERSECTIONS = PROC / "intersections_v12c.parquet"
SECTEUR = PROC / "secteur_magenta_simule_v1.parquet"
SCORE = PROC / "secteur_magenta_score_v1.parquet"
SENSORS = PROC / "sensor_edges_v4.parquet"  # v4 : 1308 sort (V-B1)
COUNTS = PROC / "counts.parquet"
PAIRES_K3 = PROC / "doublons_k3_paires_v4.parquet"
PARAMS = PROC / "params.json"
# v3 : plancher piéton réglementaire appliqué (ADR-010 p.19, S4_plancher_v1) ; v2 : capteurs v4.
OUT_PLANS = PROC / "feux_secteur_refA_v3.parquet"
OUT_STATS = PROC / "feux_secteur_refA_v3_stats.json"
OUT_CSV = ROOT / "docs" / "reports" / "S2_feux_plans_v3.csv"

LABEL = "reference_synthetique_A"
AXE = "Boulevard de Magenta"
AXE_CLASSES = ("primary", "secondary")
# Fenêtre de la fiche ADR-003 v3 (comptage des carrefours « dans le secteur »).
X0, Y0, W = 652500.0, 6862750.0, 1500.0
# Heures de pointe des critères (calib_report.POINTE), recopiées pour ne pas importer le module.
POINTE = [8, 9, 17, 18, 19]
BDTOPO = ROOT / "data" / "raw" / "bdtopo" / "troncon_de_route_75_2026-11-21.geojson"
# Plancher piéton (ADR-010 p.19) : `pipeline.plancher_pieton` (IISR 6e partie art. 110 C, lu ;
# constantes dans docs/params_proposal.toml ; le fichier de paramètres verrouillé est intouché).


def _sha256(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ------------------------------------------------------------------ stations et débits


def stations_admises(paires: Path = PAIRES_K3) -> tuple[list, dict[int, str]]:
    """(jours de calage triés, {station: "calage" | "bordure"}) ; refus sans split."""
    sc = splits_guard.calage_scope()
    score = splits_guard.score_scope()
    if sc is None or score is None:
        raise SystemExit("fichier de splits absent : référence non constructible, refus")
    jum = splits_guard.jumelles_tenues(paires)
    lots = {i: "calage" for i in score["calage"] - jum} | {i: "bordure" for i in score["bordure"]}
    interdites = set(lots) & (score["tenues"] | score["hors_score"] | jum)
    if interdites:
        raise ValueError(f"{len(interdites)} station(s) tenue(s) ou jumelle(s) admise(s) : refus")
    return sorted(sc[0]), lots


def arcs_observes(se: pl.DataFrame, admises: set[int]) -> pl.DataFrame:
    """(edge_id, iu_ac) : arcs portant une série admise (représentant K3, arcs `usable`).

    `usable` implique les arcs observés du représentant (ADR-002 ; garde-fou de test_matching :
    on filtre sur `usable`, jamais sur la colonne d'observation)."""
    return (
        se.filter(
            (pl.col("kind") == "permanent")
            & pl.col("usable")
            & (pl.col("k3_role").is_null() | (pl.col("k3_role") == "representant"))
            & pl.col("edge_id").is_not_null()
            & pl.col("iu_ac").is_in(sorted(admises))
        )
        .select(pl.col("edge_id").cast(pl.Int64), pl.col("iu_ac").cast(pl.Int64))
        .unique()
        .sort("edge_id", "iu_ac")
    )


def debit_conception(counts: pl.LazyFrame, stations: list[int], days: list) -> pl.DataFrame:
    """(iu_ac, q_vph, n_jours_min) : max sur POINTE de la moyenne horaire sur `days`."""
    return (
        counts.filter(
            pl.col("usable")
            & pl.col("q").is_not_null()
            & pl.col("iu_ac").cast(pl.Int64).is_in(sorted(stations))
            & pl.col("t_start_local").dt.date().is_in(sorted(days))
        )
        .with_columns(iu_ac=pl.col("iu_ac").cast(pl.Int64), hour=pl.col("t_start_local").dt.hour())
        .filter(pl.col("hour").is_in(POINTE))
        .group_by("iu_ac", "hour")
        .agg(q=pl.col("q").cast(pl.Float64).mean(), n=pl.len())
        .group_by("iu_ac")
        .agg(q_vph=pl.col("q").max(), n_jours_min=pl.col("n").min())
        .sort("iu_ac")
        .collect()
    )


def debit_apriori(edges_hourly: pl.DataFrame) -> dict[int, float]:
    """edge_id -> max sur POINTE de la moyenne des graines du débit simulé (véh/h)."""
    d = (
        edges_hourly.filter(pl.col("hour").is_in(POINTE))
        .group_by("edge_id", "hour")
        .agg(q=pl.col("flow_veh").cast(pl.Float64).mean())
        .group_by("edge_id")
        .agg(q=pl.col("q").max())
    )
    return dict(zip(d["edge_id"].cast(pl.Int64).to_list(), d["q"].to_list()))


# ------------------------------------------------------------------ verts


def _classe(hw: str, ratios: dict[str, float]) -> float:
    base = hw.removesuffix("_link")
    return float(ratios.get(base, ratios["default"]))


def verts(cycle: float, y: list[float], floor_share: list[float], sig: dict) -> tuple[list, bool]:
    """Verts affichés (s) à cycle imposé, verts effectifs proportionnels à y (Webster).

    Plancher de la phase k : vert effectif >= max(vert minimal effectif, floor_share[k] x cycle).
    Une phase sous son plancher y est fixée et le reste repartagé (au plus n tours). Renvoie
    (verts, infaisable) : si la somme des planchers dépasse le vert disponible, partage
    proportionnel avec vert minimal seul, infaisable = True (signalé, pas corrigé).
    """
    a = _a(sig)
    gmin_eff = sig["min_green_s"] + a
    floors = [max(gmin_eff, f * cycle) for f in floor_share]
    g = _partage(cycle, y, floors, sig)
    infaisable = g is None
    if g is None:
        g = _partage(cycle, y, [gmin_eff] * len(y), sig)
        if g is None:
            raise ValueError(f"cycle {cycle} s trop court pour {len(y)} phases au vert minimal")
    return [gk - a for gk in g], infaisable


def verts_avec_pieton(
    cycle: float,
    y: list[float],
    floor_share: list[float],
    ped: list[float | None],
    sig: dict,
) -> tuple[list[float], str]:
    """Comme `verts`, avec le plancher piéton (vert affiché, None = inconnu) de chaque phase.

    Statut : `conforme` (tous planchers tenus) ; `capacite_relachee` (règlement tenu, plancher de
    capacité g/C >= y abandonné car incompatible) ; `pieton_infaisable` (le plancher piéton seul ne
    tient pas dans le cycle : partage au vert minimal, plan NON conforme, signalé)."""
    a = _a(sig)
    gmin_eff = sig["min_green_s"] + a
    p_eff = [gmin_eff if p is None else max(gmin_eff, p + a) for p in ped]
    for statut, floors in (
        ("conforme", [max(p_eff[k], floor_share[k] * cycle) for k in range(len(y))]),
        ("capacite_relachee", p_eff),
    ):
        g = _partage(cycle, y, floors, sig)
        if g is not None:
            return [gk - a for gk in g], statut
    g = _partage(cycle, y, [gmin_eff] * len(y), sig)
    if g is None:
        raise ValueError(f"cycle {cycle} s trop court pour {len(y)} phases au vert minimal")
    return [gk - a for gk in g], "pieton_infaisable"


def _a(sig: dict) -> float:
    """Vert effectif = vert affiché + a (a = intervert - temps perdu par phase)."""
    return sig["yellow_s"] + sig["all_red_s"] - sig["lost_time_per_phase_s"]


def _partage(cycle: float, y: list[float], floors: list[float], sig: dict) -> list[float] | None:
    """Verts effectifs proportionnels à y, planchers effectifs `floors` ; None si infaisable."""
    n = len(y)
    inter = sig["yellow_s"] + sig["all_red_s"]
    g_eff_tot = cycle - n * inter + n * _a(sig)

    def partage(floors: list[float]) -> list[float] | None:
        fixed = [y[k] <= 0.0 for k in range(n)]
        g = [floors[k] if fixed[k] else 0.0 for k in range(n)]
        for _ in range(n + 1):
            reste = g_eff_tot - sum(g[k] for k in range(n) if fixed[k])
            ys = sum(y[k] for k in range(n) if not fixed[k])
            if reste < -1e-9:
                return None
            if ys <= 0.0:
                if abs(reste) > 1e-9:
                    # toutes les phases fixées : le surplus va aux phases au plancher minimal
                    g = [gk + reste / n for gk in g]
                return g
            for k in range(n):
                if not fixed[k]:
                    g[k] = reste * y[k] / ys
            bas = [k for k in range(n) if not fixed[k] and g[k] < floors[k] - 1e-9]
            if not bas:
                return g
            for k in bas:
                fixed[k] = True
                g[k] = floors[k]
        return None

    return partage(floors)


def eff_start(greens: list[float], k: int, sig: dict) -> float:
    """Début du vert effectif de la phase k dans le cycle (convention `Plan::from_greens`)."""
    inter = sig["yellow_s"] + sig["all_red_s"]
    return sum(g + inter for g in greens[:k]) + sig["lost_time_per_phase_s"]


def wave_offset(t_green: float, eff_start_s: float, cycle: float) -> float:
    """Même convention que `twin_core::signals::wave_offset` (rem_euclid)."""
    o = math.fmod(t_green - eff_start_s, cycle)
    o = o + cycle if o < 0 else o
    return 0.0 if o >= cycle else o


# ------------------------------------------------------------------ onde verte


def marches_axe(axe: pl.DataFrame, xy: dict[int, tuple[float, float]]) -> list[list[int]]:
    """Chemins maximaux de l'axe (listes d'edge_id) : successeur de l'axe sans demi-tour, le plus
    droit en cas de fourche (puis plus petit edge_id), arrêt avant un nœud déjà visité."""
    rows = {e: (u, v) for e, u, v in axe.select("edge_id", "u", "v").iter_rows()}

    def cap(e: int) -> float:
        u, v = rows[e]
        return math.atan2(xy[v][1] - xy[u][1], xy[v][0] - xy[u][0])

    out = []
    for e0 in sorted(rows):
        chemin, vus = [e0], {rows[e0][0], rows[e0][1]}
        e = e0
        while True:
            u, v = rows[e]
            succ = [f for f in rows if rows[f][0] == v and rows[f][1] != u]
            succ = [f for f in succ if rows[f][1] not in vus]
            if not succ:
                break

            def ecart(f: int, e: int = e) -> tuple[float, int]:
                d = abs(cap(f) - cap(e)) % (2 * math.pi)
                return (min(d, 2 * math.pi - d), f)

            e = min(succ, key=ecart)
            chemin.append(e)
            vus.add(rows[e][1])
        out.append(chemin)
    return out


def onde_axe(
    net: pl.DataFrame,
    sect_ids: set[int],
    xy: dict[int, tuple[float, float]],
    feux: set[int],
    q_station: dict[int, float],
    arcs: pl.DataFrame,
) -> dict:
    """Sens servi et temps d'arrivée à vide (depuis l'ancre) de chaque feu de l'axe."""
    axe = net.filter(
        (pl.col("name") == AXE)
        & pl.col("highway").is_in(AXE_CLASSES)
        & pl.col("edge_id").is_in(sorted(sect_ids))
    ).select("edge_id", "u", "v", "length_m", "maxspeed_kmh")
    if axe.height == 0:
        raise ValueError(f"axe {AXE} absent du secteur")
    marches = marches_axe(axe, xy)
    pts = np.array([xy[n] for n in set(axe["u"].to_list()) | set(axe["v"].to_list())])
    c = pts - pts.mean(axis=0)
    d = np.linalg.svd(c, full_matrices=False)[2][0]  # direction principale de l'axe
    uv = {e: (u, v) for e, u, v in axe.select("edge_id", "u", "v").iter_rows()}

    def signe(m: list[int]) -> int:
        a, b = np.array(xy[uv[m[0]][0]]), np.array(xy[uv[m[-1]][1]])
        return 1 if float(np.dot(b - a, d)) >= 0 else -1

    def n_feux(m: list[int]) -> int:
        return sum(1 for e in m if uv[e][1] in feux)

    st_arc: dict[int, list[int]] = {}
    for e, s in arcs.iter_rows():
        st_arc.setdefault(e, []).append(s)
    sens = {}
    for sg in (1, -1):
        cand = [m for m in marches if signe(m) == sg]
        if not cand:
            continue
        best = max(cand, key=lambda m: (n_feux(m), len(m), -m[0]))
        stations = sorted({s for e in best for s in st_arc.get(e, []) if s in q_station})
        q = [q_station[s] for s in stations]
        sens[sg] = {
            "aretes": best,
            "stations": stations,
            "q_moyen_vph": float(np.mean(q)) if q else None,
            "feux": n_feux(best),
        }
    if not sens:
        raise ValueError(f"axe {AXE} : aucun chemin")
    servi = max(sens, key=lambda sg: (sens[sg]["q_moyen_vph"] or -1.0, sens[sg]["feux"]))
    m = sens[servi]["aretes"]
    tt = {
        e: ln / (vk / 3.6)
        for e, ln, vk in axe.select("edge_id", "length_m", "maxspeed_kmh").iter_rows()
    }
    t, arrivees = 0.0, []
    for e in m:
        t += tt[e]
        if uv[e][1] in feux:
            arrivees.append((uv[e][1], e, t))
    t0 = arrivees[0][2]
    return {
        "sens": sens,
        "servi": servi,
        "feux": [(n, e, round(ta - t0, 6)) for n, e, ta in arrivees],
    }


# ------------------------------------------------------------------ construction


def construire(
    audit: pl.DataFrame,
    apriori: dict[int, float],
    counts: pl.LazyFrame,
    proc: Path = PROC,
    paires: Path | None = None,
    largeur: dict[int, float] | None = None,
) -> tuple[pl.DataFrame, pl.DataFrame, dict]:
    """(plans pour le moteur, détail par phase, stats) ; aucune écriture.

    `largeur` : {arête: largeur de chaussée (m)} (`plancher_pieton.largeurs_aretes`) ; calculée
    depuis le réseau et la BD TOPO si absente."""
    if largeur is None:
        largeur = pp.largeurs_aretes(proc / NETWORK.name, BDTOPO)
    regle = pp.charger_regle(pp.PROPOSAL)
    sig = json.loads((proc / PARAMS.name).read_text(encoding="utf-8"))["signals"]
    sat = json.loads((proc / PARAMS.name).read_text(encoding="utf-8"))["supply"][
        "saturation_flow_vphgpl"
    ]
    cycle = float(sig["cycle_max_s"])
    days, lots = stations_admises(proc / PAIRES_K3.name if paires is None else paires)
    net = pl.read_parquet(proc / NETWORK.name)
    inter = pl.read_parquet(proc / INTERSECTIONS.name)
    sect = pl.read_parquet(proc / SECTEUR.name)
    score = set(pl.read_parquet(proc / SCORE.name)["edge_id"].cast(pl.Int64).to_list())
    sect_ids = set(sect["edge_id"].cast(pl.Int64).to_list())
    s_net = net.filter(pl.col("edge_id").is_in(sorted(sect_ids)))
    noeuds_sect = set(s_net["u"].to_list()) | set(s_net["v"].to_list())
    feux_tous = set(inter["node_id"].cast(pl.Int64).to_list())
    feux = noeuds_sect & feux_tous

    se = pl.read_parquet(proc / SENSORS.name)
    arcs = arcs_observes(se, set(lots))
    q_st = debit_conception(counts, sorted(set(arcs["iu_ac"].to_list())), days)
    q_station = dict(zip(q_st["iu_ac"].to_list(), q_st["q_vph"].to_list()))
    utilisees = sorted(q_station)
    if set(utilisees) - set(lots):
        raise ValueError("station non admise dans les débits : refus")

    lanes = dict(zip(net["edge_id"].cast(pl.Int64).to_list(), net["lanes"].to_list()))
    hw = dict(zip(net["edge_id"].cast(pl.Int64).to_list(), net["highway"].to_list()))
    q_arc: dict[int, tuple[float, int]] = {}
    multi = 0
    for e, s in arcs.iter_rows():
        if s not in q_station:
            continue
        if e in q_arc:
            multi += 1
        if e not in q_arc or q_station[s] > q_arc[e][0]:
            q_arc[e] = (q_station[s], s)

    def y_arete(e: int) -> tuple[float, str, float | None, int | None]:
        voies = max(int(lanes[e] or 1), 1)
        if e in q_arc:
            q, s = q_arc[e]
            return q / (voies * sat), "observe", q, s
        if e in sect_ids and e in apriori:
            q = apriori[e]
            return q / (voies * sat), "a_priori_simule", q, None
        return _classe(hw[e], sig["design_flow_ratio"]), "classe", None, None

    # Nœud à feux sans arête entrante dans Paris : aucun plan dans le moteur (rien à servir).
    entrants = set(net["v"].to_list())
    feux_sans_entree = sorted(feux - entrants)
    feux = feux & entrants
    a = audit.filter(pl.col("node_id").is_in(sorted(feux)))
    if set(a["node_id"].unique().to_list()) != feux:
        raise ValueError("audit des phases incomplet pour les feux du secteur")
    if a["phase"].is_null().any():
        raise ValueError("branche sans phase dans l'audit : refus")

    xy_nodes = pl.read_parquet(proc / "network_nodes.parquet")
    xy = {n: (x, y) for n, x, y in xy_nodes.select("node_id", "x", "y").iter_rows()}
    onde = onde_axe(net, sect_ids, xy, feux, q_station, arcs)
    t_onde = {n: (e, t) for n, e, t in onde["feux"]}

    plans, detail = [], []
    flags_inf = []
    statuts: dict[str, int] = {}
    for node in sorted(feux):
        an = a.filter(pl.col("node_id") == node)
        n_ph = int(an["n_phases"][0])
        ph_edges: list[list[int]] = [[] for _ in range(n_ph)]
        for e, k in an.select("edge_id", "phase").iter_rows():
            ph_edges[int(k)].append(int(e))
        ys, floors, srcs = [], [], []
        for es in ph_edges:
            vals = [y_arete(e) for e in es]
            ys.append(max((v[0] for v in vals), default=0.0))
            floors.append(max((v[0] for v in vals if v[1] == "observe"), default=0.0))
            srcs.append(vals)
        intervert = sig["yellow_s"] + sig["all_red_s"]
        ped = pp.planchers_phases(ph_edges, largeur, regle, intervert)
        greens, statut = verts_avec_pieton(cycle, ys, floors, [p[0] for p in ped], sig)
        inf = statut != "conforme"
        if inf:
            flags_inf.append(node)
        statuts[statut] = statuts.get(statut, 0) + 1
        viol = pp.violations(greens, [p[0] for p in ped])
        if viol and statut != "pieton_infaisable":
            raise ValueError(f"noeud {node} : plancher piéton violé sans signalement {viol}")
        offset = 0.0
        k_axe = None
        if node in t_onde:
            e_axe, t = t_onde[node]
            k_axe = next(k for k, es in enumerate(ph_edges) if e_axe in es)
            offset = wave_offset(t, eff_start(greens, k_axe, sig), cycle)
        inter_s = sig["yellow_s"] + sig["all_red_s"]
        c_calc = sum(greens) + n_ph * inter_s
        if abs(c_calc - cycle) > 1e-6:
            raise ValueError(f"noeud {node} : cycle {c_calc} != {cycle}")
        nx, ny = xy[node]
        for k, es in enumerate(ph_edges):
            detail.append(
                {
                    "node_id": node,
                    "phase": k,
                    "n_aretes": len(es),
                    "aretes": " ".join(str(e) for e in es),
                    "y_phase": round(ys[k], 6),
                    "sources_y": " ".join(sorted({v[1] for v in srcs[k]})),
                    "stations": " ".join(sorted({str(v[3]) for v in srcs[k] if v[3] is not None})),
                    "plancher_g_sur_c": round(floors[k], 6),
                    "green_s": round(greens[k], 6),
                    "eff_green_s": round(greens[k] + inter_s - sig["lost_time_per_phase_s"], 6),
                    "cycle_s": cycle,
                    "offset_s": round(offset, 6),
                    "phase_onde": k == k_axe,
                    "Y_noeud": round(sum(ys), 6),
                    "planchers_infaisables": inf,
                    "statut_planchers": statut,
                    "traversee_m": ped[k][1],
                    "plancher_pieton_s": None if ped[k][0] is None else round(ped[k][0], 6),
                    "sous_plancher_pieton": any(v["phase"] == k for v in viol),
                    "aretes_traversees_sans_largeur": ped[k][2],
                    "dans_fenetre": bool(X0 <= nx < X0 + W and Y0 <= ny < Y0 + W),
                    "sert_arete_simulee": any(e in sect_ids for e in es),
                }
            )
            rows = es if es else [None]
            for e in rows:
                plans.append(
                    {
                        "node_id": node,
                        "phase": k,
                        "edge_id": e,
                        "green_s": greens[k],
                        "offset_s": offset,
                        "cycle_s": cycle,
                        "source": LABEL,
                    }
                )
    plans_df = pl.DataFrame(
        plans,
        schema={
            "node_id": pl.Int64,
            "phase": pl.Int64,
            "edge_id": pl.Int64,
            "green_s": pl.Float64,
            "offset_s": pl.Float64,
            "cycle_s": pl.Float64,
            "source": pl.Utf8,
        },
    ).sort("node_id", "phase", "edge_id", nulls_last=True)
    det = pl.DataFrame(detail).sort("node_id", "phase")

    # Réconciliation AUD-R2 : 83 / 75 / plans du sous-réseau.
    centr = inter.filter(
        (pl.col("x") >= X0) & (pl.col("x") < X0 + W) & (pl.col("y") >= Y0) & (pl.col("y") < Y0 + W)
    )
    sc_net = net.filter(pl.col("edge_id").is_in(sorted(score)))
    noeuds_score = set(sc_net["u"].to_list()) | set(sc_net["v"].to_list())
    sert = det.group_by("node_id").agg(pl.col("sert_arete_simulee").any())
    srcs_count = {}
    for v in det["sources_y"].to_list():
        for s in v.split():
            srcs_count[s] = srcs_count.get(s, 0) + 1
    stats = {
        "tache": "PROGRAMME 2.1 : feux du secteur, reference synthetique A (ADR-007 d.4)",
        "etiquette": LABEL,
        **splits_guard.provenance(),
        "jours_calage": len(days),
        "heures_conception": POINTE,
        "cycle_s": cycle,
        "cycle_source": "signals.cycle_max_s de data/params.toml (paris.fr, PC Circulation)",
        "saturation_flow_vphgpl": sat,
        "plans": len(feux),
        "reconciliation_aud_r2": {
            "plans_sous_reseau_simule_580": len(feux),
            "dont_centroide_dans_fenetre": int(
                centr.filter(pl.col("node_id").is_in(sorted(feux))).height
            ),
            "centroides_v12c_dans_fenetre": centr.height,
            "plans_noeuds_des_530_aretes_notees": len(noeuds_score & feux),
            "feux_noeuds_des_530_aretes_notees": len(noeuds_score & feux_tous),
            "plans_sans_arete_simulee_servie": int((~sert["sert_arete_simulee"]).sum()),
            "feux_sans_arete_entrante_sans_plan": feux_sans_entree,
        },
        "phases": det.height,
        "phases_par_source_y": srcs_count,
        "planchers_infaisables": flags_inf,
        "plancher_pieton": {
            "regle": "vert_k >= vert_pieton_min + L_k / degagement - (jaune + rouge integral)",
            "texte": "IISR 6e partie VC 2025-09-04, art. 110 C.1 (vert min 6 s) et C.2 (1 m/s)",
            "derivation": "faite ici (S4_plancher_v1), non ecrite dans l'IISR",
            "vert_pieton_min_s": regle.vert_pieton_min_s,
            "degagement_mps": regle.degagement_mps,
            "constantes": {"fichier": regle.source, "sha256": regle.sha256},
            "intervert_s": sig["yellow_s"] + sig["all_red_s"],
            "statuts_noeuds": statuts,
            "noeuds_pieton_infaisable": sorted(
                {r["node_id"] for r in detail if r["statut_planchers"] == "pieton_infaisable"}
            ),
            "noeuds_capacite_relachee": sorted(
                {r["node_id"] for r in detail if r["statut_planchers"] == "capacite_relachee"}
            ),
            "phases_sous_plancher": sum(1 for r in detail if r["sous_plancher_pieton"]),
            "phases_sans_largeur": sum(1 for r in detail if r["traversee_m"] is None),
            "aretes_traversees_sans_largeur": sum(
                r["aretes_traversees_sans_largeur"] for r in detail
            ),
        },
        "stations_utilisees": {
            "calage": sum(1 for s in utilisees if lots[s] == "calage"),
            "bordure": sum(1 for s in utilisees if lots[s] == "bordure"),
        },
        "stations_utilisees_ids": utilisees,
        "arcs_observes_utilises": len(q_arc),
        "arcs_a_plusieurs_series": multi,
        "n_jours_min": int(q_st["n_jours_min"].min()) if q_st.height else None,
        "stations_moins_de_10_jours_a_une_heure_de_pointe": int((q_st["n_jours_min"] < 10).sum()),
        "onde": {
            "axe": AXE,
            "sens_servi": onde["servi"],
            "sens": {
                str(k): {kk: vv for kk, vv in v.items() if kk != "aretes"}
                | {"n_aretes": len(v["aretes"])}
                for k, v in onde["sens"].items()
            },
            "feux": [{"node_id": n, "edge_id": e, "t_s": t} for n, e, t in onde["feux"]],
        },
    }
    return plans_df, det, stats


def build(
    audit_path: Path,
    apriori_path: Path,
    proc: Path = PROC,
    out_plans: Path = OUT_PLANS,
    out_stats: Path = OUT_STATS,
    out_csv: Path = OUT_CSV,
    force: bool = False,
    verif: bool = False,
    log=print,
) -> dict:
    sorties = (out_plans, out_stats, out_csv)
    if not force and any(p.exists() for p in sorties):
        raise SystemExit(f"refus : sortie existante ({[str(p) for p in sorties if p.exists()]})")
    audit = pl.read_csv(audit_path)
    prov_path = Path(apriori_path).parent / "provenance_demande.json"
    prov = json.loads(prov_path.read_text(encoding="utf-8"))
    if prov.get("signal_plans") is not None or prov.get("statut") != "termine":
        raise ValueError("run a priori : doit etre termine, en reference C (sans --signal-plans)")
    if prov.get("out_sha256") != _sha256(apriori_path):
        raise ValueError("run a priori : empreinte du Parquet differente de la provenance")
    apriori = debit_apriori(pl.read_parquet(apriori_path))
    counts = pl.scan_parquet(proc / COUNTS.name)
    largeur = pp.largeurs_aretes(proc / NETWORK.name, BDTOPO)
    plans, det, stats = construire(audit, apriori, counts, proc, largeur=largeur)
    stats["plancher_pieton"]["bdtopo_sha256"] = _sha256(BDTOPO)
    if verif:
        stats["verif"] = verifier(audit, apriori, counts, plans, proc, largeur=largeur)
    stats["entrees"] = {
        "audit_csv": {"nom": Path(audit_path).name, "sha256": _sha256(audit_path)},
        "run_a_priori": {
            "edges_hourly": _sha256(apriori_path),
            "seeds": prov.get("seeds"),
            "trips_sha256": prov.get("trips_sha256"),
            "border_flows": prov.get("border_flows"),
            "border_rule": prov.get("border_rule"),
            "sector_edges": prov.get("sector_edges"),
            "params": prov.get("params"),
        },
        **{
            n: _sha256(proc / n)
            for n in (
                NETWORK.name,
                INTERSECTIONS.name,
                SECTEUR.name,
                SCORE.name,
                SENSORS.name,
                COUNTS.name,
                PAIRES_K3.name,
                PARAMS.name,
                "network_nodes.parquet",
            )
        },
        "splits_guard.py": _sha256(Path(splits_guard.__file__)),
        "feux_reference.py": _sha256(Path(__file__)),
        "plancher_pieton.py": _sha256(Path(pp.__file__)),
    }
    for p in sorties:
        p.parent.mkdir(parents=True, exist_ok=True)
    plans.write_parquet(out_plans)
    det.write_csv(out_csv)
    stats["sha256_sorties"] = {p.name: _sha256(p) for p in (out_plans, out_csv)}
    out_stats.write_text(json.dumps(stats, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    log(
        json.dumps(
            {k: v for k, v in stats.items() if k != "stations_utilisees_ids"},
            ensure_ascii=False,
            indent=1,
        )
    )
    return stats


def verifier(
    audit: pl.DataFrame,
    apriori: dict[int, float],
    counts: pl.LazyFrame,
    plans: pl.DataFrame,
    proc: Path = PROC,
    largeur: dict[int, float] | None = None,
) -> dict:
    """Preuve qu'aucune série tenue ni aucun jour hors calage n'entre dans les plans.

    1. Reconstruction sur les seules lignes de comptage admises (stations de calage hors
       jumelles, de bordure ; jours de calage) : plans identiques.
    2. Brouillage : toutes les autres lignes (tenues, hors score, jumelles, jours de validation
       et de réserve, compris) ont leur débit multiplié par 3 : plans identiques.
    3. Témoin : débits des lignes admises x 1,5 : les plans changent (la preuve est sensible).
    """
    days, lots = stations_admises(proc / PAIRES_K3.name)
    admis = pl.col("iu_ac").cast(pl.Int64).is_in(sorted(lots)) & pl.col(
        "t_start_local"
    ).dt.date().is_in(days)

    def same(df: pl.DataFrame) -> bool:
        return df.equals(plans)

    p1 = construire(audit, apriori, counts.filter(admis), proc, largeur=largeur)[0]
    brouille = counts.with_columns(q=pl.when(admis).then(pl.col("q")).otherwise(pl.col("q") * 3))
    p2 = construire(audit, apriori, brouille, proc, largeur=largeur)[0]
    temoin = counts.with_columns(q=pl.when(admis).then(pl.col("q") * 1.5).otherwise(pl.col("q")))
    p3 = construire(audit, apriori, temoin, proc, largeur=largeur)[0]
    out = {
        "lignes_admises_seules_identique": same(p1),
        "brouillage_hors_admis_identique": same(p2),
        "temoin_sensible": not same(p3),
    }
    out["conforme"] = all(out.values())
    if not out["conforme"]:
        raise ValueError(f"verification echouee : {out}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--audit", type=Path, required=True, help="CSV --signals-audit du moteur")
    ap.add_argument("--apriori", type=Path, required=True, help="edges_hourly du run ref C")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--verif", action="store_true")
    a = ap.parse_args(argv)
    build(a.audit, a.apriori, force=a.force, verif=a.verif)
    return 0


if __name__ == "__main__":
    sys.exit(main())
