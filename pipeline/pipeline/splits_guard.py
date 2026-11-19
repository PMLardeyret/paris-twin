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
Fichier mal formé = erreur explicite (jamais de fuite silencieuse).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPLITS = ROOT / "data" / "splits.json"
DEMAND_STATS = ROOT / "data" / "processed" / "demand_provisional_stats.json"
CONTAMINE = "contaminé : construit sans fichier de splits (tous les jours et stations vus)"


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


def restrict_days(days: list[dt.date], path: Path | None = None) -> list[dt.date]:
    sc = calage_scope(path)
    return list(days) if sc is None else [d for d in days if d in sc[0]]


def restrict_stations(ids: list[int], path: Path | None = None) -> list[int]:
    sc = calage_scope(path)
    return list(ids) if sc is None else [i for i in ids if int(i) in sc[1]]
