"""Proposition de splits ADR-008 : rôles des stations du secteur Magenta (règle A), sans tirage.

Usage (depuis pipeline/) :
    uv run python ../tools/make_splits_adr008.py [--ancien ../data/splits.json]
        [--out ../data/splits_proposal_adr008.json] [--proc ../data/processed]

Décision : ADR-008 (PM, 24 nov. 2026), option A de la fiche secteur
(docs/reports/ADR003_fiche_secteur_v2.md § f), en application d'ADR-007 décision 5.

Règle A (aucun tirage ; la graine 20261127 proposée par la fiche est consignée comme inutilisée) :
- fenêtre Magenta (ADR-003) : L93 [652 500 ; 654 000[ x [6 862 750 ; 6 864 250[ ; stations =
  `sensor_edges_v2` permanentes `usable` avec arête ; point station = moyenne des milieux de ses
  arêtes, milieu d'arête = moyenne des sommets de `network_paris_v12c_v3.geom_xy` (définition de
  tools/fiche_secteur_1.py, reprise telle quelle) ;
- arête d'entrée = origine de la géométrie hors fenêtre, extrémité dedans ; stations d'entrée =
  stations (de tout Paris) portant une arête d'entrée ;
- bordure (entrées imposées, jamais cibles) = stations d'entrée + stations du pool (fenêtre moins
  entrées) reliées à une station d'entrée par une chaîne de paires K3 (`doublons_k3_paires`) ;
- groupes du pool = composantes connexes de : paires K3 internes, même arête, arêtes inverses,
  milieux d'arête à <= 200 m (tools/fiche_secteur_2.py) ;
- tenues à l'écart = groupes dont la distance minimale (milieux d'arête) à toute arête d'une
  station de bordure dépasse 200 m (la fiche dit « station d'entrée » ; les deux définitions
  donnent le même résultat ici, voir `roles_secteur`) ; calage = reste du pool hors bordure.
Les stations de la fenêtre et de la bordure quittent leurs plis 1-10 pour trois plis nouveaux
(11 calage, 12 bordure, 13 tenue) et sortent du contrôle large de Paris (ADR-007 déc. 5). Plis
1-10 hors secteur et jours : recopiés sans changement, sauf les stations du pli 14 (option a,
ci-dessous). Les plis tenus de l'ancien fichier restent
tenus ; le pli 13 s'y ajoute. Clés entières conservées pour `tools/verif_fuite_split.py`.

Le pli 12 (bordure) n'est PAS tenu à l'écart : ses débits observés sont des entrées du mode
secteur, donc lus. Le garde-fou (`splits_guard`) le range donc dans le périmètre « calage » ; un
module qui choisit des CIBLES du secteur doit en plus exclure le pli 12 (champ
`provenance_adr008.plis_secteur`).

Option a (décision PM, ADR-008, 24 nov. 2026) : les anciennes tenues HORS secteur liées
directement (premier anneau, sans suivre les chaînes) à une station du secteur devenue visible
(plis 11-12, tenue dans l'ancien fichier) sont retirées du score : pli 14, inscrit dans
`plis_tenus_a_l_ecart` (elles restent invisibles au calage via `splits_guard`) ET dans le champ
nouveau `stations.plis_hors_score` (ni cible ni score de validation). Lien = milieux d'arête à
<= 200 m (bases v1 et v2, milieu à mi-longueur et moyenne des sommets), même arête, arête
inverse, ou paire K3 (`doublons_k3_paires`, toutes paires). Un module qui NOTE les stations
tenues doit exclure `plis_hors_score`.

R-047 (décision PM, 24 nov. 2026) : parmi les tenues de la règle A, seules celles qui étaient
tenues dans l'ancien fichier (jamais vues) restent tenues (pli 13) ; celles déjà visibles
reviennent au calage du secteur (pli 11), comme dans le fichier signé du 21 nov.

Sortie : JSON déterministe (aucun horodatage), même schéma que l'ancien fichier plus les champs
`provenance_adr008` et `stations.plis_hors_score`. Refuse d'écrire sur data/splits.json et
data/params.toml. N'affiche aucun identifiant de station ni de pli tenu : seulement des effectifs.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from pipeline import splits_guard

PROC = ROOT / "data" / "processed"
ANCIEN = ROOT / "data" / "splits.json"
OUT = ROOT / "data" / "splits_proposal_adr008.json"
INTERDITS = (ROOT / "data" / "splits.json", ROOT / "data" / "params.toml")

X0, Y0, COTE = 652500.0, 6862750.0, 1500.0  # ADR-003 : fenêtre Magenta (L93)
RAYON_M = 200.0  # décision PM F3 (2026-11-20), reprise par ADR-007 déc. 5 et ADR-008
GRAINE_INUTILISEE = 20261127  # fiche secteur § f : proposée pour l'option B, non tirée (A)
PLI_CALAGE, PLI_BORDURE, PLI_TENUE, PLI_HORS_SCORE = 11, 12, 13, 14
BASES_GEOM = {  # (stations, réseau) : v1 = base des plis (tools/make_splits.py), v2 = fiche
    "v1": ("sensor_edges.parquet", "network_paris.parquet"),
    "v2": ("sensor_edges_v2.parquet", "network_paris_v12c_v3.parquet"),
}
FICHIERS = (
    "sensor_edges_v2.parquet",
    "network_paris_v12c_v3.parquet",
    "doublons_k3_paires.parquet",
    "sensor_edges.parquet",
    "network_paris.parquet",
)
# décision PM, R-047 (24 nov. 2026) ; 205 heures-capteurs : chiffre de PM, non recalculé ici
ETIQUETTE_TENUES_SECTEUR = "1 tenue propre ; validation spatiale illustrative (205 heures-capteurs)"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def dans_fenetre(x, y):
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    return (x >= X0) & (x < X0 + COTE) & (y >= Y0) & (y < Y0 + COTE)


def aretes(net: pl.DataFrame) -> pl.DataFrame:
    """edge_id, u, v, milieu (moyenne des sommets), origine/extrémité dans la fenêtre."""
    g = [np.asarray(json.loads(s), dtype=float) for s in net["geom_xy"].to_list()]
    mx = np.array([a[:, 0].mean() for a in g])
    my = np.array([a[:, 1].mean() for a in g])
    u_in = dans_fenetre([a[0, 0] for a in g], [a[0, 1] for a in g])
    v_in = dans_fenetre([a[-1, 0] for a in g], [a[-1, 1] for a in g])
    return pl.DataFrame(
        {
            "edge_id": net["edge_id"].cast(pl.Int64),
            "u": net["u"].cast(pl.Int64),
            "v": net["v"].cast(pl.Int64),
            "mx": mx,
            "my": my,
            "entree": ~u_in & v_in,
        }
    )


def stations_v2(se: pl.DataFrame, ar: pl.DataFrame) -> pl.DataFrame:
    """Lignes (iu_ac, edge_id, mx, my, entree) des stations permanentes `usable` appariées."""
    s = se.filter(
        pl.col("usable") & (pl.col("kind") == "permanent") & pl.col("edge_id").is_not_null()
    ).select(pl.col("iu_ac").cast(pl.Int64), pl.col("edge_id").cast(pl.Int64))
    t = s.join(ar, on="edge_id", how="left")
    if t["mx"].null_count():
        raise ValueError("arête de station absente du réseau")
    return t.sort("iu_ac", "edge_id")


def composantes(noeuds: list[int], paires) -> dict[int, int]:
    """Composante connexe de chaque noeud ; identifiant = plus petit noeud de la composante."""
    ix = {s: i for i, s in enumerate(noeuds)}
    r, c = [], []
    for a, b in paires:
        if a in ix and b in ix:
            r.append(ix[a])
            c.append(ix[b])
    n = len(noeuds)
    _, lab = connected_components(
        coo_matrix((np.ones(len(r)), (r, c)), shape=(n, n)), directed=False
    )
    rep: dict[int, int] = {}
    for s in sorted(noeuds):
        rep.setdefault(int(lab[ix[s]]), s)
    return {s: rep[int(lab[ix[s]])] for s in noeuds}


def roles_secteur(t: pl.DataFrame, k3: list[tuple[int, int]], rayon: float = RAYON_M) -> dict:
    """Rôles des stations du secteur selon la règle A (voir l'en-tête). Ensembles d'iu_ac."""
    pts = t.group_by("iu_ac").agg(pl.col("mx").mean().alias("x"), pl.col("my").mean().alias("y"))
    fen = set(pts.filter(dans_fenetre(pts["x"], pts["y"]))["iu_ac"].to_list())
    entree = set(t.filter(pl.col("entree"))["iu_ac"].to_list())
    pool = sorted(fen - entree)
    # bordure : stations du pool reliées à une entrée par une chaîne K3 (dans pool U entrées)
    zone = sorted(set(pool) | entree)
    comp = composantes(zone, k3)
    comp_entree = {comp[s] for s in entree}
    k3_bord = {s for s in pool if comp[s] in comp_entree}
    bordure = entree | k3_bord
    # groupes du pool : K3 internes, même arête, arêtes inverses, milieux <= rayon
    tp = t.filter(pl.col("iu_ac").is_in(pool))
    own = tp["iu_ac"].to_numpy()
    xy = np.column_stack([tp["mx"].to_numpy(), tp["my"].to_numpy()])
    liens = [(int(own[i]), int(own[j])) for i, j in cKDTree(xy).query_pairs(rayon)]
    par_uv: dict[tuple[int, int], list[int]] = {}
    for s, u, v in tp.select("iu_ac", "u", "v").iter_rows():
        par_uv.setdefault((u, v), []).append(s)
    for (u, v), lst in par_uv.items():
        liens += [(lst[0], x) for x in lst + par_uv.get((v, u), [])]
    liens += list(k3)
    grp = composantes(pool, liens)
    # distance de chaque groupe aux arêtes des stations de bordure (entrées + chaîne K3). Sur les
    # données réelles, identique à « arêtes des stations d'entrée » (fiche) : une station du pool à
    # <= 200 m d'une station K3 de bordure est dans son groupe, qui est alors à 0 m.
    te = t.filter(pl.col("iu_ac").is_in(sorted(bordure)))
    arbre = cKDTree(np.column_stack([te["mx"].to_numpy(), te["my"].to_numpy()]))
    d_st, _ = arbre.query(xy)
    d_min: dict[int, float] = {}
    for s, d in zip(own, d_st, strict=True):
        g = grp[int(s)]
        d_min[g] = min(d_min.get(g, np.inf), float(d))
    tenue = {s for s in pool if d_min[grp[s]] > rayon}
    if tenue & bordure:
        raise ValueError("une station tenue appartient à la bordure : règle A incohérente")
    calage = set(pool) - bordure - tenue
    tailles = sorted((sum(1 for s in pool if grp[s] == g) for g in set(grp.values())), reverse=True)
    return {
        "fenetre": fen,
        "entree": entree,
        "entree_dans_fenetre": entree & fen,
        "pool": set(pool),
        "k3_bordure": k3_bord,
        "bordure": bordure,
        "tenue": tenue,
        "calage": calage,
        "groupes_tailles": tailles,
        "groupes_dist_m": sorted(round(d) for d in d_min.values()),
        "n_groupes_tenus": sum(1 for d in d_min.values() if d > rayon),
    }


def milieu_longueur(p: np.ndarray) -> tuple[float, float]:
    """Point à mi-longueur d'une polyligne (interpolation sur l'abscisse curviligne)."""
    cum = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    if cum[-1] <= 0:
        return float(p[0, 0]), float(p[0, 1])
    return float(np.interp(cum[-1] / 2, cum, p[:, 0])), float(np.interp(cum[-1] / 2, cum, p[:, 1]))


def positions(proc: Path, f_se: str, f_net: str) -> pl.DataFrame:
    """(iu_ac, edge_id, u, v, deux milieux) des stations permanentes `usable` d'une base."""
    se = pl.read_parquet(proc / f_se).filter(
        (pl.col("kind") == "permanent")
        & pl.col("usable")
        & pl.col("iu_ac").is_not_null()
        & pl.col("edge_id").is_not_null()
    )
    se = se.select(pl.col("iu_ac").cast(pl.Int64), pl.col("edge_id").cast(pl.Int64)).unique()
    net = pl.read_parquet(proc / f_net, columns=["edge_id", "u", "v", "geom_xy"])
    net = net.with_columns(pl.col("edge_id").cast(pl.Int64), pl.col(["u", "v"]).cast(pl.Int64))
    t = se.join(net, on="edge_id", how="left")
    if t["geom_xy"].null_count():
        raise ValueError(f"{f_se} : arête de station absente de {f_net}")
    g = [np.asarray(json.loads(s), dtype=float) for s in t["geom_xy"].to_list()]
    ml = np.array([milieu_longueur(a) for a in g])
    ms = np.array([a.mean(axis=0) for a in g])
    return t.drop("geom_xy").with_columns(
        ml_x=pl.Series(ml[:, 0]),
        ml_y=pl.Series(ml[:, 1]),
        ms_x=pl.Series(ms[:, 0]),
        ms_y=pl.Series(ms[:, 1]),
    )


