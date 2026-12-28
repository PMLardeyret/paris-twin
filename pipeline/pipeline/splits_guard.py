"""Garde-fou contre la fuite des jours et stations tenus à l'écart (V1.6 B2, décision PM E4).

Seul lecteur autorisé du fichier de splits (`data/splits.json`, verrouillé, écrit par PM) pour les
modules `demand_provisional`, `calib_report` et `web_export`. Si le fichier est absent, rien n'est
restreint (cas actuel : pas de split, tout est « calage » provisoire, artefacts étiquetés
contaminés). S'il existe, ces modules n'utilisent QUE les jours du lot `calage` et les stations des
plis non tenus à l'écart, et refusent tout artefact (demande) construit sans split ou avec un autre
split (hash SHA-256 enregistré dans les stats). Aucune autre lecture du fichier dans le dépôt ;
aucun test n'y choisit de données.

Format lu (celui de tools/make_splits.py) :
- `jours` : {lot: [dates ISO]} avec au moins `calage` ; lots disjoints ;
- `stations.plis` : {pli: [iu_ac, ...]} plis disjoints ; `stations.plis_tenus_a_l_ecart` : liste
  non vide de noms de plis existants.
Champs ADR-008 (lus par `score_scope`, pour les modules qui NOTENT des stations) :
`stations.plis_hors_score` (plis tenus, jamais notés) et la bordure (`stations.plis_bordure`, à
défaut `provenance_adr008.plis_secteur`) : visible car entrée imposée, jamais notée.
Fichier mal formé = erreur explicite (jamais de fuite silencieuse).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[2]
SPLITS = ROOT / "data" / "splits.json"
DEMAND_STATS = ROOT / "data" / "processed" / "demand_provisional_stats.json"
CONTAMINE = "contaminé : construit sans fichier de splits (tous les jours et stations vus)"
# libellé du pli de bordure dans `provenance_adr008.plis_secteur` (tools/make_splits_adr008.py)
BORDURE_PREFIXE = "secteur : bordure"


def splits_hash(path: Path | None = None) -> str | None:
    """SHA-256 du fichier de splits, ou None s'il n'existe pas."""
    path = SPLITS if path is None else path
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def provenance(path: Path | None = None) -> dict:
    """Champs à inscrire dans les stats d'un artefact : hash du split et étiquette."""
    h = splits_hash(path)
    return {
        "splits_sha256": h,
        "etiquette_splits": CONTAMINE
        if h is None
        else "calage seulement (jours et plis de calage)",
    }


def check_artifact(recorded: dict, path: Path | None = None) -> None:
    """Refuse un artefact dont le hash de split diffère de celui du fichier actuel.

    Sans fichier de splits : rien à refuser (l'étiquette « contaminé » porte l'information).
    Avec fichier : un artefact construit sans split (hash absent) ou avec un autre split est refusé.
    """
    cur = splits_hash(path)
    if cur is not None and recorded.get("splits_sha256") != cur:
        raise ValueError(
            "artefact construit avec un autre split (ou sans split : contaminé) : à reconstruire "
            f"({recorded.get('splits_sha256')} != {cur})"
        )


def check_demand_artifact(stats_path: Path | None = None, path: Path | None = None) -> None:
    """check_artifact sur les stats de la demande ; stats absentes + split présent = refus."""
    stats_path = DEMAND_STATS if stats_path is None else stats_path
    if splits_hash(path) is None:
        return
    if not stats_path.exists():
        raise ValueError(f"stats de la demande absentes ({stats_path}) : split présent, refus")
    check_artifact(json.loads(stats_path.read_text(encoding="utf-8")), path)


def calage_scope(path: Path | None = None) -> tuple[set[dt.date], set[int]] | None:
    """(jours de calage, stations de calage), ou None si le fichier de splits n'existe pas."""
    path = SPLITS if path is None else path
    if not path.exists():
        return None
    s = json.loads(path.read_text(encoding="utf-8"))
    lots = {k: [dt.date.fromisoformat(d) for d in v] for k, v in s["jours"].items()}
    if not lots.get("calage"):
        raise ValueError("splits : lot de jours `calage` absent ou vide")
    seen: set[dt.date] = set()
    for k, v in lots.items():
        if len(set(v)) != len(v) or seen & set(v):
            raise ValueError(f"splits : lots de jours non disjoints (lot `{k}`)")
        seen |= set(v)
    st = s["stations"]
    tenus = st.get("plis_tenus_a_l_ecart")
    if not isinstance(tenus, list):
        raise TypeError(
            "splits incomplets : `stations.plis_tenus_a_l_ecart` n'est pas une liste (choix PM)"
        )
    plis = {str(p): [int(i) for i in ids] for p, ids in st["plis"].items()}
    tenus = {str(p) for p in tenus}
    if not tenus:
        raise ValueError("splits : `plis_tenus_a_l_ecart` vide (aucune station tenue à l'écart)")
    if tenus - plis.keys():
        raise ValueError(
            f"splits : pli(s) inconnu(s) tenu(s) à l'écart : {sorted(tenus - plis.keys())}"
        )
    allst: set[int] = set()
    for p, ids in plis.items():
        if len(set(ids)) != len(ids) or allst & set(ids):
            raise ValueError(f"splits : plis de stations non disjoints (pli `{p}`)")
        allst |= set(ids)
    stations = {i for p, ids in plis.items() if p not in tenus for i in ids}
    if not stations:
        raise ValueError("splits : aucune station de calage")
    return set(lots["calage"]), stations


