"""Vérification INDÉPENDANTE de la proposition de splits ADR-008 (aucun identifiant affiché).

Usage (depuis pipeline/) :
    uv run python ../tools/verif_splits_adr008.py [--nouveau ../data/splits_proposal_adr008.json]
        [--ancien ../data/splits.json] [--rayon 200] [--runs-passes]

N'importe rien de tools/make_splits_adr008.py. « Tenue » = station d'un pli listé dans
`plis_tenus_a_l_ecart` ; « visible » = toute autre station (calage, bordure, plis non tenus).
Codes de sortie : 0 = tous les contrôles passent, 1 = au moins un échec.

Contrôles :
 1. jours identiques à l'ancien fichier (lots et dates) ;
 2. plis disjoints, même ensemble de stations qu'avant ; plis 1-10 = ancien contenu moins les
    stations des plis 11-13 (« hors fenêtre : plis inchangés ») ;
 3. FUITE tenue / visible, sur deux bases géométriques et deux définitions du milieu d'arête :
    v1 (`sensor_edges` + `network_paris`, base des plis de tools/make_splits.py) et v2
    (`sensor_edges_v2` + `network_paris_v12c_v3`, base de la fiche secteur) ; milieu à
    mi-longueur et moyenne des sommets ; échec si une station tenue et une station visible ont
    deux milieux d'arête à <= rayon, partagent une arête ou portent des arêtes inverses ;
    plus les paires K3 (`doublons_k3_paires`, séries identiques) entre tenue et visible.
    Le même contrôle est rapporté pour l'ancien fichier (fuites préexistantes, pour attribution) ;
 4. stations tenues après ADR-008 qui étaient visibles avant (vues par tout run passé passé par
    `splits_guard` avec l'ancien fichier) : échec si > 0 ;
 5. (--runs-passes) stations nouvellement tenues présentes dans les ensembles de stations
    effectivement ajustés par N2 v1 (`stations_portes`) et N2 v2 (`contexte()["fit"]`),
    recalculés avec l'ancien fichier de splits.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
NOUVEAU = ROOT / "data" / "splits_proposal_adr008.json"
ANCIEN = ROOT / "data" / "splits.json"
BASES = {
    "v1": ("sensor_edges.parquet", "network_paris.parquet"),
    "v2": ("sensor_edges_v2.parquet", "network_paris_v12c_v3.parquet"),
}


class Rapport:
    def __init__(self) -> None:
        self.echecs: list[str] = []

    def ok(self, cond: bool, msg: str) -> None:
        print(("  [OK]    " if cond else "  [ECHEC] ") + msg)
        if not cond:
            self.echecs.append(msg)


def mi_longueur(p: np.ndarray) -> tuple[float, float]:
    seg = np.hypot(*np.diff(p, axis=0).T)
    tot = seg.sum()
    if tot == 0:
        return float(p[0, 0]), float(p[0, 1])
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    i = int(np.searchsorted(cum, tot / 2, side="right")) - 1
    i = min(i, len(seg) - 1)
    f = (tot / 2 - cum[i]) / seg[i] if seg[i] else 0.0
    return float(p[i, 0] + f * (p[i + 1, 0] - p[i, 0])), float(
        p[i, 1] + f * (p[i + 1, 1] - p[i, 1])
    )


def charger(proc: Path, base: str) -> pl.DataFrame:
    """(iu_ac, edge_id, u, v, x_ml, y_ml, x_ms, y_ms) des stations permanentes `usable`."""
    f_se, f_net = BASES[base]
    se = pl.read_parquet(proc / f_se).filter(
        (pl.col("kind") == "permanent")
        & pl.col("usable")
        & pl.col("iu_ac").is_not_null()
        & pl.col("edge_id").is_not_null()
    )
    se = se.select(pl.col("iu_ac").cast(pl.Int64), pl.col("edge_id").cast(pl.Int64)).unique()
    net = pl.read_parquet(proc / f_net, columns=["edge_id", "u", "v", "geom_xy"])
    t = se.join(net.with_columns(pl.col("edge_id").cast(pl.Int64)), on="edge_id", how="left")
    if t["geom_xy"].null_count():
        raise SystemExit(f"base {base} : arête de station absente du réseau")
    g = [np.asarray(json.loads(s), dtype=float) for s in t["geom_xy"]]
    ml = np.array([mi_longueur(a) for a in g])
    ms = np.array([a.mean(axis=0) for a in g])
    return t.drop("geom_xy").with_columns(
        x_ml=pl.Series(ml[:, 0]),
        y_ml=pl.Series(ml[:, 1]),
        x_ms=pl.Series(ms[:, 0]),
        y_ms=pl.Series(ms[:, 1]),
    )


def tenues_visibles(s: dict) -> tuple[set[int], set[int]]:
    ten = {str(k) for k in s["stations"]["plis_tenus_a_l_ecart"]}
    t, v = set(), set()
    for k, ids in s["stations"]["plis"].items():
        (t if str(k) in ten else v).update(int(i) for i in ids)
    return t, v


def fuites(tab: pl.DataFrame, tenue: set[int], visible: set[int], rayon: float) -> dict[str, int]:
    """Effectifs de fuite tenue / visible (paires de stations), pour un fichier de splits."""
    own = tab["iu_ac"].to_numpy()
    est_t = np.isin(own, sorted(tenue))
    est_v = np.isin(own, sorted(visible))
    out: dict[str, int] = {}
    for nom, (cx, cy) in {"mi_longueur": ("x_ml", "y_ml"), "moy_sommets": ("x_ms", "y_ms")}.items():
        x, y = tab[cx].to_numpy(), tab[cy].to_numpy()
        d = np.hypot(x[est_t][:, None] - x[est_v][None, :], y[est_t][:, None] - y[est_v][None, :])
        i, j = np.nonzero(d <= rayon)
        out[f"paires_200m_{nom}"] = len({(own[est_t][a], own[est_v][b]) for a, b in zip(i, j)})
        out[f"stations_tenues_concernees_{nom}"] = len({own[est_t][a] for a in i})
        out[f"distance_min_m_{nom}"] = round(float(d.min())) if d.size else -1
    e_t = set(tab.filter(pl.col("iu_ac").is_in(sorted(tenue)))["edge_id"].to_list())
    e_v = set(tab.filter(pl.col("iu_ac").is_in(sorted(visible)))["edge_id"].to_list())
    out["aretes_partagees"] = len(e_t & e_v)
    uv_t = {
        (u, v)
        for u, v in tab.filter(pl.col("iu_ac").is_in(sorted(tenue))).select("u", "v").iter_rows()
    }
    uv_v = {
        (u, v)
        for u, v in tab.filter(pl.col("iu_ac").is_in(sorted(visible))).select("u", "v").iter_rows()
    }
    out["aretes_inverses"] = sum(1 for u, v in uv_t if (v, u) in uv_v)
    return out


def fuites_k3(proc: Path, tenue: set[int], visible: set[int]) -> tuple[int, int]:
    """(paires K3 tenue / visible, dont la station tenue est `usable` en v2, donc notée).

    Une station `k3_exclu` n'est plus `usable` en v2 : sa série dupliquée n'entre dans aucune
    métrique v2 ; la paire n'est alors pas une fuite effective (comptée à part).
    """
    pr = pl.read_parquet(proc / "doublons_k3_paires.parquet")
    se = pl.read_parquet(proc / "sensor_edges_v2.parquet")
    u2 = set(se.filter((pl.col("kind") == "permanent") & pl.col("usable"))["iu_ac"].to_list())
    tenues_x = [
        a if a in tenue else b
        for a, b in pr.select("a", "b").iter_rows()
        if (a in tenue and b in visible) or (b in tenue and a in visible)
    ]
    return len(tenues_x), sum(1 for s in tenues_x if s in u2)


def charger_module(nom: str, chemin: Path):
    spec = importlib.util.spec_from_file_location(nom, chemin)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nom] = mod
    spec.loader.exec_module(mod)
    return mod


def runs_passes(ancien_path: Path, proc: Path, nouvelles: set[int], r: Rapport) -> None:
    """Stations nouvellement tenues dans les stations ajustées par N2 v1 et N2 v2."""
    sys.path.insert(0, str(ROOT / "pipeline"))
    sys.path.insert(0, str(ROOT / "tools"))
    n2 = charger_module("n2_echange_portes", ROOT / "tools" / "n2_echange_portes.py")
    sp = n2.stations_portes(proc, n2.RAYON_M, ancien_path)
    n2v1 = {int(i) for i in sp["iu_ac"].to_list()}
    r.ok(
        not (nouvelles & n2v1),
        f"N2 v1 : {len(n2v1)} stations ajustées, nouvellement tenues "
        f"parmi elles : {len(nouvelles & n2v1)}",
    )
    n2b = charger_module("n2_echange_portes_v2", ROOT / "tools" / "n2_echange_portes_v2.py")
    ctx = n2b.contexte(proc, ancien_path)
    fit = {int(i) for i in ctx["fit"]}
    r.ok(
        not (nouvelles & fit),
        f"N2 v2 : {len(fit)} stations ajustées, nouvellement tenues "
        f"parmi elles : {len(nouvelles & fit)}",
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--nouveau", type=Path, default=NOUVEAU)
    ap.add_argument("--ancien", type=Path, default=ANCIEN)
    ap.add_argument("--rayon", type=float, default=200.0)
    ap.add_argument("--proc", type=Path, default=PROC)
    ap.add_argument("--runs-passes", action="store_true")
    a = ap.parse_args(argv)
    raw_n, raw_a = a.nouveau.read_bytes(), a.ancien.read_bytes()
    print(f"nouveau SHA-256 : {hashlib.sha256(raw_n).hexdigest()}")
    print(f"ancien  SHA-256 : {hashlib.sha256(raw_a).hexdigest()}")
    nv, an = json.loads(raw_n), json.loads(raw_a)
    r = Rapport()

    print("1. Jours")
    r.ok(nv["jours"] == an["jours"], "lots de jours identiques à l'ancien fichier")
    print("   effectifs :", {k: len(v) for k, v in nv["jours"].items()})

    print("2. Plis")
    p_n = {str(k): [int(i) for i in v] for k, v in nv["stations"]["plis"].items()}
    p_a = {str(k): [int(i) for i in v] for k, v in an["stations"]["plis"].items()}
    tous_n = [i for v in p_n.values() for i in v]
    tous_a = {i for v in p_a.values() for i in v}
    r.ok(len(tous_n) == len(set(tous_n)), f"plis disjoints ({len(tous_n)} affectations)")
    r.ok(set(tous_n) == tous_a, f"même ensemble de stations ({len(tous_a)})")
    nouveaux_plis = sorted(set(p_n) - set(p_a), key=int)
    secteur = {i for k in nouveaux_plis for i in p_n[k]}
    inchanges = all(set(p_n[k]) == set(p_a[k]) - secteur for k in p_a)
    r.ok(
        inchanges,
        f"plis anciens = ancien contenu moins le secteur ({len(secteur)} stations "
        f"dans {len(nouveaux_plis)} plis nouveaux)",
    )
    print(
        "   tailles des plis nouveaux (calage, bordure, tenue selon provenance) :",
        [len(p_n[k]) for k in nouveaux_plis],
    )

    t_n, v_n = tenues_visibles(nv)
    t_a, v_a = tenues_visibles(an)
    print(f"   tenues {len(t_a)} -> {len(t_n)} ; visibles {len(v_a)} -> {len(v_n)}")
    for nom, ens in (("tenue->visible", t_a & v_n), ("visible->tenue", v_a & t_n)):
        print(f"   {nom} : {len(ens)} (dont dans le secteur : {len(ens & secteur)})")
    r.ok(
        not ((t_a & v_n) - secteur) and not ((v_a & t_n) - secteur),
        "aucun changement tenu/visible hors secteur",
    )

    print(f"3. Fuite tenue / visible (rayon {a.rayon:g} m)")
    for base in BASES:
        tab = charger(a.proc, base)
        hors_base = (t_n | v_n) - set(tab["iu_ac"].to_list())
        print(
            f"   base {base} : {tab['iu_ac'].n_unique()} stations géolocalisées "
            f"(du split absentes de la base : {len(hors_base)})"
        )
        fa = fuites(tab, t_a, v_a, a.rayon)
        fn = fuites(tab, t_n, v_n, a.rayon)
        print(f"     ancien : {fa}")
        print(f"     nouveau : {fn}")
        for k in (
            "paires_200m_mi_longueur",
            "paires_200m_moy_sommets",
            "aretes_partagees",
            "aretes_inverses",
        ):
            r.ok(fn[k] == 0, f"base {base}, {k} : {fn[k]} (ancien : {fa[k]})")
    ka, kn = fuites_k3(a.proc, t_a, v_a), fuites_k3(a.proc, t_n, v_n)
    print(f"   paires K3 tenue / visible, toutes : {kn[0]} (ancien : {ka[0]})")
    r.ok(kn[1] == 0, f"paires K3 tenue / visible, tenue `usable` v2 : {kn[1]} (ancien : {ka[1]})")

    print("4. Stations tenues après ADR-008 déjà vues (visibles dans l'ancien fichier)")
    nouvelles = t_n - t_a
    r.ok(
        not (t_n & v_a),
        f"tenues après et visibles avant : {len(t_n & v_a)} "
        f"(nouvellement tenues : {len(nouvelles)})",
    )

    if a.runs_passes:
        print("5. Runs passés (N2 v1, N2 v2), recalculés avec l'ancien fichier")
        runs_passes(a.ancien, a.proc, nouvelles, r)

    verdict = "TOUS LES CONTROLES PASSENT" if not r.echecs else f"{len(r.echecs)} ECHEC(S)"
    print("\nRESULTAT : " + verdict)
    for e in r.echecs:
        print("  -", e)
    return 1 if r.echecs else 0


if __name__ == "__main__":
    sys.exit(main())
