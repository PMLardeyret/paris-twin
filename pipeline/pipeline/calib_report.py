"""Rapport simulé vs observé (skill calibration-report), V1.8 : SANS calage.

Usage (depuis pipeline/) :
    uv run python -m pipeline.calib_report \
        --run ../results/sim/V1.8_jour/edges_hourly.parquet \
        --report ../docs/reports/V1.8_comparaison_v1.md

Entrées :
- sorties moteur (edge_id, hour, seed, flow_veh, occupancy, speed_kmh, ...) ;
- data/processed/counts.parquet (lignes `usable` des comptages, même règle que V1.6) ;
- data/processed/sensor_edges_v2.parquet (M2 : v1 + règle K3, v1 conservée) : jointure sur la
  colonne `usable` UNIQUEMENT ;
  valeur simulée d'une station = moyenne simple sur ses arêtes `usable` (même règle que V1.6).
Jours de référence : mardi-jeudi 2025 hors fériés et vacances zone C
(`demand_provisional.jours_retenus`). Le fichier de splits n'est lu que par `splits_guard` (jamais
créé ici) : absent, pas de séparation calage / retenus (critères « retenus » non évaluables,
artefacts étiquetés contaminés) ; présent, jours et stations de calage seulement, moins la
bordure et les plis `plis_hors_score` (jamais notés : `splits_guard.score_stations`), et une demande
construite avec un autre split (ou sans) est refusée. L'état réel est écrit dans le rapport.

Sorties : le rapport Markdown (refuse d'écraser un rapport versionné existant sans --force),
`results/calibration/metrics_<rapport>.json`, trois figures SVG `docs/figures/<rapport>_*.svg`
(nom dérivé du --report, jamais écrasé : suffixe `_2`, `_3`... si le fichier existe).
Fenêtre du run (`start_h`, `hours`, `drain_h` de provenance_demande.json) : tous les libellés
(pointe, vitesse 7-21 h, nombre d'heures, méthode en fenêtres 24 h) en sont dérivés.
SQV : non calculé (formule non vérifiée, docs/reports/SQV_source_v1.md).

Options B3/B4 (audit 2026-12-28) :
- capteurs : `--sensors` (défaut `sensor_edges_v4.parquet` : règle K3 rejouée avec le split
  courant). Avec un split, refus si les stats `<capteurs>_stats.json` n'ont pas le SHA-256 du split
  courant (rôles K3 périmés) ou si deux stations NOTÉES forment une paire K3 (`--k3-paires`) :
  une série dupliquée = une seule mesure (CLAUDE.md, capteurs) ;
- `--network` : réseau des longueurs et voies (vitesse d'Edie) ; défaut inchangé
  (`network_paris.parquet`), chemin et hash publiés ;
- `--secteur-aretes` (Parquet, colonne edge_id, format de `--sector-edges` du moteur) avec
  `--secteur-stations {toutes,au_moins_une}` (OBLIGATOIRE : stations dont toutes les arêtes usable /
  au moins une sont dans le secteur ; choix non tranché, réserve R3 de l'audit) : restreint les
  stations notées au secteur ;
- seuils de verdict `--seuil-*` ; défauts = critères de CLAUDE.md (`SEUILS_CLAUDE`). Un seuil
  différent est affiché comme tel à côté de la cible de CLAUDE.md.
Hors `--go-secteur`, sections historiques inchangées : GEH sur la moyenne des jours par
station-heure, somme sur la pointe agrégée (information seulement quand le verdict GO est produit).

`--go-secteur` (sprint GO, étape d2 ; AUD-B2, BB-R3, BB-R6, B4i-W4/W6/W7, S2-2, R11) : section
« Verdict GO / NO-GO » en tête du rapport, définitions d'ADR-009 / ADR-010 p.14 dans
`pipeline.go_secteur` (GEH par série, heure de pointe et jour ; somme par heure de pointe sur la
moyenne des jours de calage ; seuils 10 % / 55 % en options `--go-seuil-*`). Refus si : pas de
split, règle de secteur autre que `au_moins_une`, provenance non vérifiée, `lie_au_run` faux,
réseau, bordure ou arêtes simulées différents de ceux du run, paires K3 non datées, nombre de
séries différent de `--go-series-attendues` (27, ADR-010 p.16), série tenue / jumelle / hors calage.
SENSIBILITÉ sans verdict (`go_motifs_sensibilite`) hors du protocole gelé du GO v2 (V6-B1) :
demande ≠ `GO_DEMANDE_SHA256`, affectation statique absente ou BPR ≠ (0,15 ; 4), < 10 graines,
`drain_h` ≠ 1. États observés contre simulés : section d'information après le verdict, sans
effet sur lui (V6-B2, ADR-010 p.27, `etats_information`).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import polars as pl
from scipy import stats as sps

from pipeline import splits_guard
from pipeline.demand_provisional import jours_retenus
from pipeline.splits_guard import (
    check_demand_artifact,
    jumelles_tenues,
    provenance,
    restrict_days,
    score_scope,
    score_stations,
    splits_hash,
)

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
COUNTS = PROC / "counts.parquet"
# B3 (audit 2026-12-28) : v3 = v1 + règle K3 rejouée avec le split courant (v2 : split antérieur)
SENSORS = PROC / "sensor_edges_v4.parquet"  # v4 : K3 + K3_court (V-B1)
K3_PAIRES = PROC / "doublons_k3_paires_v4.parquet"  # paires K3 sur les jours de calage courants
NETWORK = PROC / "network_paris_v12c_v3.parquet"  # BB-R6 : réseau courant (v12c v3) par défaut
ENGINE_PARAMS = ROOT / "engine" / "core" / "tests" / "data" / "params_v1.json"
TRIPS = ROOT / "demand" / "provisional.parquet"
RUN = ROOT / "results" / "sim" / "V1.8_fenetres" / "edges_hourly.parquet"
OUT_DIR = ROOT / "results" / "calibration"
FIG_DIR = ROOT / "docs" / "figures"

# Seuils : CLAUDE.md (critères d'acceptation, annoncés avant calage) ; non modifiables ici.
GEH_SEUIL = 5.0
ETATS = ("fluide", "pré-saturé", "saturé", "bloqué")
ETAT_BORNES = (0.15, 0.30, 0.50)  # CLAUDE.md : < 15 / 15-30 / 30-50 / > 50 % d'occupation
VITESSE_CIBLE = 9.6  # km/h, Ville de Paris, bilan 2025 (docs/CALAGE_RESEARCH.md)
VITESSE_TOL = 0.15


@dataclass(frozen=True)
class Seuils:
    """Seuils de verdict. Défauts = critères d'acceptation de CLAUDE.md (aucun autre seuil ici)."""

    geh_calage: float = 0.70  # GEH < 5, heures-capteurs de pointe, stations de calage
    geh_tenues: float = 0.60  # GEH < 5, stations et jours tenus à l'écart (non évalué ici)
    somme_pct: float = 5.0  # somme horaire des débits, écart < 5 %
    etat: float = 2 / 3  # états de trafic bien classés
    vitesse_tol: float = VITESSE_TOL  # vitesse 9,6 km/h ± 15 %


SEUILS_CLAUDE = Seuils()
SECTEUR_REGLES = ("toutes", "au_moins_une")
TRANCHES = {
    "pointe matin (8-10 h)": range(8, 10),
    "creux (10-16 h)": range(10, 16),
    "pointe soir (17-20 h)": range(17, 20),
    "nuit (20-7 h)": [*range(20, 24), *range(7)],
    "hors tranche (7 h, 16 h)": [7, 16],
}
POINTE = [8, 9, 17, 18, 19]


def demande_faits(trips_run_sha256: str | None = None, stats: Path | None = None) -> dict:
    """Facteur d'échelle, corrélation r, effectif et part de trajets touchant une porte, lus dans
    les stats de la demande (jamais en dur : ils sont recalculés quand le split existe). Champs
    None si absents. `lie_au_run` : vrai seulement si les stats portent le hash de la demande
    (`trips_sha256`) et qu'il est égal à celui enregistré par le run."""
    p = splits_guard.DEMAND_STATS if stats is None else stats
    if not p.exists():
        return {
            "facteur": None,
            "r": None,
            "n_stations": None,
            "jours": None,
            "part_porte_8_9h": None,
            "source": None,
            "lie_au_run": False,
        }
    d = json.loads(p.read_text(encoding="utf-8"))
    h = d.get("trips_sha256")
    return {
        "facteur": d.get("scale_factor"),
        "r": d.get("scale_corr_stations"),
        "n_stations": d.get("scale_stations"),
        "jours": d.get("jours_retenus"),
        "part_porte_8_9h": d.get("part_trajets_porte_8_9h"),
        "source": p.name,
        "lie_au_run": bool(h and trips_run_sha256 and h == trips_run_sha256),
    }


NON_LIE = "stats de la demande actuelle, non liées au run"


def _fact(x, d: int) -> str:
    return "n/d (stats de la demande absentes)" if x is None else _f(x, d)


def demande_txt(mt: dict) -> str:
    """Libellé de la demande : effectifs lus dans ses stats (B4i-V3), jamais en dur."""
    d = mt["demande"]
    origine = "lus dans les stats de la demande" if d["lie_au_run"] else NON_LIE
    return (
        "`demand/provisional.parquet`, PROVISOIRE (facteur d'échelle sur "
        f"{_fact(d['n_stations'], 0)} stations et {_fact(d.get('jours'), 0)} jours, {origine})"
    )


def blocage_txt(mt: dict) -> str:
    """Part d'arêtes bloquées : mesure de docs/PERF.md V1.7 (routage figé), jamais recalculée."""
    base = "~2 % des arêtes selon docs/PERF.md V1.7"
    if mt.get("splits_sha256") is None:
        return base
    return base + " (mesure antérieure au split, non refaite avec la demande de calage)"


def mode_moteur(mt: dict) -> dict | None:
    """Mode du moteur tel qu'ENREGISTRÉ par le run (provenance v2) ; None si non vérifiable."""
    return mt["provenance_demande"].get("mode")


UTURN_TXT = {
    "interdits": "demi-tours tous interdits sauf seule sortie (borne `--uturns-interdits` ; "
    "défaut du CLI avant la décision PM J1)",
    "osm": "demi-tours permis seulement si la table OSM ne les interdit pas (`--uturns`, défaut "
    "du CLI depuis la décision PM J1)",
    "permis_tous": "demi-tours permis partout (ancien routage, `--uturns-legacy`)",
}


def demi_tours_txt(m: dict) -> str:
    """Règle des demi-tours et trajets non routables, tels qu'enregistrés par le run (H8)."""
    u = m.get("uturn_mode")
    regle = (
        "règle des demi-tours non consignée (run antérieur à H8)"
        if u is None
        else UTURN_TXT.get(u, f"règle des demi-tours « {u} » inconnue")
    )
    if u == "osm":
        sha = m.get("uturns_sha256")
        regle += f" (table SHA-256 {sha[:16]}…)" if sha else " (table : SHA non consigné)"
    iso = m.get("uturns_isolated_edges")
    if iso is not None:
        regle += f", arêtes isolées par la règle : {len(iso)}"
    nr = m.get("non_routables")
    if nr is None:
        return regle + ", trajets non routables non consignés"
    return regle + ", trajets non routables par graine : " + " / ".join(str(x) for x in nr)


def moteur_court(mt: dict) -> str:
    m = mode_moteur(mt)
    if m is None:
        return "mode du moteur NON VÉRIFIABLE"
    u = m.get("uturn_mode") or "demi-tours non consignés"
    if not m["assign"]:
        return f"routage figé, {u}"
    return (
        f"affectation itérative P1 (p_guided {m['p_guided']})"
        + (", T2 (no_block_box)" if m["no_block_box"] else "")
        + f", {u}"
    )


def moteur_txt(mt: dict) -> str:
    """Libellé du moteur dérivé des clés de provenance_demande.json (jamais en dur)."""
    m = mode_moteur(mt)
    if m is None:
        return "moteur : mode NON VÉRIFIABLE (provenance du run absente ou de schéma ancien)"
    if not m["assign"]:
        return (
            f"moteur {m['engine_version']} (routage figé, blocage partiel : {blocage_txt(mt)} ; "
            f"{demi_tours_txt(m)})"
        )
    t2 = ", sans blocage de carrefour (T2, no_block_box)" if m["no_block_box"] else ""
    return (
        f"moteur {m['engine_version']} (affectation itérative P1 : part guidée p_guided = "
        f"{m['p_guided']}, {m['max_iterations']} itérations au plus, fraction recalculée "
        f"{m['reassign_frac']}{t2} ; {demi_tours_txt(m)} ; le blocage « ~2 % des arêtes » de "
        "PERF.md V1.7 vaut pour le routage figé et n'est pas transposé ici)"
    )


def facteur_txt(mt: dict, court: bool = False) -> str:
    d = mt["demande"]
    s = _fact(d["facteur"], 3)
    if d["lie_au_run"]:
        return s
    return s + (" (stats non liées au run)" if court else f" [{NON_LIE}]")


def label(mt: dict) -> str:
    d = mt["demande"]
    return (
        f"demande PROVISOIRE (facteur {_fact(d['facteur'], 3)}, r={_fact(d['r'], 2)}"
        f"{'' if d['lie_au_run'] else ' ; ' + NON_LIE}), {moteur_txt(mt)}, pas de calage, "
        + ("stations notées restreintes au secteur" if mt.get("secteur") else "secteur non choisi")
        + " ; aucune conclusion"
    )


def svg_sub(mt: dict) -> str:
    """Sous-titre d'une figure : demande, mode du moteur, état réel du split."""
    return (
        f"PROVISOIRE : demande non calée (facteur {facteur_txt(mt, court=True)}), "
        f"{moteur_court(mt)}, {etat_split(mt)}, aucune conclusion"
    )


def cause2_titre(mt: dict) -> str:
    m = mode_moteur(mt)
    if m is None:
        return "Mode du moteur non vérifiable"
    return "Routage figé et blocage partiel" if not m["assign"] else "Affectation itérative"


def cause2_effet(mt: dict) -> str:
    m = mode_moteur(mt)
    if m is not None and not m["assign"]:
        return (
            "Effet attendu sous routage figé : débits nuls ou faibles en aval des files bloquées, "
        )
    return "Effet à diagnostiquer (mode non figé ou non vérifiable) : débits en aval des files, "


def cause2_porte(mt: dict) -> str:
    """Part des trajets touchant une porte : lue dans les stats de la demande, sinon n/d."""
    x = mt["demande"]["part_porte_8_9h"]
    if x is None:
        return " ; part des trajets de 8-9 h touchant une porte : n/d (absente des stats)"
    return f" ; {_pct(x)} des trajets de 8-9 h touchent une porte"


def liste_trajets_txt(mt: dict) -> str:
    """Ce que le run dit de la demande entre graines, d'après redraw/demand_kind enregistrés."""
    m = mode_moteur(mt)
    if m is None:
        return "identité de la demande entre graines NON VÉRIFIABLE"
    k = m["demand_kind"]
    if k == "trips_redraw" or m["redraw"]:
        return (
            f"trajets retirés à chaque graine (redraw, graine de demande {m['demand_seed']}) : "
            "l'IC couvre aussi l'aléa de la demande"
        )
    if k == "trips":
        return "même liste de trajets pour toutes les graines (redraw = faux)"
    return f"demande de type `{k}` (pas une liste de trajets du Parquet)"


# ----------------------------------------------------------------------------- métriques pures


def geh(m, c):
    """GEH = sqrt(2 (M - C)^2 / (M + C)) ; 0 si M = C = 0."""
    m = np.asarray(m, dtype=float)
    c = np.asarray(c, dtype=float)
    s = m + c
    with np.errstate(invalid="ignore", divide="ignore"):
        g = np.sqrt(2.0 * (m - c) ** 2 / s)
    return np.where(s > 0, g, 0.0)


def tag_ok(m, c):
    """Bandes TAG M3.1 (sur le débit observé C, véh/h) : C < 700 -> |M-C| <= 100 ;
    700 <= C <= 2 700 -> |M-C| <= 15 % de C ; C > 2 700 -> |M-C| <= 400."""
    m = np.asarray(m, dtype=float)
    c = np.asarray(c, dtype=float)
    d = np.abs(m - c)
    tol = np.where(c < 700, 100.0, np.where(c <= 2700, 0.15 * c, 400.0))
    return d <= tol


def tag_bande(c):
    c = np.asarray(c, dtype=float)
    return np.where(c < 700, "< 700", np.where(c <= 2700, "700-2 700", "> 2 700"))


def etat(occ):
    """Occupation (fraction 0-1) -> 0 fluide, 1 pré-saturé, 2 saturé, 3 bloqué.
    Bornes : [0, 0,15) [0,15, 0,30) [0,30, 0,50] (0,50, +inf)."""
    o = np.asarray(occ, dtype=float)
    return np.where(o < 0.15, 0, np.where(o < 0.30, 1, np.where(o <= 0.50, 2, 3)))


def confusion(obs, sim, k: int = 4):
    """Matrice k x k : lignes = observé, colonnes = simulé ; exactitude = trace / total."""
    mat = np.zeros((k, k), dtype=np.int64)
    np.add.at(mat, (np.asarray(obs, dtype=int), np.asarray(sim, dtype=int)), 1)
    tot = mat.sum()
    return mat, (float(np.trace(mat) / tot) if tot else float("nan"))


def kappa(mat) -> float:
    """Kappa de Cohen d'une matrice de confusion (accord au-delà du hasard)."""
    m = np.asarray(mat, dtype=float)
    n = m.sum()
    if n == 0:
        return float("nan")
    po = np.trace(m) / n
    pe = float(m.sum(axis=1) @ m.sum(axis=0)) / n**2
    return float((po - pe) / (1 - pe)) if pe < 1 else float("nan")


def non_fluide_ok(mat) -> tuple[int, int]:
    """(bien classées, total) des station-heures observées non fluides (classes 1-3)."""
    m = np.asarray(mat)
    return int(m[1, 1] + m[2, 2] + m[3, 3]), int(m[1:].sum())


