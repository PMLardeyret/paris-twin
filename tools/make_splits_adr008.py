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
1-10 hors secteur et jours : recopiés sans changement. Les plis tenus de l'ancien fichier restent
tenus ; le pli 13 s'y ajoute. Clés entières conservées pour `tools/verif_fuite_split.py`.

Le pli 12 (bordure) n'est PAS tenu à l'écart : ses débits observés sont des entrées du mode
secteur, donc lus. Le garde-fou (`splits_guard`) le range donc dans le périmètre « calage » ; un
module qui choisit des CIBLES du secteur doit en plus exclure le pli 12 (champ
`provenance_adr008.plis_secteur`).

Sortie : JSON déterministe (aucun horodatage), même schéma que l'ancien fichier plus le champ
`provenance_adr008`. Refuse d'écrire sur data/splits.json et data/params.toml. N'affiche aucun
identifiant de station ni de pli tenu : seulement des effectifs.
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
PLI_CALAGE, PLI_BORDURE, PLI_TENUE = 11, 12, 13
FICHIERS = (
    "sensor_edges_v2.parquet",
    "network_paris_v12c_v3.parquet",
    "doublons_k3_paires.parquet",
)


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


def nouveau_split(ancien: dict, roles: dict, provenance: dict) -> dict:
    """Ancien split avec les stations du secteur déplacées dans les plis 11, 12, 13."""
    secteur = roles["calage"] | roles["bordure"] | roles["tenue"]
    prop = copy.deepcopy(ancien)
    st = prop["stations"]
    connues = {int(s) for v in st["plis"].values() for s in v}
    if secteur - connues:
        raise ValueError(f"{len(secteur - connues)} station(s) du secteur absente(s) des plis")
    plis = {k: sorted(int(s) for s in v if int(s) not in secteur) for k, v in st["plis"].items()}
    plis[str(PLI_CALAGE)] = sorted(roles["calage"])
    plis[str(PLI_BORDURE)] = sorted(roles["bordure"])
    plis[str(PLI_TENUE)] = sorted(roles["tenue"])
    st["plis"] = plis
    tenus = [int(k) for k in st["plis_tenus_a_l_ecart"]]
    if PLI_TENUE in tenus or PLI_CALAGE in tenus or PLI_BORDURE in tenus:
        raise ValueError("ancien split : pli 11-13 déjà tenu")
    st["plis_tenus_a_l_ecart"] = sorted(tenus + [PLI_TENUE])
    st["n_plis"] = len(plis)
    st["n_stations_tenues_a_l_ecart"] = sum(len(plis[str(k)]) for k in st["plis_tenus_a_l_ecart"])
    prop["statut"] = "proposition ADR-008 (à recopier par PM sur data/splits.json après signature)"
    prop["provenance_adr008"] = provenance
    return prop


def transitions(ancien: dict, nouveau: dict) -> dict[str, int]:
    """Effectifs des passages tenu/visible entre les deux splits (aucun identifiant)."""

    def etat(s: dict) -> dict[int, str]:
        ten = {str(k) for k in s["stations"]["plis_tenus_a_l_ecart"]}
        return {
            int(i): ("tenue" if k in ten else "visible")
            for k, v in s["stations"]["plis"].items()
            for i in v
        }

    a, n = etat(ancien), etat(nouveau)
    out: dict[str, int] = {}
    for s in sorted(a):
        key = f"{a[s]}->{n[s]}"
        out[key] = out.get(key, 0) + 1
    return out


def controle_interne(
    prop: dict, t: pl.DataFrame, k3: list[tuple[int, int]], rayon: float = RAYON_M
) -> dict[str, int]:
    """Fuite tenue / visible sur la base v2 (milieux = moyenne des sommets) et par K3.

    Contrôle interne seulement (effectifs) ; la vérification indépendante est
    tools/verif_splits_adr008.py. « Visible » = pli non tenu (calage, bordure, plis 1-10 non tenus).
    """
    ten = {str(k) for k in prop["stations"]["plis_tenus_a_l_ecart"]}
    tenue = {int(i) for k, v in prop["stations"]["plis"].items() if k in ten for i in v}
    visible = {int(i) for k, v in prop["stations"]["plis"].items() if k not in ten for i in v}
    own = t["iu_ac"].to_numpy()
    mt, mv = np.isin(own, sorted(tenue)), np.isin(own, sorted(visible))
    xy = np.column_stack([t["mx"].to_numpy(), t["my"].to_numpy()])
    paires = set()
    if mt.any() and mv.any():
        for i, js in enumerate(cKDTree(xy[mv]).query_ball_point(xy[mt], rayon)):
            paires |= {(int(own[mt][i]), int(own[mv][j])) for j in js}
    usable_v2 = set(own.tolist())
    k3_x = [(a, b) for a, b in k3 if (a in tenue and b in visible) or (b in tenue and a in visible)]
    return {
        "paires_200m_tenue_visible": len(paires),
        "stations_tenues_a_200m_d_une_visible": len({a for a, _ in paires}),
        "paires_k3_tenue_visible": len(k3_x),
        "paires_k3_tenue_usable_v2": sum(
            1 for a, b in k3_x if (a if a in tenue else b) in usable_v2
        ),
    }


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
    roles = roles_secteur(t, k3)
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
            str(PLI_CALAGE): "secteur : calage (cibles)",
            str(PLI_BORDURE): "secteur : bordure, entrées imposées, jamais cibles (non tenu)",
            str(PLI_TENUE): "secteur : tenue à l'écart",
        },
        "hors_controle_large": [PLI_CALAGE, PLI_BORDURE, PLI_TENUE],
        "jours": "inchangés (recopiés de l'ancien fichier)",
        "plis_1_10": "ancien contenu moins les stations du secteur, sans autre changement",
        "ancien_splits_sha256": sha256(ancien_path),
        "entrees_sha256": {f: sha256(proc / f) for f in FICHIERS},
    }
    prop = nouveau_split(ancien, roles, provenance)
    ctl = controle_interne(prop, t, k3)
    prop["provenance_adr008"]["controle_interne_fuite"] = ctl
    if ctl["paires_200m_tenue_visible"] or ctl["paires_k3_tenue_usable_v2"]:
        prop["statut"] = (
            "proposition ADR-008 NON SIGNABLE EN L'ÉTAT : fuite tenue / visible (voir "
            "provenance_adr008.controle_interne_fuite et docs/reports/ADR008_splits_v1.md) ; "
            "ne pas recopier sur data/splits.json sans décision de PM"
        )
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