def premier_anneau(
    bases: list[pl.DataFrame],
    candidats: set[int],
    cibles: set[int],
    k3: list[tuple[int, int]],
    rayon: float = RAYON_M,
) -> set[int]:
    """Candidats liés DIRECTEMENT à une cible (aucune chaîne) : milieux <= rayon (chaque base,
    chaque définition du milieu), même arête, arête inverse, ou paire K3."""
    out: set[int] = set()
    for b in bases:
        tc = b.filter(pl.col("iu_ac").is_in(sorted(candidats)))
        tv = b.filter(pl.col("iu_ac").is_in(sorted(cibles)))
        if tc.is_empty() or tv.is_empty():
            continue
        own = tc["iu_ac"].to_numpy()
        for cx, cy in (("ml_x", "ml_y"), ("ms_x", "ms_y")):
            arbre = cKDTree(np.column_stack([tv[cx].to_numpy(), tv[cy].to_numpy()]))
            q = arbre.query_ball_point(
                np.column_stack([tc[cx].to_numpy(), tc[cy].to_numpy()]), rayon
            )
            out |= {int(own[i]) for i, js in enumerate(q) if js}
        e_v = set(tv["edge_id"].to_list())
        uv_v = set(tv.select("u", "v").iter_rows())
        for s, e, u, v in tc.select("iu_ac", "edge_id", "u", "v").iter_rows():
            if e in e_v or (v, u) in uv_v:
                out.add(int(s))
    for a, b in k3:
        if a in candidats and b in cibles:
            out.add(a)
        if b in candidats and a in cibles:
            out.add(b)
    return out