def naive_majoritaire(mat) -> float:
    """Exactitude d'un prédicteur constant = classe observée la plus fréquente."""
    m = np.asarray(mat)
    return float(m.sum(axis=1).max() / m.sum()) if m.sum() else float("nan")


def speed_harmonic(sim: pl.DataFrame, net: pl.DataFrame, hours) -> pl.DataFrame:
    """Vitesse moteur `speed_kmh` agrégée par graine en moyenne harmonique pondérée par les
    véh-km (Σ véh-km / Σ véh-km / v) ; arêtes-heures sans vitesse (nulle, NaN) écartées."""
    return (
        sim.filter(
            pl.col("hour").is_in(list(hours))
            & pl.col("speed_kmh").is_not_null()
            & ~pl.col("speed_kmh").is_nan()
            & (pl.col("speed_kmh") > 0)
        )
        .join(net.select("edge_id", "length_m"), on="edge_id")
        .with_columns(vkm=pl.col("flow_veh").cast(pl.Float64) * pl.col("length_m") / 1000.0)
        .group_by("seed")
        .agg(v_kmh=pl.col("vkm").sum() / (pl.col("vkm") / pl.col("speed_kmh")).sum())
        .sort("seed")
    )


def window_log_stats(text: str) -> pl.DataFrame:
    """Journal concaténé des fenêtres ([hNN] ...) -> une ligne par (heure, graine) : véhicules
    en cours et coincés en fin de fenêtre, temps mur « demande+routage »."""
    rows = []
    for seg in re.split(r"(?=\[h\d\d\])", text):
        mh = re.match(r"\[h(\d\d)\]", seg)
        if not mh:
            continue
        for g in re.finditer(
            r"graine (\d+) .*?en_cours=(\d+) .*?coinces=(\d+) .*?demande\+routage ([\d.]+) s", seg
        ):
            rows.append(
                {
                    "hour": int(mh.group(1)),
                    "seed": int(g.group(1)),
                    "en_cours": int(g.group(2)),
                    "coinces": int(g.group(3)),
                    "routage_s": float(g.group(4)),
                }
            )
    schema = {"hour": pl.Int64, "seed": pl.Int64, "en_cours": pl.Int64, "coinces": pl.Int64}
    return pl.DataFrame(rows, schema={**schema, "routage_s": pl.Float64})


def tranche_of(h: int) -> str:
    for name, hs in TRANCHES.items():
        if h in hs:
            return name
    raise ValueError(h)


def ic95_vide(x):
    """ic95 qui renvoie (nan, nan) sur une série vide (aucune heure 7-21 h dans la fenêtre)."""
    return (float("nan"), float("nan")) if len(x) == 0 else ic95(x)


