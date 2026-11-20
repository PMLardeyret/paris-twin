"""Proposition de splits du calage (jours et plis de stations), PM recopie lui-même.

Usage (depuis pipeline/) :
    uv run python ../tools/make_splits.py [--out ../results/split_proposal/splits_proposal.json]
                                          [--seed 20261120] [--proc ../data/processed]

Règles (sources) :
- année 2025, mardi-jeudi hors fériés et vacances scolaires zone C : CLAUDE.md « Décisions
  figées » ; liste reprise telle quelle de `pipeline.demand_provisional.jours_retenus`
  (lecture seule, aucune copie de la règle ici) ;
- trois lots de jours disjoints calage 60 % / validation 20 % / réserve 20 % : CLAUDE.md,
  docs/ROADMAP.md tâche 0f, docs/PROGRAMME.md 2.5 ;
- stations en 10 plis : docs/ROADMAP.md tâche 0f, docs/CALAGE_RESEARCH.md étape 0 ;
- stations = stations permanentes `usable` de data/processed/sensor_edges.parquet (seule colonne
  à utiliser en aval, docs/reports/V1.3_matching_v1.md) ; une station = un `iu_ac`.

Stratification (choix de travail, justifiés ici) :
- jours : strate = jour de semaine (mardi / mercredi / jeudi), pour que chaque lot ait la même
  composition hebdomadaire ; dans chaque strate, jours triés par date puis découpés en blocs
  consécutifs de 5 (5 = 3 + 1 + 1, le rapport 60/20/20) ; chaque bloc reçoit une permutation
  tirée de (C, C, C, V, R). Un bloc couvre 5 semaines consécutives au plus hors vacances, ce qui
  tient l'équilibre saisonnier (mois) sans créer de strates mois x jour de 2-4 jours. Les jours
  hors blocs complets reçoivent, au hasard, les étiquettes manquantes pour atteindre les cibles
  globales (arrondi au plus proche de 60 % et 20 %, réserve = reste).
- stations (v2, après refus du validator, docs/reports/V1.6-ctrl_validation_v1.md B5) : les plis
  sont tirés par GROUPES de stations liées, jamais station par station. Deux stations usables
  sont liées si (a) elles portent une même arête du simulateur (`edge_id`), (b) elles portent
  des arêtes inverses (u, v) / (v, u) (sens opposés d'un même axe), ou (c) deux de leurs milieux
  d'arête (point à mi-longueur de `network_paris.geom_xy`, Lambert 93) sont à 200 m ou moins
  (seuil 200 m : décision PM F3, 2026-11-20 ; v2 : 100 m, seuil choisi par l'agent, pas par le validator,
  qui avait relevé la fuite spatiale sans fixer de seuil, B5). Groupe = composante connexe du graphe des liens. Sans cela, une
  station tenue à l'écart reçoit le même débit simulé qu'une station de calage voisine et le GEH
  « hors échantillon » mesure une interpolation.
- strate = quartile du débit horaire moyen (heures `usable`, jours retenus), car la tolérance du
  GEH dépend du niveau de débit (docs/BRIEF.md, doctrine 5) ; seuils = quartiles empiriques,
  aucun seuil fixé à la main ; stations sans débit mesuré = strate à part. USAGE DES QUARTILES :
  équilibrage de la composition des plis seulement, jamais cible ni critère ; ils sont calculés
  sur les 103 jours (validation et réserve comprises), ce qui n'influe sur aucune métrique.
- affectation gloutonne : groupes en ordre aléatoire puis triés par taille décroissante (tri
  stable) ; chaque groupe va au pli qui minimise (taille du pli après ajout, effectif déjà présent
  dans les strates de ses stations), égalités départagées au hasard.
- plis tenus à l'écart (décision PM G7, 2026-11-20) : 2 plis sur 10, tirés sans remise par
  `np.random.default_rng(SEED_ECART).choice(10, 2, replace=False) + 1`, triés ; la graine du tirage
  (`--seed-ecart`, indépendante de la graine des plis) est consignée dans le JSON et le DEC-log.
  Le tirage ne regarde aucun résultat ni aucune statistique des plis.

Ne lit jamais data/splits.json ; refuse d'écrire sous data/. Sortie déterministe (aucun
horodatage) : deux exécutions avec la même graine et les mêmes entrées donnent un fichier
identique octet pour octet.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import polars as pl
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from shapely.geometry import LineString

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from pipeline.demand_provisional import jours_retenus

PROC = ROOT / "data" / "processed"
OUT = ROOT / "results" / "split_proposal" / "splits_proposal.json"
SEED = 20261120  # choix de travail : date de la tâche
SEED_ECART = (
    20261121  # tirage des plis tenus à l'écart (G7) : graine arbitraire, sans signification
)
N_ECART = 2  # décision PM G7 : 2 plis sur 10 tenus à l'écart
ANNEE = 2025  # CLAUDE.md : année de calage
PARTS = {"calage": 0.6, "validation": 0.2, "reserve": 0.2}  # CLAUDE.md, ROADMAP 0f
BLOC = ("calage", "calage", "calage", "validation", "reserve")  # 60/20/20 en 5 jours
N_PLIS = 10  # ROADMAP 0f
N_QUANTILES = 4  # choix de travail : quartiles de débit
RAYON_M = 200.0  # voisinage spatial : décision PM F3 (2026-11-20) ; v2 : 100 m, choix de l'agent
JOURS_EXCLUS = (dt.date(2025, 5, 15),)  # décision PM F3 : aucune donnée `usable` ce jour-là
LIENS = ("meme_arete", "sens_opposes", "voisines_200m")
REGLE_GROUPES = (
    "composantes connexes des liens : même edge_id, arêtes inverses (u,v)/(v,u), "
    "milieux d'arête à <= 200 m ; un groupe entier dans un seul pli"
)
USAGE_QUARTILES = "équilibrage de la composition des plis seulement, jamais cible ni critère"
JOURS_SEMAINE = {1: "mardi", 2: "mercredi", 3: "jeudi"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cibles(n: int) -> dict[str, int]:
    """Effectifs cibles : arrondi au plus proche (0,5 vers le haut), réserve = reste."""
    n_cal = int(np.floor(PARTS["calage"] * n + 0.5))
    n_val = int(np.floor(PARTS["validation"] * n + 0.5))
    return {"calage": n_cal, "validation": n_val, "reserve": n - n_cal - n_val}


def split_jours(jours: list[dt.date], rng: np.random.Generator) -> dict[dt.date, str]:
    """Lot de chaque jour : blocs chronologiques de 5 par jour de semaine, puis reliquat."""
    lot: dict[dt.date, str] = {}
    reliquat: list[dt.date] = []
    for wd in sorted({d.weekday() for d in jours}):
        strate = sorted(d for d in jours if d.weekday() == wd)
        k = len(strate) // len(BLOC)
        for b in range(k):
            perm = rng.permutation(len(BLOC))
            for d, i in zip(strate[b * len(BLOC) : (b + 1) * len(BLOC)], perm, strict=True):
                lot[d] = BLOC[i]
        reliquat += strate[k * len(BLOC) :]
    deja = Counter(lot.values())
    manque = [name for name, n in cibles(len(jours)).items() for _ in range(n - deja[name])]
    if len(manque) != len(reliquat):
        raise ValueError("cibles incohérentes avec le reliquat")
    for d, i in zip(sorted(reliquat), rng.permutation(len(manque)), strict=True):
        lot[d] = manque[i]
    return lot


def stations_usables(proc: Path) -> list[int]:
    return sorted(aretes_stations(proc)["iu_ac"].unique().to_list())


def aretes_stations(proc: Path) -> pl.DataFrame:
    """Lignes (iu_ac, edge_id) des stations permanentes `usable`."""
    se = pl.read_parquet(proc / "sensor_edges.parquet")
    perm = se.filter(pl.col("kind") == "permanent")
    mixte = perm.group_by("iu_ac").agg(pl.col("usable").n_unique()).filter(pl.col("usable") > 1)
    if mixte.height:
        raise ValueError(f"{mixte.height} stations à `usable` non constant")
    use = perm.filter(pl.col("usable") & pl.col("iu_ac").is_not_null())
    # une série dupliquée = une seule mesure (CLAUDE.md) : deux stations usables du même groupe
    # de séries identiques fuiraient d'un pli à l'autre.
    groupes = use.unique("iu_ac").group_by("q_group").len().filter(pl.col("len") > 1)
    if groupes.filter(pl.col("q_group").is_not_null()).height:
        raise ValueError("stations usables partageant une même série (q_group)")
    return use.select(pl.col("iu_ac").cast(pl.Int64), pl.col("edge_id").cast(pl.Int64))


def _paires(groupes) -> set[tuple[int, int]]:
    out = set()
    for a_set, b_set in groupes:
        for a in a_set:
            for b in b_set:
                if a != b:
                    out.add((min(a, b), max(a, b)))
    return out


def liens(proc: Path, aretes: pl.DataFrame) -> dict[str, set[tuple[int, int]]]:
    """Paires (a < b) de stations liées, par type de lien (voir l'en-tête)."""
    net = pl.read_parquet(proc / "network_paris.parquet", columns=["edge_id", "u", "v", "geom_xy"])
    net = net.with_columns(pl.col("edge_id").cast(pl.Int64))
    t = aretes.filter(pl.col("edge_id").is_not_null()).join(net, on="edge_id", how="left")
    if t["u"].null_count():
        raise ValueError("arête de station absente de network_paris.parquet")
    par_arete: dict[int, set[int]] = {}
    par_uv: dict[tuple[int, int], set[int]] = {}
    for s, e, u, v in t.select("iu_ac", "edge_id", "u", "v").iter_rows():
        par_arete.setdefault(e, set()).add(s)
        par_uv.setdefault((u, v), set()).add(s)
    meme = _paires((g, g) for g in par_arete.values())
    inv = _paires((g, par_uv[(v, u)]) for (u, v), g in par_uv.items() if (v, u) in par_uv)
    geo = {e: g for e, g in zip(net["edge_id"], net["geom_xy"], strict=True)}
    lignes = t.unique(["iu_ac", "edge_id"]).sort("iu_ac", "edge_id")
    pts = np.array(
        [
            LineString(json.loads(geo[e])).interpolate(0.5, normalized=True).coords[0]
            for e in lignes["edge_id"]
        ]
    )
    own = lignes["iu_ac"].to_numpy()
    proches = cKDTree(pts).query_pairs(RAYON_M, output_type="ndarray")
    voisins = {
        (int(min(own[i], own[j])), int(max(own[i], own[j]))) for i, j in proches if own[i] != own[j]
    }
    return {"meme_arete": meme, "sens_opposes": inv, "voisines_200m": voisins}


def groupes(stations: list[int], lks: dict[str, set[tuple[int, int]]]) -> dict[int, int]:
    """Groupe de chaque station = composante connexe ; identifiant = plus petit iu_ac."""
    idx = {s: i for i, s in enumerate(stations)}
    p = np.array(sorted(set().union(*lks.values())), dtype=np.int64).reshape(-1, 2)
    n = len(stations)
    rows = np.array([idx[a] for a in p[:, 0]], dtype=np.int64)
    cols = np.array([idx[b] for b in p[:, 1]], dtype=np.int64)
    m = coo_matrix((np.ones(len(p)), (rows, cols)), shape=(n, n))
    _, lab = connected_components(m, directed=False)
    rep: dict[int, int] = {}
    for s in stations:
        rep.setdefault(int(lab[idx[s]]), s)
    return {s: rep[int(lab[idx[s]])] for s in stations}


def fuite(pli: dict[int, int], lks: dict[str, set[tuple[int, int]]]) -> dict[str, int]:
    """Paires liées dans deux plis différents, et stations ayant un voisin <= 200 m hors pli."""
    out = {}
    for k, ps in lks.items():
        out[f"{k}_paires"] = len(ps)
        out[f"{k}_hors_pli"] = sum(pli[a] != pli[b] for a, b in ps)
    hors = {s for a, b in lks["voisines_200m"] if pli[a] != pli[b] for s in (a, b)}
    out["stations_voisin_200m_hors_pli"] = len(hors)
    return out


def debit_moyen(proc: Path, stations: list[int], jours: list[dt.date]) -> pl.DataFrame:
    """Débit horaire moyen (veh/h) par station, heures `usable`, jours retenus."""
    return (
        pl.scan_parquet(proc / "counts.parquet")
        .filter(
            pl.col("usable")
            & pl.col("q").is_not_null()
            & pl.col("iu_ac").is_in(stations)
            & pl.col("t_start_local").dt.date().is_in(jours)
        )
        .group_by("iu_ac")
        .agg(q_moy=pl.col("q").mean())
        .collect()
    )


def jours_sans_donnee(proc: Path, stations: list[int], jours: list[dt.date]) -> list[dt.date]:
    vus = (
        pl.scan_parquet(proc / "counts.parquet")
        .filter(pl.col("usable") & pl.col("q").is_not_null() & pl.col("iu_ac").is_in(stations))
        .select(d=pl.col("t_start_local").dt.date())
        .unique()
        .collect()["d"]
        .to_list()
    )
    return sorted(set(jours) - set(vus))


def strates_stations(stations: list[int], q: dict[int, float]) -> tuple[dict[int, str], list]:
    vals = np.array([q[s] for s in stations if s in q])
    seuils = np.quantile(vals, np.arange(1, N_QUANTILES) / N_QUANTILES).tolist()
    out = {}
    for s in stations:
        if s not in q:
            out[s] = "sans_debit"
        else:
            out[s] = f"Q{int(np.searchsorted(seuils, q[s], side='right')) + 1}"
    return out, seuils


def plis_ecart(seed_ecart: int) -> list[int]:
    """N_ECART plis tirés sans remise parmi 1..N_PLIS, graine propre, triés (décision PM G7)."""
    r = np.random.default_rng(seed_ecart)
    return sorted(int(k) + 1 for k in r.choice(N_PLIS, size=N_ECART, replace=False))


def split_stations(
    strate: dict[int, str], groupe: dict[int, int], rng: np.random.Generator
) -> dict[int, int]:
    """Pli (1..N_PLIS) de chaque station : groupes entiers, affectation gloutonne équilibrée."""
    membres: dict[int, list[int]] = {}
    for s in sorted(strate):
        membres.setdefault(groupe[s], []).append(s)
    ids = sorted(membres)
    ordre = [ids[i] for i in rng.permutation(len(ids))]
    ordre.sort(key=lambda g: -len(membres[g]))  # tri stable : le hasard départage les égaux
    taille = np.zeros(N_PLIS + 1, dtype=np.int64)
    par_strate = {n: np.zeros(N_PLIS + 1, dtype=np.int64) for n in set(strate.values())}
    pli = {}
    for g in ordre:
        ms = membres[g]
        tirage = rng.permutation(N_PLIS) + 1
        cout = [
            (int(taille[k]) + len(ms), sum(int(par_strate[strate[s]][k]) for s in ms))
            for k in tirage
        ]
        k = int(tirage[min(range(N_PLIS), key=lambda i: cout[i])])
        for s in ms:
            pli[s] = k
            par_strate[strate[s]][k] += 1
        taille[k] += len(ms)
    return pli


def verifier(
    prop: dict,
    jours: list[dt.date],
    stations: list[int],
    lks: dict[str, set[tuple[int, int]]] | None = None,
) -> None:
    lots = [set(v) for v in prop["jours"].values()]
    tous = set().union(*lots)
    if sum(len(x) for x in lots) != len(tous) or tous != {d.isoformat() for d in jours}:
        raise AssertionError("lots de jours non disjoints ou incomplets")
    plis = [set(v) for v in prop["stations"]["plis"].values()]
    toutes = set().union(*plis)
    if sum(len(x) for x in plis) != len(toutes) or toutes != set(stations):
        raise AssertionError("plis de stations non disjoints ou incomplets")
    if lks is not None:
        pli = {s: k for k, v in prop["stations"]["plis"].items() for s in v}
        f = fuite(pli, lks)
        if any(f[f"{k}_hors_pli"] for k in lks):
            raise AssertionError(f"fuite : stations liées dans deux plis différents {f}")


def notes_jours(lot: dict[dt.date, str], jours: list[dt.date]) -> list[str]:
    """Mois ayant des jours retenus mais aucun jour de validation (à signaler à PM)."""
    mois = sorted({d.month for d in jours})
    sans = [m for m in mois if not any(v == "validation" and d.month == m for d, v in lot.items())]
    noms = [
        "janvier",
        "février",
        "mars",
        "avril",
        "mai",
        "juin",
        "juillet",
        "août",
        "septembre",
        "octobre",
        "novembre",
        "décembre",
    ]
    if not sans:
        return []
    return ["aucun jour de validation en " + ", ".join(noms[m - 1] for m in sans)]


def proposer(proc: Path, seed: int, seed_ecart: int = SEED_ECART) -> tuple[dict, dict]:
    jours = [d for d in jours_retenus(ANNEE) if d not in JOURS_EXCLUS]
    aretes = aretes_stations(proc)
    stations = sorted(aretes["iu_ac"].unique().to_list())
    r_jours, r_stations = (np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(2))
    lot = split_jours(jours, r_jours)
    dm = debit_moyen(proc, stations, jours)
    q = dict(zip(dm["iu_ac"].to_list(), dm["q_moy"].to_list(), strict=True))
    strate, seuils = strates_stations(stations, q)
    lks = liens(proc, aretes)
    groupe = groupes(stations, lks)
    pli = split_stations(strate, groupe, r_stations)
    ecart = plis_ecart(seed_ecart)
    plis_k = {k: [s for s, v in pli.items() if v == k] for k in range(1, N_PLIS + 1)}
    prop = {
        "statut": "proposition (à recopier par PM, non verrouillée)",
        "genere_par": "tools/make_splits.py",
        "graine": seed,
        "annee": ANNEE,
        "jours_exclus": [d.isoformat() for d in JOURS_EXCLUS],
        "rayon_voisinage_m": RAYON_M,
        "notes": notes_jours(lot, jours),
        "parts_jours": PARTS,
        "jours": {
            name: sorted(d.isoformat() for d, v in lot.items() if v == name) for name in PARTS
        },
        "stations": {
            "definition": "sensor_edges.kind == permanent & usable ; identifiant iu_ac",
            "n_plis": N_PLIS,
            "plis": {
                str(k): sorted(s for s, v in pli.items() if v == k) for k in range(1, N_PLIS + 1)
            },
            "strate_par_station": {str(s): strate[s] for s in stations},
            "seuils_quartiles_veh_h": [round(x, 3) for x in seuils],
            "usage_quartiles": USAGE_QUARTILES,
            "regle_groupes": REGLE_GROUPES,
            "plis_tenus_a_l_ecart": ecart,
            "graine_tirage_plis_ecart": seed_ecart,
            "methode_tirage_plis_ecart": (
                "numpy default_rng(graine_tirage_plis_ecart).choice(10, 2, replace=False) + 1, trié"
            ),
            "n_stations_tenues_a_l_ecart": sum(len(plis_k[k]) for k in ecart),
        },
        "entrees_sha256": {
            name: sha256(proc / name)
            for name in ("sensor_edges.parquet", "counts.parquet", "network_paris.parquet")
        },
    }
    verifier(prop, jours, stations, lks)
    diag = {"lot": lot, "pli": pli, "strate": strate, "q": q, "dm": dm, "jours": jours}
    diag.update(lks=lks, groupe=groupe)
    diag["sans_donnee"] = jours_sans_donnee(proc, stations, jours)
    return prop, diag


def resume(prop: dict, diag: dict, digest: str) -> str:
    lot, pli, strate, q = diag["lot"], diag["pli"], diag["strate"], diag["q"]
    lignes = [
        "# Proposition de splits (sortie de tools/make_splits.py, calculé ici)",
        "",
        f"Graine {prop['graine']} ; SHA-256 du JSON : `{digest}`",
        "",
        "## Jours (lot x mois)",
        "",
        "| lot | " + " | ".join(f"{m:02d}" for m in range(1, 13)) + " | total |",
        "|---|" + "---|" * 13,
    ]
    for name in PARTS:
        c = Counter(d.month for d, v in lot.items() if v == name)
        tot = sum(c.values())
        lignes.append(f"| {name} | " + " | ".join(str(c[m]) for m in range(1, 13)) + f" | {tot} |")
    lignes += ["", "## Jours (lot x jour de semaine)", "", "| lot | mardi | mercredi | jeudi |"]
    lignes.append("|---|---|---|---|")
    for name in PARTS:
        c = Counter(d.weekday() for d, v in lot.items() if v == name)
        lignes.append(f"| {name} | " + " | ".join(str(c[w]) for w in JOURS_SEMAINE) + " |")
    sd = [f"{d.isoformat()} ({lot[d]})" for d in diag["sans_donnee"]]
    lignes += ["", *[f"Note : {n}" for n in prop["notes"]]]
    lignes += ["", f"Jours exclus (décision PM F3) : {', '.join(prop['jours_exclus'])}"]
    lignes += ["", f"Jours retenus sans aucune donnée `usable` : {', '.join(sd) or 'aucun'}", ""]
    noms = sorted(set(strate.values()))
    lignes += [
        "## Plis de stations",
        "",
        f"Seuils des quartiles de débit (veh/h) : {prop['stations']['seuils_quartiles_veh_h']}",
        "",
        "| pli | n | " + " | ".join(noms) + " | débit moyen (veh/h) |",
        "|---|---|" + "---|" * len(noms) + "---|",
    ]
    for k in range(1, N_PLIS + 1):
        m = [s for s, v in pli.items() if v == k]
        c = Counter(strate[s] for s in m)
        qs = [q[s] for s in m if s in q]
        moy = f"{np.mean(qs):.1f}" if qs else "-"
        lignes.append(f"| {k} | {len(m)} | " + " | ".join(str(c[n]) for n in noms) + f" | {moy} |")
    tailles = Counter(Counter(diag["groupe"].values()).values())
    f = fuite(pli, diag["lks"])
    n_groupes = len(set(diag["groupe"].values()))
    tailles_txt = dict(sorted(tailles.items()))
    lignes += [
        "",
        f"Groupes de stations liées : {n_groupes} ; taille -> nombre : {tailles_txt}",
        "",
        "| lien | paires | dans deux plis |",
        "|---|---|---|",
    ]
    lignes += [f"| {k} | {f[f'{k}_paires']} | {f[f'{k}_hors_pli']} |" for k in LIENS]
    n_hors = f["stations_voisin_200m_hors_pli"]
    ec = prop["stations"]
    lignes += [
        "",
        (
            f"Plis tenus à l'écart (G7) : {ec['plis_tenus_a_l_ecart']}, graine du tirage "
            f"{ec['graine_tirage_plis_ecart']}, {ec['n_stations_tenues_a_l_ecart']} stations"
        ),
        "",
        f"Stations ayant un voisin <= 200 m dans un autre pli : {n_hors}",
        "",
        "Disjonction jours et stations et absence de fuite : vérifiées (fonction `verifier`).",
        "",
    ]
    return "\n".join(lignes)


def ecrire(prop: dict, out: Path) -> str:
    data_dir = (ROOT / "data").resolve()
    if out.resolve().is_relative_to(data_dir):
        raise SystemExit("refus : écriture sous data/ interdite (fichier de splits verrouillé)")
    out.parent.mkdir(parents=True, exist_ok=True)
    txt = json.dumps(prop, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    out.write_bytes(txt.encode("utf-8"))
    return hashlib.sha256(txt.encode("utf-8")).hexdigest()


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--seed-ecart", type=int, default=SEED_ECART)
    ap.add_argument("--proc", type=Path, default=PROC)
    a = ap.parse_args(argv)
    prop, diag = proposer(a.proc, a.seed, a.seed_ecart)
    digest = ecrire(prop, a.out)
    md = resume(prop, diag, digest)
    resume_path = a.out.with_name(a.out.stem + "_resume.md")
    resume_path.write_bytes(md.encode("utf-8"))
    print(md)


if __name__ == "__main__":
    main()