def _plis_bordure(s: dict) -> set[str]:
    """Plis de bordure (ADR-008 : entrées imposées, jamais cibles ni notées).

    Lus dans `stations.plis_bordure` s'il existe, sinon dans `provenance_adr008.plis_secteur`
    (libellé commençant par BORDURE_PREFIXE, écrit par tools/make_splits_adr008.py). Ancien format
    sans `provenance_adr008` : aucune bordure. Provenance ADR-008 sans bordure lisible : erreur.
    """
    st = s["stations"]
    if "plis_bordure" in st:
        if not isinstance(st["plis_bordure"], list):
            raise TypeError("splits : `stations.plis_bordure` n'est pas une liste")
        return {str(p) for p in st["plis_bordure"]}
    prov = s.get("provenance_adr008")
    if prov is None:
        return set()
    lab = prov.get("plis_secteur") if isinstance(prov, dict) else None
    if not isinstance(lab, dict):
        raise TypeError("splits : `provenance_adr008.plis_secteur` absent, bordure illisible")
    b = {str(k) for k, v in lab.items() if str(v).startswith(BORDURE_PREFIXE)}
    if not b:
        raise ValueError("splits : aucun pli de bordure dans `provenance_adr008.plis_secteur`")
    return b


def score_scope(path: Path | None = None) -> dict[str, set[int]] | None:
    """Stations NOTÉES (R-045, R-048 : ADR008_validation_v1 R8), ou None sans fichier de splits.

    - `calage` : stations de calage (`calage_scope`) moins la bordure et les plis hors score ;
    - `tenues` : stations des plis tenus à l'écart moins `plis_hors_score` (tenues notées) ;
    - `bordure`, `hors_score` : stations exclues de tout score (entrées imposées ; option a).
    Un pli hors score doit être tenu à l'écart (sinon visible au calage) ; un pli de bordure ne
    doit pas l'être (ses débits sont des entrées lues) : sinon erreur explicite.
    """
    path = SPLITS if path is None else path
    sc = calage_scope(path)  # valide le format commun
    if sc is None:
        return None
    s = json.loads(path.read_text(encoding="utf-8"))
    st = s["stations"]
    plis = {str(p): {int(i) for i in ids} for p, ids in st["plis"].items()}
    tenus = {str(p) for p in st["plis_tenus_a_l_ecart"]}
    hs_raw = st.get("plis_hors_score", [])
    if not isinstance(hs_raw, list):
        raise TypeError("splits : `stations.plis_hors_score` n'est pas une liste")
    hs = {str(p) for p in hs_raw}
    bord = _plis_bordure(s)
    for nom, e in (("plis_hors_score", hs), ("bordure", bord)):
        if e - plis.keys():
            raise ValueError(f"splits : pli(s) inconnu(s) dans `{nom}` : {sorted(e - plis.keys())}")
    if hs - tenus:
        raise ValueError(f"splits : pli(s) hors score non tenu(s) à l'écart : {sorted(hs - tenus)}")
    if bord & tenus:
        raise ValueError(f"splits : pli(s) de bordure tenu(s) à l'écart : {sorted(bord & tenus)}")
    if bord & hs:
        raise ValueError(f"splits : pli(s) à la fois bordure et hors score : {sorted(bord & hs)}")
    st_bord = {i for p in bord for i in plis[p]}
    st_hs = {i for p in hs for i in plis[p]}
    return {
        "calage": sc[1] - st_bord - st_hs,
        "tenues": {i for p in tenus - hs for i in plis[p]} - st_bord,
        "bordure": st_bord,
        "hors_score": st_hs,
    }


def score_stations(ids: list[int], lot: str = "calage", path: Path | None = None) -> list[int]:
    """Stations de `ids` notées dans le lot `calage` ou `tenues` (voir `score_scope`).

    Sans fichier de splits : `calage` = toutes (artefact contaminé, comme `restrict_stations`),
    `tenues` = aucune (pas de séparation)."""
    if lot not in ("calage", "tenues"):
        raise ValueError(f"lot inconnu : {lot}")
    sc = score_scope(path)
    if sc is None:
        return list(ids) if lot == "calage" else []
    return [i for i in ids if int(i) in sc[lot]]


def jumelles_tenues(paires: Path, path: Path | None = None) -> set[int]:
    """Stations de calage jumelles d'une tenue notée : même composante de paires K3 (colonnes a, b).

    ADR-010 point 15 : elles sortent du calage (demande et `calib_report`), car leur série est celle
    d'une station tenue. Les jumelles des seules stations hors score ne sont pas visées. Sans fichier
    de splits : ensemble vide. Avec split et paires absentes : refus.
    """
    sc = score_scope(path)
    if sc is None:
        return set()
    paires = Path(paires)
    if not paires.exists():
        raise ValueError(f"paires K3 absentes ({paires}) : jumelles des tenues inconnues, refus")
    parent: dict[int, int] = {}

    def racine(x: int) -> int:
        while parent.get(x, x) != x:
            x = parent[x]
        return x

    for a, b in pl.read_parquet(paires, columns=["a", "b"]).iter_rows():
        parent.setdefault(a, a)
        parent.setdefault(b, b)
        ra, rb = racine(a), racine(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    liees = {racine(i) for i in parent if i in sc["tenues"]}
    return {i for i in parent if racine(i) in liees} & calage_scope(path)[1]


def restrict_days(days: list[dt.date], path: Path | None = None) -> list[dt.date]:
    sc = calage_scope(path)
    return list(days) if sc is None else [d for d in days if d in sc[0]]


def restrict_stations(ids: list[int], path: Path | None = None) -> list[int]:
    sc = calage_scope(path)
    return list(ids) if sc is None else [i for i in ids if int(i) in sc[1]]