def ic95(x):
    """Moyenne et demi-largeur de l'IC 95 % (t de Student) sur des réplications."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    if n < 2:
        return float(x.mean()), float("nan")
    return float(x.mean()), float(sps.t.ppf(0.975, n - 1) * x.std(ddof=1) / math.sqrt(n))


def edie_speed(sim: pl.DataFrame, net: pl.DataFrame, eff_len_m: float, hours) -> pl.DataFrame:
    """Vitesse d'Edie par graine = véh-km sortis / véh-h présents, sommés sur `hours`.
    véh-h d'une arête-heure = occupation x L x voies x 3 600 / longueur effective / 3 600
    (heures pleines : pas de vidange dans ce run)."""
    d = (
        sim.filter(pl.col("hour").is_in(list(hours)))
        .join(net.select("edge_id", "length_m", "lanes"), on="edge_id")
        .with_columns(
            vkm=pl.col("flow_veh").cast(pl.Float64) * pl.col("length_m") / 1000.0,
            vh=pl.col("occupancy") * pl.col("length_m") * pl.col("lanes") / eff_len_m,
        )
        .group_by("seed")
        .agg(vkm=pl.col("vkm").sum(), vh=pl.col("vh").sum())
        .with_columns(v_kmh=pl.col("vkm") / pl.col("vh"))
        .sort("seed")
    )
    return d


# ----------------------------------------------------------------------------- données


def station_edges(sensors: pl.DataFrame) -> pl.DataFrame:
    """(iu_ac, edge_id) des lignes `usable` (seul filtre), stations de comptage permanentes
    (iu_ac non nul : les multimodales n'ont pas d'iu_ac et pas de série dans counts.parquet)."""
    se = (
        sensors.filter(pl.col("usable") & pl.col("iu_ac").is_not_null())
        .select(pl.col("iu_ac").cast(pl.Int64), pl.col("edge_id"))
        .unique()
    )
    # garde-fou splits : si le fichier existe, stations de calage NOTÉES seulement (bordure et
    # plis hors score exclus : R-045, R-048)
    return se.filter(pl.col("iu_ac").is_in(score_stations(se["iu_ac"].unique().to_list())))


def exclusions_score(sensors: pl.DataFrame) -> dict[str, int] | None:
    """Stations permanentes `usable` retirées du score (bordure, plis hors score) ; None sans
    fichier de splits."""
    sc = score_scope()
    if sc is None:
        return None
    ids = set(
        sensors.filter(pl.col("usable") & pl.col("iu_ac").is_not_null())["iu_ac"]
        .cast(pl.Int64)
        .to_list()
    )
    return {"bordure": len(ids & sc["bordure"]), "hors_score": len(ids & sc["hors_score"])}


def sans_jumelles(se: pl.DataFrame, paires: Path) -> tuple[pl.DataFrame, int]:
    """ADR-010 point 15 : retire les jumelles K3 des tenues notées ; (stations, nombre retiré)."""
    j = jumelles_tenues(paires)
    out = se.filter(~pl.col("iu_ac").is_in(sorted(j)))
    return out, se["iu_ac"].n_unique() - out["iu_ac"].n_unique()


def sensors_stats_path(sensors: Path) -> Path:
    p = Path(sensors)
    return p.with_name(p.stem + "_stats.json")


def check_k3(se: pl.DataFrame, sensors: Path, paires: Path) -> dict:
    """B3 : une série dupliquée = une seule mesure (CLAUDE.md, capteurs).

    Sans fichier de splits : rien de vérifiable (artefacts déjà étiquetés contaminés). Avec split :
    refus si les stats des capteurs (`<capteurs>_stats.json`, écrites par
    `pipeline.sensor_edges_v2`) sont absentes ou portent un autre SHA-256 de split (rôles K3
    périmés, cause de B3), ou si deux stations notées de `se` forment une paire K3."""
    if splits_guard.splits_hash() is None:
        return {"verifie": False, "motif": "pas de fichier de splits"}
    st = sensors_stats_path(sensors)
    relance = "relancer `pipeline.doublons` puis `pipeline.sensor_edges_v2` (nouvelles versions)"
    if not st.exists():
        raise ValueError(
            f"capteurs sans stats K3 ({st.name}) : rôles K3 non datés, refus ; {relance}"
        )
    rec = json.loads(st.read_text(encoding="utf-8"))
    try:
        splits_guard.check_artifact(rec)
    except ValueError as e:
        raise ValueError(f"rôles K3 périmés ({st.name}) : {e} ; {relance}") from e
    paires = Path(paires)
    if not paires.exists():
        raise ValueError(f"paires K3 absentes ({paires}) : doublons non vérifiables, refus")
    pr = pl.read_parquet(paires, columns=["a", "b"])
    ids = se["iu_ac"].unique().to_list()
    dup = pr.filter(pl.col("a").is_in(ids) & pl.col("b").is_in(ids)).sort("a", "b")
    if dup.height:
        ex = ", ".join(f"{a}/{b}" for a, b in dup.head(6).iter_rows())
        raise ValueError(
            f"{dup.height} paire(s) de séries identiques notées deux fois ({ex}) : {relance}"
        )
    # BB-R6 : les paires doivent être datées (stats K3 citées par les capteurs, même split, même
    # fichier de paires) ; sinon `paires_datees` = faux (exigé en mode --go-secteur)
    datees, k3_stats = False, rec.get("k3_stats")
    if k3_stats:
        kp = st.with_name(k3_stats)
        if not kp.exists():
            raise ValueError(f"stats K3 citées absentes ({kp.name}) : paires non datées, refus")
        krec = json.loads(kp.read_text(encoding="utf-8"))
        try:
            splits_guard.check_artifact(krec)
        except ValueError as e:
            raise ValueError(f"paires K3 périmées ({kp.name}) : {e} ; {relance}") from e
        if krec.get("fichier_paires") != paires.name:
            raise ValueError(
                f"paires K3 {paires.name} non citées par {kp.name} "
                f"({krec.get('fichier_paires')}) : paires non datées, refus"
            )
        datees = True
    return {
        "verifie": True,
        "paires_datees": datees,
        "stats_k3": k3_stats,
        "stats_capteurs": st.name,
        "splits_sha256_k3": rec.get("splits_sha256"),
        "fichier_paires": paires.name,
        "paires_k3": pr.height,
        "paires_notees_deux_fois": 0,
    }


def lire_secteur(path: Path) -> list[int]:
    """Arêtes du secteur (Parquet, colonne edge_id : format de `--sector-edges` du moteur)."""
    col = pl.read_parquet(path, columns=["edge_id"])["edge_id"]
    if col.null_count() or col.len() == 0:
        raise ValueError(f"arêtes du secteur vides ou nulles ({path})")
    return sorted(int(x) for x in col.unique().to_list())


def filtre_secteur(se: pl.DataFrame, aretes: list[int], regle: str) -> tuple[pl.DataFrame, dict]:
    """Stations notées du secteur : `toutes` = toutes leurs arêtes usable dans le secteur,
    `au_moins_une` = au moins une. La valeur simulée reste la moyenne de toutes les arêtes usable
    de la station présentes dans le run (règle V1.6 inchangée)."""
    if regle not in SECTEUR_REGLES:
        raise ValueError(f"règle de secteur inconnue : {regle} (choix : {SECTEUR_REGLES})")
    agg = (
        se.with_columns(dedans=pl.col("edge_id").is_in(aretes))
        .group_by("iu_ac")
        .agg(toutes=pl.col("dedans").all(), au_moins_une=pl.col("dedans").any())
    )
    keep = sorted(agg.filter(pl.col(regle))["iu_ac"].to_list())
    if not keep:
        raise ValueError("aucune station notée dans le secteur")
    out = se.filter(pl.col("iu_ac").is_in(keep))
    return out, {
        "regle": regle,
        "aretes_secteur": len(aretes),
        "stations_toutes_aretes": int(agg["toutes"].sum()),
        "stations_au_moins_une_arete": int(agg["au_moins_une"].sum()),
        "stations_retenues": len(keep),
        "aretes_retenues_hors_secteur": int(
            out.filter(~pl.col("edge_id").is_in(aretes))["edge_id"].n_unique()
        ),
    }


def station_sim(sim: pl.DataFrame, se: pl.DataFrame) -> pl.DataFrame:
    """Valeur simulée par (station, heure, graine) = moyenne simple sur les arêtes usable."""
    return (
        se.join(sim.select("edge_id", "hour", "seed", "flow_veh", "occupancy"), on="edge_id")
        .group_by("iu_ac", "hour", "seed")
        .agg(
            m=pl.col("flow_veh").cast(pl.Float64).mean(),
            occ_sim=pl.col("occupancy").mean(),
            n_edges=pl.len(),
        )
    )


def observed(counts_path: Path, stations: list[int], days: list[dt.date]) -> pl.DataFrame:
    """Moyenne par (station, heure locale) sur les jours de référence, lignes `usable`."""
    return (
        pl.scan_parquet(counts_path)
        .filter(
            pl.col("usable")
            & pl.col("iu_ac").is_in(stations)
            & pl.col("t_start_local").dt.date().is_in(days)
        )
        .with_columns(hour=pl.col("t_start_local").dt.hour().cast(pl.Int32))
        .group_by(pl.col("iu_ac").cast(pl.Int64), "hour")
        .agg(
            c=pl.col("q").cast(pl.Float64).mean(),
            c_sd=pl.col("q").cast(pl.Float64).std(),
            occ_obs=pl.col("k").cast(pl.Float64).mean() / 100.0,
            n_days=pl.col("q").count(),
        )
        .filter(pl.col("c").is_not_null())
        .collect()
    )


def join_sim_obs(ssim: pl.DataFrame, obs: pl.DataFrame) -> pl.DataFrame:
    """Une ligne par (station, heure, graine) présente des deux côtés."""
    return ssim.join(obs, on=["iu_ac", "hour"], how="inner").with_columns(
        geh=pl.struct("m", "c").map_batches(
            lambda s: pl.Series(geh(s.struct.field("m"), s.struct.field("c")))
        ),
        tag=pl.struct("m", "c").map_batches(
            lambda s: pl.Series(tag_ok(s.struct.field("m"), s.struct.field("c")))
        ),
        tranche=pl.col("hour").map_elements(tranche_of, return_dtype=pl.String),
    )


# ----------------------------------------------------------------------------- agrégats


def per_seed_and_mean(j: pl.DataFrame):
    """Table des station-heures moyennée sur les graines (+ graines séparées pour l'IC)."""
    mean = j.group_by("iu_ac", "hour").agg(
        m=pl.col("m").mean(),
        m_min=pl.col("m").min(),
        m_max=pl.col("m").max(),
        occ_sim=pl.col("occ_sim").mean(),
        c=pl.col("c").first(),
        c_sd=pl.col("c_sd").first(),
        occ_obs=pl.col("occ_obs").first(),
        n_days=pl.col("n_days").first(),
        tranche=pl.col("tranche").first(),
    )
    mean = mean.with_columns(
        geh=pl.Series(geh(mean["m"], mean["c"])),
        tag=pl.Series(tag_ok(mean["m"], mean["c"])),
    )
    return mean


def pointe_label(pointe) -> str:
    return "pointe (8-10 h + 17-20 h)" if list(pointe) == POINTE else f"pointe ({_plages(pointe)})"


def geh_table(j: pl.DataFrame, mean: pl.DataFrame, pointe=None, n_hours: int = 24) -> list[dict]:
    """`pointe` : heures de pointe PRÉSENTES dans la fenêtre (POINTE par défaut) ; `n_hours` :
    nombre réel d'heures du run (libellé de la dernière ligne)."""
    pointe = POINTE if pointe is None else list(pointe)
    rows = []
    tout = f"{n_hours} h"
    groups = [*TRANCHES.keys(), pointe_label(pointe), tout]
    for g in groups:
        if g == tout:
            fj, fm = pl.lit(True), pl.lit(True)
        elif g.startswith("pointe ("):
            fj = fm = pl.col("hour").is_in(pointe)
        else:
            fj = fm = pl.col("tranche") == g
        sj, sm = j.filter(fj), mean.filter(fm)
        if sm.height == 0:  # tranche absente du run (run partiel)
            nan = float("nan")
            keys = ("p_geh5_moy_graines", "p_geh5_par_graine", "p_geh5_ic95", "geh_median")
            keys += ("p_tag_moy_graines", "p_tag_par_graine", "p_tag_ic95", "m_sur_c")
            rows.append(
                {"tranche": g, "n_station_heures": 0, "n_stations": 0, **dict.fromkeys(keys, nan)}
            )
            continue
        by_seed = sj.group_by("seed").agg(
            p_geh=(pl.col("geh") < GEH_SEUIL).mean(), p_tag=pl.col("tag").mean()
        )
        pg, pg_ic = ic95(by_seed["p_geh"].to_numpy())
        pt, pt_ic = ic95(by_seed["p_tag"].to_numpy())
        rows.append(
            {
                "tranche": g,
                "n_station_heures": sm.height,
                "n_stations": sm["iu_ac"].n_unique(),
                "p_geh5_moy_graines": float((sm["geh"] < GEH_SEUIL).mean()),
                "p_geh5_par_graine": pg,
                "p_geh5_ic95": pg_ic,
                "geh_median": float(sm["geh"].median()),
                "p_tag_moy_graines": float(sm["tag"].mean()),
                "p_tag_par_graine": pt,
                "p_tag_ic95": pt_ic,
                "m_sur_c": float(sm["m"].sum() / sm["c"].sum()),
            }
        )
    return rows


def tag_by_band(mean: pl.DataFrame) -> list[dict]:
    t = mean.with_columns(bande=pl.Series(tag_bande(mean["c"])))
    out = []
    for b in ("< 700", "700-2 700", "> 2 700"):
        s = t.filter(pl.col("bande") == b)
        out.append(
            {"bande": b, "n": s.height, "p_ok": float(s["tag"].mean()) if s.height else None}
        )
    return out


def hourly_sums(j: pl.DataFrame) -> pl.DataFrame:
    """Somme horaire sur les stations instrumentées (mêmes station-heures des deux côtés)."""
    s = (
        j.group_by("hour", "seed")
        .agg(m=pl.col("m").sum(), c=pl.col("c").sum(), n=pl.len())
        .group_by("hour")
        .agg(
            m=pl.col("m").mean(),
            m_min=pl.col("m").min(),
            m_max=pl.col("m").max(),
            c=pl.col("c").first(),
            n=pl.col("n").first(),
        )
        .sort("hour")
    )
    return s.with_columns(
        ecart_pct=100.0 * (pl.col("m") - pl.col("c")) / pl.col("c"),
        geh_somme=pl.Series(geh(s["m"], s["c"])),
    )


def states(mean: pl.DataFrame, hours=None):
    s = mean.filter(pl.col("occ_obs").is_not_null())
    if hours is not None:
        s = s.filter(pl.col("hour").is_in(list(hours)))
    mat, acc = confusion(etat(s["occ_obs"]), etat(s["occ_sim"]))
    return mat, acc, s.height


def fhwa_info(mean: pl.DataFrame) -> dict:
    """INFORMATIF (état du split : voir l'en-tête du rapport) : part des station-heures simulées
    dans ±1 σ et ±1,96 σ, σ = écart-type jour à jour observé sur les jours passés (tous sans split,
    jours de calage avec split)."""
    s = mean.filter(pl.col("c_sd").is_not_null() & (pl.col("c_sd") > 0))
    z = np.abs(s["m"] - s["c"]) / s["c_sd"]
    if s.height == 0:  # un seul jour : pas d'écart-type
        return {"n": 0, "p_1sigma": float("nan"), "p_196sigma": float("nan")}
    return {
        "n": s.height,
        "p_1sigma": float((z <= 1.0).mean()),
        "p_196sigma": float((z <= 1.96).mean()),
    }


# ----------------------------------------------------------------------------- figures (SVG)


def _svg(w, h, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" font-family="sans-serif" font-size="11">'
        f'<rect width="{w}" height="{h}" fill="white"/>{body}</svg>'
    )


def _title(w, text, sub):
    return (
        f'<text x="{w / 2}" y="16" text-anchor="middle" font-size="13" font-weight="bold">'
        f"{text}</text>"
        f'<text x="{w / 2}" y="31" text-anchor="middle" fill="#b00" font-size="10">{sub}</text>'
    )


def _axes(x0, y0, x1, y1, xt, yt, fx, fy, xl, yl):
    b = [
        f'<rect x="{x0}" y="{y1}" width="{x1 - x0}" height="{y0 - y1}" fill="none" stroke="#000"/>'
    ]
    for v in xt:
        x = fx(v)
        b.append(f'<line x1="{x}" y1="{y0}" x2="{x}" y2="{y0 + 4}" stroke="#000"/>')
        b.append(f'<text x="{x}" y="{y0 + 16}" text-anchor="middle">{v:g}</text>')
    for v in yt:
        y = fy(v)
        b.append(f'<line x1="{x0 - 4}" y1="{y}" x2="{x0}" y2="{y}" stroke="#000"/>')
        b.append(f'<text x="{x0 - 6}" y="{y + 4}" text-anchor="end">{v:g}</text>')
    b.append(f'<text x="{(x0 + x1) / 2}" y="{y0 + 32}" text-anchor="middle">{xl}</text>')
    b.append(
        f'<text x="{x0 - 45}" y="{(y0 + y1) / 2}" text-anchor="middle" '
        f'transform="rotate(-90 {x0 - 45} {(y0 + y1) / 2})">{yl}</text>'
    )
    return "".join(b)


def fig_profile(hs: pl.DataFrame, path: Path, sub: str = "PROVISOIRE") -> None:
    w, h, x0, x1, y1, y0 = 760, 440, 80, 730, 50, 380
    ymax = float(max(hs["c"].max(), hs["m_max"].max())) * 1.08
    step = 10 ** math.floor(math.log10(ymax / 5))
    yt = [i * step * 2 for i in range(int(ymax / (step * 2)) + 1)]
    fx = lambda v: x0 + (v + 0.5) * (x1 - x0) / 24
    fy = lambda v: y0 - v * (y0 - y1) / ymax
    hrs, c, m = hs["hour"].to_list(), hs["c"].to_list(), hs["m"].to_list()
    band = " ".join(f"{fx(a)},{fy(b)}" for a, b in zip(hrs, hs["m_max"], strict=True))
    band += " " + " ".join(
        f"{fx(a)},{fy(b)}" for a, b in reversed(list(zip(hrs, hs["m_min"], strict=True)))
    )
    pc = " ".join(f"{fx(a)},{fy(b)}" for a, b in zip(hrs, c, strict=True))
    pm = " ".join(f"{fx(a)},{fy(b)}" for a, b in zip(hrs, m, strict=True))
    body = _title(
        w,
        "Profil horaire : somme des débits sur les stations usable appariées",
        sub,
    )
    body += _axes(x0, y0, x1, y1, range(0, 24, 2), yt, fx, fy, "heure locale", "véh/h (somme)")
    body += f'<polygon points="{band}" fill="#f4a" fill-opacity="0.25" stroke="none"/>'
    body += f'<polyline points="{pc}" fill="none" stroke="#000" stroke-width="2"/>'
    body += f'<polyline points="{pm}" fill="none" stroke="#c03" stroke-width="2"/>'
    body += (
        f'<text x="{x0 + 10}" y="{y1 + 16}">— observé (moyenne mar.-jeu. 2025 hors vacances)</text>'
        f'<text x="{x0 + 10}" y="{y1 + 30}" fill="#c03">— simulé (moyenne des graines ; '
        f"bande = min-max)</text>"
    )
    path.write_text(_svg(w, h, body), encoding="utf-8")


def fig_scatter(
    mean: pl.DataFrame,
    path: Path,
    n_max: int = 4000,
    seed: int = 1,
    sub: str = "PROVISOIRE",
    plafond_txt: str = "plafond n/d",
) -> None:
    s = mean.filter(pl.col("occ_obs").is_not_null())
    if s.height > n_max:
        s = s.sample(n_max, seed=seed)
    w, h, x0, x1, y1, y0 = 760, 460, 80, 730, 50, 400
    xmax, ymax = 100.0, float(max(s["c"].max(), s["m"].max())) * 1.05
    step = 10 ** math.floor(math.log10(ymax / 5))
    yt = [i * step * 2 for i in range(int(ymax / (step * 2)) + 1)]
    fx = lambda v: x0 + v * (x1 - x0) / xmax
    fy = lambda v: y0 - v * (y0 - y1) / ymax
    body = _title(
        w,
        f"Débit-occupation par station-heure ({s.height} tirées, graine {seed})",
        f"{sub} ; occupation simulée plafonnée à {plafond_txt} (arête pleine)",
    )
    body += _axes(x0, y0, x1, y1, range(0, 101, 10), yt, fx, fy, "occupation (%)", "débit (véh/h)")
    for v in (15, 30, 50):
        body += (
            f'<line x1="{fx(v)}" y1="{y0}" x2="{fx(v)}" y2="{y1}" stroke="#888" '
            f'stroke-dasharray="4 3"/>'
        )
    body += f'<line x1="{fx(73.3)}" y1="{y0}" x2="{fx(73.3)}" y2="{y1}" stroke="#c03"/>'
    pts = []
    for o, q in zip(s["occ_obs"], s["c"], strict=True):
        pts.append(f'<circle cx="{fx(100 * o):.1f}" cy="{fy(q):.1f}" r="1.3" fill="#000"/>')
    for o, q in zip(s["occ_sim"], s["m"], strict=True):
        pts.append(
            f'<circle cx="{fx(min(100 * o, 100)):.1f}" cy="{fy(q):.1f}" r="1.3" fill="#c03" '
            f'fill-opacity="0.6"/>'
        )
    body += "".join(pts)
    body += (
        f'<text x="{x1 - 10}" y="{y1 + 16}" text-anchor="end">● observé (moyenne des jours)</text>'
        f'<text x="{x1 - 10}" y="{y1 + 30}" text-anchor="end" fill="#c03">● simulé '
        f"(moyenne des graines)</text>"
    )
    path.write_text(_svg(w, h, body), encoding="utf-8")


def fig_map(
    st: pl.DataFrame, path: Path, sub: str = "PROVISOIRE", pointe_txt: str = "8-9 h, 17-19 h"
) -> None:
    """Carte : GEH médian par station sur les heures de pointe PRÉSENTES dans la fenêtre."""
    w, h = 760, 600
    if st.height == 0:  # aucune heure de pointe dans la fenêtre du run
        body = _title(w, "GEH médian par station : aucune heure de pointe dans la fenêtre", sub)
        path.write_text(_svg(w, h, body), encoding="utf-8")
        return
    lon, lat = st["lon"].to_numpy(), st["lat"].to_numpy()
    kx = math.cos(math.radians(48.86))
    lo0, lo1, la0, la1 = lon.min(), lon.max(), lat.min(), lat.max()
    # étendue nulle (une seule station) : pas de division par zéro, pas de NaN dans le SVG
    sc = min(680 / max((lo1 - lo0) * kx, 1e-6), 480 / max(la1 - la0, 1e-6))
    fx = lambda v: 40 + (v - lo0) * kx * sc
    fy = lambda v: 560 - (v - la0) * sc
    cols = [(5, "#1a9850"), (10, "#fee08b"), (20, "#f46d43"), (float("inf"), "#a50026")]
    body = _title(
        w,
        f"GEH médian par station, heures de pointe {pointe_txt} ({st.height} stations usable)",
        sub,
    )
    for x, y, g in zip(lon, lat, st["geh_pointe"], strict=True):
        c = next(col for b, col in cols if g < b)
        body += f'<circle cx="{fx(x):.1f}" cy="{fy(y):.1f}" r="3" fill="{c}" stroke="#333" stroke-width="0.3"/>'
    lab = ["GEH &lt; 5", "5-10", "10-20", "≥ 20"]
    for i, ((_, c), t) in enumerate(zip(cols, lab, strict=True)):
        body += f'<circle cx="60" cy="{50 + 15 * i}" r="4" fill="{c}"/>'
        body += f'<text x="70" y="{54 + 15 * i}">{t}</text>'
    path.write_text(_svg(w, h, body), encoding="utf-8")


# ----------------------------------------------------------------------------- rapport


def _sha256(p: Path, n: int | None = 16) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()[:n]


PROV_DEMANDE = "provenance_demande.json"

# K1 (décision PM) : étiquette des runs lancés avec la fixture de test du moteur.
ETIQUETTE_FIXTURE = "paramètres de fixture"
FIXTURE_NOM = "params_v1.json"


def params_etiquette(d: dict, fixture: Path | None = None) -> str:
    """Étiquette des paramètres d'un run, d'après sa provenance (K1).

    - champ `params_fixture` (CLI postérieur à K1) : vrai → « paramètres de fixture » ;
    - champ absent (run antérieur à K1) : fixture si le nom est `params_v1.json` ou si le SHA est
      celui de la fixture actuelle ; sinon « non consignée » (jamais supposée hors fixture).
    """
    fixture = ENGINE_PARAMS if fixture is None else fixture
    p = d.get("params") or {}
    if "params_fixture" in d:
        if d["params_fixture"]:
            return ETIQUETTE_FIXTURE
        return f"hors fixture (`{p.get('name')}`)"
    sha = p.get("sha256")
    if p.get("name") == FIXTURE_NOM or (sha and fixture.exists() and sha == _sha256(fixture, None)):
        return f"{ETIQUETTE_FIXTURE} (run antérieur à K1, d'après le nom ou le SHA)"
    return "étiquette des paramètres non consignée (run antérieur à K1)"


SCHEMA_PROV = "provenance_run_v2"


def run_demand_provenance(run: Path, trips: Path | None = None) -> dict:
    """Provenance du run lue dans `provenance_demande.json` (schéma provenance_run_v2, écrit par
    le moteur) et confrontée aux fichiers actuels.

    - fichier absent, schéma absent ou v1 : statut « non_verifiable » (aucun mode affirmé) ;
    - `statut` = en_cours, `out_sha256` différent de celui du Parquet lu, ou `trips_sha256`
      différent du fichier de trajets actuel (demand_kind trips / trips_redraw) : ValueError.
    """
    trips = TRIPS if trips is None else trips
    cur = _sha256(trips, None) if trips.exists() else None
    pj = run.parent / PROV_DEMANDE
    out = {
        "statut": "non_verifiable",
        "motif": None,
        "mode": None,
        "trips_run_sha256": None,
        "trips_run_sha256_16": None,
        "trips_actuel_sha256_16": cur[:16] if cur else None,
        "params_run_sha256_16": None,
        "params_etiquette": None,
        "fenetre": None,
    }
    if not pj.exists():
        out["motif"] = f"`{PROV_DEMANDE}` absent du dossier du run"
        return out
    d = json.loads(pj.read_text(encoding="utf-8"))
    if d.get("schema") != SCHEMA_PROV:
        out["motif"] = f"schéma `{d.get('schema')}` (attendu `{SCHEMA_PROV}`)"
        return out
    if d.get("statut") != "termine":
        raise ValueError(
            f"run non terminé (statut « {d.get('statut')} » dans {PROV_DEMANDE}) : rapport refusé"
        )
    rs = _sha256(run, None)
    if d.get("out_sha256") != rs:
        raise ValueError(
            f"{PROV_DEMANDE} ne décrit pas {run.name} (out_sha256 {str(d.get('out_sha256'))[:16]} "
            f"contre {rs[:16]}) : un autre run a écrit dans ce dossier ; rapport refusé"
        )
    kind = d.get("demand_kind")
    rec = d.get("trips_sha256")
    if kind in ("trips", "trips_redraw"):
        if rec is None:
            raise ValueError(f"{PROV_DEMANDE} : demand_kind={kind} sans trips_sha256")
        if cur is None:
            raise ValueError(f"demande citée absente ({trips}) : provenance du run invérifiable")
        if rec != cur:
            raise ValueError(
                f"le run a utilisé une autre demande (sha256 {rec[:16]}) que {trips.name} actuel "
                f"({cur[:16]}) : rapport refusé"
            )
    p = d.get("params") or {}
    out.update(
        statut="verifiee",
        trips_run_sha256=rec,
        trips_run_sha256_16=rec[:16] if rec else None,
        params_run_sha256_16=(p.get("sha256") or "")[:16] or None,
        params_etiquette=params_etiquette(d),
        # V-B3 : entrées du run citées telles quelles (texte du rapport, jamais supposées)
        entrees={
            "params": p.get("name"),
            "params_fixture": d.get("params_fixture"),
            "secteur": (d.get("sector_edges") or {}).get("name"),
            "feux": (d.get("signal_plans") or {}).get("name"),
            "feux_label": d.get("signal_plans_label"),
            "feux_labels": d.get("signal_plan_labels"),
        },
        fenetre=(
            {"start_h": d["start_h"], "hours": d["hours"], "drain_h": d.get("drain_h")}
            if d.get("start_h") is not None and d.get("hours") is not None
            else None
        ),
        mode={
            k: d.get(k)
            for k in (
                "engine_version",
                "assign",
                "p_guided",
                "max_iterations",
                "reassign_frac",
                "no_block_box",
                "demand_kind",
                "redraw",
                "demand_seed",
                "seeds",
                "uturn_mode",
                "non_routables",
                "uturns_isolated_edges",
            )
        }
        # H8 v4 (réserve c) : SHA de la table des demi-tours, pour distinguer les tables (v1/v2
        # 07efedfe…, v3 b6d1c312…, v4) ; None hors mode OSM.
        | {"uturns_sha256": (d.get("uturns") or {}).get("sha256")},
    )
    return out


def _commit() -> str:
    head = (ROOT / ".git" / "HEAD").read_text(encoding="utf-8").strip()
    if head.startswith("ref: "):
        ref = ROOT / ".git" / head[5:]
        if ref.exists():
            return ref.read_text(encoding="utf-8").strip()[:7]
        packed = ROOT / ".git" / "packed-refs"
        for line in packed.read_text(encoding="utf-8").splitlines():
            if line.endswith(head[5:]):
                return line[:7]
    return head[:7]


def _pct(x):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{100 * x:.1f} %".replace(".", ",")


def _hours_txt(hours) -> str:
    """Heures en plages : [0, 1, 2, 5] -> '0-2 h, 5 h (heures de début)'."""
    out, start, prev = [], None, None
    for h in sorted(hours):
        if start is not None and h == prev + 1:
            prev = h
            continue
        if start is not None:
            out.append(f"{start}-{prev} h" if prev > start else f"{start} h")
        start = prev = h
    if start is not None:
        out.append(f"{start}-{prev} h" if prev > start else f"{start} h")
    return ", ".join(out) + " (heures de début)"


def _f(x, d=1):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/d"
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def _plages(hours) -> str:
    """Heures de début en plages, sans le suffixe : [7, 8, 10] -> '7-8 h, 10 h'."""
    return _hours_txt(hours).removesuffix(" (heures de début)") if len(hours) else "aucune"


VITESSE_HEURES = list(range(7, 21))  # critère : vitesse moyenne 7-21 h (départs 7 h à 20 h 59)


def _fenetre_brute(run: Path) -> dict | None:
    """Fenêtre déclarée dans `provenance_demande.json` du dossier du run, SANS vérification
    (sert aux runs de sensibilité) ; None si absente."""
    pj = run.parent / PROV_DEMANDE
    if not pj.exists():
        return None
    try:
        d = json.loads(pj.read_text(encoding="utf-8"))
    except ValueError:
        return None
    if d.get("schema") != SCHEMA_PROV or d.get("start_h") is None or d.get("hours") is None:
        return None
    return {"start_h": d["start_h"], "hours": d["hours"], "drain_h": d.get("drain_h")}


def fenetre_run(win: dict | None, hours_present) -> dict:
    """Fenêtre réelle du run. `win` = start_h/hours/drain_h de la provenance (None : inconnue,
    toutes les heures présentes comptent comme heures de départ, aucune vidange déclarée).

    - `depart` : heures présentes dans [start_h, start_h + hours) ;
    - `vidange` : heures présentes après la fenêtre de départs (exclues de tout ce qui est
      comparé à l'observé, de la pointe et de la vitesse) ;
    - `vitesse_heures` : heures de départ dans 7-21 h ; le critère n'est évaluable que si les 14
      heures 7-20 sont toutes présentes."""
    hp = sorted(int(h) for h in hours_present)
    if win is None:
        dep, vid = hp, []
    else:
        a, b = win["start_h"], win["start_h"] + win["hours"]
        dep = [h for h in hp if a <= h < b]
        vid = [h for h in hp if h not in dep]
    vh = [h for h in dep if h in VITESSE_HEURES]
    return {
        "source": "provenance du run (start_h, hours, drain_h)"
        if win is not None
        else "heures présentes dans la sortie (provenance sans fenêtre)",
        "start_h": None if win is None else win["start_h"],
        "hours": None if win is None else win["hours"],
        "drain_h": None if win is None else win["drain_h"],
        "depart": dep,
        "vidange": vid,
        "pointe": [h for h in POINTE if h in dep],
        "vitesse_heures": vh,
        "vitesse_evaluable": vh == VITESSE_HEURES,
        "complete_24h": dep == list(range(24)),
    }


def _bin_jeton(run: Path) -> str | None:
    """Premier mot de `cmd.txt` (sans le préfixe `[hNN]` des fenêtres), tel qu'écrit."""
    f = run.parent / "cmd.txt"
    if not f.exists():
        return None
    for ligne in f.read_text(encoding="utf-8").splitlines():
        mots = re.sub(r"^\[[^\]]*\]\s*", "", ligne.strip()).split()
        if mots:
            return mots[0]
    return None


def bin_moteur(run: Path) -> str | None:
    """Binaire du run : nom de fichier cité par `cmd.txt`. La provenance v2 ne consigne que
    `engine_version`, pas le binaire."""
    j = _bin_jeton(run)
    return None if j is None else j.replace("\\", "/").rsplit("/", 1)[-1]


def bin_sha256(run: Path) -> str | None:
    """SHA-256 (64 hex) du FICHIER ACTUEL cité par `cmd.txt` s'il existe (chemin tel qu'écrit,
    sinon relatif à ROOT) ; None sinon (hash non vérifiable : rien n'est supposé)."""
    j = _bin_jeton(run)
    if j is None:
        return None
    for c in (Path(j), ROOT / j):
        try:
            if c.is_file():
                return _sha256(c, None)
        except OSError:
            continue
    return None


def _nan(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))