def nouveau_split(
    ancien: dict, roles: dict, provenance: dict, hors_score: set[int] | frozenset = frozenset()
) -> dict:
    """Ancien split avec les stations du secteur déplacées dans les plis 11, 12, 13 et les
    stations retirées du score (option a) dans le pli 14 (tenu, hors score)."""
    secteur = roles["calage"] | roles["bordure"] | roles["tenue"]
    prop = copy.deepcopy(ancien)
    st = prop["stations"]
    connues = {int(s) for v in st["plis"].values() for s in v}
    if secteur - connues:
        raise ValueError(f"{len(secteur - connues)} station(s) du secteur absente(s) des plis")
    tenus = [int(k) for k in st["plis_tenus_a_l_ecart"]]
    if {PLI_CALAGE, PLI_BORDURE, PLI_TENUE, PLI_HORS_SCORE} & set(tenus) or "plis_hors_score" in st:
        raise ValueError("ancien split : pli 11-14 déjà tenu ou plis_hors_score déjà présent")
    anciennes_tenues = {int(s) for k in tenus for s in st["plis"][str(k)]}
    if set(hors_score) & secteur or set(hors_score) - anciennes_tenues:
        raise ValueError("hors score : station du secteur ou non tenue dans l'ancien fichier")
    retirees = secteur | set(hors_score)
    plis = {k: sorted(int(s) for s in v if int(s) not in retirees) for k, v in st["plis"].items()}
    plis[str(PLI_CALAGE)] = sorted(roles["calage"])
    plis[str(PLI_BORDURE)] = sorted(roles["bordure"])
    plis[str(PLI_TENUE)] = sorted(roles["tenue"])
    plis[str(PLI_HORS_SCORE)] = sorted(hors_score)
    st["plis"] = plis
    st["plis_tenus_a_l_ecart"] = sorted([*tenus, PLI_TENUE, PLI_HORS_SCORE])
    st["plis_hors_score"] = [PLI_HORS_SCORE]
    st["n_plis"] = len(plis)
    st["n_stations_tenues_a_l_ecart"] = sum(len(plis[str(k)]) for k in st["plis_tenus_a_l_ecart"])
    st["n_stations_hors_score"] = len(hors_score)
    prop["statut"] = "proposition ADR-008 (à recopier par PM sur data/splits.json après signature)"
    prop["provenance_adr008"] = provenance
    return prop


