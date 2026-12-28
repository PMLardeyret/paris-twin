"""Plancher piéton des verts (ADR-010 p.19) : contrainte réutilisable, plans de référence ET optimiseur.

Texte réglementaire (IISR 6e partie, version consolidée VC 2025-09-04, art. 110 C, lu le 28 déc. 2026,
PDF archivé `data/raw/reglementation/iisr_6epartie_vc_20250904.pdf`, voir `data/SOURCES.md`) :
- C.1 : « la durée minimale de vert est de six secondes » pour le signal piéton R12 (et pour les
  signaux tricolores R11) ; jaune fixe de 3 s « règle générale en agglomération » ;
- C.2 : le rouge de dégagement « permet [...] à un piéton engagé à la dernière seconde de vert
  d'avoir dégagé la zone des conflits en temps utile » ; vitesse « généralement admise » : un mètre
  par seconde pour les piétons (valeurs inférieures possibles : sortie d'hospice, etc.).

Dérivation (NON écrite dans l'IISR, faite ici) : le piéton qui traverse la rue X marche pendant la
phase k du carrefour à deux phases (celle où X est au rouge). Son vert (>= v_min) puis son dégagement
(L / v) doivent tenir entre le début du vert véhicule de k et le début du vert suivant de X, soit
vert_k + intervert_k (jaune + rouge intégral). D'où, sur le vert affiché de la phase k :

    vert_k >= vert_pieton_min_s + L_k / degagement_mps - (jaune_s + rouge_integral_s)

L_k = longueur de la traversée = largeur de chaussée la plus grande parmi les arêtes entrantes
servies par les AUTRES phases du nœud (BD TOPO `largeur_de_chaussee`). Hypothèses : vert piéton
concomitant au vert véhicule parallèle, chaussée entière sans refuge, branches de sortie non
comptées. Phase sans largeur connue : pas de plancher, comptée et signalée (jamais inventée).

Les constantes ne sont pas dans `data/params.toml` (verrouillé) : elles sont lues dans
`docs/params_proposal.toml` ([signals_reference.pieton_vert_s], [signals_reference.
pieton_degagement_mps]) et l'empreinte du fichier est rapportée. Le même calcul existe côté moteur
(`twin_core::signals::pedestrian_floor_s`) ; les cas partagés de
`engine/core/tests/data/plancher_pieton_cas.json` sont vérifiés par cargo test ET pytest.
"""

from __future__ import annotations

import hashlib
import json
import tomllib
from dataclasses import dataclass
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[2]
PROPOSAL = ROOT / "docs" / "params_proposal.toml"
TOL_S = 1e-6


@dataclass(frozen=True)
class Regle:
    vert_pieton_min_s: float
    degagement_mps: float
    source: str = ""
    sha256: str = ""


def charger_regle(path: Path = PROPOSAL) -> Regle:
    """Règle piétonne depuis `params_proposal.toml` ; refus si absente ou hors domaine."""
    raw = Path(path).read_bytes()
    t = tomllib.loads(raw.decode("utf-8"))
    sr = t.get("signals_reference", {})
    try:
        v = float(sr["pieton_vert_s"]["value"])
        d = float(sr["pieton_degagement_mps"]["value"])
    except KeyError as exc:
        raise ValueError(f"règle piétonne absente de {path} : {exc}") from exc
    if not (v > 0.0 and d > 0.0):
        raise ValueError(f"règle piétonne hors domaine : vert {v} s, dégagement {d} m/s")
    return Regle(v, d, str(Path(path).name), hashlib.sha256(raw).hexdigest())


def plancher_vert_s(largeur_m: float, regle: Regle, intervert_s: float) -> float:
    """Vert véhicule affiché minimal de la phase pendant laquelle on traverse `largeur_m`."""
    if not largeur_m >= 0.0:
        raise ValueError(f"largeur de traversée invalide : {largeur_m}")
    return regle.vert_pieton_min_s + largeur_m / regle.degagement_mps - intervert_s


def largeurs_aretes(network: Path, bdtopo: Path) -> dict[int, float]:
    """{edge_id: largeur de chaussée max (m) des tronçons BD TOPO appariés} ; arêtes sans largeur absentes."""
    feats = json.loads(Path(bdtopo).read_text(encoding="utf-8"))["features"]
    larg = {
        f["properties"]["cleabs"]: f["properties"].get("largeur_de_chaussee")
        for f in feats
        if f["properties"].get("largeur_de_chaussee")
    }
    net = pl.read_parquet(network, columns=["edge_id", "bdtopo_cleabs"])
    out: dict[int, float] = {}
    for e, c in net.iter_rows():
        ws = [float(larg[x]) for x in (c or "").split(";") if x in larg]
        if ws:
            out[int(e)] = max(ws)
    return out


def planchers_phases(
    phase_edges: list[list[int]],
    largeur: dict[int, float],
    regle: Regle,
    intervert_s: float,
) -> list[tuple[float | None, float | None, int]]:
    """Par phase k : (plancher du vert affiché ou None, L_k ou None, arêtes traversées sans largeur)."""
    out = []
    for k in range(len(phase_edges)):
        es = [e for j, ph in enumerate(phase_edges) if j != k for e in ph]
        ws = [largeur[e] for e in es if e in largeur]
        sans = sum(1 for e in es if e not in largeur)
        if ws:
            lk = max(ws)
            out.append((plancher_vert_s(lk, regle, intervert_s), lk, sans))
        else:
            out.append((None, None, sans))
    return out


def violations(greens: list[float], planchers: list[float | None]) -> list[dict]:
    """Phases dont le vert affiché est sous le plancher piéton (vide = plan conforme).

    C'est l'appel attendu de l'optimiseur sur chaque plan candidat (contrainte dure : un plan avec
    violation est infaisable, pas pénalisé)."""
    if len(greens) != len(planchers):
        raise ValueError("verts et planchers de longueurs différentes")
    return [
        {"phase": k, "green_s": g, "plancher_s": p, "manque_s": p - g}
        for k, (g, p) in enumerate(zip(greens, planchers))
        if p is not None and g < p - TOL_S
    ]