def _libre(path: Path) -> Path:
    """`path` s'il n'existe pas, sinon `path` suffixé `_2`, `_3`... : jamais d'écrasement."""
    if not path.exists():
        return path
    i = 2
    while (c := path.with_name(f"{path.stem}_{i}{path.suffix}")).exists():
        i += 1
    return c


def fig_prefix(report: Path, run: Path) -> str:
    """Préfixe des figures et des métriques : stem du --report (versionné, ex. `P1H_froid_v1`),
    sinon (rapport générique `report`) nom du dossier du run."""
    stem = report.stem
    return run.parent.name if stem == "report" else stem


def assemble_windows(d: Path) -> Path:
    """Assemble les fenêtres `d/hNN/edges_hourly.parquet` : garde l'heure NN de chacune
    (fenêtre [NN-1, NN+1), 1 h de chauffe à réseau vide ; h00 sur [0, 1)). Écrit
    `d/edges_hourly.parquet`, `d/cmd.txt` et `d/cli.log` (concaténés)."""
    parts, cmds, logs = [], [], []
    for w in sorted(d.glob("h[0-9][0-9]")):
        h = int(w.name[1:])
        parts.append(pl.read_parquet(w / "edges_hourly.parquet").filter(pl.col("hour") == h))
        for name, acc in (("cmd.txt", cmds), ("cli.log", logs)):
            f = w / name
            if f.exists():
                acc.append(f"[{w.name}] " + f.read_text(encoding="utf-8").strip())
    if not parts:
        raise FileNotFoundError(f"aucune fenêtre hNN dans {d}")
    out = pl.concat(parts)
    hrs = sorted(out["hour"].unique().to_list())
    if len(hrs) != len(parts):
        raise ValueError(f"heures manquantes ou dupliquées : {hrs}")
    out.write_parquet(d / "edges_hourly.parquet")
    (d / "cmd.txt").write_text("\n".join(cmds) + "\n", encoding="utf-8")
    (d / "cli.log").write_text("\n".join(logs) + "\n", encoding="utf-8")
    return d / "edges_hourly.parquet"


def key_metrics(sim, se, obs, net, eff_len, hours) -> dict:
    """Indicateurs clés d'un run sur `hours` (sensibilité à l'état initial)."""
    s = sim.filter(pl.col("hour").is_in(list(hours)))
    j = join_sim_obs(station_sim(s, se), obs)
    mean = per_seed_and_mean(j)
    _, acc, _ = states(mean)
    v = edie_speed(s, net, eff_len, hours)
    return {
        "seeds": sorted(s["seed"].unique().to_list()),
        "n": mean.height,
        "p_geh5": float((mean["geh"] < GEH_SEUIL).mean()),
        "p_tag": float(mean["tag"].mean()),
        "m_sur_c": float(mean["m"].sum() / mean["c"].sum()),
        "exactitude": acc,
        "v_kmh": float(v["v_kmh"].mean()),
    }


@dataclass(frozen=True)
class GoOptions:
    """`--go-secteur` : seuils du GO (défauts : PROGRAMME.md l. 47, `go_secteur.SEUILS_GO`), nombre
    de séries annoncé (ADR-009 p.5), fichiers de bordure et d'arêtes simulées (défaut : ceux
    cités par la provenance du run, dans data/processed, empreinte vérifiée)."""

    seuil_somme_pct: float = 10.0
    seuil_geh: float = 0.55
    series_attendues: int = 27  # ADR-010 p.16 (amende ADR-009 p.5) ; = go_secteur.SERIES_ATTENDUES
    bordure: Path | None = None
    aretes_simulees: Path | None = None


def _cite_run(raw: dict, cle: str, chemin: Path | None) -> Path:
    rec = raw.get(cle) or {}
    if not rec.get("sha256"):
        raise ValueError(f"--go-secteur : le run ne cite pas `{cle}` (frontière figée exigée)")
    p = Path(chemin) if chemin is not None else PROC / rec["name"]
    if not p.exists():
        raise ValueError(f"--go-secteur : `{cle}` du run introuvable ({p})")
    if _sha256(p, None) != rec["sha256"]:
        raise ValueError(f"--go-secteur : {p.name} n'est pas le fichier `{cle}` du run (empreinte)")
    return p


# S2E-B1 : entrées figées du GO. Paramètres officiels = conversion de data/params.toml (verrouillé),
# calculée ici ; plans = référence synthétique A (empreinte de la provenance). Historique de l'épingle :
# v1 be83478f… (S2_feux_v1) ; v2 03cf5a6a… jamais épinglée (S4-3) ; v3 8c968984… = v2 + plancher
# piéton réglementaire (ADR-010 p.19, S4_plancher_v1), épinglée le 28 déc., EN ATTENTE du validator.
PARAMS_TOML = ROOT / "data" / "params.toml"
FEUX_GO_LABEL = "reference_synthetique_A"
FEUX_GO_SHA256 = "8c9689845b5fbd7e7098531a0569ccc3649ebb5e65e6579ecc1a5144411efc24"
GO_START_H = 6  # S2_bordure_v2 / S2_feux_v1 : 2 h de chauffe avant 8 h (R6)
GO_FIN_H = 20  # dernière heure de pointe 19 h incluse
# V6-B1 (S6_validation_v1) : protocole gelé du GO v2 (ADR-010 p.24-26, S6_protocole_go_v2).
# Demande principale = couches en composition centrale SANS Rivoli (p.26), épinglée en dur comme
# les feux : `--demande` ne lève pas l'épingle (une autre demande = SENSIBILITÉ, jamais un verdict).
GO_DEMANDE_NOM = "provisional_couches_v2.parquet"
GO_DEMANDE_SHA256 = "c52027fd7dab4ae7d79c2a8e71156e2225b395f5889cb6d02e700e484850bbec"
GO_BPR_ALPHA = 0.15  # ADR-010 p.25 (signé PM)
GO_BPR_BETA = 4.0  # ADR-010 p.25 (signé PM)
GO_GRAINES_MIN = 10  # ADR-010 p.24 (≥ 10 graines) ; = go_secteur.GRAINES_MIN (CLAUDE.md règle 3)
GO_DRAIN_H = 1.0  # S6_protocole_go_v2 § 1 : vidange 1 h


def params_officiels_sha256(src: Path | None = None) -> str:
    """SHA-256 de `params.json` tel que `params_json.toml_to_json` le produit depuis params.toml."""
    from pipeline.params_json import toml_to_json

    txt = toml_to_json(PARAMS_TOML if src is None else src)
    return hashlib.sha256(txt.encode("utf-8")).hexdigest()


def go_motifs_sensibilite(raw: dict, go) -> list[str]:
    """Motifs qui font d'un run une SENSIBILITÉ sans verdict (S2E-B1, R5, R6). Vide = run officiel."""
    m = []
    if raw.get("border_k") is not None:
        m.append("--border-k")
    p = raw.get("params") or {}
    if raw.get("params_fixture") or p.get("sha256") != params_officiels_sha256():
        m.append(f"paramètres non officiels (`{p.get('name')}` {str(p.get('sha256'))[:8]})")
    sp = raw.get("signal_plans") or {}
    labs = raw.get("signal_plan_labels") or []
    if (
        sp.get("sha256") != FEUX_GO_SHA256
        or raw.get("signal_plans_label") != FEUX_GO_LABEL
        or not labs
        or any(lab != FEUX_GO_LABEL for lab, _ in labs)
    ):
        m.append(
            f"feux autres que la référence A (`{sp.get('name')}`, {raw.get('signal_plans_label')})"
        )
    sh, hs = raw.get("start_h"), raw.get("hours")
    if sh != GO_START_H or hs is None or sh + hs < GO_FIN_H:
        m.append(f"fenêtre {sh} h + {hs} h (attendu {GO_START_H} h, jusqu'à {GO_FIN_H} h au moins)")
    # V6-B1 : demande, affectation, graines et vidange du protocole gelé (ADR-010 p.24-26)
    th = raw.get("trips_sha256")
    if th != GO_DEMANDE_SHA256:
        m.append(
            f"demande autre que la v2 gelée (`{raw.get('trips')}` {str(th)[:8]}, attendu "
            f"`{GO_DEMANDE_NOM}` {GO_DEMANDE_SHA256[:8]})"
        )
    sa = raw.get("static_assign")
    cfg = (sa.get("cfg") or {}) if isinstance(sa, dict) else {}
    if cfg.get("bpr_alpha") != GO_BPR_ALPHA or cfg.get("bpr_beta") != GO_BPR_BETA:
        m.append(
            "affectation hors protocole ("
            + (
                "sans --static-assign"
                if not cfg
                else f"BPR α = {cfg.get('bpr_alpha')}, β = {cfg.get('bpr_beta')}"
            )
            + f", attendu α = {GO_BPR_ALPHA}, β = {GO_BPR_BETA:g})"
        )
    seeds = raw.get("seeds") or []
    if len(set(seeds)) < GO_GRAINES_MIN:
        m.append(f"{len(set(seeds))} graines < {GO_GRAINES_MIN}")
    dh = raw.get("drain_h")
    if dh is None or float(dh) != GO_DRAIN_H:
        m.append(f"vidange {dh} h (attendu {GO_DRAIN_H:g} h)")
    if (go.seuil_somme_pct, go.seuil_geh) != (GoOptions().seuil_somme_pct, GoOptions().seuil_geh):
        m.append("seuils passés en option")
    return m


def go_preconditions(go, run, hash0, secteur, regle, prov_dem, ctx, network) -> dict | None:
    """Refus du verdict GO avant toute lecture de données (ADR-009 p.4-5, B4i-W6/W7, BB-R6).
    Un run hors des entrées figées (paramètres, feux A, fenêtre, seuils, `--border-k`) est
    étiqueté SENSIBILITÉ, sans verdict (S2E-B1)."""
    if go is None:
        return None
    if hash0 is None:
        raise ValueError("--go-secteur : pas de fichier de splits ; jours de calage seuls exigés")
    if secteur is None or regle != "au_moins_une":
        raise ValueError(
            "--go-secteur : --secteur-aretes et --secteur-stations au_moins_une exigés (ADR-009 p.5)"
        )
    if prov_dem["statut"] != "verifiee":
        raise ValueError(f"--go-secteur : provenance du run non vérifiée ({prov_dem['motif']})")
    if not ctx["demande"]["lie_au_run"]:
        raise ValueError("--go-secteur : stats de la demande non liées au run (lie_au_run faux)")
    raw = json.loads((run.parent / PROV_DEMANDE).read_text(encoding="utf-8"))
    if (raw.get("network") or {}).get("sha256") != _sha256(Path(network), None):
        raise ValueError("--go-secteur : --network n'est pas le réseau du run (empreinte)")
    bord = _cite_run(raw, "border_flows", go.bordure)
    sim_ar = _cite_run(raw, "sector_edges", go.aretes_simulees)
    aretes_score = lire_secteur(secteur)
    if not set(aretes_score) <= set(lire_secteur(sim_ar)):
        raise ValueError("--go-secteur : arêtes notées hors du sous-réseau simulé du run")
    motifs = go_motifs_sensibilite(raw, go)
    return {
        "aretes_score": aretes_score,
        "secteur": Path(secteur),
        "bordure": bord,
        "aretes_simulees": sim_ar,
        "network": Path(network),
        "run": run,
        "provenance_run": {
            k: raw.get(k)
            for k in (
                "out_sha256",
                "trips_sha256",
                "border_rule",
                "border_k",
                "signal_plans",
                "signal_plans_label",
                "signal_plan_labels",
                "params",
                "params_fixture",
                "start_h",
                "hours",
                "drain_h",
                "seeds",
                "trips",
                "static_assign",
            )
        },
        "sensibilite": bool(motifs),
        "sensibilite_motifs": motifs,
    }


def go_series(
    go_ctx: dict, se, days, k3_paires, sensors_path, go, counts: Path | None = None
) -> dict:
    """Séries du GO et contrôles d'intégrité (jamais une tenue, une jumelle, un jour hors calage).

    ADR-010 p.16 (V-B2) : une série appariée sans aucune observation `usable` aux heures de pointe
    des jours de calage n'est pas mesurable ; elle sort du score (`gs.series_mesurees`) et le
    garde-fou compte les séries MESURÉES (27 annoncées), plus les séries appariées."""
    from pipeline import go_secteur as gs

    ser = gs.series_secteur(se, go_ctx["aretes_score"])
    appariees = sorted(int(i) for i in ser["iu_ac"].unique().to_list())
    sc = score_scope()
    interdites = set(appariees) & (sc["tenues"] | jumelles_tenues(k3_paires))
    interdites |= set(appariees) - sc["calage"]
    if interdites:
        raise ValueError(
            f"--go-secteur : séries interdites (tenues, jumelles, hors calage) {interdites}"
        )
    if not set(days) <= splits_guard.calage_scope()[0]:
        raise ValueError("--go-secteur : jour hors du lot de calage")
    od = gs.obs_jours(COUNTS if counts is None else counts, appariees, days, POINTE)
    ser, sans_donnee = gs.series_mesurees(ser, od)
    ids = sorted(int(i) for i in ser["iu_ac"].unique().to_list())
    if len(ids) != go.series_attendues:
        raise ValueError(
            f"--go-secteur : {len(ids)} séries mesurées dans le secteur ({len(appariees)} "
            f"appariées, sans donnée : {sans_donnee}), {go.series_attendues} annoncées "
            "(ADR-010 p.16) : refus"
        )
    return {
        **go_ctx,
        "ser": ser,
        "ids": ids,
        "series_appariees": appariees,
        "series_sans_donnee_calage": sans_donnee,
        "days": list(days),
        "hors_score": sc["hors_score"],
        "k3_paires": Path(k3_paires),
        "sensors": Path(sensors_path),
    }


def go_bloc(go_ctx: dict, sim, network, go) -> tuple[dict, str]:
    """Métriques et section Markdown du verdict GO (définitions : `pipeline.go_secteur`)."""
    from pipeline import go_secteur as gs

    ids, days, ser = go_ctx["ids"], go_ctx["days"], go_ctx["ser"]
    od = gs.obs_jours(COUNTS, ids, days, POINTE)
    jours_lus = set(od["jour"].unique().to_list())
    if not jours_lus <= set(days) or not set(od["iu_ac"].unique().to_list()) <= set(ids):
        raise ValueError("--go-secteur : observation hors des jours ou des séries du calage")
    netuv = pl.read_parquet(network, columns=["edge_id", "u", "v"])
    entrees = sorted(
        set(pl.read_parquet(go_ctx["bordure"], columns=["edge_id"])["edge_id"].to_list())
    )
    dist = gs.distances_aval(netuv, lire_secteur(go_ctx["aretes_simulees"]), entrees)
    paires = pl.read_parquet(go_ctx["k3_paires"], columns=["a", "b"])
    b = gs.bloc_go(
        sim,
        ser,
        od,
        POINTE,
        seuils=gs.SeuilsGO(go.seuil_somme_pct, go.seuil_geh),
        pres_entrees=gs.series_pres_entrees(ser, dist, gs.AVAL_MAX),
        jumelles_hors_score=sorted(gs.jumelles_de(go_ctx["hors_score"], paires, set(ids))),
        sensibilite=go_ctx["sensibilite_motifs"],
    )
    fich = {
        "secteur noté": go_ctx["secteur"],
        "arêtes simulées": go_ctx["aretes_simulees"],
        "bordure": go_ctx["bordure"],
        "capteurs": go_ctx["sensors"],
        "paires K3": go_ctx["k3_paires"],
        "réseau": go_ctx["network"],
        "run": go_ctx["run"],
        "splits (lu par splits_guard)": splits_guard.SPLITS,
    }
    sha = {
        k: {"chemin": _chemin(Path(p)), "sha256": _sha256(Path(p), None)} for k, p in fich.items()
    }
    b["fichiers_sha256"] = sha
    b["entrees_observees"] = entrees
    b["provenance_run"] = go_ctx["provenance_run"]
    b["lie_au_run"] = True
    b["jours_calage"] = len(days)
    b["series_sans_donnee_calage"] = go_ctx.get("series_sans_donnee_calage", [])
    b["series_aretes"] = [
        [int(i), sorted(int(e) for e in g["edge_id"].to_list())]
        for (i,), g in ser.group_by(["iu_ac"], maintain_order=True)
    ]
    pr = go_ctx["provenance_run"]
    txt = "; ".join(f"{k} `{v['chemin']}` sha256 `{v['sha256']}`" for k, v in sha.items())
    md = gs.render(
        b,
        {
            "fichiers_txt": txt,
            "series_aretes": b["series_aretes"],
            "sans_donnee": b["series_sans_donnee_calage"],
        },
    )
    md += (
        f"\nRun : `lie_au_run` = vrai ; demande sha256 `{pr['trips_sha256']}` ; règle de bordure "
        f"« {pr['border_rule']} » ; `border_k` = {pr['border_k']} ; feux "
        f"`{(pr['signal_plans'] or {}).get('name')}` ({pr['signal_plans_label']}, sha256 "
        f"`{(pr['signal_plans'] or {}).get('sha256')}`) ; paramètres "
        f"`{(pr['params'] or {}).get('name')}` sha256 `{(pr['params'] or {}).get('sha256')}` "
        f"(officiels = conversion de params.toml : `{params_officiels_sha256()}`) ; fenêtre "
        f"{pr['start_h']} h + {pr['hours']} h, vidange {pr['drain_h']} h ; graines "
        f"{pr['seeds']} ; affectation statique "
        f"{((pr.get('static_assign') or {}).get('cfg')) or 'absente'} (protocole gelé : demande "
        f"`{GO_DEMANDE_NOM}` sha256 `{GO_DEMANDE_SHA256}`, BPR α = {GO_BPR_ALPHA}, "
        f"β = {GO_BPR_BETA:g}, ≥ {GO_GRAINES_MIN} graines, vidange {GO_DRAIN_H:g} h) ; "
        f"{len(days)} jours de calage ; entrées observées {entrees}.\n"
    )
    if go_ctx["sensibilite_motifs"]:
        md += f"\nSENSIBILITÉ, motifs : {' ; '.join(go_ctx['sensibilite_motifs'])}.\n"
    return b, md