def transitions(ancien: dict, nouveau: dict) -> dict[str, int]:
    """Effectifs des passages tenu/visible entre les deux splits (aucun identifiant)."""

    def etat(s: dict) -> dict[int, str]:
        ten = {str(k) for k in s["stations"]["plis_tenus_a_l_ecart"]}
        hs = {str(k) for k in s["stations"].get("plis_hors_score", [])}
        return {
            int(i): ("hors_score" if k in hs else "tenue" if k in ten else "visible")
            for k, v in s["stations"]["plis"].items()
            for i in v
        }

    a, n = etat(ancien), etat(nouveau)
    out: dict[str, int] = {}
    for s in sorted(a):
        key = f"{a[s]}->{n[s]}"
        out[key] = out.get(key, 0) + 1
    return out


def appliquer_r047(roles: dict, anciennes_visibles: set[int]) -> dict:
    """R-047 (PM, 24 nov. 2026) : une tenue du secteur déjà visible dans l'ancien fichier (donc
    vue) n'est pas tenue ; elle revient au calage du secteur, comme dans le fichier signé."""
    r = dict(roles)
    vues = roles["tenue"] & anciennes_visibles
    r["tenue"] = roles["tenue"] - vues
    r["calage"] = roles["calage"] | vues
    r["r047_rendues_au_calage"] = vues
    return r