ETATS_NOMS = ("fluide", "pre_sature", "sature", "bloque")


def _parts_etats(occ) -> dict:
    o = np.asarray(occ, dtype=float)
    if o.size == 0:
        return {k: None for k in (*ETATS_NOMS, "non_fluide", "n")}
    e = etat(o)
    d = {k: float((e == i).mean()) for i, k in enumerate(ETATS_NOMS)}
    return {**d, "non_fluide": float((e > 0).mean()), "n": int(o.size)}


def obs_occ_jours(counts_path: Path, ids: list[int], days, hours) -> pl.DataFrame:
    """Occupation observée k (fraction) par (série, heure, jour) : lignes `usable`, jours et heures
    demandés. Même lecture que S5_offre_audit (tools/s5_audit_offre.py) : colonne `k` en %."""
    return (
        pl.scan_parquet(counts_path)
        .filter(
            pl.col("usable")
            & pl.col("iu_ac").is_in(list(ids))
            & pl.col("t_start_local").dt.date().is_in(list(days))
            & pl.col("t_start_local").dt.hour().is_in(list(hours))
        )
        .with_columns(
            iu_ac=pl.col("iu_ac").cast(pl.Int64),
            hour=pl.col("t_start_local").dt.hour().cast(pl.Int64),
            jour=pl.col("t_start_local").dt.date(),
        )
        .group_by("iu_ac", "hour", "jour")
        .agg(k=pl.col("k").cast(pl.Float64).mean() / 100.0)
        .sort("iu_ac", "hour", "jour")
        .collect()
    )


def etats_information(sim: pl.DataFrame, ser: pl.DataFrame, ok: pl.DataFrame, pointe) -> dict:
    """V6-B2 / ADR-010 p.27 : comparaison des états, À TITRE D'INFORMATION, sans effet sur le
    verdict (calculée après lui, jamais passée à `go_secteur.verdict`). Définition figée dans
    S6_protocole_go_v2_v2 § 1bis, reprise de S5_offre_audit_v1 § 1 :
    - séries = les séries mesurées du GO (`ser`), réduites à celles qui publient une occupation
      (k > 0 sur au moins une heure de pointe des jours de calage) ; heures-jours à k nul exclues ;
    - observé : (a) heures-capteurs-jours ; (b) moyenne des jours par (série, heure) ;
    - simulé : occupation d'arête du moteur (`occupancy`, moyenne uniforme sur l'arête), moyenne
      des graines puis des arêtes notées de la série, par (série, heure de pointe) ;
    - matrices 4 états (lignes observé, colonnes simulé) pour (a) et (b) ; exactitude, non fluides
      bien classés, kappa, et référence « toujours fluide » (part observée fluide)."""
    op = ok.filter(pl.col("hour").is_in(list(pointe)) & pl.col("k").is_not_null())
    toutes = sorted({int(i) for i in ser["iu_ac"].to_list()})
    op_k = op.filter(pl.col("k") > 0)
    avec_k = sorted({int(i) for i in op_k["iu_ac"].to_list()} & set(toutes))
    op_k = op_k.filter(pl.col("iu_ac").is_in(avec_k))
    moy = op_k.group_by("iu_ac", "hour").agg(k=pl.col("k").mean()).sort("iu_ac", "hour")
    ms = (
        ser.filter(pl.col("iu_ac").is_in(avec_k))
        .join(
            sim.filter(pl.col("hour").is_in(list(pointe))).select(
                pl.col("edge_id").cast(pl.Int64),
                pl.col("hour").cast(pl.Int64),
                pl.col("occupancy").cast(pl.Float64),
            ),
            on="edge_id",
        )
        .group_by("iu_ac", "edge_id", "hour")
        .agg(occ=pl.col("occupancy").mean())
        .group_by("iu_ac", "hour")
        .agg(occ=pl.col("occ").mean())
        .sort("iu_ac", "hour")
    )

    def comparer(o: pl.DataFrame) -> dict:
        jn = o.join(ms, on=["iu_ac", "hour"], how="inner")
        mat, acc = confusion(etat(jn["k"].to_numpy()), etat(jn["occ"].to_numpy()))
        nf_ok, nf_n = non_fluide_ok(mat)
        tot = int(mat.sum())
        return {
            "n": tot,
            "matrice": mat.tolist(),
            "exactitude": acc,
            "non_fluides_bien_classes": nf_ok,
            "non_fluides_observes": nf_n,
            "part_non_fluides_bien_classes": nf_ok / nf_n if nf_n else None,
            "kappa": kappa(mat),
            "reference_toujours_fluide": float(mat[0].sum() / tot) if tot else None,
        }

    par_heure = {
        int(h): {
            "obs_jours": _parts_etats(op_k.filter(pl.col("hour") == h)["k"].to_numpy())[
                "non_fluide"
            ],
            "obs_moyenne_jours": _parts_etats(moy.filter(pl.col("hour") == h)["k"].to_numpy())[
                "non_fluide"
            ],
            "sim": _parts_etats(ms.filter(pl.col("hour") == h)["occ"].to_numpy())["non_fluide"],
        }
        for h in pointe
    }
    return {
        "statut": "information, sans effet sur le verdict (ADR-010 p.27, déclaré à l'avance)",
        "definition": "S6_protocole_go_v2_v2 § 1bis (reprise de S5_offre_audit_v1 § 1)",
        "series_go": len(toutes),
        "series_avec_occupation": avec_k,
        "series_sans_occupation": sorted(set(toutes) - set(avec_k)),
        "jours_calage": int(op_k["jour"].n_unique()) if op_k.height else 0,
        "heures_pointe": list(pointe),
        "obs_heures_jours": _parts_etats(op_k["k"].to_numpy()),
        "obs_moyenne_jours": _parts_etats(moy["k"].to_numpy()),
        "sim_moyenne_graines": _parts_etats(ms["occ"].to_numpy()),
        "sim_occ_max": float(ms["occ"].max()) if ms.height else None,
        "part_non_fluide_par_heure": par_heure,
        "comparaison_heures_jours": comparer(op_k),
        "comparaison_moyenne_jours": comparer(moy),
        "cible_claude_md": "≥ 2/3 bien classés (information ici, pas un critère du GO)",
    }


def etats_information_md(e: dict) -> str:
    def p(x):
        return "n/d" if x is None else f"{100 * x:.1f} %".replace(".", ",")

    lignes = [
        ("Observé, heures-capteurs-jours", e["obs_heures_jours"]),
        ("Observé, moyenne des jours", e["obs_moyenne_jours"]),
        ("Simulé, moyenne des graines (occupation d'arête)", e["sim_moyenne_graines"]),
    ]
    md = (
        "## États du trafic, observé contre simulé : INFORMATION, sans effet sur le verdict\n\n"
        f"Déclaré à l'avance (ADR-010 p.27) ; définition : {e['definition']}. Séries du GO avec "
        f"occupation publiée : {len(e['series_avec_occupation'])} sur {e['series_go']} (sans "
        f"occupation : {e['series_sans_occupation']}) ; {e['jours_calage']} jours de calage ; "
        f"pointe {e['heures_pointe']} h. Simulé : colonne `occupancy` du moteur (moyenne uniforme "
        "sur l'arête), moyenne des graines puis des arêtes notées de la série. Calculé ici.\n\n"
        "| Pointe, calage | n | fluide < 15 % | pré-saturé 15-30 % | saturé 30-50 % | "
        "bloqué > 50 % | non fluide |\n|---|---|---|---|---|---|---|\n"
    )
    for nom, d in lignes:
        md += (
            f"| {nom} | {d['n'] or 0} | "
            + " | ".join(p(d[k]) for k in (*ETATS_NOMS, "non_fluide"))
            + " |\n"
        )
    md += "\nPart non fluide par heure (observé jours / observé moyenne des jours / simulé) : "
    md += " ; ".join(
        f"{h} h {p(v['obs_jours'])} / {p(v['obs_moyenne_jours'])} / {p(v['sim'])}"
        for h, v in e["part_non_fluide_par_heure"].items()
    )
    md += f". Occupation simulée maximale : {p(e['sim_occ_max'])}.\n\n"
    md += (
        "| Base | n | bien classés | non fluides bien classés | kappa | "
        "référence « toujours fluide » |\n|---|---|---|---|---|---|\n"
    )
    for nom, c in (
        ("heures-capteurs-jours", e["comparaison_heures_jours"]),
        ("moyenne des jours", e["comparaison_moyenne_jours"]),
    ):
        md += (
            f"| {nom} | {c['n']} | {p(c['exactitude'])} | {c['non_fluides_bien_classes']} / "
            f"{c['non_fluides_observes']} ({p(c['part_non_fluides_bien_classes'])}) | "
            f"{_f(c['kappa'], 2)} | {p(c['reference_toujours_fluide'])} |\n"
        )
    md += (
        "\nCible CLAUDE.md (≥ 2/3 bien classés) rappelée pour information : la référence "
        "« toujours fluide » peut la dépasser seule (V6-R1) ; la ligne utile est celle des non "
        "fluides bien classés. Aucune correction d'offre (ADR-010 p.24).\n"
    )
    return md