def _paires_fuite(
    split: dict, t: pl.DataFrame, k3: list[tuple[int, int]], rayon: float
) -> tuple[set, list]:
    ten = {str(k) for k in split["stations"]["plis_tenus_a_l_ecart"]}
    hs = {str(k) for k in split["stations"].get("plis_hors_score", [])}
    tenue = {int(i) for k, v in split["stations"]["plis"].items() if k in ten - hs for i in v}
    visible = {int(i) for k, v in split["stations"]["plis"].items() if k not in ten for i in v}
    own = t["iu_ac"].to_numpy()
    mt, mv = np.isin(own, sorted(tenue)), np.isin(own, sorted(visible))
    xy = np.column_stack([t["mx"].to_numpy(), t["my"].to_numpy()])
    paires = set()
    if mt.any() and mv.any():
        for i, js in enumerate(cKDTree(xy[mv]).query_ball_point(xy[mt], rayon)):
            paires |= {(int(own[mt][i]), int(own[mv][j])) for j in js}
    usable_v2 = set(own.tolist())
    k3_x = [
        (a, b) if a in tenue else (b, a)
        for a, b in k3
        if (a in tenue and b in visible) or (b in tenue and a in visible)
    ]
    return paires, [(a, b, a in usable_v2) for a, b in k3_x]


def controle_interne(
    prop: dict,
    t: pl.DataFrame,
    k3: list[tuple[int, int]],
    rayon: float = RAYON_M,
    ancien: dict | None = None,
) -> dict[str, int]:
    """Fuite tenue / visible sur la base v2 (milieux = moyenne des sommets) et par K3.

    Contrôle interne seulement (effectifs) ; la vérification indépendante est
    tools/verif_splits_adr008.py. « Visible » = pli non tenu (calage, bordure, plis 1-10 non tenus) ;
    « tenue » = pli tenu NOTÉ (hors `plis_hors_score`). Avec `ancien`, compte aussi les paires
    absentes de l'ancien fichier (fuites créées par la proposition).
    """
    paires, kx = _paires_fuite(prop, t, k3, rayon)
    out = {
        "paires_200m_tenue_visible": len(paires),
        "stations_tenues_a_200m_d_une_visible": len({a for a, _ in paires}),
        "paires_k3_tenue_visible": len(kx),
        "paires_k3_tenue_usable_v2": sum(1 for *_, u in kx if u),
    }
    if ancien is not None:
        pa, ka = _paires_fuite(ancien, t, k3, rayon)
        out["paires_200m_absentes_de_l_ancien"] = len(paires - pa)
        out["paires_k3_usable_absentes_de_l_ancien"] = len(
            {(a, b) for a, b, u in kx if u} - {(a, b) for a, b, _ in ka}
        )
    return out