def build(
    run: Path,
    report: Path,
    force: bool = False,
    sens=(),
    log=print,
    *,
    network: Path | None = None,
    sensors_path: Path | None = None,
    k3_paires: Path | None = None,
    secteur: Path | None = None,
    secteur_regle: str | None = None,
    seuils: Seuils | None = None,
    go: GoOptions | None = None,
    demande: Path | None = None,
    demande_stats: Path | None = None,
) -> dict:
    """`demande` / `demande_stats` : Parquet de trajets du run et ses stats (vont ensemble ; défaut :
    demande provisoire). Options (défaut = constantes du module) : réseau, capteurs, paires K3, secteur (arêtes +
    règle, obligatoires ensemble), seuils de verdict (défaut : CLAUDE.md), verdict GO du secteur
    (`go`, définitions de `pipeline.go_secteur`)."""
    t0 = time.time()
    network = NETWORK if network is None else network
    sensors_path = SENSORS if sensors_path is None else sensors_path
    k3_paires = K3_PAIRES if k3_paires is None else k3_paires
    seuils = SEUILS_CLAUDE if seuils is None else seuils
    if (secteur is None) != (secteur_regle is None):
        raise ValueError("secteur : arêtes ET règle des stations requises ensemble")
    if report.exists() and not force:
        raise FileExistsError(f"{report} existe : rapports versionnés jamais écrasés (--force)")
    hash0 = splits_hash()  # le split ne doit pas changer pendant le calcul (contrôlé plus bas)
    if (demande is None) != (demande_stats is None):
        raise ValueError("demande : Parquet ET stats requis ensemble")
    # refus d'une demande construite avec un autre split (ou sans)
    check_demand_artifact(demande_stats)
    prov_dem = run_demand_provenance(run, demande)  # refus si le run a utilisé une autre demande
    ctx = {
        "splits_sha256": hash0,
        "demande": demande_faits(prov_dem["trips_run_sha256"], demande_stats),
        "provenance_demande": prov_dem,
    }
    go_ctx = go_preconditions(go, run, hash0, secteur, secteur_regle, prov_dem, ctx, network)
    sim_all = pl.read_parquet(run)
    fw = fenetre_run(prov_dem["fenetre"], sim_all["hour"].unique().to_list())
    fw["binaire"] = bin_moteur(run)
    fw["binaire_sha256"] = bin_sha256(run)
    if not fw["depart"]:
        raise ValueError(f"aucune heure de départ dans la sortie du run (fenêtre {fw})")
    sim = sim_all.filter(pl.col("hour").is_in(fw["depart"]))  # vidange exclue de tout
    pointe_h, vit_h = fw["pointe"], fw["vitesse_heures"]
    net = pl.read_parquet(network, columns=["edge_id", "length_m", "lanes", "peripherique"])
    eff = json.loads(ENGINE_PARAMS.read_text(encoding="utf-8"))["vehicle"]
    eff_len, jam = eff["occupancy_eff_length_m"], eff["jam_spacing_m"]
    sensors = pl.read_parquet(sensors_path)
    se = station_edges(sensors)
    k3 = check_k3(se, sensors_path, k3_paires)  # B3 : doublons notés une seule fois
    if go_ctx is not None and not k3.get("paires_datees"):
        raise ValueError("--go-secteur : paires K3 non datées (BB-R6), refus")
    se, n_jumelles = sans_jumelles(se, k3_paires)  # ADR-010 point 15
    sect = None
    if secteur is not None:
        se, sect = filtre_secteur(se, lire_secteur(secteur), secteur_regle)
        sect["fichier"] = str(secteur)
        sect["sha256_16"] = _sha256(Path(secteur))
    days = restrict_days(jours_retenus(2025))  # garde-fou splits
    if go_ctx is not None:
        # BB-R3 : arêtes hors du secteur noté retirées partout (une série = ses arêtes notées)
        se = se.filter(pl.col("edge_id").is_in(go_ctx["aretes_score"]))
        sect["aretes_hors_secteur_retirees"] = sect["aretes_retenues_hors_secteur"]
        go_ctx = go_series(go_ctx, se, days, k3_paires, sensors_path, go)
    obs = observed(COUNTS, se["iu_ac"].unique().to_list(), days)
    ssim = station_sim(sim, se)
    j = join_sim_obs(ssim, obs)
    mean = per_seed_and_mean(j)
    seeds = sorted(sim["seed"].unique().to_list())
    # heures présentes dans la sortie, vidange comprise
    hours = sorted(sim_all["hour"].unique().to_list())
    log(f"jointure : {mean.height} station-heures, {mean['iu_ac'].n_unique()} stations")

    gt = geh_table(j, mean, pointe_h, len(fw["depart"]))
    tb = tag_by_band(mean)
    hs = hourly_sums(j)
    mat, acc, n_states = states(mean)
    mat_p, acc_p, n_states_p = states(mean, pointe_h)
    by_seed_state = []
    for s in seeds:
        js = j.filter((pl.col("seed") == s) & pl.col("occ_obs").is_not_null())
        by_seed_state.append(confusion(etat(js["occ_obs"]), etat(js["occ_sim"]))[1])
    acc_ic = ic95(by_seed_state)
    fh = fhwa_info(mean)
    v_all = edie_speed(sim, net, eff_len, vit_h)
    net_np = net.filter(~pl.col("peripherique"))
    v_np = edie_speed(sim.join(net_np.select("edge_id"), on="edge_id"), net, eff_len, vit_h)
    # critère : intra-muros hors périphérique, axes instrumentés (docs/CALAGE_RESEARCH.md l. 32-51)
    inst_np = se.select("edge_id").unique().join(net_np.select("edge_id"), on="edge_id")
    v_inst = edie_speed(sim.join(inst_np, on="edge_id"), net, eff_len, vit_h)
    v_harm = speed_harmonic(sim, net, vit_h)
    va, va_ic = ic95_vide(v_all["v_kmh"].to_numpy())
    vn, vn_ic = ic95_vide(v_np["v_kmh"].to_numpy())
    vi, vi_ic = ic95_vide(v_inst["v_kmh"].to_numpy())
    vhm, vhm_ic = ic95_vide(v_harm["v_kmh"].to_numpy())
    sans_k = mean.filter(pl.col("occ_obs").is_null())
    log_path = run.parent / "cli.log"
    wl = window_log_stats(log_path.read_text(encoding="utf-8")) if log_path.exists() else None
    fen = None
    if wl is not None and wl.height:
        wp = wl.filter(pl.col("hour").is_in(pointe_h))
        w720 = wl.filter(pl.col("hour").is_in(vit_h))
        normal = wl.filter(pl.col("routage_s") <= 60)
        fen = {
            "en_cours_pointe": [int(wp["en_cours"].min()), int(wp["en_cours"].max())]
            if wp.height
            else None,
            "coinces_pointe": [int(wp["coinces"].min()), int(wp["coinces"].max())]
            if wp.height
            else None,
            "en_cours_7_20": [int(w720["en_cours"].min()), int(w720["en_cours"].max())]
            if w720.height
            else None,
            "routage_s_normal": [
                float(normal["routage_s"].min()),
                float(normal["routage_s"].max()),
            ],
            "routage_anomalies": wl.filter(pl.col("routage_s") > 60)
            .group_by("hour")
            .agg(pl.col("routage_s").max())
            .sort("hour")
            .rows(),
        }
    occ_max = float(sim["occupancy"].max())
    ceiling = eff_len / jam
    p_obs_above = float((mean.filter(pl.col("occ_obs").is_not_null())["occ_obs"] > ceiling).mean())
    p_obs_bloque = float((mean.filter(pl.col("occ_obs").is_not_null())["occ_obs"] > 0.5).mean())
    above = sim.filter(pl.col("occupancy") > ceiling + 1e-9)
    above_stats = {
        "aretes_heures": above.height,
        "aretes_heures_total": sim.height,
        "aretes": int(above["edge_id"].n_unique()),
        "aretes_capteurs": int(
            above.filter(pl.col("edge_id").is_in(se["edge_id"].to_list()))["edge_id"].n_unique()
        ),
        "part_avec_debordement": float((above["overflow_veh_s"] > 0).mean())
        if "overflow_veh_s" in above.columns and above.height
        else None,
    }
    obs_cls = etat(mean.filter(pl.col("occ_obs").is_not_null())["occ_obs"])
    trivial = float(np.bincount(obs_cls, minlength=4).max() / len(obs_cls)) if len(obs_cls) else 0
    pointe_hs = hs.filter(pl.col("hour").is_in(pointe_h))
    n_hours_5 = int((hs["ecart_pct"].abs() < 5).sum())
    n_hours_seuil = int((hs["ecart_pct"].abs() < seuils.somme_pct).sum())

    # station-level map data
    loc = (
        sensors.filter(pl.col("usable") & pl.col("iu_ac").is_not_null())
        .group_by(pl.col("iu_ac").cast(pl.Int64))
        .agg(lat=pl.col("lat").first(), lon=pl.col("lon").first())
    )
    st = (
        mean.filter(pl.col("hour").is_in(pointe_h))
        .group_by("iu_ac")
        .agg(geh_pointe=pl.col("geh").median())
        .join(loc, on="iu_ac")
        .filter(pl.col("lat").is_not_null())
    )
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    pref = fig_prefix(report, run)
    figs = {}
    for k, suffixe in (
        ("carte", "geh_stations"),
        ("nuage", "debit_occupation"),
        ("profil", "profil_horaire"),
    ):
        figs[k] = _libre(FIG_DIR / f"{pref}_{suffixe}.svg")  # jamais d'écrasement
    sub = svg_sub(ctx)
    fig_map(st, figs["carte"], sub, _plages(pointe_h))
    fig_scatter(
        mean,
        figs["nuage"],
        sub=sub,
        plafond_txt=f"{_f(eff_len, 1)}/{_f(jam, 1)} = {_f(ceiling, 2)}",
    )
    fig_profile(hs, figs["profil"], sub)

    g = {r["tranche"]: r for r in gt}
    pointe = g[pointe_label(pointe_h)]
    prov = provenance()
    if prov["splits_sha256"] != hash0:
        raise ValueError("le fichier de splits a changé pendant le calcul du rapport : relancer")
    if "kind" in sensors.columns:
        mm = sensors.filter(pl.col("usable") & (pl.col("kind") == "multimodal"))
    else:
        mm = sensors.clear()
    n_multimodal = int(mm["station"].n_unique()) if "station" in mm.columns else mm.height
    metrics = {
        "run": str(run.relative_to(ROOT)) if run.is_relative_to(ROOT) else str(run),
        "run_sha256_16": _sha256(run),
        "demande": ctx["demande"],
        "provenance_demande": prov_dem,
        "engine_params_sha256_16": _sha256(ENGINE_PARAMS),
        "engine_params_run_sha256_16": prov_dem["params_run_sha256_16"],
        "engine_params_etiquette": prov_dem.get("params_etiquette"),
        "run_entrees": prov_dem.get("entrees"),
        "n_aretes_reseau": net.height,
        "reseau": {
            "chemin": _chemin(Path(network)),
            "sha256_16": _sha256(Path(network)),
            "somme_voies": int(net["lanes"].sum()),
        },
        "capteurs": {
            "chemin": _chemin(Path(sensors_path)),
            "sha256_16": _sha256(Path(sensors_path)),
        },
        "k3": k3,
        "secteur": sect,
        "seuils": asdict(seuils),
        "seuils_claude_md": asdict(SEUILS_CLAUDE),
        "occ_eff_length_m": eff_len,
        "jam_spacing_m": jam,
        "commit": _commit(),
        "fenetres": (run.parent / "h00").is_dir(),
        "seeds": seeds,
        "hours": hours,
        "fenetre": fw,
        "jours_reference": len(days),
        "jours_reference_total": len(jours_retenus(2025)),
        "stations_multimodales_usable": n_multimodal,
        "stations_usable_permanentes": int(se["iu_ac"].n_unique()),
        "stations_exclues_du_score": exclusions_score(sensors),
        "jumelles_tenues_exclues": n_jumelles,
        "aretes_usable": int(se["edge_id"].n_unique()),
        "aretes_partagees": int(se.group_by("edge_id").len().filter(pl.col("len") > 1).height),
        "station_heures": mean.height,
        **prov,
        "stations_jointes": int(mean["iu_ac"].n_unique()),
        "geh": gt,
        "tag_bandes": tb,
        "etats": {
            "matrice_24h": mat.tolist(),
            "exactitude_24h": acc,
            "exactitude_par_graine": by_seed_state,
            "exactitude_ic95": acc_ic,
            "n_24h": n_states,
            "matrice_pointe": mat_p.tolist(),
            "exactitude_pointe": acc_p,
            "n_pointe": n_states_p,
            "occ_sim_max": occ_max,
            "plafond": ceiling,
            "p_obs_au_dessus_plafond": p_obs_above,
            "p_obs_bloque": p_obs_bloque,
            "au_dessus_plafond": above_stats,
            "exactitude_classe_majoritaire": trivial,
            "naive_24h": naive_majoritaire(mat),
            "naive_pointe": naive_majoritaire(mat_p),
            "kappa_24h": kappa(mat),
            "kappa_pointe": kappa(mat_p),
            "non_fluide_ok_24h": non_fluide_ok(mat),
            "non_fluide_ok_pointe": non_fluide_ok(mat_p),
            "sans_occupation_observee": {
                "station_heures": sans_k.height,
                "stations": int(sans_k["iu_ac"].n_unique()),
            },
        },
        "fenetres_journal": fen,
        "version": m.group(1) if (m := re.search(r"_(v\d+)$", report.stem)) else report.stem,
        "fhwa_informatif": fh,
        "vitesse_7_21": {
            "heures": vit_h,
            "evaluable": fw["vitesse_evaluable"],
            "tout_reseau_par_graine": v_all["v_kmh"].to_list(),
            "tout_reseau": [va, va_ic],
            "hors_peripherique_par_graine": v_np["v_kmh"].to_list(),
            "hors_peripherique": [vn, vn_ic],
            "critere_instrumente_hors_peripherique_par_graine": v_inst["v_kmh"].to_list(),
            "critere_instrumente_hors_peripherique": [vi, vi_ic],
            "aretes_instrumentees_hors_peripherique": inst_np.height,
            "moteur_speed_kmh_harmonique_par_graine": v_harm["v_kmh"].to_list(),
            "moteur_speed_kmh_harmonique": [vhm, vhm_ic],
        },
        "sommes_horaires": hs.to_dicts(),
        "sommes_pointe": {
            "m": float(pointe_hs["m"].sum()),
            "c": float(pointe_hs["c"].sum()),
        },
        "heures_ecart_somme_lt5pct": n_hours_5,
        "heures_ecart_somme_sous_seuil": n_hours_seuil,
        "duree_s": round(time.time() - t0, 1),
    }
    sens_hours = [h for h in (7, 8, 9) if h in fw["depart"]]
    metrics["sensibilite_heures"] = sens_hours
    sens_rows = []
    for label, rp in [("run principal", run), *sens]:
        if rp == run:
            ss = sim
        else:
            ss = pl.read_parquet(rp)
            fw_s = fenetre_run(_fenetre_brute(rp), ss["hour"].unique().to_list())
            ss = ss.filter(pl.col("hour").is_in(fw_s["depart"]))  # vidange du run exclue aussi
        if not sens_hours or not set(sens_hours) <= set(ss["hour"].unique().to_list()):
            continue
        km = key_metrics(ss, se, obs, net, eff_len, sens_hours)
        km["run"] = label
        km["chemin"] = rp.relative_to(ROOT).as_posix() if rp.is_relative_to(ROOT) else str(rp)
        sens_rows.append(km)
    metrics["sensibilite_etat_initial_7_9h"] = sens_rows
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mpath = _libre(OUT_DIR / f"metrics_{pref}.json")  # jamais d'écrasement
    metrics["fichier_metrics"] = mpath.name
    go_md = None
    if go_ctx is not None:
        metrics["go_secteur"], go_md = go_bloc(go_ctx, sim, network, go)
        # V6-B2 : information APRÈS le verdict, qui ne la lit pas (ADR-010 p.27)
        ok = obs_occ_jours(COUNTS, go_ctx["ids"], go_ctx["days"], POINTE)
        metrics["go_etats_information"] = etats_information(sim, go_ctx["ser"], ok, POINTE)
        go_md += "\n" + etats_information_md(metrics["go_etats_information"])
    mpath.write_text(
        json.dumps(metrics, ensure_ascii=False, indent=1, default=float), encoding="utf-8"
    )
    md = render(metrics, gt, tb, hs, mat, mat_p, figs, pointe, run)
    if go_md is not None:  # le verdict en tête, juste après le titre
        titre, _, reste = md.partition("\n")
        md = f"{titre}\n\n{go_md}\n{reste}"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(md, encoding="utf-8")
    log(f"rapport : {report} ; métriques : {mpath} ({metrics['duree_s']} s)")
    return metrics


def _chemin(p: Path) -> str:
    return p.resolve().relative_to(ROOT).as_posix() if p.resolve().is_relative_to(ROOT) else str(p)


def _seuils(mt: dict) -> Seuils:
    return Seuils(**mt["seuils"]) if mt.get("seuils") else SEUILS_CLAUDE


def _cible(val: float, defaut: float, txt) -> str:
    """Cible affichée : celle de CLAUDE.md, ou le seuil passé en option avec la cible d'origine."""
    if math.isclose(val, defaut):
        return txt(val)
    return f"{txt(val)} (seuil passé en option ; CLAUDE.md : {txt(defaut)})"