def ecrire(prop: dict, out: Path) -> str:
    cible = out.resolve()
    if any(cible == p.resolve() for p in INTERDITS):
        raise SystemExit("refus : data/splits.json et data/params.toml sont écrits par PM seul")
    out.parent.mkdir(parents=True, exist_ok=True)
    txt = json.dumps(prop, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    out.write_bytes(txt.encode("utf-8"))
    return hashlib.sha256(txt.encode("utf-8")).hexdigest()


def proposer(ancien_path: Path, proc: Path) -> tuple[dict, dict, dict]:
    ancien = json.loads(ancien_path.read_text(encoding="utf-8"))
    ar = aretes(pl.read_parquet(proc / "network_paris_v12c_v3.parquet"))
    t = stations_v2(pl.read_parquet(proc / "sensor_edges_v2.parquet"), ar)
    pr = pl.read_parquet(proc / "doublons_k3_paires.parquet")
    k3 = [(int(a), int(b)) for a, b in pr.select("a", "b").iter_rows()]
    ten_a = {str(k) for k in ancien["stations"]["plis_tenus_a_l_ecart"]}
    anciennes_tenues = {int(s) for k in ten_a for s in ancien["stations"]["plis"][k]}
    anciennes_visibles = {
        int(s) for k, v in ancien["stations"]["plis"].items() if k not in ten_a for s in v
    }
    regle_a = roles_secteur(t, k3)
    roles = appliquer_r047(regle_a, anciennes_visibles)
    # option a : premier anneau des anciennes tenues hors secteur autour des devenues visibles
    secteur = roles["calage"] | roles["bordure"] | roles["tenue"]
    visibles_secteur = roles["calage"] | roles["bordure"]
    devenues = visibles_secteur & anciennes_tenues
    bases = [positions(proc, *f) for f in BASES_GEOM.values()]
    hors_score = premier_anneau(bases, anciennes_tenues - secteur, devenues, k3)
    hors_score_tout = premier_anneau(bases, anciennes_tenues - secteur, visibles_secteur, k3)
    hors_score_v2 = premier_anneau(  # rôles d'avant R-047 (proposition v2), pour comparaison
        bases,
        anciennes_tenues - secteur,
        (regle_a["calage"] | regle_a["bordure"]) & anciennes_tenues,
        k3,
    )
    if hors_score != hors_score_v2:
        print("ATTENTION : R-047 change l'ensemble hors score (voir provenance option_a)")
    provenance = {
        "decision": "ADR-008 (PM, 24 nov. 2026) : option A de la fiche secteur, ADR-007 déc. 5",
        "genere_par": "tools/make_splits_adr008.py",
        "fiche": "docs/reports/ADR003_fiche_secteur_v2.md § f",
        "fenetre_l93": [X0, Y0, X0 + COTE, Y0 + COTE],
        "rayon_m": RAYON_M,
        "regle": (
            "bordure = stations sur une arête d'entrée + stations du pool en chaîne K3 avec elles ;"
            " tenues = groupes du pool (K3, même arête, arêtes inverses, milieux <= 200 m) à plus"
            " de 200 m de toute arête d'une station de bordure (même résultat qu'avec les seules"
            " stations d'entrée, définition de la fiche) ; calage = reste de la fenêtre"
        ),
        "tirage": "aucun (règle déterministe)",
        "graine_inutilisee": GRAINE_INUTILISEE,
        "plis_secteur": {
            str(PLI_CALAGE): (
                "secteur : calage (cibles), dont les tenues de la règle A déjà vues, rendues au "
                "calage par R-047"
            ),
            str(PLI_BORDURE): "secteur : bordure, entrées imposées, jamais cibles (non tenu)",
            str(PLI_TENUE): f"secteur : tenue à l'écart, notée ; {ETIQUETTE_TENUES_SECTEUR}",
            str(PLI_HORS_SCORE): (
                "hors secteur : anciennes tenues retirées du score (option a), invisibles au "
                "calage, ni cible ni score"
            ),
        },
        "tenues_secteur": ETIQUETTE_TENUES_SECTEUR,
        "r047": {
            "decision": "PM, R-047 (24 nov. 2026)",
            "regle": (
                "ne tenir que les tenues de la règle A jamais vues (tenues dans l'ancien "
                "fichier) ; les tenues déjà visibles reviennent au calage du secteur, comme "
                "dans le fichier signé du 21 nov."
            ),
            "n_tenues_regle_a": len(regle_a["tenue"]),
            "n_rendues_au_calage": len(roles["r047_rendues_au_calage"]),
            "n_tenues_secteur": len(roles["tenue"]),
        },
        "option_a": {
            "decision": "PM, ADR-008 option a (24 nov. 2026)",
            "regle": (
                "anciennes tenues hors secteur liées directement (pas de chaîne) à une station "
                "du secteur devenue visible (plis 11-12, tenue dans l'ancien fichier) : milieux "
                "d'arête <= 200 m (bases v1 et v2, mi-longueur et moyenne des sommets), même "
                "arête, arête inverse ou paire K3 -> pli 14, hors score"
            ),
            "n_devenues_visibles": len(devenues),
            "n_hors_score": len(hors_score),
            "n_si_cibles_tout_le_secteur_visible": len(hors_score_tout),
            "identique_a_la_proposition_v2": hors_score == hors_score_v2,
        },
        "hors_controle_large": [PLI_CALAGE, PLI_BORDURE, PLI_TENUE],
        "jours": "inchangés (recopiés de l'ancien fichier)",
        "plis_1_10": "ancien contenu moins les stations du secteur et du pli 14, sans autre changement",
        "ancien_splits_sha256": sha256(ancien_path),
        "entrees_sha256": {f: sha256(proc / f) for f in FICHIERS},
        "rapport": "docs/reports/ADR008_splits_v3.md",
    }
    prop = nouveau_split(ancien, roles, provenance, hors_score)
    ctl = controle_interne(prop, t, k3, ancien=ancien)
    prop["provenance_adr008"]["controle_interne_fuite"] = ctl
    if ctl["paires_200m_absentes_de_l_ancien"] or ctl["paires_k3_usable_absentes_de_l_ancien"]:
        prop["statut"] = (
            "proposition ADR-008 NON SIGNABLE EN L'ÉTAT : fuite tenue notée / visible créée par "
            "la proposition (voir provenance_adr008.controle_interne_fuite) ; ne pas recopier "
            "sur data/splits.json sans décision de PM"
        )
    elif ctl["paires_200m_tenue_visible"] or ctl["paires_k3_tenue_usable_v2"]:
        prop["statut"] = (
            "proposition ADR-008 option a + R-047 : seules restent les fuites héritées du "
            "fichier signé du 21 nov. (voir docs/reports/ADR008_splits_v3.md) ; à recopier "
            "sur data/splits.json seulement après signature de PM"
        )
    roles["hors_score"] = hors_score
    roles["devenues_visibles"] = devenues
    return ancien, prop, roles


def effectifs(ancien: dict, prop: dict, roles: dict, ancien_path: Path, out: Path) -> dict:
    """Effectifs à publier (aucun identifiant). Périmètres lus par splits_guard (format testé)."""
    old_cal = splits_guard.calage_scope(ancien_path)
    vis_old = old_cal[1] if old_cal is not None else set()
    new_scope = splits_guard.calage_scope(out)
    if new_scope is None:
        raise AssertionError("fichier écrit introuvable")
    new_cal = new_scope[1]
    secteur = roles["calage"] | roles["bordure"] | roles["tenue"]
    return {
        "fenetre": len(roles["fenetre"]),
        "entree_tout_paris": len(roles["entree"]),
        "entree_dans_fenetre": len(roles["entree_dans_fenetre"]),
        "pool": len(roles["pool"]),
        "k3_bordure": len(roles["k3_bordure"]),
        "bordure": len(roles["bordure"]),
        "tenue_secteur": len(roles["tenue"]),
        "calage_secteur": len(roles["calage"]),
        "groupes_tailles": roles["groupes_tailles"],
        "groupes_dist_m": roles["groupes_dist_m"],
        "hors_controle_large": len(secteur),
        "visibles_avant": len(vis_old),
        "visibles_apres": len(new_cal),
        "tenues_avant": ancien["stations"]["n_stations_tenues_a_l_ecart"],
        "tenues_apres": prop["stations"]["n_stations_tenues_a_l_ecart"],
        "r047_rendues_au_calage": len(roles.get("r047_rendues_au_calage", ())),
        "devenues_visibles_secteur": len(roles.get("devenues_visibles", ())),
        "hors_score_pli14": prop["stations"].get("n_stations_hors_score", 0),
        "tenues_notees_apres": prop["stations"]["n_stations_tenues_a_l_ecart"]
        - prop["stations"].get("n_stations_hors_score", 0),
        "nouvelles_tenues_deja_visibles": len(roles["tenue"] & vis_old),
        "transitions": transitions(ancien, prop),
        "secteur_avant_visible": len(secteur & vis_old),
        "secteur_avant_tenue": len(secteur - vis_old),
        "calage_avant_visible": len(roles["calage"] & vis_old),
        "bordure_avant_visible": len(roles["bordure"] & vis_old),
        "tenue_avant_visible": len(roles["tenue"] & vis_old),
    }


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ancien", type=Path, default=ANCIEN)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--proc", type=Path, default=PROC)
    a = ap.parse_args(argv)
    ancien, prop, roles = proposer(a.ancien, a.proc)
    digest = ecrire(prop, a.out)
    print(f"ancien SHA-256 : {prop['provenance_adr008']['ancien_splits_sha256']}")
    print(f"nouveau SHA-256 : {digest} ({a.out.name})")
    for k, v in effectifs(ancien, prop, roles, a.ancien, a.out).items():
        print(f"{k} : {v}")
    print(f"controle_interne_fuite : {prop['provenance_adr008']['controle_interne_fuite']}")
    print(f"statut : {prop['statut']}")


if __name__ == "__main__":
    main()