def _g(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def _pct_seuil(x: float) -> str:
    return "2/3" if math.isclose(x, 2 / 3) else f"{_g(100 * x)} %"


def _mat_md(mat) -> str:
    head = "| observé \\ simulé | " + " | ".join(ETATS) + " | total |\n|---|---|---|---|---|---|\n"
    rows = []
    for i, e in enumerate(ETATS):
        rows.append(f"| {e} | " + " | ".join(str(x) for x in mat[i]) + f" | {sum(mat[i])} |")
    return head + "\n".join(rows)


def non_evaluable(fw: dict) -> str:
    return f"non évaluable sur cette fenêtre (heures jugées : {_plages(fw['depart'])})"


def etat_verdict(e: dict, fw: dict, seuil: float = SEUILS_CLAUDE.etat) -> str:
    """Le critère des 2/3 n'est informatif que si l'exactitude dépasse celle d'un prédicteur
    constant (classe observée majoritaire), sur toutes les heures du run ET en pointe.
    Aucun verdict si une des valeurs est indéfinie (NaN) ou si la pointe complète (8-9 h et
    17-19 h) n'est pas dans la fenêtre."""
    cles = ("exactitude_24h", "naive_24h", "exactitude_pointe", "naive_pointe")
    if fw["pointe"] != POINTE or any(_nan(e[k]) for k in cles):
        return non_evaluable(fw)
    if e["exactitude_24h"] <= e["naive_24h"] or e["exactitude_pointe"] <= e["naive_pointe"]:
        return (
            "**NON INFORMATIF** (exactitude sous la référence naïve ; kappa "
            f"{_f(e['kappa_24h'], 3)})"
        )
    return "manqué" if e["exactitude_24h"] < seuil else "atteint"


def etat_split(mt: dict) -> str:
    """Libellé court de l'état réel du split, d'après les métriques."""
    return (
        "contaminé (pas de split)"
        if mt.get("splits_sha256") is None
        else "avec split, jours et stations de calage"
    )


def perimetre(mt: dict) -> str:
    """Périmètre réel des stations utilisées, d'après l'état du split (et le secteur)."""
    p = "toutes stations" if mt.get("splits_sha256") is None else "stations de calage"
    sect = mt.get("secteur")
    if sect:
        p += f" du secteur (règle « {sect['regle']} », {sect['stations_retenues']} stations)"
    return p


def render(mt, gt, tb, hs, mat, mat_p, figs, pointe, run) -> str:
    e = mt["etats"]
    su, sd = _seuils(mt), SEUILS_CLAUDE
    va, va_ic = mt["vitesse_7_21"]["tout_reseau"]
    vn, vn_ic = mt["vitesse_7_21"]["hors_peripherique"]
    lo, hi = VITESSE_CIBLE * (1 - su.vitesse_tol), VITESSE_CIBLE * (1 + su.vitesse_tol)
    sp = mt["sommes_pointe"]
    ecart_pointe = 100 * (sp["m"] - sp["c"]) / sp["c"] if sp["c"] else float("nan")
    ecart_txt = "n/a (aucune heure de pointe)" if _nan(ecart_pointe) else f"{_f(ecart_pointe)} %"
    vs = mt["vitesse_7_21"]
    vi, vi_ic = vs["critere_instrumente_hors_peripherique"]
    fw = mt["fenetre"]
    nh = len(fw["depart"])
    vit_txt = _plages(vs["heures"])
    if not vs["evaluable"]:
        v_ok = f"non évaluable sur cette fenêtre (heures {vit_txt} au lieu de 7-21 h)"
    elif _nan(vi):
        v_ok = "non évaluable (vitesse indéfinie : aucune arête instrumentée hors périphérique)"
    else:
        v_ok = "manqué" if not (lo <= vi <= hi) else "atteint (sans calage : non interprétable)"
    vit_graines = vs["critere_instrumente_hors_peripherique_par_graine"]
    vit_gr_txt = f"{_f(min(vit_graines), 2)}-{_f(max(vit_graines), 2)}" if vit_graines else "n/d"
    sens_rows = mt.get("sensibilite_etat_initial_7_9h", [])
    fen = mt.get("fenetres_journal")
    L = []
    a = L.append
    a(f"# Comparaison simulé vs observé ({mt.get('version', 'v?')})\n")
    a(f"> **{label(mt)}.**\n")
    sph = mt.get("splits_sha256")
    etat = (
        "Fichier de splits ABSENT au moment du calcul : tous les jours et stations vus, résultats "
        "étiquetés contaminés (aucune séparation calage / retenus)"
        if sph is None
        else f"Fichier de splits présent (SHA-256 {sph[:16]}) : jours et stations de calage "
        "seulement. Ce split est POSTÉRIEUR à V1.8 et P1, dont les choix (méthode, routage, "
        "facteur) ont vu tous les jours et stations : « avec split » ne veut pas dire « vierge » ; "
        "critères sur jours retenus non évalués ici"
    )
    a(
        f"> {etat} ; SANS calage. "
        "Chiffres bruts. Toutes les valeurs : calculées ici (`pipeline/pipeline/calib_report.py`), "
        "sauf mention.\n"
    )
    if mt.get("fenetres"):
        rs = "".join(
            f" ; {r['run']} : {_f(r['m_sur_c'], 2)} ({len(r['seeds'])} graine(s))"
            for r in sens_rows
        )
        gl = ""
        if fen and fen["en_cours_pointe"]:
            gl = (
                f" : en fin de fenêtre de pointe, {_f(fen['en_cours_pointe'][0], 0)}-"
                f"{_f(fen['en_cours_pointe'][1], 0)} véhicules encore en route et "
                f"{_f(fen['coinces_pointe'][0], 0)}-{_f(fen['coinces_pointe'][1], 0)} coincés "
                "(journal des fenêtres)"
            )
        mc = [r["m_sur_c"] for r in sens_rows]
        indef = any(_nan(x) for x in mc)
        best = bool(sens_rows) and not indef and mc[0] >= max(mc)
        a(
            "> **Ces chiffres testent la chaîne de calcul ; ils ne valident rien.** Le prérequis "
            "« pas de gridlock » (règle 2 du CLAUDE.md) n'est pas tenu" + gl + ". La méthode en "
            "fenêtres horaires retenue "
            + (
                "n'est pas comparable (Σ M / Σ C indéfini pour au moins un run)"
                if indef
                else ("est la PLUS favorable" if best else "n'est pas la plus favorable")
            )
            + f" des {len(sens_rows)} essayées (Σ M / Σ C, heures "
            + _plages(mt["sensibilite_heures"])
            + rs
            + ").\n"
        )
    if mt.get("engine_params_run_sha256_16"):
        params_txt = f"sha256/16 du run `{mt['engine_params_run_sha256_16']}`" + (
            ""
            if mt["engine_params_run_sha256_16"] == mt["engine_params_sha256_16"]
            else f" ; DIFFÉRENT du fichier actuel `{mt['engine_params_sha256_16']}`"
        )
    else:
        params_txt = (
            "hash des paramètres du run NON VÉRIFIABLE ; fichier actuel sha256/16 "
            f"`{mt['engine_params_sha256_16']}` non prouvé identique"
        )
    etiq = mt.get("engine_params_etiquette") or (
        "étiquette des paramètres non vérifiable (provenance non vérifiée)"
    )
    a("## En-tête\n")
    a(f"- **Paramètres du moteur : {etiq}.**")
    a(f"- Run : `{mt['run']}` (sha256/16 `{mt['run_sha256_16']}`), commit `{mt['commit']}`.")
    binaire = fw.get("binaire")
    ev = (mt["provenance_demande"].get("mode") or {}).get("engine_version")
    hb = fw.get("binaire_sha256")
    hb_txt = (
        f", fichier actuel sha256/16 `{hb[:16]}`"
        if hb
        else ", hash non vérifiable (fichier absent)"
    )
    bin_txt = (
        (
            f"`{binaire}`"
            + (f" (version {ev})" if ev else "")
            + ", d'après `cmd.txt` du run"
            + hb_txt
        )
        if binaire
        else "binaire NON CONSIGNÉ (`cmd.txt` absent du dossier du run)"
    )
    ent = mt.get("run_entrees") or {}
    perim = (
        f"secteur à frontière figée (`{ent['secteur']}`)" if ent.get("secteur") else "Paris entier"
    )
    if ent.get("params") and ent.get("params_fixture") is False:
        p_txt = f"paramètres `{ent['params']}` cités par le run ({params_txt.split(' ; ')[0]})"
    else:
        p_txt = (
            f"paramètres `engine/core/tests/data/params_v1.json` ({params_txt}, fixture V1.5 : "
            "propositions non validées par PM pour certaines clés)"
        )
    a(
        f"- Moteur : {bin_txt}, {perim}, heures présentes dans la "
        f"sortie : {_hours_txt(mt['hours'])}, graines {mt['seeds']} ; commande et journal du run "
        f"en annexe ; {p_txt}. Mode : "
        f"{moteur_txt(mt)}."
    )
    vid = (
        f"heure(s) de vidange {_plages(fw['vidange'])} exclue(s) de la pointe, de l'observé "
        "comparé et de la vitesse"
        if fw["vidange"]
        else "aucune heure de vidange déclarée"
    )
    a(
        f"- Fenêtre du run ({fw['source']}) : départs {_plages(fw['depart'])} "
        f"({nh} h), {vid} ; pointe retenue : {_plages(fw['pointe'])}."
    )
    if mt.get("fenetres"):
        a(
            "- **Méthode en fenêtres horaires** : l'heure h est simulée seule sur [h-1 ; h+1), "
            "réseau vide au départ, la 1re heure (chauffe) est écartée, seule l'heure h est gardée "
            f"(h0 : [0 ; 1) sans chauffe) ; {len(mt['hours'])} runs indépendants assemblés par "
            "`--assemble-windows`. Motif : la simulation continue bloque sous routage figé (sonde "
            "continue 0-10 h, graine 1 : 207 428 véhicules en cours et 23 093 coincés à 10 h, "
            "`results/sim/V1.8_sonde_0_10/cli.log`) ; une journée continue à 3 graines a été tuée "
            "après plus de 2 h sans sortie. Biais : pas de report de file d'une heure à l'autre, "
            "chauffe d'1 h possiblement insuffisante ; voir « Sensibilité à l'état initial »."
        )
    pd_ = mt["provenance_demande"]
    if pd_["statut"] == "verifiee":
        prov_txt = "provenance v2 du run : statut terminé, Parquet du run apparié (out_sha256)" + (
            f", demande identique au fichier cité (sha256/16 `{pd_['trips_run_sha256_16']}`)"
            if pd_["trips_run_sha256_16"]
            else ""
        )
    else:
        prov_txt = (
            f"**provenance du run NON VÉRIFIABLE** ({pd_['motif']}) ; le fichier actuel "
            f"(sha256/16 `{pd_['trips_actuel_sha256_16']}`) n'est PAS prouvé être celui du run"
        )
    a(f"- Demande : {demande_txt(mt)}, {liste_trajets_txt(mt)} ; {prov_txt}.")
    if mt.get("splits_sha256") is None:
        jours_txt = (
            f"{mt['jours_reference']} jours de référence = mardis-jeudis 2025 hors fériés et "
            "vacances zone C"
        )
    else:
        jours_txt = (
            f"{mt['jours_reference']} jours de CALAGE, sous-ensemble des "
            f"{mt['jours_reference_total']} jours de référence (mardis-jeudis 2025 hors fériés et "
            "vacances zone C)"
        )
    a(
        f"- Observé : `data/processed/counts.parquet`, lignes `usable`, {jours_txt} "
        "(`demand_provisional.jours_retenus`, même liste que V1.6) ; moyenne par (station, heure "
        "locale de début)."
    )
    a(
        f"- Jointure : `sensor_edges.usable` seul filtre ; {mt['stations_usable_permanentes']} "
        f"stations permanentes usable, {mt['aretes_usable']} arêtes ; valeur simulée d'une station "
        f"= moyenne simple sur ses arêtes (règle V1.6). Les {mt['stations_multimodales_usable']} stations multimodales usable n'ont "
        "pas d'`iu_ac` ni de série dans `counts.parquet` : absentes de la comparaison. "
        f"Résultat : {mt['station_heures']} station-heures, {mt['stations_jointes']} stations."
    )
    ex = mt.get("stations_exclues_du_score")
    if ex is not None:
        a(
            f"- Exclues du score (fichier de splits) : {ex['bordure']} stations de bordure "
            "(débits imposés en entrée, jamais cibles) et "
            f"{ex['hors_score']} stations des plis `plis_hors_score` (option a d'ADR-008)."
        )
        a(
            f"- Jumelles K3 des tenues notées sorties du calage (ADR-010 point 15) : "
            f"{mt.get('jumelles_tenues_exclues', 0)} stations."
        )
    res = mt.get("reseau")
    if res:
        a(
            f"- Réseau (longueurs, voies : vitesse d'Edie) : `{res['chemin']}` (sha256/16 "
            f"`{res['sha256_16']}`, {_f(mt['n_aretes_reseau'], 0)} arêtes, "
            f"Σ voies {_f(res['somme_voies'], 0)})."
        )
    cap, k3 = mt.get("capteurs"), mt.get("k3")
    if cap:
        k3_txt = (
            f"rôles K3 datés du split courant ({k3['stats_capteurs']}), {k3['paires_k3']} paires K3 "
            f"(`{k3['fichier_paires']}`), aucune paire notée deux fois"
            if k3 and k3.get("verifie")
            else "doublons K3 NON VÉRIFIÉS (pas de fichier de splits)"
        )
        a(f"- Capteurs : `{cap['chemin']}` (sha256/16 `{cap['sha256_16']}`) ; {k3_txt}.")
    sect = mt.get("secteur")
    if sect:
        a(
            f"- **Secteur** : `{sect['fichier']}` ({sect['aretes_secteur']} arêtes, sha256/16 "
            f"`{sect['sha256_16']}`) ; règle des stations « {sect['regle']} » (choisie en "
            f"option, non tranchée : audit R3) : {sect['stations_retenues']} stations notées ; "
            f"toutes arêtes dans le secteur : {sect['stations_toutes_aretes']}, au moins une : "
            f"{sect['stations_au_moins_une_arete']} ; {sect['aretes_retenues_hors_secteur']} "
            "arête(s) des stations retenues hors du secteur (comptées si présentes dans le run)."
        )
    if su != sd:
        diff = ", ".join(
            f"{k} {v:g} (CLAUDE.md {getattr(sd, k):g})"
            for k, v in asdict(su).items()
            if not math.isclose(v, getattr(sd, k))
        )
        a(f"- **Seuils de verdict passés en option** : {diff} ; les autres = CLAUDE.md.")
    a(
        "- Agrégation des graines : métriques sur la moyenne des graines ; IC 95 % (Student, "
        f"n = {len(mt['seeds'])}) sur les métriques calculées graine par graine. "
        "Moins de 10 graines : voir « Écarts et causes probables »."
    )
    a(
        "- **SQV non calculé** : formule, facteur f et seuils non vérifiés dans la source primaire "
        "(Friedrich et al. 2019 inaccessible, `docs/reports/SQV_source_v1.md`).\n"
    )
    a("## Critères du CLAUDE.md (cibles inchangées)\n")
    pg = pointe["p_geh5_moy_graines"]
    if fw["pointe"] != POINTE or _nan(pg):  # pointe partielle ou vide : aucun verdict
        geh_verdict = non_evaluable(fw)
    else:
        geh_verdict = f"{'manqué' if pg < su.geh_calage else 'atteint'} ({etat_split(mt)})"
    if mt.get("go_secteur"):  # ADR-009 : verdicts dans la section GO, ici information seulement
        geh_verdict = "information (moyenne des jours) ; verdict : § Verdict GO / NO-GO"
    n_seuil = mt.get("heures_ecart_somme_sous_seuil", mt["heures_ecart_somme_lt5pct"])
    c_somme = _cible(su.somme_pct, sd.somme_pct, lambda x: f"écart < {_g(x)} %")
    a("| Critère | Cible | Obtenu | Verdict |\n|---|---|---|---|")
    if sect:
        if fw["pointe"] != POINTE or _nan(ecart_pointe):
            s_verdict = non_evaluable(fw)
        else:
            s_verdict = (
                f"{'manqué' if abs(ecart_pointe) >= su.somme_pct else 'atteint'} selon "
                "l'agrégation actuelle (pointe agrégée) ; agrégation à arrêter par ADR (audit B2b)"
            )
        if mt.get("go_secteur"):
            s_verdict = "information (pointe agrégée) ; verdict heure par heure : § Verdict GO"
        a(
            f"| Somme horaire des débits, arcs instrumentés du secteur | {c_somme} | "
            f"{perimetre(mt)}, pointe agrégée : {ecart_txt} ; heures sous le seuil : "
            f"{n_seuil}/{len(hs)} | {s_verdict} |"
        )
    else:
        a(
            f"| Somme horaire des débits, arcs instrumentés du secteur | {c_somme} | secteur non "
            f"choisi ; Paris ({perimetre(mt)} usable), pointe : {ecart_txt} ; "
            f"heures sous le seuil : {n_seuil}/{len(hs)} | non évaluable (secteur) |"
        )
    c_geh = _cible(su.geh_calage, sd.geh_calage, lambda x: f"≥ {_pct_seuil(x)}")
    a(
        f"| GEH < 5, heures-capteurs de pointe, stations de calage | {c_geh} | "
        f"{_pct(pointe['p_geh5_moy_graines'])} sur "
        f"{_plages(fw['pointe']) if fw['pointe'] else 'aucune heure de pointe'} "
        f"({perimetre(mt)} ; {etat_split(mt)}) | {geh_verdict} |"
    )
    c_ten = _cible(su.geh_tenues, sd.geh_tenues, lambda x: f"≥ {_pct_seuil(x)}")
    a(
        f"| GEH < 5, stations et jours tenus à l'écart | {c_ten} | {etat_split(mt)} | non évaluable |"
    )
    nf, nt = e["non_fluide_ok_24h"]
    a(
        "| État de trafic (4 classes d'occupation) | "
        f"{_cible(su.etat, sd.etat, lambda x: f'≥ {_pct_seuil(x)} bien classés')} | "
        f"{_pct(e['exactitude_24h'])} ({nh} h) ; {_pct(e['exactitude_pointe'])} (pointe) ; "
        f"kappa de Cohen {_f(e['kappa_24h'], 3)} ({nh} h) ; non fluides bien classées {nf}/{nt} "
        f"= {_pct(nf / nt if nt else float('nan'))} ; référence naïve « toujours fluide » "
        f"{_pct(e['naive_24h'])} ({nh} h), {_pct(e['naive_pointe'])} (pointe) | "
        f"{etat_verdict(e, fw, su.etat)} |"
    )
    a(
        "| Vitesse moyenne intra-muros 7-21 h | "
        + _cible(su.vitesse_tol, sd.vitesse_tol, lambda x: f"9,6 km/h ± {_pct_seuil(x)}")
        + f" ({_f(lo, 2)}-{_f(hi, 2)}) | "
        f"{_f(vi, 2)} km/h calculée sur les heures {vit_txt} (graines {vit_gr_txt}), arêtes "
        f"instrumentées hors périphérique ; en complément {_f(va, 2)} tout réseau (avec "
        f"périphérique) | {v_ok} |"
    )
    a("| JO 2024 reproduits par l'évaporation | −18 % ± 5 pts | hors V1 | non évalué |")
    a("| Gain du meilleur plan | conservé (...) | hors V1 | non évalué |\n")
    a(f"## GEH et bandes TAG par tranche horaire ({perimetre(mt)} ; {etat_split(mt)})\n")
    a(
        "| Tranche | station-heures | stations | GEH < 5 (moy. graines) | GEH < 5 par graine "
        "(IC 95 %) | GEH médian | TAG (moy. graines) | TAG par graine (IC 95 %) | Σ M / Σ C |"
    )
    a("|---|---|---|---|---|---|---|---|---|")
    for r in gt:
        if r["n_station_heures"] == 0:
            nom = r["tranche"]
            a(f"| {nom} (aucune heure dans la fenêtre) | 0 | 0 |" + " — |" * 6)
            continue
        nom = r["tranche"]
        if nom in TRANCHES:
            hrs = [h for h in TRANCHES[nom] if h in fw["depart"]]
            if hrs != list(TRANCHES[nom]):
                nom = f"{nom} (heures du run : {_plages(hrs)})"
        a(
            f"| {nom} | {r['n_station_heures']} | {r['n_stations']} | "
            f"{_pct(r['p_geh5_moy_graines'])} | {_pct(r['p_geh5_par_graine'])} ± "
            f"{_f(100 * r['p_geh5_ic95'], 2)} | {_f(r['geh_median'])} | "
            f"{_pct(r['p_tag_moy_graines'])} | {_pct(r['p_tag_par_graine'])} ± "
            f"{_f(100 * r['p_tag_ic95'], 2)} | {_f(r['m_sur_c'], 3)} |"
        )
    sep = (
        "**non séparé**"
        if mt.get("splits_sha256") is None
        else "jours et stations de calage seulement ; retenus non évalués ici"
    )
    a(
        f"\nCalage / retenus : {sep} ({etat_split(mt)}). Les 7 h et 16 h ne sont dans aucune "
        "tranche de la consigne : rapportées à part.\n"
    )
    a(f"Bandes TAG M3.1, {nh} h, par classe de débit observé :\n")
    a("| Débit observé (véh/h) | Tolérance | station-heures | dans la bande |\n|---|---|---|---|")
    tol = {"< 700": "± 100", "700-2 700": "± 15 %", "> 2 700": "± 400"}
    for r in tb:
        a(f"| {r['bande']} | {tol[r['bande']]} | {r['n']} | {_pct(r['p_ok'])} |")
    a(
        "\n## Somme horaire sur les stations instrumentées ("
        + (f"{perimetre(mt)}" if sect else "Paris, pas le secteur")
        + ")\n"
    )
    a(
        "| Heure | stations | Σ observé | Σ simulé (moy.) | min-max graines | écart | GEH de la somme |"
    )
    a("|---|---|---|---|---|---|---|")
    for r in hs.iter_rows(named=True):
        a(
            f"| {r['hour']} | {r['n']} | {_f(r['c'], 0)} | {_f(r['m'], 0)} | "
            f"{_f(r['m_min'], 0)}-{_f(r['m_max'], 0)} | {_f(r['ecart_pct'])} % | "
            f"{_f(r['geh_somme'])} |"
        )
    a(
        f"\nPointe agrégée ({len(fw['pointe'])} heure(s) : {_plages(fw['pointe'])}) : Σ observé "
        f"{_f(sp['c'], 0)}, Σ simulé {_f(sp['m'], 0)}, écart {_f(ecart_pointe)} %. Chaque ligne "
        "du tableau ci-dessus est une heure seule (par exemple la ligne 8 = heure 8-9 h "
        "seulement) ; l'écart de pointe du tableau des critères est celui de la pointe agrégée.\n"
    )
    a("## États de trafic (occupation de boucle virtuelle, colonne `occupancy`)\n")
    a(
        f"{nh} h, {e['n_24h']} station-heures, exactitude {_pct(e['exactitude_24h'])} "
        f"(par graine : {', '.join(_pct(x) for x in e['exactitude_par_graine'])}) :\n"
    )
    a(_mat_md(mat))
    a(f"\nPointe, {e['n_pointe']} station-heures, exactitude {_pct(e['exactitude_pointe'])} :\n")
    a(_mat_md(mat_p))
    nfp, ntp = e["non_fluide_ok_pointe"]
    sk = e["sans_occupation_observee"]
    a(
        f"\n**Lecture.** Kappa de Cohen : {_f(e['kappa_24h'], 3)} ({nh} h), "
        f"{_f(e['kappa_pointe'], 3)} (pointe). Station-heures observées non fluides bien classées : "
        f"{nf}/{nt} = {_pct(nf / nt if nt else float('nan'))} ({nh} h), {nfp}/{ntp} = "
        f"{_pct(nfp / ntp if ntp else float('nan'))} (pointe). Référence naïve « toujours "
        f"fluide » (classe observée majoritaire) : {_pct(e['naive_24h'])} ({nh} h), "
        f"{_pct(e['naive_pointe'])} (pointe), contre {_pct(e['exactitude_24h'])} et "
        f"{_pct(e['exactitude_pointe'])} pour le simulé : l'exactitude brute ne mesure ici que "
        "la prépondérance de la classe fluide. Verdict : " + etat_verdict(e, fw, su.etat) + ".\n"
    )
    a(
        "**Réserve sur l'observé.** La classe observée est celle de l'occupation MOYENNE sur les "
        f"{mt['jours_reference']} jours {'de référence' if mt.get('splits_sha256') is None else 'de calage'} : une station saturée certains jours et "
        "fluide les autres tombe dans une classe moyenne ; la moyenne écrase les jours saturés et "
        "sous-représente les classes saturé et bloqué.\n"
    )
    a(
        f"**Station-heures sans occupation observée** : {mt['station_heures']} station-heures "
        f"jointes, {e['n_24h']} avec une occupation observée ; les {sk['station_heures']} autres "
        f"({sk['stations']} stations) n'ont aucune valeur de `k` non nulle sur les jours de "
        "référence (la station publie le débit `q` sans le taux d'occupation dans "
        "`counts.parquet`). Elles comptent pour le GEH et les sommes, pas pour les états.\n"
    )
    a(
        f"\n**Plafond {_f(e['plafond'], 2)}.** L'occupation de boucle simulée est uniforme sur "
        f"l'arête et vaut au plus {_f(mt['occ_eff_length_m'], 1)} / {_f(mt['jam_spacing_m'], 1)} "
        f"= {_f(e['plafond'], 3)} pour une arête pleine (longueur effective / "
        f"espacement à l'arrêt, `params_v1.json`) ; maximum observé dans ce run : "
        f"{_f(e['occ_sim_max'], 3)} : {e['au_dessus_plafond']['aretes_heures']} arêtes-heures sur "
        f"{e['au_dessus_plafond']['aretes_heures_total']} ({e['au_dessus_plafond']['aretes']} "
        f"arêtes, dont {e['au_dessus_plafond']['aretes_capteurs']} instrumentées) dépassent "
        f"{_f(e['plafond'], 3)}, toutes avec débordement (`overflow_veh_s` > 0 : "
        f"{_pct(e['au_dessus_plafond']['part_avec_debordement'])}) ; cause probable, non vérifiée "
        "dans le moteur : véhicules hors stock comptés sur l'arête (à confirmer par sim-engineer). "
        "La classe « bloqué » (> 50 %) n'est donc atteignable par le simulé que sur "
        f"]0,50 ; {_f(e['plafond'], 2)}] ; les observations au-dessus de {_f(e['plafond'], 2)} (moyennes station-heure : "
        f"{_pct(e['p_obs_au_dessus_plafond'])} ; > 50 % : {_pct(e['p_obs_bloque'])}) sont "
        "hors d'atteinte du moteur. Colonne `etat_trafic` de la Ville non utilisée.\n"
    )
    a(
        f"## Vitesse moyenne, heures {vit_txt} (critère 7-21 h) (Edie : véh-km sortis / véh-h "
        "présents)\n"
    )
    if not vs["evaluable"]:
        a(
            "- **Critère non évaluable sur cette fenêtre** : le critère porte sur 7-21 h, le run "
            f"couvre {_plages(fw['depart'])} (vitesse calculée sur {vit_txt}, vidange exclue). "
            "Les valeurs ci-dessous sont celles de la fenêtre réelle, jamais comparées à la "
            "cible.\n"
        )
    vh, vh_ic = vs["moteur_speed_kmh_harmonique"]
    a(
        "- **Définition retenue pour le critère** : intra-muros hors périphérique, sur les axes "
        "instrumentés. Raison : la cible 9,6 km/h et le profil horaire de la Ville sont publiés "
        "pour l'intra-muros sur les 210 km d'axes instrumentés, le périphérique étant rapporté à "
        "part (Bilan 2025 circulation, `docs/CALAGE_RESEARCH.md` l. 32-51). Valeur : "
        f"**{_f(vi, 2)} km/h**, IC 95 % ± {_f(vi_ic, 2)} (graines : "
        f"{', '.join(_f(x, 2) for x in vit_graines)}"
        f" ; {vs['aretes_instrumentees_hors_peripherique']} arêtes `sensor_edges.usable` de "
        f"stations permanentes hors périphérique). Verdict : {v_ok}. Pondération de la Ville "
        "(véh-km par km orienté) non reproduite exactement : Edie = Σ véh-km / Σ véh-h."
    )
    a(
        f"- Complément, tout le réseau simulé avec périphérique ({_f(mt['n_aretes_reseau'], 0)} "
        f"arêtes) : {_f(va, 2)} km/h, "
        f"IC 95 % ± {_f(va_ic, 2)} (graines : "
        f"{', '.join(_f(x, 2) for x in vs['tout_reseau_par_graine'])})."
    )
    a(
        f"- Complément, tout le réseau hors périphérique : {_f(vn, 2)} km/h, IC 95 % ± "
        f"{_f(vn_ic, 2)} (graines : "
        f"{', '.join(_f(x, 2) for x in vs['hors_peripherique_par_graine'])})."
    )
    a(
        f"- Vitesse du moteur (`speed_kmh`, moyenne harmonique pondérée par les véh-km, tout le "
        f"réseau) : {_f(vh, 2)} km/h, IC 95 % ± {_f(vh_ic, 2)}, soit environ "
        f"{_f(vh / va, 1)} fois la vitesse d'Edie. Explication probable, non vérifiée dans le "
        "moteur : `speed_kmh` ne porte que sur les véhicules SORTIS de l'arête, alors qu'Edie "
        "compte aussi le temps des véhicules encore en route ou coincés en fin de fenêtre"
        + (
            f" ({_f(fen['en_cours_7_20'][0], 0)}-{_f(fen['en_cours_7_20'][1], 0)} véhicules en "
            f"route en fin de fenêtre, heures {vit_txt})"
            if fen and fen["en_cours_7_20"]
            else ""
        )
        + ". Edie est retenue (temps passé par tous les véhicules présents).\n"
    )
    fh = mt["fhwa_informatif"]
    a(f"## Enveloppes FHWA (INFORMATIF, {etat_split(mt)})\n")
    jr = (
        "sur TOUS les jours de référence (pas de jours de calage)"
        if mt.get("splits_sha256") is None
        else "sur les jours de calage seulement"
    )
    a(
        f"σ = écart-type jour à jour observé par station-heure {jr}. {fh['n']} station-heures : simulé dans ± 1 σ : "
        f"{_pct(fh['p_1sigma'])} (cible skill 2/3), dans ± 1,96 σ : {_pct(fh['p_196sigma'])} "
        "(cible 95 %). "
        + (
            "Non comparable aux cibles tant que le split n'existe pas.\n"
            if mt.get("splits_sha256") is None
            else "Informatif : les critères sur jours retenus ne sont pas évalués ici.\n"
        )
    )
    a(
        f"## Sensibilité à l'état initial (heures {_plages(mt['sensibilite_heures'])}, mêmes "
        "stations)\n"
    )
    a(
        "| Run | graines | station-heures | GEH < 5 | TAG | Σ M / Σ C | états bien classés | "
        "vitesse d'Edie (mêmes heures) |\n|---|---|---|---|---|---|---|---|"
    )
    for r in mt.get("sensibilite_etat_initial_7_9h", []):
        a(
            f"| {r['run']} (`{r['chemin']}`) | {r['seeds']} | {r['n']} | {_pct(r['p_geh5'])} | "
            f"{_pct(r['p_tag'])} | {_f(r['m_sur_c'], 3)} | {_pct(r['exactitude'])} | "
            f"{_f(r['v_kmh'], 2)} km/h |"
        )
    a("")
    a("## Figures\n")
    for k, p in figs.items():
        a(f"- {k} : `{p.relative_to(ROOT).as_posix()}`")
    a("\n## Écarts et causes probables\n")
    a(causes(mt, ecart_pointe, vi))
    a("\n## Annexe : commande et journal du run\n")
    for name in ("cmd.txt", "cli.log"):
        f = run.parent / name
        if f.exists():
            a(f"`{name}` :\n\n```\n{f.read_text(encoding='utf-8').strip()}\n```\n")
        else:
            a(f"`{name}` : absent.\n")
    return "\n".join(L) + "\n"


def cause6_txt(ent: dict) -> str:
    """Cause 6 d'après les entrées citées par le run (V-B3) : feux et paramètres réels."""
    if ent.get("feux"):
        labs = ", ".join(f"{lab} : {n}" for lab, n in (ent.get("feux_labels") or []))
        feux = (
            f"Feux : plans externes `{ent['feux']}` (`{ent.get('feux_label')}` ; nœuds par "
            f"étiquette : {labs}) ; les autres feux du réseau simulé restent `reconstructed`"
        )
    else:
        feux = "Feux `reconstructed`** (Webster par classe de voie)"
        return f"6. **{feux} et " + (
            f"paramètres `{ent['params']}` cités par le run."
            if ent.get("params") and ent.get("params_fixture") is False
            else "paramètres moteur issus d'une fixture de test (`params_v1.json`), certains "
            "non validés par PM."
        )
    par = (
        f"paramètres `{ent['params']}` cités par le run"
        if ent.get("params") and ent.get("params_fixture") is False
        else "paramètres d'une fixture de test (`params_v1.json`), certains non validés par PM"
    )
    return f"6. **Feux et paramètres** : {feux} ; {par}."


def causes(mt, ecart_pointe, va) -> str:
    """Causes PROBABLES (non diagnostiquées) ; aucune conclusion, aucune cible modifiée."""
    e = mt["etats"]
    vs = mt["vitesse_7_21"]
    fw = mt["fenetre"]
    vit_c = (
        "7-21 h (critère)"
        if vs["evaluable"]
        else f"sur les heures {_plages(vs['heures'])} (critère 7-21 h non évaluable)"
    )
    gp = next(r for r in mt["geh"] if r["tranche"].startswith("pointe ("))
    fen = mt.get("fenetres_journal")
    rout = ""
    if fen:
        lo, hi = fen["routage_s_normal"]
        an = ", ".join(f"h{h:02d} : {_f(v, 0)} s" for h, v in fen["routage_anomalies"])
        rout = f" ; temps mur « demande+routage » de {_f(lo, 1)} à {_f(hi, 1)} s par fenêtre" + (
            f", sauf anomalies {an} (pause probable de l'horloge, veille du PC, non vérifiée)"
            if an
            else ""
        )
    fen_txt = (
        f"{len(fw['depart'])} fenêtres à {len(mt['seeds'])} graines"
        if mt.get("fenetres") and fw["complete_24h"]
        else f"{len(mt['seeds'])} graines, fenêtre de départs {_plages(fw['depart'])}"
    )
    x = [
        (
            f"1. **Demande provisoire non calée** (un seul facteur d'échelle "
            f"{facteur_txt(mt)}, corrélation r = {_fact(mt['demande']['r'], 2)} "
            f"entre charges affectées et comptages journaliers sur "
            f"{_fact(mt['demande']['n_stations'], 0)} stations, lus dans {'les stats de la demande' if mt['demande']['lie_au_run'] else NON_LIE}). La structure spatiale des charges n'est pas portée "
            f"par l'a priori : c'est la cause attendue d'un GEH < 5 de pointe à "
            f"{_pct(gp['p_geh5_moy_graines'])} (sur la moyenne des jours"
            + (
                f", information ; GEH du verdict, par jour : "
                f"{_pct(mt['go_secteur']['geh_par_jour']['valeur'])}, § Verdict"
                if mt.get("go_secteur")
                else ""
            )
            + f") ; Σ M / Σ C de pointe = {_f(gp['m_sur_c'], 3)}."
        ),
        (
            f"2. **{cause2_titre(mt)}** ({moteur_txt(mt)}"
            f"{cause2_porte(mt)}). {cause2_effet(mt)}"
            f"occupations au "
            f"plafond en amont ; vitesse {vit_c} = {_f(va, 2)} km/h. Non diagnostiqué."
        ),
        (
            f"3. **Plafond d'occupation {_f(e['plafond'], 2)}** ({_f(mt['occ_eff_length_m'], 1)} / "
            f"{_f(mt['jam_spacing_m'], 1)}) : la classe « bloqué » n'est atteignable que "
            f"sur ]0,50 ; {_f(e['plafond'], 2)}] ; {_pct(e['p_obs_au_dessus_plafond'])} des "
            f"station-heures observées dépassent {_f(e['plafond'], 2)}. Occupation simulée uniforme sur l'arête (pas de position de boucle)."
        ),
        (
            "4. **Correspondance station-arêtes** : valeur simulée = moyenne simple des arêtes de la "
            "chaîne usable (règle V1.6) ; une chaîne qui traverse un carrefour mélange des débits "
            "d'arêtes différentes. "
            f"{mt['aretes_partagees']} arêtes sont partagées par plusieurs stations usable : "
            "chaque station reçoit la même valeur simulée (jamais de somme par arête)."
        ),
        (
            "5. **Demande voiture seule** (trafic total : MOBPRO TRANS=5 × "
            f"{facteur_txt(mt)}) : 2RM, "
            "utilitaires, taxis, bus, PL et transit absents ; seul le facteur d'échelle les "
            "absorbe en volume, pas en structure ni en profil."
        ),
        cause6_txt(mt.get("run_entrees") or {}),
        (
            f"7. **Réplications** : {len(mt['seeds'])} graines (consigne ≥ 3) ; "
            + (
                "≥ 10 graines lancées"
                if len(mt["seeds"]) >= 10
                else f"{10 - len(mt['seeds'])} graine(s) manquante(s) pour 10"
            )
            + f" ({fen_txt}{rout}) ; {liste_trajets_txt(mt)}."
        ),
        (
            "8. **Pas de split** : tous les jours de référence et toutes les stations sont mêlés ; "
            "les critères « retenus » et les enveloppes FHWA ne sont pas évaluables."
            if mt.get("splits_sha256") is None
            else "8. **Split présent** (SHA-256 "
            f"{mt['splits_sha256'][:16]}) : jours et stations de calage seulement ; les critères "
            "« retenus » ne sont pas évalués dans ce rapport."
        ),
        *(
            [
                (
                    "9. **Fenêtres horaires** : chaque heure part d'un réseau vide avec 1 h de "
                    "chauffe ; les files qui se forment sur plusieurs heures ne sont pas "
                    "représentées et le moteur reste en gridlock partiel en fin de fenêtre. La "
                    "sensibilité 7-9 h (colonne Σ M / Σ C et avertissement en tête) montre que "
                    "les chiffres de ce rapport dépendent fortement de ce choix."
                )
            ]
            if mt.get("fenetres") and fw["complete_24h"]
            else []
        ),
        (
            f"Ce qui a été essayé : rien (pas de calage à ce jalon, consigne V1.8). Écart de la somme "
            f"de pointe : {_f(ecart_pointe)} %."
        ),
    ]
    return "\n".join(x) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", type=Path, default=RUN)
    ap.add_argument("--report", type=Path, default=OUT_DIR / "report.md")
    ap.add_argument("--force", action="store_true", help="écrase le rapport cible")
    ap.add_argument(
        "--assemble-windows",
        type=Path,
        help="dossier de fenêtres hNN : assemble puis l'utilise comme --run",
    )
    ap.add_argument(
        "--sens",
        nargs=2,
        action="append",
        default=[],
        metavar=("LABEL", "RUN"),
        help="run de sensibilité (heures 7-9), répétable",
    )
    ap.add_argument("--network", type=Path, help=f"réseau (défaut {NETWORK.name})")
    ap.add_argument("--sensors", type=Path, help=f"capteurs (défaut {SENSORS.name})")
    ap.add_argument("--demande", type=Path, help=f"trajets du run (défaut {TRIPS.name})")
    ap.add_argument("--demande-stats", type=Path, help="stats de --demande (obligatoires avec)")
    ap.add_argument("--k3-paires", type=Path, help=f"paires K3 (défaut {K3_PAIRES.name})")
    ap.add_argument(
        "--secteur-aretes", type=Path, help="arêtes du secteur (Parquet, colonne edge_id)"
    )
    ap.add_argument(
        "--secteur-stations",
        choices=SECTEUR_REGLES,
        help="obligatoire avec --secteur-aretes : toutes les arêtes usable de la station dans le "
        "secteur, ou au moins une (choix non tranché : audit R3)",
    )
    d = SEUILS_CLAUDE
    ap.add_argument("--seuil-geh-calage", type=float, default=d.geh_calage)
    ap.add_argument("--seuil-geh-tenues", type=float, default=d.geh_tenues)
    ap.add_argument("--seuil-somme-pct", type=float, default=d.somme_pct)
    ap.add_argument("--seuil-etat", type=float, default=d.etat)
    ap.add_argument("--vitesse-tol", type=float, default=d.vitesse_tol)
    g0 = GoOptions()
    ap.add_argument(
        "--go-secteur",
        action="store_true",
        help="verdict GO / NO-GO du secteur (ADR-009 ; définitions : pipeline.go_secteur)",
    )
    ap.add_argument("--go-seuil-somme-pct", type=float, default=g0.seuil_somme_pct)
    ap.add_argument("--go-seuil-geh", type=float, default=g0.seuil_geh)
    ap.add_argument("--go-series-attendues", type=int, default=g0.series_attendues)
    ap.add_argument("--go-bordure", type=Path, help="défaut : fichier cité par le run")
    ap.add_argument("--go-aretes-simulees", type=Path, help="défaut : fichier cité par le run")
    a = ap.parse_args(argv)
    go = (
        GoOptions(
            seuil_somme_pct=a.go_seuil_somme_pct,
            seuil_geh=a.go_seuil_geh,
            series_attendues=a.go_series_attendues,
            bordure=a.go_bordure.resolve() if a.go_bordure else None,
            aretes_simulees=a.go_aretes_simulees.resolve() if a.go_aretes_simulees else None,
        )
        if a.go_secteur
        else None
    )
    if (a.secteur_aretes is None) != (a.secteur_stations is None):
        ap.error("--secteur-aretes et --secteur-stations vont ensemble")
    seuils = Seuils(
        geh_calage=a.seuil_geh_calage,
        geh_tenues=a.seuil_geh_tenues,
        somme_pct=a.seuil_somme_pct,
        etat=a.seuil_etat,
        vitesse_tol=a.vitesse_tol,
    )
    if (a.demande is None) != (a.demande_stats is None):
        ap.error("--demande et --demande-stats vont ensemble")
    run = assemble_windows(a.assemble_windows.resolve()) if a.assemble_windows else a.run
    sens = [(lab, Path(r).resolve()) for lab, r in a.sens]
    build(
        run.resolve(),
        a.report.resolve(),
        force=a.force,
        sens=sens,
        network=a.network.resolve() if a.network else None,
        sensors_path=a.sensors.resolve() if a.sensors else None,
        k3_paires=a.k3_paires.resolve() if a.k3_paires else None,
        secteur=a.secteur_aretes.resolve() if a.secteur_aretes else None,
        secteur_regle=a.secteur_stations,
        seuils=seuils,
        go=go,
        demande=a.demande.resolve() if a.demande else None,
        demande_stats=a.demande_stats.resolve() if a.demande_stats else None,
    )


if __name__ == "__main__":
    main()
